"""VI.10e8 (D-3000 a D-3004): os dois lances lisos e o patamar que só eles sustentam, calculados e armados juntos. Sem Qt.

O patamar de nível auxiliar sem viga, pilar nem laje que o apoie (`analitico.escadas.patamares_soltos`, D-1428) fica fora da grelha e
nenhuma planta de lajes o arma. Decisão do Eng. Rodrigo (25/12/2026): ele sai no detalhe da escada, com os lances que o sustentam. Os
três viram uma escada em L ou em U do motor em cascas (`escadas_especiais`), com o cálculo e o desenho da escada que gira (D-2726 a
D-2802) e com o patamar na espessura dele.

Geometria (D-3000): cada lance liso do modelo tem n espelhos e n − 1 pisos. O primeiro vai do pé à borda do patamar; o segundo, da borda
do patamar ao apoio de cima. No corte, o último piso do primeiro já é o patamar e o do segundo, a chegada.
"""
from __future__ import annotations

import math
from dataclasses import astuple, dataclass, replace
from functools import lru_cache

from estructo.analitico import escadas as ae
from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_modelo as em
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.escadas_especiais import no_modelo as nm
from estructo.modelo import desnivel_do_nivel
from estructo.modelo import escadas as es
from estructo.unidades import KN_POR_TF

TOL = 0.02                       # m: pontas e bordas que contam como encostadas (a do `patamares_soltos`)
TOL_LARGURA = 0.05               # m entre a borda do patamar e a do lance que ainda contam como a mesma
LARGURA_A_MAIS = 0.11            # m do lance fora da largura do cálculo (lance torto no lançamento); a carga dele entra (D-3001)
LARGURA_A_MENOS = 0.01           # m que faltam no lance para a largura do cálculo
TOL_ANGULO = math.radians(2.0)   # entre o lance e os lados do patamar
SOBRA = 0.15                     # m além dos pisos que o lance lançado pode ter; fica no apoio
TOL_DEGRAU = 0.002               # m entre os espelhos dos dois lances


class SemConjunto(ValueError):
    """O patamar solto não forma, com os lances, uma escada em L ou em U que o motor calcule; a mensagem vai para os avisos."""


@dataclass(frozen=True)
class Conjunto:
    """Dois lances e o patamar. `pavimento` é o do patamar, onde o detalhe sai; `pavimentos`, os dos lances."""
    pavimento: object
    laje: object
    lances: tuple                # (o que chega no patamar, o que sai dele)
    pavimentos: tuple
    escada: an.EscadaEspecial    # sem as cargas nem os apoios
    direita: bool
    pe: tuple[float, float]      # m, na planta: o pé do primeiro lance, no eixo
    sentido: tuple[float, float]             # unitário, da subida do primeiro lance
    chegada: tuple[float, float]             # m: o fim do segundo lance, no eixo (o último espelho)
    sentido_2: tuple[float, float]
    sobras: tuple[float, float] = (0.0, 0.0)              # m que os dois lances lançados têm além dos pisos, na ponta de fora

    @property
    def nome(self) -> str:
        return f"{self.lances[0].nome}/{self.lances[1].nome} E PATAMAR {self.laje.nome}"

    @property
    def ids(self) -> tuple[str, str]:
        return tuple(e.id for e in self.lances)


# ---------------------------------------------------------------------------------------------------------- o conjunto
def _cruz(a, b) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _retangulo(contorno, u, nome: str) -> tuple[float, float, float, float]:
    """(s0, s1, t0, t1) do patamar nos eixos `u` e à esquerda dele. O contorno importado com só metade do retângulo (um triângulo
    retângulo, D-1428) vale pelo retângulo inteiro."""
    from estructo.geometria import poligonos as pg
    ss = [x * u[0] + y * u[1] for x, y in contorno]
    ts = [-x * u[1] + y * u[0] for x, y in contorno]
    s0, s1, t0, t1 = min(ss), max(ss), min(ts), max(ts)
    cheio, area = (s1 - s0) * (t1 - t0), abs(pg.area(contorno))
    if abs(area - cheio) > TOL * (s1 - s0 + t1 - t0) and not (len(contorno) == 3 and abs(area - cheio / 2) <= 0.02 * cheio):
        raise SemConjunto(f"o contorno de {nome} não é um retângulo nos eixos dos lances")
    return s0, s1, t0, t1


