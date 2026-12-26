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
- h: cota do último piso menos a cota de início do vento do caso (vazia = a do Térreo ou, sem ele, a do piso mais baixo; D-3091).

Curvas: `estructo/normas/dados/ca-nbr6123-2023.json`, digitalizadas do PDF da norma (D-472; método e erro no
arquivo; scripts em `tools/digitalizacao_ca/`): Ca numa grade de log10(ℓ1/ℓ2) × log10(h/ℓ1), lido por interpolação
bilinear em log (os eixos das figuras são logarítmicos).

Fora da faixa dos gráficos (ℓ1/ℓ2 de 0,25 a 4; h/ℓ1 de 0,5 a 40 na Figura 4 e a 6 na Figura 5), a ponta, com aviso:
ℓ1/ℓ2 < 0,25 e h/ℓ1 < 0,5 ficam a favor da segurança (o Ca cai nesses sentidos); ℓ1/ℓ2 > 4 e h/ℓ1 > 40 não, e o aviso
diz isso. Alta turbulência com h/ℓ1 > 6 (fora da Figura 5) usa a Figura 4 (conservador).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TURBULENCIAS = ("baixa", "alta")
FIGURA = {"baixa": "Figura 4", "alta": "Figura 5"}
TOL_ANGULO = math.radians(0.5)
ARQUIVO_CURVAS = Path(__file__).resolve().parents[1] / "normas" / "dados" / "ca-nbr6123-2023.json"


@dataclass(frozen=True)
class Grafico:
    log_x: tuple[float, ...]          # log10(ℓ1/ℓ2), crescente
    log_y: tuple[float, ...]          # log10(h/ℓ1), crescente
    ca: tuple[tuple[float, ...], ...]  # ca[i][j] em (log_x[i], log_y[j])

    @property
    def faixa_x(self) -> tuple[float, float]:
        return 10 ** self.log_x[0], 10 ** self.log_x[-1]

    @property
    def faixa_y(self) -> tuple[float, float]:
        return 10 ** self.log_y[0], 10 ** self.log_y[-1]


@lru_cache(maxsize=1)
def graficos() -> dict[str, Grafico]:
    dados = json.loads(ARQUIVO_CURVAS.read_text(encoding="utf-8"))
    return {t: Grafico(tuple(dados[t]["log_l1_l2"]), tuple(dados[t]["log_h_l1"]),
                       tuple(tuple(linha) for linha in dados[t]["ca"])) for t in TURBULENCIAS}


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
    from estructo.modelo.conjuntos_metalicos import fazem_de_pilar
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
    de_pilar = fazem_de_pilar(edificio)
    if de_pilar:
        from estructo.aco.secoes import secao
        from estructo.modelo.barras_metalicas import eixos_locais
        # D-3145 e D-3180: a seção das barras que fazem de pilar e passam pelo piso
        cota = next(i.cota for i in edificio.instancias() if i.pavimento_id == pav.id and i.indice == indice)
        for b in edificio.barras_metalicas:
            if b.id in de_pilar and min(b.inicio[2], b.fim[2]) - 0.05 <= cota <= max(b.inicio[2], b.fim[2]) + 0.05:
                s, (_x, larg, alt) = secao(b.perfil), eixos_locais(b.inicio, b.fim, b.angulo)
                pts += [tuple(b.inicio[k] + i * s.b / 2 * larg[k] + j * s.h / 2 * alt[k] for k in (0, 1)) for i in (-1, 1) for j in (-1, 1)]
    return pts


