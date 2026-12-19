"""Detalhamento dos cabos de uma viga protendida (passo 3): arranjo das placas de ancoragem na face,
abertura do cabo médio em camadas nas pontas e pontos de cotagem.

Regras em docs/protensao/ESPECIFICACAO.md (D50 a D57), todas combinadas com o Rodrigo em
02/11/2026. Unidades: cm; x ao longo da viga a partir da face inicial (ancoragem do início) e
ordenada a partir do fundo da viga, como no TQS. Nada aqui depende do Streamlit.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

# D50: placa de ancoragem ativa e passiva, 56 x 130 mm (DET.01 e DET.02 da prancha 006)
PLACA_LARGURA = 5.6
PLACA_ALTURA = 13.0
# D51: espaçamentos mínimos entre eixos de placas em pé (horizontal, vertical); D53: deitada 15 x 8
ESPACO_EM_PE = (8.0, 15.0)
ESPACO_DEITADA = (15.0, 8.0)
FOLGA = 2.0              # D52: borda da placa à borda da viga
TUBO = 18.375            # blocos PROT-ANC-ATIVA/PASSIVA: nicho, placa e tubo até 18,4 cm da face
RETO = 50.0              # D56: trecho reto depois do tubo, nas duas ancoragens
DESVIO = 200.0           # D56: encontro com o cabo médio, padrão (variável por ponta)
PASSO_CURVA = 5.0        # discretização da transição
PONTA_ATIVA = 90.0       # D56: cordoalha além da placa ativa, para o macaco
EIXOS = 100.0            # espaçamento dos eixos numerados
MAX_FEIXE = 4            # cordoalhas agrupadas por feixe, no máximo (NBR 6118; Rodrigo, 02/11/2026)
D_CORDOALHA = 1.5        # cordoalha engraxada Ø 12,7 mm com a capa (cm): desenho e espaçamento do feixe
COB_CABO = 4.0           # cm, do fundo e do topo ao cabo médio nos nós editados (o mesmo a_inf e
#                          a_sup padrão do dimensionamento; Rodrigo, 05/11/2026)


@dataclass(frozen=True)
class Espacamentos:
    """Espaçamentos admissíveis das placas de ancoragem, ajustáveis na importação dos cabos
    (Rodrigo, 16/11/2026, D75). ``horizontal`` e ``vertical``: mínimos entre eixos com a placa
    em pé (D51); deitada, os dois trocam de direção (D53). ``folga``: da borda da placa à borda
    da viga (D52). O padrão é o combinado em 02/11/2026."""

    horizontal: float = ESPACO_EM_PE[0]
    vertical: float = ESPACO_EM_PE[1]
    folga: float = FOLGA
    # colunas de placas na face (placas por camada), no máximo; 0 = as que couberem (D52). Pedido do Eng. Rodrigo
    # (19/12/2026, OBRA-14: VPROT204=VPROT205 «2x2», 2 colunas de 2 placas, que saía 4x1)
    colunas: int = 0

    def __post_init__(self):
        if self.colunas < 0:
            raise ValueError("O número de colunas de placas não pode ser negativo.")
        if self.horizontal <= 0 or self.vertical <= 0 or self.folga < 0:
            raise ValueError("Espaçamentos entre placas precisam ser positivos e a folga, ≥ 0.")

    def entre_eixos(self, deitada: bool) -> tuple[float, float]:
        """(horizontal, vertical) entre eixos na orientação dada."""
        return (self.vertical, self.horizontal) if deitada else (self.horizontal, self.vertical)

    def texto(self) -> str:
        n = lambda v: f"{v:g}".replace(".", ",")
        return (f"{n(self.horizontal)} × {n(self.vertical)} cm entre eixos (placa em pé) e folga "
                f"de {n(self.folga)} cm até a borda")


PADRAO = Espacamentos()


@dataclass
class Arranjo:
    """Placas numa face da viga. ``placas``: (z, ordenada) do eixo de cada placa, z na largura
    a partir da face lateral; ``camadas``: ordenadas distintas, de cima para baixo."""

    deitada: bool
    placas: list[tuple[float, float]]
    deslocado: bool = False           # o grupo saiu da ordenada do cabo médio para caber (D55)
    esp: Espacamentos = PADRAO        # espaçamentos admissíveis usados no arranjo (D75)

    @property
    def camadas(self) -> list[float]:
        return sorted({round(o, 2) for _, o in self.placas}, reverse=True)

    @property
    def colunas(self) -> list[float]:
        """z distintos das placas, da esquerda para a direita."""
        return sorted({round(z, 2) for z, _ in self.placas})

    def excentricidade(self, ordenada: float) -> float:
        return max(abs(o - ordenada) for _, o in self.placas)

    def por_camada(self, o: float) -> int:
        return sum(1 for _, oo in self.placas if abs(oo - o) < 0.01)


def _capacidade(bw: float, h: float, deitada: bool, esp: Espacamentos) -> tuple[int, int]:
    """(placas por camada, camadas) que cabem na face com os espaçamentos ``esp``."""
    larg, alt = (PLACA_ALTURA, PLACA_LARGURA) if deitada else (PLACA_LARGURA, PLACA_ALTURA)
    sh, sv = esp.entre_eixos(deitada)
    livre_z = bw - 2 * (esp.folga + larg / 2)
    livre_o = h - 2 * (esp.folga + alt / 2)
    if livre_z < -1e-9 or livre_o < -1e-9:
        return 0, 0
    return 1 + int(math.floor(livre_z / sh + 1e-9)), 1 + int(math.floor(livre_o / sv + 1e-9))


def maximo_placas(bw: float, h: float, esp: Espacamentos = PADRAO,
                  deitada: bool | None = None) -> int:
    """Quantas placas cabem na face, no máximo, com os espaçamentos dados."""
    opcoes = [False, True] if deitada is None else [deitada]
    return max(p * c for p, c in (_capacidade(bw, h, d, esp) for d in opcoes))


def _monta(bw: float, h: float, n: int, ordenada: float, deitada: bool,
           esp: Espacamentos = PADRAO) -> Arranjo | None:
    """D52 a D55: o máximo de placas por camada que cabe em bw, centradas na largura; camadas com
    o espaçamento vertical mínimo, o grupo centrado na ordenada do cabo médio e empurrado para
    dentro se passar das folgas."""
    larg, alt = (PLACA_ALTURA, PLACA_LARGURA) if deitada else (PLACA_LARGURA, PLACA_ALTURA)
    sh, sv = esp.entre_eixos(deitada)
    por, _ = _capacidade(bw, h, deitada, esp)
    if por < 1:
        return None
    por = min(por, n, esp.colunas or por)
    ncam = math.ceil(n / por)
    omin, omax = esp.folga + alt / 2, h - esp.folga - alt / 2
    altura_grupo = (ncam - 1) * sv
    if altura_grupo > omax - omin + 1e-9:
        return None
    base = ordenada - altura_grupo / 2          # camada de baixo
    base_ok = min(max(base, omin), omax - altura_grupo)
    placas = []
    resto = n
    for i in range(ncam):
        k = min(por, resto)
        resto -= k
        o = base_ok + (ncam - 1 - i) * sv       # de cima para baixo
        largura_k = (k - 1) * sh
        z0 = bw / 2 - largura_k / 2
        placas += [(z0 + j * sh, o) for j in range(k)]
    return Arranjo(deitada, placas, deslocado=abs(base_ok - base) > 1e-6, esp=esp)


def cabe(bw: float, h: float, n: int, deitada: bool, esp: Espacamentos = PADRAO) -> bool:
    """Se as ``n`` placas cabem na face com a orientação pedida (em pé ou deitada)."""
    return n >= 1 and _monta(bw, h, n, h / 2, deitada, esp) is not None


def arranjo_placas(bw: float, h: float, n: int, ordenada: float,
                   deitada: bool | None = None, esp: Espacamentos = PADRAO) -> Arranjo:
    """D53: entre em pé e deitada, a que deixa as placas mais perto do cabo médio (menor
    excentricidade máxima); empate fica com a deitada. ``deitada`` força a orientação."""
    opcoes = [False, True] if deitada is None else [deitada]
    validos = [a for d in opcoes if (a := _monta(bw, h, n, ordenada, d, esp))]
    if not validos:
        orient = "" if deitada is None else (" deitadas" if deitada else " em pé")
        raise ValueError(
            f"{n} placas{orient} não cabem na face {bw:g} x {h:g} cm com {esp.texto()}: cabem "
            f"no máximo {maximo_placas(bw, h, esp, deitada)}. Ajuste os espaçamentos admissíveis "
            f"em Arquivos do TQS › Placas.")
    return min(validos, key=lambda a: (round(a.excentricidade(ordenada), 6), not a.deitada))


def limites_camada(arr: Arranjo, h: float, i: int) -> tuple[float, float]:
    """Faixa em que a camada i (de cima para baixo) pode ficar sem violar a folga de 2 cm até a
    borda (D52) nem o espaçamento vertical mínimo entre eixos até as vizinhas (D51/D53)."""
    alt = PLACA_LARGURA if arr.deitada else PLACA_ALTURA
    sv = arr.esp.entre_eixos(arr.deitada)[1]
    f = arr.esp.folga
    cam = arr.camadas
    baixo = f + alt / 2 if i == len(cam) - 1 else cam[i + 1] + sv
    cima = h - f - alt / 2 if i == 0 else cam[i - 1] - sv
    return baixo, cima


def mover_camadas(arr: Arranjo, h: float, novas: list[float | None]) -> Arranjo:
    """Posição das camadas de placas escolhida pelo engenheiro (ordenadas de cima para baixo;
    None mantém a automática). As placas da camada vão juntas, o z não muda. Valida a folga até a
    borda e o espaçamento vertical mínimo; fora disso, ValueError."""
    cam = arr.camadas
    if not novas or all(o is None for o in novas) or len(novas) != len(cam):
        return arr
    destino = [float(o) if o is not None else c for o, c in zip(novas, cam)]
    alt = PLACA_LARGURA if arr.deitada else PLACA_ALTURA
    sv = arr.esp.entre_eixos(arr.deitada)[1]
    f = arr.esp.folga
    if max(destino) > h - f - alt / 2 + 1e-6 or min(destino) < f + alt / 2 - 1e-6:
        raise ValueError(f"Placa a menos de {f:g} cm da borda da viga.")
    if any(a - b < sv - 1e-6 for a, b in zip(destino, destino[1:])):
        raise ValueError(f"Camadas a menos de {sv:g} cm entre eixos.")
    mapa = dict(zip(cam, destino))
    placas = [(z, mapa[round(o, 2)]) for z, o in arr.placas]
    return Arranjo(arr.deitada, placas, arr.deslocado, arr.esp)


def _folga_z(arr: Arranjo) -> tuple[float, float]:
    """(z mínimo do eixo da placa até a face lateral, espaçamento horizontal mínimo)."""
    larg = PLACA_ALTURA if arr.deitada else PLACA_LARGURA
    sh = arr.esp.entre_eixos(arr.deitada)[0]
    return arr.esp.folga + larg / 2, sh


def limites_coluna(arr: Arranjo, bw: float, j: int) -> tuple[float, float]:
    """Faixa em que a coluna j (da esquerda para a direita) pode ficar: a folga de 2 cm até a
    face lateral (D52) e o espaçamento horizontal mínimo (D51/D53) até as placas vizinhas da
    mesma camada (placas de camadas diferentes já ficam separadas na vertical)."""
    zmin, sh = _folga_z(arr)
    col = arr.colunas
    z = col[j]
    esq, dir_ = zmin, bw - zmin
    for o in arr.camadas:
        zs = sorted(round(zz, 2) for zz, oo in arr.placas if abs(oo - o) < 0.01)
        if z not in zs:
            continue
        k = zs.index(z)
        if k > 0:
            esq = max(esq, zs[k - 1] + sh)
        if k < len(zs) - 1:
            dir_ = min(dir_, zs[k + 1] - sh)
    return esq, dir_


def mover_colunas(arr: Arranjo, bw: float, novas: list[float | None]) -> Arranjo:
    """Posição das colunas de placas escolhida pelo engenheiro (z da esquerda para a direita;
    None mantém); as placas da coluna vão juntas, a ordenada não muda (Rodrigo, 05/11/2026).
    Valida a folga até a face lateral e o espaçamento horizontal mínimo na mesma camada; fora
    disso, ValueError."""
    col = arr.colunas
    if not novas or all(z is None for z in novas) or len(novas) != len(col):
        return arr
    destino = [float(z) if z is not None else c for z, c in zip(novas, col)]
    zmin, sh = _folga_z(arr)
    if min(destino) < zmin - 1e-6 or max(destino) > bw - zmin + 1e-6:
        raise ValueError(f"Placa a menos de {arr.esp.folga:g} cm da face lateral da viga.")
    mapa = dict(zip(col, destino))
    placas = [(mapa[round(z, 2)], o) for z, o in arr.placas]
    for o in {round(oo, 2) for _, oo in placas}:
        zs = sorted(z for z, oo in placas if abs(oo - o) < 0.01)
        if any(b - a < sh - 1e-6 for a, b in zip(zs, zs[1:])):
            raise ValueError(f"Placas a menos de {sh:g} cm entre eixos na mesma camada.")
    return Arranjo(arr.deitada, placas, arr.deslocado, arr.esp)


@dataclass
class Camada:
    """Uma camada do feixe ao longo da viga: polilinha (x, ordenada) da face inicial à final."""

    ordenada_inicio: float
    ordenada_fim: float
    pontos: list[tuple[float, float]]
    cordoalhas: int

    def ordenada(self, x: float) -> float:
        p = self.pontos
        for (xa, ya), (xb, yb) in zip(p, p[1:]):
            if xa <= x <= xb:
                return ya if xb == xa else ya + (yb - ya) * (x - xa) / (xb - xa)
        return p[0][1] if x < p[0][0] else p[-1][1]


@dataclass
class DetalheCabos:
    comprimento: float
    h: float
    bw: float
    medio: list[tuple[float, float]]
    arranjo_inicio: Arranjo
    arranjo_fim: Arranjo
    camadas: list[Camada]
    ancoragem_inicio: str
    ancoragem_fim: str
    eixos: list[tuple[float, float]] = field(default_factory=list)   # (x, ordenada média)
    desvio_inicio: float = DESVIO
    desvio_fim: float = DESVIO
    controles: dict = field(default_factory=dict)   # pontos de controle manuais das transições
    # tipo de cada camada pela quantidade de ancoragens ativas e passivas digitada (D76); vazio =
    # o tipo do TQS em todas as camadas da ponta
    padrao_inicio: list[str] = field(default_factory=list)
    padrao_fim: list[str] = field(default_factory=list)

    def ordenadas_nos_eixos(self) -> list[tuple[float, list[float]]]:
        """D57: em cada eixo, a ordenada de cada camada, de cima para baixo (prancha 006, cotas
        abaixo da viga); onde as camadas estão juntas no cabo médio, um valor só."""
        out = []
        for x, media in self.eixos:
            ords = sorted({round(c.ordenada(x), 1) for c in self.camadas}, reverse=True)
            if len(ords) == 1:
                ords = [media]          # camadas juntas: vale a ordenada escrita pelo TQS
            out.append((x, ords))
        return out


def _ordenada(perfil, x: float) -> float:
    for (xa, ya), (xb, yb) in zip(perfil, perfil[1:]):
        if xa <= x <= xb:
            return ya if xb == xa else ya + (yb - ya) * (x - xa) / (xb - xa)
    return perfil[0][1] if x < perfil[0][0] else perfil[-1][1]


def _inclinacao(perfil, x: float, dx: float = 5.0) -> float:
    return (_ordenada(perfil, x + dx) - _ordenada(perfil, x - dx)) / (2 * dx)


def _hermite(x0, y0, s0, x1, y1, s1, n) -> list[tuple[float, float]]:
    """Trecho cúbico de Hermite entre (x0, y0) e (x1, y1) com inclinações s0 e s1 (dy/dx)."""
    d = x1 - x0
    pts = []
    for k in range(n + 1):
        t = k / n
        h00, h10 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
        h01, h11 = -2 * t**3 + 3 * t**2, t**3 - t**2
        pts.append((x0 + d * t, h00 * y0 + h10 * d * s0 + h01 * y1 + h11 * d * s1))
    return pts


def inclinacao_no_controle(x0, y0, s0, xc, yc, x2, y2, s2) -> float:
    """Spline cúbica fixada nas pontas (inclinações s0 e s2) passando por (xc, yc): a
    inclinação no ponto de controle que dá curvatura contínua (C2) ali. Da condição de
    continuidade da segunda derivada em Hermite (Burden & Faires, Análise Numérica, spline
    fixada): h1·s0 + 2(h0 + h1)·s1 + h0·s2 = 3·(h1·d0 + h0·d1), com h0 = xc - x0, h1 = x2 - xc,
    d0 = (yc - y0)/h0 e d1 = (y2 - yc)/h1."""
    h0, h1 = xc - x0, x2 - xc
    d0, d1 = (yc - y0) / h0, (y2 - yc) / h1
    return (3 * (h1 * d0 + h0 * d1) - h1 * s0 - h0 * s2) / (2 * (h0 + h1))


def _transicao(medio, xr: float, o: float, xe: float,
               controle: tuple[float, float] | None = None) -> list[tuple[float, float]]:
    """Transição suave da camada (D56): começa no fim do trecho reto (xr, o), horizontal, e
    chega ao cabo médio em xe com a mesma ordenada e a mesma inclinação dele (curva de Hermite
    cúbica, tangente nas duas pontas). Vale nas duas pontas: no fim da viga xr > xe.

    ``controle`` (x, y): ponto de controle movido no editor (pedido do Rodrigo, 02/11/2026); a
    curva vira uma spline cúbica fixada que passa por ele, ainda horizontal no reto e tangente
    ao cabo médio, sem quina (C2). Fora do trecho entre xr e xe é ignorado."""
    ye, me = _ordenada(medio, xe), _inclinacao(medio, xe)
    d = xe - xr
    n = max(2, int(abs(d) // PASSO_CURVA))
    if controle is not None:
        xc, yc = controle
        f = (xc - xr) / d
        if 0.05 < f < 0.95:
            sc = inclinacao_no_controle(xr, o, 0.0, xc, yc, xe, ye, me)
            n0 = max(2, round(n * f))
            a = _hermite(xr, o, 0.0, xc, yc, sc, n0)
            b = _hermite(xc, yc, sc, xe, ye, me, max(2, n - n0))
            return a + b[1:]
    return _hermite(xr, o, 0.0, xe, ye, me, n)


def ponto_de_controle(medio, xr: float, o: float, xe: float,
                      controle: tuple[float, float] | None = None) -> tuple[float, float]:
    """Onde o editor mostra o ponto de controle da transição: o escolhido, ou o meio da curva
    automática (t = 0,5: x no meio, y = (o + ye)/2 - d·me/8)."""
    if controle is not None and 0.05 < (controle[0] - xr) / (xe - xr) < 0.95:
        return float(controle[0]), float(controle[1])
    ye, me = _ordenada(medio, xe), _inclinacao(medio, xe)
    d = xe - xr
    return xr + d / 2, (o + ye) / 2 - d * me / 8


def detalhar(medio: list[tuple[float, float]], bw: float, h: float, cordoalhas: int,
             ancoragem_inicio: str = "A", ancoragem_fim: str = "P",
             desvio_inicio: float = DESVIO, desvio_fim: float = DESVIO,
             deitada_inicio: bool | None = None, deitada_fim: bool | None = None,
             escritas: list[tuple[float, float]] | None = None,
             camadas_inicio: list[float | None] | None = None,
             camadas_fim: list[float | None] | None = None,
             colunas_inicio: list[float | None] | None = None,
             colunas_fim: list[float | None] | None = None,
             controles: dict[str, tuple[float, float]] | None = None,
             esp: Espacamentos = PADRAO,
             ativas: int | None = None) -> DetalheCabos:
    """Abre o cabo médio (já no gabarito da viga) em camadas nas duas pontas.

    Em cada ponta (D55 e D56): as placas ficam na face, centradas na ordenada do cabo médio ali;
    depois do tubo da ancoragem cada camada segue reta e horizontal por 50 cm e faz uma
    transição suave até tocar o cabo médio a ``desvio`` da face (variável por ponta). Entre os
    dois encontros, todas as camadas seguem o cabo médio. Vale para qualquer número de
    cordoalhas que caiba na face.
    As camadas do início e do fim são ligadas por ordem (de cima para baixo). ``escritas``: as
    ordenadas que o TQS escreveu (CaboTQS.estacoes); nos eixos valem elas, como na prancha.
    ``camadas_inicio`` / ``camadas_fim``: posição das camadas de placas movida à mão no editor
    (``mover_camadas``); o resto do traçado e as seções acompanham. ``controles``: ponto de
    controle da transição de cada camada, chave "ini:i" ou "fim:i" (``_transicao``).
    ``esp``: espaçamentos admissíveis das placas (D75), ajustáveis na importação.
    ``ativas``: quantidade de ancoragens ativas digitada (D76); as ``2 × cordoalhas - ativas``
    restantes são passivas e o tipo de cada camada sai de ``tipos_por_quantidade``. None: o tipo
    do TQS em todas as placas da ponta."""
    L = medio[-1][0]
    xs = [i * EIXOS for i in range(int(L // EIXOS) + 1)]
    if L - xs[-1] > 1e-6:
        xs.append(L)

    def media(x: float) -> float:
        for xe, o in escritas or []:
            if abs(xe - x) <= 1.0 or (x == L and abs(xe - L) <= 6.0):
                return o
        return round(_ordenada(medio, x), 1)

    # ordenada nas faces: a escrita pelo TQS (C3: 35 na face do P4, mesmo com o cabo do TQS
    # 5 cm mais comprido que a viga)
    a_ini = arranjo_placas(bw, h, cordoalhas, media(0.0), deitada_inicio, esp)
    a_fim = arranjo_placas(bw, h, cordoalhas, media(L), deitada_fim, esp)
    a_ini = mover_camadas(a_ini, h, camadas_inicio or [])
    a_fim = mover_camadas(a_fim, h, camadas_fim or [])
    a_ini = mover_colunas(a_ini, bw, colunas_inicio or [])
    a_fim = mover_colunas(a_fim, bw, colunas_fim or [])
    ci, cf = a_ini.camadas, a_fim.camadas
    if len(ci) != len(cf):
        # número de camadas diferente nas pontas: liga pela ordem, repetindo a última
        n = max(len(ci), len(cf))
        ci = ci + [ci[-1]] * (n - len(ci))
        cf = cf + [cf[-1]] * (n - len(cf))
    xe_i, xe_f = desvio_inicio, L - desvio_fim
    if xe_i > xe_f:
        raise ValueError("Viga curta demais para os dois desvios.")
    xr_i, xr_f = TUBO + RETO, L - TUBO - RETO
    if xe_i < xr_i + 20 or xe_f > xr_f - 20:
        raise ValueError(f"O encontro com o cabo médio precisa ficar a mais de "
                         f"{TUBO + RETO + 20:g} cm da face.")
    centro = [(x, y) for x, y in medio if xe_i < x < xe_f]
    camadas = []
    ctl = controles or {}
    for i, (oi, of) in enumerate(zip(ci, cf)):
        ini = _transicao(medio, xr_i, oi, xe_i, ctl.get(f"ini:{i}"))
        fim = _transicao(medio, xr_f, of, xe_f, ctl.get(f"fim:{i}"))
        pts = [(TUBO, oi), *ini, *centro, *reversed(fim), (L - TUBO, of)]
        camadas.append(Camada(oi, of, pts, a_ini.por_camada(oi)))
    eixos = [(x, media(x)) for x in xs]
    det = DetalheCabos(L, h, bw, medio, a_ini, a_fim, camadas, ancoragem_inicio,
                       ancoragem_fim, eixos, desvio_inicio, desvio_fim,
                       {k: tuple(v) for k, v in ctl.items()})
    if ativas is not None and ativas != quantidade_padrao(cordoalhas, ancoragem_inicio,
                                                          ancoragem_fim)[0]:
        det.padrao_inicio, det.padrao_fim = tipos_por_quantidade(
            a_ini, a_fim, ativas, ancoragem_inicio, ancoragem_fim)
    return det


# --------------------------------------------------------------------------------------------
# Quantidade de ancoragens ativas e passivas (D76, Rodrigo, 16/11/2026)
# --------------------------------------------------------------------------------------------

def quantidade_padrao(cordoalhas: int, ancoragem_inicio: str = "A",
                      ancoragem_fim: str = "P") -> tuple[int, int]:
    """(ativas, passivas) com uma placa por cordoalha em cada ponta e o tipo do TQS na ponta
    (monocordoalhas: C1 (2X) de 2 cordoalhas, A-P -> 4 ativas e 4 passivas, como na tabela)."""
    ativas = cordoalhas * [ancoragem_inicio, ancoragem_fim].count("A")
    return ativas, 2 * cordoalhas - ativas


def cordoalhas_por_ancoragens(ativas: int, passivas: int) -> int:
    """Cordoalhas da viga pela quantidade de ancoragens digitada: cada cordoalha tem uma placa
    em cada ponta, então ativas + passivas = 2 × cordoalhas."""
    ativas, passivas = int(ativas), int(passivas)
    if ativas < 0 or passivas < 0:
        raise ValueError("A quantidade de ancoragens não pode ser negativa.")
    total = ativas + passivas
    if total < 2 or total % 2:
        raise ValueError(f"{ativas} ativas + {passivas} passivas = {total} ancoragens: cada "
                         "cordoalha tem uma ancoragem em cada ponta, então a soma precisa ser par "
                         "(2 × o número de cordoalhas).")
    return total // 2


def _ativas_por_ponta(n: int, ativas: int, ancoragem_inicio: str,
                      ancoragem_fim: str) -> tuple[int, int]:
    """Placas ativas em cada ponta: primeiro na ponta que o TQS desenhou ativa, depois na outra
    (C1 da VP101, P-A, com 12 ativas e 10 passivas de 11 cordoalhas: 11 no fim e 1 no início)."""
    if not 0 <= ativas <= 2 * n:
        raise ValueError(f"{ativas} ancoragens ativas não cabem em {n} cordoalhas "
                         f"(no máximo {2 * n}, duas por cordoalha).")
    ordem = sorted((0, 1), key=lambda i: ([ancoragem_inicio, ancoragem_fim][i] != "A", i))
    k = [0, 0]
    resto = ativas
    for i in ordem:
        k[i] = min(resto, n)
        resto -= k[i]
    return k[0], k[1]


def _tipos_da_ponta(arr: Arranjo, k: int, lado: str) -> list[str]:
    """Camadas ativas que somam ``k`` placas, de preferência as de cima; o resto passivas. O tipo é
    por camada (como no desenho do TQS), então ``k`` precisa fechar camadas inteiras."""
    por = [arr.por_camada(o) for o in arr.camadas]
    possiveis = set()
    # todas as escolhas de camadas, as de cima primeiro (poucas camadas por face)
    for marca in sorted(itertools.product((1, 0), repeat=len(por)), reverse=True):
        soma = sum(m for m, s in zip(por, marca) if s)
        possiveis.add(soma)
        if soma == k:
            return ["A" if s else "P" for s in marca]
    plural = "placa ativa" if k == 1 else "placas ativas"
    raise ValueError(f"{k} {plural} no {lado} não fecham camadas inteiras: as camadas dessa face "
                     "têm " + " + ".join(str(m) for m in por) + " placas (de cima para baixo), "
                     "então dá para ter " + ", ".join(str(v) for v in sorted(possiveis))
                     + " ativas nela. Ajuste a quantidade ou o tipo por camada em Edição numérica "
                     "› Ancoragens.")


def tipos_por_quantidade(a_ini: Arranjo, a_fim: Arranjo, ativas: int, ancoragem_inicio: str,
                         ancoragem_fim: str) -> tuple[list[str], list[str]]:
    """Tipo de cada camada nas duas pontas para ``ativas`` ancoragens ativas no total (D76)."""
    n = len(a_ini.placas)
    k_ini, k_fim = _ativas_por_ponta(n, ativas, ancoragem_inicio, ancoragem_fim)
    return _tipos_da_ponta(a_ini, k_ini, "início"), _tipos_da_ponta(a_fim, k_fim, "fim")


def quantidade_desenhada(det: DetalheCabos, aj: "Ajustes") -> tuple[int, int]:
    """(ativas, passivas) como estão no desenho, contando as placas de cada camada (camadas
    «sem ancoragem» não entram)."""
    cont = {"A": 0, "P": 0, "": 0}
    for ponta, arr in (("ini", det.arranjo_inicio), ("fim", det.arranjo_fim)):
        for o, t in zip(arr.camadas, tipos_ancoragem(det, aj, ponta)):
            cont[t] += arr.por_camada(o)
    return cont["A"], cont["P"]


# --------------------------------------------------------------------------------------------
# Ajustes manuais da janela de detalhamento (passo 4)
# --------------------------------------------------------------------------------------------

@dataclass
class Cota:
    """Cota manual em coordenadas da viga (cm). Horizontal se y1 == y2, vertical se x1 == x2,
    alinhada nos outros casos. ``texto`` vazio: a medida."""

    x1: float
    y1: float
    x2: float
    y2: float
    texto: str = ""
    afastamento: float = 15.0

    @property
    def medida(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)


@dataclass
class Ajustes:
    """Pequenos ajustes do engenheiro sobre o detalhamento automático (Rodrigo, 02/11/2026).

    - ``eixos_extras``: x de eixos a mais, com a cota da elevação média (renumerados em ordem);
    - ``eixos_ocultos``: x de eixos automáticos a esconder;
    - ``secoes``: (nome, x) de seções transversais com a posição das cordoalhas;
    - ``ancoragens_inicio`` / ``ancoragens_fim``: por camada, de cima para baixo, "A" (ativa),
      "P" (passiva) ou "" (sem ancoragem desenhada); vazio = o tipo do TQS em todas;
    - ``cotas``: cotagem manual;
    - ``titulo``, ``quantidade`` (vigas iguais, "(2X)") e ``escala`` (1:escala);
    - ``textos``: textos do desenho editados na tela (chave do texto -> texto novo; ver
      ``protensao_dxf.chave_texto``; Rodrigo, 03/11/2026).
    """

    titulo: str = ""
    quantidade: int = 1
    escala: int = 50
    eixos_extras: list[float] = field(default_factory=list)
    eixos_ocultos: list[float] = field(default_factory=list)
    secoes: list[tuple[str, float]] = field(default_factory=list)
    ancoragens_inicio: list[str] = field(default_factory=list)
    ancoragens_fim: list[str] = field(default_factory=list)
    cotas: list[Cota] = field(default_factory=list)
    textos: dict[str, str] = field(default_factory=dict)
    nos: dict[float, float] = field(default_factory=dict)   # x do eixo -> ordenada do cabo
    baloes: dict[float, float] = field(default_factory=dict)  # x do eixo -> deslocamento do balão

    def titulo_completo(self, padrao: str) -> str:
        t = self.titulo.strip() or padrao
        return f"{t} ({self.quantidade}X)" if self.quantidade > 1 else t


def limites_no(h: float) -> tuple[float, float]:
    """Faixa da ordenada do cabo médio num nó editado: o gabarito menos o cobrimento do cabo."""
    return COB_CABO, h - COB_CABO


def _suave(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def editar_nos(medio: list[tuple[float, float]], nos: dict, refs: list[float], h: float
               ) -> list[tuple[float, float]]:
    """Cabo médio com as ordenadas editadas nos nós (encontro do cabo com os eixos; Rodrigo,
    05/11/2026). Cada nó leva o cabo à ordenada pedida (presa entre os cobrimentos) com uma
    correção suave que é nula, e de inclinação nula, nos eixos vizinhos e nas pontas: o cabo
    fora dos dois vãos de eixo vizinhos não muda e a inclinação no próprio nó fica a mesma.
    O perfil é refinado a cada 5 cm para a curva seguir a correção."""
    if not nos:
        return medio
    L = medio[-1][0]
    xs = []
    for (xa, _), (xb, _) in zip(medio, medio[1:]):
        n = max(1, math.ceil((xb - xa) / PASSO_CURVA - 1e-9))
        xs += [xa + (xb - xa) * i / n for i in range(n)]
    xs.append(L)
    ys = [_ordenada(medio, x) for x in xs]
    lo, hi = limites_no(h)
    pedidos = sorted((float(x), float(y)) for x, y in nos.items())
    referencias = sorted({0.0, L, *[float(r) for r in refs]})
    for x0, y0 in pedidos:
        if not 0.0 < x0 < L:
            continue
        y0 = min(max(y0, lo), hi)
        esq = [r for r in referencias + [x for x, _ in pedidos] if r < x0 - 0.5]
        dir_ = [r for r in referencias + [x for x, _ in pedidos] if r > x0 + 0.5]
        xa, xb = (max(esq) if esq else 0.0), (min(dir_) if dir_ else L)
        atual = [(x, y) for x, y in zip(xs, ys)]
        d = y0 - _ordenada(atual, x0)
        for i, x in enumerate(xs):
            if xa < x <= x0:
                w = _suave((x - xa) / (x0 - xa))
            elif x0 < x < xb:
                w = _suave((xb - x) / (xb - x0))
            else:
                continue
            # combinação convexa entre o cabo e a ordenada do nó: fica dentro dos limites
            ys[i] = min(max(ys[i] + d * w, lo), hi) if w > 0 else ys[i]
    return [(round(x, 2), round(y, 3)) for x, y in zip(xs, ys)]


def eixos_finais(det: DetalheCabos, aj: Ajustes) -> list[tuple[float, float]]:
    """Eixos automáticos menos os ocultos, mais os extras (ordenada média do cabo no x), em ordem."""
    base = [(x, o) for x, o in det.eixos
            if not any(abs(x - xo) < 0.5 for xo in aj.eixos_ocultos)]
    for x in aj.eixos_extras:
        if 0 <= x <= det.comprimento and not any(abs(x - xb) < 0.5 for xb, _ in base):
            base.append((x, round(_ordenada(det.medio, x), 1)))
    return sorted(base)


def tipos_ancoragem(det: DetalheCabos, aj: Ajustes, ponta: str) -> list[str]:
    """Tipo de ancoragem em cada camada da ponta ("ini" ou "fim"), de cima para baixo."""
    arr = det.arranjo_inicio if ponta == "ini" else det.arranjo_fim
    padrao = det.ancoragem_inicio if ponta == "ini" else det.ancoragem_fim
    pedido = aj.ancoragens_inicio if ponta == "ini" else aj.ancoragens_fim
    n = len(arr.camadas)
    base = det.padrao_inicio if ponta == "ini" else det.padrao_fim
    tipos = list(base) if len(base) == n else [padrao] * n
    for i, t in enumerate(pedido[:n]):
        t = (t or "").strip().upper()[:1]
        tipos[i] = t if t in ("A", "P") else ""
    return tipos


def feixes(n: int, max_feixe: int = MAX_FEIXE) -> list[int]:
    """Cordoalhas de cada feixe no trecho em que as camadas estão juntas: o menor número de
    feixes com no máximo ``max_feixe`` cada, repartidos por igual (6 -> 3 + 3, 9 -> 3 + 3 + 3)."""
    nf = max(1, math.ceil(n / max_feixe))
    base, resto = divmod(n, nf)
    return [base + (1 if i < resto else 0) for i in range(nf)]


def feixes_alinhados(arr: Arranjo, bw: float,
                     max_feixe: int = MAX_FEIXE) -> list[tuple[float, int]]:
    """Feixes (z do centro, cordoalhas) no trecho em que as camadas estão juntas.

    Regra do Rodrigo (02/11/2026): sempre que possível o feixe mantém o alinhamento das
    ancoragens, um feixe por coluna de placas, no z da coluna (V503: 2 colunas de 2 -> dois feixes
    de 2 em z = 5,5 e 13,5). Se alguma coluna passar de ``max_feixe`` cordoalhas, volta ao menor
    número de feixes repartidos por igual na largura (``feixes``)."""
    colunas: dict[float, int] = {}
    for z, _ in arr.placas:
        colunas[round(z, 3)] = colunas.get(round(z, 3), 0) + 1
    if max(colunas.values()) <= max_feixe:
        return sorted(colunas.items())
    grupos = feixes(len(arr.placas), max_feixe)
    return [(bw * (i + 0.5) / len(grupos), m) for i, m in enumerate(grupos)]


def arranjo_feixe(m: int) -> list[tuple[float, float]]:
    """Deslocamentos (dz, do) das cordoalhas de um feixe de ``m`` em relação ao centro, com as
    capas encostadas e sem sobrepor (Rodrigo, 03/11/2026): 2 lado a lado, 3 em triângulo (duas
    embaixo, uma em cima), 4 em malha 2 x 2; acima de 4, linhas de 2."""
    d = D_CORDOALHA
    if m <= 1:
        return [(0.0, 0.0)] * m
    if m == 2:
        return [(-d / 2, 0.0), (d / 2, 0.0)]
    if m == 3:
        a = d * math.sqrt(3) / 2                       # altura do triângulo equilátero
        return [(-d / 2, -a / 3), (d / 2, -a / 3), (0.0, 2 * a / 3)]
    linhas = math.ceil(m / 2)
    out = []
    for j in range(m):
        lin, col = divmod(j, 2)
        n_lin = 2 if (lin < linhas - 1 or m % 2 == 0) else 1
        dz = (col - 0.5) * d if n_lin == 2 else 0.0
        out.append((dz, ((linhas - 1) / 2 - lin) * d))
    return out


def _sem_sobrepor(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Cordoalhas a menos de um diâmetro (com a capa) uma da outra formam um feixe: lado a lado,
    em triângulo ou em 2 x 2 em volta do centro do grupo (``arranjo_feixe``). Se o feixe montado
    encostar em outro, os dois viram um grupo só, até nenhuma capa sobrepor."""
    n = len(pts)
    pai = list(range(n))

    def raiz(i: int) -> int:
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    def une(i: int, j: int) -> None:
        pai[raiz(i)] = raiz(j)

    lim = D_CORDOALHA - 1e-6
    for i in range(n):
        for j in range(i + 1, n):
            if math.dist(pts[i], pts[j]) < lim:
                une(i, j)
    out = list(pts)
    for _ in range(n):
        grupos: dict[int, list[int]] = {}
        for i in range(n):
            grupos.setdefault(raiz(i), []).append(i)
        out = list(pts)
        for membros in grupos.values():
            if len(membros) < 2:
                continue
            zc = sum(pts[i][0] for i in membros) / len(membros)
            oc = sum(pts[i][1] for i in membros) / len(membros)
            desl = sorted(arranjo_feixe(len(membros)), key=lambda t: (round(t[0], 6), -t[1]))
            ordem = sorted(membros, key=lambda i: (round(pts[i][0], 6), -pts[i][1]))
            for i, (dz, do) in zip(ordem, desl):
                out[i] = (zc + dz, oc + do)
        colisao = False
        for i in range(n):
            for j in range(i + 1, n):
                if raiz(i) != raiz(j) and math.dist(out[i], out[j]) < lim:
                    une(i, j)
                    colisao = True
        if not colisao:
            break
    return out