def _faixa(e, u, patamar: tuple[float, float]) -> tuple[float, float]:
    """O que a largura do lance ocupa na perpendicular de `u`, ao longo dele todo, sem passar do patamar."""
    centros = [-x * u[1] + y * u[0] for x, y in e.pontos]
    meia = float(e.largura) / 2
    return max(max(centros) - meia, patamar[0]), min(min(centros) + meia, patamar[1])


def _conferir_largura(lances, *faixas) -> None:
    for e, (y0, y1) in zip(lances, faixas):
        if y1 - y0 - float(e.largura) > LARGURA_A_MENOS:
            raise SemConjunto(f"{e.nome}, com {100 * e.largura:.0f} cm, é mais estreito que os {100 * (y1 - y0):.0f} cm do patamar em que chega")
        if float(e.largura) - (y1 - y0) > LARGURA_A_MAIS:
            raise SemConjunto(f"{e.nome}, com {100 * e.largura:.0f} cm, só tem {100 * (y1 - y0):.0f} cm do patamar para chegar")


def _so_carga_por_area(pav, laje) -> None:
    from estructo.geometria import poligonos as pg
    contorno = [tuple(map(float, q)) for q in laje.contorno]
    pontuais = [x for x in getattr(pav, "cargas_pontuais", None) or () if any(x.permanente) or any(x.variavel)]
    if any(float(x.valor) for x in laje.cargas_lineares or ()) or any(pg.ponto_no_poligono(x.ponto, contorno) != pg.FORA for x in pontuais):
        raise SemConjunto("há carga linear ou concentrada nele, que o cálculo em conjunto não considera")


