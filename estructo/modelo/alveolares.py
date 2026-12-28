"""PRE.8 e PRE.23: laje de painéis do edifício pré-moldado, alveolar ou π (duplo T): os painéis distribuídos no contorno, com a capa. Sem Qt.

O contorno da laje vai até o eixo das vigas. Os painéis correm na direção do `angulo` da laje e apoiam sobre as vigas até o eixo
delas, passam direto pelo apoio do meio ou entram uma medida fixa (`CriteriosPaineis.ate`, D-3084). Ficam lado a lado a partir da
face da viga paralela a eles. O que sobra da largura vira um painel cortado, dois cortados quando um só ficaria estreito, ou uma
faixa concretada no local (D-3080); o π se corta igual dos dois lados e guarda as duas nervuras (D-3344). Perto do pilar o painel é recortado, com a folga dos critérios; os ajustes feitos à mão
(`ajustes_alveolares`) entram em toda distribuição.

Um painel é sempre consequência do contorno, das vigas, dos pilares e das aberturas: mudou um deles, a laje se redistribui na
mesma ação (`redistribuir_na_diferenca`). Unidades: m, graus.
"""
from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass, replace
from functools import cache, lru_cache

import numpy as np
import shapely
from shapely import affinity, box                          # o de `shapely.geometry` dá o mesmo anel em quatro vezes o tempo
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.geometria import poligonos as pg
from estructo.geometria import secao_pi
from estructo.geometria.guardados import Guardados
from estructo.modelo.elementos import ALVEOLAR, LAJE_PI, LAJES_DE_PAINEIS, NervuraLaje, PainelLaje, SecaoPainel
from estructo.modelo.formas_nervura import FormaNervura

FIM, INICIO = "No fim", "No início"
LADOS = (FIM, INICIO)
RETOS = (0.0, 90.0, 180.0, 270.0)       # graus: a laje de lados em x e y continua assim no sistema dos painéis
ATE_O_EIXO, PASSA, ENTRADA = "Até o eixo da viga", "Passa direto pelo apoio", "Entrada fixa"
APOIOS = (ATE_O_EIXO, PASSA, ENTRADA)
MAIOR_VIGA = 3.0             # m: até onde a ponta procura o eixo da viga
AMOSTRAS = 5                 # linhas ao longo do painel que medem a largura da viga do meio
FOLGA_DA_JUNTA = 0.005       # sobra da largura que se perde nas juntas
VAZIO = Polygon()
AREA_MINIMA = 0.02           # m²: o pedaço de painel menor que isso é concretado no local
FRESTA = 0.011               # meia largura do vão que não é faixa a concretar (a folga do pilar, 1 cm, fica fora)
MM = 1e-3
TIRA = 5e-4                  # meia largura da tira que não é painel: o resto do encontro de duas bordas coincidentes
NOMES_DAS_LAJES = {ALVEOLAR: "laje alveolar", LAJE_PI: "laje π"}
CAPA_MINIMA = 0.03           # NBR 9062:2017, 7.2.4.1.4.1
LINHA_LIVRE = 0.05           # faixa contínua mais estreita que isso não leva a linha da grelha


@dataclass(frozen=True)
class CriteriosPaineis:
    apoio: float = 0.10              # entrada do painel na viga: a de «Entrada fixa» e da aba do T e do L invertidos; no
                                     # resto, a menor sem aviso
    folga_pilar: float = 0.01
    recorte_minimo: float = 0.40     # largura mínima do painel cortado
    faixa_maxima: float = 0.25       # sobra até aqui é concretada no local
    lado: str = FIM                  # onde fica o painel cortado ou a faixa
    ate: str = ATE_O_EIXO            # até onde o painel vai sobre a viga


CHAVES = {"apoio": "pre_moldados_alveolar_apoio", "folga_pilar": "pre_moldados_alveolar_folga_pilar",
          "recorte_minimo": "pre_moldados_alveolar_recorte_minimo", "faixa_maxima": "pre_moldados_alveolar_faixa_maxima"}


_OBSTACULOS = Guardados(1 << 6)          # MT.2g: os contornos do pavimento com o que cada laje toca; o mesmo comando os pede várias vezes
FOLGA_TOQUE = 0.02                       # m: a laje toca a viga ou o pilar até esta distância
_CONFERIDAS, _DISTRIBUIDOS = Guardados(1 << 8), Guardados(1 << 12)       # MT.2: mover uma viga refaz só os painéis das lajes que ela toca


# --- seção -------------------------------------------------------------------------------------------------------------
class _SecaoLida:
    """MT.2i: o que as contas tiram de uma seção de painel sem problemas. As lajes de um comando têm quase sempre a mesma, e comparar com a
    última lida sai mais barato que refazer a conta, ou uma chave de 150 pontos, em cada uma."""
    def __init__(self, s: SecaoPainel) -> None:
        self.contorno, self.alveolos = list(s.contorno), [list(a) for a in s.alveolos]
        self.tipo = _tipo_da_secao(s)
        b, h = s.largura, s.altura
        self.medidas = h, b, b - s.area / h


_ULTIMAS_SECOES: list[_SecaoLida] = []


def _secao_lida(s: SecaoPainel) -> _SecaoLida | None:
    """None: seção com problemas, que cada conta trata do jeito dela."""
    for lida in tuple(_ULTIMAS_SECOES):
        if lida.contorno == s.contorno and lida.alveolos == s.alveolos:
            return lida
    if _problemas_pelo_valor(s):
        return None
    lida = _SecaoLida(s)
    _ULTIMAS_SECOES[:] = [lida, *_ULTIMAS_SECOES[:3]]
    return lida


def problemas_da_secao(s: SecaoPainel) -> list[str]:
    return [] if _secao_lida(s) is not None else _problemas_pelo_valor(s)


def _problemas_pelo_valor(s: SecaoPainel) -> list[str]:
    try:
        chave = tuple(map(tuple, s.contorno)), tuple(tuple(map(tuple, a)) for a in s.alveolos)
        hash(chave)
    except TypeError:                                    # veio torta do arquivo
        chave = repr((s.contorno, s.alveolos))
    return list(_CONFERIDAS(chave, lambda: _problemas_da_secao(s)))


def _problemas_da_secao(s: SecaoPainel) -> list[str]:
    if pg.problemas_poligono(s.contorno) or any(pg.problemas_poligono(a) for a in s.alveolos):
        return ["a seção do painel tem contorno inválido"]
    if min(x for x, _y in s.contorno) < -1e-9 or min(y for _x, y in s.contorno) < -1e-9:
        return ["a seção do painel não começa na borda esquerda e no fundo"]
    fora, furos = Polygon(s.contorno), [Polygon(a) for a in s.alveolos]
    if not all(fora.buffer(1e-9).contains(f) for f in furos) or \
            any(a.intersection(b).area > 1e-9 for k, a in enumerate(furos) for b in furos[k + 1:]):
        return ["alvéolo fora do painel ou sobre outro"]
    return []


def tipo_da_secao(secao: SecaoPainel) -> str:
    """O tipo da laje que a seção faz: π a de duas nervuras sem alvéolos, alveolar o resto."""
    lida = _secao_lida(secao)
    return lida.tipo if lida is not None else _tipo_da_secao(secao)


def _tipo_da_secao(secao: SecaoPainel) -> str:
    return LAJE_PI if not secao.alveolos and secao_pi.e_pi(secao.contorno) else ALVEOLAR


def secao_pi_por_medidas(nome: str, fabricante: str = "", **medidas: float) -> SecaoPainel:
    """`medidas`: as de `geometria.secao_pi.SecaoPi`. Recusa a seção que não sai da fôrma ou em que a mesa não passa das nervuras."""
    s = secao_pi.SecaoPi(**medidas)
    if s.problema:
        raise ValueError(s.problema)
    return SecaoPainel(nome, fabricante, s.contorno, [])


def secoes_pi_genericas() -> list[SecaoPainel]:
    """As medidas de partida da janela, sem fabricante: painel de 2,50 m, mesa de 5 cm e nervuras de 12 cm a cada 1,25 m, com o
    lado inclinado para sair da fôrma."""
    return [secao_pi_por_medidas(f"π 250 × {h * 100:.0f}", largura=2.50, altura=h, mesa=0.05, entre=1.25, b_baixo=0.12, b_cima=b)
            for h, b in ((0.40, 0.16), (0.50, 0.17), (0.60, 0.18))]