def secao_em(det: DetalheCabos, x: float, max_feixe: int = MAX_FEIXE) -> list[tuple[float, float]]:
    """Posição (z, ordenada) de cada cordoalha na seção x.

    Onde as camadas ainda estão abertas, cada cordoalha fica no z da sua placa (da ponta mais
    próxima) e na ordenada da sua camada. Onde já estão juntas no cabo médio, as cordoalhas formam
    feixes de no máximo ``max_feixe`` (limite dado pelo Rodrigo), um feixe por coluna de ancoragem
    sempre que possível (``feixes_alinhados``), no arranjo de ``arranjo_feixe``. Na transição,
    cordoalhas que chegam a menos de um diâmetro uma da outra já se arrumam lado a lado, em
    triângulo ou em 2 x 2, sem sobrepor (Rodrigo, 03/11/2026)."""
    arr = det.arranjo_inicio if x <= det.comprimento / 2 else det.arranjo_fim
    ords = [c.ordenada(x) for c in det.camadas]
    if max(ords) - min(ords) < 0.05:
        o = ords[0]
        out = []
        for zc, m in feixes_alinhados(arr, det.bw, max_feixe):
            out += [(zc + dz, o + do) for dz, do in arranjo_feixe(m)]
        return out
    out = []
    for c, o_ponta in zip(det.camadas, arr.camadas):
        o = c.ordenada(x)
        for z, oo in arr.placas:
            if abs(oo - o_ponta) < 0.01:
                out.append((z, o))
    return _sem_sobrepor(out)