def cota_do_terreo(edificio) -> float | None:
    """A cota do Térreo mais baixo, entre o piso mais baixo e o último; None sem ele ou com ele numa das pontas (o edifício que
    termina no Térreo não teria faixa de vento nenhuma: fica o vento desde a base, a favor da segurança). D-3091."""
    terreos = [p.cota for p in edificio.pavimentos if p.tipo == "Térreo"]
    cotas = [i.cota for i in edificio.instancias()]
    if not terreos or not cotas[0] + 1e-9 < min(terreos) < cotas[-1] - 1e-9:
        return None
    return float(min(terreos))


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
    # arredondado a 1e-9 m: 0° e 180° (ou 90° e 270°) dão o mesmo ℓ sem resíduo de ponto flutuante
    l2, l1 = (round(max(v) - min(v), 9) for v in (ao_longo, transversal))
    avisos = []
    resto = math.fmod(angulo, math.pi / 2)
    if min(abs(resto), abs(math.pi / 2 - abs(resto))) > TOL_ANGULO:
        avisos.append(f"vento a {math.degrees(angulo):.1f}°, não perpendicular às fachadas: Ca do retângulo projetado "
                      f"(a Figura 4 é para vento perpendicular; D-472)")
    return Dimensoes(l1, l2, h, tuple(avisos))


def _celula(eixo, v: float) -> tuple[int, float]:
    """Índice i e fração t com eixo[i] <= v <= eixo[i+1] (v já dentro da faixa)."""
    for i in range(len(eixo) - 1):
        if v <= eixo[i + 1]:
            return i, (v - eixo[i]) / (eixo[i + 1] - eixo[i])
    return len(eixo) - 2, 1.0


def ca_do_grafico(g: Grafico, h_l1: float, l1_l2: float) -> tuple[float, tuple[str, ...]]:
    """Ca do gráfico em (ℓ1/ℓ2, h/ℓ1): bilinear em log10 dentro da faixa; fora dela, a ponta, com aviso."""
    avisos = []
    (x0, x1), (y0, y1) = g.faixa_x, g.faixa_y
    x, y = l1_l2, h_l1
    if x < x0:
        avisos.append(f"ℓ1/ℓ2 = {x:.2f} abaixo de {x0:.2f}: Ca de {x0:.2f} (a favor da segurança)")
        x = x0
    elif x > x1:
        avisos.append(f"ℓ1/ℓ2 = {x:.2f} acima de {x1:.0f}, fora do gráfico: Ca de {x1:.0f} (confira)")
        x = x1
    if y < y0:
        avisos.append(f"h/ℓ1 = {y:.2f} abaixo de {y0:.1f}: Ca de {y0:.1f} (a favor da segurança)")
        y = y0
    elif y > y1:
        avisos.append(f"h/ℓ1 = {y:.1f} acima de {y1:.0f}, fora do gráfico: Ca de {y1:.0f} (confira)")
        y = y1
    i, tx = _celula(g.log_x, math.log10(x))
    j, ty = _celula(g.log_y, math.log10(y))
    c = g.ca
    ca = ((1 - tx) * (1 - ty) * c[i][j] + tx * (1 - ty) * c[i + 1][j] + (1 - tx) * ty * c[i][j + 1]
          + tx * ty * c[i + 1][j + 1])
    return ca, tuple(avisos)


def calcular(edificio, angulo: float, cota_inicial: float | None = None, turbulencia: str = "baixa") -> ResultadoCa:
    if turbulencia not in TURBULENCIAS:
        raise ValueError(f"turbulência desconhecida: {turbulencia!r}")
    try:
        dim = dimensoes(edificio, angulo, cota_inicial)
    except ValueError as erro:
        return ResultadoCa(None, None, str(erro))
    usada, avisos = turbulencia, list(dim.avisos)
    h_l1, l1_l2 = dim.h / dim.l1, dim.l1 / dim.l2
    if usada == "alta" and h_l1 > graficos()["alta"].faixa_y[1]:
        avisos.append(f"h/ℓ1 = {h_l1:.1f} acima da Figura 5: usada a Figura 4 (conservador)")
        usada = "baixa"
    ca, fora = ca_do_grafico(graficos()[usada], h_l1, l1_l2)
    dim = Dimensoes(dim.l1, dim.l2, dim.h, tuple(avisos) + fora)
    return ResultadoCa(round(ca, 2), dim, (f"NBR 6123:2023, {FIGURA[usada]}: h/ℓ1 = {h_l1:.2f}, "
                                           f"ℓ1/ℓ2 = {l1_l2:.2f}").replace(".", ","))