def _montar(edificio, pav, laje, chegam) -> Conjunto:
    from estructo.modelo import pavimento_tipo as pt
    laje = pt.ler(laje, pav.id, 1)
    _so_carga_por_area(pav, laje)
    if len(chegam) != 2:
        raise SemConjunto(f"{len(chegam)} lances chegam nele; o cálculo em conjunto é para dois")
    if sorted(p.ponta for p in chegam) != ["pé", "topo"]:
        raise SemConjunto("os dois lances sobem dele ou descem dele")
    chegam = sorted(chegam, key=lambda p: p.ponta, reverse=True)
    pavs, lances = [], []
    for p in chegam:
        q = next(x for x in edificio.pavimentos if x.id == p.pavimento_id)
        pavs.append(q)
        lances.append(pt.ler(next(e for e in q.escadas if e.id == p.escada_id), q.id, p.ocorrencia))
    a, b = lances
    if any(es.tipo(e) != "Lisa" for e in lances):
        raise SemConjunto("os lances não são de escada lisa")
    if any(max(1, int(q.repeticoes or 1)) != max(1, int(pav.repeticoes or 1)) for q in pavs):
        raise SemConjunto("os lances são de pavimentos com repetições diferentes")
    if abs(float(a.espessura) - float(b.espessura)) > 1e-4:
        raise SemConjunto("os lances têm espessuras diferentes")
    n = [round((float(e.desnivel_inicio) - float(e.desnivel_fim)) / float(e.espelho)) for e in lances]
    if min(n) < 2:
        raise SemConjunto("há lance com menos de dois degraus")
    if abs(float(a.espelho) - float(b.espelho)) > TOL_DEGRAU:
        raise SemConjunto("os degraus dos dois lances têm espelhos diferentes")
    # a cota de cada ponta sai do modelo: o espelho médio leva do pé à chegada
    subida = sum(float(e.desnivel_inicio) - float(e.desnivel_fim) for e in lances)
    contorno = [tuple(map(float, q)) for q in laje.contorno]
    # os eixos são os do patamar, no lado mais perto do sentido do primeiro lance
    u = es.direcao(a)
    lado = min(((q[0] - p[0], q[1] - p[1]) for p, q in zip(contorno, contorno[1:] + contorno[:1]) if math.dist(p, q) > TOL),
               key=lambda v: min(abs(math.remainder(math.atan2(v[1], v[0]) - math.atan2(u[1], u[0]), math.pi / 2)), 9.0))
    giro = math.remainder(math.atan2(lado[1], lado[0]) - math.atan2(u[1], u[0]), math.pi / 2)
    if abs(giro) > TOL_ANGULO:
        raise SemConjunto(f"{a.nome} não chega na perpendicular de {laje.nome}")
    ang = math.atan2(u[1], u[0]) + giro
    u, v = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))

    def local(q):
        return q[0] * u[0] + q[1] * u[1], q[0] * v[0] + q[1] * v[1]
    s0, s1, t0, t1 = _retangulo(contorno, u, laje.nome)
    ub = es.direcao(b)
    desvio = math.atan2(_cruz(u, ub), u[0] * ub[0] + u[1] * ub[1])
    em_u = abs(abs(desvio) - math.pi) <= TOL_ANGULO
    if not em_u and abs(abs(desvio) - math.pi / 2) > TOL_ANGULO:
        raise SemConjunto("os lances seguem no mesmo sentido ou em ângulo: não formam um L nem um U")
    fa = _faixa(a, u, (t0, t1))
    if abs(local(a.pontos[1])[0] - s0) > TOL:
        raise SemConjunto(f"{a.nome} não termina na borda de {laje.nome}")
    L = [local(a.pontos[1])[0] - local(a.pontos[0])[0]]
    if em_u:
        fb, u2 = _faixa(b, u, (t0, t1)), (-u[0], -u[1])
        if abs(local(b.pontos[0])[0] - s0) > TOL:
            raise SemConjunto(f"{b.nome} não sai da mesma borda de {laje.nome}")
        L.append(local(b.pontos[0])[0] - local(b.pontos[1])[0])
        direita = sum(fb) < sum(fa)
        baixo, alto = (fb, fa) if direita else (fa, fb)
        if baixo[1] > alto[0]:                             # sobrepostos no lançamento: cada um até o meio
            meio = (baixo[1] + alto[0]) / 2
            baixo, alto = (baixo[0], meio), (meio, alto[1])
        if max(baixo[0] - t0, t1 - alto[1]) > TOL_LARGURA:
            raise SemConjunto(f"{laje.nome} passa da largura dos lances")
        baixo, alto = (t0, baixo[1]), (alto[0], t1)
        fa, fb = (alto, baixo) if direita else (baixo, alto)
        vao, eixo2 = alto[0] - baixo[1], (s0, sum(fb) / 2)
    else:
        direita = desvio < 0
        u2, borda = ((-v[0], -v[1]), t0) if direita else (v, t1)
        cs = [local(q)[0] for q in b.pontos]
        meia = float(b.largura) / 2
        fb = max(max(cs) - meia, s0), min(min(cs) + meia, s1)
        if abs(local(b.pontos[0])[1] - borda) > TOL:
            raise SemConjunto(f"{b.nome} não sai da borda de {laje.nome}")
        L.append(abs(local(b.pontos[1])[1] - borda))
        if max(fa[0] - t0, t1 - fa[1], fb[0] - s0, s1 - fb[1]) > TOL_LARGURA:
            raise SemConjunto(f"{laje.nome} passa da largura dos lances")
        fa, fb, vao, eixo2 = (t0, t1), (s0, s1), 0.0, ((s0 + s1) / 2, borda)
    _conferir_largura(lances, fa, fb)
    larguras = fa[1] - fa[0], fb[1] - fb[0]
    if min(larguras) < 0.40:
        raise SemConjunto("os lances não cabem na largura dele")
    p = _piso(L, n, lances, laje)
    e = an.EscadaEspecial("Em U" if em_u else "Em L", round(larguras[0], 4), float(a.espessura), p, subida / sum(n), n[0], degraus_2=n[1],
                          patamar=round(s1 - s0, 4) if em_u else 0.0, vao_central=round(max(vao, 0.0), 4) if em_u else 0.0,
                          espessura_patamar=float(laje.espessura), degrau_no_patamar=True,
                          largura_2=round(larguras[1], 4) if abs(larguras[1] - larguras[0]) > 1e-3 else 0.0)

    def planta(s, t):
        return s * u[0] + t * v[0], s * u[1] + t * v[1]
    ini = planta(*eixo2)
    return Conjunto(pav, laje, (a, b), tuple(pavs), e, direita, planta(s0 - e.planta_1, sum(fa) / 2), u,
                    (ini[0] + e.planta_2 * u2[0], ini[1] + e.planta_2 * u2[1]), u2,
                    (L[0] - e.planta_1, L[1] - e.planta_2))


