"""Pressão do vento nas paredes do edifício metálico, ao longo dos pilares da fachada (MET.21e, D-3111). Sem Qt; kN, m.

Cada pilar da fachada leva, por metro de altura, (Ce − cpi)·q na largura até o meio dos vizinhos. O total do vento continua o do arrasto
(Ca·q·Ae, nos nós dos pisos): cada fachada entra junto com o contrário da resultante dela nos nós dos pisos, dividido como o arrasto. O que
sobra é a flexão local do pilar e a divisão real da força entre as fachadas, sem contar o vento duas vezes.

Onde há longarinas lançadas (MET.20e, D-3148), a pressão da faixa delas age nelas, e não no pilar; elas a levam aos pilares e montantes.
Na porta e na janela (MET.20h, D-3362) a pressão da folha vai às peças em que ela se apoia; o vão sem folha não leva pressão."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import contrato as ct
from estructo.analitico import vento as vt
from estructo.analitico.desaprumo import VENTO_NA_PAREDE
from estructo.cargas import forcas_vento as fv
from estructo.cargas import vento_cobertura as vc
from estructo.cargas import vento_paredes as vp
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import aberturas_metalicas as ma
from estructo.geometria.solidos import _casco_convexo
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import contorno_da_parede as cp
from estructo.modelo import pre_moldado as pm
from estructo.modelo.conjuntos_metalicos import FOLHA_EM_PE, FOLHA_NOS_LADOS, pilares_trelicados

RETANGULAR = 0.95            # área do contorno convexo ÷ retângulo: abaixo disto a planta não está na Tabela 6
NA_FACHADA = 0.50            # m: afastamento dos pilares da mesma fachada
SEM_LONGARINA = 4.0          # m: distância entre longarinas, ou dela à borda, a partir da qual a telha não se apoia nela
FECHAM_NO_ALTO = ("Banzo", "Viga de cobertura", "Terça")
CLASSE_DA_VEDACAO = "A"      # as longarinas são peças de vedação, como as terças (5.3.2)


@dataclass(frozen=True)
class Faixa:
    """As paredes entre o piso `k` e o de cima. `lo` e `hi`: o retângulo nos eixos u (lado maior) e v."""
    k: int
    u: tuple[float, float]
    lo: tuple[float, float]
    hi: tuple[float, float]
    h: float                 # m, do piso mais baixo ao último ou ao beiral do telhado, o mais alto
    z0: float
    z1: float

    @property
    def a(self) -> float:
        return self.hi[0] - self.lo[0]

    @property
    def b(self) -> float:
        return self.hi[1] - self.lo[1]

    @property
    def v(self) -> tuple[float, float]:
        return -self.u[1], self.u[0]

    def no_plano(self, x: float, y: float) -> tuple[float, float]:
        return tuple(x * e[0] + y * e[1] for e in (self.u, self.v))

    def direcao(self, angulo: float) -> tuple[bool, int, bool]:
        """(ao longo do lado maior, sentido, oblíquo). Vento oblíquo: a direção principal mais próxima."""
        du, dv = self.no_plano(math.cos(angulo), math.sin(angulo))
        ao_longo = abs(du) > abs(dv) + 1e-9
        return ao_longo, 1 if (du if ao_longo else dv) >= 0 else -1, math.degrees(math.asin(min(1.0, abs(du), abs(dv)))) > 10

    def ce(self, angulo: float, eixo: int, lado: int, de: float, ate: float) -> float:
        """Ce médio entre `de` e `ate` ao longo da parede que fica na ponta `lado` (±1) do `eixo` (0: u; 1: v)."""
        ao_longo, sentido, _obliquo = self.direcao(angulo)
        do_vento = 0 if ao_longo else 1
        if eixo == do_vento:
            return vp.frontais(ao_longo, self.a, self.b, self.h)[0 if lado != sentido else 1]
        # distâncias medidas da aresta por onde o vento chega
        x0, x1 = (de - self.lo[do_vento], ate - self.lo[do_vento]) if sentido > 0 else (self.hi[do_vento] - ate, self.hi[do_vento] - de)
        soma, antes = 0.0, 0.0
        for fim, ce in vp.laterais(ao_longo, self.a, self.b, self.h):
            soma += ce * max(0.0, min(x1, fim) - max(x0, antes))
            antes = fim
        return soma / (x1 - x0)

    def trechos_ce(self, angulo: float, eixo: int, lado: int) -> list[tuple[float, float, float]]:
        """[(de, até, Ce)] ao longo da parede inteira."""
        ao_longo, sentido, _obliquo = self.direcao(angulo)
        do_vento, de, ate = 0 if ao_longo else 1, self.lo[1 - eixo], self.hi[1 - eixo]
        if eixo == do_vento:
            return [(de, ate, self.ce(angulo, eixo, lado, de, ate))]
        saida, antes = [], 0.0
        for fim, ce in vp.laterais(ao_longo, self.a, self.b, self.h):
            fim = min(fim, ate - de)
            if fim - antes > 1e-9:
                saida.append((de + antes, de + fim, ce) if sentido > 0 else (ate - fim, ate - antes, ce))
            antes = max(antes, fim)
        return saida


def _eixos(pontos) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float], float]:
    """(u do lado maior, mínimos, máximos, área do contorno convexo ÷ retângulo) do menor retângulo em volta dos pontos."""
    casco = _casco_convexo(pontos)
    melhor = None
    for (x0, y0), (x1, y1) in zip(casco, casco[1:] + casco[:1]):
        n = math.hypot(x1 - x0, y1 - y0)
        if n < 1e-6:
            continue
        for u in (((x1 - x0) / n, (y1 - y0) / n), (-(y1 - y0) / n, (x1 - x0) / n)):
            u = tuple(round(c, 9) + 0.0 for c in u)
            if u[0] < 0 or (u[0] == 0 and u[1] < 0):
                u = (-u[0] + 0.0, -u[1] + 0.0)
            s, t = [x * u[0] + y * u[1] for x, y in casco], [y * u[0] - x * u[1] for x, y in casco]
            a, b = max(s) - min(s), max(t) - min(t)
            if a >= b - 1e-6 and (melhor is None or a * b < melhor[0] - 1e-6):
                melhor = (a * b, u, (min(s), min(t)), (max(s), max(t)))
    if melhor is None or melhor[0] < 0.25:
        return (1.0, 0.0), (0.0, 0.0), (0.0, 0.0), 0.0
    area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(casco, casco[1:] + casco[:1]))) / 2
    return melhor[1], melhor[2], melhor[3], area / melhor[0]


def ligado(edificio) -> bool:
    return pm.e_metalico(edificio) and edificio.vento.paredes and edificio.vento.informado


def _altura(edificio, inst) -> float:
    """h da Tabela 6, até o beiral (nota 1). O telhado que não foi lido conta pela peça mais alta dele, a favor da segurança."""
    from estructo.analitico.vento_cobertura import coberturas
    base, topo = inst[0].cota, inst[-1].cota
    altos = [max(b.inicio[2], b.fim[2]) for b in edificio.barras_metalicas if b.funcao in FECHAM_NO_ALTO]
    if max(altos, default=topo) <= topo:
        return topo - base
    achadas, avisos = coberturas(edificio)
    return max(topo - base, *(c.h for c in achadas), *((max(altos) - base,) if avisos or not achadas else ()))


def paredes(edificio) -> tuple[list[Faixa], list[str]]:
    """As faixas de parede entre os pisos e os avisos das que ficaram sem pressão."""
    inst, saida, avisos = edificio.instancias(), [], []
    if len(inst) < 2:
        return [], []
    h = _altura(edificio, inst)
    for k, cima in enumerate(inst[1:]):
        pontos = vt._pontos(edificio, cima)  # noqa: SLF001
        u, lo, hi, cheio = _eixos(pontos) if len(pontos) > 2 else ((1.0, 0.0), (0.0, 0.0), (0.0, 0.0), 0.0)
        nome = f"Vento nas paredes abaixo de {cima.nome}"
        if cheio < RETANGULAR:
            avisos.append(f"{nome}: a planta não é retangular e a pressão ao longo dos pilares não foi calculada. O arrasto nos pisos continua.")
            continue
        f = Faixa(k, u, lo, hi, h, inst[k].cota, cima.cota)
        try:
            vp.frontais(True, f.a, f.b, f.h)
        except vc.ForaDaTabela as erro:
            avisos.append(f"{nome} não calculado: {erro}.")
            continue
        saida.append(f)
    return saida, avisos


def _lista(nomes: list[str]) -> str:
    return f"{', '.join(nomes[:8])}{f' e mais {len(nomes) - 8}' if len(nomes) > 8 else ''}"


def sem_vento(edificio, faixas=(), motivo: str = "") -> list[str]:
    """O aviso das longarinas e montantes lançados quando nenhuma parede tem pressão calculada: só foram verificados com o peso."""
    nomes = [b.nome for b in edificio.barras_metalicas if b.funcao in bm.FECHAMENTO] if pm.e_metalico(edificio) and not faixas else []
    if not nomes:
        return []
    v = edificio.vento
    porque = motivo or ("a velocidade do vento não foi informada" if not v.informado else "a pressão nas paredes está desligada na aba Vento"
                        if not v.paredes else "a pressão nas paredes não foi calculada para esta planta")
    return [f"Fechamento verificado sem vento, porque {porque}. O resultado destas peças não vale: {_lista(nomes)}."]


def avisos_do_edificio(edificio) -> list[str]:
    if not ligado(edificio):
        na_cobertura = pm.e_metalico(edificio) and edificio.vento.cobertura and edificio.vento.informado
        return sem_vento(edificio) + (da_abertura_dominante(edificio) if na_cobertura else [])
    faixas, avisos = paredes(edificio)
    avisos += sem_vento(edificio, faixas)
    avisos += da_abertura_dominante(edificio)
    if faixas:
        cpe, y = min((vp.cpe_medio(f.a, f.b, f.h) for f in faixas), key=lambda p: p[0])
        tem = any(b.funcao == bm.LONGARINA for b in edificio.barras_metalicas)
        avisos.append(f"Vento nas paredes: na faixa de {_n(y, 1)} m junto aos cantos, a sucção local chega a cpe {_c(cpe)}. "
                      + ("As longarinas são verificadas com ela; confira à parte as telhas de fechamento e as fixações." if tem else
                         "Confira à parte as telhas de fechamento, as longarinas e as fixações."))
        if any(f.a > 4 * f.b + 1e-6 for f in faixas):
            avisos.append("Vento nas paredes: comprimento acima de quatro vezes a largura, fora da tabela; usada a última linha dela.")
        if any(f.direcao(c.angulo)[2] for f in faixas for c in edificio.vento.casos):
            avisos.append("Vento oblíquo nas paredes: usados os coeficientes da direção principal mais próxima.")
    return avisos


def cpi_das_aberturas(edificio) -> tuple[float, float, list[str]] | None:
    """(maior cpi, menor cpi, nomes) com cada abertura dominante aberta: o Ce do lugar dela em cada direção do vento (NBR 6123:2023, 6.3.2.1 c,
    sem a relação de permeabilidade, D-3362). A da cobertura entra com o Ce do telhado no lugar dela (AS.9d). None sem abertura dominante."""
    vaos = [v for v in ma.vaos(edificio.conjuntos_metalicos) if v.dominante]
    valores, nomes, faixas = [], [], paredes(edificio)[0] if vaos else []
    for f in faixas:
        for eixo, lado in ((0, -1), (0, 1), (1, -1), (1, 1)):
            borda = lado * (f.hi if lado > 0 else f.lo)[eixo]
            for vao in vaos:
                a = _aberto(f, eixo, lado, borda, vao)
                if a is None or a.z0 >= f.z1 - 1e-6 and f is not faixas[-1] or a.z1 <= f.z0 + 1e-6:
                    continue
                nomes.append(vao.nome)
                valores += [ce for k in edificio.vento.casos for x0, x1, ce in f.trechos_ce(k.angulo, eixo, lado) if min(x1, a.x1) - max(x0, a.x0) > 0.05]
    for nome, ce in _na_cobertura(edificio):
        nomes.append(nome)
        valores += ce
    return (max(valores), min(valores), list(dict.fromkeys(nomes))) if valores else None


def _na_cobertura(edificio) -> list[tuple[str, list[float]]]:
    """[(nome, Ce do telhado no lugar do vão em cada caso de vento)] das aberturas da cobertura que podem estar abertas."""
    abertos = [x for x in ac.do_edificio(edificio) if x.aberta]
    if not abertos:
        return []
    from estructo.analitico import vento_cobertura as vco
    saida = []
    for c in vco.coberturas(edificio)[0]:
        for x in abertos:
            cantos = [x.ponto(t, s) for t in (x.t0, x.t1) for s in (x.s0, x.s1)]
            ts, ss = [p[0] * c.u[0] + p[1] * c.u[1] for p in cantos], [p[0] * c.v[0] + p[1] * c.v[1] for p in cantos]
            if min(ts) < c.t0 - 0.05 or max(ts) > c.t1 + 0.05 or min(ss) < c.s0 - 0.05 or max(ss) > c.s1 + 0.05:
                continue
            ce = [v for k in edificio.vento.casos for a, b, v in c.ce(k.angulo).faixas(sum(ss) / 4) if min(b, max(ts)) - max(a, min(ts)) > 0.05]
            if ce:
                saida.append((x.nome, ce))
    return saida


def cpi_a_adotar(edificio) -> tuple[float, float] | None:
    """O par para os Dados do edifício: o das aberturas dominantes junto com o das paredes fechadas (+0,2 e −0,3)."""
    if (achado := cpi_das_aberturas(edificio)) is None:
        return None
    return max(0.2, math.ceil(achado[0] * 100 - 1e-6) / 100), min(-0.3, math.floor(achado[1] * 100 + 1e-6) / 100)


def da_abertura_dominante(edificio) -> list[str]:
    v, achado = edificio.vento, cpi_das_aberturas(edificio)
    todos = [x.nome for x in ma.vaos(edificio.conjuntos_metalicos) if x.dominante] + [x.nome for x in ac.do_edificio(edificio) if x.aberta]
    fora = [n for n in todos if achado is None or n not in achado[2]]
    if fora:
        return [f"Pressão interna: o cpi com a abertura aberta ({_lista(fora)}) não foi calculado, porque a planta não é retangular ou ela não está numa "
                "fachada nem numa cobertura calculada. Digite na aba Vento o Ce do lugar dela (NBR 6123:2023, 6.3.2.1 c)."] + _falta_cpi(v, achado)
    return _falta_cpi(v, achado)


def _falta_cpi(v, achado) -> list[str]:
    if achado is None or v.cpi_max >= achado[0] - 0.005 and v.cpi_min <= achado[1] + 0.005:
        return []
    return [f"Pressão interna: com a abertura aberta ({_lista(achado[2])}), o cpi vai de {_c(achado[1])} a {_c(achado[0])}, e o edifício está com "
            f"{_c(v.cpi_min)} a {_c(v.cpi_max)}. Na aba Vento, escolha «Pelas aberturas lançadas»."]


def _n(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _c(v: float) -> str:
    return f"{v:+.2f}".replace(".", ",")


def pressao_dinamica(edificio, z: float, classe: str = "") -> float:
    """q no topo da faixa, com o S2 da classe do edifício, a mesma do arrasto (os pilares são peças principais, 6.1.1), ou da dada."""
    v = edificio.vento
    return fv.q(fv.vk(v.v0, v.s1, fv.s2(z, v.categoria, classe or v.classe), v.s3))


@dataclass(frozen=True)
class _Painel:
    """A parte da fachada que um pilar leva."""
    barras: tuple            # (barra, ponto i, ponto j)
    s: float                 # posição do pilar ao longo da fachada
    de: float
    ate: float
    dividem: int = 1         # banzos de um pilar treliçado lado a lado na fachada


@dataclass(frozen=True)
class _Area:
    """O retângulo de parede que uma longarina leva: [x0, x1] ao longo da fachada, [z0, z1] em cota."""
    barras: tuple            # (barra, ponto i, ponto j)
    z: float                 # cota da longarina
    x0: float
    x1: float
    z0: float
    z1: float


@dataclass(frozen=True)
class _Aberto:
    """O retângulo de uma porta ou janela na fachada."""
    x0: float
    x1: float
    z0: float
    z1: float
    folha: str
    nome: str = ""


def _aberto(f: Faixa, eixo: int, lado: int, borda: float, vao) -> _Aberto | None:
    """O vão nas coordenadas da fachada; None se ele não está nela."""
    p, q = (f.no_plano(*w[:2]) for w in (vao.p, vao.q))
    if max(abs(lado * w[eixo] - borda) for w in (p, q)) > NA_FACHADA or abs(p[1 - eixo] - q[1 - eixo]) < ma.MENOR / 2:
        return None
    x0, x1 = sorted((p[1 - eixo], q[1 - eixo]))
    # no vão poligonal sem folha sobra telha entre ele e as peças em volta: o vento do retângulo inteiro vai a elas (AS.9z3)
    folha = FOLHA_EM_PE if vao.contorno and vao.v["folha"] not in (FOLHA_EM_PE, FOLHA_NOS_LADOS) else vao.v["folha"]
    return _Aberto(x0, x1, vao.z0, vao.z1, folha, vao.nome)


class Paredes:
    """As fachadas com os pilares do pórtico, prontas para os casos de vento."""

    def __init__(self, edificio, snap):
        from estructo.analitico.cargas import _Geometria
        self.ed, self.avisos = edificio, []
        inst = edificio.instancias()
        geo, recebe = _Geometria(snap), vt.recebem_vento(edificio)
        # os banzos de um pilar treliçado são um pilar só na divisão da fachada; a parede encosta nos de fora (D-3145)
        self._conjunto = {b.id: q.id for q in pilares_trelicados(edificio)[0] for b in q.banzos}
        linha = bm.linhas_de_pilar(edificio)                # as barras emendadas na mesma reta são um pilar só (D-3180)
        prumo = []                                          # (pilar, barra, i, j) com o i embaixo ou em cima
        for b in snap.barras:
            if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in recebe:
                pi, pj, _comp = geo.trecho(b.id)
                if abs(pj[2] - pi[2]) > 1e-3:
                    prumo.append((linha.get(b.origem[0].elemento_id, b.origem[0].elemento_id), b, pi, pj))
        cotas = [i.cota for i in inst]
        topo, pe = vt._nos_dos_pisos(snap, cotas, recebe), vt._nos_da_base(snap, cotas[0], recebe)  # noqa: SLF001
        ponta = {}                                          # nó → (barra, posição): a força no nó vai na ponta da barra
        for _p, b, pi, pj in prumo:
            ponta.setdefault(b.no_i, (b, 0.0))
            ponta.setdefault(b.no_j, (b, math.dist(pi, pj)))
        self.nos = {k: [(n, *ponta[n.id]) for n, _p in nos if n.id in ponta] for k, nos in {**topo, 0: pe}.items()}
        self.fachadas = []                                  # (faixa, eixo, lado, painéis)
        self.areas: list[list[_Area]] = []                  # de cada fachada, o que vai às longarinas
        self.cotas = [i.cota for i in inst]
        longarinas: dict[str, list] = {}
        nomes = {b.id: b.nome for b in edificio.barras_metalicas if b.funcao == bm.LONGARINA}
        for b in snap.barras if nomes else ():
            if b.origem and b.origem[0].elemento_id in nomes:
                pi, pj, _comp = geo.trecho(b.id)
                longarinas.setdefault(b.origem[0].elemento_id, []).append((b, pi, pj))
        # a parede afastada do pilar é da fachada em que está a linha dela (AS.9z2)
        self._lancadas = {b.id: (b.inicio, b.fim) for b in edificio.barras_metalicas if b.desloc_lateral or b.desloc_altura} if nomes else {}
        vaos = ma.vaos(edificio.conjuntos_metalicos) if nomes else []
        self._contornos = cp.das_longarinas(edificio) if nomes else {}   # AS.9z2
        self.lados: list[list[_Area]] = []                  # de cada fachada, as ombreiras em que a folha se apoia, com meia largura
        self.vazios: list[list[_Area]] = []                 # e o que nem a longarina nem o pilar levam
        de_pe = {b.id for b in edificio.barras_metalicas if b.funcao in (bm.MONTANTE, bm.OMBREIRA)} if vaos else ()
        prumos = [(b, i, j) for _p, b, i, j in prumo] if vaos else []
        for b in snap.barras if vaos else ():
            if b.origem and b.origem[0].elemento_id in de_pe:
                pi, pj, _comp = geo.trecho(b.id)
                prumos.append((b, pi, pj))
        self._coberturas = [t for b in edificio.barras_metalicas if b.funcao in FECHAM_NO_ALTO for q in (bm.linha(b),) for t in zip(q, q[1:])] if nomes else []
        levam = set()
        for f in paredes(edificio)[0]:
            for eixo in (0, 1):
                for lado in (-1, 1):
                    paineis = self._paineis(f, eixo, lado, prumo)
                    if not paineis or not self.nos.get(f.k + 1) or not self.nos.get(f.k):
                        self.avisos.append(f"Vento nas paredes abaixo de {inst[f.k + 1].nome}: uma fachada sem pilar que receba o vento ficou "
                                           "sem pressão.")
                        continue
                    self.fachadas.append((f, eixo, lado, paineis))
                    meus = {b.id for p in paineis for b, _i, _j in p.barras}
                    borda = max(lado * f.no_plano(*q)[eixo] for _p, b, i, j in prumo if b.id in meus for q in (i[:2], j[:2]))
                    abertos = [a for vao in vaos if (a := _aberto(f, eixo, lado, borda, vao)) is not None]
                    self.areas.append(self._das_longarinas(f, eixo, lado, borda, longarinas, levam, abertos))
                    self.vazios.append([_Area((), a.z0, a.x0, a.x1, a.z0, a.z1) for a in abertos if a.folha != FOLHA_EM_PE])
                    self.lados.append([x for a in abertos if a.folha == FOLHA_NOS_LADOS for x in self._das_ombreiras(f, eixo, lado, borda, a, prumos)])
        fora = [n for i, n in nomes.items() if i in longarinas and i not in levam]
        if fora:
            self.avisos.append(f"Longarinas sem pressão do vento, por não estarem numa fachada, ou na horizontal: {_lista(fora)}.")
        self.avisos = list(dict.fromkeys(self.avisos))

    def _na_fachada(self, f: Faixa, eixo: int, lado: int, borda: float, ident: str, pontas) -> bool:
        """Se a peça, onde está ou na linha em que foi lançada, é desta fachada."""
        lancada = [f.no_plano(*q[:2]) for q in self._lancadas.get(ident, ())]
        return any(qs and all(abs(lado * q[eixo] - borda) <= NA_FACHADA for q in qs) for qs in (pontas, lancada))

    def _das_longarinas(self, f: Faixa, eixo: int, lado: int, borda: float, longarinas: dict, levam: set,
                        abertos=()) -> list[_Area]:
        """Cada longarina leva até o meio das vizinhas de cima e de baixo; a de baixo até o meio do pé da parede e a de cima até o meio do
        alto da parede: o último piso ou, mais acima, a barra da cobertura que a fecha (o banzo no oitão, a terça do beiral na lateral)."""
        pe, alto, ultima = self.cotas[0], self.cotas[-1], f.k == len(self.cotas) - 2
        minhas = []                                         # (x0, x1, z, id)
        for ident, bs in longarinas.items():
            pontas = [(*f.no_plano(q[0], q[1]), q[2]) for _b, i, j in bs for q in (i, j)]
            if not self._na_fachada(f, eixo, lado, borda, ident, pontas) or max(p[2] for p in pontas) - min(p[2] for p in pontas) > 0.10:
                continue
            xs = [p[1 - eixo] for p in pontas]
            if max(xs) - min(xs) > 0.05:
                minhas.append((max(min(xs), f.lo[1 - eixo]), min(max(xs), f.hi[1 - eixo]), sum(p[2] for p in pontas) / len(pontas), ident))
                levam.add(ident)
        cobertura = self._cobertura_na_parede(f, eixo, lado, borda) if ultima else []
        saida, cortes = [], {x for m in minhas for x in m[:2]}
        contornos = {}                                       # AS.9z2: longarina → o contorno e as duas trocas de medida com a fachada
        for *_xz, ident in minhas:
            if ident in self._contornos:
                k, a, u = self._contornos[ident]
                xa, xb = (f.no_plano(a[0] + s * u[0], a[1] + s * u[1])[1 - eixo] for s in (0.0, 1.0))
                contornos[ident] = k, (lambda x, xa=xa, s=xb - xa: xa + s * x), (lambda x, xa=xa, s=xb - xa: (x - xa) / s)
        if minhas:                                          # entre dois cortes a cobertura é uma reta: a cota do meio é a média
            cortes |= {x for a in abertos for x in (a.x0, a.x1) if min(cortes) < x < max(cortes)}
            cortes |= {x for p, q in cobertura for x in (p[0], q[0]) if min(cortes) < x < max(cortes)}
            for k, para, de in contornos.values():           # na borda inclinada, fatias de até 0,50 m
                for a, b, p0, p1, a0, a1 in k.trechos:
                    fatias = math.ceil((b - a) / 0.5) if max(abs(p1 - p0), abs(a1 - a0)) > 1e-3 else 1
                    cortes |= {x for i in range(fatias + 1) if min(cortes) < (x := para(a + (b - a) * i / fatias)) < max(cortes)}
        cortes = sorted(cortes)
        for x0, x1 in zip(cortes, cortes[1:]):
            if x1 - x0 < 1e-3:
                continue
            aqui = sorted((z, i) for a, b, z, i in minhas if a <= (x0 + x1) / 2 <= b)
            vaos = [a for a in abertos if a.x0 <= (x0 + x1) / 2 <= a.x1]
            folhas, livres = [a for a in vaos if a.folha == FOLHA_EM_PE], [a for a in vaos if a.folha != FOLHA_EM_PE]

            def meio(z, v, folhas=folhas):
                """Até onde a longarina em `z` leva a telha, no rumo de `v`; a folha da porta chega a ela mesmo quando é mais alta."""
                ate = abs(v - z) <= SEM_LONGARINA or any(min(z, v) - 0.05 <= a.z0 and a.z1 <= max(z, v) + 0.05 for a in folhas)
                return (z + v) / 2 if ate else z
            juntas: list[tuple[float, str]] = []
            for z, i in aqui:
                if not juntas or z - juntas[-1][0] > 0.05:
                    juntas.append((z, i))
            for n, (z, i) in enumerate(juntas):
                abaixo = juntas[n - 1][0] if n else min(pe, z)
                acima = [juntas[n + 1][0]] if n + 1 < len(juntas) else [max(alto, z), *_cotas_em(cobertura, (x0 + x1) / 2, z)]
                z0, *z1s = (meio(z, v) for v in (abaixo, *acima))
                z1 = max(z1s)
                if i in contornos:                           # não passa do contorno, e na borda solta vai até ela
                    k, _para, de = contornos[i]
                    c0, c1 = k.pe(de((x0 + x1) / 2)), k.alto(de((x0 + x1) / 2))
                    z0 = c0 if n == 0 and c0 > pe + 0.05 else max(z0, c0)
                    z1 = c1 if n + 1 == len(juntas) and c1 < max(acima) - 0.05 else min(z1, c1)
                for a in livres:                             # o vão sem folha, ou com a folha apoiada nos lados
                    z0, z1 = (z0, min(z1, a.z0)) if z <= a.z0 + 0.05 else (max(z0, a.z1), z1) if z >= a.z1 - 0.05 else (z0, z1)
                z0, z1 = max(z0, f.z0), z1 if ultima else min(z1, f.z1)
                if ultima and z0 < f.z1 - 1e-6 < z1 - 1e-6:  # o que passa do último piso não tem contrário no arrasto: vai à parte
                    saida.append(_Area(tuple(longarinas[i]), z, x0, x1, f.z1, z1))
                    z1 = f.z1
                if z1 - z0 > 1e-6:
                    saida.append(_Area(tuple(longarinas[i]), z, x0, x1, z0, z1))
        return saida

    def _das_ombreiras(self, f: Faixa, eixo: int, lado: int, borda: float, a: _Aberto, prumos) -> list[_Area]:
        """Os dois lados da folha: as peças de pé em cada um. `x0` e `x1` são os do vão inteiro; cada lado leva meia largura."""
        saida, ultima = [], f.k == len(self.cotas) - 2
        for x in (a.x0, a.x1):
            perto = []
            for b, i, j in prumos:
                p = f.no_plano(*(sum(w) / 2 for w in zip(i[:2], j[:2])))
                if abs(p[1 - eixo] - x) <= ma.NO_APOIO + 0.05 and self._na_fachada(f, eixo, lado, borda, b.origem[0].elemento_id, [p]):
                    perto.append((abs(p[1 - eixo] - x), b, i, j))
            menor = min((p[0] for p in perto), default=0.0)
            barras = tuple(p[1:] for p in perto if p[0] <= menor + 0.05)
            if not barras:
                self.avisos.append(f"{a.nome}: falta a ombreira em que a folha se apoia, e o vento desse lado ficou de fora.")
                continue
            cotas = sorted({a.z0, a.z1, *(z for z in (f.z0, f.z1, *(p[2] for _b, i, j in barras for p in (i, j))) if a.z0 < z < a.z1)})
            for z0, z1 in zip(cotas, cotas[1:]):             # onde há duas ombreiras lado a lado, dividem
                aqui = tuple(x for x in barras if min(x[1][2], x[2][2]) < (z0 + z1) / 2 < max(x[1][2], x[2][2]))
                if aqui and z0 >= f.z0 - 1e-6 and (ultima or z1 <= f.z1 + 1e-6):
                    saida.append(_Area(aqui, (z0 + z1) / 2, a.x0, a.x1, z0, z1))
        return saida

    def _nas_ombreiras(self, f: Faixa, eixo: int, lados, coeficientes, base: float):
        """Como `_nas_longarinas`, na folha apoiada nos lados: em cada ombreira, meia largura do vão na altura dele."""
        for a in lados:
            if max(a.z0, base) >= a.z1 - 1e-6:
                continue
            q = pressao_dinamica(self.ed, (a.z1 if a.z0 >= f.z1 - 1e-6 else f.z1) - base, CLASSE_DA_VEDACAO)
            w = sum(c * (ate - de) for de, ate, c in coeficientes(a.x0, a.x1)) * q / 2 / len(a.barras)
            for b, pi, pj in a.barras if w else ():
                z0, z1 = max(a.z0, base, min(pi[2], pj[2])), min(a.z1, max(pi[2], pj[2]))
                if z1 - z0 < 1e-6:
                    continue
                comp, dz = math.dist(pi, pj), pj[2] - pi[2]
                xa, xb = sorted((z - pi[2]) / dz * comp for z in (z0, z1))
                yield replace(a, z=(z0 + z1) / 2), b, xa, xb, comp, w, f.no_plano(*pi[:2])[1 - eixo]

    def _cobertura_na_parede(self, f: Faixa, eixo: int, lado: int, borda: float) -> list:
        """[((x, z), (x, z))] das barras da cobertura no plano da parede, da esquerda para a direita."""
        saida = []
        for a, b in self._coberturas:
            p, q = f.no_plano(*a[:2]), f.no_plano(*b[:2])
            if abs(p[1 - eixo] - q[1 - eixo]) > 0.05 and max(abs(lado * w[eixo] - borda) for w in (p, q)) <= NA_FACHADA:
                saida.append(tuple(sorted(((p[1 - eixo], a[2]), (q[1 - eixo], b[2])))))
        return saida

    @staticmethod
    def _livres(f: Faixa, areas: list[_Area], de: float, ate: float):
        """[(x0, x1, z0, z1)] da faixa de parede entre `de` e `ate` que as longarinas não levam: vai direto ao pilar."""
        cortes = sorted({de, ate, *(x for a in areas for x in (a.x0, a.x1) if de < x < ate)})
        for x0, x1 in zip(cortes, cortes[1:]):
            z = f.z0
            for z0, z1 in sorted((a.z0, a.z1) for a in areas if a.x0 <= (x0 + x1) / 2 <= a.x1):
                if z0 - z > 1e-6:
                    yield x0, x1, z, min(z0, f.z1)
                z = max(z, z1)
            if f.z1 - z > 1e-6:
                yield x0, x1, z, f.z1

    def _nas_longarinas(self, f: Faixa, eixo: int, areas, coeficientes, base: float):
        """(área, barra, de, até, comprimento, kN/m para fora da parede, meio do trecho na fachada) de cada trecho de longarina.
        `coeficientes(x0, x1)`: [(de, até, coeficiente para fora)] ao longo da parede."""
        for a in areas:
            z0 = max(a.z0, base)
            if a.z1 - z0 < 1e-6:
                continue
            q = pressao_dinamica(self.ed, (a.z1 if a.z0 >= f.z1 - 1e-6 else f.z1) - base, CLASSE_DA_VEDACAO)
            for de, ate, coef in coeficientes(a.x0, a.x1):
                for b, pi, pj in a.barras:
                    ti, tj = (f.no_plano(p[0], p[1])[1 - eixo] for p in (pi, pj))
                    x0, x1 = max(de, min(ti, tj)), min(ate, max(ti, tj))
                    if x1 - x0 < 1e-6:
                        continue
                    comp = math.dist(pi, pj)
                    xa, xb = sorted((x - ti) / (tj - ti) * comp for x in (x0, x1))
                    yield a, b, xa, xb, comp, coef * q * (a.z1 - z0), (x0 + x1) / 2

    def _nas_pecas(self, f: Faixa, eixo: int, areas, lados, coeficientes, base: float):
        yield from self._nas_longarinas(f, eixo, areas, coeficientes, base)
        yield from self._nas_ombreiras(f, eixo, lados, coeficientes, base)

    def _paineis(self, f: Faixa, eixo: int, lado: int, prumo) -> list[_Painel]:
        por_pilar: dict[str, list] = {}
        for pilar, b, pi, pj in prumo:
            z0, z1 = sorted((pi[2], pj[2]))
            if min(z1, f.z1) - max(z0, f.z0) > 1e-3:
                por_pilar.setdefault(pilar, []).append((b, pi, pj))
        onde = {p: f.no_plano(*(sum(q[k] for _b, i, j in bs for q in (i, j)) / (2 * len(bs)) for k in (0, 1))) for p, bs in por_pilar.items()}
        if not onde:
            return []
        juntos: dict[str, list[str]] = {}
        for p in onde:
            if p in self._conjunto:
                juntos.setdefault(self._conjunto[p], []).append(p)
        dividem = dict.fromkeys(onde, 1)
        for nome, ps in juntos.items():
            borda = max(lado * onde[p][eixo] for p in ps)
            de_fora = [p for p in ps if lado * onde[p][eixo] > borda - 0.05]
            por_pilar[nome], dividem[nome] = [x for p in de_fora for x in por_pilar[p]], len(de_fora)
            onde[nome] = tuple(sum(onde[p][k] for p in de_fora) / len(de_fora) for k in (0, 1))
            for p in ps:
                del onde[p]
        fora = max(lado * w[eixo] for w in onde.values())
        meus = sorted((p for p, w in onde.items() if lado * w[eixo] >= fora - NA_FACHADA), key=lambda p: (onde[p][1 - eixo], onde[p][eixo], p))
        if len(meus) < 2:                                   # um pilar só não leva a fachada inteira
            return []
        s = [onde[p][1 - eixo] for p in meus]
        cortes = [f.lo[1 - eixo], *((x + y) / 2 for x, y in zip(s, s[1:])), f.hi[1 - eixo]]
        return [_Painel(tuple(por_pilar[p]), x, de, ate, dividem[p]) for p, x, de, ate in zip(meus, s, cortes, cortes[1:]) if ate - de > 1e-6]

    def cargas(self, nome: str, angulo: float, cpi: float, cota_inicial: float | None):
        """(CargaBarra, CargaConcentrada) do caso `nome`: a pressão nos pilares e o contrário da resultante nos nós dos pisos."""
        base = self.cotas[0] if cota_inicial is None else float(cota_inicial)
        q_barra: dict[tuple, list] = {}
        nos: dict[tuple, list] = {}
        for (f, eixo, lado, paineis), areas, lados, vazios in zip(self.fachadas, self.areas, self.lados, self.vazios):
            if f.z1 <= base + 1e-9:
                continue
            q = pressao_dinamica(self.ed, f.z1 - base)
            normal = tuple(lado * c for c in (f.u, f.v)[eixo])
            tangente = (f.u, f.v)[1 - eixo]
            partes = {f.k + 1: [0.0, 0.0], f.k: [0.0, 0.0]}             # piso → (força para fora, força × posição)
            for p, (de, ate, za, zb) in ((p, x) for p in paineis for x in self._livres(f, [*areas, *vazios], p.de, p.ate)):
                w = -(f.ce(angulo, eixo, lado, de, ate) - cpi) * q * (ate - de) / p.dividem         # kN/m para fora
                for b, pi, pj in p.barras:
                    z0, z1 = max(min(pi[2], pj[2]), za, base), min(max(pi[2], pj[2]), zb)
                    if z1 - z0 < 1e-6:
                        continue
                    comp, dz = math.dist(pi, pj), pj[2] - pi[2]
                    xa, xb = sorted((z - pi[2]) / dz * comp for z in (z0, z1))
                    trecho = None if xa < 1e-6 and xb > comp - 1e-6 else (ct.arred(xa), ct.arred(xb))
                    soma = q_barra.setdefault((b.id, trecho), [b, 0.0, 0.0])
                    soma[1] += w * normal[0]
                    soma[2] += w * normal[1]
                    forca, alto = w * (xb - xa), ((z0 + z1) / 2 - f.z0) / (f.z1 - f.z0)
                    for piso, parte in ((f.k + 1, alto), (f.k, 1.0 - alto)):
                        partes[piso][0] += forca * parte
                        partes[piso][1] += forca * parte * p.s
            coeficientes = [(x0, x1, cpi - ce) for x0, x1, ce in f.trechos_ce(angulo, eixo, lado)]
            for a, b, xa, xb, comp, w, s in self._nas_pecas(f, eixo, areas, lados, _no_trecho(coeficientes), base):
                trecho = None if xa < 1e-6 and xb > comp - 1e-6 else (ct.arred(xa), ct.arred(xb))
                soma = q_barra.setdefault((b.id, trecho), [b, 0.0, 0.0])
                soma[1] += w * normal[0]
                soma[2] += w * normal[1]
                if a.z0 < f.z1 - 1e-6:
                    forca, alto = w * (xb - xa), (a.z - f.z0) / (f.z1 - f.z0)
                    for piso, parte in ((f.k + 1, alto), (f.k, 1.0 - alto)):
                        partes[piso][0] += forca * parte
                        partes[piso][1] += forca * parte * s
            for piso, (forca, vezes_s) in partes.items():
                if abs(forca) < 1e-9:
                    continue
                aqui = self.nos[piso]
                pos = [n.x * tangente[0] + n.y * tangente[1] for n, _b, _x in aqui]
                divididas, sobra = vt.distribuir(pos, -forca, (f.lo[1 - eixo], f.hi[1 - eixo]), vezes_s / forca)
                mz = sobra * (tangente[0] * normal[1] - tangente[1] * normal[0]) / len(aqui)     # (posição · tangente) × (força · normal)
                for (n, b, x), g in zip(aqui, divididas):
                    soma = nos.setdefault(n.id, [b, x, 0.0, 0.0, 0.0])
                    soma[2] += g * normal[0]
                    soma[3] += g * normal[1]
                    soma[4] += mz
        uniformes = _uniformes(nome, q_barra)
        no_no = [ct.CargaConcentrada(ct.id_curto("CVN", nome, no), nome, b.id, ct.arred(x), (ct.arred(fx), ct.arred(fy), 0.0), (0.0, 0.0, ct.arred(m)),
                                     _origem(b)) for no, (b, x, fx, fy, m) in nos.items() if abs(fx) + abs(fy) + abs(m) > 1e-9]
        return uniformes, no_no

    def succao_local(self, nome: str, angulo: float, cota_inicial: float | None) -> list[ct.CargaBarra]:
        """O que a sucção dos cantos (Tabela 6, nota 4) acrescenta às longarinas das paredes paralelas ao vento, como nas terças (D-3110)."""
        base = self.cotas[0] if cota_inicial is None else float(cota_inicial)
        q_barra: dict[tuple, list] = {}
        for (f, eixo, lado, _paineis), areas, lados in zip(self.fachadas, self.areas, self.lados):
            ao_longo, sentido, _obliquo = f.direcao(angulo)
            if eixo == (0 if ao_longo else 1) or f.z1 <= base + 1e-9:
                continue
            cpe, y = vp.cpe_medio(f.a, f.b, f.h)
            do_vento = 1 - eixo
            faixa = (f.lo[do_vento], f.lo[do_vento] + y) if sentido > 0 else (f.hi[do_vento] - y, f.hi[do_vento])
            mais = [(max(x0, faixa[0]), min(x1, faixa[1]), max(0.0, ce - cpe)) for x0, x1, ce in f.trechos_ce(angulo, eixo, lado)]
            normal = tuple(lado * c for c in (f.u, f.v)[eixo])
            for _a, b, xa, xb, comp, w, _s in self._nas_pecas(f, eixo, areas, lados, _no_trecho(mais), base):
                trecho = None if xa < 1e-6 and xb > comp - 1e-6 else (ct.arred(xa), ct.arred(xb))
                soma = q_barra.setdefault((b.id, trecho), [b, 0.0, 0.0])
                soma[1] += w * normal[0]
                soma[2] += w * normal[1]
        return _uniformes(nome, q_barra)


def _cotas_em(cobertura: list, x: float, acima_de: float) -> list[float]:
    """A cota mais alta da cobertura em `x`, quando passa de `acima_de`."""
    zs = [z0 + (z1 - z0) * (x - x0) / (x1 - x0) for (x0, z0), (x1, z1) in cobertura if x0 <= x <= x1]
    return [z for z in (max(zs, default=acima_de),) if z > acima_de]


def _origem(b):
    return (replace(b.origem[0], papel="carga", motivo=VENTO_NA_PAREDE),)


def _uniformes(nome: str, q_barra: dict) -> list[ct.CargaBarra]:
    return [ct.CargaBarra(ct.id_curto("CVP", nome, bid, trecho), nome, bid, (ct.arred(x), ct.arred(y), 0.0), _origem(b), trecho)
            for (bid, trecho), (b, x, y) in q_barra.items() if abs(x) + abs(y) > 1e-9]


def _no_trecho(coeficientes):
    """`coeficientes`: [(de, até, valor)] da parede inteira → a função que os corta em [x0, x1]."""
    return lambda x0, x1: [(max(x0, a), min(x1, b), c) for a, b, c in coeficientes if min(x1, b) - max(x0, a) > 1e-6 and c]


def quadro(edificio) -> list[tuple[str, list[tuple[str, str]]]]:
    """[(paredes e pressão, [(direção do vento, coeficientes)])] para a tela e o relatório; as faixas iguais entram uma vez."""
    if not ligado(edificio):
        return []
    inst, vistas = edificio.instancias(), {}
    base = min((inst[0].cota if c.cota_inicial is None else c.cota_inicial for c in edificio.vento.casos), default=0.0) if inst else 0.0
    for f in paredes(edificio)[0]:
        vistas[(round(f.a, 1), round(f.b, 1), f.u)] = f              # a de cima, onde q é maior
    saida = []
    for f in vistas.values():
        q = pressao_dinamica(edificio, f.z1 - base)
        titulo = f"Paredes, {_n(f.a, 1)} × {_n(f.b, 1)} m, altura {_n(f.h, 1)} m: q = {_n(q, 2)} kN/m² no topo"
        por_texto: dict[str, list[str]] = {}
        for k in edificio.vento.casos:
            ao_longo, _s, _o = f.direcao(k.angulo)
            frente, tras = vp.frontais(ao_longo, f.a, f.b, f.h)
            lado, partes, x0 = f.a if ao_longo else f.b, [], 0.0
            for ate, ce in vp.laterais(ao_longo, f.a, f.b, f.h):
                x1 = min(ate, lado)
                if x1 > x0 + 1e-6:
                    partes.append(f"{_c(ce)} de {_n(x0, 1)} a {_n(x1, 1)} m")
                x0 = max(x0, x1)
            texto = f"{_c(frente)} a barlavento e {_c(tras)} a sotavento; paredes laterais: {'; '.join(partes)}"
            por_texto.setdefault(texto, []).append(f"{round(math.degrees(k.angulo), 6):g}°")
        saida.append((titulo, [(" e ".join(angulos), texto) for texto, angulos in por_texto.items()]))
    return saida