def secao_por_medidas(nome: str, largura: float, altura: float, alveolos: int, largura_alveolo: float, altura_alveolo: float,
                      fabricante: str = "") -> SecaoPainel:
    """Alvéolos iguais, de pontas redondas, a passo constante e a meia altura; lados chanfrados na metade de cima, para o
    concreto da junta. Recusa a seção em que eles não cabem."""
    if not (largura > 0 and altura > 0 and alveolos >= 1 and largura_alveolo > 0 and altura_alveolo > 0):
        raise ValueError("as medidas do painel precisam ser maiores que zero")
    if altura_alveolo >= altura - 0.03 or largura_alveolo >= largura / alveolos - 0.015:
        raise ValueError("os alvéolos não cabem no painel: deixe ao menos 1,5 cm de concreto entre eles, em cima e embaixo")
    ch = min(0.02, altura / 8)
    contorno = [(0.0, 0.0), (largura, 0.0), (largura, altura / 2), (largura - ch, altura / 2 + ch), (largura - ch, altura),
                (ch, altura), (ch, altura / 2 + ch), (0.0, altura / 2)]
    raio, passo = min(largura_alveolo, altura_alveolo) / 2, (largura - 2 * ch) / alveolos
    dx, dy = largura_alveolo / 2 - raio, altura_alveolo / 2 - raio
    furos = []
    for k in range(alveolos):
        cx, cy = ch + (k + 0.5) * passo, altura / 2
        pontos = []
        for i in range(24):
            a = 2 * math.pi * (i + 0.5) / 24
            pontos.append((cx + math.copysign(dx, math.cos(a)) + raio * math.cos(a),
                           cy + math.copysign(dy, math.sin(a)) + raio * math.sin(a)))
        furos.append(pontos)
    s = SecaoPainel(nome, fabricante, contorno, furos)
    erros = problemas_da_secao(s)
    if erros:
        raise ValueError("; ".join(erros))
    return s


def _momentos(poligono) -> tuple[float, float, float]:
    """(área, momento estático e momento de inércia em torno de y = 0) pelo teorema de Green, com o sinal do sentido."""
    a = s = i = 0.0
    for (x0, y0), (x1, y1) in zip(poligono, [*poligono[1:], poligono[0]]):
        c = x0 * y1 - x1 * y0
        a += c / 2
        s += c * (y0 + y1) / 6
        i += c * (y0 * y0 + y0 * y1 + y1 * y1) / 12
    return a, s, i


def propriedades(secao: SecaoPainel, capa: float = 0.0) -> tuple[float, float, float]:
    """(área, altura do centroide a partir do fundo, inércia) do painel, com a capa na largura dele quando `capa` > 0. A capa
    entra com o módulo do concreto do painel."""
    partes = [(1, secao.contorno), *((-1, f) for f in secao.alveolos)]
    if capa > 0:
        b, h = secao.largura, secao.altura
        partes.append((1, [(0.0, h), (b, h), (b, h + capa), (0.0, h + capa)]))
    area = est = ine = 0.0
    for sinal, p in partes:
        a, s, i = _momentos(p)
        sinal *= math.copysign(1.0, a)
        area, est, ine = area + sinal * a, est + sinal * s, ine + sinal * i
    yc = est / area
    return area, yc, ine - area * yc * yc


def peso_do_painel(secao: SecaoPainel, gama: float) -> float:
    """kN/m² do painel, sem a capa e sem o concreto das juntas."""
    return gama * secao.area / secao.largura


def forma_equivalente(secao: SecaoPainel) -> FormaNervura:
    """A T de mesma área, para o que lê a laje como nervurada: a largura do painel é o intereixo e o vazio, o que falta para
    o maciço."""
    lida = _secao_lida(secao)
    if lida is not None:
        h, b, vazio = lida.medidas
    else:
        b, h = secao.largura, secao.altura
        vazio = b - secao.area / h
    return FormaNervura(secao.nome, secao.fabricante, "unidirecional", h, b, vazio, vazio)


# --- distribuição --------------------------------------------------------------------------------------------------------
def larguras(total: float, painel: float, crit: CriteriosPaineis = CriteriosPaineis()) -> list[tuple[float, float]]:
    """(largura, 1 painel ou 0 faixa concretada no local) de um lado ao outro."""
    n = int((total + FOLGA_DA_JUNTA) / painel)
    sobra = total - n * painel
    if sobra <= FOLGA_DA_JUNTA:
        saida = [(painel, 1)] * n
    elif sobra <= crit.faixa_maxima or (sobra < crit.recorte_minimo and n == 0):
        saida = [(painel, 1)] * n + [(sobra, 0)]
    elif sobra >= crit.recorte_minimo:
        saida = [(painel, 1)] * n + [(sobra, 1)]
    else:                                            # estreito para um painel só: o último inteiro divide com ele
        saida = [(painel, 1)] * (n - 1) + [((painel + sobra) / 2, 1)] * 2
    return saida[::-1] if crit.lado == INICIO else saida


def larguras_do_pi(total: float, painel: float, minima: float, lado: str = FIM) -> list[tuple[float, float]]:
    """Como `larguras`, com o painel cortado igual dos dois lados até a `minima`, que ainda guarda as duas nervuras: a sobra se divide com
    o menor número de painéis do lado dela; se nem todos juntos bastam, vira faixa concretada no local."""
    n = int((total + FOLGA_DA_JUNTA) / painel)
    sobra = total - n * painel
    if sobra <= FOLGA_DA_JUNTA:
        return [(painel, 1)] * n
    dividem = next((m for m in range(n + 1) if (m * painel + sobra) / (m + 1) >= minima - 1e-9), None)
    if dividem is None:
        saida = [(painel, 1)] * n + [(sobra, 0)]
    else:
        saida = [(painel, 1)] * (n - dividem) + [((dividem * painel + sobra) / (dividem + 1), 1)] * (dividem + 1)
    return saida[::-1] if lado == INICIO else saida


def _partes(g) -> list[Polygon]:
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and p.area > 1e-9]


def _uniao(poligonos):
    return unary_union([_poligono(p) for p in poligonos if len(p) >= 3]) if poligonos else VAZIO


def _poligono(contorno, folga: float | None = None):
    """MT.2g: guardado, com a folga em volta. A mesma viga e o mesmo pilar entram nas lajes dos dois lados e no comando seguinte."""
    return _poligono_guardado(tuple(map(tuple, contorno)), folga)


@lru_cache(maxsize=1 << 13)
def _poligono_guardado(contorno: tuple, folga: float | None):
    p = Polygon(contorno).buffer(0)
    return p if folga is None else p.buffer(folga, join_style=2)


@lru_cache(maxsize=1 << 12)
def _folgado(contorno: tuple):
    """MT.2h: o contorno da laje com 2 cm em volta, para achar o que ela toca."""
    return _poligono_guardado(contorno, None).buffer(FOLGA_TOQUE)


def _retangulo(g) -> tuple[float, float, float, float] | None:
    """Os limites de um polígono que é um retângulo de lados em x e y; senão, None. MT.2b: quase toda laje dá só retângulos, e neles as
    operações do GEOS se trocam por mínimos e máximos."""
    if type(g) is not Polygon or shapely.get_num_coordinates(g) != 5:
        return None
    q = shapely.get_coordinates(g).tolist()
    x0, y0, x1, y1 = limites = *map(min, zip(*q)), *map(max, zip(*q))
    em_l = all((a[0] == b[0]) != (a[1] == b[1]) for a, b in zip(q, q[1:]))
    return limites if em_l and all(x in (x0, x1) and y in (y0, y1) for x, y in q) else None


def _anel_reto(contorno) -> tuple[float, float, float, float] | None:
    """MT.2i: o `_retangulo` de um contorno do modelo, sem passar pelo GEOS."""
    if len(contorno) != 4:
        return None
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = contorno
    if not (ax == bx and by == cy and cx == dx and dy == ay or ay == by and bx == cx and cy == dy and dx == ax) or ax == cx or ay == cy:
        return None
    return min(ax, cx), min(ay, cy), max(ax, cx), max(ay, cy)


def _girado_reto(q, angulo: float) -> tuple[float, float, float, float]:
    """O `_girado` de um retângulo, em ângulo que está em `RETOS`. O + 0.0 tira o zero negativo, como a soma da translação no `affinity`."""
    x0, y0, x1, y1 = q
    if angulo == 90.0:
        x0, y0, x1, y1 = y0, -x1, y1, -x0
    elif angulo == 180.0:
        x0, y0, x1, y1 = -x1, -y1, -x0, -y0
    elif angulo == 270.0:
        x0, y0, x1, y1 = -y1, x0, -y0, x1
    return x0 + 0.0, y0 + 0.0, x1 + 0.0, y1 + 0.0