def _piso(L, n, lances, laje) -> float:
    """O piso do modelo, com o que sobrar do comprimento lançado dentro do apoio; se os pisos não couberem, o médio."""
    p = min(float(e.piso) for e in lances)
    if max(float(e.piso) for e in lances) - p <= TOL_DEGRAU and all(-0.01 <= c - (k - 1) * p <= SOBRA for c, k in zip(L, n)):
        return p
    p = sum(L) / (sum(n) - 2)
    if any(abs(c - (k - 1) * p) > TOL for c, k in zip(L, n)):
        raise SemConjunto(f"os degraus dos lances não dão o mesmo piso até {laje.nome}")
    return p


def conjuntos(edificio) -> tuple[list[Conjunto], list[tuple]]:
    """(conjuntos, [(pavimento, laje, motivo)] dos patamares soltos que ficam sem armadura), na primeira ocorrência de cada pavimento."""
    from estructo.modelo import pavimento_tipo as pt
    feitos, sem, pontas = [], [], None
    vezes: dict[str, int] = {}                  # patamares soltos em que cada lance chega
    for pav in edificio.pavimentos:
        if not getattr(pav, "escadas", None) or not getattr(pav, "niveis_auxiliares", None):
            continue
        soltos = ae.patamares_soltos(edificio, pav.id, 1)
        if not soltos:
            continue
        cota = next(i.cota for i in edificio.instancias_de(pav.id) if i.indice == 1)
        pontas = ae.pontas(edificio, pelos_patamares=False) if pontas is None else pontas
        for laje in pav.lajes:
            if laje.id not in soltos:
                continue
            z = cota - desnivel_do_nivel(pav, soltos[laje.id])
            contorno = [tuple(map(float, q)) for q in pt.ler(laje, pav.id, 1).contorno]
            chegam = [p for p in pontas if not p.especial and not p.rampa and abs(p.z - z) <= ae.TOL_PATAMAR_Z
                      and ae._dist_poligono(contorno, list(p.pontos)) <= ae.TOL_PATAMAR]
            for i in {p.escada_id for p in chegam}:
                vezes[i] = vezes.get(i, 0) + 1
            try:
                feitos.append(_montar(edificio, pav, laje, chegam))
            except SemConjunto as erro:
                sem.append((pav, laje, str(erro)))
    # o lance entre dois patamares soltos: numa das pontas o apoio dele é o outro patamar, armado ou não
    repetidos = [c for c in feitos if any(vezes[i] > 1 for i in c.ids)]
    sem += [(c.pavimento, c.laje, "um dos lances chega também em outro patamar sem apoio") for c in repetidos]
    return [c for c in feitos if c not in repetidos], sem


def detalhados(edificio, inclinada: bool = False) -> tuple[list[Conjunto], list[tuple], dict]:
    """(conjuntos com detalhe, [(pavimento, laje, motivo)] dos patamares que ficam sem, {id do patamar: (documento, avisos)}). O conjunto
    que o cálculo não fecha sai da lista: os lances dele seguem com os detalhes de antes."""
    feitos, sem = conjuntos(edificio)
    docs = {}
    for c in feitos:
        try:
            docs[c.laje.id] = documento(edificio, c, inclinada)
        except SemConjunto as erro:
            sem.append((c.pavimento, c.laje, str(erro)))
    return [c for c in feitos if c.laje.id in docs], sem, docs


