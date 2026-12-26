"""Tela de retração, barras sobre os apoios e contorno das lajes de steel deck (AS.9j, D-3683): NBR 8800:2024, N.3.2.1 e L.5.2. Sem Qt.

A laje se calcula com vãos simplesmente apoiados (D-3678), então nenhuma destas armaduras entra na resistência: elas controlam a fissura.
Comprimentos em m, bitolas em mm, áreas de aço em cm²/m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes.nervurada import TELAS_Q, area_tela
from estructo.unidades import formatar_numero as num

AUTOMATICA, NENHUMA = "Automática", "Nenhuma"
FYS, FCT_MINIMO, KC = 500.0, 3.0, 0.55                    # MPa; L.5.2.3; N.3.2.1.3
WK = {"I": 0.4, "II": 0.3, "III": 0.3, "IV": 0.2}         # mm, Tabela L.4
BITOLAS, PASSOS = (6.3, 8.0, 10.0, 12.5), (0.20, 0.175, 0.15, 0.125, 0.10)
ALCANCE = 0.25                                            # do vão, para cada lado do apoio
ACO = 7850.0
JUNTA = 0.005                                             # m: áreas a menos disto se encostam


def tela_minima(tc: float) -> float:
    """N.3.2.1.2: 0,1 % do concreto acima da fôrma."""
    return 0.001 * tc * 1e4


def escolher_tela(tc: float) -> str:
    return next((n for n in sorted(TELAS_Q, key=area_tela) if area_tela(n) >= tela_minima(tc) - 1e-9), max(TELAS_Q, key=area_tela))


def _fctm(fck: float) -> float:
    """NBR 6118:2023, 8.2.5."""
    return 0.3 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)


def sobre_apoio(hef: float, fck: float, wk: float, phi: float) -> float:
    """N.3.2.1.3 com L.5.2: a armadura toda em cima do apoio, com barras de `phi`."""
    sigma = min(416 * wk ** 0.6 * math.sqrt(fck / phi), FYS)
    return KC * max(FCT_MINIMO, _fctm(fck)) * hef * 1e6 / 2 / sigma / 100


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
    vezes: int = 1                            # quantas iguais a planta representa

    @property
    def massa_tela(self) -> float:
        """kg, sem os traspasses."""
        return self.area * TELAS_Q[self.tela][2]

    @property
    def massa_barras(self) -> float:
        return sum(a.quantos * a.comprimento for a in self.apoios) * math.pi / 4 * (self.phi / 1000) ** 2 * ACO


def _no_plano(face, regiao):
    from shapely import transform
    return transform(regiao, lambda p: face.no_espaco(p[:, 0], p[:, 1], 0.0 * p[:, 0])[:, :2])


def do_edificio(edificio) -> list[DaArea]:
    from shapely.ops import unary_union

    from estructo.aco.laje_mista import BALANCO_CURTO
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import produtos_fechamento as pr
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    faces = [(c, v, n, f) for c, v, fs in csd.horizontais(edificio) if v["linha"] == pr.DECK for n, f in enumerate(fs)]
    plano = [_no_plano(f, f.regiao) for *_x, f in faces]
    cota = [float(f.no_espaco(0.0, 0.0, 0.0)[2]) for *_x, f in faces]
    caa = edificio.caa_projeto
    saida, ao_lado = [], []
    for i, (c, v, n, face) in enumerate(faces):
        produto, _variante = pr.do_painel(v)
        tc, fck = v["laje"] - produto.altura, v["fck"]
        tela = escolher_tela(tc) if v["tela"] == AUTOMATICA else v["tela"]
        x = DaArea(c, v, face, n, produto, tela, cobrimento_nominal(caa, "laje", edificio.norma, controle_rigoroso=edificio.controle_rigoroso).valor / 1000)
        x.area = face.regiao.area
        x.concreto = x.area * max(0.0, v["laje"] - produto.concreto)
        if area_tela(tela) < tela_minima(tc) - 1e-9:
            x.avisos.append(f"a tela {tela} tem {num(area_tela(tela), 2)} cm²/m e a retração pede {num(tela_minima(tc), 2)} cm²/m (N.3.2.1.2)")
        ao_lado.append([k for k in range(len(faces)) if k != i and abs(cota[k] - cota[i]) < 0.02 and plano[k].distance(plano[i]) < JUNTA])
        x.livres = plano[i].exterior.difference(unary_union([plano[k].buffer(JUNTA, join_style="mitre") for k in ao_lado[i]]))
        x.borda = x.livres.length
        if v["barras_apoio"] == AUTOMATICA:
            x.phi, x.passo = escolher_barras(v["laje"] - produto.concreto, fck, WK.get(caa, 0.2), area_tela(tela))
        saida.append(x)
    for i, x in enumerate(saida):
        _barras(saida, plano, ao_lado[i], i)
        if (ponta := _maior_balanco(x, plano, ao_lado[i])) > BALANCO_CURTO + 1e-6:
            x.avisos.append(f"o balanço de {num(ponta, 2)} m pede armadura negativa, que não se calcula aqui")
    return saida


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
    faixa = next((f for f in csd.faixas(outra) if f.t0 - 1e-6 <= tk <= f.t1 + 1e-6), None)
    apoios = [a.s for a in faixa.apoios] if faixa else []
    if len(apoios) < 2:
        return k, None, False
    vao = next((b - a for a, b in zip(apoios, apoios[1:]) if sk <= b), apoios[-1] - apoios[-2])
    return k, vao, min(abs(a - (0.0 if sk < fim / 2 else fim)) for a in apoios) < 0.05


def _maior_balanco(x: DaArea, plano, vizinhas) -> float:
    """O maior balanço das chapas numa ponta livre."""
    from shapely.geometry import Point

    from estructo.modelo import cargas_steel_deck as csd
    comprimento, maior = float(x.face.s[-1]), 0.0
    for f in csd.faixas(x.face):
        for s, balanco in ((-0.10, f.apoios[0].s), (comprimento + 0.10, comprimento - f.apoios[-1].s)) if f.apoios else ():
            p = Point(*x.face.no_espaco((f.t0 + f.t1) / 2, s, 0.0)[:2])
            if not any(plano[k].covers(p) for k in vizinhas):
                maior = max(maior, balanco)
    return maior


def _barras(areas: list[DaArea], plano, vizinhas, i: int) -> None:
    """As barras sobre os apoios de dentro e sobre a ponta em que a laje segue noutra área: nesta, arma quem pede mais aço, ou a primeira."""
    from estructo.modelo import cargas_steel_deck as csd
    x = areas[i]
    comprimento = float(x.face.s[-1])
    feitos: list[NoApoio] = []
    for f in csd.faixas(x.face) if x.phi else ():
        s = [min(max(a.s, 0.0), comprimento) for a in f.apoios]
        if len(s) < 2:
            continue
        vaos = [b - a for a, b in zip(s, s[1:])]
        for j, a in enumerate(f.apoios):
            antes, depois = vaos[max(j - 1, 0)], vaos[min(j, len(vaos) - 1)]
            if j in (0, len(s) - 1):
                ponta, alem = (0.0, -0.10) if j == 0 else (comprimento, comprimento + 0.10)
                outra = _do_lado(areas, plano, vizinhas, x, (f.t0 + f.t1) / 2, alem) if abs(s[j] - ponta) <= 0.05 else None
                if outra is None or outra[2] and (_aco(areas[outra[0]]), -outra[0]) > (_aco(x), -i):
                    continue
                antes, depois = (outra[1] or antes, depois) if j == 0 else (antes, outra[1] or depois)
            lados = [math.ceil(ALCANCE * v / 0.05 - 1e-6) * 0.05 for v in (antes, depois)]
            de, ate = max(f.t0, a.t0), min(f.t1, a.t1)
            junto = next((k for k, y in enumerate(feitos) if y.nome == a.nome and abs(y.s - s[j]) < 1e-6 and abs(y.t1 - de) < 1e-6
                          and (y.antes, y.depois) == tuple(lados)), None)
            if junto is not None:
                de = feitos.pop(junto).t0
            feitos.append(NoApoio(a.nome, s[j], de, ate, *lados, math.floor((ate - de) / x.passo + 1e-6) + 1))
    x.apoios = sorted(feitos, key=lambda y: (y.s, y.t0))