def _livre_reto(contorno, obstaculos, angulo: float) -> tuple | None:
    """MT.2i: (a laje, o que sobra dela sem os `obstaculos`), os dois como limites, quando o que sobra é um retângulo: laje e obstáculos de lados em x e
    y, e cada obstáculo que entra na laje come uma borda inteira. None: não é esse o caso, e a conta geral decide."""
    da_laje = _anel_reto(contorno) if angulo in RETOS else None
    if da_laje is None:
        return None
    x0, y0, x1, y1 = da_laje
    faltam = []
    for c in obstaculos:
        if len(c) < 3:
            continue
        q = _anel_reto(c)
        if q is None:
            return None
        if q[0] <= x1 and q[2] >= x0 and q[1] <= y1 and q[3] >= y0:
            faltam.append(q)
    todos = faltam
    while faltam:
        sobram = []
        for a0, b0, a1, b1 in faltam:
            if a0 >= x1 or a1 <= x0 or b0 >= y1 or b1 <= y0:             # fora do que ainda sobra
                continue
            em_x, em_y = a0 <= x0 and a1 >= x1, b0 <= y0 and b1 >= y1
            if em_x and em_y:
                return None
            if em_x and b0 <= y0:
                y0 = b1
            elif em_x and b1 >= y1:
                y1 = b0
            elif em_y and a0 <= x0:
                x0 = a1
            elif em_y and a1 >= x1:
                x1 = a0
            else:
                sobram.append((a0, b0, a1, b1))
        if len(sobram) == len(faltam):                                   # nenhum come uma borda inteira
            return None
        faltam = sobram
    # um canto de obstáculo no meio de um lado do que sobra deixa um vértice a mais no polígono: conta geral
    for a0, b0, a1, b1 in todos:
        if any(x in (x0, x1) and y0 < y < y1 or y in (y0, y1) and x0 < x < x1 for x in (a0, a1) for y in (b0, b1)):
            return None
    return _girado_reto(da_laje, angulo), _girado_reto((x0, y0, x1, y1), angulo)


def _corpo_do_reto(trecho, avancos) -> tuple[float, float, float, float]:
    """O retângulo do trecho arrastado de cada avanço, com as mesmas somas da conta geral (`_varrido`)."""
    a0, b0, a1, b1 = trecho
    return (min(a0, *(a0 + dx / 2 - abs(dx) / 2 for dx in avancos)), b0,
            max(a1, *(a1 + dx / 2 + abs(dx) / 2 for dx in avancos)), b1)


def _corpo_sozinho(da_laje, trecho, y0: float, y1: float) -> tuple[float, float, float, float]:
    """MT.2i: o `_corpos` da faixa com um trecho só, em retângulos, até o eixo da viga e sem viga com aba."""
    vaos, bordas = ([], []), ([], [])
    for i in range(AMOSTRAS):
        y = y0 + (i + 0.5) * (y1 - y0) / AMOSTRAS
        if trecho[1] <= y <= trecho[3] and da_laje[1] <= y <= da_laje[3]:
            _anotar(vaos, bordas, trecho[0], trecho[2], da_laje[0] - 1e-6, da_laje[2] + 1e-6, ())
            break
    return _corpo_do_reto(trecho, [sinal * min(min(b, default=0.0), MAIOR_VIGA) for sinal, b in zip((-1.0, 1.0), bordas)])


def _estendido(p: Polygon, a: float):
    """A varredura de `p` por ±a ao longo de x: o que o painel ocupa quando entra `a` nos apoios."""
    if a <= 0:
        return p
    partes = [affinity.translate(p, -a), p, affinity.translate(p, a)]
    anel = list(p.exterior.coords)
    for (x0, y0), (x1, y1) in zip(anel, anel[1:]):
        if abs(y1 - y0) > 1e-9:
            partes.append(Polygon([(x0 - a, y0), (x0 + a, y0), (x1 + a, y1), (x1 - a, y1)]).buffer(0))
    return unary_union(partes)


def _ate_onde(trechos: list[Polygon], k: int, laje, y0: float, y1: float, retos: list) -> tuple[float, float]:
    """Quanto o trecho `k` avança em cada ponta: até o meio da viga que o separa do vizinho ou, sem vizinho, até a borda da laje. Vale
    a menor medida na largura do painel: no canto reentrante a borda paralela a ele não o estica. `retos`: o `_retangulo` da laje e o de cada trecho."""
    vaos, bordas = ([], []), ([], [])
    a0, _b, a1, _c = trechos[k].bounds
    tudo_reto = None not in retos
    for i in range(AMOSTRAS):
        if tudo_reto:
            y = y0 + (i + 0.5) * (y1 - y0) / AMOSTRAS
            (l0, b0, l1, b1), meu = retos[0], retos[k + 1]
            if not (meu[1] <= y <= meu[3] and b0 <= y <= b1):
                continue
            _anotar(vaos, bordas, meu[0], meu[2], l0 - 1e-6, l1 + 1e-6, [q for j, q in enumerate(retos[1:]) if j != k and q[1] <= y <= q[3]
                                                                         and q[2] >= a0 - MAIOR_VIGA and q[0] <= a1 + MAIOR_VIGA])
            if len(trechos) == 1:                                # MT.2h: sem vizinho, as outras linhas dão a mesma medida
                break
            continue
        linha = LineString([(a0 - MAIOR_VIGA, y := y0 + (i + 0.5) * (y1 - y0) / AMOSTRAS), (a1 + MAIOR_VIGA, y)])
        meu = trechos[k].intersection(linha)
        if meu.is_empty:
            continue
        x0, _y, x1, _z = meu.bounds
        dentro = laje.intersection(linha).buffer(1e-6)
        da_laje = next((g for g in getattr(dentro, "geoms", [dentro]) if g.intersects(meu)), None)
        if da_laje is None:
            continue
        a, _y, b, _z = da_laje.bounds
        vizinhos = [d.bounds for j, outro in enumerate(trechos) if j != k and not (d := outro.intersection(linha)).is_empty]
        _anotar(vaos, bordas, x0, x1, a, b, vizinhos)
    return tuple(min(v or w, default=0.0) for v, w in zip(vaos, bordas))


def _anotar(vaos, bordas, x0: float, x1: float, a: float, b: float, vizinhos) -> None:
    """Numa linha: de cada ponta do trecho (x0 a x1), meia distância ao vizinho ou, sem ele, a distância à borda da laje (a a b)."""
    depois = min((d[0] for d in vizinhos if x1 - 1e-9 <= d[0] <= b), default=None)
    antes = max((d[2] for d in vizinhos if a <= d[2] <= x0 + 1e-9), default=None)
    for lado, vizinho, face, borda in ((0, antes, x0, a), (1, depois, x1, b)):
        if vizinho is not None:
            vaos[lado].append(abs(vizinho - face) / 2)
        elif abs(borda - face) > 0.01:                           # sem viga nessa linha: não mede nada
            bordas[lado].append(abs(borda - face) - 1e-6)


def _corpos(laje, da_laje, livre_na_faixa, faixa, crit: CriteriosPaineis, com_aba) -> list:
    """[(planta do painel antes dos recortes, o que dela está fora das vigas, o `_retangulo` de cada um)] numa faixa da distribuição.
    A planta None é a do retângulo dela (MT.2h). `da_laje`: o `_retangulo` da laje. `livre_na_faixa`: a laje sem as vigas e os pilares, dentro da
    faixa. `com_aba`: as vigas em que a alma sobe ao lado do painel; nelas ele entra só a medida fixa, na aba."""
    trechos = _partes(livre_na_faixa)
    if crit.ate not in (ATE_O_EIXO, PASSA):
        return [(c := _estendido(t, crit.apoio), t, _retangulo(c), _retangulo(t)) for t in trechos]
    _x, y0, _x1, y1 = faixa.bounds
    corpos, dos_corpos, retos = [], [], [da_laje, *map(_retangulo, trechos)]
    for k, t in enumerate(trechos):
        avancos = [sinal * min(vao + (TIRA if crit.ate == PASSA else 0.0), MAIOR_VIGA)
                   for sinal, vao in zip((-1.0, 1.0), _ate_onde(trechos, k, laje, y0, y1, retos))]
        reto = retos[k + 1]
        if reto is None:
            corpos.append(unary_union([t, *(_varrido(t, dx) for dx in avancos)]))
            dos_corpos.append(_retangulo(corpos[-1]))
            continue
        dos_corpos.append(_corpo_do_reto(reto, avancos))
        corpos.append(None)
    if not com_aba.is_empty or crit.ate == PASSA:
        corpos = [box(*r) if c is None else c for c, r in zip(corpos, dos_corpos)]
    if not com_aba.is_empty:
        corpos = [unary_union([c.difference(com_aba), _estendido(t, crit.apoio)]) for c, t in zip(corpos, trechos)]
        dos_corpos = [_retangulo(c) for c in corpos]
    if crit.ate == PASSA:
        juntos = _partes(unary_union(corpos))
        return [(c, t := unary_union([t for t in trechos if c.intersects(t)]), _retangulo(c), _retangulo(t)) for c in juntos]
    return list(zip(corpos, trechos, dos_corpos, retos[1:]))


def _aberto(g):
    """Sem as tiras mais estreitas que `TIRA`."""
    return g.buffer(-TIRA, join_style=2).buffer(TIRA, join_style=2)