def da_escada(edificio, escada_id: str) -> Conjunto | None:
    return next((c for c in conjuntos(edificio)[0] if escada_id in c.ids), None)


# -------------------------------------------------------------------------------------------------------- cargas e apoios
def dados(edificio, c: Conjunto, inclinada: bool = False) -> tuple[an.EscadaEspecial, di.Parametros, list[str]]:
    """A escada com as cargas, os parâmetros do cálculo e os avisos. Os dois lances com a mesma carga, a maior deles; o patamar com a
    dele."""
    from estructo.aplicacoes import escada_lisa as el
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.fundacoes.blocos.fissuracao import wk_limite
    avisos, cargas = [], []
    for peca in (*c.lances, c.laje):
        if peca.cargas:
            cargas.append(nm.cargas_por_area(peca, inclinada) if peca is not c.laje else _por_area(peca))
        else:
            cargas.append((edim.REVESTIMENTO_PADRAO, edim.ACIDENTAL_PADRAO))
            avisos.append(f"{c.nome}: {peca.nome} sem carga lançada; adotados {edim.REVESTIMENTO_PADRAO:g} kN/m² de revestimento e "
                          f"{edim.ACIDENTAL_PADRAO:g} kN/m² de acidental")
    *dos_lances, (gp, qp) = cargas
    dos_lances = [_da_largura_toda(c, k, carga, avisos) for k, carga in enumerate(dos_lances)]
    g, q = (max(x[k] for x in dos_lances) for k in (0, 1))
    if any(abs(a - b) > 0.01 for a, b in zip(*dos_lances)):
        avisos.append(f"{c.nome}: cargas diferentes nos dois lances; o cálculo usa a maior nos dois")

    def ligacao(e, extremo):
        return "Engastado" if any(a.extremo == extremo and a.ligacao == "Engastada" for a in e.apoios or ()) else "Apoiado"
    pavs = {id(p): p for p in (c.pavimento, *c.pavimentos)}.values()
    return (replace(c.escada, revestimento=g, acidental=q, revestimento_patamar=gp, acidental_patamar=qp,
                    fck=min(float(edificio.fck_do_pavimento(p)) for p in pavs),
                    apoio_pe=ligacao(c.lances[0], "Início"), apoio_topo=ligacao(c.lances[1], "Fim")),
            di.Parametros(cobrimento=el.cobrimento_da_escada(edificio), wk_limite=wk_limite(edificio.caa_projeto)), avisos)


def _da_largura_toda(c: Conjunto, k: int, carga: tuple[float, float], avisos: list) -> tuple[float, float]:
    """(g, q) do lance `k` com a carga e o peso próprio da faixa lançada que passa da largura do cálculo (D-3001)."""
    e, lance = c.escada, c.lances[k]
    b, vao, n = (e.b2, e.planta_2, e.degraus_2) if k else (e.largura, e.planta_1, e.degraus)
    x = float(lance.largura) / b
    if float(lance.largura) - b <= TOL:
        return carga
    avisos.append(f"{c.nome}: {lance.nome} tem {100 * lance.largura:.0f} cm e chega em {100 * b:.0f} cm do patamar; armado nessa largura, com a "
                  "carga da largura toda")
    peso = an.GAMA * (e.espessura * math.hypot(1.0, n * e.espelho / vao) + e.espelho / 2)
    return x * carga[0] + (x - 1.0) * peso, x * carga[1]


def _por_area(laje) -> tuple[float, float]:
    g = sum(float(x.valor) for x in laje.cargas if x.natureza == "Permanente")
    return g, sum(float(x.valor) for x in laje.cargas) - g


