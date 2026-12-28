"""Tela de retração, barras sobre os apoios e contorno das lajes de steel deck (AS.9j, D-3683): NBR 8800:2024, N.3.2.1 e L.5.2. Sem Qt.

A laje se calcula com vãos simplesmente apoiados (D-3678), então nenhuma destas armaduras entra na resistência: elas controlam a fissura.
Comprimentos em m, bitolas em mm, áreas de aço em cm²/m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.lajes.nervurada import TELAS_Q, area_tela
from estructo.normas import materiais_6118 as mt
from estructo.unidades import formatar_numero as num

AUTOMATICA, NENHUMA = "Automática", "Nenhuma"
FYS, FCT_MINIMO, KC = 500.0, 3.0, 0.55                    # MPa; L.5.2.3; N.3.2.1.3
WK = {"I": 0.4, "II": 0.3, "III": 0.3, "IV": 0.2}         # mm, Tabela L.4
BITOLAS, PASSOS = (6.3, 8.0, 10.0, 12.5), (0.20, 0.175, 0.15, 0.125, 0.10)
CURTA = 0.15                                              # m: menos laje que isto além da viga não pede barra
ALCANCE = 0.25                                            # do vão, para cada lado do apoio
ACO = 7850.0
JUNTA = 0.005                                             # m: áreas a menos disto se encostam


def tela_minima(tc: float) -> float:
    """N.3.2.1.2: 0,1 % do concreto acima da fôrma."""
    return 0.001 * tc * 1e4


def escolher_tela(tc: float) -> str:
    return next((n for n in sorted(TELAS_Q, key=area_tela) if area_tela(n) >= tela_minima(tc) - 1e-9), max(TELAS_Q, key=area_tela))


def sobre_apoio(hef: float, fck: float, wk: float, phi: float) -> float:
    """N.3.2.1.3 com L.5.2: a armadura toda em cima do apoio, com barras de `phi`."""
    sigma = min(416 * wk ** 0.6 * math.sqrt(fck / phi), FYS)
    return KC * max(FCT_MINIMO, mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO)) * hef * 1e6 / 2 / sigma / 100


def escolher_barras(hef: float, fck: float, wk: float, as_tela: float) -> tuple[float, float]:
    """(bitola, espaçamento) com menos aço que completa a tela; (0, 0) quando ela basta."""
    boas = []
    for phi in BITOLAS:
        falta = sobre_apoio(hef, fck, wk, phi) - as_tela
        if falta <= 0:
            return 0.0, 0.0
        boas += [(a, phi, s) for s in PASSOS if (a := math.pi / 4 * (phi / 10) ** 2 / s) >= falta - 1e-9]
    if not boas:
        return BITOLAS[-1], PASSOS[-1]
    _a, phi, s = min(boas)
    return phi, s


@dataclass(frozen=True)
class NoApoio:
    """As barras iguais em cima de um trecho de viga."""
    nome: str
    s: float                                  # na face
    t0: float
    t1: float
    antes: float                              # m para cada lado do eixo
    depois: float
    quantos: int
    phi: float
    passo: float
    paralela: bool = False                    # sobre a peça ao longo das nervuras: `s` é a posição em t e `t0` e `t1` são em s
    balanco: float = 0.0                      # m, quando a barra arma o balanço

    @property
    def comprimento(self) -> float:
        return self.antes + self.depois


@dataclass
class DaArea:
    """Uma face de steel deck na horizontal, com o que a prancha e a lista pedem dela."""
    macro: object
    valores: dict
    face: object
    numero: int                               # da face na macro
    produto: object
    tela: str
    cobrimento: float
    phi: float = 0.0
    passo: float = 0.0
    apoios: list[NoApoio] = field(default_factory=list)
    area: float = 0.0
    concreto: float = 0.0                     # m³
    borda: float = 0.0                        # m de contorno livre
    livres: object = None                     # as linhas do contorno livre, em (t, s)
    avisos: list[str] = field(default_factory=list)
    tela_fraca: str = ""                      # o aviso da tela, que também vai à lista de material
    distribuicao: object = None               # as barras da carga concentrada (AS.9i)
    vezes: int = 1                            # quantas iguais a planta representa
    nas_vigas: list = field(default_factory=list)          # AS.9l5: `barras_viga_mista.NaViga`, ao longo das vigas mistas, sobre os pilares
    reforcos: list = field(default_factory=list)             # AS.9s: os `reforco_vaos_deck.Reforco` dos vãos médios

    @property
    def barras(self) -> list[NoApoio]:
        return [*self.apoios, *(b.barra for b in self.nas_vigas)]

    @property
    def massa_tela(self) -> float:
        """kg, sem os traspasses."""
        return self.area * TELAS_Q[self.tela][2]

    @property
    def massa_barras(self) -> float:
        return sum(a.quantos * a.comprimento * a.phi ** 2 for a in self.barras) * math.pi / 4e6 * ACO + self.massa_distribuicao + sum(r.massa for r in self.reforcos)

    @property
    def massa_distribuicao(self) -> float:
        """kg, sem os traspasses."""
        return self.area * self.distribuicao.area * 1e-4 * ACO if self.distribuicao is not None else 0.0


def _no_plano(face, regiao):
    from shapely import transform
    return transform(regiao, lambda p: face.no_espaco(p[:, 0], p[:, 1], 0.0 * p[:, 0])[:, :2])


def do_edificio(edificio, gama: float = 25.0) -> list[DaArea]:
    from shapely.ops import unary_union

    from estructo.aco import reforco_vaos_deck as rv
    from estructo.aco.laje_mista import BALANCO_CURTO
    from estructo.modelo import aberturas_piso as ap
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import produtos_fechamento as pr
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    faces = [(c, v, n, f) for c, v, fs in csd.horizontais(edificio) if v["linha"] == pr.DECK for n, f in enumerate(fs)]
    plano = [_no_plano(f, f.regiao) for *_x, f in faces]
    cota = [float(f.no_espaco(0.0, 0.0, 0.0)[2]) for *_x, f in faces]
    caa = edificio.caa_projeto
    saida, ao_lado = [], []
    da_carga = {}
    if any(v["carga_concentrada"] for _c, v, *_x in faces):
        from estructo.aco.laje_mista import do_edificio as lajes
        da_carga = {r.id: r.distribuicao for r in lajes(edificio, gama)}
    for i, (c, v, n, face) in enumerate(faces):
        produto, _variante = pr.do_painel(v)
        tc, fck = v["laje"] - produto.altura, v["fck"]
        tela = escolher_tela(tc) if v["tela"] == AUTOMATICA else v["tela"]
        x = DaArea(c, v, face, n, produto, tela, cobrimento_nominal(caa, "laje", edificio.norma, controle_rigoroso=edificio.controle_rigoroso).valor / 1000)
        x.area, x.distribuicao = face.regiao.area, da_carga.get(c.id)
        x.concreto = x.area * max(0.0, v["laje"] - produto.concreto)
        if area_tela(tela) < tela_minima(tc) - 1e-9:
            x.tela_fraca = (f"a tela {tela} tem {num(area_tela(tela), 2)} cm²/m e a retração pede {num(tela_minima(tc), 2)} cm²/m (N.3.2.1.2)")
            x.avisos.append(x.tela_fraca)
        if (fora := max((f.t1 - f.t0 for f in csd.faixas(face) if len(f.apoios) < 2), default=0.0)) > BALANCO_CURTO:
            x.avisos.append(f"faixa de {num(fora, 2)} m sem duas vigas sob as chapas, como no balanço de través, fica sem cálculo")
        ao_lado.append([k for k in range(len(faces)) if k != i and abs(cota[k] - cota[i]) < 0.02 and plano[k].distance(plano[i]) < JUNTA])
        x.livres = plano[i].boundary.difference(unary_union([plano[k].buffer(JUNTA, join_style="mitre") for k in ao_lado[i]]))
        x.borda = x.livres.length
        if v["barras_apoio"] == AUTOMATICA:
            x.phi, x.passo = escolher_barras(v["laje"] - produto.concreto, fck, WK.get(caa, 0.2), area_tela(tela))
        if face.domos:                                       # AS.9s
            x.reforcos = rv.da_area(edificio, v, face, x.cobrimento, tela, gama)
            x.avisos += [*(t for r in x.reforcos for t in r.avisos), *(t.rstrip(".") for t in ap.avisos_da_face(face, edificio.barras_metalicas))]
        saida.append(x)
    for i, x in enumerate(saida):
        _barras(edificio, saida, plano, ao_lado[i], i, gama)
    _nas_paralelas(saida, plano, ao_lado)
    from estructo.aco import barras_viga_mista as bv                         # AS.9l5
    bv.nas_areas(edificio, saida, plano, gama)
    for x in saida:
        if x.distribuicao is not None and _sobra(x) < 0:
            x.avisos.append(f"a armadura de distribuição encosta na armadura de cima: a laje precisa de mais {num(math.ceil(-_sobra(x) / 5) * 0.5, 1)} cm")
    return saida


def _sobra(x: DaArea) -> float:
    """mm livres entre as barras de distribuição e as de cima (tela e, por baixo dela, as barras N)."""
    from estructo.aco.carga_concentrada_deck import SOBRE_A_FORMA
    em_cima = 1000 * x.cobrimento + 2 * TELAS_Q[x.tela][0] + max((a.phi for a in x.barras), default=0.0)
    return 1000 * (x.valores["laje"] - x.produto.altura - SOBRE_A_FORMA) - em_cima - x.distribuicao.phi


def _aco(x: DaArea) -> float:
    return x.phi ** 2 / x.passo if x.phi else 0.0


def _do_lado(areas: list[DaArea], plano, vizinhas, x: DaArea, t: float, s: float):
    """A área que segue além da ponta no ponto (t, s), logo depois dela, como (índice, o vão dela ali, se ela também se apoia nesta ponta).
    O vão é None quando as chapas dela correm noutra direção."""
    from shapely.geometry import Point

    from estructo.modelo import cargas_steel_deck as csd
    p = x.face.no_espaco(t, s, 0.0)
    k = next((k for k in vizinhas if plano[k].covers(Point(*p[:2]))), None)
    if k is None:
        return None
    outra = areas[k].face
    origem = outra.no_espaco(0.0, 0.0, 0.0)
    ut, us = outra.no_espaco(1.0, 0.0, 0.0) - origem, outra.no_espaco(0.0, 1.0, 0.0) - origem
    if abs(us @ (x.face.no_espaco(0.0, 1.0, 0.0) - x.face.no_espaco(0.0, 0.0, 0.0))) < 0.999:
        return k, None, False
    tk, sk, fim = float((p - origem) @ ut), float((p - origem) @ us), float(outra.s[-1])
    faixa = next((f for f in csd.faixas(outra) if f.t0 - 1e-6 <= tk <= f.t1 + 1e-6 and f.s0 - 0.15 <= sk <= f.s1 + 0.15), None)
    apoios = [a.s for a in faixa.apoios] if faixa else []
    if len(apoios) < 2:
        return k, None, False
    vao = next((b - a for a, b in zip(apoios, apoios[1:]) if sk <= b), apoios[-1] - apoios[-2])
    return k, vao, min(abs(a - (0.0 if sk < fim / 2 else fim)) for a in apoios) < 0.05


def do_balanco(edificio, v: dict, balanco: float, vao: float, gama: float = 25.0):
    """O `balanco_deck.Balanco` de uma ponta da área com os valores `v`; None quando ela está sem barras sobre os apoios."""
    from estructo.aco import balanco_deck as bd
    from estructo.aco import carga_concentrada_deck as cc
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import produtos_fechamento as pr
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    if v["barras_apoio"] != AUTOMATICA:
        return None
    produto, _variante = pr.do_painel(v)
    tela = escolher_tela(v["laje"] - produto.altura) if v["tela"] == AUTOMATICA else v["tela"]
    cobrimento = cobrimento_nominal(edificio.caa_projeto, "laje", edificio.norma, controle_rigoroso=edificio.controle_rigoroso).valor / 1000
    return bd.dimensionar(produto, v["laje"], v["fck"], cobrimento, WK.get(edificio.caa_projeto, 0.2), tela, balanco, vao, csd.por_area(v, gama), cc.dos_valores(v))


def _para_cima(x: float) -> float:
    return math.ceil(x / 0.05 - 1e-6) * 0.05


def _somar(feitos: list[NoApoio], novo: NoApoio) -> None:
    """Junta ao trecho que termina onde este começa, quando as barras são as mesmas."""
    def chave(y: NoApoio) -> tuple:
        return y.nome, round(y.s, 6), y.antes, y.depois, y.phi, y.passo, y.paralela
    antes = next((y for y in feitos if chave(y) == chave(novo) and abs(y.t1 - novo.t0) < 1e-6), None)
    if antes is not None:
        feitos.remove(antes)
        novo = replace(novo, t0=antes.t0)
    feitos.append(replace(novo, quantos=math.floor((novo.t1 - novo.t0) / novo.passo + 1e-6) + 1))


def _barras(edificio, areas: list[DaArea], plano, vizinhas, i: int, gama: float) -> None:
    """As barras que atravessam as vigas: sobre os apoios de dentro, no balanço e na ponta em que a laje segue noutra área. Nesta, arma quem pede mais
    aço, ou a primeira."""
    from estructo.aco.laje_mista import BALANCO_CURTO
    from estructo.modelo import cargas_steel_deck as csd
    x = areas[i]
    comprimento = float(x.face.s[-1])
    feitos: list[NoApoio] = []
    for f in csd.faixas(x.face):
        s = [f.s0 + p for p in f.posicoes]
        if len(s) < 2:
            continue
        vaos = [b - a for a, b in zip(s, s[1:])]
        for j, a in enumerate(f.apoios):
            de, ate = max(f.t0, a.t0), min(f.t1, a.t1)
            antes, depois = vaos[max(j - 1, 0)], vaos[min(j, len(vaos) - 1)]
            if j in (0, len(s) - 1):
                ponta, alem = (f.s0, -0.10) if j == 0 else (f.s1, comprimento + 0.10)
                if (balanco := abs(s[j] - ponta)) > BALANCO_CURTO + 1e-6:
                    _no_balanco(edificio, x, feitos, a.nome, s[j], de, ate, balanco, vaos[0 if j == 0 else -1], j == 0, gama)
                    continue
                na_borda = ponta <= 1e-6 if j == 0 else ponta >= comprimento - 1e-6                  # AS.9s: a outra ponta é a de um vão
                outra = _do_lado(areas, plano, vizinhas, x, (f.t0 + f.t1) / 2, alem) if balanco <= 0.05 and na_borda else None
                if outra is None or outra[2] and (_aco(areas[outra[0]]), -outra[0]) > (_aco(x), -i):
                    continue
                antes, depois = (outra[1] or antes, depois) if j == 0 else (antes, outra[1] or depois)
            if x.phi:
                _somar(feitos, NoApoio(a.nome, s[j], de, ate, _para_cima(ALCANCE * antes), _para_cima(ALCANCE * depois), 0, x.phi, x.passo))
    x.apoios = sorted(feitos, key=lambda y: (y.s, y.t0))


def _no_balanco(edificio, x: DaArea, feitos: list[NoApoio], nome: str, s: float, de: float, ate: float, balanco: float, vao: float, no_inicio: bool,
                gama: float) -> None:
    onde = f"o balanço de {num(balanco, 2)} m"
    try:
        r = do_balanco(edificio, x.valores, balanco, vao, gama)
    except ValueError as erro:
        r, onde = None, f"{onde}: {erro}"
    if r is None:
        aviso = f"{onde} fica sem armadura negativa"
    else:
        fora = math.floor((balanco - x.cobrimento) * 100 + 1e-6) / 100
        antes, depois = (fora, r.dentro) if no_inicio else (r.dentro, fora)
        _somar(feitos, NoApoio(nome, s, de, ate, antes, depois, 0, r.phi, r.passo, balanco=balanco))
        aviso = "" if r.ok else f"{onde} não atende: {'; '.join(r.falhas)}"
    if aviso and aviso not in x.avisos:
        x.avisos.append(aviso)


def _nas_paralelas(areas: list[DaArea], plano, vizinhas) -> None:
    """As barras sobre as vigas ao longo das nervuras (N.3.2.1.4), só onde há laje dos dois lados e nenhuma barra ainda."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union

    from estructo.modelo import cargas_steel_deck as csd

    def no_plano(x: DaArea, *pontos):
        return LineString([x.face.no_espaco(t, s, 0.0)[:2] for t, s in pontos])
    cota = [float(x.face.no_espaco(0.0, 0.0, 0.0)[2]) for x in areas]
    feitas = [(z, a.nome, no_plano(x, (a.t0, a.s), (a.t1, a.s))) for x, z in zip(areas, cota) for a in x.apoios]
    for i in sorted((i for i, x in enumerate(areas) if x.phi), key=lambda i: (-_aco(areas[i]), i)):
        x, novas = areas[i], []
        largura = float(x.face.regiao.bounds[2])
        vaos = [b - a for f in csd.faixas(x.face) for a, b in zip([a.s for a in f.apoios], [a.s for a in f.apoios][1:])]
        if not vaos:
            continue
        alcance = _para_cima(ALCANCE * max(vaos))
        for a in x.face.paralelas:
            t = min(max(a.s, 0.0), largura)
            meio = (a.t0 + a.t1) / 2
            lados = []
            outras = [b.s - t for b in x.face.paralelas if abs(b.s - t) > 0.05 and min(a.t1, b.t1) - max(a.t0, b.t0) > CURTA]
            for ate_a_borda, borda in ((t, -0.10), (largura - t, largura + 0.10)):
                p = Point(*x.face.no_espaco(borda, meio, 0.0)[:2])
                segue = any(plano[k].covers(p) for k in vizinhas[i])
                lados.append(alcance if segue else min(alcance, math.floor((ate_a_borda - x.cobrimento) * 100 + 1e-6) / 100))
            # entre duas vigas próximas, cada barra vai até o meio
            meias = (min((-d / 2 for d in outras if d < 0), default=alcance), min((d / 2 for d in outras if d > 0), default=alcance))
            lados = [min(k, math.floor(m * 100 + 1e-6) / 100) for k, m in zip(lados, meias)]
            if min(lados) < CURTA:
                continue                                                    # viga de borda: a laje não continua
            linha = no_plano(x, (t, a.t0), (t, a.t1))
            ja = [q.buffer(0.05) for z, nome, q in feitas if nome == a.nome and abs(z - cota[i]) < 0.02]
            livre = linha.difference(unary_union(ja)) if ja else linha
            for trecho in getattr(livre, "geoms", [livre]):
                if trecho.length < CURTA:
                    continue
                de, ate = (a.t0 + linha.project(Point(q)) for q in (trecho.coords[0], trecho.coords[-1]))
                _somar(novas, NoApoio(a.nome, t, de, ate, *lados, 0, x.phi, x.passo, True))
                feitas.append((cota[i], a.nome, trecho))
        x.apoios += sorted(novas, key=lambda y: (y.s, y.t0))