def _painel_reto(retos, tiram, ocupado) -> tuple | None:
    """Os limites do painel sem recorte nenhum. None: tem recorte, encosta no que não devia ou é pequeno, e a conta geral
    decide. `retos`: o `_retangulo` do painel inteiro, da faixa, da laje e do trecho fora das vigas; `tiram`: [(o que recorta, limites)];
    `ocupado`: [(painel já posto, limites)], o reto sem o polígono (MT.2i)."""
    if None in retos:
        return None
    x0, y0, x1, y1 = (f(q[k] for q in retos[:3]) for k, f in enumerate((max, max, min, min)))
    a0, b0, a1, b1 = retos[3]
    dentro = min(x1, a1) - max(x0, a0), min(y1, b1) - max(y0, b0)          # o que dele está fora das vigas
    if x1 - x0 < 0.11 or y1 - y0 < 0.11 or min(dentro) <= 0.0 or dentro[0] * dentro[1] < 2 * AREA_MINIMA:
        return None
    if any(q[3] > y0 and q[1] < y1 and q[0] < x1 and q[2] > x0 for _g, q in ocupado):
        return None
    perto = [g for g, q in tiram if q[0] <= x1 and q[2] >= x0 and q[1] <= y1 and q[3] >= y0]
    return None if perto and any(g.intersects(p) for p in [box(x0, y0, x1, y1)] for g in perto) else (x0, y0, x1, y1)


def _posto(ocupado) -> list:
    """Os polígonos dos painéis já postos; o reto, no sentido em que o GEOS devolve."""
    return [box(*q, ccw=False) if g is None else g for g, q in ocupado]


def _varrido(p: Polygon, dx: float):
    """`p` arrastado `dx` ao longo de x."""
    metade = affinity.translate(p, dx / 2)
    return _estendido(metade, abs(dx) / 2)


def _pontos(anel, angulo: float) -> list[tuple[float, float]]:
    return _na_planta(list(anel.coords)[:-1], angulo)


def _na_planta(pontos, angulo: float) -> list[tuple[float, float]]:
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return [(round(c * x - s * y, 6), round(s * x + c * y, 6)) for x, y in pontos]


def _girado(g, angulo: float):
    return affinity.rotate(g, -angulo, origin=(0.0, 0.0))


def angulo_do_menor_vao(contorno, vigas=(), pilares=()) -> float:
    """A direção do menor lado do retângulo que envolve a laje entre as vigas (graus, de 0 a 180)."""
    livre = Polygon(contorno).buffer(0).difference(_uniao([*vigas, *pilares]))
    r = (livre if not livre.is_empty else Polygon(contorno)).minimum_rotated_rectangle
    q = list(r.exterior.coords)
    lados = [(math.dist(q[k], q[k + 1]), q[k], q[k + 1]) for k in range(2)]
    _c, a, b = min(lados, key=lambda x: (round(x[0], 6), abs(x[2][0] - x[1][0])))
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
    return 0.0 if abs(ang - 180.0) < 1e-6 else round(ang, 6)


def distribuir(contorno, largura_painel: float, angulo: float, crit: CriteriosPaineis = CriteriosPaineis(), vazios=(), vigas=(),
               pilares=(), com_aba=(), ajustes=(), minima_do_pi: float = 0.0) -> tuple[list[PainelLaje], list[list[tuple[float, float]]]]:
    """Os painéis e as faixas a concretar no local, da borda de baixo para a de cima no sistema dos painéis. `com_aba`: as
    vigas em T ou L invertido, que recebem o painel na aba. `ajustes`: os feitos à mão, resolvidos (`ajustes_alveolares.resolver`).
    `minima_do_pi`: a menor largura do painel π; zero, painel alveolar."""
    from estructo.modelo import ajustes_alveolares as aj
    # MT.2i: na laje retangular entre vigas que a contornam, tudo por mínimos e máximos; os polígonos só se alguém os pedir
    reta = None if com_aba or ajustes or crit.ate != ATE_O_EIXO else _livre_reto(contorno, [*vigas, *pilares], angulo)
    girada = cache(lambda: _girado(_poligono(contorno), angulo))
    sem_vigas = cache(lambda: girada().difference(_girado(_uniao([*vigas, *pilares]), angulo)))        # o desenho da viga para na face do pilar
    if reta is None:
        if sem_vigas().is_empty:
            return [], []
        _x0, y0, _x1, y1 = sem_vigas().bounds
        x_min, _y, x_max, _y2 = girada().bounds
        da_laje = _retangulo(girada())
    else:
        da_laje, (livre_0, y0, livre_1, y1) = reta
        x_min, _y, x_max, _y2 = da_laje
    cheios = [_poligono(p, aj.folga_do_pilar(p, ajustes, crit.folga_pilar)) for p in pilares if len(p) >= 3]
    pilar = _girado(unary_union([*cheios, *aj.recortes(ajustes)]), angulo) if cheios or ajustes else VAZIO
    abas = _girado(_uniao(com_aba), angulo) if com_aba else VAZIO
    furos = _girado(_uniao(vazios), angulo) if vazios else VAZIO
    tiram = [(g, g.bounds) for g in (pilar, furos) if not g.is_empty]
    shapely.prepare([g for g, _q in tiram])
    pontas = [(_girado(Point(a), angulo), _girado(Point(b), angulo).x) for a, b in aj.pontas(ajustes)]
    onde_ha_viga = unary_union([girada(), _girado(_uniao(vigas), angulo)]) if pontas else None
    paineis, ocupado = [], []
    fila = larguras_do_pi(y1 - y0, largura_painel, minima_do_pi, crit.lado) if minima_do_pi else larguras(y1 - y0, largura_painel, crit)
    baixos = [y0]
    for largura, _e in fila[:-1]:
        baixos.append(baixos[-1] + largura)
    das_faixas = [(x_min - 1.0, b, x_max + 1.0, b + largura) for b, (largura, _e) in zip(baixos, fila)]
    if reta is None:
        livres = shapely.intersection(sem_vigas(), [box(*q) for q in das_faixas]).tolist() if fila else []        # MT.2h: numa chamada só
    else:
        livres = [(livre_0, max(q[1], y0), livre_1, min(q[3], y1)) for q in das_faixas]
    cobertas = bool(fila) and baixos[-1] + fila[-1][0] >= y1 - 1e-9        # os painéis cobrem a laje toda, de viga a viga
    for (largura, e_painel), y, da_faixa, livre_na_faixa in zip(fila, baixos, das_faixas, livres):
        if e_painel:
            borda = 0.0 if largura >= largura_painel - 1e-9 or crit.lado == FIM else largura_painel - largura
            borda = max(0.0, largura_painel - largura) / 2 if minima_do_pi else borda
            if reta is None:
                corpos = _corpos(girada(), da_laje, livre_na_faixa, box(*da_faixa), crit, abas)
            elif (livre_na_faixa[2] - livre_na_faixa[0]) * (livre_na_faixa[3] - livre_na_faixa[1]) > 1e-9:
                corpos = [(None, None, _corpo_sozinho(da_laje, livre_na_faixa, da_faixa[1], da_faixa[3]), livre_na_faixa)]
            else:
                corpos = []
            for inteiro, trecho, do_inteiro, do_trecho in corpos:
                reto = None if pontas else _painel_reto((do_inteiro, da_faixa, da_laje, do_trecho), tiram, ocupado)
                if reto is not None:
                    ocupado.append((None, reto))
                    x0, b0, x1, b1 = reto
                    cobertas = cobertas and x0 <= do_trecho[0] and b0 <= do_trecho[1] and x1 >= do_trecho[2] and b1 >= do_trecho[3]
                    paineis.append(PainelLaje(_na_planta([(x0, b0), (x0, b1), (x1, b1), (x1, b0)], angulo), [],
                                              *(round(borda + b - y, 6) + 0.0 for b in (b0, b1))))
                    continue
                cobertas = False
                faixa, trecho = box(*da_faixa), box(*do_trecho) if trecho is None else trecho
                corpo = (box(*do_inteiro) if inteiro is None else inteiro).intersection(faixa).intersection(girada()).difference(pilar).difference(furos)
                corpo = aj.com_as_pontas(corpo, pontas, faixa, onde_ha_viga, unary_union([pilar, furos])) if pontas else corpo
                corpo = corpo.difference(unary_union(_posto(ocupado))) if ocupado else corpo
                corpo = _aberto(corpo)
                for p in sorted(_partes(corpo), key=lambda q: q.bounds):
                    p = p.simplify(1e-5)
                    if p.area < AREA_MINIMA or p.buffer(-0.05).is_empty or p.intersection(trecho).area < AREA_MINIMA:
                        continue
                    ocupado.append((p, p.bounds))
                    paineis.append(PainelLaje(_pontos(p.exterior, angulo), [_pontos(f, angulo) for f in p.interiors],
                                              *(round(borda + p.bounds[k] - y, 6) + 0.0 for k in (1, 3))))
        else:
            cobertas = cobertas and (livre_na_faixa.is_empty if reta is None else livre_na_faixa[1] >= livre_na_faixa[3])
    if cobertas:                                              # MT.2h: não sobra faixa para concretar
        return paineis, []
    # o que o ajuste tirou do painel também é concretado no local, até a face do elemento
    dentro = _girado(unary_union([*cheios, *aj.elementos(ajustes)]), angulo) if cheios or ajustes else VAZIO
    sobra = sem_vigas().difference(unary_union([*_posto(ocupado), dentro, furos]))
    faixas = [_pontos(q.exterior, angulo) for p in _partes(sobra.buffer(-FRESTA, join_style=2).buffer(FRESTA, join_style=2))
              for q in _sem_furos(p.simplify(1e-5))]
    return paineis, faixas


