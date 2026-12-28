"""As vigas e barras com pinos sob a laje de steel deck (AS.9g, D-3679; ao longo das nervuras, AS.9h, D-3800): a laje de cada lado, onde ficam os
pinos e a carga da concretagem. Sem Qt.

Tudo sai do modelo de agora, como as cargas de `cargas_steel_deck`: a macro da área guarda só o pino e o espaçamento. A conta é a de `aco.viga_mista`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

CABECAS = {0.0127: (0.0254, 0.0071), 0.0159: (0.0317, 0.0079), 0.01905: (0.0317, 0.0095)}        # m: diâmetro e altura da cabeça (AWS D1.1, tipo B)
ACO = 7850.0                 # kg/m³
NO_APOIO = 0.05              # m: a nervura a menos disto da ponta da viga não recebe pino
NA_LAJE = 0.15               # m: o contorno da laje pode parar na face da viga
SEM_LAJE = 0.30              # m: o que pode faltar de laje em cada ponta do vão (a folga da borda e a largura do pilar)
BORDA = 6                    # diâmetros do pino até a borda da laje (L.1.3.7)
LACO = 0.30                  # m: com a borda mais perto do que isto, armadura em laço
VINCO = 0.014                # m: meia largura da costura e do vinco no meio da onda baixa, onde não se solda pino (D-3801)
NO_NIVEL = 1.0               # m: da barra à cota do pavimento, para a laje dele poder se apoiar nela
ANEL = 0.004                 # m: a solda em volta do pino
OBRA = 1.0                   # kN/m², a sobrecarga da concretagem (N.4.1.3)


@dataclass(frozen=True)
class Onda:
    """As chapas entre `de` e `ate`, em t da face, com uma costura em `fase`."""
    de: float
    ate: float
    fase: float


@dataclass(frozen=True)
class Trecho:
    """Um trecho reto de viga ou barra sob uma área com pinos; abscissas em m no eixo da peça."""
    macro_id: str
    macro: str
    face: int
    pavimento_id: str
    apoio: fc.Apoio
    x0: float
    x1: float
    lados: tuple[float, float]                # m de laje até o meio do vão vizinho ou até a borda
    largura: float                            # m de laje cuja carga ela recebe
    chapa: float                              # kN/m
    concreto: float
    altura: float                             # da laje
    produto: str
    fck: float
    d: float
    hcs: float
    linha: int
    passo: float
    linhas: tuple[float, ...]                 # onde há pinos
    bordas: tuple[bool, bool] = (False, False)              # a laje da área acaba deste lado
    vaos: tuple[bool, bool] = (False, False)                # AS.9s: ou acaba num vão, que nenhuma área ao lado cobre
    mista: bool = True                        # falso: a área vizinha sem pinos, que só pesa na concretagem
    ao_longo: bool = False                    # a peça corre ao longo das nervuras
    desvios: tuple[float, ...] = ()           # só nela: m do eixo da peça a cada pino da linha
    chapas: tuple[Onda, ...] = ()             # só nela: as ondas em volta da peça, em t da face
    escorada: bool = False                    # AS.9l: a peça fica escorada até a cura

    @property
    def quantos(self) -> int:
        return len(self.linhas) * self.linha

    @property
    def pino(self) -> str:
        return descrever_pino(self.d, self.hcs)

    def pontos(self, face) -> list[tuple[float, float]]:
        """(t, s) de cada pino na face da área."""
        a = self.apoio
        onde = [(a.t0 + a.sentido * (x - a.x0), a.s + dx) for x in self.linhas for dx in self.na_secao]
        return [(t, s) for s, t in onde] if self.ao_longo else onde

    @property
    def na_secao(self) -> tuple[float, ...]:
        """m do eixo da peça a cada pino da linha."""
        return self.desvios if self.ao_longo else tuple(na_linha(self.d, self.linha))

    @property
    def alcance(self) -> float:
        """m do eixo da peça à face do pino mais de fora."""
        return max(map(abs, self.na_secao), default=0.0) + self.d / 2

    @property
    def igual(self) -> tuple:
        return self.altura, self.produto, self.d, self.hcs, self.linha, round(self.passo, 6), self.ao_longo


@dataclass(frozen=True)
class DoVao:
    """O que `aco.viga_mista.verificar` pede de um vão, com as abscissas a partir do começo dele; `motivo` quando a laje não serve."""
    laje: object = None
    linhas: tuple[float, ...] = ()
    obra: tuple = ()
    macro: str = ""
    motivo: str = ""
    borda: float = math.inf                   # m, do pino mais de fora à borda da laje
    escorada: bool = False


def na_linha(d: float, quantos: int) -> list[float]:
    """Os pinos de uma nervura, a 4 diâmetros um do outro, em volta do eixo da viga (L.4.3.4)."""
    return [4 * d * (k - (quantos - 1) / 2) for k in range(quantos)]


def descrever_pino(d: float, hcs: float) -> str:
    return f"Pino com cabeça ø{next(n for n, x in cj.PINOS.items() if x == d)} × {hcs * 1000:.0f} mm"


def massa_do_pino(d: float, hcs: float) -> float:
    cabeca, alta = CABECAS[d]
    return ACO * math.pi / 4 * (d * d * (hcs - alta) + cabeca * cabeca * alta)


def passo_da_nervura(produto: pr.Produto) -> float:
    return produto.util / max(1, round(produto.util / produto.passo))


def _nervuras(produto: pr.Produto, cada: int, t0: float, t1: float) -> list[float]:
    """O centro das nervuras com pinos entre t0 e t1, contadas do canto da área, onde começa a primeira chapa."""
    p = passo_da_nervura(produto) * cada
    return [k * p for k in range(int(t1 / p) + 1) if t0 + NO_APOIO < k * p < t1 - NO_APOIO]


def baixa(produto: pr.Produto) -> float:
    """m, a parte plana da onda baixa."""
    return passo_da_nervura(produto) - produto.crista - 2 * produto.rampa


def ondas_na_viga(edificio, macro, numero: int, a: fc.Apoio) -> list[Onda]:
    """As ondas em volta da peça `a`, que corre ao longo das chapas da face `numero` da macro."""
    areas = [(c.id, v, fs) for c, v, fs in csd.horizontais(edificio) if v["linha"] == pr.DECK]
    v, face = next((v, fs[numero]) for i, v, fs in areas if i == macro.id)
    return ondas(face, a, _como_esta(v, areas))


def _como_esta(v: dict, areas) -> list:
    """As faces das áreas com a mesma laje e os mesmos pinos de `v`: só nelas a onda continua a mesma e o pino da viga pode cair (D-3801)."""
    def chave(q: dict) -> tuple:
        return (pr.do_painel(q)[0].nome, *(q[k] for k in ("laje", "fck", "viga_mista", "conector_d", "conector_h", "conector_linha_ao_longo", "conector_ao_longo")))
    return [f for _c, q, fs in areas if chave(q) == chave(v) for f in fs]


def ondas(face, a: fc.Apoio, faces) -> list[Onda]:
    """As chapas dos dois lados da peça `a`, que corre ao longo delas: as da face e as das áreas vizinhas que correm no mesmo sentido, em t da face."""
    lt = float(face.regiao.bounds[2])
    saida = [Onda(0.0, lt, 0.0)]
    meio = face.no_espaco(0.0, (a.t0 + a.t1) / 2, 0.0)
    para_t = face.no_espaco(1.0, (a.t0 + a.t1) / 2, 0.0) - meio
    for outra in faces:
        if outra is face or not any((b.id, b.ocorrencia) == (a.id, a.ocorrencia) for b in outra.paralelas):
            continue
        t0, t1 = (float((outra.no_espaco(t, 0.0, 0.0) - meio) @ para_t) for t in (0.0, float(outra.regiao.bounds[2])))
        if min(t0, t1) > lt - fc.NA_LINHA or max(t0, t1) < fc.NA_LINHA:
            saida.append(Onda(min(t0, t1), max(t0, t1), t0))
    return saida


def nos_vales(produto: pr.Produto, chapas: list[Onda], t: float, d: float, quantos: int, meia: float) -> tuple[float, ...]:
    """Os desvios dos pinos da peça em `t`, o mais perto possível do eixo dela: na mesa, de meia largura `meia`, e na parte plana da onda baixa, ao lado
    da costura ou do vinco do meio. Vazio quando não cabem."""
    p, menor, maior = passo_da_nervura(produto), VINCO + ANEL + d / 2, baixa(produto) / 2 - ANEL - d / 2

    def serve(u: float) -> bool:
        x = t + u
        c = next((c for c in chapas if c.de + ANEL + d / 2 <= x + 1e-9 and x - 1e-9 <= c.ate - ANEL - d / 2), None)
        return c is not None and menor - 1e-9 <= abs((x - c.fase + p / 2) % p - p / 2) <= maior + 1e-9 and abs(u) + d / 2 <= meia + 1e-9
    grupo = na_linha(d, quantos)
    for k in range(round(1000 * meia) + 1):
        for lado in (1, -1):
            if all(serve(u + lado * k / 1000) for u in grupo):
                return tuple(u + lado * k / 1000 for u in grupo)
    return ()


def _espalhadas(x0: float, x1: float, passo: float) -> tuple[float, ...]:
    """As linhas de pinos entre x0 e x1, com a mesma sobra nas duas pontas."""
    livre = x1 - x0 - 2 * NO_APOIO
    if livre < 0:
        return ()
    n = int(livre / passo + 1e-6)
    return tuple((x0 + x1) / 2 + (k - n / 2) * passo for k in range(n + 1))


def meia_mesa(edificio, a: fc.Apoio) -> float:
    from estructo.modelo import perfis_metalicos as pf
    return pf.perfil(a.peca(edificio)[0].perfil).b / 2000


def _ao_longo(edificio, c, v: dict, n: int, face, todas, avisos: list) -> list[Trecho]:
    """As peças ao longo das nervuras. A carga da laje não vai direto a elas: chega pelas vigas que as nervuras atravessam."""
    from estructo.modelo import perfis_metalicos as pf
    produto, _variante = pr.do_painel(v)
    lt, quantos, d, saida = float(face.regiao.bounds[2]), v["conector_linha_ao_longo"], cj.PINOS[v["conector_d"]], []

    def juntas(a, b) -> bool:
        return min(a.t1, b.t1) - max(a.t0, b.t0) > fc.NA_LINHA
    for a in face.paralelas:
        na_mesma = [b for b in face.paralelas if b is not a and abs(b.s - a.s) <= fc.NA_LINHA and juntas(a, b)]
        if a.tipo != "Viga" and any(b.tipo == "Viga" for b in na_mesma):                       # duas peças na mesma linha: vale a viga
            continue
        t = min(max(a.s, 0.0), lt)
        outras = [min(max(b.s, 0.0), lt) - t for b in face.paralelas if abs(b.s - a.s) > fc.NA_LINHA and juntas(a, b)]
        antes, depois = max((x for x in outras if x < 0), default=None), min((x for x in outras if x > 0), default=None)
        inteiros = t if antes is None else -antes / 2, lt - t if depois is None else depois / 2
        lados = _ate_os_vaos(face, a, a.t0, a.t1, inteiros, True)
        no_vao = tuple(x < y - 1e-9 for x, y in zip(lados, inteiros))
        peca = a.peca(edificio)[0]
        com = bool(v["viga_mista"] and quantos)
        if com and not peca.perfil:
            avisos.append((c.id, f"{c.nome}: {a.nome} não é de aço e fica sem pinos"))
        com = com and bool(peca.perfil)
        chapas = ondas(face, a, todas) if com else []
        desvios = nos_vales(produto, chapas, a.s, d, quantos, pf.perfil(peca.perfil).b / 2000) if com else ()
        if com and not desvios:
            avisos.append((c.id, f"{c.nome}: {'o pino não cabe' if quantos == 1 else f'{quantos} pinos lado a lado não cabem'} na mesa de {a.nome} dentro da onda baixa "
                                 "da chapa, e a viga fica sem pinos; mude o canto da área ou a quantidade"))
        x0, x1 = a.no_eixo(a.t0, a.t1)
        saida.append(Trecho(c.id, c.nome, n, face.pavimento_id, a, x0, x1, lados, 0.0, 0.0, 0.0, v["laje"], produto.nome, v["fck"], d, v["conector_h"],
                            max(quantos, 1), v["conector_ao_longo"], _espalhadas(x0, x1, v["conector_ao_longo"]) if desvios else (), (antes is None, depois is None),
                            no_vao, com, True, desvios, tuple(chapas), bool(v["vigas_escoradas"])))
    return saida


def trechos(edificio, gama: float = csd.GAMA) -> tuple[list[Trecho], list[tuple[str, str]]]:
    """(os trechos com pinos, [(id da macro, a peça que os pinos não alcançam)])."""
    saida, avisos = [], []
    if not any(c.parametros.get("viga_mista") for c in edificio.conjuntos_metalicos):
        return saida, avisos
    areas = [x for x in csd.horizontais(edificio) if x[1]["linha"] == pr.DECK]
    for c, v, faces in areas:
        mista = v["viga_mista"]
        produto, _variante = pr.do_painel(v)
        q = csd.por_area(v, gama)
        for n, face in enumerate(faces):
            avisos += [(c.id, f"{c.nome}: {nome} é oblíqua às chapas e fica sem pinos") for nome in face.obliquas] if mista else []
            travessas = {id(a) for a in face.travessas}
            for f in csd.faixas(face):
                if len(f.apoios) < 2:
                    continue
                s = f.posicoes
                pontas = [0.0, *((a + b) / 2 for a, b in zip(s, s[1:])), f.comprimento]
                for i, (a, m) in enumerate(zip(f.apoios, csd.reacoes(s, f.comprimento))):
                    de, ate = max(f.t0, a.t0), min(f.t1, a.t1)
                    largura = m * f.largura / (ate - de)
                    x0, x1 = a.no_eixo(de, ate)
                    de_aco = mista and bool(a.peca(edificio)[0].perfil) and id(a) not in travessas          # a travessa do requadro só recebe a carga
                    if mista and not de_aco and id(a) not in travessas:
                        avisos.append((c.id, f"{c.nome}: {a.nome} não é de aço e fica sem pinos"))
                    # a borda da nervura do apoio: a ponta da peça, não o corte da faixa
                    em_t = [t for t in _nervuras(produto, v["conector_passo"], a.t0, a.t1) if de <= t < ate] if de_aco else []
                    inteiros = s[i] - pontas[i], pontas[i + 1] - s[i]
                    lados = _ate_os_vaos(face, a, de, ate, inteiros)
                    no_vao = [x < y - 1e-9 for x, y in zip(lados, inteiros)]
                    saida.append(Trecho(c.id, c.nome, n, face.pavimento_id, a, x0, x1, lados, largura, q.chapa * largura, q.concreto * largura,
                                        v["laje"], produto.nome, v["fck"], cj.PINOS[v["conector_d"]], v["conector_h"], v["conector_linha"],
                                        passo_da_nervura(produto) * v["conector_passo"], tuple(sorted(a.no_eixo(t, t)[0] for t in em_t)), (i == 0, i == len(s) - 1), tuple(no_vao), de_aco,
                                        escorada=bool(v["vigas_escoradas"])))
            saida += _ao_longo(edificio, c, v, n, face, _como_esta(v, areas), avisos)
    saida = _sem_repetir(_sem_os_dois_sentidos(saida))
    avisos += [(t.macro_id, f"{t.macro}: {t.linha} {'pino' if t.linha == 1 else 'pinos'} por nervura não {'cabe' if t.linha == 1 else 'cabem'} na mesa de {t.apoio.nome}")
               for t in saida if t.linhas and not cabe_na_mesa(edificio, t)]
    return saida, list(dict.fromkeys(avisos))


def cabe_na_mesa(edificio, t: Trecho) -> bool:
    """Os pinos da linha, com o fuste inteiro na mesa da peça."""
    return t.alcance <= meia_mesa(edificio, t.apoio) + 1e-6


def _sem_os_dois_sentidos(todos: list[Trecho]) -> list[Trecho]:
    """A viga que uma área atravessa e outra acompanha: valem os pinos da que a atravessa (D-3801)."""
    cruzam: dict[tuple, list[Trecho]] = {}
    for t in todos:
        if t.linhas and not t.ao_longo:
            cruzam.setdefault((t.apoio.tipo, t.apoio.id, t.apoio.ocorrencia), []).append(t)

    def cruzada(t: Trecho) -> bool:
        return any(min(o.x1, t.x1) - max(o.x0, t.x0) > fc.NA_LINHA for o in cruzam.get((t.apoio.tipo, t.apoio.id, t.apoio.ocorrencia), ()))
    # a laje da que acompanha continua ali, como a de uma área sem pinos
    return [replace(t, linhas=(), desvios=(), chapas=(), mista=False) if t.ao_longo and cruzada(t) else t for t in todos]


def _ate_os_vaos(face, a, de: float, ate: float, lados, ao_longo: bool = False) -> tuple[float, float]:
    """AS.9s: a laje que conta de cada lado da viga não passa do vão que há naquele trecho dela, com ou sem requadro. `ao_longo`: a viga corre no sentido das nervuras."""
    antes, depois = lados
    for x in face.domos:
        (p0, p1), (r0, r1) = ((x.s0, x.s1), (x.t0, x.t1)) if ao_longo else ((x.t0, x.t1), (x.s0, x.s1))          # no sentido da viga e de través a ela
        if min(p1, ate) - max(p0, de) > 1e-6:
            if r1 <= a.s + fc.NA_LINHA:
                antes = min(antes, max(0.0, a.s - r1))
            else:
                depois = min(depois, max(0.0, r0 - a.s))
    return antes, depois


def _sem_repetir(todos: list[Trecho]) -> list[Trecho]:
    """Duas áreas que se encontram numa viga: os pinos são os da primeira."""
    donos: dict[tuple, list[Trecho]] = {}
    saida = []
    for t in todos:
        antes = donos.setdefault((t.apoio.tipo, t.apoio.id, t.apoio.ocorrencia), [])
        outros = [o for o in antes if o.linhas and (o.macro_id, o.face) != (t.macro_id, t.face)]
        antes.append(t)
        saida.append(replace(t, linhas=tuple(x for x in t.linhas if not any(o.x0 - 1e-6 <= x <= o.x1 + 1e-6 for o in outros))) if outros else t)
    return saida


def por_peca(edificio, gama: float = csd.GAMA) -> dict[tuple[str, int], list[Trecho]]:
    saida: dict[tuple[str, int], list[Trecho]] = {}
    for t in trechos(edificio, gama)[0]:
        saida.setdefault((t.apoio.id, t.apoio.ocorrencia), []).append(t)
    return saida


def do_vao(da_peca: list[Trecho], a: float, b: float, positivo: float = 1.0) -> DoVao:
    """O vão de `a` a `b` do eixo da peça. `positivo`: a parte dele com momento positivo, de que sai a largura efetiva (L.2.2.2)."""
    from estructo.aco.viga_mista import Laje
    oitavo = positivo * (b - a) / 8
    dele = [t for t in da_peca if min(t.x1, b) - max(t.x0, a) > 1e-3]
    todos, dele = dele, [t for t in dele if t.mista]
    if not dele:
        return DoVao()
    macro = ", ".join(dict.fromkeys(t.macro for t in dele))
    marcas = sorted({a, b, *(min(max(x, a), b) for t in dele for x in (t.x0, t.x1))})
    larguras, falta, borda = [], [], math.inf
    for x0, x1 in zip(marcas, marcas[1:]):
        aqui = [t for t in dele if t.x0 <= (x0 + x1) / 2 <= t.x1]
        if aqui:
            if len([t for t in todos if t.x0 <= (x0 + x1) / 2 <= t.x1]) == 1:                 # com outra área ao lado a laje segue
                borda = min([borda, *(x for x, acaba in zip(aqui[0].lados, aqui[0].bordas) if acaba)])
            borda = min([borda, *(x for t in aqui for x, acaba in zip(t.lados, t.vaos) if acaba)])
            larguras.append((min(oitavo, sum(t.lados[0] for t in aqui)), min(oitavo, sum(t.lados[1] for t in aqui))) if len(aqui) == 1 else
                            _dos_dois_lados(aqui, oitavo))
        else:
            falta.append((x0, x1))
    if any(x1 - x0 > SEM_LAJE + 1e-6 or (x0 > a + 1e-6 and x1 < b - 1e-6) for x0, x1 in falta):
        sem_pinos = all(any(t.x0 - 1e-6 <= x0 and x1 <= t.x1 + 1e-6 for t in todos) for x0, x1 in falta)
        return DoVao(macro=macro, motivo="os pinos não cobrem o vão inteiro" if sem_pinos else "a laje não cobre o vão inteiro")
    if len({t.igual for t in dele}) > 1:
        return DoVao(macro=macro, motivo="as áreas têm laje ou pinos diferentes ao longo do vão")
    if dele[0].ao_longo and not any(t.linhas for t in dele):
        return DoVao(macro=macro, motivo="os pinos não cabem na mesa dentro da onda baixa da chapa")
    menor, t = min(larguras, key=sum), dele[0]
    if sum(menor) < 1e-6:
        return DoVao(macro=macro, motivo="não há laje ao lado da viga")
    borda -= max(abs(x) for y in dele for x in y.na_secao)
    if borda < BORDA * t.d - 1e-6:                                            # L.1.3.7
        return DoVao(macro=macro, motivo=f"a borda da laje fica a menos de 6 diâmetros do pino ({600 * t.d:.1f} cm); leve a área para além da viga".replace(".", ","))
    produto = pr.produtos()[t.produto]
    laje = Laje(b=sum(menor), tc=t.altura - produto.altura, hf=produto.altura, fck=min(x.fck for x in dele), hef=t.altura - produto.concreto,
                assimetria=2 * max(menor) / sum(menor), nervura=passo_da_nervura(produto) - produto.crista - produto.rampa, d=t.d, hcs=t.hcs, linha=t.linha,
                passo=t.passo, ao_longo=t.ao_longo, alcance=max(y.alcance for y in dele))
    return DoVao(laje, tuple(sorted(x - a for y in dele for x in y.linhas if a + NO_APOIO <= x <= b - NO_APOIO)), da_obra(da_peca, a, b), macro, borda=borda, escorada=all(t.escorada for t in dele))


def da_obra(da_peca: list[Trecho], a: float, b: float) -> tuple:
    """O que a laje põe no vão de `a` a `b` na concretagem, em `aco.viga_mista.Obra`."""
    from estructo.aco.viga_mista import Obra
    return tuple(Obra(max(t.x0, a) - a, min(t.x1, b) - a, t.chapa, t.concreto, OBRA * t.largura) for t in da_peca if t.largura and min(t.x1, b) - max(t.x0, a) > 1e-3)


def laje_de_concreto(edificio, elemento, pontos) -> bool:
    """Há laje do lançamento de concreto apoiada na peça, com o eixo em `pontos`: o peso dela na concretagem não se separa. A barra não é de um
    pavimento só: contam as lajes dos pavimentos a menos de `NO_NIVEL` dela."""
    from shapely.geometry import LineString, Polygon
    from estructo.modelo.niveis import cota_da_planta, repeticoes
    z = sum(p[2] for p in pontos) / len(pontos)
    delas = [p for p in edificio.pavimentos if any(v.id == elemento.id for v in p.vigas)] or [
        p for p in edificio.pavimentos if any(abs(cota_da_planta(edificio, p.id, k) - z) < NO_NIVEL for k in range(1, repeticoes(p) + 1))]
    lajes = [x for p in delas for x in p.lajes if len(x.contorno) > 2]
    if not lajes:
        return False
    linha = LineString([p[:2] for p in pontos])
    return any(Polygon(x.contorno).buffer(NA_LAJE).intersection(linha).length > SEM_LAJE for x in lajes)


def _dos_dois_lados(aqui: list[Trecho], oitavo: float) -> tuple[float, float]:
    """Áreas que se encontram na viga: cada uma cobre um lado, seja qual for o sentido das chapas dela."""
    maiores = sorted((x for t in aqui for x in t.lados if x > 1e-6), reverse=True)[:2]
    lados = [min(oitavo, x) for x in (*maiores, 0.0, 0.0)[:2]]
    return lados[0], lados[1]


def assinatura(edificio) -> list:
    """Os números da verificação, para as assinaturas do processamento."""
    linhas = sorted(([t.apoio.id, t.apoio.ocorrencia, t.produto, t.linha, t.mista, t.ao_longo, *t.bordas, *(round(x, 6) for x in (
        t.x0, t.x1, *t.lados, t.largura, t.chapa, t.concreto, t.altura, t.fck, t.d, t.hcs, t.passo, *t.linhas, *t.desvios))], t.escorada) for t in trechos(edificio)[0])
    return [[*q, "escorada"] if escorada else q for q, escorada in linhas]
