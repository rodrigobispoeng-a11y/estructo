"""Prévia das linhas de chamada e das cotas enquanto o comando corre (pedido do Eng. Rodrigo, 13/12/2026: «ao inserir
uma linha de chamada, o primeiro ponto é a origem da seta, com captura nos osnaps; ao clicar, aparecem uma linha
elástica e a prévia da caixa de texto onde o texto vai ficar; isso vale para todas as linhas de chamada» e «nas
cotas, depois do primeiro e do último ponto, a linha da cota já aparece presa ao mouse»). Sem Qt.

A mesma conta serve ao modelador (planta) e a todos os editores de documento (armaduras, folha, típicos, ampliado),
para que a prévia caia exatamente onde o desenho gravado cai: a geometria é a de `AnotacoesNucleo.desenhar_anotacao`
(patamar de 2 mm, folga de 1 mm, texto pelo meio da altura do bloco, lado pela direção da chamada) e a da cota é a de
`cotas.geometria`. Tudo em unidades do modelo; `mm` é quanto vale 1 mm de papel no modelo (N/1000 na escala 1:N).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho.fonte_romans import largura_do_texto, tracos_do_texto

# as mesmas medidas da chamada desenhada (estructo_ui.desenho2d.anotacoes.CHAMADA_MM), mm de papel
PATAMAR_MM = 2.0
FOLGA_MM = 1.0
SETA_COMPRIMENTO_MM = 2.5
SETA_LARGURA_MM = 1.2
CIRCULO_MM = 1.0
PONTO_MM = 0.6
MARGEM_CAIXA_MM = 0.5            # a caixa da prévia fica meio milímetro em volta do texto, para não tocar as letras
TEXTO_VAZIO = "TEXTO"            # texto ainda desconhecido (tag inteligente antes do 1º clique): a caixa de uma palavra
# altura da linha e linha de base (desde o topo) em alturas de maiúscula, da fonte Romans da tela; a vista passa as
# da fonte dela (`QFontMetricsF`), estes são os valores medidos com o Qt 6.12
ALTURA_LINHA = 1.6628
BASE_LINHA = 1.3322

Ponto = tuple[float, float]


@dataclass
class Previa:
    linhas: list[list[Ponto]] = field(default_factory=list)   # chamada, patamar e ponta (traço contínuo)
    texto: list[list[Ponto]] = field(default_factory=list)    # traços das letras, como vão ficar
    caixa: list[Ponto] = field(default_factory=list)          # contorno da caixa de texto (fechado, tracejado na tela)
    cheios: list[list[Ponto]] = field(default_factory=list)   # seta cheia e ponto (preenchidos)

    def vazia(self) -> bool:
        return not (self.linhas or self.texto or self.caixa or self.cheios)


def _linhas_do_texto(texto: str) -> list[str]:
    linhas = str(texto or "").split("\n")
    return linhas if any(l.strip() for l in linhas) else [TEXTO_VAZIO]


def bloco_de_texto(texto: str, cap: float, alt_linha: float = ALTURA_LINHA) -> tuple[float, float]:
    """(largura, altura) do bloco de texto no modelo, com maiúsculas de `cap`: a caixa de `TextoCad.boundingRect`."""
    linhas = _linhas_do_texto(texto)
    return max(largura_do_texto(l, cap) for l in linhas), alt_linha * cap * len(linhas)


def tracos_no_bloco(texto: str, cap: float, x0: float, y_topo: float, centrar: bool = False,
                    alt_linha: float = ALTURA_LINHA, base: float = BASE_LINHA) -> list[list[Ponto]]:
    """Traços das letras com o canto de cima à esquerda do bloco em (x0, y_topo), y para cima (como `TextoCad`)."""
    linhas = _linhas_do_texto(texto)
    largura = max(largura_do_texto(l, cap) for l in linhas) if centrar else 0.0
    saida = []
    for i, linha in enumerate(linhas):
        y0 = y_topo - (base + i * alt_linha) * cap
        polis, larg = tracos_do_texto(linha, cap)
        dx = (largura - larg) / 2 if largura else 0.0
        saida += [[(x0 + dx + x, y0 + y) for x, y in pl] for pl in polis if len(pl) >= 2]
    return saida


def _retangulo(x0: float, y0: float, x1: float, y1: float) -> list[Ponto]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


CHEIAS = ("Seta cheia", "Ponto")                  # pontas preenchidas


def ponta_da_chamada(ponta: Ponto, origem: Ponto, terminacao: str, mm: float,
                     tamanho_mm: float = 0.0) -> tuple[list[list[Ponto]], Ponto]:
    """O símbolo da ponta (seta, círculo ou ponto) e onde a linha termina, como `AnotacoesNucleo._ponta_chamada`;
    a seta cheia e o ponto são preenchidos (`CHEIAS`)."""
    comp = math.dist(ponta, origem)
    if comp <= 1e-12 or terminacao == "Sem ponta":
        return [], ponta
    ux, uy = (ponta[0] - origem[0]) / comp, (ponta[1] - origem[1]) / comp
    px, py = ponta
    if terminacao in ("Seta cheia", "Seta vazada", "Seta aberta"):
        c = (tamanho_mm or SETA_COMPRIMENTO_MM) * mm
        w = c * SETA_LARGURA_MM / SETA_COMPRIMENTO_MM / 2
        bx, by = px - ux * c, py - uy * c
        a, b = (bx - uy * w, by + ux * w), (bx + uy * w, by - ux * w)
        if terminacao == "Seta aberta":
            return [[a, (px, py), b]], ponta
        return [[(px, py), a, b, (px, py)]], ((bx, by) if c < comp else ponta)
    r = (CIRCULO_MM if terminacao == "Círculo" else PONTO_MM) * mm
    circulo = [(px + r * math.cos(t * math.pi / 8), py + r * math.sin(t * math.pi / 8)) for t in range(17)]
    return [circulo], ((px - ux * r, py - uy * r) if terminacao == "Círculo" and r < comp else ponta)


def _borda_da_caixa(cx: float, cy: float, meia_l: float, meia_a: float, alvo: Ponto) -> Ponto:
    """Onde o segmento centro → alvo sai do retângulo (o alvo dentro: o próprio centro)."""
    dx, dy = alvo[0] - cx, alvo[1] - cy
    if abs(dx) <= meia_l and abs(dy) <= meia_a:
        return (cx, cy)
    t = min(meia_l / abs(dx) if dx else math.inf, meia_a / abs(dy) if dy else math.inf)
    return (cx + dx * t, cy + dy * t)


def chamada(ponta: Ponto, cursor: Ponto, texto: str, altura_mm: float, mm: float, tipo: str = "Chamada",
            terminacao: str = "Seta cheia", margem_mm: float = 0.0, centrar: bool = False, tamanho_seta_mm: float = 0.0,
            alt_linha: float = ALTURA_LINHA, base: float = BASE_LINHA) -> Previa:
    """Prévia do texto com chamada (`tipo` «Chamada») ou da tag («Tag»: o texto centrado no cursor, com a forma em
    volta) com a ponta já clicada e o cursor no lugar do texto. Ponta e cursor juntos: só a ponta."""
    ponta, cursor = (float(ponta[0]), float(ponta[1])), (float(cursor[0]), float(cursor[1]))
    cap = float(altura_mm) * mm
    largura, altura = bloco_de_texto(texto, cap, alt_linha)
    folga = MARGEM_CAIXA_MM * mm
    p = Previa()
    if math.dist(ponta, cursor) <= 1e-12:
        simbolo, _fim = ponta_da_chamada(ponta, (ponta[0] - 1.0, ponta[1]), terminacao, mm, tamanho_seta_mm)
        p.linhas = simbolo
        if terminacao in CHEIAS:
            p.cheios = simbolo
        return p
    bx, by = cursor
    if tipo == "Tag":
        m = float(margem_mm) * mm
        meia_l, meia_a = largura / 2 + m, altura / 2 + m
        p.caixa = _retangulo(bx - meia_l - folga, by - meia_a - folga, bx + meia_l + folga, by + meia_a + folga)
        p.texto = tracos_no_bloco(texto, cap, bx - largura / 2, by + altura / 2, True, alt_linha, base)
        inicio = _borda_da_caixa(bx, by, meia_l, meia_a, ponta)
        simbolo, fim = ponta_da_chamada(ponta, inicio, terminacao, mm, tamanho_seta_mm)
        p.linhas = [[inicio, fim], *simbolo]
        p.cheios = simbolo if terminacao in CHEIAS else []
        return p
    lado = 1.0 if bx >= ponta[0] else -1.0
    patamar = (bx + lado * PATAMAR_MM * mm, by)
    x_texto = patamar[0] + lado * FOLGA_MM * mm
    x0 = x_texto if lado > 0 else x_texto - largura
    p.texto = tracos_no_bloco(texto, cap, x0, by + altura / 2, centrar, alt_linha, base)
    p.caixa = _retangulo(x0 - folga, by - altura / 2 - folga, x0 + largura + folga, by + altura / 2 + folga)
    simbolo, fim = ponta_da_chamada(ponta, cursor, terminacao, mm, tamanho_seta_mm)
    p.linhas = [[patamar, cursor, fim], *simbolo]
    p.cheios = simbolo if terminacao in CHEIAS else []
    return p


def texto_da_cota(g, altura_mm: float, mm: float, alt_linha: float = ALTURA_LINHA,
                  base: float = BASE_LINHA) -> list[list[Ponto]]:
    """Traços do número da cota com o pé da caixa do texto no centro de `g.ponto_texto`, girado de `g.angulo_texto`,
    como a cota gravada (`AnotacoesNucleo._desenhar_cota`: a caixa do texto apoiada no ponto)."""
    if g is None or not str(g.texto or "").strip():
        return []
    cap = float(altura_mm) * mm
    largura, _a = bloco_de_texto(g.texto.split("\n")[-1], cap, alt_linha)
    linhas = tracos_no_bloco(g.texto.split("\n")[-1], cap, -largura / 2, alt_linha * cap, False, alt_linha, base)
    ang = math.radians(float(g.angulo_texto or 0.0))
    c, s = math.cos(ang), math.sin(ang)
    x0, y0 = map(float, g.ponto_texto)
    return [[(x0 + c * x - s * y, y0 + s * x + c * y) for x, y in pl] for pl in linhas]