def _sem_furos(p: Polygon) -> list[Polygon]:
    """A faixa que dá a volta numa abertura, em pedaços sem furo (o modelo guarda só o contorno dela)."""
    if not p.interiors:
        return [p]
    x0, y0, x1, y1 = p.bounds
    x = Polygon(p.interiors[0]).centroid.x
    return [r for lado in (box(x0, y0, x, y1), box(x, y0, x1, y1)) for q in _partes(p.intersection(lado)) for r in _sem_furos(q)]


# --- leitura -------------------------------------------------------------------------------------------------------------
def e_de_paineis(laje) -> bool:
    """Alveolar ou π, com a seção do painel."""
    n = getattr(laje, "nervura", None)
    return laje.tipo in LAJES_DE_PAINEIS and n is not None and n.painel is not None


def e_laje_pi(laje) -> bool:
    return laje.tipo == LAJE_PI and e_de_paineis(laje)


def criterios_guardados(nervura) -> CriteriosPaineis:
    antiga = {"ate": ENTRADA} if nervura.distribuicao else {}      # a distribuição da PRE.8a, sem a chave, é de entrada fixa
    dados = antiga | {k: v for k, v in (nervura.distribuicao or {}).items() if k in CriteriosPaineis.__dataclass_fields__}
    return CriteriosPaineis(**dados)


@dataclass(frozen=True)
class MedidasPainel:
    """O painel no sistema dele: comprimento e largura de fora a fora, eixo (as duas pontas, na planta), área e a entrada em
    cada apoio (0 = ponta solta)."""
    comprimento: float
    largura: float
    eixo: tuple[tuple[float, float], tuple[float, float]]
    area: float
    apoios: tuple[float, float]


def medidas(painel: PainelLaje, angulo: float, vigas=None, nervuras=()) -> MedidasPainel:
    """`vigas`: a união delas (shapely) ou None, sem os apoios. O apoio de uma ponta é a entrada na viga na parte da largura que chega a
    ela (o canto recortado no pilar não conta); com menos de meia largura apoiada, zero.
    `nervuras`: (de, até), m da borda, das do painel π, que apoia só nelas: vale a de menor apoio."""
    p = Polygon(painel.contorno, painel.furos)
    local = _girado(p, angulo)
    x0, y0, x1, y1 = local.bounds
    eixo = _eixo(x0, x1, (y0 + y1) / 2, angulo)
    apoios = (0.0, 0.0)
    if vigas is not None:
        sobre = _girado(p.intersection(vigas), angulo)
        meio = (x0 + x1) / 2

        def entrada(lado) -> float:
            if nervuras:
                return min(_apoio_da_nervura(sobre.intersection(lado), y0 + a, y0 + b) for a, b in nervuras)
            partes = _partes(sobre.intersection(lado))
            apoiada = sum(g.bounds[3] - g.bounds[1] for g in partes)
            return sum(g.area for g in partes) / apoiada if apoiada >= (y1 - y0) / 2 else 0.0
        # só o que está na ponta: a viga que o painel cruza no meio não é apoio dela
        ponta = min(0.5, (x1 - x0) / 2)
        apoios = (entrada(box(x0 - 1, y0, min(x0 + ponta, meio), y1)), entrada(box(max(x1 - ponta, meio), y0, x1 + 1, y1)))
    return MedidasPainel(x1 - x0, y1 - y0, eixo, p.area, apoios)


def eixo_do_painel(contorno, angulo: float) -> tuple:
    """O `eixo` das `medidas` do painel, que só depende do contorno de fora; o do retangular sai sem o GEOS (MT.2i)."""
    reto = _anel_reto(contorno) if angulo in RETOS else None
    x0, y0, x1, y1 = _girado_reto(reto, angulo) if reto is not None else _girado(Polygon(contorno), angulo).bounds
    return _eixo(x0, x1, (y0 + y1) / 2, angulo)


def _eixo(x0: float, x1: float, ym: float, angulo: float) -> tuple:
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return tuple((c * x - s * ym, s * x + c * ym) for x in (x0, x1))


def _apoio_da_nervura(sobre, y0: float, y1: float) -> float:
    """m, a entrada na viga da nervura de `y0` a `y1`; zero se a viga não passa por baixo dela toda."""
    partes = _partes(sobre.intersection(box(sobre.bounds[0], y0, sobre.bounds[2], y1))) if not sobre.is_empty else []
    if sum(g.bounds[3] - g.bounds[1] for g in partes) < 0.98 * (y1 - y0):
        return 0.0
    return sum(g.area for g in partes) / (y1 - y0)


def nervuras_apoiadas(nervura: NervuraLaje, painel: PainelLaje) -> tuple:
    """As faixas em que o painel π apoia; vazio no alveolar, que apoia na largura toda."""
    if tipo_da_secao(nervura.painel) != LAJE_PI:
        return ()
    s = secao_pi.ler(nervura.painel.contorno)
    return tuple((x - painel.corte_0 - s.b_baixo / 2, x - painel.corte_0 + s.b_baixo / 2) for x in s.nervuras)


def linhas_da_grelha(nervura: NervuraLaje) -> dict[float, float]:
    """Posição da linha de cada fileira de painéis (na planta, através deles) → largura da fileira. A linha corre no eixo; se uma
    abertura o corta sem partir o painel, no meio da maior faixa contínua (D-3081)."""
    fileiras: list[list[Polygon]] = []
    for p in sorted((_girado(Polygon(q.contorno, q.furos), nervura.angulo) for q in nervura.paineis), key=lambda p: p.bounds[1]):
        if fileiras and p.bounds[1] < max(q.bounds[3] for q in fileiras[-1]) - 0.01:
            fileiras[-1].append(p)
        else:
            fileiras.append([p])
    c, s = math.cos(math.radians(nervura.angulo)), math.sin(math.radians(nervura.angulo))
    saida = {}
    for fileira in fileiras:
        y0, y1 = min(p.bounds[1] for p in fileira), max(p.bounds[3] for p in fileira)
        y, presas = (y0 + y1) / 2, []
        for p in fileira:
            x0, _a, x1, _b = p.bounds
            # o recorte na ponta (pilar) só encurta a linha; o que está no meio a interrompe
            presas += [(v.bounds[1], v.bounds[3]) for v in _partes(box(*p.bounds).difference(p))
                       if v.bounds[0] > x0 + 0.01 and v.bounds[2] < x1 - 0.01]
        if any(a < y < b for a, b in presas):
            livres, z = [], y0
            for a, b in sorted(presas):
                livres.append((a - z, (a + z) / 2))
                z = max(z, b)
            livres.append((y1 - z, (y1 + z) / 2))
            folga, meio = max(livres)
            y = meio if folga >= LINHA_LIVRE else y
        saida[round(c * y if abs(c) > abs(s) else -s * y, 4)] = y1 - y0
    return saida


def trechos_ao_longo(nervura: NervuraLaje) -> list[tuple[float, float, float, float]]:
    """(início e fim através, início e fim ao longo) de cada painel, em coordenadas da planta. Só para painéis a 0° ou 90°."""
    deitado = round(nervura.angulo / 90.0) % 2 == 0
    saida = []
    for q in nervura.paineis:
        x0, y0, x1, y1 = Polygon(q.contorno).bounds
        saida.append((y0, y1, x0, x1) if deitado else (x0, x1, y0, y1))
    return saida


def transformar(nervura: NervuraLaje, ponto, angulo: float | None = None, espelhada: bool = False) -> None:
    """Move, gira ou espelha os painéis com a laje. `ponto`: a transformação de um ponto da planta."""
    for q in nervura.paineis:
        q.contorno, q.furos = [ponto(p) for p in q.contorno], [[ponto(p) for p in f] for f in q.furos]
        if espelhada:
            b = nervura.painel.largura
            q.corte_0, q.corte_1 = b - q.corte_1, b - q.corte_0
    if espelhada and nervura.distribuicao:                  # o lado do painel cortado troca com o y deles
        nervura.distribuicao["lado"] = INICIO if criterios_guardados(nervura).lado == FIM else FIM
    nervura.faixas_moldadas = [[ponto(p) for p in c] for c in nervura.faixas_moldadas]
    for a in nervura.ajustes:
        a.pontos = [ponto(q) for q in a.pontos]
    if angulo is not None:
        nervura.angulo = angulo % 360.0