def apoios(edificio, c: Conjunto, e: an.EscadaEspecial) -> tuple[ea.Apoio, ea.Apoio, list[str]]:
    """(pé, topo, avisos). Primeiro os apoios lançados na ponta; sem eles, a viga ou a laje do piso que a ponta encontra. `SemConjunto`:
    a sobra do lance lançado não está em cima de nenhum apoio, e o vão calculado seria menor que o real."""
    u = math.hypot(1.0, e.espelho / e.piso)
    menor = min(e.planta_1, e.planta_2)
    saida, avisos = [], []
    pontas = (("Início", "pé", c.pe, (-c.sentido[0], -c.sentido[1]), e.largura, 0.0),
              ("Fim", "topo", c.chegada, c.sentido_2, e.b2, e.piso))
    for (extremo, ponta, origem, fora, largura, dentro), lance, pav, sobra in zip(pontas, c.lances, c.pavimentos, c.sobras):
        # a altura do piso da ponta ao fundo do lance; no topo, mais o último espelho
        fundo = e.espessura * u + (e.espelho if extremo == "Fim" else 0.0)
        lancados = [a for a in (eap._localizar(edificio, x.elemento_id) for x in lance.apoios or () if x.extremo == extremo) if a]
        ap, motivo = None, ""
        for achados in (lancados, _do_piso(edificio, pav, lance, extremo)):
            if achados and ap is None:
                ap, porque = em.medir_apoio(edificio, pav, achados, origem, fora, largura, menor, fundo, ponta)
                motivo = motivo or porque
        if ap is None and sobra > TOL:
            raise SemConjunto(f"{lance.nome} tem {100 * sobra:.0f} cm além dos pisos no {ponta}, fora do apoio")
        if ap is None:
            ap = ea.APOIO_LAJE
            avisos.append(f"{c.nome}: {motivo or f'o {ponta} não encontra viga nem laje no piso dele'}; detalhe com viga de "
                          f"{100 * ap.largura:g} × {100 * ap.altura:g} cm ali, confira")
        # o último piso do segundo lance já é a chegada: o corte passa `piso` para dentro do apoio
        ap = replace(ap, largura=ap.largura + (dentro if ap.laje else 0.0), dentro=ap.dentro + dentro)
        saida.append(ap)
    return saida[0], saida[1], avisos


def _do_piso(edificio, pavimento, lance, extremo: str) -> list:
    """As vigas e as lajes do nível do piso da ponta, como `escada_apoios._localizar` as devolve."""
    pav_id = eap._pavimento_do_piso(edificio, pavimento, lance, extremo)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return []
    return [(tipo, pav.id, i, o) for tipo, lista in (("Viga", pav.vigas), ("Laje", pav.lajes)) for i, o in enumerate(lista)
            if not int(getattr(o, "nivel_auxiliar", 0) or 0) and len(getattr(o, "pontos", None) or getattr(o, "contorno", ())) >= 2]


@lru_cache(maxsize=64)
def _empuxo(dados_: tuple) -> float:
    e = an.EscadaEspecial(*dados_)
    _malha, casos = an.analisar(e, tamanho=an.tamanho_da_malha(e, nm.TAMANHO))
    return max(math.hypot(*(sum(casos[k].reacoes[lado][0][i] for k in ("G", "Q")) for i in (0, 1))) for lado in ("pe", "topo"))


def empuxo(e: an.EscadaEspecial) -> float:
    """kN, característico (G + Q): a maior reação horizontal nas pontas, que o patamar solto exige (D-3003)."""
    return _empuxo(astuple(e))


