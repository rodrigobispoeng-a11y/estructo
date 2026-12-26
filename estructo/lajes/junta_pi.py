"""PRE.23c (D-3881): a junta entre as mesas de dois painéis π vizinhos e o conector soldado delas. Sem Qt.

O cálculo do painel não conta com o vizinho (D-3342). Mesmo assim a capa liga os dois, e o painel mais carregado empurra o do lado. Por metro,
v = (g + q)·b/2, o de um painel carregado ao lado de outro sem carga, os dois rígidos à torção, mais ΣP/L das concentradas (o pico da primeira
harmônica da metade de P). A grelha de painéis articulados nas juntas, com a rigidez à torção da seção, fica nisso para qualquer arranjo da
carga (teste); a exceção, o painel estreito e baixo de vão longo, está na D-3881. A capa leva v:
- τ = v/capa até 0,15·fctd dispensa a verificação (NBR 9062:2017, 7.2.4.1.4.2);
- acima disso, vale o cortante da capa sem estribo, com a tela que atravessa a junta (NBR 6118:2023, 19.4.1).

O conector nivela as mesas e as segura antes de a capa endurecer: cantoneira na borda da mesa, com a aba deitada rente à face de cima e
duas barras CA-50 a 45° em planta soldadas na aba em pé, e uma chapinha soldada na obra sobre as duas abas. O esforço é o da capa fresca e da sobrecarga de construção num painel só; sem capa, também o do uso
final. Resistências por conector:
- na vertical, o menor entre a punção na borda da mesa, no contorno a 2·d da cantoneira (NBR 6118:2023, 19.5.3.2), e a flexão plástica da aba e
  da chapinha, com a força de um filete apoiada na quina da outra cantoneira e a junta mais aberta;
- ao longo da junta, o menor entre os filetes da chapinha e As·fyd·cos 45° de uma perna, a tracionada (Cao e Naito, PCI Journal, primavera de 2009, tabela 3, conector A).

Unidades: m, kN e MPa; bitola em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import LineString, Polygon, box

from estructo.concreto import ancoragem as anc

LIMITE_DA_JUNTA = 0.15               # × fctd
CANTONEIRA = (0.15, 0.04, 0.005)     # m: ao longo da junta, abas e espessura
CHAPINHA = (0.10, 0.06, 0.008)       # m: a de ligação, posta na obra: ao longo da junta, a largura e a espessura
JUNTA = 0.01                         # m, entre as mesas; a chapinha serve de 0 a `JUNTA_MAXIMA`
JUNTA_MAXIMA = 0.02                  # m
FYD_CHAPA = 250.0 / 1.10             # MPa, A36 (NBR 8800:2024, 5.4.2)
PHI = 10.0                           # mm, as duas pernas
SOLDA = 0.005                        # m, perna do filete da chapinha
FW = 485.0                           # MPa, eletrodo E70
GAMA_W2 = 1.35                       # NBR 8800:2024, 6.2.5
FYD_PERNA = 500.0 / anc.GAMA_S
FORCA_DA_PERNA = math.pi * (PHI / 2000.0) ** 2 * FYD_PERNA * 1000.0      # kN, a que a solda dela na cantoneira tem de levar
DA_PONTA = 0.40                      # m, da ponta do painel ao primeiro conector, no mínimo
PASSO_MINIMO = 0.30                  # m
PASSO_DO_LUGAR = 0.05                # m, dos lugares tentados junto de recorte ou furo
DO_LUGAR = 0.60                      # m, o mais que um conector anda


@dataclass(frozen=True)
class Conector:
    espacamento: float               # m; 0: nenhum espaçamento serve
    v: float                         # kN/m, na junta, na vertical
    rd_vertical: float               # kN
    rd_horizontal: float             # kN, ao longo da junta
    ancoragem: float                 # m, de cada perna

    @property
    def vd(self) -> float:
        """kN no mais carregado: um do meio ou o da ponta, que leva também o trecho até ela."""
        return self.v * max(self.espacamento, DA_PONTA + self.espacamento / 2.0)

    def posicoes(self, comprimento: float) -> list[float]:
        """m, da ponta do painel, simétricas."""
        util = comprimento - 2.0 * DA_PONTA
        if self.espacamento <= 0.0 or util <= 0.0:
            return []
        n = max(math.ceil(util / self.espacamento - 1e-9), 1)
        return [DA_PONTA + k * util / n for k in range(n + 1)]


def pernas(x: float, y: float, para_dentro: float, ancoragem: float) -> list[tuple]:
    """As duas barras em planta: a 45°, da aba em pé para dentro do painel, a 3 cm das pontas da cantoneira. (`x`, `y`): o meio dela, na borda."""
    y0, anda, dx = y + para_dentro * CANTONEIRA[2], ancoragem * math.sqrt(0.5), CANTONEIRA[0] / 2 - 0.03
    return [((x + lado * dx, y0), (x + lado * (dx + anda), y0 + para_dentro * anda)) for lado in (-1.0, 1.0)]


@dataclass(frozen=True)
class Postos:
    """Os conectores de um painel, nos lugares em que cabem."""
    lugares: tuple[tuple[float, float, float], ...]     # (x, y, sentido para dentro)
    leva: float                      # kN no mais carregado
    ok: bool                         # nenhum leva mais que a resistência
    mudou: bool                      # algum saiu do lugar por causa de um recorte ou furo


def nas_bordas(planta: Polygon, conector: Conector, comprimento: float, bordas) -> Postos:
    """`bordas`: (y, sentido para dentro) das duas compridas, com x de 0 a `comprimento`. O que cai no recorte do pilar ou num furo vai para o
    lugar livre mais perto. Cada um leva o trecho da junta mais perto dele, e entra mais um onde esse trecho passa da resistência."""
    p, normais = planta.buffer(1e-6), conector.posicoes(comprimento)
    lugares, maior, mudou = [], 0.0, False
    for y, dentro in bordas if normais else ():
        def cabe(x: float) -> bool:
            c, aba, _e = CANTONEIRA
            return (p.covers(box(x - c / 2, min(y, y + dentro * aba), x + c / 2, max(y, y + dentro * aba)))    
                    and all(p.covers(LineString(q)) for q in pernas(x, y, dentro, conector.ancoragem)))        
        xs = [x for x in normais if cabe(x)]
        leva = conector.vd
        if len(xs) < len(normais):
            mudou, trechos = True, _trechos_da_junta(p, y + dentro * CANTONEIRA[1] / 2, comprimento)
            livres = [x for k in range(int(comprimento / PASSO_DO_LUGAR) + 1) if cabe(x := round(k * PASSO_DO_LUGAR, 3))]
            xs = _repor(xs, [x for x in normais if x not in xs], livres, trechos, conector)
            leva = max(_levam(xs, trechos)) * conector.v
        maior = max(maior, leva)
        lugares += [(x, y, dentro) for x in xs]
    return Postos(tuple(lugares), maior, maior <= conector.rd_vertical * (1.0 + 1e-9), mudou)


def _repor(xs: list[float], faltam, livres, trechos, conector: Conector) -> list[float]:
    """Os que faltam vão para o lugar livre mais perto, sem cruzar as pernas com as do vizinho; depois entram os que a carga pede."""
    sem_cruzar = CANTONEIRA[0] - 0.06 + 2.0 * conector.ancoragem * math.sqrt(0.5) + 0.002 * PHI

    def longe(minimo: float) -> list[float]:
        return [q for q in livres if all(abs(q - x) >= minimo - 1e-9 for x in xs)]

    def passa(lugares) -> float:
        return sum(max(q * conector.v - conector.rd_vertical, 0.0) for q in _levam(lugares, trechos))
    for x in faltam:
        perto = min(longe(sem_cruzar), key=lambda q: abs(q - x), default=None)
        if perto is not None and abs(perto - x) <= DO_LUGAR + 1e-9:
            xs = sorted([*xs, perto])
    while passa(xs) > 1e-9:
        melhor = min((sorted([*xs, q]) for q in longe(PASSO_MINIMO)), key=passa, default=None)
        if melhor is None or passa(melhor) >= passa(xs) - 1e-9:
            break
        xs = melhor
    return xs


def _levam(xs, trechos) -> list[float]:
    """m de junta de cada conector: a parte dos `trechos` mais perto dele que dos outros. Sem nenhum, a junta toda."""
    meios = [-math.inf, *((a + b) / 2 for a, b in zip(xs, xs[1:])), math.inf]
    return [sum(max(min(b, fim) - max(a, inicio), 0.0) for a, b in trechos) for inicio, fim in zip(meios, meios[1:])]


def _trechos_da_junta(planta: Polygon, y: float, comprimento: float) -> list[tuple[float, float]]:
    """Onde a borda do painel existe."""
    corte = planta.intersection(LineString([(0.0, y), (comprimento, y)]))
    return [(g.bounds[0], g.bounds[2]) for g in getattr(corte, "geoms", [corte]) if g.length > 0.0]


def na_junta(por_area: float, concentradas: float, largura: float, vao: float) -> float:
    """kN/m que passam de um painel ao vizinho."""
    return por_area * largura / 2.0 + concentradas / vao


def resistencia_da_capa(capa: float, d: float, as_cm2: float, fck: float) -> tuple[float, bool]:
    """(kN/m, se é o limite que dispensa a verificação)."""
    from estructo.lajes.trelicada import vrd1
    dispensa, tela = LIMITE_DA_JUNTA * anc.fctd(fck) * capa * 1000.0, vrd1(1.0, d, as_cm2, fck)
    return (dispensa, True) if dispensa >= tela else (tela, False)


def conector(v: float, mesa: float, as_cm2: float, fck: float, maximo: float) -> Conector:
    """`v`: kN/m antes da capa (sem ela, o maior); `as_cm2`: por metro, a tela no meio da mesa."""
    d = mesa / 2.0
    contorno = CANTONEIRA[0] + math.pi * 2.0 * d
    rho = min(as_cm2 * 1e-4 / d, 0.02)
    tau = 0.13 * min(1.0 + math.sqrt(0.20 / d), 2.0) * (100.0 * rho * fck) ** (1.0 / 3.0)
    braco = (CHAPINHA[1] + JUNTA_MAXIMA) / 2.0
    aco = min(comprimento * espessura ** 2 / 4.0 for comprimento, _largura, espessura in (CANTONEIRA, CHAPINHA)) * FYD_CHAPA * 1000.0 / braco
    vertical = min(tau * 1000.0 * contorno * d, aco)
    perna = FORCA_DA_PERNA * math.cos(math.pi / 4.0)
    # os dois filetes, ao longo da junta, ficam a uma largura de chapinha um do outro: cada um leva a força e o momento F·largura/2
    filete = 0.6 * FW / GAMA_W2 * 1000.0 * 0.707 * SOLDA * CHAPINHA[0] / math.hypot(1.0, 3.0 * CHAPINHA[1] / CHAPINHA[0])
    leva = vertical / v if v > 0.0 else math.inf                        # m de junta
    passo = math.floor(min(leva, 2.0 * (leva - DA_PONTA)) / 0.05 + 1e-9) * 0.05 if math.isfinite(leva) else maximo
    return Conector(round(min(passo, maximo), 3) if passo >= PASSO_MINIMO - 1e-9 else 0.0, v, vertical, min(perna, filete), anc.lb(fck, PHI) / 1000.0)