# --- comandos ------------------------------------------------------------------------------------------------------------
def distribuir_nas_lajes(edificio, laje_ids, secao: SecaoPainel, capa: float, angulo: float | None = None,
                         criterios: CriteriosPaineis = CriteriosPaineis(), tabela=None, armacao: str = "", lidas: dict | None = None):
    """Comandos «Laje alveolar» e «Laje π»: cada laje vira a do tipo da seção (`tipo_da_secao`), com a seção, a capa e os painéis distribuídos. `angulo` None: no
    menor vão de cada laje. `capa` 0: sem capa (PRE.23n, D-4109). `tabela` (`TabelaPainel`): a do fabricante, que verifica os painéis; `armacao` vazia: a mais leve dela
    que atende a laje (PRE.8b)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import enchimentos as en
    from estructo.modelo.pre_moldado import e_pre_moldado
    erros = problemas_da_secao(secao)
    if erros:
        raise cm.ComandoRecusado("; ".join(erros))
    tipo = tipo_da_secao(secao)
    nome = NOMES_DAS_LAJES[tipo]
    if not e_pre_moldado(edificio):
        raise cm.ComandoRecusado(f"a {nome} só entra no edifício pré-moldado (Dados do edifício › Tipo de estrutura)")
    if not (capa == 0.0 or capa >= CAPA_MINIMA - 1e-9):
        raise cm.ComandoRecusado(f"a capa da {nome} tem no mínimo 3 cm (NBR 9062:2017, 7.2.4.1.4.1); sem capa, use zero")
    if tipo == LAJE_PI and tabela is not None:
        raise cm.ComandoRecusado("o painel π se dimensiona aqui, sem tabela do fabricante")
    if tipo == LAJE_PI and criterios.ate == PASSA:
        raise cm.ComandoRecusado("o painel π é biapoiado: não passa direto pelo apoio")
    conferir_tabela(tabela, secao, capa, armacao)
    laje_ids, nomes, total = list(dict.fromkeys(laje_ids)), [], 0
    unidas, apagados, alterados = _unir_as_que_passam(edificio, laje_ids, angulo) if criterios.ate == PASSA else ({}, [], [])
    lidas = {} if lidas is None else lidas
    for laje_id in (i for i in laje_ids if i not in {x.id for x in apagados}):
        pav_id, original = en._laje(edificio, laje_id)
        laje, furos_das_outras, direcao = unidas.get(laje_id, (original, [], angulo))
        if len(laje.contorno) < 3:
            raise cm.ComandoRecusado(f"{laje.nome}: laje sem contorno fechado")
        if laje.base_elastica or laje.base_elastica_kv or laje.rampa:
            raise cm.ComandoRecusado(f"{laje.nome}: laje sobre o solo ou em rampa não recebe painéis pré-moldados")
        depois = copy.copy(laje)
        depois.nervura = None                                              # sai uma nova: copiar os painéis de antes era à toa
        depois = copy.deepcopy(depois)
        if pav_id not in lidas:
            lidas[pav_id] = PlantaLida(edificio, pav_id)
        em_volta = lidas[pav_id].em_volta(laje)
        vigas, pilares = em_volta[:2]
        em_volta[2].extend(furos_das_outras)
        guardados = copy.deepcopy(laje.nervura.ajustes) if e_de_paineis(laje) and laje.tipo == tipo else []
        direcao = angulo_do_menor_vao(laje.contorno, vigas, pilares) if direcao is None else float(direcao)
        depois.tipo, depois.espessura = tipo, round(capa + secao.altura, 9)
        depois.nervura = NervuraLaje(forma=forma_equivalente(secao), capa=capa, angulo=direcao, painel=copy.deepcopy(secao),
                                     distribuicao=dict(vars(criterios)), tabela=copy.deepcopy(tabela),
                                     armacao=armacao if tabela is not None else "", ajustes=guardados)
        _refazer(depois, *em_volta, textos=lidas[pav_id].textos)
        if not depois.nervura.paineis:
            raise cm.ComandoRecusado(f"{laje.nome}: não cabe nenhum painel entre as vigas")
        _levar_as_repeticoes(depois)
        if tabela is not None and not armacao:
            from estructo.lajes.paineis_alveolares import escolher_armacao
            depois.nervura.armacao = escolher_armacao(edificio, pav_id, depois, [i.indice for i in edificio.instancias_de(pav_id)])
            _levar_as_repeticoes(depois)
        total += len(depois.nervura.paineis)
        nomes.append(laje.nome)
        # MT.2h: o «antes» por cópia rasa, como em `contorno_lajes.ajustar_lajes` (IU.F152): `aplicar` põe valores novos na laje do modelo
        alterados.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.copy(original), depois=depois))
    if not nomes:
        raise cm.ComandoRecusado("selecione ao menos uma laje")
    return cm.Diferenca(f"{nome[0].upper()}{nome[1:]} em {', '.join(nomes)} ({total} painéis)", edificio.id, alterados=tuple(alterados),
                        apagados=tuple(apagados))


def _unir_as_que_passam(edificio, laje_ids, angulo: float | None) -> tuple[dict, list, list]:
    """«Passa direto pelo apoio»: as lajes pedidas que dividem uma viga atravessada pelos painéis viram uma só, porque o painel é de
    uma laje. Devolve ({id da que fica: (laje unida, aberturas das outras, direção)}, as que saem e as aberturas que trocam de laje)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import contorno_lajes as cl
    from estructo.modelo import elementos as el
    from estructo.modelo import enchimentos as en
    lidas = [(pav_id, laje) for pav_id, laje in (en._laje(edificio, i) for i in laje_ids) if len(laje.contorno) >= 3]
    direcoes, plantas, abas = {}, {}, {p: _uniao(_vigas_com_aba(edificio, next(x for x in edificio.pavimentos if x.id == p)))
                                       for p in {pav_id for pav_id, _laje in lidas}}
    for pav_id, laje in lidas:
        if angulo is None and pav_id not in plantas:
            plantas[pav_id] = PlantaLida(edificio, pav_id)
        direcoes[laje.id] = float(angulo) if angulo is not None else \
            angulo_do_menor_vao(laje.contorno, *plantas[pav_id].em_volta(laje)[:2])
    unidas, apagados, alterados, usadas = {}, [], [], set()
    for pav_id, laje in lidas:
        if laje.id in usadas:
            continue
        grupo = [laje]
        for atual in grupo:                                    # cresce enquanto acha vizinha atravessada
            grupo += [x for p, x in lidas if p == pav_id and x.id not in usadas and all(x is not g for g in grupo)
                      and math.isclose(math.remainder(direcoes[x.id] - direcoes[laje.id], 180.0), 0.0, abs_tol=0.01)
                      and _divisa_atravessada(atual.contorno, x.contorno, direcoes[laje.id], abas[pav_id]) > 0.10]
        usadas |= {x.id for x in grupo}
        if len(grupo) == 1:
            continue
        _conferir_as_que_se_unem(edificio, grupo)
        pav = next(p for p in edificio.pavimentos if p.id == pav_id)
        unida = unary_union([Polygon(x.contorno).buffer(MM, join_style=2) for x in grupo]).buffer(-MM, join_style=2).simplify(1e-6)
        if not isinstance(unida, Polygon) or unida.interiors:
            raise cm.ComandoRecusado(f"{', '.join(x.nome for x in grupo)}: juntas não formam um contorno só; escolha menos lajes")
        nova = copy.deepcopy(laje)
        nova.contorno = [(round(x, 6), round(y, 6)) for x, y in list(unida.exterior.coords)[:-1]]
        nova.deslocamento_titulo, nova.deslocamento_dimensao, nova.marcas_nivel, nova.faixas_editadas = None, None, None, []
        linhas = [(v.id, v.pontos) for v in (*pav.vigas, *pav.bordos)]
        nova.vigas_contorno = [i for i, pts in linhas if cl._no_painel(pts, nova.contorno)]
        ids = {x.id for x in grupo[1:]}
        for x in grupo[1:]:
            nova.furos += copy.deepcopy(x.furos)
            nova.cargas += [copy.deepcopy(c) for c in x.cargas if getattr(c, "regiao", None)]
            nova.cargas_lineares += copy.deepcopy(x.cargas_lineares)
            if e_de_paineis(x) and e_de_paineis(nova):
                nova.nervura.ajustes += [copy.deepcopy(a) for a in x.nervura.ajustes if a not in nova.nervura.ajustes]
            tipo, p, k, obj = cm.localizar(edificio, x.id)
            apagados.append(cm.Entrada(x.id, tipo, p, k, obj))
        delas = [a for a in pav.aberturas if a.laje_id in ids]
        for a in delas:
            depois = copy.deepcopy(a)
            depois.laje_id = laje.id
            alterados.append(cm.Entrada(a.id, "Abertura", pav_id, antes=copy.deepcopy(a), depois=depois))
        unidas[laje.id] = (nova, [list(a.contorno) for a in delas if len(a.contorno) >= 3], direcoes[laje.id])
        presos = [d.nome for i in ids for d in el.dependentes(edificio, i) if d.tipo != "Abertura"]
        if presos:
            raise cm.ComandoRecusado(f"para o painel passar direto as lajes viram uma só, e {', '.join(presos)} depende de uma delas")
    return unidas, apagados, alterados


