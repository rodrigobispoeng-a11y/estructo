"""Coeficiente de arrasto Ca de edificação paralelepipédica pelas dimensões do edifício (pedido do Eng. Rodrigo de
22/11/2026; D-472). Sem Qt.

NBR 6123:2023, 6.1.2: para vento perpendicular a cada fachada de edificação de planta retangular assente no terreno,
Ca pelo gráfico da Figura 4 (vento de baixa turbulência) ou, atendidos os requisitos de 6.1.3.1, da Figura 5 (alta
turbulência), em função de h/ℓ1 e ℓ1/ℓ2 (ℓ1 = dimensão perpendicular ao vento, ℓ2 = dimensão na direção do vento,
h = altura; NBR 6123, seção de símbolos).

Dimensões (hipóteses da D-472):
- ℓ1 e ℓ2: extensão em planta de todos os elementos acima da cota de início do vento (vigas com a largura, lajes e
  seções dos pilares), medida perpendicular e paralela à direção do caso. Para ângulo que não é perpendicular a uma
  fachada, o retângulo projetado (aviso: a Figura 4 é para vento perpendicular).
- h: cota do último piso menos a cota de início do vento do caso (vazia = a cota do piso mais baixo).

As curvas das Figuras 4 e 5 entram em `CURVAS` (digitalizadas da norma do Eng. Rodrigo); sem elas o cálculo é
recusado com o motivo, e o Ca continua digitado.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

TURBULENCIAS = ("baixa", "alta")
FIGURA = {"baixa": "Figura 4", "alta": "Figura 5"}
TOL_ANGULO = math.radians(0.5)

# {turbulência: ((h/ℓ1, ((ℓ1/ℓ2, Ca), ...)), ...)} em ordem crescente de h/ℓ1 e de ℓ1/ℓ2. Vazio até a digitalização.
CURVAS: dict[str, tuple] = {"baixa": (), "alta": ()}


@dataclass(frozen=True)
class Dimensoes:
    l1: float          # m, perpendicular ao vento
    l2: float          # m, na direção do vento
    h: float           # m
    avisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResultadoCa:
    ca: float | None
    dimensoes: Dimensoes | None
    motivo: str = ""   # por que não calculou (ca None) ou de onde veio


def _pontos_da_planta(edificio, pav, indice) -> list[tuple[float, float]]:
    from estructo.analitico.cargas import _contornos_dos_pilares
    from estructo.modelo import pavimento_tipo as pt
    pts = []
    for viga in pav.vigas:
        r = pt.ler(viga, pav.id, indice)
        eixo = [tuple(map(float, q)) for q in r.pontos]
        meia = float(r.b or 0.0) / 2.0
        for a, c in zip(eixo, eixo[1:]):
            dx, dy = c[0] - a[0], c[1] - a[1]
            n = math.hypot(dx, dy)
            if n == 0.0:
                continue
            nx, ny = -dy / n * meia, dx / n * meia
            pts += [(a[0] + nx, a[1] + ny), (a[0] - nx, a[1] - ny), (c[0] + nx, c[1] + ny), (c[0] - nx, c[1] - ny)]
    for laje in pav.lajes:
        pts += [tuple(map(float, q)) for q in pt.ler(laje, pav.id, indice).contorno]
    for contorno in _contornos_dos_pilares(edificio, pav.id).values():
        pts += [tuple(map(float, q)) for q in contorno]
    return pts


def dimensoes(edificio, angulo: float, cota_inicial: float | None = None) -> Dimensoes:
    """ℓ1, ℓ2 e h do caso de vento de ângulo `angulo` (rad, a partir do eixo X, anti-horário; ADR-0001)."""
    inst = edificio.instancias()
    if not inst:
        raise ValueError("edifício sem pavimentos")
    base = float(cota_inicial) if cota_inicial is not None else min(i.cota for i in inst)
    topo = max(i.cota for i in inst)
    h = topo - base
    if h <= 0.0:
        raise ValueError("a cota de início do vento está no último piso ou acima dele")
    por_pav = {p.id: p for p in edificio.pavimentos}
    pts = []
    for i in inst:
        if i.cota > base + 1e-9:
            pts += _pontos_da_planta(edificio, por_pav[i.pavimento_id], i.indice)
    if not pts:
        raise ValueError("nenhum elemento acima da cota de início do vento")
    d = (math.cos(angulo), math.sin(angulo))
    ao_longo = [x * d[0] + y * d[1] for x, y in pts]
    transversal = [-x * d[1] + y * d[0] for x, y in pts]
    l2, l1 = max(ao_longo) - min(ao_longo), max(transversal) - min(transversal)
    avisos = []
    resto = math.fmod(angulo, math.pi / 2)
    if min(abs(resto), abs(math.pi / 2 - abs(resto))) > TOL_ANGULO:
        avisos.append(f"vento a {math.degrees(angulo):.1f}°, não perpendicular às fachadas: Ca do retângulo projetado "
                      f"(a Figura 4 é para vento perpendicular; D-472)")
    return Dimensoes(l1, l2, h, tuple(avisos))


def _interpolar(pares, x: float) -> float:
    """Linear entre os pontos; fora da faixa, o valor da ponta (patamar)."""
    if x <= pares[0][0]:
        return pares[0][1]
    for (x0, y0), (x1, y1) in zip(pares, pares[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pares[-1][1]


def ca_do_grafico(curvas, h_l1: float, l1_l2: float) -> float:
    """Ca das curvas (uma por h/ℓ1) em ℓ1/ℓ2: linear ao longo de cada curva e linear entre as duas curvas de h/ℓ1
    vizinhas; fora da faixa do gráfico, a curva ou o ponto da ponta."""
    valores = [(hl, _interpolar(pts, l1_l2)) for hl, pts in curvas]
    return _interpolar(valores, h_l1)


def calcular(edificio, angulo: float, cota_inicial: float | None = None, turbulencia: str = "baixa") -> ResultadoCa:
    if turbulencia not in TURBULENCIAS:
        raise ValueError(f"turbulência desconhecida: {turbulencia!r}")
    try:
        dim = dimensoes(edificio, angulo, cota_inicial)
    except ValueError as erro:
        return ResultadoCa(None, None, str(erro))
    curvas = CURVAS[turbulencia]
    if not curvas:
        return ResultadoCa(None, dim, f"curvas da {FIGURA[turbulencia]} da NBR 6123:2023 ainda não digitalizadas "
                                      f"(D-472): digite o Ca")
    ca = ca_do_grafico(curvas, dim.h / dim.l1, dim.l1 / dim.l2)
    return ResultadoCa(ca, dim, (f"NBR 6123:2023, {FIGURA[turbulencia]}: h/ℓ1 = {dim.h / dim.l1:.2f}, "
                                 f"ℓ1/ℓ2 = {dim.l1 / dim.l2:.2f}").replace(".", ","))