# -------------------------------------------------------------------------------------------------------------- documento
def documento(edificio, c: Conjunto, inclinada: bool = False):
    """(documento, avisos) do conjunto, com o multiplicador das repetições do pavimento; `SemConjunto` se o cálculo não fecha."""
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    vezes = max(1, int(c.pavimento.repeticoes or 1))
    try:
        e, par, avisos = dados(edificio, c, inclinada)
        r = em.dimensionar(e, par)
    except (an.ErroEscada, ZeroDivisionError) as erro:
        raise SemConjunto(str(erro)) from erro
    recusas, _flechas = em.recusas_e_flechas(r)
    if recusas:
        motivo = "; ".join(recusas)
        doc = imp.de_escada_com_patamar(c, motivo, vezes)
        doc.aplicacao["conjunto"] = _ligacao(c)
        return doc, [*avisos, f"{c.nome}: impossível dimensionar ({motivo})"]
    pe, topo, dos_apoios = apoios(edificio, c, e)
    r, arm, motivo = em.armar(r, pe, topo)
    if arm is None:
        raise SemConjunto(motivo)
    _elu, flechas = em.recusas_e_flechas(r)
    arm.direita = c.direita
    doc = des.documento(arm, nome=c.nome, pecas=(c.lances[0].nome, c.lances[1].nome, c.laje.nome))
    doc.multiplicador = vezes
    marcar_multiplicador(doc)
    doc.aplicacao.update({"escada_id": c.ids[0], "conjunto": _ligacao(c), "verificacoes": em.verificacoes(r)})
    doc.aplicacao["objetos"] = [o.id for o in doc.objetos]
    h = empuxo(e)
    avisos += dos_apoios
    if h >= 1.0:
        tf = f"{h / KN_POR_TF:.1f}".replace(".", ",")
        avisos.append(f"{c.nome}: o patamar sem apoio empurra as pontas de fora com {tf} tf na horizontal (característico); confira se a "
                      "laje ou a viga de cada ponta resiste")
    return doc, [*avisos, *(f"{c.nome}: {x}" for x in (*flechas, *r.avisos, *arm.avisos))]


def _ligacao(c: Conjunto) -> dict:
    """O que liga o detalhe ao modelo: os dois lances e o patamar."""
    return {"lances": list(c.ids), "patamar": c.laje.id}


def posicao(c: Conjunto) -> dict:
    """A posição do 3D no modelo (`bim.posicao_detalhe`): o pé do primeiro lance, no eixo, com z acima da cota do pavimento dele."""
    a = c.lances[0]
    return {"id": a.id, "x": c.pe[0], "y": c.pe[1], "angulo": math.atan2(c.sentido[1], c.sentido[0]),
            "z": -float(a.desnivel_inicio) + es.deslocamento_do_concreto(a)}


def contorno_e_corte(c: Conjunto) -> tuple[list, list, list]:
    """(contornos, linhas dos degraus, perfis dos lances) do conjunto, para o desenho sem armadura."""
    e, k = c.escada, -1.0 if c.direita else 1.0
    b, b2, L1, L2 = e.largura, e.b2, e.planta_1, e.planta_2
    if e.tipo == "Em U":
        y2 = b / 2 + e.vao_central
        segundo = [(L1 - L2, y2), (L1, y2), (L1, y2 + b2), (L1 - L2, y2 + b2)]
        degraus = [((L1 - i * e.piso, y2), (L1 - i * e.piso, y2 + b2)) for i in range(1, e.degraus_2 - 1)]
    else:
        segundo = [(L1, b / 2), (L1 + b2, b / 2), (L1 + b2, b / 2 + L2), (L1, b / 2 + L2)]
        degraus = [((L1, b / 2 + i * e.piso), (L1 + b2, b / 2 + i * e.piso)) for i in range(1, e.degraus_2 - 1)]
    polis = [[(0.0, -b / 2), (L1, -b / 2), (L1, b / 2), (0.0, b / 2)],
             [(L1, -b / 2), (L1 + e.patamar_x, -b / 2), (L1 + e.patamar_x, -b / 2 + e.patamar_y), (L1, -b / 2 + e.patamar_y)], segundo]
    degraus += [((i * e.piso, -b / 2), (i * e.piso, b / 2)) for i in range(1, e.degraus - 1)]
    return ([[(x, k * y) for x, y in q] for q in polis], [[(x, k * y) for x, y in q] for q in degraus],
            [ea.perfil(ln) for ln in ea.lances(e)])


def mesma_geometria(dados_: dict, c: Conjunto) -> bool:
    """O conjunto do modelo ainda tem a forma do detalhe? As cargas, o fck e os apoios não entram."""
    antes, hoje = dados_.get("escada") or {}, c.escada
    campos = ("largura", "espessura", "piso", "espelho", "degraus", "degraus_2", "patamar", "vao_central", "espessura_patamar", "largura_2")
    return dados_.get("giro") == ("Direita" if c.direita else "Esquerda") and antes.get("tipo") == hoje.tipo and \
        all(abs(getattr(hoje, k) - antes.get(k, math.inf)) < 1e-4 for k in campos)