def _divisa_atravessada(a, b, angulo: float, abas) -> float:
    """O comprimento, na largura dos painéis, da divisa de dois contornos que eles atravessam (m). Nas `abas` nenhum passa."""
    comum = _girado(Polygon(a).buffer(0).buffer(MM).intersection(Polygon(b).buffer(0).buffer(MM)).difference(abas), angulo)
    return max((p.bounds[3] - p.bounds[1] for p in _partes(comum)), default=0.0)


def _conferir_as_que_se_unem(edificio, grupo) -> None:
    from estructo.modelo import comandos as cm

    def retrato(x):
        cargas = sorted(repr(sorted((k, v) for k, v in asdict(c).items() if k != "id")) for c in x.cargas if not getattr(c, "regiao", None))
        return cargas, round(x.rebaixo, 6), x.nivel_auxiliar
    a = retrato(grupo[0])
    for x in grupo[1:]:
        b = retrato(x)
        diferem = [nome for nome, p, q in zip(("cargas", "rebaixo", "nível auxiliar"), a, b) if p != q]
        if diferem:
            raise cm.ComandoRecusado(f"para o painel passar direto, {grupo[0].nome} e {x.nome} viram uma laje só, e elas têm "
                                     f"{' e '.join(diferem)} diferentes")
    if any(x.excecoes for x in grupo):
        raise cm.ComandoRecusado("laje com valores próprios numa repetição do pavimento não se une à vizinha para o painel passar direto")


def _levar_as_repeticoes(laje) -> None:
    """A repetição com painéis próprios fica com a capa e a distribuição dela; a seção, a tabela e a armação são as da laje."""
    n = laje.nervura
    for chave, valores in list((laje.excecoes or {}).items()):
        propria = valores.get("nervura") if isinstance(valores, dict) else None
        if getattr(propria, "painel", None) is not None:
            nova = copy.deepcopy(propria)
            nova.forma, nova.painel, nova.tabela, nova.armacao, nova.ajustes = copy.deepcopy(
                (n.forma, n.painel, n.tabela, n.armacao, n.ajustes))
            laje.excecoes[chave] = {**valores, "nervura": nova}
            if "espessura" in valores:
                laje.excecoes[chave]["espessura"] = round(nova.capa + n.painel.altura, 9)


def conferir_tabela(tabela, secao: SecaoPainel, capa: float, armacao: str) -> None:
    from estructo.lajes.paineis_alveolares import motivo_da_laje
    from estructo.modelo import comandos as cm
    from estructo.modelo import tabelas_alveolares as ta
    if tabela is None:
        return
    erros = ta.problemas_da_tabela(tabela)
    if erros:
        raise cm.ComandoRecusado(erros[0])
    motivo = motivo_da_laje(NervuraLaje(capa=capa, painel=secao, tabela=tabela), armacao or tabela.armacoes[0].rotulo)
    if motivo:
        raise cm.ComandoRecusado(motivo)


def _caixas(contornos) -> tuple[np.ndarray, np.ndarray]:
    """A caixa de cada contorno, em [x0, y0, x1, y1] por coluna, e quais são retângulos de lados em x e y."""
    retos = [_anel_reto(c) for c in contornos]
    caixas = [q or (*map(min, zip(*c)), *map(max, zip(*c))) for q, c in zip(retos, contornos)]
    return np.array(caixas, dtype=float).reshape(-1, 4).T, np.array([q is not None for q in retos], dtype=bool)


class _Obstaculos:
    """MT.2i: os contornos do pavimento que as lajes podem tocar. As caixas descartam os longe e resolvem o retângulo com retângulo; o
    GEOS fica com o contorno inclinado ou recortado e com o que está no limite dos 2 cm."""

    def __init__(self, contornos: tuple) -> None:
        self.contornos, self.tocados = contornos, {}             # contorno da laje → os que ela toca
        self.caixas, self.retos = _caixas(contornos)

    def que_tocam(self, laje: tuple, vizinhas) -> list[int]:
        """Os índices, em ordem, dos contornos a até 2 cm da laje: os que cruzam o `_folgado` dela. `vizinhas`: dá as outras lajes que
        o comando vai pedir, para a conta das caixas ser uma só."""
        if laje not in self.tocados:
            faltam = [c for c in {laje: None, **dict.fromkeys(vizinhas())} if c not in self.tocados]
            (x0, y0, x1, y1), retas = _caixas(faltam)
            a0, b0, a1, b1 = self.caixas
            dx, dy = (np.maximum(a[None, :] - q[:, None], p[:, None] - b[None, :]) for a, q, p, b in ((a0, x1, x0, a1), (b0, y1, y0, b1)))
            menor, maior = np.minimum(dx, dy), np.maximum(dx, dy)            # a distância entre as caixas; negativa, elas se sobrepõem
            de_frente = retas[:, None] & self.retos[None, :] & (menor < 0.0) & (maior < FOLGA_TOQUE - 1e-6)
            achados: list[list[int]] = [[] for _c in faltam]
            onde = np.nonzero(~(maior > FOLGA_TOQUE + 1e-6))
            for i, k, certo in zip(*(x.tolist() for x in onde), de_frente[onde].tolist()):
                if certo or _folgado(faltam[i]).intersects(_poligono(self.contornos[k])):
                    achados[i].append(k)
            self.tocados.update(zip(faltam, achados))                        # só depois de prontas: a conta pode falhar no meio
        return self.tocados[laje]


class PlantaLida:
    """MT.2: as vigas, os pilares e as abas do pavimento, lidos uma vez para todas as lajes dele. Vale enquanto só as lajes mudam."""

    def __init__(self, edificio, pav_id: str) -> None:
        from estructo.modelo import enchimentos as en
        self.edificio, self.pav = edificio, next(p for p in edificio.pavimentos if p.id == pav_id)
        vigas, pilares, _shafts = en.obstaculos_da_planta(edificio, pav_id)
        self.vigas, self.pilares, self.abas = (self._lidos(x) for x in (vigas, pilares, _vigas_com_aba(edificio, self.pav)))
        self.textos: dict[int, str] = {}                 # id do contorno → o `repr` dele, na chave de `_refazer`; os contornos vivem com a leitura

    @staticmethod
    def _lidos(contornos) -> tuple[list, _Obstaculos]:
        contornos = [c for c in contornos if len(c) >= 3]
        chave = tuple(tuple(map(tuple, c)) for c in contornos)
        return contornos, _OBSTACULOS(chave, lambda: _Obstaculos(chave))

    def em_volta(self, laje) -> tuple[list, list, list, list, dict]:
        """(vigas, pilares, aberturas, vigas com aba, contornos dos elementos com recorte pedido) que tocam a laje. Todas as aberturas dela
        contam, também o «Furo em laje»: o painel sai de fábrica com o recorte."""
        from estructo.modelo import ajustes_alveolares as aj
        contorno = tuple(map(tuple, laje.contorno))

        def perto(lidos):
            contornos, obstaculos = lidos
            return [contornos[k] for k in obstaculos.que_tocam(contorno, vizinhas)] if contornos else []

        def vizinhas():
            return (tuple(map(tuple, x.contorno)) for x in self.pav.lajes if e_de_paineis(x) and len(x.contorno) >= 3)
        return (perto(self.vigas), perto(self.pilares),
                [list(a.contorno) for a in self.pav.aberturas if a.laje_id == laje.id and len(a.contorno) >= 3],
                perto(self.abas), aj.contornos(self.edificio, self.pav, laje))


def obstaculos(edificio, pav_id: str, laje) -> tuple[list, list, list, list, dict]:
    """O `PlantaLida.em_volta` de uma laje só."""
    return PlantaLida(edificio, pav_id).em_volta(laje)


def _vigas_com_aba(edificio, pav) -> list:
    """As pré-moldadas em T ou L invertido: a alma sobe ao lado do painel, que apoia só na aba."""
    from estructo import planta as pl
    from estructo.geometria.secoes_pecas import L_INVERTIDO, T_INVERTIDO
    ids = {v.id for v in pav.vigas if not v.moldada_no_local and v.secao_peca in (T_INVERTIDO, L_INVERTIDO)}
    if not ids:
        return []
    return [list(c) for f in pl.figuras_dos_obstaculos(edificio, pav) if f.elemento_id in ids
            for c in f.contornos if len(c) >= 3]


def menor_largura_do_pi(secao: SecaoPainel) -> float:
    """m; zero no painel alveolar."""
    return secao_pi.ler(secao.contorno).largura_minima if tipo_da_secao(secao) == LAJE_PI else 0.0


def _refazer(laje, vigas, pilares, aberturas, com_aba=(), elementos=None, textos: dict | None = None,
             feitos: tuple | None = None) -> None:
    """`feitos`: o `_distribuidos` da laje, de quem já o tem."""
    n = laje.nervura
    paineis, faixas = feitos or _distribuidos(laje, vigas, pilares, aberturas, com_aba, elementos, textos)
    n.paineis = [PainelLaje(list(p.contorno), [list(f) for f in p.furos], p.corte_0, p.corte_1) for p in paineis]
    n.faixas_moldadas = [list(f) for f in faixas]


def _distribuidos(laje, vigas, pilares, aberturas, com_aba=(), elementos=None, textos: dict | None = None) -> tuple:
    """O `distribuir` da laje, guardado: quem recebe só lê. `textos`: o `PlantaLida.textos`, quando as vigas, os pilares e as abas saem dela."""
    from estructo.modelo import ajustes_alveolares as aj
    n = laje.nervura
    dados = (laje.contorno, n.painel.largura, n.angulo, criterios_guardados(n), [*laje.furos, *aberturas], vigas, pilares, com_aba)
    minima = menor_largura_do_pi(n.painel)
    textos = {} if textos is None else textos

    def texto(c) -> str:
        t = textos.get(id(c))
        if t is None:
            t = textos[id(c)] = repr(c)
        return t
    chave = (repr((*dados[:5], n.ajustes, elementos if n.ajustes else None, minima)), *(tuple(map(texto, x)) for x in (vigas, pilares, com_aba)))
    return _DISTRIBUIDOS(chave, lambda: distribuir(*dados, aj.resolver(n.ajustes, elementos or {}), minima))


def _refazer_excecoes(laje, em_volta) -> None:
    """A repetição do pavimento com painéis ou contorno próprios guarda a distribuição dela."""
    from estructo.modelo import pavimento_tipo as pt
    for chave, valores in list((laje.excecoes or {}).items()):
        lida = pt.ler_chave(chave)
        if lida is None or not {"nervura", "contorno", "furos"} & set(valores):
            continue
        propria = pt.resolver(laje, *lida)
        if not e_de_paineis(propria):
            continue
        propria.nervura = copy.deepcopy(propria.nervura)
        _refazer(propria, *em_volta)
        laje.excecoes[chave] = {**valores, "nervura": propria.nervura}


def alterar(edificio, laje_ids, capa: float | None = None, angulo: float | None = None, armacao: str | None = None, **criterios):
    """Muda a capa, a direção, a armação (vazia: a mais leve que atende) ou os critérios guardados das lajes de painéis e redistribui
    os painéis, numa ação só."""
    from estructo.modelo import comandos as cm
    difs, lidas = [], {}
    laje_ids = [laje_ids] if isinstance(laje_ids, str) else list(laje_ids)
    if criterios.get("ate") == PASSA and len(laje_ids) > 1:            # as vizinhas viram uma laje só: tudo junto
        ns = [_de_paineis(edificio, i)[1].nervura for i in laje_ids]
        n, crit = ns[0], CriteriosPaineis(**{**asdict(criterios_guardados(ns[0])), **criterios})
        if all((x.painel, x.capa, x.tabela, x.angulo) == (n.painel, n.capa, n.tabela, n.angulo) for x in ns):
            return distribuir_nas_lajes(edificio, laje_ids, n.painel, n.capa if capa is None else capa,
                                        n.angulo if angulo is None else angulo, crit, n.tabela, "" if armacao is None else armacao)
    for laje_id in laje_ids:
        _pav_id, laje = _de_paineis(edificio, laje_id)
        n = laje.nervura
        crit = CriteriosPaineis(**{**vars(criterios_guardados(n)), **criterios})
        difs.append(distribuir_nas_lajes(edificio, [laje_id], n.painel, n.capa if capa is None else capa,
                                         n.angulo if angulo is None else angulo, crit, n.tabela,
                                         n.armacao if armacao is None else armacao, lidas))
    if len(difs) == 1:
        return difs[0]
    return cm.Diferenca(f"Alterar {len(difs)} lajes de painéis", edificio.id, alterados=tuple(x for d in difs for x in d.alterados))


def _de_paineis(edificio, laje_id: str):
    from estructo.modelo import comandos as cm
    from estructo.modelo import enchimentos as en
    pav_id, laje = en._laje(edificio, laje_id)
    if not e_de_paineis(laje):
        raise cm.ComandoRecusado(f"{laje.nome} não é laje de painéis pré-moldados")
    return pav_id, laje


def _retrato(laje) -> tuple:
    """Os painéis e as faixas da laje e das repetições, com cada contorno a partir do menor ponto: de onde ele começa e a
    ordem das faixas não são mudança."""
    def anel(c):
        c = [tuple(p) for p in c]
        k = c.index(min(c)) if c else 0
        return c[k:] + c[:k]

    def da(n):
        return [(anel(p.contorno), [anel(f) for f in p.furos], p.corte_0, p.corte_1) for p in n.paineis], sorted(anel(f) for f in n.faixas_moldadas)
    outras = {k: (da(v["nervura"]), {**v, "nervura": replace(v["nervura"], paineis=[], faixas_moldadas=[])})
              if isinstance(v, dict) and getattr(v.get("nervura"), "paineis", None) else v for k, v in (laje.excecoes or {}).items()}
    return *da(laje.nervura), outras


TIPOS_QUE_MUDAM_OS_PAINEIS = frozenset({"Laje", "Viga", "Pilar", "Abertura", "Muro", "ObjetoVolumetria"})


def redistribuir_na_diferenca(edificio, dif):
    """Com o edifício já no estado novo: as lajes de painéis dos pavimentos que a diferença tocou, redistribuídas na mesma ação."""
    from estructo.modelo import comandos as cm
    entradas = [e for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo in TIPOS_QUE_MUDAM_OS_PAINEIS]
    if not entradas:
        return dif
    todos = any(e.tipo == "Pilar" for e in entradas)
    pavs = {e.pavimento_id for e in entradas}
    alterados = list(dif.alterados)
    mudou = False
    for pav in edificio.pavimentos:
        if not todos and pav.id not in pavs:
            continue
        lida = None
        for laje in pav.lajes:
            if not e_de_paineis(laje) or len(laje.contorno) < 3:
                continue
            lida = lida or PlantaLida(edificio, pav.id)
            em_volta = lida.em_volta(laje)
            feitos = _distribuidos(laje, *em_volta, textos=lida.textos)
            if not laje.excecoes and feitos == (laje.nervura.paineis, laje.nervura.faixas_moldadas):
                continue
            depois = copy.copy(laje)                                                                        # inteira, só se mudar
            depois.nervura, depois.excecoes = copy.copy(laje.nervura), copy.copy(laje.excecoes)
            _refazer(depois, *em_volta, feitos=feitos)
            _refazer_excecoes(depois, em_volta)
            if _retrato(depois) == _retrato(laje):
                continue
            # MT.2h: a nervura e as exceções de antes ficam com o «antes», e a laje do modelo recebe outras: só o resto dela se copia, e só
            # quando a laje entra na diferença agora
            mudou, k = True, next((k for k, e in enumerate(alterados) if e.id == laje.id), None)
            feita = depois.nervura, depois.excecoes
            depois = copy.deepcopy(depois)
            if k is not None:                            # a nervura de agora já era só do modelo: a feita a partir dela também
                alterados[k] = cm.Entrada(laje.id, "Laje", pav.id, antes=alterados[k].antes, depois=depois)
                laje.nervura, laje.excecoes = feita
                continue
            if not any(e.id == laje.id for e in dif.criados):
                antes = copy.copy(laje)
                antes.nervura = antes.excecoes = None
                antes = copy.deepcopy(antes)
                antes.nervura, antes.excecoes = laje.nervura, laje.excecoes
                alterados.append(cm.Entrada(laje.id, "Laje", pav.id, antes=antes, depois=depois))
            laje.nervura, laje.excecoes = copy.deepcopy(depois.nervura), copy.deepcopy(depois.excecoes)
    if not mudou:
        return dif
    return cm.Diferenca(dif.descricao, dif.edificio_id, criados=dif.criados, alterados=tuple(alterados), apagados=dif.apagados)
