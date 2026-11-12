"""Planta de lançamento em `QGraphicsView` (J.1, ADR-0006).

A cena Qt fica em metros do modelo; a vista inverte o y (y para cima, como no TQS e no CAD). O que se desenha vem de
`estructo.planta` (figuras com o ID do elemento) e os snaps de `estructo.geometria.snaps`; aqui só ficam o desenho,
o zoom, o arrasto e os cliques.

- Roda do mouse: zoom no cursor (o ponto sob o cursor fica parado). Botão do meio: arrastar a planta. Duplo clique
  do meio ou Enquadrar: tudo à vista.
- Escala da vista no rodapé (como a do Revit): é a escala do desenho impresso, não o zoom. Só os textos, títulos e
  símbolos mudam de tamanho: altura no papel (mm) × N (pedido de 09/11/2026); a geometria fica como está.
- Clique: escolhe o elemento do pavimento ativo (Ctrl soma ou tira); o acerto no pixel vence, senão o mais perto num
  raio de 5 px. Os vizinhos esmaecidos não pegam o clique.
- Snaps (ponto, interseção, perpendicular, ortogonal) com marcador; F10 (ou F8) liga e desliga o ortogonal, que
  trava em 0° e 90° ou, com o Sistema local do rodapé, no ângulo do usuário e nesse ângulo + 90°. Nos comandos que
  pedem ponto, digitar um número (distância), "x;y" (J.15f: a partir do ponto de referência ou do ponto base;
  "@dx;dy" é sinônimo), "#x;y" (absoluta) ou "r<ângulo" dá o ponto.
"""
from __future__ import annotations

import dataclasses
import json
import math

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QPolygonF, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsTextItem,
                               QGraphicsView, QLabel, QLineEdit, QMenu, QToolBar, QToolButton, QVBoxLayout, QWidget)

from estructo import planta as pl
from estructo import unidades as un
from estructo.geometria import formas as fm
from estructo.geometria import snaps as sn
from estructo.geometria.poligonos import DENTRO as pg_DENTRO, FORA as pg_FORA, centroide as pg_centroide
from estructo.geometria.poligonos import ponto_no_poligono as pg_ponto_no_poligono
from estructo.geometria.solidos import contorno_do_pilar, retangulo_pilar
from estructo.estilo_planta import EstiloPlanta
from estructo.modelo.elementos import ALTURA_ESCALA_MM, ALTURA_TITULO_MM, DESENHOS_COM_GRIP
from estructo.modelo.elementos import FONTE_PADRAO, fonte_na_tela
from estructo.geometria.coordenadas import Referencial
from estructo_ui.tema import CORES, TIPOGRAFIA

# J.3g: comandos de desenho temporário (aba Desenho); entre eles as linhas de construção continuam
COMANDOS_DESENHO = ("linha", "polilinha", "retangulo", "poligono", "circulo", "arco", "elipse")
# Enter ou botão direito concluem e voltam ao Selecionar (pedidos de 11/11/2026: o Selecionar é a base); o pilar,
# lançado a cada clique, termina assim
COMANDOS_QUE_CONCLUEM = ("viga", "bordo", "abertura", "linha", "polilinha", "pilar", "cota_continua", "hachura",
                         "vol_extrusao")
# J.3h: comandos que gravam desenho (texto e símbolos) na planta → (tipo do DesenhoPlanta, estilo, cliques)
COMANDOS_ANOTACAO = {"texto": ("Texto", "planta", 1), "nivel": ("Nível", "planta", 1),
                     "nivel_vista": ("Nível", "vista", 1), "inclinacao": ("Inclinação", "planta", 2),
                     "nota": ("Nota", "planta", 1), "eixo": ("Eixo", "Inclinado", 2),
                     "detalhes_tipicos": ("Detalhe", "", 1),          # J.20: ponto de inserção do detalhe típico escolhido
                     # pedido de 11/11/2026 09h04: três tipos de eixo; o estilo é a orientação
                     "eixo_horizontal": ("Eixo", "Horizontal", 2), "eixo_vertical": ("Eixo", "Vertical", 2),
                     "nivel_laje": ("NivelLaje", "", 1),       # 10/11/2026: marca de nível da laje no clique
                     # pedidos de 10/11/2026 04h59 a 05h01
                     "titulo_planta": ("Título", "planta", 1), "nuvem": ("Nuvem", "planta", 2),
                     "chamada": ("Chamada", "planta", 2), "tag": ("Tag", "planta", 2),
                     "furo_viga": ("FuroViga", "", 1),         # J.3b: clique na viga, no centro do furo
                     "dividir_viga": ("DividirViga", "", 1),   # J.15i: clique na viga, no ponto do corte
                     "ajustar_face": ("AjustarFace", "", 2),   # J.15k: clique na face da viga e na face do outro
                     "viga_viga": ("VigaViga", "", 2),         # J.15o: perto da ponta da viga 1 e da viga 2
                     # cotas (pedidos de 11/11/2026 00h28): o estilo leva a orientação ("" = pela posição)
                     "cota_linear": ("Cota linear", "", 3), "cota_alinhada": ("Cota alinhada", "", 3),
                     "cota_angular": ("Cota angular", "", 4), "cota_arco": ("Cota de arco", "", 4),
                     "cota_raio": ("Cota de raio", "", 2), "cota_diametro": ("Cota de diâmetro", "", 2),
                     "cota_continua": ("Cota linear", "", 3),   # a contínua segue da última até o Enter
                     # pedido de 11/11/2026 19h27: vértices até o Enter (dois cliques e Enter: retângulo)
                     "hachura": ("Hachura", "", 10 ** 6),
                     # N.2: sólidos de volumetria (o estilo é o tipo do sólido); a extrusão pede vértices até o Enter
                     "vol_caixa": ("Volumetria", "Caixa", 2), "vol_cilindro": ("Volumetria", "Cilindro", 2),
                     "vol_cone": ("Volumetria", "Cone", 2), "vol_extrusao": ("Volumetria", "Extrusão", 10 ** 6),
                     "vol_revolucao": ("Volumetria", "Revolução", 1)}
COMANDOS_VOLUMETRIA = tuple(k for k, v in COMANDOS_ANOTACAO.items() if v[0] == "Volumetria")
COMANDOS_COTA = tuple(k for k in COMANDOS_ANOTACAO if k.startswith("cota_"))
COMANDOS_COM_PARTE = ("viga_viga", "ajustar_face", "dividir_viga")   # J.15l3: o brilho mostra a parte escolhida
# J.3h: medidas dos símbolos em mm de papel (seguem a escala do desenho, como os títulos)
SIMBOLO_NIVEL_PLANTA_MM = {"raio": 1.6, "texto": 2.0, "folga": 1.0}
SETA_INCLINACAO_MM = {"comprimento": 2.5, "largura": 1.2, "folga_texto": 0.8}
# pedidos de 10/11/2026 04h59 a 05h01, em mm de papel: título da planta, nuvem de revisão, chamada e tag
TITULO_PLANTA_MM = {"entrelinha": 2.5}
NUVEM_MM = {"arco": 6.0, "bojo": 0.45}       # corda de cada arco e flecha (fração da corda) dos arcos da nuvem
CHAMADA_MM = {"seta_comprimento": 2.5, "seta_largura": 1.2, "circulo": 1.0, "ponto": 0.6, "patamar": 2.0,
              "folga": 1.0}
# estilo da borda da nota (padrão de traços em larguras da caneta)
# tipo de linha dos eixos (Estilos da planta, 10/11/2026)
# traços em mm de papel (traço, espaço, ...): no papel o padrão não depende da espessura da linha
LINHAS_EIXO_MM = {"Traço-ponto": [6.0, 1.5, 0.5, 1.5], "Tracejada": [4.0, 2.0], "Contínua": [],
                  "Pontilhada": [0.5, 1.5], "Traço-dois-pontos": [6.0, 1.5, 0.5, 1.5, 0.5, 1.5]}
PADROES_BORDA = {"Tracejada": [8.0, 4.0], "Pontilhada": [1.0, 3.0], "Traço-ponto": [12.0, 3.0, 1.0, 3.0]}
FOLGA_NOTA_MM = 1.5
TEXTO_NOTA = "#1E2633"                         # texto da nota: escuro sobre o fundo claro, em vista clara ou escura
# os mesmos marcados nas Capturas da barra de estado (J.19: o antigo "Ponto" virou Extremidade, Inserção, Centro,
# Quadrante e Nó)
SNAPS_PADRAO = ("Extremidade", "Inserção", "Centro", "Centro geométrico", "Quadrante", "Nó", "Interseção", "No eixo")
RAIO_CLIQUE_PX = 5
RAIO_SNAP_PX = 10
RAIO_IMA_PX = 14                               # px: captura magnética da viga no pilar (PLA-46)
RAIO_CANTO_PX = 8                              # px: o botão direito a até isso de um canto do pilar oferece o Ponto fixo
TIPOS_COM_GRIP = ("Pilar", "Viga", "Laje")     # PLA-37: títulos que se movem pelo grip (fundações quando existirem)
GRIP_PX = 9                                    # lado do grip do título da viga (px de tela)
MARCADOR_CONSISTENCIA_PX = 18                  # J.6: diâmetro do marcador da consistência (px de tela)
MARGEM_CENA = 1.0e5          # m em volta do desenho: no zoom mínimo a cena ainda é maior que qualquer monitor
ESCALA_MIN, ESCALA_MAX = 0.5, 20000.0      # px por metro
Z = {"Laje": 0, "Abertura": 1, "Bordo": 1.5, "Viga": 2, "Pilar": 3}
Z_VIZINHO, Z_ROTULO, Z_MARCADOR = -10, 5, 10
# padrão da hachura do esquema → padrão do Qt (espaçamento em pixels de tela, como a hachura clara)
ESTILOS_HACHURA = {"Sólida": Qt.BrushStyle.SolidPattern, "Diagonal": Qt.BrushStyle.BDiagPattern,
                   "Diagonal invertida": Qt.BrushStyle.FDiagPattern, "Cruzada": Qt.BrushStyle.CrossPattern,
                   "Cruzada diagonal": Qt.BrushStyle.DiagCrossPattern, "Horizontal": Qt.BrushStyle.HorPattern,
                   "Vertical": Qt.BrushStyle.VerPattern, "Pontilhada": Qt.BrushStyle.Dense6Pattern}

# Cores da planta (claro, escuro): contorno e preenchimento por tipo; vizinhos só com contorno claro.
_CORES = {
    False: {"Bordo": ("#C0392B", "#FFFFFF"), "Laje": ("#6B7A75", "#F1F4F3"), "Abertura": ("#1F5BB5", "#FFFFFF"), "Viga": ("#2E3B37", "#DCE2E0"),
            "Pilar": ("#1F2925", "#A3AEAA"), "vizinho": "#C3CBC8", "eixo": "#8A9894", "texto": "#2E3B37",
            "titulo": "#2E7D32", "nivel": "#00897B", "apoio": "#E0A800", "apoio_circulo": "#5B6B66", "dim_pilar": "#1F5BB5", "morre": "#8C8C8C", "hachura": "#C0392B", "hachura_clara": "#AEB6B3",
            "grade": "#EEF1F0", "grade_forte": "#DDE3E1", "x": "#C0504D", "y": "#4E9A57", "marcador": "#D98E04"},
    True: {"Bordo": ("#E06A5E", "#15191E"), "Laje": ("#93A29D", "#1F262E"), "Abertura": ("#4F7FD9", "#15191E"), "Viga": ("#C9D3CF", "#33404A"),
           "Pilar": ("#E3E9E7", "#5E6C76"), "vizinho": "#3E4A55", "eixo": "#6F7E79", "texto": "#D5DDDA",
           "titulo": "#6CCB72", "nivel": "#3FD9C2", "apoio": "#F7D774", "apoio_circulo": "#E3E9E7", "dim_pilar": "#6FA3FF", "morre": "#6E737A", "hachura": "#E06A5E", "hachura_clara": "#6A757D",
           "grade": "#1C2229", "grade_forte": "#252D36", "x": "#D06A66", "y": "#68B070", "marcador": "#F0A92B"},
}


def _aneis(figura: pl.Figura, com_abaixo: bool = False) -> QPainterPath:
    caminho = QPainterPath()
    caminho.setFillRule(Qt.FillRule.OddEvenFill)
    extra = (figura.contorno_abaixo,) if com_abaixo and figura.contorno_abaixo else ()
    if extra:                             # pilar com variação de seção: a união das duas para o clique
        caminho.setFillRule(Qt.FillRule.WindingFill)
    for anel in figura.contornos + figura.furos + extra:
        caminho.moveTo(*anel[0])
        for p in anel[1:]:
            caminho.lineTo(*p)
        caminho.closeSubpath()
    return caminho


# J.14b: chaves das cores da planta → (objeto, parte) do esquema de plotagem
FOLGA_TITULO_VIGA = 1.0   # unidades de anotação entre a face da viga e a linha de base do título
FATOR_BRILHO_PILAR = 0.6   # J.15l: o retângulo do brilho do pilar, em relação ao pilar
ALFA_BRILHO = 90           # J.15l: transparência do brilho (0–255)
ALFA_BRILHO_TITULO = 150  # pedido de 11/11/2026 18h27: o pontilhado em volta do título, discreto
COR_BRILHO_PILAR = "#00E5FF"     # pedido de 11/11/2026 19h17 (19h29: só no pilar): brilho ciano
ALFA_BRILHO_PILAR = 150   # transparência do brilho ciano do pilar (0–255)
RAIO_APOIO = 3.5          # J.15b: raio do símbolo de apoio, em unidades de anotação (era 6)
CHAVES_DO_ESQUEMA = {"vizinho": ("Vizinho", "linha"), "eixo": ("Viga", "eixo"), "texto": ("Texto", "texto"),
                     "titulo": ("Pilar", "titulo"), "nivel": ("Nível", "simbolo"), "apoio": ("Viga", "apoio"),
                     "apoio_circulo": ("Viga", "apoio"), "dim_pilar": ("Pilar", "dimensao"),
                     "morre": ("Pilar", "morre"), "hachura": ("Pilar", "hachura_continua"),
                     "hachura_clara": ("Pilar", "hachura_continua")}
# figura → (parte do contorno, parte do preenchimento)
PARTES_DA_FIGURA = {"Pilar": ("contorno", "preenchimento"), "Viga": ("face", "preenchimento"),
                    "Laje": ("contorno", "preenchimento"), "Abertura": ("contorno", ""), "Bordo": ("linha", "")}
BRANCO_PILAR_NASCE = "#FFFFFF"   # pedido de 11/11/2026: o pilar que nasce fica branco opaco nos dois fundos
ESPACAMENTO_HACHURA = 0.07     # m entre as linhas da hachura do pilar que continua (escala com o desenho)


def _detalhes(figura: pl.Figura) -> QPainterPath:
    """Hachura do pilar que continua e traços dos cantos do pilar que nasce (legenda do TQS); não pegam clique."""
    caminho = QPainterPath()
    segmentos = []
    if figura.preenchimento == "hachura":
        for anel in figura.contornos:
            segmentos += pl.linhas_hachura(anel, ESPACAMENTO_HACHURA)
    if figura.tracos_nos_cantos:
        for anel in figura.contornos:
            segmentos += pl.tracos_dos_cantos(anel)
    for a, b in segmentos:
        caminho.moveTo(*a)
        caminho.lineTo(*b)
    return caminho


def _caminho(figura: pl.Figura) -> QPainterPath:
    caminho = _aneis(figura)
    if figura.diagonais:              # abertura: as duas diagonais (como o X do TQS)
        for anel in figura.contornos:
            if len(anel) == 4:
                caminho.moveTo(*anel[0])
                caminho.lineTo(*anel[2])
                caminho.moveTo(*anel[1])
                caminho.lineTo(*anel[3])
    if figura.tipo == "Laje":
        for furo in figura.furos:
            if len(furo) == 4:
                caminho.moveTo(*furo[0])
                caminho.lineTo(*furo[2])
                caminho.moveTo(*furo[1])
                caminho.lineTo(*furo[3])
    return caminho


def _marcador(tipo: str) -> QPainterPath:
    """Símbolo do snap em pixels (o item ignora a escala da vista)."""
    c = QPainterPath()
    r = 6
    # J.19: os símbolos dos modos de captura do AutoCAD
    if tipo in ("Ponto", "Extremidade", "Vértice do pilar"):
        c.addRect(QRectF(-r, -r, 2 * r, 2 * r))
    elif tipo in ("Centro", "Tangente"):              # círculo; a tangente com o traço por cima
        c.addEllipse(QPointF(0, 0), r, r)
        if tipo == "Tangente":
            c.moveTo(-r, -r)
            c.lineTo(r, -r)
    elif tipo == "Centro geométrico":                 # círculo com a cruz
        c.addEllipse(QPointF(0, 0), r, r)
        c.moveTo(-r, 0)
        c.lineTo(r, 0)
        c.moveTo(0, -r)
        c.lineTo(0, r)
    elif tipo == "Nó":                                # círculo com o X
        c.addEllipse(QPointF(0, 0), r, r)
        k = r * 0.7
        c.moveTo(-k, -k)
        c.lineTo(k, k)
        c.moveTo(-k, k)
        c.lineTo(k, -k)
    elif tipo == "Quadrante":                         # losango
        c.moveTo(0, -r)
        c.lineTo(r, 0)
        c.lineTo(0, r)
        c.lineTo(-r, 0)
        c.closeSubpath()
    elif tipo == "Inserção":                          # dois quadrados encaixados
        c.addRect(QRectF(-r, -r, r * 1.2, r * 1.2))
        c.addRect(QRectF(-r * 0.2, -r * 0.2, r * 1.2, r * 1.2))
    elif tipo == "Interseção aparente":               # quadrado com o X
        c.addRect(QRectF(-r, -r, 2 * r, 2 * r))
        c.moveTo(-r, -r)
        c.lineTo(r, r)
        c.moveTo(-r, r)
        c.lineTo(r, -r)
    elif tipo == "Extensão":                          # três pontinhos
        for x in (-r, 0, r):
            c.addEllipse(QPointF(x, 0), 1.2, 1.2)
    elif tipo == "Paralelo":                          # //
        c.moveTo(-r, r)
        c.lineTo(0, -r)
        c.moveTo(0, r)
        c.lineTo(r, -r)
    elif tipo in ("Meio da face", "Ponto médio"):     # triângulo, como o ponto médio dos CADs
        c.moveTo(0, -r)
        c.lineTo(r, r)
        c.lineTo(-r, r)
        c.closeSubpath()
    elif tipo == "Interseção":
        c.moveTo(-r, -r)
        c.lineTo(r, r)
        c.moveTo(-r, r)
        c.lineTo(r, -r)
    elif tipo in ("No eixo", "Sobre a linha", "Mais próximo"):   # ampulheta, como o "mais próximo" dos CADs
        c.moveTo(-r, -r)
        c.lineTo(r, -r)
        c.lineTo(-r, r)
        c.lineTo(r, r)
        c.closeSubpath()
    elif tipo == "Perpendicular":
        c.moveTo(-r, r)
        c.lineTo(r, r)
        c.moveTo(0, r)
        c.lineTo(0, -r)
    else:                                             # ortogonal e ponto digitado
        c.addEllipse(QPointF(0, 0), r * 0.6, r * 0.6)
    return c


def _misturar(fundo: QColor, cor: QColor, alfa: float) -> QColor:
    """Cor opaca de `cor` com opacidade `alfa` sobre `fundo` (composição "over")."""
    return QColor.fromRgbF(*(fundo.getRgbF()[i] * (1 - alfa) + cor.getRgbF()[i] * alfa for i in range(3)), 1.0)



LADO_PONTO_FIXO_MM = 4.0     # PLA-47: catetos do triângulo do ponto fixo, em mm de papel


def _triangulo_do_canto(contorno, canto) -> QPainterPath:
    """Triângulo retângulo cheio no canto fixo, com os catetos sobre as duas arestas que saem do canto (em mm de
    papel, y para baixo, origem no canto)."""
    pts = list(contorno)
    k = min(range(len(pts)), key=lambda i: math.dist(pts[i], canto)) if pts else 0
    caminho = QPainterPath(QPointF(0, 0))
    if len(pts) < 3:
        return caminho
    for viz in (pts[k - 1], pts[(k + 1) % len(pts)]):
        dx, dy = viz[0] - pts[k][0], viz[1] - pts[k][1]
        n = math.hypot(dx, dy) or 1.0
        caminho.lineTo(LADO_PONTO_FIXO_MM * dx / n, -LADO_PONTO_FIXO_MM * dy / n)
    caminho.closeSubpath()
    return caminho


# Símbolos do Eng. Rodrigo (blocos DXF de 09/11/2026, desenhados em cm na escala 1:75): medidas em mm de papel
# (cm × 10 / 75), que a planta converte pela escala da vista. Corte (bloco _CORTEA): trecho cheio de 60,8 cm, triângulo
# de 40,2 a 60,6 cm do lado de dentro do trecho com 20,5 cm de altura, letra começando a 30 cm dele (centro a ~3,1 mm)
# e 5 cm acima da linha; o triângulo fica na ponta de fora (correção do Eng. Rodrigo, 09/11/2026 20h54).
SIMBOLO_CORTE_MM = {"trecho": 8.11, "tri_ini": 5.36, "tri_fim": 8.08, "tri_altura": 2.73, "letra": 3.1,
                    "texto": 2.67, "folga_letra": 0.67}
# Nível da laje em corte: triângulo de 15 × 15 cm com a ponta no nível, haste de 7,5 cm, chamada de 67,5 cm, texto de
# 13,5 cm a 3,375 cm acima da chamada.
SIMBOLO_NIVEL_MM = {"triangulo": 2.0, "haste": 1.0, "chamada": 9.0, "texto": 1.8, "folga_texto": 0.45}

ITENS_DO_CORTE = ("corte", "interrupcao", "escopo_corte", "linha_corte", "titulo_corte", "vista_corte", "nivel_corte",
                  "seta_corte")


def _pai_do_item(item):
    """O item pai, ou None. Não chama parentItem() num item de topo: no PySide 6.12 essa chamada passa a posse do item
    de topo para o Python, e o item some da cena quando o objeto Python é coletado (o eixo da viga sumia depois do
    brilho de seleção passar por ele, pedido de 11/11/2026 08h59)."""
    return None if item.topLevelItem() is item else item.parentItem()


def _caminho_cruza(caminho: QPainterPath, retangulo: QRectF) -> bool:
    """O traço (aberto ou fechado) toca o retângulo: um ponto dentro ou um segmento cruzando um lado. O intersects do
    Qt fecha os caminhos abertos (uma linha inclinada pegaria a caixa no triângulo que ela não desenha)."""
    from estructo.geometria import poligonos as pg
    if retangulo.contains(caminho.boundingRect()):
        return True
    cantos = [(retangulo.left(), retangulo.top()), (retangulo.right(), retangulo.top()),
              (retangulo.right(), retangulo.bottom()), (retangulo.left(), retangulo.bottom())]
    lados = list(zip(cantos, cantos[1:] + cantos[:1]))
    for poligono in caminho.toSubpathPolygons():
        pts = [(q.x(), q.y()) for q in poligono]
        if any(retangulo.contains(QPointF(*q)) for q in pts):
            return True
        for a, b in zip(pts, pts[1:]):
            if any(pg.segmentos_se_tocam(a, b, c, d) for c, d in lados):
                return True
    return False


def _descendentes(item) -> list:
    """Todos os itens abaixo de `item` (filhos, netos...)."""
    saida = []
    for filho in item.childItems():
        saida += [filho, *_descendentes(filho)]
    return saida


def _ident_do_item(item) -> str:
    """ID que o clique escolhe num item da planta: o elemento do pavimento ativo ou o corte (J.1h); "" se nenhum.
    A laje sem contorno (J.3c) se escolhe pelo título (dado 4 no título e nos textos dele)."""
    dono = item
    while dono is not None:
        if dono.data(4):
            return dono.data(4)
        dono = _pai_do_item(dono)
    if item.data(1) == "ativo" and item.data(0):
        return item.data(0)
    if item.data(1) in ITENS_DO_CORTE and item.data(2):
        return item.data(2)
    return ""

# marca de nível (círculo com cruz, traço e o nível em cima), em unidades locais da anotação; pedido de 11/11/2026
# 08h59: o texto encosta no círculo e o traço acaba logo depois do texto
TEXTO_NIVEL_X = 7.0           # início do texto: raio do círculo (5) + 2
FOLGA_TRACO_NIVEL = 3.0       # o traço passa 3 unidades do fim do texto


def _simbolo_de_nivel(cx: float, cy: float, largura_texto: float) -> QPainterPath:
    simbolo = QPainterPath()
    simbolo.addEllipse(QPointF(cx, cy), 5, 5)
    simbolo.moveTo(cx - 8, cy)
    simbolo.lineTo(cx + TEXTO_NIVEL_X + largura_texto + FOLGA_TRACO_NIVEL, cy)
    simbolo.moveTo(cx, cy - 9)
    simbolo.lineTo(cx, cy + 9)
    return simbolo


class _ItemFigura(QGraphicsPathItem):
    """Figura de um elemento. A forma do clique é só a área dos anéis: o padrão do Qt soma a largura da caneta em
    unidades da cena (1 m com a caneta cosmética) e as diagonais do X."""

    def __init__(self, figura: pl.Figura) -> None:
        super().__init__(_caminho(figura))
        self._forma = _aneis(figura, com_abaixo=True)

    def shape(self) -> QPainterPath:  # noqa: D102 (nome do Qt)
        return self._forma

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.path().boundingRect().united(self._forma.boundingRect())


def caminho_da_cota(g, simbolo: str, tam: float) -> tuple[QPainterPath, QPainterPath]:
    """Linhas, arcos e símbolos de uma cota (11/11/2026): (traços, preenchidos), em metros do modelo; `tam` é o
    tamanho do símbolo já em metros (mm de papel × escala)."""
    tracos, cheios = QPainterPath(), QPainterPath()
    for a, b in g.linhas:
        tracos.moveTo(*a)
        tracos.lineTo(*b)
    for (cx, cy), r, inicio, varredura in g.arcos:
        ret = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        t0 = math.radians(inicio)
        tracos.moveTo(cx + r * math.cos(t0), cy + r * math.sin(t0))
        tracos.arcTo(ret, -inicio, -varredura)           # a cena tem o y para cima: o anti-horário vira horário
    for (x, y), graus in g.simbolos:
        t = math.radians(graus)
        u = (math.cos(t), math.sin(t))
        n = (-u[1], u[0])
        if simbolo in ("Tick arquitetônico", "Oblíquo"):
            d = tam / 2
            k = ((u[0] + n[0]) / math.sqrt(2), (u[1] + n[1]) / math.sqrt(2))   # 45° com a linha
            tracos.moveTo(x - k[0] * d, y - k[1] * d)
            tracos.lineTo(x + k[0] * d, y + k[1] * d)
        elif simbolo.startswith("Seta"):
            base = (x - u[0] * tam, y - u[1] * tam)
            w = tam / 6 if simbolo != "Seta aberta" else tam / 4
            p1 = (base[0] + n[0] * w, base[1] + n[1] * w)
            p2 = (base[0] - n[0] * w, base[1] - n[1] * w)
            alvo = cheios if simbolo == "Seta cheia" else tracos
            alvo.moveTo(*p1)
            alvo.lineTo(x, y)
            alvo.lineTo(*p2)
            if simbolo != "Seta aberta":
                alvo.closeSubpath()
        elif simbolo.startswith("Ponto"):
            r = tam / 4
            (cheios if simbolo == "Ponto" else tracos).addEllipse(QPointF(x, y), r, r)
    return tracos, cheios


class _Canvas(QGraphicsView):
    def __init__(self, dona: "VistaPlanta") -> None:
        super().__init__(dona)
        self.dona = dona
        self.setObjectName("plantaCanvas")
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._arrasto = None

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.dona.cursor_na_planta = False         # Mover pelo ribbon ou pelo 3D: prende pelo centro da seleção
        self.dona.apagar_brilho()                  # J.15l: o mouse saiu, o brilho some
        super().leaveEvent(evento)

    def wheelEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        passos = evento.angleDelta().y() / 120.0
        if passos:
            self.dona.zoom_em(evento.position(), 1.2 ** passos)
        evento.accept()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = evento.position()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        elif evento.button() == Qt.MouseButton.LeftButton:
            # Ctrl ou Shift somam à seleção (Shift: pedido de 11/11/2026 18h38, viga entre dois pilares)
            mods = evento.modifiers()
            ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            self.dona.clique(evento.position(), ctrl or bool(mods & Qt.KeyboardModifier.ShiftModifier), ctrl)
        elif evento.button() == Qt.MouseButton.RightButton:
            self.dona.botao_direito(evento.position(), evento.globalPosition().toPoint())
        evento.accept()

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self.dona._arrasto_rotulo is not None:
            self.dona.arrastar_rotulo(evento.position())
        elif self.dona._arrasto_corte is not None:
            self.dona.arrastar_grip_corte(evento.position())
        elif self.dona._arrasto_vertice is not None:
            self.dona.arrastar_vertice(evento.position())
        elif self.dona._caixa is not None:
            self.dona.arrastar_caixa(evento.position())
        elif self._arrasto is not None:
            delta = evento.position() - self._arrasto
            self._arrasto = evento.position()
            self.dona.arrastar(delta.x(), delta.y())
        else:
            self.dona.mover_cursor(evento.position())
        evento.accept()

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.soltar_rotulo(evento.position())
            self.dona.soltar_grip_corte(evento.position())
            self.dona.soltar_vertice(evento.position())
            self.dona.soltar_caixa(evento.position())
            self.dona.soltar_arrasto_da_selecao(evento.position())
        if evento.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = None
            self.viewport().unsetCursor()
        evento.accept()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.dona.enquadrar()
        elif evento.button() == Qt.MouseButton.LeftButton and self.dona.comando is None:
            # pedido de 10/11/2026: dois cliques no vazio maximizam a vista; num elemento, abrem as propriedades
            self.dona.duploClique.emit(self.dona.elemento_em(evento.position()))
        evento.accept()

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        if evento.key() in (Qt.Key.Key_F10, Qt.Key.Key_F8):
            self.dona.alternar_ortogonal()
        elif evento.key() == Qt.Key.Key_Escape:
            self.dona.cancelar()
        elif evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.dona.comando in COMANDOS_QUE_CONCLUEM:
            self.dona.concluir_e_selecionar()
        elif evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.dona.comando == "laje":
            self.dona.confirmar_vazio()
        elif evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.dona.comando is None:
            self.dona.repetirPedido.emit()              # PLA-50: sem comando, o Enter repete o último
        elif evento.key() in (Qt.Key.Key_F2, Qt.Key.Key_F4) and self.dona.lancamento is not None:
            self.dona.teclaLancamento.emit("F2" if evento.key() == Qt.Key.Key_F2 else "F4")
        elif (evento.key() == Qt.Key.Key_U and self.dona.comando is not None
              and not evento.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            if not self.dona.desfazer_ponto():               # U: desfaz o último ponto do comando (11/11/2026)
                self.dona.cursorMudou.emit("U: nenhum ponto para desfazer")
        elif (evento.key() == Qt.Key.Key_C and self.dona.pontos_em_andamento()
              and not evento.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            if not self.dona.fechar_poligonal():
                self.dona.cursorMudou.emit("Fechar (C): são precisos três pontos ou mais")
        elif (evento.key() == Qt.Key.Key_F and self.dona.comando is None
              and not evento.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
              and self.dona.referencia_no_grip()):
            pass                                        # F no grip: ponto de referência (19h38)
        elif (evento.key() in (Qt.Key.Key_M, Qt.Key.Key_A, Qt.Key.Key_F) and self.dona.comando is not None
              and not evento.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
              and self.dona.tecla_auxiliar(evento.text() or chr(evento.key()))):
            pass                                        # M, A, F: teclas auxiliares do comando (09/11/2026)
        elif (evento.text() and evento.text()[0].isalpha() and self.dona.comando is None
              and not evento.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            self.dona.textoComando.emit(evento.text())  # M+Enter: a letra vai para a linha de comando
        elif evento.key() == Qt.Key.Key_Delete:
            self.dona.apagarPedido.emit()            # a janela apaga a seleção (ação do modelo, Ctrl+Z desfaz)
        elif evento.text() and (evento.text()[0].isdigit() or evento.text()[0] in "@#-+.,"):
            self.dona.entrada.setFocus()             # digitar na planta escreve na entrada de distância
            self.dona.entrada.setText(self.dona.entrada.text() + evento.text())
        else:
            super().keyPressEvent(evento)

    def drawBackground(self, painter: QPainter, retangulo: QRectF) -> None:  # noqa: N802
        painter.fillRect(retangulo, self.dona.fundo_pintado())
        self.dona.desenhar_grade(painter, retangulo)


class VistaPlanta(QWidget):
    # estilos do desenho da planta do projeto aberto (a janela principal atualiza, como o Vista3D.estilo_projeto)
    estilo_projeto: EstiloPlanta = EstiloPlanta()
    """Planta de lançamento de um pavimento, com os vizinhos esmaecidos."""
    elementoClicado = Signal(str, bool)       # ID do elemento ("" = vazio) e se foi Ctrl + clique
    cursorMudou = Signal(str)                 # coordenadas, snap e distância, para a barra de estado
    parametrosPedidos = Signal()              # Exibir › Parâmetros de visualização (11/11/2026 10h16)
    snapsMudaram = Signal(object)             # F10/F8 ou o rodapé trocou o ortogonal: a barra de estado acompanha
    corteDesenhado = Signal(object, object, str, float)   # J.1c: pontas (m), tipo e profundidade da vista (m)
    corteEditado = Signal(str, object, object, float)     # J.1h: id do corte, pontas novas (m) e profundidade (m)
    apagarPedido = Signal()                   # Delete na planta: apagar os elementos selecionados
    caixaSelecionou = Signal(object, bool)    # caixa de seleção: IDs pegos e se soma (Ctrl) à seleção atual
    menuPedido = Signal(object, str, str)     # J.1k: botão direito na seleção: posição global, elemento, canto do pilar
    espelharPedido = Signal(object, object)   # 22h34: os dois pontos do eixo de simetria (m)
    rodarPedido = Signal(object, float)       # J.4: centro (m) e ângulo (rad, anti-horário) do Rodar
    escalarPedido = Signal(object, float)     # J.13: ponto base (m) e fator do Escalar
    textoMultiplicado = Signal(str, float)    # J.15m: valor digitado no grip de escala do texto (2 = 2x)
    verticeMovido = Signal(str, int, object)  # grip no vértice (09/11/2026): ID do pilar/viga, índice e ponto novo (m)
    rotuloMovido = Signal(str, object)        # grip do título: ID da viga e o deslocamento novo (m) ou None (automático)
    pontoClicado = Signal(float, float)       # ponto (m) depois dos snaps, para os comandos de lançamento (J.2)
    origemEscolhida = Signal(float, float)    # J.19c: o ponto conhecido (interno) da Transformação global
    elementoLancado = Signal(str, object)     # J.2: "Pilar" com [ponto] ou "Viga" com os pontos do eixo (m)
    teclaLancamento = Signal(str)             # J.2: F2 (ponto de inserção ou alinhamento) e F4 (gira o pilar 90°)
    encontroClicado = Signal(object, str, str)   # J.2c: (ponto, id_a, id_b) do encontro de vigas escolhido
    escNoSelecionar = Signal()                # Esc no Selecionar (18h38: encerra a viga entre dois pilares)
    duploClique = Signal(str)                 # 10/11/2026: dois cliques sem comando: ID do elemento ("" = vazio)
    repetirPedido = Signal()                  # PLA-50: botão direito (sem seleção) ou Enter sem comando: repete o último
    previaMudou = Signal(object)              # J.2g: (tipo, pontos) do elemento em lançamento, ou None (prévia no 3D)
    lajeLancada = Signal(object, object)      # J.2e: contorno do vazio e posição do título (m)
    lancamentoEncerrado = Signal()            # J.2: Esc ou Selecionar saiu do lançamento
    moverPedido = Signal(object, object)      # J.2d: ponto base e destino (m) do Mover da seleção
    estenderPedido = Signal(object, object, object)   # 10/11/2026: ponto base, destino e caixa de cruzamento (m)
    copiaBase = Signal(object)                # J.2d (PLA-41): ponto base do Copiar (Ctrl+Shift+C)
    colarPedido = Signal(object)              # J.2d (PLA-41): ponto onde vai o ponto base da cópia (Ctrl+V)
    textoComando = Signal(str)                # J.2d: letra digitada na planta vai para a linha de comando (M+Enter)
    medidaFeita = Signal(float)               # 11/11/2026: Medir concluído (m); a planta volta ao Selecionar
    cadeadoClicado = Signal(str)              # J.15g1: ID da cota cujo cadeado foi clicado
    desenhoPedido = Signal(str, str, object)  # J.3h: tipo e estilo do DesenhoPlanta e os pontos clicados (m)

    def __init__(self, parent: QWidget | None = None, fundo_escuro: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("vistaPlanta")
        from estructo_ui.tema.qt import registrar_fontes
        registrar_fontes()                              # OpenGost (pedido de 11/11/2026 21h22), uma vez por sessão
        self.fundo_escuro = fundo_escuro
        self.edificio = None
        self.contornos_furo_viga: dict[str, list] = {}    # furo de viga → quadro (brilho, 19h30)
        self.pavimento_ativo: str | None = None
        self.vizinhos = pl.VIZINHOS_PADRAO
        self.figuras: list[pl.Figura] = []
        self.referencias = sn.Referencias()
        self.selecao: frozenset[str] = frozenset()
        self.itens: dict[str, list[QGraphicsItem]] = {}
        self.vazios: list = []                    # painéis fechados por vigas sem laje (X azul)
        self.rotulos: dict[str, QGraphicsItem] = {}   # título de cada elemento do ativo (para o grip)
        self._arrasto_rotulo: tuple | None = None     # (ID, ponto inicial do modelo, posição inicial do título)
        self._arrasto_corte: tuple | None = None      # J.1h: (corte, "a"/"b"/"profundidade") do grip arrastado
        self.grips_corte: list = []                   # J.1h: alças das pontas e da profundidade do corte escolhido
        self._arrasto_vertice: tuple | None = None    # grip no vértice: (ID, índice, vértices) do arrasto
        self._grip_pendente: tuple | None = None      # J.15n: grip clicado sem arrastar; o próximo clique é o destino
        self.linha_escolhida: int | None = None        # J.15n: linha de construção escolhida (índice), com 3 grips
        self.referencia_grip = None                    # J.15m: posição do grip antes (a escala do texto mede por ele)
        self.grips_vertice: list = []                 # alças dos vértices do pilar ou da viga escolhida
        self.marcadores_consistencia: list = []       # J.6: ocorrências da consistência (consistencia_planta.Marcador)
        self.itens_marcadores: list = []
        self.grip = QGraphicsRectItem(-GRIP_PX / 2, -GRIP_PX / 2, GRIP_PX, GRIP_PX)
        self.grip.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)   # alça de tela, tamanho fixo
        self.grip.setZValue(Z_MARCADOR)
        self.grip.setData(1, "grip")
        self.grip.setVisible(False)
        # grip da dimensão (pedido de 10/11/2026): leva só a seção; o do título leva os dois. Losango, para não confundir
        self.grip_dim = QGraphicsRectItem(-GRIP_PX / 2, -GRIP_PX / 2, GRIP_PX, GRIP_PX)
        self.grip_dim.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.grip_dim.setRotation(45)
        self.grip_dim.setZValue(Z_MARCADOR)
        self.grip_dim.setData(1, "grip")
        self.grip_dim.setVisible(False)
        self.rotulos_dim: dict[str, tuple] = {}       # dimensão de cada elemento do ativo: (texto, linha de cima ou None)
        self.partes_rotulo: dict[str, list] = {}      # textos do título e da dimensão com o pincel de antes (seleção)
        self.base: tuple[float, float] | None = None       # ponto base do comando (Medir; lançamentos no J.2)
        self.comando: str | None = None
        self.base2: tuple[float, float] | None = None      # segunda ponta do corte, à espera da profundidade
        self.caixa_cortes: QRectF | None = None            # cortes do pavimento inteiro desenhados abaixo da planta
        self._caixa: tuple | None = None                   # caixa de seleção em curso: (pixel inicial, Ctrl)
        self.caixa_selecao = QGraphicsRectItem()
        self.caixa_selecao.setZValue(Z_MARCADOR)
        self.caixa_selecao.setData(1, "caixa_selecao")
        self.caixa_selecao.setVisible(False)
        self.ultimo_snap: sn.Snap | None = None
        self.ponto_cursor: tuple[float, float] | None = None
        self.cursor_na_planta = False      # o mouse está sobre a planta (o Mover flutuante prende a seleção nele)
        self.cadeia_cota = None            # cota contínua: (último ponto, posição da linha, orientação)
        self.cadeia_cota_id = ""           # J.15g1: identificador gravado nos elos da cota contínua em andamento
        self.medida: float | None = None
        self.grade_ligada = True
        self.sistema_local = False               # ortogonal no ângulo do usuário (senão 0° e 90°)
        self.angulo_local = 0.0                  # graus, anti-horário a partir do x
        self.hachuras_ligadas = True             # hachura cinza-claro (modelo de vista; o rodapé troca na hora)
        self.snaps_ligados: set[str] = set(SNAPS_PADRAO)   # a janela principal liga às Capturas da barra de estado
        self.texto_cursor = ""
        self._enquadrar_pendente = True          # até o primeiro zoom ou arrasto, cada novo tamanho enquadra

        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.barra = QToolBar()
        self.barra.setObjectName("barraPlanta")
        self.botao_selecionar = QToolButton()
        self.botao_selecionar.setText("Selecionar")
        self.botao_selecionar.setObjectName("plantaSelecionar")
        self.botao_selecionar.setToolTip("Selecionar (Esc): clique no elemento; arrastar da esquerda para a direita "
                                         "pega o que fica todo dentro da caixa, da direita para a esquerda o que ela "
                                         "cruza; Ctrl soma à seleção")
        self.botao_selecionar.setCheckable(True)
        self.botao_selecionar.setChecked(True)
        self.botao_selecionar.clicked.connect(lambda *_: self.ativar_selecionar())
        self.barra.addWidget(self.botao_selecionar)
        self.botao_medir = QToolButton()
        self.botao_medir.setText("Medir")
        self.botao_medir.setObjectName("plantaMedir")
        self.botao_medir.setToolTip("Distância entre dois pontos, com os snaps (Esc cancela)")
        self.botao_medir.setCheckable(True)
        self.botao_medir.toggled.connect(self._definir_medir)
        self.barra.addWidget(self.botao_medir)
        self.botao_corte = QToolButton()
        self.botao_corte.setText("Corte")
        self.botao_corte.setObjectName("plantaCorte")
        self.botao_corte.setToolTip("Corte rebatido: indique as duas pontas do alinhamento (com os snaps); a seção "
                                    "das vigas e lajes aparece rebatida na planta (Esc cancela, Ctrl+Z desfaz)")
        self.botao_corte.setCheckable(True)
        self.botao_corte.toggled.connect(self._definir_corte)
        # tipo do corte: junto das vigas (sobre a planta, laje só num trecho) ou o pavimento inteiro (abaixo da planta)
        self.tipo_corte = "local"
        menu_corte = QMenu(self.botao_corte)
        grupo = QActionGroup(menu_corte)
        self.acoes_corte: dict[str, QAction] = {}
        for tipo, texto in (("local", "Corte junto das vigas (sobre a planta)"),
                            ("completo", "Corte do pavimento inteiro (abaixo da planta)"),
                            ("edificio", "Corte do edifício (só a linha e a letra, em todas as plantas)")):
            acao = menu_corte.addAction(texto)
            acao.setCheckable(True)
            acao.setChecked(tipo == self.tipo_corte)
            grupo.addAction(acao)
            acao.triggered.connect(lambda _=False, t=tipo: self.definir_tipo_corte(t))
            self.acoes_corte[tipo] = acao
        self.botao_corte.setMenu(menu_corte)
        self.botao_corte.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        from estructo_ui import expandir_ao_passar
        expandir_ao_passar.ligar(self.botao_corte)      # J.25: a lista abre ao parar o mouse no botão
        self.barra.addWidget(self.botao_corte)
        # forma da abertura e do fechamento de bordo (pedido de 10/11/2026 00h14): retângulo por dois cantos, círculo
        # por centro e raio, ou polígono por cliques
        self.combo_forma = QComboBox()
        self.combo_forma.setObjectName("plantaForma")
        for texto, valor in (("Retangular", "Retangular"), ("Circular", "Circular"), ("Poligonal (cliques)", "Poligonal")):
            self.combo_forma.addItem(texto, valor)
        self.combo_forma.setToolTip("Retangular: dois cantos opostos. Circular: centro e um ponto do círculo (o raio "
                                    "pode ser digitado). Poligonal: um clique por vértice, Enter conclui")
        self.combo_forma.currentIndexChanged.connect(self._forma_escolhida)
        self.acao_forma = self.barra.addWidget(self.combo_forma)
        self.acao_forma.setVisible(False)
        self.formas_por_comando = {"abertura": "Retangular", "bordo": "Poligonal"}
        self.barra.addSeparator()
        self.entrada = QLineEdit()
        self.entrada.setObjectName("plantaEntrada")
        self.entrada.setPlaceholderText("distância, x;y (da referência), #x;y ou r<ângulo")
        self.entrada.setToolTip("Com um ponto base: comprimento na direção do cursor; x;y conta do ponto de "
                                "referência (F ou A) ou do ponto base, #x;y é absoluta; r<ângulo, polar (graus). "
                                "Enter confirma.")
        self.entrada.setMaximumWidth(220)
        self.entrada.returnPressed.connect(lambda: self.digitar(self.entrada.text()))
        self.entrada.textChanged.connect(self._previa_digitada)    # 18h36: o elemento solto vai à coordenada
        self._ponto_digitado = None
        self.barra.addWidget(self.entrada)
        coluna.addWidget(self.barra)

        self.cena = QGraphicsScene(self)
        self.canvas = _Canvas(self)
        self.canvas.setScene(self.cena)
        coluna.addWidget(self.canvas, 1)
        # barra de controle da vista no rodapé (como a do Revit): escala, vizinhos, grade, enquadrar
        self.rodape = QToolBar()
        self.rodape.setObjectName("rodapePlanta")
        self.rodape.setIconSize(self.rodape.iconSize() * 0.75)
        self.rodape.addWidget(QLabel(" "))
        self.combo_escala = QComboBox()
        self.combo_escala.setObjectName("plantaEscala")
        self.combo_escala.setEditable(True)
        self.combo_escala.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_escala.setToolTip("Escala da vista (do desenho impresso): muda só o tamanho dos textos, títulos e "
                                     "símbolos, não o zoom. Escolha uma da lista ou digite 1:N e Enter.")
        self.combo_escala.addItems([pl.texto_da_escala(n) for n in pl.ESCALAS])
        self.combo_escala.setMinimumContentsLength(7)
        self.combo_escala.activated.connect(lambda i: self.definir_escala(pl.ESCALAS[i]))
        self.combo_escala.lineEdit().returnPressed.connect(self._escala_digitada)
        self.rodape.addWidget(self.combo_escala)
        self.rodape.addSeparator()
        self.rodape.addWidget(QLabel(" Vizinhos "))
        self.combo_vizinhos = QComboBox()
        self.combo_vizinhos.setObjectName("plantaVizinhos")
        self.combo_vizinhos.setToolTip("Pavimentos vizinhos mostrados esmaecidos, como referência")
        self.combo_vizinhos.addItems(pl.VIZINHOS)
        self.combo_vizinhos.setCurrentText(self.vizinhos)
        self.combo_vizinhos.currentTextChanged.connect(self.definir_vizinhos)
        self.rodape.addWidget(self.combo_vizinhos)
        # PLA-40: Grade e Hachuras num grupo Exibir (itens marcáveis)
        self.botao_exibir = QToolButton()
        self.botao_exibir.setText("Exibir")
        self.botao_exibir.setObjectName("plantaExibir")
        self.botao_exibir.setToolTip("Grade e hachuras da planta")
        self.botao_exibir.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu_exibir = QMenu(self.botao_exibir)
        menu_exibir.setToolTipsVisible(True)
        self.botao_grade = menu_exibir.addAction("Grade")
        self.botao_grade.setObjectName("plantaGrade")
        self.botao_grade.setCheckable(True)
        self.botao_grade.setChecked(True)
        self.botao_grade.toggled.connect(self._definir_grade)
        self.botao_hachuras = menu_exibir.addAction("Hachuras")
        self.botao_hachuras.setObjectName("plantaHachuras")
        self.botao_hachuras.setToolTip("Hachura cinza-claro em vigas com desnível e pilares com variação de seção "
                                       "(o padrão vem do modelo de vista)")
        self.botao_hachuras.setCheckable(True)
        self.botao_hachuras.setChecked(True)
        self.botao_hachuras.toggled.connect(self.definir_hachuras)
        # pedidos de 11/11/2026 10h02 e 10h16: parâmetros de visualização como os do TQS (o que aparece nesta vista)
        self.botao_parametros = menu_exibir.addAction("Parâmetros de visualização…")
        self.botao_parametros.setObjectName("plantaParametrosVisualizacao")
        self.botao_parametros.setToolTip("O que aparece nesta planta: faces, títulos, eixos, nós, cotas... com os "
                                         "grupos Modelo, Fôrmas, Verificação, Predefinido 1 e Predefinido 2")
        self.botao_parametros.triggered.connect(lambda: self.parametrosPedidos.emit())
        self.botao_exibir.setMenu(menu_exibir)
        expandir_ao_passar.ligar(self.botao_exibir)
        self.rodape.addWidget(self.botao_exibir)
        enquadrar = QToolButton()
        enquadrar.setText("Enquadrar")
        enquadrar.setObjectName("plantaEnquadrar")
        enquadrar.setToolTip("Mostra o pavimento inteiro (ou duplo clique com o botão do meio)")
        enquadrar.clicked.connect(lambda: self.enquadrar())
        self.rodape.addWidget(enquadrar)
        self.rodape.addSeparator()
        self.botao_ortogonal = QToolButton()
        self.botao_ortogonal.setText("Ortogonal")
        self.botao_ortogonal.setObjectName("plantaOrtogonal")
        self.botao_ortogonal.setToolTip("Trava o ponto seguinte em 0° e 90° a partir do ponto base, ou nos eixos do "
                                        "sistema local (F10)")
        self.botao_ortogonal.setCheckable(True)
        self.botao_ortogonal.setChecked("Ortogonal" in self.snaps_ligados)
        self.botao_ortogonal.toggled.connect(self._ortogonal_do_botao)
        self.rodape.addWidget(self.botao_ortogonal)
        self.botao_local = QToolButton()
        self.botao_local.setText("Sistema local")
        self.botao_local.setObjectName("plantaSistemaLocal")
        self.botao_local.setToolTip("Eixos locais no ângulo ao lado: o ortogonal passa a travar nesse ângulo e "
                                    "nesse ângulo + 90° (vigas inclinadas, por exemplo a 45°)")
        self.botao_local.setCheckable(True)
        self.botao_local.toggled.connect(self.definir_sistema_local)
        self.rodape.addWidget(self.botao_local)
        self.angulo = QDoubleSpinBox()
        self.angulo.setObjectName("plantaAnguloLocal")
        self.angulo.setRange(-180.0, 180.0)
        self.angulo.setDecimals(2)
        self.angulo.setSuffix("°")
        self.angulo.setToolTip("Ângulo do eixo x local, anti-horário a partir do x global")
        self.angulo.setEnabled(False)
        self.angulo.valueChanged.connect(self._angulo_digitado)
        self.rodape.addWidget(self.angulo)
        coluna.addWidget(self.rodape)
        self.marcador = QGraphicsPathItem()
        self.marcador.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.marcador.setZValue(Z_MARCADOR)
        self.elastico = QGraphicsPathItem()           # linha do ponto base ao cursor
        self.elastico.setZValue(Z_MARCADOR)
        self.brilho = QGraphicsPathItem()             # J.15l: brilho de pré-seleção sob o cursor
        self.brilho.setZValue(Z_ROTULO - 0.6)
        self.brilho.setData(1, "brilho")
        self.brilho.setPen(QPen(Qt.PenStyle.NoPen))
        self.brilho.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.brilho.setVisible(False)
        self.brilho_id = ""
        self.previa = QGraphicsPathItem()             # J.2: prévia do pilar ou da viga no cursor
        self.previa.setZValue(Z_MARCADOR)
        self.previa.setData(1, "previa")
        self.previa.setVisible(False)
        self.previa_faixa = QGraphicsPathItem()       # 10/11/2026: faixa transparente da viga em lançamento
        self.previa_faixa.setZValue(Z_MARCADOR - 0.5)
        self.previa_faixa.setData(1, "previa_faixa")
        self.previa_faixa.setVisible(False)
        self.previa_texto = QGraphicsSimpleTextItem()  # J.2e: "h=12" da laje junto do cursor
        self.previa_texto.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        # pedido de 09/11/2026 22h32: DIST, DX, DY e ANG junto ao ponteiro, do ponto de referência ao cursor
        self.leitura = QGraphicsRectItem()
        self.leitura.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.leitura.setZValue(Z_MARCADOR + 1)
        self.leitura.setData(1, "leitura")
        self.leitura_texto = QGraphicsSimpleTextItem(self.leitura)
        self.leitura.setVisible(False)
        # pedido de 09/11/2026 22h27: teclas auxiliares no comando (M: ponto médio de dois cliques; A ou F: ponto de
        # referência para a distância e o @dx;dy digitados)
        self.auxiliar: str | None = None              # "medio" ou "referencia" enquanto espera os cliques
        self.pontos_auxiliares: list = []             # o primeiro clique do ponto médio
        self.referencia: tuple[float, float] | None = None
        # pedido de 09/11/2026 22h35/22h36: linhas de construção do comando Linha (L); somem no zoom ou quando outro
        # comando termina; não vão para o modelo, mas dão snap enquanto aparecem
        self.linhas_temporarias: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self.curvas_temporarias: list[tuple[tuple[float, float], tuple[float, float]]] = []   # J.3g: sem snap nas pontas
        # J.3g (aba Desenho): pontos notáveis das formas temporárias (centro, quadrantes) para os snaps, os cliques da
        # forma em andamento e o número de lados do polígono
        self.pontos_temporarios: list[tuple[float, float]] = []
        self.formas_temporarias = sn.Referencias()          # J.19: círculos, centros, quadrantes e polígonos das formas
        self.cliques_forma: list[tuple[float, float]] = []
        self.lados_poligono = 6
        self.previa_texto.setZValue(Z_MARCADOR)
        self.previa_texto.setVisible(False)
        self.lancamento: dict | None = None           # J.2: tipo e opções do elemento a lançar
        self.fonte_lancamento = None                  # J.2: função que devolve as opções atuais (barra de opções)
        self.pontos_viga: list[tuple[float, float]] = []
        self.vazio_escolhido = None                   # J.2e: painel vazio escolhido para a laje
        self.fase_laje = "vazio"                      # J.2e: "vazio" (escolher) ou "titulo" (posicionar o título)
        self.moveis: list = []                        # J.2d: contornos que acompanham o cursor (Mover, Colar)
        self.caixa_cruzamento: tuple | None = None    # Estender: a última caixa da direita para a esquerda (m)
        self.ids_da_caixa: frozenset = frozenset()    # o que essa caixa pegou: outra seleção invalida a caixa
        self.base_moveis: tuple[float, float] | None = None
        self._escala = 40.0
        self.escala_vista = pl.ESCALA_VISTA_PADRAO     # N de 1:N: tamanho das anotações (hipótese D-32)
        self.canvas.setTransform(self.canvas.transform().fromScale(self._escala, -self._escala))
        self._mostrar_escala()

    # --- carga e desenho -------------------------------------------------------------------------
    @property
    def cores(self) -> dict:
        """Cores pelo fundo que de fato se pinta: no tema escuro o fundo "claro" da vista também é escuro, e as cores
        claras (grade quase branca) ficavam gritando sobre ele (Eng. Rodrigo, 10/11/2026, Fôrmas e Verificação)."""
        return self._cores_do_esquema()

    def fundo_e_escuro(self) -> bool:
        return self.fundo_pintado().lightnessF() < 0.5

    # --- esquema de plotagem (J.14b, pedidos de 11/11/2026 00h57 e 01h06) --------------------------------------
    # três estados: modelador (edição), verificação (Ctrl+Shift+V: nós, eixos e apoios) e fôrmas (Ctrl+P: a planta
    # como sai impressa, fundo branco, sem grade, cada parte na pena impressa do seu nível, sem edição). Cores,
    # visibilidade, estilo e espessura de cada parte vêm do esquema do edifício (estructo.desenho.esquema_plotagem)
    estado_plotagem = "modelador"
    # pedidos de 11/11/2026 10h02 e 10h16: item → ligado (estructo.desenho.parametros_visualizacao); None = os itens
    # do estado. Trocar o estado volta a None
    parametros_visualizacao: dict | None = None
    _cache_esquema: tuple = (None, None)
    _esquema_conferido = False

    @property
    def modo_plotagem(self) -> bool:
        return self.estado_plotagem == "formas"

    def esquema(self):
        from estructo.desenho import esquema_plotagem as ep
        if self._esquema_conferido and self._cache_esquema[1] is not None:
            return self._cache_esquema[1]                # revisor J.14b: confere a sobreposição uma vez por desenho
        sobre = getattr(self.edificio, "esquema_plotagem", None) or {}
        chave = json.dumps(sobre, sort_keys=True, ensure_ascii=False)
        self._esquema_conferido = True
        if self._cache_esquema[0] != chave:
            try:
                esquema = ep.do_edificio(sobre)
            except ep.EsquemaInvalido:
                esquema = ep.padrao()                   # a validação do projeto acusa o erro
            self._cache_esquema = (chave, esquema)
        return self._cache_esquema[1]

    def parte(self, objeto: str, parte: str):
        """Propriedades da parte no estado atual da vista. Com parâmetros de visualização, o item da parte decide se
        ela aparece; ligada e oculta no estado, aparece com a aparência da verificação ou do modelador."""
        esquema = self.esquema()
        p = esquema.propriedades(objeto, parte, self.estado_plotagem)
        parametros = self.parametros_visualizacao
        if parametros is None:
            return p
        from estructo.desenho.parametros_visualizacao import ITEM_DA_PARTE
        item = ITEM_DA_PARTE.get((objeto, parte))
        if item is None or item not in parametros:
            return p
        if not parametros[item]:
            return dataclasses.replace(p, visivel=False) if p.visivel else p
        if p.visivel:
            return p
        for estado in ("verificacao", "modelador"):
            outra = esquema.propriedades(objeto, parte, estado)
            if outra.visivel:
                return outra
        return dataclasses.replace(p, visivel=True)

    def definir_parametros_visualizacao(self, parametros: dict | None) -> None:
        self.parametros_visualizacao = dict(parametros) if parametros is not None else None
        self._esquema_conferido = False
        self.redesenhar()

    def parametros_efetivos(self) -> dict:
        """Os itens como a vista está mostrando agora (os do estado, se não houver parâmetros)."""
        from estructo.desenho import parametros_visualizacao as pv
        base = pv.do_estado(self.esquema(), self.estado_plotagem)
        return pv.ler(self.parametros_visualizacao, base)

    def parte_visivel(self, objeto: str, parte: str) -> bool:
        return self.parte(objeto, parte).visivel

    def _cor_do_nivel(self, nivel: int, transparencia: int = 0) -> str:
        from estructo.desenho import esquema_plotagem as ep
        if self.modo_plotagem:
            cor = self.esquema().pena_impressa(nivel).cor
        else:
            cor = ep.cor_aci(nivel, self.fundo_e_escuro())
        if transparencia:
            alfa = round(255 * (100 - transparencia) / 100)
            return f"#{alfa:02X}{cor[1:]}"
        return cor

    def cor_parte(self, objeto: str, parte: str) -> str:
        return self._cor_do_nivel(self.parte(objeto, parte).nivel)

    def fundo_parte(self, objeto: str, parte: str) -> str:
        """Hachura (preenchimento) da parte: "#AARRGGBB" com a transparência; sem hachura ou oculta, transparente."""
        p = self.parte(objeto, parte)
        if not p.visivel or not p.hachura_nivel or p.hachura_transparencia >= 100:
            return "#00000000"
        return self._cor_do_nivel(p.hachura_nivel, p.hachura_transparencia)

    def pincel_do_desnivel(self, f) -> QBrush:
        """Hachura de desnível da laje ou da viga pelo esquema (pedidos de 11/11/2026 09h10 e 09h12): cor, opacidade e
        padrão da parte "desnivel_negativo" (rebaixo) ou "desnivel_positivo" no estado da vista."""
        p = self.parte(f.tipo, f.parte_do_desnivel)
        cor = QColor(self.fundo_parte(f.tipo, f.parte_do_desnivel))
        return QBrush(cor, ESTILOS_HACHURA.get(p.hachura_padrao, Qt.BrushStyle.SolidPattern))

    def caneta_parte(self, objeto: str, parte: str, cor: QColor | None = None, minimo_px: float = 0.0) -> QPen:
        """Caneta da parte: cor do nível, estilo de linha com o traço em mm de papel e espessura. Na tela, espessura
        em pixels (cosmética); nas fôrmas, a espessura impressa do nível, em mm de papel na escala da vista."""
        from estructo.desenho import esquema_plotagem as ep
        p = self.parte(objeto, parte)
        caneta = QPen(cor if cor is not None else QColor(self._cor_do_nivel(p.nivel)))
        if self.modo_plotagem:
            largura = pl.altura_no_modelo(self.esquema().pena_impressa(p.nivel).espessura_mm, self.escala_vista)
            caneta.setWidthF(largura)
            unidade = largura                           # o padrão do Qt é em larguras da caneta
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)       # noqa: E731
        else:
            largura = max(float(p.espessura_px), minimo_px)
            caneta.setWidthF(largura)
            caneta.setCosmetic(True)
            unidade = largura
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista) * self._escala   # noqa: E731  pixels na tela
        padrao = ep.PADROES_TRACO_MM.get(p.estilo_linha, ())
        if padrao:
            caneta.setDashPattern([max(mm(v) / unidade, 0.1) for v in padrao])
        return caneta

    def _cores_do_esquema(self) -> dict:
        """As cores da planta (chaves de `_CORES`) pelo esquema no estado atual; as de apoio da tela (grade, eixos da
        origem, marcador) seguem o tema, e somem no papel."""
        cores = dict(_CORES[self.fundo_e_escuro()])
        for chave, (objeto, parte) in CHAVES_DO_ESQUEMA.items():
            cores[chave] = self.cor_parte(objeto, parte)
        for tipo, (contorno, fundo) in PARTES_DA_FIGURA.items():
            cores[tipo] = (self.cor_parte(tipo, contorno),
                           self.fundo_parte(tipo, fundo) if fundo else
                           ("#00000000" if tipo != "Abertura" else self.fundo_pintado().name()))
        for tipo in ("Pilar", "Viga", "Laje"):
            cores[f"titulo.{tipo}"] = self.cor_parte(tipo, "titulo")
            cores[f"dimensao.{tipo}"] = self.cor_parte(tipo, "dimensao")
        if self.modo_plotagem:
            for chave in ("grade", "grade_forte", "x", "y"):
                cores[chave] = "#FFFFFF"
        return cores

    def definir_estado_plotagem(self, estado: str) -> None:
        from estructo.desenho.esquema_plotagem import ESTADOS
        if estado not in ESTADOS:
            raise ValueError(estado)
        if estado == "formas" and self.comando is not None:
            self.ativar_selecionar()                    # fôrmas sem edição (resposta 6 de 01h06)
        self._esquema_conferido = False
        self.estado_plotagem = estado
        self.parametros_visualizacao = None             # o novo estado traz os itens dele (D-72)
        self.redesenhar()
        self.canvas.viewport().update()

    def fundo_pintado(self) -> QColor:
        if self.modo_plotagem:
            return QColor("#FFFFFF")
        return QColor(CORES.fundo_vista_escuro if self.fundo_escuro else CORES.fundo_vista)

    def grade_visivel(self) -> bool:
        return self.grade_ligada and not self.modo_plotagem

    def definir_plotagem(self, ligada: bool, _penas=None) -> None:
        """Ctrl+P: estado fôrmas (ligada) ou de volta ao modelador."""
        self.definir_estado_plotagem("formas" if ligada else "modelador")

    def _penas_nos_itens(self) -> None:
        """Depois de pintar: o que ainda tem cor (saturada) vai para a pena de texto, como sai na impressão."""
        if not self.modo_plotagem:
            return
        tinta = QColor(self.cor_parte("Texto", "texto"))
        for item in self.cena.items():
            if item.data(5) == "hachura":               # 19h27: a hachura sai na cor e transparência escolhidas
                continue
            if isinstance(item, (QGraphicsSimpleTextItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem,
                                 QGraphicsLineItem, QGraphicsPolygonItem)):
                caneta = item.pen()
                if caneta.style() != Qt.PenStyle.NoPen and caneta.color().saturation() > 0:
                    caneta.setColor(tinta)
                    item.setPen(caneta)
                pincel = item.brush()
                if pincel.style() != Qt.BrushStyle.NoBrush and pincel.color().saturation() > 0:
                    pincel.setColor(QColor("#FFFFFF") if not isinstance(item, QGraphicsSimpleTextItem) else tinta)
                    item.setBrush(pincel)
            elif isinstance(item, QGraphicsTextItem) and item.defaultTextColor().saturation() > 0:
                item.setDefaultTextColor(tinta)

    def carregar(self, edificio, pavimento_id: str | None = None, enquadrar: bool = True) -> None:
        self.edificio = edificio
        if edificio is not None and (pavimento_id is None or not any(p.id == pavimento_id for p in edificio.pavimentos)):
            pavimento_id = edificio.pavimentos[0].id if edificio.pavimentos else None
        self.pavimento_ativo = pavimento_id
        self.redesenhar()
        if enquadrar:
            self.enquadrar()
            self._enquadrar_pendente = True

    TIPOS_SO_FIGURAS = frozenset({"Pilar", "Viga", "Laje", "Abertura", "Bordo"})

    def aplicar(self, diferenca=None) -> None:
        """Diferença do modelo (executar, desfazer, refazer): a planta do pavimento é refeita, sem mexer no zoom.
        J.7 (latência do G05A): se a diferença só tem elementos que a planta mostra como figuras, não há corte
        desenhado e as figuras saem iguais às desenhadas (exceção numa ocorrência que não é a da planta, por exemplo),
        o desenho fica como está."""
        if diferenca is not None and self.edificio is not None and self.pavimento_ativo and not self.ids_dos_cortes():
            entradas = (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)
            if entradas and all(e.tipo in self.TIPOS_SO_FIGURAS for e in entradas):
                figuras = pl.figuras_da_planta(self.edificio, self.pavimento_ativo, self.vizinhos)
                if figuras == self.figuras:
                    return
                self.redesenhar(figuras)          # as figuras já calculadas (sem a conta de novo)
                return
        self.redesenhar()

    def definir_pavimento(self, pavimento_id: str | None) -> None:
        if pavimento_id != self.pavimento_ativo:
            self.limpar_linhas_temporarias()         # as linhas de construção são do pavimento em que nasceram
            self.cliques_forma = []                  # revisor M1 (J.3g): a forma em andamento também
            self._caixa = None                       # troca de pavimento larga só o transitório (caixa e base)
            self.caixa_selecao.setVisible(False)
            self.base = self.base2 = None
            self.pontos_viga = []                    # J.2: a viga em curso era do outro pavimento; o comando segue
            self.vazio_escolhido, self.fase_laje = None, "vazio"     # J.2e/J.2g: o vazio era do outro pavimento
            self.pavimento_ativo = pavimento_id
            self.redesenhar()

    def definir_vizinhos(self, vizinhos: str) -> None:
        if vizinhos not in pl.VIZINHOS or vizinhos == self.vizinhos:
            return
        self.vizinhos = vizinhos
        if self.combo_vizinhos.currentText() != vizinhos:
            self.combo_vizinhos.setCurrentText(vizinhos)
        self.redesenhar()

    def definir_fundo_escuro(self, escuro: bool) -> None:
        self.fundo_escuro = escuro
        self.redesenhar()

    def redesenhar(self, figuras: list | None = None) -> None:
        self._esquema_conferido = False                 # J.14b: a sobreposição do edifício pode ter mudado
        for item in (self.marcador, self.elastico, self.brilho, self.previa, self.previa_faixa, self.previa_texto, self.grip,
                     self.grip_dim, self.caixa_selecao,
                     self.leitura):
            if item.scene() is not None:
                self.cena.removeItem(item)
        self.cena.clear()
        self.itens = {}
        self.rotulos = {}
        self.rotulos_dim = {}
        self.partes_rotulo = {}
        self.marcas_nivel_itens = {}
        self._arrasto_rotulo = None
        self._arrasto_corte = None
        self.grips_corte = []
        self._arrasto_vertice = None
        self._grip_pendente = None                      # o modelo pode ter mudado: o grip do clique-clique é largado
        self.grips_vertice = []
        self.itens_marcadores = []
        if figuras is None:
            figuras = (pl.figuras_da_planta(self.edificio, self.pavimento_ativo, self.vizinhos)
                       if self.edificio is not None and self.pavimento_ativo else [])
        self.figuras = figuras
        existentes = ({f.elemento_id for f in self.figuras if f.camada == "ativo" and self.visivel_no_modelo(f.tipo)}
                      | self.ids_dos_cortes()
                      | {d.id for d in self._desenhos_do_pavimento()}
                      | {o.id for o in self._volumetria_do_pavimento()}
                      | {x.id for x in (self.edificio.eixos if self.edificio is not None else ())})
        self.selecao = frozenset(i for i in self.selecao if i in existentes or not self.figuras)
        self.referencias = self._referencias_com_linhas()
        self._encontros_guardados = None             # J.2c: recalculados só depois de redesenhar
        fonte = self._fonte_base()
        # 10/11/2026: as arestas dos vizinhos escondidas pelo pavimento ativo saem da geometria (não só da ordem de
        # desenho), para não reaparecerem com o zoom longe
        self.linhas_vizinhos = pl.linhas_visiveis_dos_vizinhos(
            self.figuras, {t for t in ("Pilar", "Viga", "Laje", "Abertura", "Bordo") if self.visivel_no_modelo(t)})
        # pedido de 11/11/2026 10h01: a laje desenha só as arestas que não estão sobre viga ou pilar (a face é deles)
        apoios = [f for f in self.figuras if f.camada == "ativo" and f.tipo in ("Viga", "Pilar")
                  and self.visivel_no_modelo(f.tipo)]
        self._arestas_laje = {f.elemento_id: pl.arestas_livres_da_laje(f, apoios) for f in self.figuras
                              if f.camada == "ativo" and f.tipo == "Laje"} if apoios else {}
        for f in self.figuras:
            if self.visivel_no_modelo(f.tipo):
                self._desenhar_figura(f, fonte)
        self._desenhar_vazios()
        self._desenhar_cortes(fonte)
        self._desenhar_desenhos()
        self._desenhar_furos_viga()
        self._desenhar_volumetria()
        if self.visivel_no_modelo("Eixo"):
            self._desenhar_eixos()
        self._desenhar_linhas_temporarias()
        self._desenhar_marcadores()
        caixa = self._caixa_total()
        self.cena.setSceneRect(QRectF(caixa[0] - MARGEM_CENA, caixa[1] - MARGEM_CENA,
                                      caixa[2] - caixa[0] + 2 * MARGEM_CENA, caixa[3] - caixa[1] + 2 * MARGEM_CENA))
        self.cena.addItem(self.marcador)
        self.cena.addItem(self.elastico)
        self.cena.addItem(self.brilho)
        self.apagar_brilho()
        self.cena.addItem(self.previa)
        self.cena.addItem(self.previa_faixa)
        self.cena.addItem(self.previa_texto)
        self.cena.addItem(self.grip)
        self.cena.addItem(self.grip_dim)
        self.cena.addItem(self.caixa_selecao)
        self.cena.addItem(self.leitura)
        self._estilo_selecao()
        self._mostrar_grip()
        self._atualizar_marcador()

    modelo_vista = None                               # ModeloVista da janela (None: tudo visível)
    CATEGORIA_DO_TIPO = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Bordo": "Lajes",
                         "Abertura": "Furos", "Eixo": "Eixos"}

    def visivel_no_modelo(self, tipo: str) -> bool:
        """Elementos visíveis do modelo de vista (pedido de 10/11/2026 00h28: o filtro vale na planta)."""
        cat = self.CATEGORIA_DO_TIPO.get(tipo)
        return self.modelo_vista is None or cat is None or cat in self.modelo_vista.elementos

    def _texto_no_modelo(self, chave: str) -> bool:
        return self.modelo_vista is None or bool(getattr(self.modelo_vista, chave, True))

    def caixa_do_desenho(self) -> QRectF:
        """Retângulo (m) do que está desenhado, pela geometria: o contorno dos caminhos sem a largura da caneta
        cosmética (que o Qt soma em unidades do item) e o retângulo dos textos."""
        caixa = QRectF()
        for item in self.cena.items():
            if not item.isVisible() or item.data(1) == "grip":
                continue
            if isinstance(item, QGraphicsPathItem):
                r = item.mapToScene(item.path().boundingRect()).boundingRect()
            elif isinstance(item, QGraphicsRectItem):
                r = item.mapToScene(item.rect()).boundingRect()
            else:
                r = item.sceneBoundingRect()
            caixa = caixa.united(r)
        return caixa

    def _desenhar_cortes(self, fonte: QFont) -> None:
        """Cortes da planta (J.1c). Tipo "local": só a seção cheia em cinza sobre a planta, a laje só junto das vigas,
        com o símbolo de interrupção, sem linha nem título. Os outros: linha de corte traço-ponto com o título (letra)
        nas duas pontas e um traço perpendicular para o lado da vista; tipo "completo": a seção inteira do pavimento abaixo da planta, com o
        título "CORTE A-A"; tipo "edificio": só a linha e a letra, em todas as plantas (pedidos de 09/11/2026)."""
        from estructo import corte_rebatido as cr
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) if self.edificio else None
        self.caixa_cortes = None
        self.itens_corte = []                        # J.1h: (item, caneta, pincel) para a cor da seleção
        if pav is None or not (pav.cortes or self.edificio.cortes):
            return
        instancias = self.edificio.instancias_de(pav.id)
        cota = instancias[0].cota if instancias else pav.cota
        cores = self.cores
        grossa = QPen(QColor(cores["Pilar"][0]), 1.8)
        grossa.setCosmetic(True)
        fina = QPen(QColor(cores["Pilar"][0]), 1.0)
        fina.setCosmetic(True)
        linha = QPen(QColor(cores["marcador"]), 1.4, Qt.PenStyle.DashDotLine)
        linha.setCosmetic(True)
        escopo = QPen(QColor(cores["marcador"]), 0.8, Qt.PenStyle.DashLine)
        escopo.setCosmetic(True)
        caixa = self.caixa_do_desenho()                # a planta, antes dos cortes: os completos vão abaixo dela
        margem = pl.altura_no_modelo(10.0, self.escala_vista)      # 10 mm no papel entre a planta e o corte
        traco = pl.altura_no_modelo(pl.ALTURAS_TEXTO_MM["eixo"], self.escala_vista) * 1.5
        for corte in list(pav.cortes) + list(self.edificio.cortes):     # linhas, letras e escopos também ficam acima
            if corte.tipo == "local":
                continue
            pontos = [tuple(corte.a), tuple(corte.b)]
            if corte.tipo != "local" and corte.profundidade > 0 and math.dist(*pontos) > 1e-9:
                (ax, ay), (bx, by) = pontos
                c = math.dist(pontos[0], pontos[1])
                nx, ny = -(by - ay) / c * corte.profundidade, (bx - ax) / c * corte.profundidade
                pontos += [(ax + nx, ay + ny), (bx + nx, by + ny)]
            for x, y in pontos:
                caixa = caixa.united(QRectF(x - 2 * traco, y - 2 * traco, 4 * traco, 4 * traco))

        def poligono(pontos, caneta, cheio: bool, tipo_item: str, corte_id: str) -> None:
            caminho = QPainterPath()
            caminho.moveTo(*pontos[0])
            for q in pontos[1:]:
                caminho.lineTo(*q)
            if cheio:
                caminho.closeSubpath()
            item = QGraphicsPathItem(caminho)
            item.setPen(caneta)
            if cheio:
                item.setBrush(QColor(cores["morre"]))
            item.setZValue(Z["Pilar"] + (0.2 if cheio else 0.15 if tipo_item == "vista_corte" else 0.25))
            item.setData(1, tipo_item)
            item.setData(2, corte_id)
            self.cena.addItem(item)
            self.itens_corte.append((item, QPen(caneta), item.brush()))

        def texto(conteudo: str, centro, altura_mm: float, corte_id: str, tipo_item: str,
                  esquerda: bool = False, angulo: float = 0.0) -> None:
            t = QGraphicsSimpleTextItem(conteudo)
            t.setFont(fonte)
            t.setBrush(QColor(cores["marcador"]))
            bw, bh = t.boundingRect().width(), t.boundingRect().height()
            # centrado no ponto; com esquerda, o ponto é o meio da borda esquerda (texto alinhado à esquerda). Girado
            # do ângulo do modelo (graus, anti-horário), como os títulos: a tela tem y para baixo, o ângulo vira o
            # oposto e a última operação escrita é a primeira aplicada (desloca e depois gira)
            t.setTransform(QTransform().rotate(-angulo).translate(0.0 if esquerda else -bw / 2, -bh / 2))
            t.setData(3, angulo)
            self._anotacao(t, altura_mm, t.font())
            t.setPos(*centro)
            t.setZValue(Z_ROTULO)
            t.setData(1, tipo_item)
            t.setData(2, corte_id)
            self.cena.addItem(t)
            self.itens_corte.append((t, None, t.brush()))

        for corte in list(pav.cortes) + list(self.edificio.cortes):
            a, b = tuple(corte.a), tuple(corte.b)
            angulo = self.angulo_de_leitura(a, b)       # textos giram com o corte (Eng. Rodrigo, 09/11/2026 20h53)
            secoes = ([] if corte.tipo == "edificio"          # corte do edifício: só a linha e a letra na planta
                      else cr.secoes_do_pavimento(self.edificio, pav.id, a, b, corte.tipo))
            if corte.tipo == "completo" and secoes:
                # alinhado com a planta e paralelo à linha de corte, do lado oposto ao da vista (Eng. Rodrigo)
                cantos = [(caixa.left(), caixa.top()), (caixa.right(), caixa.top()),
                          (caixa.left(), caixa.bottom()), (caixa.right(), caixa.bottom())]
                vista = (cr.vista_alem_do_plano(self.edificio, pav.id, a, b, corte.profundidade)
                         if corte.profundidade > 0 else [])
                sinal = cr.sinal_de_leitura(a, b)          # de pé no sentido de leitura da planta (20h22)
                z_min = min([x.z0 for x in secoes] + [x.z0 for x in vista])
                # reserva o lugar do título, embaixo do desenho (no sentido de leitura)
                fora, dist = cr.fora_da_planta(secoes, a, b, cota, cantos, margem,
                                               [z for x in vista for z in (x.z0, x.z1)] + [z_min - 1.2 * margem],
                                               sinal)
                comp = math.dist(a, b)
                d = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
                n = (-d[1], d[0])
                desloc = (-n[0] * dist, -n[1] * dist)

                def no_desenho(u, z, desloc=desloc, a=a, b=b, sinal=sinal):
                    x, y = cr.rebater(a, b, u, z, cota, sinal, girar=True)     # vista verdadeira (D-41)
                    return x + desloc[0], y + desloc[1]
                # J.1p: o que está além do plano, em vista (contorno fino); pilares segmentados com interrupção
                e = pl.altura_no_modelo(1.5, self.escala_vista)
                vistos = []
                for x in vista:
                    for borda in self._bordas_da_vista(x, e):
                        vistos.append([no_desenho(u, z) for u, z in borda])
                for pontos in vistos:
                    poligono(pontos, fina, False, "vista_corte", corte.id)
                for x in fora:
                    poligono(list(x.contorno), grossa, True, "corte", corte.id)
                # pedido de 09/11/2026: a cota do nível de cada laje cortada, linha tracejada com o triângulo
                if secoes:
                    u_ini = min([x.u0 for x in secoes] + [x.u0 for x in vista])
                    u_fim = max([x.u1 for x in secoes] + [x.u1 for x in vista])
                    mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731 (mm de papel)
                    # símbolo de nível do Eng. Rodrigo (bloco DXF de 09/11/2026, em cm na escala 1:75, aqui em mm
                    # de papel): triângulo vazado de 2 × 2 mm com a ponta no nível, haste de 1 mm, linha de chamada
                    # de 9 mm e o texto "N: +5,02m" de 1,8 mm, 0,45 mm acima da linha (SIMBOLOS_MM)
                    sm = SIMBOLO_NIVEL_MM
                    # a marca fica na ponta da direita do desenho, no sentido de leitura
                    s_u = 1.0                     # girado (D-41), u cresce sempre para a direita da leitura
                    ini, fim = (u_ini, u_fim) if s_u > 0 else (u_fim, u_ini)
                    for nivel in cr.niveis_das_lajes(secoes):
                        ponta = fim + s_u * mm(5.0)
                        linha_nivel = [no_desenho(ini - s_u * mm(3.0), nivel), no_desenho(ponta, nivel)]
                        poligono(linha_nivel, escopo, False, "nivel_corte", corte.id)
                        topo_tri = nivel + mm(sm["triangulo"])
                        chamada = topo_tri + mm(sm["haste"])
                        triangulo = [no_desenho(ponta, nivel), no_desenho(ponta + mm(sm["triangulo"] / 2), topo_tri),
                                     no_desenho(ponta - mm(sm["triangulo"] / 2), topo_tri), no_desenho(ponta, nivel)]
                        poligono(triangulo, fina, False, "nivel_corte", corte.id)
                        poligono([no_desenho(ponta, topo_tri), no_desenho(ponta, chamada),
                                  no_desenho(ponta + s_u * mm(sm["chamada"]), chamada)], fina, False, "nivel_corte",
                                 corte.id)
                        vistos.append(linha_nivel + [no_desenho(ponta + s_u * mm(sm["chamada"]),
                                                                chamada + mm(sm["texto"] * 2))])
                        texto(self._texto_nivel_corte(nivel),         # alinhado à esquerda na haste, como no bloco
                              no_desenho(ponta, chamada + mm(sm["folga_texto"] + sm["texto"] / 2)),
                              sm["texto"], corte.id, "nivel_corte", esquerda=True, angulo=angulo)
                umeio = (min(x.u0 for x in secoes) + max(x.u1 for x in secoes)) / 2
                centro = no_desenho(umeio, z_min - margem * 0.6)          # título embaixo do desenho
                texto(f"CORTE {corte.titulo}-{corte.titulo}", centro, pl.ALTURAS_TEXTO_MM["titulo"], corte.id,
                      "titulo_corte", angulo=angulo)
                # retângulo nulo some no united do Qt: a caixa sai do polígono de todos os cantos (revisor M1)
                ocupado = QPolygonF([QPointF(*q) for x in fora for q in x.contorno]
                                    + [QPointF(*q) for pontos in vistos for q in pontos]).boundingRect().united(
                    QRectF(QPointF(*centro), QPointF(*centro)).adjusted(-margem, -margem, margem, margem))
                self.caixa_cortes = ocupado if self.caixa_cortes is None else self.caixa_cortes.united(ocupado)
                caixa = caixa.united(ocupado)                    # o próximo corte completo vai além deste
            else:
                for x in secoes:
                    poligono(list(x.contorno), grossa, True, "corte", corte.id)
                    altura = x.z1 - x.z0
                    # símbolo de interrupção: 1,5 mm no papel (segue a escala da vista, D-32)
                    e, m = pl.altura_no_modelo(1.5, self.escala_vista), (x.z0 + x.z1) / 2
                    for u, ligado in ((x.u0, x.interrompida_inicio), (x.u1, x.interrompida_fim)):
                        if ligado:
                            zz = ((u, x.z0 - e), (u, m - altura * 0.3), (u + e, m - altura * 0.1),
                                  (u - e, m + altura * 0.1), (u, m + altura * 0.3), (u, x.z1 + e))
                            poligono([cr.rebater(a, b, uu, z, cota, cr.sinal_de_leitura(a, b)) for uu, z in zz],
                                     fina, False, "interrupcao", corte.id)
            if corte.tipo == "local":          # só a seção, sem linha nem título (Eng. Rodrigo, 09/11/2026)
                continue
            comp = math.dist(a, b)
            d = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
            n = (-d[1], d[0])
            if corte.tipo != "local" and corte.profundidade > 0:     # caixa de escopo: profundidade da vista
                h = corte.profundidade
                fundo = [(b[0] + n[0] * h, b[1] + n[1] * h), (a[0] + n[0] * h, a[1] + n[1] * h)]
                poligono([a, b] + fundo + [a], escopo, False, "escopo_corte", corte.id)
            caminho = QPainterPath()
            caminho.moveTo(*a)
            caminho.lineTo(*b)
            item = QGraphicsPathItem(caminho)
            item.setPen(linha)
            item.setZValue(Z["Pilar"] + 0.3)
            item.setData(1, "linha_corte")
            item.setData(2, corte.id)
            self.cena.addItem(item)
            self.itens_corte.append((item, QPen(linha), item.brush()))
            # símbolo de corte do Eng. Rodrigo (bloco DXF _CORTEA de 09/11/2026, 1:75, em mm de papel): em cada ponta,
            # um trecho cheio da linha, o triângulo cheio na ponta de fora apontando para o lado da vista e a letra
            # entre a linha e o triângulo, acima da linha (SIMBOLO_CORTE_MM; as medidas do bloco contam do lado de
            # dentro do trecho, correção do Eng. Rodrigo de 09/11/2026 20h54)
            sc = SIMBOLO_CORTE_MM
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista) if v else 0.0     # noqa: E731
            cheia = QPen(QColor(cores["marcador"]), 1.4)
            cheia.setCosmetic(True)
            for p, para_dentro in ((a, d), (b, (-d[0], -d[1]))):
                def em(t, h, p=p, para_dentro=para_dentro):          # t para dentro da linha, h para o lado da vista
                    return (p[0] + para_dentro[0] * mm(t) + n[0] * mm(h), p[1] + para_dentro[1] * mm(t) + n[1] * mm(h))
                trecho = QPainterPath()
                trecho.moveTo(*em(0.0, 0.0))
                trecho.lineTo(*em(sc["trecho"], 0.0))
                peca = QGraphicsPathItem(trecho)
                peca.setPen(cheia)
                peca.setZValue(Z["Pilar"] + 0.3)
                peca.setData(1, "seta_corte")
                peca.setData(2, corte.id)
                self.cena.addItem(peca)
                self.itens_corte.append((peca, QPen(cheia), peca.brush()))
                ponta = QPainterPath()
                fora = lambda t: sc["trecho"] - t        # noqa: E731  medidas do bloco, de dentro para a ponta
                ponta.addPolygon(QPolygonF([QPointF(*em(fora(sc["tri_ini"]), 0.0)),
                                            QPointF(*em(fora(sc["tri_fim"]), 0.0)),
                                            QPointF(*em(fora((sc["tri_ini"] + sc["tri_fim"]) / 2), sc["tri_altura"]))]))
                ponta.closeSubpath()
                tri = QGraphicsPathItem(ponta)
                tri.setPen(QPen(Qt.PenStyle.NoPen))
                tri.setBrush(QColor(cores["marcador"]))
                tri.setZValue(Z["Pilar"] + 0.3)
                tri.setData(1, "seta_corte")
                tri.setData(2, corte.id)
                self.cena.addItem(tri)
                self.itens_corte.append((tri, None, tri.brush()))
                texto(corte.titulo, em(fora(sc["letra"]), sc["folga_letra"] + sc["texto"] / 2), sc["texto"], corte.id,
                      "titulo_corte", angulo=angulo)

    @staticmethod
    def angulo_de_leitura(a, b) -> float:
        """Ângulo (graus, anti-horário, no modelo) dos textos de um corte de a a b: a direção da linha no sentido de
        leitura da planta (`corte_rebatido.sinal_de_leitura`): mais horizontal, da esquerda para a direita; mais
        vertical, de baixo para cima. Fica em (−90°, 90°]."""
        from estructo import corte_rebatido as cr
        c = math.dist(a, b)
        if c <= 1e-12:
            return 0.0
        s = cr.sinal_de_leitura(a, b)
        return math.degrees(math.atan2(s * (b[1] - a[1]) / c, s * (b[0] - a[0]) / c))

    @staticmethod
    def _bordas_da_vista(x, e: float) -> list[list[tuple[float, float]]]:
        """Linhas (u, z) do elemento visto além do plano (J.1p): os lados e, onde o pilar continua, a aresta trocada
        pelo símbolo de interrupção (zigue-zague de amplitude e, um pouco além dos lados, como no exemplo do Eng.
        Rodrigo de 09/11/2026)."""
        u0, u1, z0, z1 = x.u0, x.u1, x.z0, x.z1
        largura = u1 - u0

        def quebra(z: float) -> list[tuple[float, float]]:
            m = (u0 + u1) / 2
            return [(u0 - e, z), (m - largura * 0.15, z), (m - largura * 0.05, z + e), (m + largura * 0.05, z - e),
                    (m + largura * 0.15, z), (u1 + e, z)]
        bordas = [[(u0, z0), (u0, z1)], [(u1, z0), (u1, z1)]]
        bordas.append(quebra(z0) if x.quebra_baixo else [(u0, z0), (u1, z0)])
        bordas.append(quebra(z1) if x.quebra_cima else [(u0, z1), (u1, z1)])
        return bordas

    def _desenhar_vazios(self) -> None:
        """Painel fechado por vigas sem laje: X fino em azul, de canto a canto (como no TQS); não pega clique."""
        self.vazios = pl.vazios(self.figuras)
        caneta = QPen(QColor(self.cores["Abertura"][0]), 0.8)
        caneta.setCosmetic(True)
        for contorno in self.vazios:
            caminho = QPainterPath()
            for a, b in pl.diagonais_do_vazio(contorno):
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            item = QGraphicsPathItem(caminho)
            item.setPen(caneta)
            item.setZValue(Z["Laje"] + 0.5)
            item.setData(1, "vazio")
            self.cena.addItem(item)

    def _desenhar_figura(self, f: pl.Figura, fonte: QFont) -> None:
        cores = self.cores
        item = _ItemFigura(f)
        item.setData(0, f.elemento_id)
        item.setData(1, f.camada)
        item.setData(2, f.tipo)
        itens = [item]
        if f.camada != "ativo":
            linhas = getattr(self, "linhas_vizinhos", {}).get((f.elemento_id, f.camada))
            if linhas is not None:                      # só as arestas que o pavimento ativo não cobre
                caminho = QPainterPath()
                for linha in linhas:
                    caminho.moveTo(*linha[0])
                    for p in linha[1:]:
                        caminho.lineTo(*p)
                item.setPath(caminho)
            caneta = QPen(QColor(cores["vizinho"]), 1.0)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            item.setBrush(Qt.BrushStyle.NoBrush)
            item.setZValue(Z_VIZINHO)
            self.cena.addItem(item)
            return
        item.setZValue(Z[f.tipo])
        self.cena.addItem(item)
        if f.tipo == "Bordo" and len(f.eixo) > 1:        # J.2f: linha tracejada do fechamento de bordo
            eixo = QPainterPath()
            eixo.moveTo(*f.eixo[0])
            for p in f.eixo[1:]:
                eixo.lineTo(*p)
            linha = QGraphicsPathItem(eixo, item)
            caneta = QPen(QColor(cores["Bordo"][0]), 1.4, Qt.PenStyle.DashLine)
            caneta.setCosmetic(True)
            linha.setPen(caneta)
            linha.setData(1, "linha_bordo")
            itens.append(linha)
        if f.tipo == "Viga" and f.arestas is not None:   # PLA-49: sem a linha no encontro de fundos alinhados
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_viga")
            itens.append(linhas)
        if f.tipo == "Laje" and f.elemento_id in getattr(self, "_arestas_laje", {}):
            caminho = QPainterPath()
            for a, b in self._arestas_laje[f.elemento_id]:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            for furo in f.furos:                        # o X do furo
                if len(furo) == 4:
                    caminho.moveTo(*furo[0])
                    caminho.lineTo(*furo[2])
                    caminho.moveTo(*furo[1])
                    caminho.lineTo(*furo[3])
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_laje")
            itens.append(linhas)
        if f.tipo == "Viga" and len(f.eixo) > 1 and self.parte_visivel("Viga", "no"):
            nos = QPainterPath()                        # J.14b: nós da viga (verificação), no centroide (J.15a)
            for p in (f.eixo_centroide or f.eixo):
                nos.addEllipse(QPointF(*p), pl.altura_no_modelo(1.0, self.escala_vista),
                               pl.altura_no_modelo(1.0, self.escala_vista))
            marca_nos = QGraphicsPathItem(nos)
            marca_nos.setPen(self.caneta_parte("Viga", "no"))
            marca_nos.setZValue(Z_ROTULO - 0.4)        # acima dos pilares (revisor J.14b)
            marca_nos.setData(1, "nos_viga")
            self.cena.addItem(marca_nos)
        if f.tipo == "Viga" and len(f.eixo) > 1 and self.parte_visivel("Viga", "eixo"):
            eixo = QPainterPath()
            centro = f.eixo_centroide or f.eixo         # J.15a: o eixo desenhado passa no centroide da seção
            eixo.moveTo(*centro[0])
            for p in centro[1:]:
                eixo.lineTo(*p)
            linha = QGraphicsPathItem(eixo)
            linha.setPen(self.caneta_parte("Viga", "eixo"))
            linha.setZValue(Z["Viga"] + 0.5)
            linha.setData(0, f.elemento_id)
            linha.setData(1, "eixo")
            self.cena.addItem(linha)
        if f.contorno_abaixo:                           # variação de seção: a de baixo, atrás, em cinza
            abaixo = QGraphicsPathItem(_aneis(pl.Figura(f.elemento_id, "Pilar", "", (f.contorno_abaixo,))), item)
            abaixo.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent)
            abaixo.setData(1, "secao_abaixo")
            itens.append(abaixo)
        if f.hachura_clara and self.hachuras_ligadas:
            # padrão do Qt em pixels de tela: o espaçamento não muda com o zoom (como no TQS)
            # pilar com variação de seção: só a parte da seção de cima fora da de baixo; o trecho da de baixo que morre
            # aqui fica cinza sólido, como o pilar que morre (pedido de 11/11/2026 09h07), sem a hachura inclinada
            regiao = _aneis(f).subtracted(_aneis(pl.Figura(f.elemento_id, "Pilar", "", (f.contorno_abaixo,)))) \
                if f.contorno_abaixo else _aneis(f)
            hachura = QGraphicsPathItem(regiao, item)
            hachura.setPen(Qt.PenStyle.NoPen)
            hachura.setBrush(self.pincel_do_desnivel(f) if f.parte_do_desnivel else
                             QBrush(QColor(cores["hachura_clara"]), Qt.BrushStyle.BDiagPattern))
            hachura.setData(1, "hachura_clara")
            itens.append(hachura)
        detalhes = _detalhes(f)
        if not detalhes.isEmpty():
            traco = QGraphicsPathItem(detalhes, item)       # filho: acompanha o item e não tem ID (não pega clique)
            traco.setData(1, "detalhe")
            itens.append(traco)
            if f.preenchimento == "hachura":
                # 11/11/2026 19h00: a hachura inclinada não passa por cima da linha de borda do pilar; a borda é
                # traçada de novo, com a caneta do contorno, por cima dela
                borda = QGraphicsPathItem(_aneis(f), item)
                borda.setBrush(Qt.BrushStyle.NoBrush)
                borda.setData(1, "borda_por_cima")
                itens.append(borda)
        if f.tipo == "Pilar" and self.parte_visivel("Pilar", "centro"):
            # ponto do centro (CG) sem dimensão, verde (pedido de 11/11/2026 01h45): um ponto de CAD, do tamanho da
            # caneta em pixels, que não cresce com o zoom; cor, espessura e visibilidade pela parte do esquema
            cx, cy = pg_centroide(f.contornos[0])
            marca_cg = QPainterPath()
            marca_cg.moveTo(cx, cy)
            marca_cg.lineTo(cx + 1e-6, cy)
            ponto = QGraphicsPathItem(marca_cg)
            caneta_cg = self.caneta_parte("Pilar", "centro")
            caneta_cg.setCapStyle(Qt.PenCapStyle.RoundCap)
            caneta_cg.setCosmetic(True)
            caneta_cg.setWidthF(max(self.parte("Pilar", "centro").espessura_px, 1))
            ponto.setPen(caneta_cg)
            ponto.setZValue(Z["Pilar"] + 0.5)
            ponto.setData(1, "centro_pilar")
            self.cena.addItem(ponto)
            itens.append(ponto)
        if f.ponto_fixo is not None and f.camada == "ativo":   # PLA-42/PLA-47: triângulo vermelho no canto fixo
            marca = QGraphicsPathItem(_triangulo_do_canto(f.contornos[0], f.ponto_fixo))
            marca.setPen(QPen(QColor(CORES.vermelho), 0.3))
            marca.setBrush(QBrush(QColor(CORES.vermelho)))
            self._anotacao(marca)                       # tamanho de papel, y para baixo
            marca.setPos(*f.ponto_fixo)
            marca.setZValue(Z_ROTULO)
            marca.setData(1, "ponto_fixo")
            self.cena.addItem(marca)
            itens.append(marca)
        marcas = (*f.apoios, *((t, q, 0.0) for t, q in f.marcas_apoio))
        for tipo, ponto, angulo in (marcas if self.parte_visivel("Viga", "apoio") else ()):
            # J.15b, convenção do TQS (pedidos de 11/11/2026 01h45–01h52), símbolos menores: ponta livre = só o
            # círculo; apoio em pilar = triângulo inscrito no círculo; apoio em viga = cruz inscrita, ao longo da viga
            # que recebe; encontro sem definição de quem apoia em quem = "*" (sem círculo)
            r = RAIO_APOIO
            simbolo = QPainterPath()
            if tipo != "indefinido":
                simbolo.addEllipse(QPointF(0, 0), r, r)
            marca = QGraphicsPathItem(simbolo)
            marca.setPen(QPen(QColor(cores["apoio_circulo"]), 0.8))
            self._anotacao(marca)
            marca.setPos(*ponto)
            marca.setZValue(Z_ROTULO - 0.5)
            marca.setData(1, "apoio")
            marca.setData(2, tipo)
            dentro = QPainterPath()
            if tipo == "pilar":
                c = r * math.cos(math.radians(30))
                dentro.moveTo(0, -r)
                dentro.lineTo(c, r / 2)
                dentro.lineTo(-c, r / 2)
                dentro.closeSubpath()
            elif tipo == "viga":
                dentro.moveTo(-r, 0)
                dentro.lineTo(r, 0)
                dentro.moveTo(0, -r)
                dentro.lineTo(0, r)
            elif tipo == "indefinido":
                for k in range(3):
                    a = math.radians(90 + 60 * k)
                    dentro.moveTo(r * math.cos(a), -r * math.sin(a))
                    dentro.lineTo(-r * math.cos(a), r * math.sin(a))
            if not dentro.isEmpty():
                cheio = QGraphicsPathItem(dentro, marca)
                if tipo == "pilar":
                    cheio.setPen(Qt.PenStyle.NoPen)
                    cheio.setBrush(QColor(cores["apoio"]))
                else:
                    cheio.setPen(QPen(QColor(cores["apoio"]), 0.9))
                if tipo == "viga":
                    cheio.setRotation(-angulo)          # ao longo da viga que recebe (local com y para baixo)
            self.cena.addItem(marca)
            itens.append(marca)
        titulo_visivel = f.tipo not in ("Pilar", "Viga", "Laje") or self.parte_visivel(f.tipo, "titulo")
        if f.titulo and f.tipo != "Abertura" and self._texto_no_modelo("nomes") and titulo_visivel:
            # abertura: só o quadro com o X
            self._rotular(f, fonte)
        if f.tipo == "Laje" and f.nivel is not None and not f.sem_contorno and self._texto_no_modelo("nomes"):
            self._marcas_nivel(f, fonte)
        self.itens[f.elemento_id] = itens

    def posicoes_marcas_nivel(self, f: pl.Figura) -> tuple:
        """Onde ficam as marcas de nível da laje (m): as gravadas, ou a automática abaixo do título."""
        if f.marcas_nivel is not None:
            return tuple(f.marcas_nivel)
        x, y = f.posicao_rotulo
        y -= pl.altura_no_modelo(pl.MARCA_NIVEL_ABAIXO_MM, self.escala_vista)
        titulo = self.rotulos.get(f.elemento_id) if f.desnivel is not None else None
        circulo = next((c for c in titulo.childItems() if c.data(1) == "circulo_desnivel"), None) \
            if titulo is not None and titulo.scene() is not None else None
        if circulo is not None:
            # pedido de 11/11/2026 09h22: com DFS (rebaixo), o círculo do desnível fica embaixo do h; a marca automática
            # desce para baixo dele (o texto do nível vai em cima do traço)
            embaixo = circulo.sceneBoundingRect().top()
            y = min(y, embaixo - pl.altura_no_modelo(pl.MARCA_NIVEL_FOLGA_CIRCULO_MM, self.escala_vista))
        return ((x, y),)

    def _marcas_nivel(self, f: pl.Figura, fonte: QFont) -> None:
        """Marca de nível do topo da laje (círculo com cruz, traço e o nível em cima), independente do título
        (pedido de 10/11/2026): escolhe-se, arrasta-se pelo grip e apaga-se sozinha; a laje pode ter várias."""
        cores = self.cores
        fonte_nivel = QFont(fonte)
        fonte_nivel.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["nivel"] / pl.ALTURA_TEXTO_MM)
        for k, pos in enumerate(self.posicoes_marcas_nivel(f)):
            marca = QGraphicsPathItem()
            marca.setPen(QPen(QColor(cores["nivel"]), 1.0))
            marca.setBrush(Qt.BrushStyle.NoBrush)
            marca.setZValue(Z_ROTULO)
            marca.setData(1, "marca_nivel")
            ident = pl.id_da_marca_nivel(f.elemento_id, k)
            marca.setData(4 if f.camada == "ativo" else 5, ident)
            texto = QGraphicsSimpleTextItem(self._nivel(f.nivel), marca)
            texto.setFont(fonte_nivel)
            texto.setBrush(QColor(cores["titulo"]))
            texto.setPos(TEXTO_NIVEL_X, -texto.boundingRect().height() - 1)
            texto.setData(1, "nivel")
            marca.setPath(_simbolo_de_nivel(0.0, 0.0, texto.boundingRect().width()))
            self._anotacao(marca, pl.ALTURAS_TEXTO_MM["nivel"], fonte_nivel)
            marca.setPos(*pos)
            self.cena.addItem(marca)
            if f.camada == "ativo":
                self.rotulos[ident] = marca
                self.marcas_nivel_itens[ident] = marca

    def _rotular(self, f: pl.Figura, fonte: QFont) -> None:
        """Título e seção como no TQS: viga "V304 19/60" no início, acima e paralela; pilar "P1" com "25/100" embaixo,
        em azul, ao lado; laje com o título e a espessura no centro."""
        cores = self.cores
        grande = QFont(fonte)
        grande.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["titulo"] / pl.ALTURA_TEXTO_MM)
        dupla = f.tipo in ("Viga", "Pilar", "Laje")
        titulo = QGraphicsSimpleTextItem(f.titulo if dupla else f.rotulo)
        titulo.setFont(grande if dupla else fonte)
        titulo.setBrush(QColor(cores[f"titulo.{f.tipo}"] if dupla else cores["texto"]))
        titulo.setZValue(Z_ROTULO)
        lt, at = titulo.boundingRect().width(), titulo.boundingRect().height()
        largura = lt
        dim = sup = None
        if dupla and f.dimensao:
            dim = QGraphicsSimpleTextItem(f.dimensao, titulo)
            dim.setVisible(self._texto_no_modelo("secoes") and self.parte_visivel(f.tipo, "dimensao"))
            # "Seções junto do título" do modelo (10/11/2026) e a parte "dimensão" do esquema (J.14b)
            dim.setFont(fonte)
            dim.setBrush(QColor(cores[f"dimensao.{f.tipo}"]))
            ld, ad = dim.boundingRect().width(), dim.boundingRect().height()
            if f.tipo == "Viga":
                dim.setPos(lt + 5, at - ad - 1)          # na mesma linha, menor, alinhado embaixo
                largura = lt + 5 + ld
                if f.desnivel is not None:              # desnível no círculo, depois da seção
                    largura += 4 + self._circulo_desnivel(titulo, f.desnivel, fonte, largura + 4, at - ad / 2 - 1)
            else:
                dim.setPos(0, at - 2)                    # na linha de baixo
                if f.dimensao_superior:                 # variação de seção: a de cima numa terceira linha
                    sup = QGraphicsSimpleTextItem(f.dimensao_superior, titulo)   # acompanha a dimensão
                    sup.setFont(fonte)
                    sup.setBrush(QColor(cores["dim_pilar"]))
                    sup.setPos(0, at - 2 + ad)
                    sup.setData(1, "rotulo")
                    sup.setVisible(dim.isVisible())
            dim.setData(1, "rotulo")
            dim.setData(6, QPointF(dim.pos()))           # lugar automático (grip da dimensão e Ctrl)
            if sup is not None:
                sup.setData(6, QPointF(sup.pos()))
            y = at - 2 + ad
            if f.tipo == "Laje" and f.desnivel is not None:     # desnível no círculo, embaixo do h
                y += 4 + self._circulo_desnivel(titulo, f.desnivel, fonte, 0.0, y + 4 + (ad / 2 + 3))
            if f.nivel is not None and f.tipo != "Laje":   # laje: marcas de nível próprias (10/11/2026)
                y += 10
                cx = lt / 2                             # centrado sob o título (Eng. Rodrigo, 09/11/2026)
                texto_nivel = QGraphicsSimpleTextItem(self._nivel(f.nivel), titulo)
                fonte_nivel = QFont(fonte)
                fonte_nivel.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["nivel"] / pl.ALTURA_TEXTO_MM)
                texto_nivel.setFont(fonte_nivel)
                texto_nivel.setBrush(QColor(cores["titulo"]))
                texto_nivel.setPos(cx + TEXTO_NIVEL_X, y - texto_nivel.boundingRect().height() - 1)
                marca = QGraphicsPathItem(_simbolo_de_nivel(cx, y, texto_nivel.boundingRect().width()), titulo)
                marca.setPen(QPen(QColor(cores["nivel"]), 1.0))
                marca.setData(1, "simbolo_nivel")
                texto_nivel.setData(1, "nivel")
        if f.tipo == "Viga":
            dx = 0.0 if f.ancora_rotulo == "inicio" else -largura
            # linha de base a FOLGA_TITULO_VIGA da face (pedido de 11/11/2026 02h40: mais perto da face; era a caixa
            # inteira, com a descida da fonte, 2 unidades acima)
            dy = -QFontMetricsF(titulo.font()).ascent() - FOLGA_TITULO_VIGA
        elif f.tipo == "Pilar":
            dx, dy = 1.0, 0.5      # abaixo e à direita, junto do vértice (J.15c, pedido de 11/11 01h45)
        elif f.tipo == "Laje":
            dx, dy = -lt / 2, -at
        else:
            dx, dy = -lt / 2, -at / 2
        # a tela tem y para baixo: o ângulo do modelo vira o oposto (no QTransform a última operação escrita é a
        # primeira aplicada ao ponto: primeiro desloca, depois gira em volta do ponto do rótulo)
        titulo.setTransform(QTransform().rotate(-f.angulo_rotulo).translate(dx, dy))
        k = self._anotacao(titulo, pl.ALTURAS_TEXTO_MM["titulo"] if dupla else pl.ALTURA_TEXTO_MM, titulo.font())
        for filho in titulo.childItems():           # seção, nível e desnível na altura de papel de cada um
            if isinstance(filho, QGraphicsSimpleTextItem):
                alvo = pl.ALTURAS_TEXTO_MM["nivel"] if filho.data(1) == "nivel" else pl.ALTURA_TEXTO_MM
                filho.setScale(pl.altura_no_modelo(alvo, self.escala_vista) / (QFontMetricsF(filho.font()).capHeight() * k))
        titulo.setPos(*f.posicao_rotulo)
        titulo.setData(1, "rotulo")
        titulo.setData(3, f.angulo_rotulo)
        if dim is not None and f.deslocamento_dimensao is not None:   # dimensão levada pelo grip dela (10/11/2026)
            self._colocar_dimensao(titulo, dim, sup, f.deslocamento_dimensao)
        if (f.sem_contorno or f.titulo_sobre_vazio) and f.camada == "ativo":   # J.3c, J.15p (C-08): título vermelho
            for parte in (titulo, *titulo.childItems()):
                if isinstance(parte, QGraphicsSimpleTextItem):
                    parte.setBrush(QColor(CORES.vermelho))
        if f.camada == "ativo":                         # o clique (e os dois cliques) no título escolhe o elemento
            titulo.setData(4, f.elemento_id)
        self.cena.addItem(titulo)
        self._linha_de_chamada(f, titulo)
        if f.camada == "ativo":
            self.rotulos[f.elemento_id] = titulo
            if dim is not None:
                self.rotulos_dim[f.elemento_id] = (dim, sup)
            self.partes_rotulo[f.elemento_id] = [(parte, parte.brush()) for parte in (titulo, *titulo.childItems())
                                                 if isinstance(parte, QGraphicsSimpleTextItem)]

    @staticmethod
    def _colocar_dimensao(titulo, dim, sup, deslocamento) -> None:
        """Leva a dimensão (e a linha de cima da variação de seção) ao lugar automático mais o deslocamento (m, no
        modelo). A dimensão é filha do título: mover o título a leva junto."""
        auto = dim.data(6)                                # lugar automático (no título), gravado no _rotular
        alvo = titulo.mapFromScene(titulo.mapToScene(auto) + QPointF(*deslocamento))
        delta = alvo - auto
        dim.setPos(auto + delta)
        if sup is not None:
            sup.setPos(sup.data(6) + delta)
        for parte in titulo.childItems():               # o círculo do desnível fica junto da seção (revisão, 10/11)
            if parte.data(1) in ("desnivel", "circulo_desnivel"):
                if parte.data(6) is None:
                    parte.setData(6, QPointF(parte.pos()))
                parte.setPos(parte.data(6) + delta)


    def _linha_de_chamada(self, f: pl.Figura, titulo=None) -> None:
        """PLA-37: título levado para longe do elemento ganha linha de chamada com seta no elemento."""
        seg = pl.linha_de_chamada(f, pl.altura_no_modelo(pl.DISTANCIA_CHAMADA_MM, self.escala_vista))
        if seg is None:
            return
        (x0, y0), (x1, y1) = seg
        sublinhado = self._sublinhado_do_titulo(titulo)
        if sublinhado is not None:
            # pedido de 10/11/2026: a linha fica sob o título (primeira linha) e a chamada sai da ponta dele que fica
            # mais perto do elemento
            a, b = sublinhado
            pa, pb = pl.ponto_mais_perto_do_contorno(f, a), pl.ponto_mais_perto_do_contorno(f, b)
            (x0, y0), (x1, y1) = (a, pa) if math.dist(a, pa) <= math.dist(b, pb) else (b, pb)
            # ponta do sublinhado dentro do elemento: o título encosta nele e não leva chamada (revisão m6)
            if any(pg_ponto_no_poligono((x0, y0), c) != pg_FORA for c in f.contornos):
                return
        comp = math.hypot(x1 - x0, y1 - y0)
        if comp <= 1e-9:
            return
        seta = min(pl.altura_no_modelo(pl.SETA_CHAMADA_MM, self.escala_vista), comp)
        ux, uy = (x1 - x0) / comp, (y1 - y0) / comp
        bx, by = x1 - ux * seta, y1 - uy * seta              # base da seta, com meia largura de seta/3
        caminho = QPainterPath(QPointF(x0, y0))
        caminho.lineTo(bx, by)
        if sublinhado is not None:
            caminho.moveTo(*sublinhado[0])
            caminho.lineTo(*sublinhado[1])
        ponta = QPainterPath(QPointF(x1, y1))
        ponta.lineTo(bx - uy * seta / 3, by + ux * seta / 3)
        ponta.lineTo(bx + uy * seta / 3, by - ux * seta / 3)
        ponta.closeSubpath()
        cor = QColor(self.cores["titulo"])
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        linha = QGraphicsPathItem(caminho)
        linha.setPen(caneta)
        cabeca = QGraphicsPathItem(ponta, linha)
        cabeca.setPen(caneta)
        cabeca.setBrush(Qt.BrushStyle.NoBrush)           # seta vazada (pedido de 10/11/2026)
        cabeca.setData(1, "seta_chamada")
        linha.setZValue(Z_ROTULO)
        linha.setData(1, "chamada")
        linha.setData(2, f.elemento_id)
        self.cena.addItem(linha)

    @staticmethod
    def _sublinhado_do_titulo(titulo):
        """Pontas (m) da linha sob a primeira linha do título (o nome, sem a seção), no ângulo do título; None se o
        título não está desenhado."""
        if titulo is None or titulo.scene() is None:
            return None
        r = titulo.boundingRect()
        a, b = titulo.mapToScene(QPointF(r.left(), r.bottom())), titulo.mapToScene(QPointF(r.right(), r.bottom()))
        return (a.x(), a.y()), (b.x(), b.y())

    def _estilo_selecao(self) -> None:
        cores = self.cores
        cor_selecao = QColor(CORES.selecao_vista)
        for ident, partes in getattr(self, "partes_rotulo", {}).items():   # título e dimensão do escolhido (10/11/2026)
            escolhido = ident in self.selecao
            for parte, pincel in partes:
                parte.setBrush(QBrush(cor_selecao) if escolhido else pincel)
        for ident, marca in getattr(self, "marcas_nivel_itens", {}).items():   # marcas de nível da laje
            escolhida = ident in self.selecao
            caneta = QPen(cor_selecao if escolhida else QColor(cores["nivel"]), 2.0 if escolhida else 1.0)
            marca.setPen(caneta)
            for filho in marca.childItems():
                filho.setBrush(cor_selecao if escolhida else QColor(cores["titulo"]))
        for item, caneta, pincel in getattr(self, "itens_corte", ()):     # J.1h: o corte escolhido na cor da seleção
            escolhido = item.data(2) in self.selecao
            if caneta is None:                                         # texto (letra, título)
                item.setBrush(QBrush(cor_selecao) if escolhido else pincel)
                continue
            nova = QPen(caneta)
            if escolhido:
                nova.setColor(cor_selecao)
                nova.setWidthF(caneta.widthF() + 1.0)
            item.setPen(nova)
            if pincel.style() != Qt.BrushStyle.NoBrush:
                item.setBrush(QBrush(cor_selecao) if escolhido else pincel)
        for ident, itens in getattr(self, "itens_desenho", {}).items():   # J.3h: textos e símbolos
            base = itens[0].data(6) or self.cores["titulo"]                  # eixo: a cor dos eixos (J.3i)
            cor = QColor(CORES.selecao_vista) if ident in self.selecao else QColor(base)
            for item in itens:
                if isinstance(item, QGraphicsSimpleTextItem):
                    fixa = item.data(7)                        # número da nuvem: vermelho fora da seleção
                    item.setBrush(QColor(fixa) if fixa and ident not in self.selecao else cor)
                elif isinstance(item, QGraphicsTextItem):      # nota: texto escuro sobre o fundo claro
                    item.setDefaultTextColor(cor if ident in self.selecao else QColor(TEXTO_NOTA))
                elif isinstance(item, (QGraphicsPathItem, QGraphicsRectItem)):
                    caneta = QPen(item.pen())
                    caneta.setColor(cor)
                    item.setPen(caneta)
                    if item.data(5) == "cheio":
                        item.setBrush(cor)
        for f in self.figuras:
            if f.camada != "ativo" or f.elemento_id not in self.itens:
                continue
            item = self.itens[f.elemento_id][0]
            selecionado = f.elemento_id in self.selecao
            contorno, preenchimento = cores[f.tipo]
            cor = QColor(CORES.selecao_vista) if selecionado else QColor(contorno)
            if selecionado:
                caneta = QPen(cor, 2.6)
                caneta.setCosmetic(True)
            else:                                           # J.14b: estilo e espessura da parte no esquema
                caneta = self.caneta_parte(f.tipo, PARTES_DA_FIGURA[f.tipo][0])
            so_arestas = f.tipo == "Bordo" or (f.tipo == "Viga" and f.arestas is not None) or (
                f.tipo == "Laje" and f.elemento_id in getattr(self, "_arestas_laje", {}))
            item.setPen(caneta if not so_arestas or selecionado else QPen(Qt.PenStyle.NoPen))
            for filho in item.childItems():                  # hachura e traços dos cantos
                if filho.data(1) == "hachura_clara":        # cor fixa, cinza-claro
                    continue
                if filho.data(1) == "linhas_laje":          # 11/11/2026 10h01: só as arestas livres da laje
                    filho.setPen(QPen(Qt.PenStyle.NoPen) if selecionado else caneta)
                    continue
                if filho.data(1) == "linhas_viga":          # PLA-49: as linhas da viga, com a caneta do contorno
                    filho.setPen(caneta)
                    continue
                if filho.data(1) == "borda_por_cima":       # a borda do pilar acima da hachura
                    filho.setPen(item.pen())
                    continue
                if filho.data(1) == "linha_bordo":          # J.2f: tracejada, na cor da seleção quando escolhido
                    if selecionado:
                        tracejada = QPen(cor, 1.4, Qt.PenStyle.DashLine)
                        tracejada.setCosmetic(True)
                    else:                                   # J.14b: o estilo da linha do bordo no esquema
                        tracejada = self.caneta_parte("Bordo", "linha", minimo_px=1.4)
                    filho.setPen(tracejada)
                    continue
                if filho.data(1) == "secao_abaixo":         # a parte da seção de baixo que acaba aqui: cinza cheio
                    filho.setPen(caneta)
                    filho.setBrush(QBrush(QColor(CORES.selecao_vista) if selecionado else QColor(cores["morre"])))
                    continue
                fina = QPen(QColor(CORES.selecao_vista) if selecionado else
                            QColor(cores["hachura"] if f.preenchimento == "hachura" else contorno), 0.9)
                fina.setCosmetic(True)
                filho.setPen(fina)
            if f.preenchimento == "cheio":
                item.setBrush(QBrush(QColor(CORES.selecao_vista) if selecionado else QColor(cores["morre"])))
            elif f.preenchimento in ("hachura", "vazio"):
                fundo = QColor(CORES.selecao_vista)
                fundo.setAlpha(70)
                tampa = self.fundo_pintado()
                if f.contorno_abaixo:                       # tampa o cinza de baixo onde a seção continua
                    item.setBrush(QBrush(QColor(CORES.selecao_vista) if selecionado else tampa))
                elif f.tipo == "Pilar" and f.situacao == "nasce":
                    branco = QColor(BRANCO_PILAR_NASCE)
                    item.setBrush(QBrush(_misturar(branco, QColor(CORES.selecao_vista), 70 / 255) if selecionado
                                         else branco))
                elif f.tipo == "Pilar":
                    # seção do pilar sólida (Eng. Rodrigo, 09/11/2026): o fundo opaco esconde as linhas das vigas
                    # que chegam nele; selecionado, a cor da seleção já misturada com o fundo
                    item.setBrush(QBrush(_misturar(tampa, QColor(CORES.selecao_vista), 70 / 255) if selecionado
                                         else tampa))
                else:
                    item.setBrush(QBrush(fundo) if selecionado else Qt.BrushStyle.NoBrush)
            else:
                fundo = QColor(preenchimento)
                if selecionado:
                    fundo = QColor(CORES.selecao_vista)
                    fundo.setAlpha(70)
                item.setBrush(QBrush(fundo))
        self._penas_nos_itens()

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        if self._enquadrar_pendente:
            self.enquadrar()
            self._enquadrar_pendente = True

    # --- grade e eixos ---------------------------------------------------------------------------
    def definir_hachuras(self, ligadas: bool) -> None:
        if ligadas == self.hachuras_ligadas:
            return
        self.hachuras_ligadas = ligadas
        self.botao_hachuras.blockSignals(True)
        self.botao_hachuras.setChecked(ligadas)
        self.botao_hachuras.blockSignals(False)
        self.redesenhar()
        self._estilo_selecao()

    def _definir_grade(self, ligada: bool) -> None:
        self.grade_ligada = ligada
        self.canvas.viewport().update()

    def passo_da_grade(self) -> float:
        return pl.passo_grade(1.0 / self._escala)

    def desenhar_grade(self, painter: QPainter, retangulo: QRectF) -> None:
        cores = self.cores
        if self.modo_plotagem:                  # papel: sem grade e sem os eixos da origem
            return
        if self.grade_ligada:
            passo = self.passo_da_grade()
            forte = passo * 5
            x0, x1 = retangulo.left(), retangulo.right()
            y0, y1 = retangulo.top(), retangulo.bottom()
            for cor, p in ((cores["grade"], passo), (cores["grade_forte"], forte)):
                caneta = QPen(QColor(cor), 0)
                painter.setPen(caneta)
                i0, i1 = math.floor(x0 / p), math.ceil(x1 / p)
                j0, j1 = math.floor(y0 / p), math.ceil(y1 / p)
                if (i1 - i0) + (j1 - j0) > 2000:
                    continue
                for i in range(i0, i1 + 1):
                    painter.drawLine(QPointF(i * p, y0), QPointF(i * p, y1))
                for j in range(j0, j1 + 1):
                    painter.drawLine(QPointF(x0, j * p), QPointF(x1, j * p))
        # eixos da origem: x em vermelho, y em verde (como no CAD)
        for cor, a, b in ((cores["x"], QPointF(retangulo.left(), 0.0), QPointF(retangulo.right(), 0.0)),
                          (cores["y"], QPointF(0.0, retangulo.top()), QPointF(0.0, retangulo.bottom()))):
            caneta = QPen(QColor(cor), 1.2)
            caneta.setCosmetic(True)
            painter.setPen(caneta)
            painter.drawLine(a, b)

    # --- zoom, arrasto e enquadrar ---------------------------------------------------------------
    def escala(self) -> float:
        """Pixels por metro."""
        return self._escala

    def _mover_centro(self, cx: float, cy: float) -> None:
        self.canvas.centerOn(cx, cy)

    def _centro(self) -> tuple[float, float]:
        c = self.canvas.mapToScene(self.canvas.viewport().rect().center())
        return c.x(), c.y()

    def zoom_em(self, pos, fator: float) -> None:
        """Zoom com o ponto do modelo sob `pos` (pixels do viewport) parado. As linhas temporárias somem."""
        self._enquadrar_pendente = False
        self.limpar_linhas_temporarias()
        nova = min(max(self._escala * fator, ESCALA_MIN), ESCALA_MAX)
        if nova == self._escala:
            return
        px, py = float(pos.x()), float(pos.y())
        antes = self._modelo_no_pixel(px, py)
        cx, cy = self._centro()
        f = self._escala / nova
        # o centro novo mantém `antes` no mesmo pixel: c' = p + (c − p)·(escala antiga / nova)
        self._escala = nova
        self.canvas.setTransform(self.canvas.transform().fromScale(nova, -nova))
        self._mover_centro(antes[0] + (cx - antes[0]) * f, antes[1] + (cy - antes[1]) * f)
        self.canvas.viewport().update()

    # --- escala 1:N ------------------------------------------------------------------------------
    def denominador(self) -> float:
        """N da escala da vista 1:N."""
        return self.escala_vista

    def definir_escala(self, denominador: float) -> None:
        """Escala da vista 1:N: refaz as anotações no tamanho do papel × N; o zoom e a geometria não mudam."""
        if not denominador > 0:
            return
        self.escala_vista = float(denominador)
        self._mostrar_escala()
        self.redesenhar()

    def fator_anotacao(self) -> float:
        """Metros do modelo por unidade local das anotações. As anotações são montadas em "pixels de texto" da fonte
        base; a altura das maiúsculas dessa fonte (como a altura de texto do CAD) vale ALTURA_TEXTO_MM no papel, então no modelo vale ALTURA_TEXTO_MM·N/1000 m. Títulos e níveis usam fontes
        proporcionais (ALTURAS_TEXTO_MM)."""
        return pl.altura_no_modelo(pl.ALTURA_TEXTO_MM, self.escala_vista) / QFontMetricsF(self._fonte_base()).capHeight()

    def _fonte_base(self) -> QFont:
        fonte = QFont(FONTE_PADRAO)                    # pedido de 11/11/2026 21h22: GOST é a fonte padrão do desenho
        fonte.setPointSizeF(7.5)
        return fonte

    def _anotacao(self, item: QGraphicsItem, altura_mm: float | None = None, fonte: QFont | None = None) -> float:
        """Anotação em tamanho de papel: unidades locais × fator, com o y de volta para baixo (texto legível). Com
        `altura_mm` e `fonte`, o fator faz as maiúsculas dessa fonte medirem exatamente essa altura no papel (o tamanho
        em pontos das fontes arredonda as métricas). Devolve o fator."""
        if altura_mm is None:
            k = self.fator_anotacao()
        else:
            k = pl.altura_no_modelo(altura_mm, self.escala_vista) / QFontMetricsF(fonte).capHeight()
        item.setTransform(item.transform() * QTransform.fromScale(k, -k))
        return k

    def _escala_digitada(self) -> None:
        n = pl.ler_escala(self.combo_escala.currentText())
        if n is None:
            self._mostrar_escala()               # texto inválido: volta a mostrar a escala atual
        else:
            self.definir_escala(n)

    def _mostrar_escala(self) -> None:
        self.combo_escala.blockSignals(True)
        self.combo_escala.setCurrentIndex(-1)
        self.combo_escala.setEditText(pl.texto_da_escala(self.denominador()))
        self.combo_escala.blockSignals(False)

    def _modelo_no_pixel(self, px: float, py: float) -> tuple[float, float]:
        """Ponto do modelo num pixel do viewport, sem arredondar o pixel (o mapToScene do Qt pede inteiros)."""
        centro_px = QPointF(self.canvas.viewport().rect().center())
        cx, cy = self._centro()
        return cx + (px - centro_px.x()) / self._escala, cy - (py - centro_px.y()) / self._escala

    def arrastar(self, dx: float, dy: float) -> None:
        self._enquadrar_pendente = False
        cx, cy = self._centro()
        self._mover_centro(cx - dx / self._escala, cy + dy / self._escala)
        self.canvas.viewport().update()

    def _caixa_total(self) -> tuple[float, float, float, float]:
        """Caixa das figuras da planta mais a dos cortes desenhados fora dela (pavimento inteiro, abaixo)."""
        caixa = pl.caixa(self.figuras) or (0.0, 0.0, 10.0, 10.0)
        fora = self.caixa_cortes
        if fora is None or fora.isNull():
            return caixa
        return (min(caixa[0], fora.left()), min(caixa[1], fora.top()),
                max(caixa[2], fora.right()), max(caixa[3], fora.bottom()))

    def estado_da_vista(self) -> tuple[float, tuple[float, float]]:
        """Zoom e centro (para a planta refeita na troca de arranjo continuar onde estava)."""
        c = self.canvas.mapToScene(self.canvas.viewport().rect().center())
        return self._escala, (c.x(), c.y())

    def restaurar_vista(self, estado) -> None:
        escala, (cx, cy) = estado
        self._escala = min(max(escala, ESCALA_MIN), ESCALA_MAX)
        self.canvas.setTransform(self.canvas.transform().fromScale(self._escala, -self._escala))
        self._mover_centro(cx, cy)
        self._enquadrar_pendente = False
        self.canvas.viewport().update()

    def enquadrar(self, margem: float = 0.08) -> None:
        self.limpar_linhas_temporarias()             # zoom (enquadrar também): as linhas de construção somem
        caixa = self._caixa_total()
        largura = max(caixa[2] - caixa[0], 1.0)
        altura = max(caixa[3] - caixa[1], 1.0)
        vp = self.canvas.viewport().rect()
        escala = min(vp.width() / largura, vp.height() / altura) * (1 - 2 * margem)
        self._escala = min(max(escala, ESCALA_MIN), ESCALA_MAX)
        self.canvas.setTransform(self.canvas.transform().fromScale(self._escala, -self._escala))
        self._mover_centro((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2)
        self.canvas.viewport().update()
        if self.isVisible():
            self._enquadrar_pendente = False

    # --- seleção ---------------------------------------------------------------------------------
    def selecionar(self, ids) -> frozenset[str]:
        if frozenset(ids) != self.selecao:
            self.largar_grip_pendente()                 # outra seleção (árvore, 3D, painel): o grip pendente cai
        self.selecao = frozenset(ids)
        self._estilo_selecao()
        self._mostrar_grip()
        return self.selecao

    # --- menu do botão direito (J.1k, PLA-38) ------------------------------------------------------
    def botao_direito(self, pos, global_pos=None) -> bool:
        """Botão direito: no comando, fica para a confirmação (J.2e); sem comando, sobre um elemento fora da seleção
        seleciona só ele, e com seleção pede o menu (Propriedades, Mover, Copiar, Apagar, propriedades, Ponto fixo)."""
        if self.comando in COMANDOS_QUE_CONCLUEM:
            self.concluir_e_selecionar()                # PLA-39: conclui; desde 11/11/2026 volta ao Selecionar
            return True
        if self.comando == "laje":
            self.confirmar_vazio()                      # PLA-27: o botão direito confirma o vazio
            return True
        if self.comando is not None:
            return False
        ident = self.elemento_em(pos)
        if ident and ident not in self.selecao:
            self.elementoClicado.emit(ident, False)
        if not self.selecao:
            self.repetirPedido.emit()                   # PLA-50: fora de elemento e sem seleção, repete o último
            return True
        canto = ""
        figura = next((f for f in self.figuras if f.elemento_id == ident and f.camada == "ativo"), None)
        if figura is not None:
            raio = RAIO_CANTO_PX / max(self._escala, 1e-9)
            canto = pl.canto_no_ponto(figura, self._modelo_no_pixel(float(pos.x()), float(pos.y())), raio)
        if global_pos is None:
            global_pos = self.canvas.viewport().mapToGlobal(QPointF(pos).toPoint())
        self.menuPedido.emit(global_pos, ident, canto)
        return True

    # --- grip do título (pedido de 09/11/2026) ------------------------------------------------------
    def elemento_do_grip(self) -> str | None:
        """Elemento cujo título tem grip (PLA-37: pilar, viga ou laje; fundação quando existir): o único selecionado
        no pavimento ativo."""
        if len(self.selecao) == 1 and next(iter(self.selecao)) in getattr(self, "marcas_nivel_itens", {}):
            return next(iter(self.selecao))           # marca de nível da laje (10/11/2026): grip próprio
        ids = [f.elemento_id for f in self.figuras if f.camada == "ativo" and f.tipo in TIPOS_COM_GRIP
               and f.elemento_id in self.selecao]
        return ids[0] if len(self.selecao) == 1 and len(ids) == 1 and ids[0] in self.rotulos else None

    viga_do_grip = elemento_do_grip           # nome do J.1g, mantido

    def ids_dos_cortes(self) -> set[str]:
        """IDs dos cortes desenhados nesta planta (do pavimento ativo e do edifício)."""
        if self.edificio is None:
            return set()
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return {c.id for c in (*(pav.cortes if pav else ()), *self.edificio.cortes)}

    def elementos_escolhidos(self) -> frozenset[str]:
        """A seleção sem os cortes (J.1h): o que Mover e Copiar levam."""
        return self.selecao - self.ids_dos_cortes()

    def corte_do_grip(self):
        """J.1h: o corte da planta (do pavimento ativo ou do edifício) quando é o único escolhido; senão None."""
        if len(self.selecao) != 1 or self.edificio is None:
            return None
        ident = next(iter(self.selecao))
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        cortes = list(pav.cortes if pav else ()) + list(self.edificio.cortes)
        return next((c for c in cortes if c.id == ident), None)

    @staticmethod
    def pontos_dos_grips(corte) -> dict[str, tuple[float, float]]:
        """Grips do corte: as duas pontas e, com caixa de escopo, o meio do lado de trás (profundidade)."""
        a, b = tuple(corte.a), tuple(corte.b)
        saida = {"a": a, "b": b}
        c = math.dist(a, b)
        if corte.tipo != "local" and corte.profundidade > 0 and c > 1e-9:
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            h = corte.profundidade
            saida["profundidade"] = ((a[0] + b[0]) / 2 + n[0] * h, (a[1] + b[1]) / 2 + n[1] * h)
        return saida

    def _mostrar_grips_corte(self) -> None:
        for g in self.grips_corte:
            if g.scene() is not None:
                self.cena.removeItem(g)
        self.grips_corte = []
        corte = self.corte_do_grip()
        if corte is None:
            return
        caneta = QPen(QColor(CORES.selecao_vista), 1.2)
        caneta.setCosmetic(True)
        for nome, (x, y) in self.pontos_dos_grips(corte).items():
            g = QGraphicsRectItem(-GRIP_PX / 2, -GRIP_PX / 2, GRIP_PX, GRIP_PX)
            g.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            g.setZValue(Z_MARCADOR)
            g.setData(1, "grip")
            g.setData(2, nome)
            g.setPen(caneta)
            g.setBrush(QColor(CORES.selecao_vista).lighter(160))
            g.setPos(x, y)
            self.cena.addItem(g)
            self.grips_corte.append(g)

    def pegar_grip_corte(self, pos) -> bool:
        """Clique num grip do corte escolhido: começa a arrastar a ponta (com os snaps) ou a profundidade."""
        corte = self.corte_do_grip()
        if corte is None:
            return False
        folga = GRIP_PX / 2 + 2
        for g in self.grips_corte:
            p = self.canvas.mapFromScene(g.pos())
            if abs(pos.x() - p.x()) <= folga and abs(pos.y() - p.y()) <= folga:
                self._arrasto_corte = (corte, g.data(2))
                return True
        return False

    def geometria_do_arrasto(self, ponto) -> tuple:
        """(a, b, profundidade) do corte com o grip arrastado até o ponto do modelo. A profundidade é a distância ao
        alinhamento; do outro lado, as pontas trocam (a vista vira, como no desenho do corte)."""
        corte, alca = self._arrasto_corte
        a, b, h = tuple(corte.a), tuple(corte.b), float(corte.profundidade)
        if alca == "a":
            a = tuple(ponto)
        elif alca == "b":
            b = tuple(ponto)
        else:
            c = math.dist(a, b)
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            h = (ponto[0] - a[0]) * n[0] + (ponto[1] - a[1]) * n[1]
            if h < 0:
                a, b, h = b, a, -h
        return a, b, h

    def arrastar_grip_corte(self, pos) -> None:
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        a, b, h = self.geometria_do_arrasto(ponto)
        caminho = QPainterPath()
        caminho.moveTo(*a)
        caminho.lineTo(*b)
        c = math.dist(a, b)
        if h > 0 and c > 1e-9:
            n = (-(b[1] - a[1]) / c * h, (b[0] - a[0]) / c * h)
            caminho.lineTo(b[0] + n[0], b[1] + n[1])
            caminho.lineTo(a[0] + n[0], a[1] + n[1])
            caminho.closeSubpath()
        self.previa.setPath(caminho)
        self.previa.setVisible(True)

    def soltar_grip_corte(self, pos) -> None:
        """Fim do arrasto do grip: pontas e profundidade novas vão para a janela (ação que o Ctrl+Z desfaz)."""
        if self._arrasto_corte is None:
            return
        ponto, _snap = self.resolver_ponto(pos)
        corte = self._arrasto_corte[0]
        a, b, h = self.geometria_do_arrasto(ponto)
        self._arrasto_corte = None
        self.previa.setPath(QPainterPath())
        if math.dist(a, b) < 1e-6:                      # pontas iguais: não há corte
            return
        if corte.tipo != "local" and corte.profundidade > 0 and h < 0.01:   # a caixa de escopo não some no arrasto
            return
        if (a, b, h) == (tuple(corte.a), tuple(corte.b), corte.profundidade):
            return
        self.corteEditado.emit(corte.id, a, b, float(h))

    # --- grip no vértice (pedido de 09/11/2026 22h18) ---------------------------------------------------
    def caixa_do_texto(self, d) -> list[tuple[float, float]] | None:
        """J.15m: cantos do texto como desenhado (inserção, inferior direito, superior direito, superior esquerdo), em
        m. A largura e a altura vêm do item da tela (dependem da fonte), medidas na direção do ângulo do texto."""
        itens = self.itens_desenho.get(d.id) or []
        item = next((i for i in itens if isinstance(i, QGraphicsSimpleTextItem)), None)
        if item is None or not d.pontos:
            return None
        ix, iy = map(float, d.pontos[0])
        u = (math.cos(d.angulo), math.sin(d.angulo))
        v = (-u[1], u[0])
        r = item.boundingRect()
        cantos = [item.mapToScene(q) for q in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight())]
        w = max((c.x() - ix) * u[0] + (c.y() - iy) * u[1] for c in cantos)
        h = max((c.x() - ix) * v[0] + (c.y() - iy) * v[1] for c in cantos)
        return [(ix, iy), (ix + u[0] * w, iy + u[1] * w), (ix + u[0] * w + v[0] * h, iy + u[1] * w + v[1] * h),
                (ix + v[0] * h, iy + v[1] * h)]

    def cantos_do_texto_do_furo(self, furo) -> list[tuple[float, float]] | None:
        """Pedido de 11/11/2026 18h27: [inserção (alto à esquerda da primeira linha), fim da primeira linha na direção
        do texto] em m, ou None sem texto na tela. O fim fica na largura da linha mais comprida."""
        textos = [i for i in self.itens_desenho.get(furo.id) or () if isinstance(i, QGraphicsSimpleTextItem)]
        if not textos:
            return None
        ins = textos[0].mapToScene(textos[0].boundingRect().topLeft())
        u = (math.cos(furo.angulo_texto), math.sin(furo.angulo_texto))
        largura = max(max((c.x() - ins.x()) * u[0] + (c.y() - ins.y()) * u[1]
                          for c in (t.mapToScene(t.boundingRect().topRight()),
                                    t.mapToScene(t.boundingRect().bottomRight()))) for t in textos)
        return [(ins.x(), ins.y()), (ins.x() + u[0] * largura, ins.y() + u[1] * largura)]

    def _furo_do_grip(self, ident: str):
        return next((f for p in self.edificio.pavimentos for f in getattr(p, "furos_viga", ())
                     if f.id == ident), None) if self.edificio is not None else None

    def vertices_do_grip(self) -> tuple[str, list[tuple[float, float]]] | None:
        """(ID, vértices em m) do pilar ou da viga quando é o único escolhido no pavimento ativo: os cantos da seção
        do pilar nesta planta (o retângulo ou o polígono) ou os pontos do eixo da viga; senão None."""
        if self.linha_escolhida is not None and not self.selecao:   # J.15n: pontas e meio da linha de construção
            if 0 <= self.linha_escolhida < len(self.linhas_temporarias):
                a, b = self.linhas_temporarias[self.linha_escolhida]
                return f"linha:{self.linha_escolhida}", [tuple(a), tuple(b), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
            self.linha_escolhida = None
        if len(self.selecao) != 1 or self.edificio is None:
            return None
        ident = next(iter(self.selecao))
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return None
        viga = next((v for v in pav.vigas if v.id == ident), None)
        if viga is not None:
            return ident, [tuple(p) for p in viga.pontos]
        cota = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo.startswith("Cota ")), None)
        if cota is not None:                             # J.15g2: pontos medidos (onde estão agora) e a posição
            from estructo.desenho import cotas as ct
            mapa = self.mapa_de_ancoras() if any(cota.ancoras) else {}
            return ident, [tuple(p) for p in ct.pontos_da_cota(cota, mapa)[0]]
        texto = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo == "Texto"), None)
        if texto is not None:                            # J.15m: inserção, giro (inferior direito) e escala
            caixa = self.caixa_do_texto(texto)
            return (ident, caixa[:3]) if caixa is not None else None
        nivel = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo == "Nível"
                      and d.estilo == "planta" and d.pontos), None)
        if nivel is not None:                            # pedido de 11/11/2026 09h16: símbolo e texto (chamada)
            return ident, [tuple(nivel.pontos[0]), self.ponto_do_texto_do_nivel(nivel)]
        seta = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo in DESENHOS_COM_GRIP), None)
        if seta is not None:                             # pedido de 10/11/2026 04h59: início e ponta da seta (e chamadas)
            return ident, [tuple(p) for p in seta.pontos]
        furo = next((f for f in getattr(pav, "furos_viga", ()) if f.id == ident), None)
        if furo is not None:                             # pedido de 11/11/2026 18h27: inserção e giro do texto
            cantos = self.cantos_do_texto_do_furo(furo)
            return (ident, cantos) if cantos is not None else None
        eixo = next((x for x in self.edificio.eixos if x.id == ident), None)
        if eixo is not None:                             # pedido de 10/11/2026 05h11: as pontas do eixo de locação
            return ident, [tuple(p) for p in eixo.pontos]
        pilar = next((p for p in self.edificio.pilares if p.id == ident), None)
        lance = pilar.lance(self.pavimento_ativo) if pilar is not None else None
        if lance is None:
            return None
        return ident, [tuple(p) for p in contorno_do_pilar(pilar, lance)]

    def _mostrar_grips_vertice(self) -> None:
        for g in self.grips_vertice:
            if g.scene() is not None:
                self.cena.removeItem(g)
        self.grips_vertice = []
        alvo = self.vertices_do_grip()
        if alvo is None:
            return
        caneta = QPen(QColor(CORES.selecao_vista), 1.2)
        caneta.setCosmetic(True)
        lado = GRIP_PX - 2                                # menor que o grip do título, para não confundir
        for k, (x, y) in enumerate(alvo[1]):
            g = QGraphicsRectItem(-lado / 2, -lado / 2, lado, lado)
            g.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            g.setZValue(Z_MARCADOR)
            g.setData(1, "grip")
            g.setData(2, k)
            g.setPen(caneta)
            g.setBrush(QColor(CORES.selecao_vista))
            g.setPos(x, y)
            self.cena.addItem(g)
            self.grips_vertice.append(g)

    def pegar_vertice(self, pos) -> bool:
        """Clique num grip de vértice: começa a arrastar o vértice (com os snaps)."""
        alvo = self.vertices_do_grip()
        if alvo is None:
            return False
        folga = GRIP_PX / 2 + 2
        perto = []                     # grips vizinhos podem se sobrepor na tela: vale o mais perto no modelo
        m = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        for g in self.grips_vertice:
            p = self.canvas.mapFromScene(g.pos())
            if abs(pos.x() - p.x()) <= folga and abs(pos.y() - p.y()) <= folga:
                perto.append((math.hypot(m[0] - g.pos().x(), m[1] - g.pos().y()), int(g.data(2))))
        if not perto:
            return False
        self._arrasto_vertice = (alvo[0], min(perto)[1], alvo[1])
        return True

    def arrastar_vertice(self, pos) -> None:
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        self._previa_do_grip(*self._arrasto_vertice, ponto)

    def _texto_do_grip(self, ident: str):
        return next((d for p in self.edificio.pavimentos for d in getattr(p, "desenhos", ())
                     if d.id == ident and d.tipo == "Texto"), None) if self.edificio is not None else None

    def _previa_do_grip(self, ident: str, k: int, vertices, ponto) -> None:
        """Prévia do grip arrastado (ou do grip escolhido no clique-clique, J.15n) até `ponto`."""
        ponto = self._restringir_grip(ident, k, ponto)
        if ident.startswith("linha:"):                    # J.15n: a linha nova e as cotas dinâmicas
            a, b = self._linha_movida(vertices, k, ponto)
            caminho = QPainterPath()
            caminho.moveTo(*a)
            caminho.lineTo(*b)
            self.previa.setPath(caminho)
            self.previa.setVisible(True)
            origem = vertices[k] if k == 2 else (b if k == 0 else a)
            fim = ponto if k == 2 else (a if k == 0 else b)
            dx, dy = fim[0] - origem[0], fim[1] - origem[1]
            cm_ = lambda v: f"{v * 100:.1f}".replace(".", ",")      # noqa: E731
            self.cursorMudou.emit(f"DIST = {cm_(math.hypot(dx, dy))}  DX = {cm_(dx)}  DY = {cm_(dy)}  "
                                  f"ANG = {math.degrees(math.atan2(dy, dx)):.1f}°".replace(".", ","))
            if k < len(self.grips_vertice):
                self.grips_vertice[k].setPos(*ponto)
            return
        novos = list(vertices)
        novos[k] = tuple(ponto)
        caminho = QPainterPath()
        caminho.moveTo(*novos[0])
        for q in novos[1:]:
            caminho.lineTo(*q)
        abertos = {v.id for p in self.edificio.pavimentos for v in (*p.vigas, *getattr(p, "desenhos", ()))} | \
            {x.id for x in self.edificio.eixos}
        if ident not in abertos:
            caminho.closeSubpath()                        # pilar: seção fechada
        cota = next((d for p in self.edificio.pavimentos for d in getattr(p, "desenhos", ())
                     if d.id == ident and d.tipo.startswith("Cota ")), None)
        if cota is not None:                              # J.15g2: a prévia é a própria cota com o ponto novo
            g = self.geometria_da_cota(cota.tipo, novos, cota.orientacao)
            if g is not None:
                caminho = self._caminho_da_cota(g)[0]
        if self._furo_do_grip(ident) is not None:          # texto do furo: a linha de base girada ou movida
            a, b = vertices[0], vertices[1]
            if k == 0:
                a, b = tuple(ponto), (b[0] + ponto[0] - a[0], b[1] + ponto[1] - a[1])
            elif math.dist(ponto, a) > 1e-9:
                comp = math.dist(a, b)
                ang = math.atan2(ponto[1] - a[1], ponto[0] - a[0])
                b = (a[0] + comp * math.cos(ang), a[1] + comp * math.sin(ang))
            caminho = QPainterPath()
            caminho.moveTo(*a)
            caminho.lineTo(*b)
        if self._texto_do_grip(ident) is not None:        # J.15m: a caixa do texto movida, girada ou esticada
            caminho = QPainterPath()
            caixa = self._caixa_do_grip_de_texto(vertices, k, ponto)
            if caixa is not None:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in caixa]))
                caminho.closeSubpath()
        self.previa.setPath(caminho)
        self.previa.setVisible(True)
        if k < len(self.grips_vertice):
            self.grips_vertice[k].setPos(*ponto)

    @staticmethod
    def _linha_movida(vertices, k: int, ponto):
        """J.15n: pontas (0 e 1) movem cada ponta; o meio (2) move a linha inteira."""
        a, b = tuple(vertices[0]), tuple(vertices[1])
        if k == 0:
            return tuple(ponto), b
        if k == 1:
            return a, tuple(ponto)
        dx, dy = ponto[0] - vertices[2][0], ponto[1] - vertices[2][1]
        return (a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)

    def _restringir_grip(self, ident: str, k: int, ponto):
        """Pedido de 11/11/2026 09h04: o grip do eixo horizontal anda só em x; o do vertical, só em y (a mesma regra do
        comando de domínio, para a prévia mostrar onde a ponta vai parar)."""
        eixo = next((x for x in getattr(self.edificio, "eixos", None) or () if x.id == ident), None)
        if eixo is None or not 0 <= k < len(eixo.pontos):
            return ponto
        from estructo.modelo.comandos import ponto_do_grip_do_eixo
        return ponto_do_grip_do_eixo(eixo, k, ponto)

    def _aplicar_grip(self, ident: str, k: int, vertices, ponto) -> None:
        """Fim do grip: no modelo pela janela (Ctrl+Z desfaz); na linha de construção, aqui mesmo (ela é temporária)."""
        self.referencia_grip = vertices[k]
        if ident in self.pontos_auto_furo:               # texto do furo: o domínio mede do ponto automático
            self.referencia_grip = self.pontos_auto_furo[ident]
        if ident.startswith("linha:"):
            i = int(ident.split(":", 1)[1])
            a, b = self._linha_movida(vertices, k, ponto)
            if math.dist(a, b) > 1e-9 and 0 <= i < len(self.linhas_temporarias):
                self.linhas_temporarias[i] = (a, b)
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            self._mostrar_grip()
            return
        self.verticeMovido.emit(ident, k, (float(ponto[0]), float(ponto[1])))

    def linha_em(self, pos) -> int | None:
        """J.15n: a linha de construção a até 3 px do clique (a mais perto)."""
        from estructo.geometria import poligonos as pg
        if not self.linhas_temporarias:
            return None
        m = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        px = self._modelo_no_pixel(float(pos.x()) + 3.0, float(pos.y()))
        folga = math.dist(m, px)
        perto = [(pg.distancia_ponto_segmento(m, a, b), i) for i, (a, b) in enumerate(self.linhas_temporarias)]
        d, i = min(perto)
        return i if d <= folga else None

    @staticmethod
    def _caixa_do_grip_de_texto(vertices, k: int, ponto):
        """Os 4 cantos da caixa do texto depois do grip k ir até `ponto` (mesma regra do domínio)."""
        (ix, iy), (rx, ry), (sx, sy) = vertices[:3]
        caixa = [(ix, iy), (rx, ry), (sx, sy), (ix + sx - rx, iy + sy - ry)]
        px, py = ponto
        if k == 0:
            return [(x + px - ix, y + py - iy) for x, y in caixa]
        if k == 1:
            if math.hypot(px - ix, py - iy) < 1e-9:
                return None
            giro = math.atan2(py - iy, px - ix) - math.atan2(ry - iy, rx - ix)
            c, s_ = math.cos(giro), math.sin(giro)
            return [(ix + (x - ix) * c - (y - iy) * s_, iy + (x - ix) * s_ + (y - iy) * c) for x, y in caixa]
        d2 = (sx - ix) ** 2 + (sy - iy) ** 2
        f = ((px - ix) * (sx - ix) + (py - iy) * (sy - iy)) / d2 if d2 > 1e-18 else 0.0
        return [(ix + (x - ix) * f, iy + (y - iy) * f) for x, y in caixa] if f > 0 else None

    def soltar_vertice(self, pos) -> None:
        """Fim do arrasto do vértice: o ponto novo vai para a janela (ação que o Ctrl+Z desfaz)."""
        if self._arrasto_vertice is None:
            return
        ponto, _snap = self.resolver_ponto(pos)
        ident, k, vertices = self._arrasto_vertice
        self._arrasto_vertice = None
        self.previa.setPath(QPainterPath())
        if math.dist(ponto, vertices[k]) < 1e-6:          # sem arrasto: clique no grip → clique-clique (J.15n)
            self._grip_pendente = (ident, k, vertices)
            self.cursorMudou.emit("Grip: clique a nova posição ou digite (x;y, @dx;dy); no grip de escala do texto, "
                                  "o número é o multiplicador (2 = 2x). Esc cancela.")
            return
        self._aplicar_grip(ident, k, vertices, ponto)

    _grip_brilhando = None

    def _grips_visiveis(self) -> list:
        grips = [*getattr(self, "grips_vertice", ()), *getattr(self, "grips_corte", ())]
        grips += [g for g in (getattr(self, "grip", None), getattr(self, "grip_dim", None)) if g is not None]
        return [g for g in grips if g.scene() is not None and g.isVisible()]

    def _brilho_dos_grips(self, pos) -> None:
        """Pedido de 11/11/2026 19h34: no elemento selecionado, o grip sob o mouse brilha (maior e claro): é o que o
        clique vai pegar."""
        alvo = None
        if self.comando is None:
            folga, melhor = GRIP_PX / 2 + 2, math.inf
            for g in self._grips_visiveis():
                p = self.canvas.mapFromScene(g.scenePos())
                d = max(abs(pos.x() - p.x()), abs(pos.y() - p.y()))
                if d <= folga and d < melhor:
                    alvo, melhor = g, d
        anterior = self._grip_brilhando
        if anterior is alvo:
            return
        import shiboken6
        if anterior is not None and shiboken6.isValid(anterior) and anterior.scene() is not None:
            anterior.setScale(1.0)
            anterior.setBrush(anterior.data(9) if anterior.data(9) is not None else anterior.brush())
        self._grip_brilhando = alvo
        if alvo is not None:
            alvo.setData(9, alvo.brush())
            alvo.setScale(1.5)
            alvo.setBrush(QColor("#FFFFFF"))

    def largar_grip_pendente(self) -> None:
        """Larga o grip do clique-clique (e a prévia dele)."""
        if self._grip_pendente is not None:
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
            if self.comando is None:
                self.auxiliar, self.referencia = None, None

    def referencia_no_grip(self) -> bool:
        """Pedido de 11/11/2026 19h38: com um grip escolhido (ou sendo arrastado), F pede um ponto de referência; o
        x;y digitado depois conta dele (sem F, o número digitado é o deslocamento na direção do mouse)."""
        if self.comando is not None:
            return False
        anterior = (self._grip_pendente, self._arrasto_vertice)
        if self._arrasto_vertice is not None:            # o arrasto vira clique-clique: soltar o botão não aplica
            self._grip_pendente, self._arrasto_vertice = self._arrasto_vertice, None
        if not self._grip_pendente_vale():
            self._grip_pendente, self._arrasto_vertice = anterior
            return False
        self.auxiliar, self.pontos_auxiliares, self.referencia = "referencia", [], None
        self.cursorMudou.emit("Referência: clique o ponto de referência")
        return True

    def _grip_pendente_vale(self) -> bool:
        """O grip pendente só vale enquanto o mesmo elemento continua o escolhido, com os mesmos vértices (a seleção
        mudou pela árvore ou pelo 3D, um comando dividiu ou apagou, Ctrl+Z: o grip é largado e o clique é normal)."""
        if self._grip_pendente is None:
            return False
        ident, _k, vertices = self._grip_pendente
        atual = self.vertices_do_grip()
        if atual is None or atual[0] != ident or [tuple(v) for v in atual[1]] != [tuple(v) for v in vertices]:
            self.largar_grip_pendente()
            return False
        return True

    def concluir_grip_pendente(self, ponto) -> None:
        """J.15n: destino do grip do clique-clique (clique ou valor digitado)."""
        ident, k, vertices = self._grip_pendente
        self._grip_pendente = None
        self.auxiliar, self.referencia = None, None
        self.previa.setPath(QPainterPath())
        if math.dist(ponto, vertices[k]) < 1e-6:
            self._mostrar_grip()
            return
        self._aplicar_grip(ident, k, vertices, ponto)

    def _mostrar_grip(self) -> None:
        self._mostrar_grips_corte()
        self._mostrar_grips_vertice()
        ident = self.elemento_do_grip()
        self.grip.setVisible(ident is not None)
        if ident is not None:
            self.grip.setPos(self.rotulos[ident].pos())
            caneta = QPen(QColor(CORES.selecao_vista), 1.2)
            caneta.setCosmetic(True)
            self.grip.setPen(caneta)
            self.grip.setBrush(QColor(CORES.selecao_vista).lighter(160))
        dim = self._dimensao_do_grip(ident)
        self.grip_dim.setVisible(dim is not None)
        if dim is not None:
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim[0]))
            self.grip_dim.setPen(self.grip.pen())
            self.grip_dim.setBrush(self.grip.brush())

    def _dimensao_do_grip(self, ident: str | None):
        """(texto, linha de cima) da dimensão visível do elemento com grip; None se não há."""
        if ident is None or ident not in self.rotulos_dim:
            return None
        dim = self.rotulos_dim[ident]
        return dim if dim[0].isVisible() else None

    @staticmethod
    def _ponto_do_grip_dim(dim) -> QPointF:
        r = dim.boundingRect()
        return dim.mapToScene(QPointF(r.left() - r.height() / 2, r.center().y()))   # à esquerda, sem cobrir o texto

    def _no_grip(self, grip, pos) -> bool:
        if not grip.isVisible():
            return False
        p = self.canvas.mapFromScene(grip.pos())
        folga = GRIP_PX / 2 + 2
        return abs(pos.x() - p.x()) <= folga and abs(pos.y() - p.y()) <= folga

    def no_grip(self, pos) -> bool:
        return self._no_grip(self.grip, pos)

    def no_grip_dim(self, pos) -> bool:
        return self._no_grip(self.grip_dim, pos)

    def pegar_grip(self, pos, restaurar: bool = False) -> bool:
        """Clique no grip: começa a arrastar o título (a dimensão vai junto); no losango da dimensão, só ela. Com
        Ctrl, volta à posição automática."""
        no_titulo = self.no_grip(pos)
        if not no_titulo and not self.no_grip_dim(pos):
            return False
        ident = self.elemento_do_grip()
        el = self._elemento_do_titulo(ident)
        if not no_titulo:                                  # grip da dimensão (pedido de 10/11/2026)
            if restaurar:
                if el is not None and el.deslocamento_dimensao is not None:
                    self.rotuloMovido.emit(ident + pl.SUFIXO_DIMENSAO, None)
                return True
            antes = el.deslocamento_dimensao if el is not None and el.deslocamento_dimensao else (0.0, 0.0)
            self._arrasto_rotulo = (ident + pl.SUFIXO_DIMENSAO, self._modelo_no_pixel(float(pos.x()), float(pos.y())),
                                    tuple(antes))
            return True
        if restaurar:
            if el is not None and el.deslocamento_titulo is not None:   # já automático: nada a desfazer
                self.rotuloMovido.emit(ident, None)
            return True
        titulo = self.rotulos[ident]
        self._arrasto_rotulo = (ident, self._modelo_no_pixel(float(pos.x()), float(pos.y())), (titulo.pos().x(), titulo.pos().y()))
        return True

    def arrastar_rotulo(self, pos) -> None:
        ident, inicio, origem = self._arrasto_rotulo
        p = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        novo = QPointF(origem[0] + p[0] - inicio[0], origem[1] + p[1] - inicio[1])
        dono = pl.elemento_da_dimensao(ident)
        if dono is not None:                               # só a dimensão anda, dentro do título
            dim, sup = self.rotulos_dim[dono]
            self._colocar_dimensao(self.rotulos[dono], dim, sup, (novo.x(), novo.y()))
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim))
            return
        self.rotulos[ident].setPos(novo)
        self.grip.setPos(novo)
        dim = self._dimensao_do_grip(ident)
        if dim is not None:
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim[0]))

    def soltar_rotulo(self, pos) -> None:
        """Fim do arrasto: o deslocamento novo (o antigo mais o arrasto) vai para o modelo (comando que se desfaz)."""
        if self._arrasto_rotulo is None:
            return
        self.arrastar_rotulo(pos)
        ident, inicio, _origem = self._arrasto_rotulo
        self._arrasto_rotulo = None
        p = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        dx, dy = p[0] - inicio[0], p[1] - inicio[1]
        if math.hypot(dx, dy) * self._escala < 1.0:       # menos de 1 px: foi só um clique
            return
        dono = pl.elemento_da_dimensao(ident)
        el = self._elemento_do_titulo(dono or ident)
        campo = "deslocamento_dimensao" if dono is not None else "deslocamento_titulo"
        antes = getattr(el, campo, None) if el is not None else None
        antes = antes or (0.0, 0.0)
        self.rotuloMovido.emit(ident, (antes[0] + dx, antes[1] + dy))

    def _elemento_do_titulo(self, ident: str):
        """Pilar do edifício, ou viga ou laje do pavimento ativo (no pavimento-tipo é o mesmo elemento em todas as
        ocorrências), dono do título com grip."""
        if self.edificio is None:
            return None
        pilar = next((p for p in self.edificio.pilares if p.id == ident), None)
        if pilar is not None:
            return pilar
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return next((e for e in (*pav.vigas, *pav.lajes) if e.id == ident), None) if pav else None

    # --- J.6 (5.1, MOD-04): marcadores da consistência ------------------------------------------------------------
    def definir_marcadores(self, marcadores) -> None:
        """Ocorrências da consistência com lugar na planta; só as do pavimento ativo aparecem. O clique no marcador
        escolhe o elemento (dado 4, como o clique no próprio elemento) e a dica mostra a mensagem."""
        novos = list(marcadores)
        if novos == self.marcadores_consistencia and self.itens_marcadores and all(
                item.scene() is self.cena for item in self.itens_marcadores):
            return                          # J.7: os mesmos marcadores já desenhados
        self.marcadores_consistencia = novos
        self._desenhar_marcadores()

    def _desenhar_marcadores(self) -> None:
        for item in self.itens_marcadores:
            if item.scene() is not None:
                self.cena.removeItem(item)
        self.itens_marcadores = []
        fonte = QFont(self._fonte_base())
        fonte.setBold(True)
        fonte.setPixelSize(MARCADOR_CONSISTENCIA_PX - 4)
        for m in self.marcadores_consistencia:
            # a laje aberta (C-07) já tem o título vermelho como marcador na planta; o "!" só cobriria o título
            if m.pavimento_id != self.pavimento_ativo or m.codigo in ("C-07", "C-08"):
                continue
            raio = MARCADOR_CONSISTENCIA_PX / 2
            cor = QColor(CORES.vermelho if m.severidade == "erro" else CORES.ambar)
            bola = QGraphicsEllipseItem(-raio, -raio, 2 * raio, 2 * raio)
            bola.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)   # tamanho de tela fixo
            bola.setPos(QPointF(*m.ponto))
            bola.setBrush(QBrush(cor))
            bola.setPen(QPen(QColor("#FFFFFF"), 1.5))
            bola.setZValue(Z_MARCADOR - 1)
            bola.setData(1, "marcador")
            bola.setData(4, m.ids[0] if m.ids else "")
            bola.setData(8, m.chave)
            bola.setToolTip(m.mensagem)
            sinal = QGraphicsSimpleTextItem("!", bola)
            sinal.setFont(fonte)
            sinal.setBrush(QBrush(QColor("#FFFFFF")))
            r = sinal.boundingRect()
            sinal.setPos(-r.width() / 2, -r.height() / 2)
            self.cena.addItem(bola)
            self.itens_marcadores.append(bola)

    def marcador_em(self, pos):
        """Marcador da consistência no pixel (ou None)."""
        for item in self.canvas.items(round(pos.x()), round(pos.y())):
            dono = _pai_do_item(item) or item
            if dono.data(1) == "marcador":
                return next((m for m in self.marcadores_consistencia if m.chave == dono.data(8)), None)
        return None

    filtro_tipos: frozenset | None = None   # tipos do modelo que o filtro de seleção deixa escolher (None: todos)
    referencial: Referencial = Referencial()   # J.19c: origem compartilhada do projeto
    coordenadas_compartilhadas: bool = False   # J.19c: a barra de estado mostra (e #x;y lê) a compartilhada

    def iniciar_ponto_da_origem(self) -> None:
        """J.19c: Transformação global › Ponto conhecido: o próximo clique (com as capturas) é o ponto cujas
        coordenadas no sistema compartilhado o usuário vai digitar."""
        self.ativar_selecionar()
        self.comando = "origem"
        self._atualizar_selecionar()
        self.cursorMudou.emit("Origem compartilhada: clique o ponto conhecido (ex.: o cruzamento dos eixos A e 1)")

    def _entrada_no_modelo(self, entrada, base):
        """J.19c (revisor): com a barra na compartilhada, o valor digitado está no sistema da arquitetura. As
        coordenadas absolutas (#x;y, e x;y sem ponto base) passam pela `interna`; os deslocamentos (@dx;dy, x;y a partir
        da base) giram de −θ; o ângulo polar perde θ. A distância pura não muda."""
        if not self.coordenadas_compartilhadas or self.referencial.identidade:
            return entrada
        tipo, valor = entrada
        r = self.referencial
        if tipo == "absoluto" or (tipo == "coordenada" and base is None):
            return tipo, r.interna(valor)
        if tipo in ("relativo", "coordenada"):
            c, s_ = math.cos(r.rotacao), math.sin(r.rotacao)
            return tipo, (c * valor[0] + s_ * valor[1], -s_ * valor[0] + c * valor[1])
        if tipo == "polar":
            return tipo, (valor[0], valor[1] - r.rotacao)
        return entrada

    def passa_no_filtro(self, ident: str) -> bool:
        if self.filtro_tipos is None:
            return True
        if self.edificio is None:
            return False
        from estructo.modelo.comandos import ComandoRecusado, localizar
        try:
            return localizar(self.edificio, ident)[0] in self.filtro_tipos
        except ComandoRecusado:
            return False

    def elemento_em(self, pos) -> str:
        """ID do elemento do pavimento ativo no pixel (o de cima, o mesmo que o brilho mostra); senão o mais perto num
        raio de 5 px. Sem prioridade por tipo (D-65, Eng. Rodrigo em 11/11/2026 19h03: "a seleção se dará pelo brilho
        de seleção ou pelo clique sobre ou próximo do elemento")."""
        px, py = round(pos.x()), round(pos.y())
        # pedido de 11/11/2026 19h16: com o filtro de seleção, só os tipos dele se escolhem (clique, brilho, caixa)
        no_pixel = [i for i in self.canvas.items(px, py) if _ident_do_item(i)
                    and self.passa_no_filtro(_ident_do_item(i))]   # de cima para baixo
        if no_pixel:
            return _ident_do_item(no_pixel[0])
        r = RAIO_CLIQUE_PX
        ponto = self._modelo_no_pixel(px, py)
        candidatos = [i for i in self.canvas.items(QRect(px - r, py - r, 2 * r + 1, 2 * r + 1)) if _ident_do_item(i)
                      and self.passa_no_filtro(_ident_do_item(i))]
        if not candidatos:
            return ""

        def distancia(item) -> float:
            caminho = item.sceneTransform().map(item.shape())   # só os anéis (o X não conta como borda)
            melhor = math.inf
            for k in range(caminho.elementCount()):
                e = caminho.elementAt(k)
                if k + 1 < caminho.elementCount() and caminho.elementAt(k + 1).isLineTo():
                    f = caminho.elementAt(k + 1)
                    melhor = min(melhor, sn._distancia_segmento(ponto, (e.x, e.y), (f.x, f.y)))
            return melhor
        return _ident_do_item(min(candidatos, key=lambda i: (round(distancia(i), 9), -i.zValue())))

    # --- cursor, snaps e cliques -----------------------------------------------------------------
    def snaps_ativos(self) -> set[str]:
        return set(self.snaps_ligados)

    def definir_snaps(self, ligados) -> None:
        self.snaps_ligados = {t for t in sn.normalizar_ativos(ligados) if t in sn.TIPOS_SNAP}
        self.linhas_adquiridas = ()
        self._mostrar_ortogonal()

    def alternar_ortogonal(self) -> None:
        self.snaps_ligados ^= {"Ortogonal"}
        self._mostrar_ortogonal()
        self.snapsMudaram.emit(set(self.snaps_ligados))

    def _mostrar_ortogonal(self) -> None:
        self.botao_ortogonal.blockSignals(True)
        self.botao_ortogonal.setChecked("Ortogonal" in self.snaps_ligados)
        self.botao_ortogonal.blockSignals(False)

    def _ortogonal_do_botao(self, ligado: bool) -> None:
        if ligado != ("Ortogonal" in self.snaps_ligados):
            self.alternar_ortogonal()

    def definir_sistema_local(self, ligado: bool, angulo: float | None = None) -> None:
        """Liga o sistema local (e o ortogonal com ele, para lançar no alinhamento) ou volta a 0° e 90°."""
        if angulo is not None:
            self.angulo_local = float(angulo)
        self.sistema_local = ligado
        for w, v in ((self.botao_local, ligado), (self.angulo, None)):
            w.blockSignals(True)
            if v is not None:
                w.setChecked(v)
            w.blockSignals(False)
        self.angulo.blockSignals(True)
        self.angulo.setValue(self.angulo_local)
        self.angulo.setEnabled(ligado)
        self.angulo.blockSignals(False)
        if ligado and "Ortogonal" not in self.snaps_ligados:
            self.alternar_ortogonal()

    def _angulo_digitado(self, valor: float) -> None:
        self.angulo_local = float(valor)

    def angulo_ortogonal(self) -> float:
        """Ângulo (rad) do eixo x da cruz do ortogonal: o do sistema local, ou 0 (0° e 90°, o padrão)."""
        return math.radians(self.angulo_local) if self.sistema_local else 0.0

    def resolver_ponto(self, pos) -> tuple[tuple[float, float], sn.Snap | None]:
        cursor = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        if self.comando in ("viga_viga", "ajustar_face"):   # J.15l3: escolhem a parte pelo cursor, sem snap
            return cursor, None
        if self.comando in ("eixo_horizontal", "eixo_vertical") and self.cliques_forma:
            ponto, snap = self._resolver_sem_restricao(pos, cursor)     # 09h04: o fim fica na direção do eixo
            x0, y0 = self.cliques_forma[0]
            return ((ponto[0], y0) if self.comando == "eixo_horizontal" else (x0, ponto[1])), snap
        return self._resolver_sem_restricao(pos, cursor)

    def _resolver_sem_restricao(self, pos, cursor):
        if self.comando == "viga":                      # PLA-46: captura magnética no pilar, pelo critério
            ima = pl.captura_no_pilar(self.figuras, cursor, RAIO_IMA_PX / self._escala,
                                      (self._opcoes_lancamento().get("captura") or "Vértice"))
            if ima is not None:
                return ima.ponto, ima
        refs, ativos = self._referencias_do_cursor(), self.snaps_ativos()
        if self.na_posicao_da_cota():                   # J.15g3: alinhar pela cota vizinha ou por qualquer linha
            refs, ativos = self._referencias_com_cotas(refs), ativos | {sn.SOBRE_A_LINHA}
        raio = self.raio_snap_px / self._escala
        if {"Extensão", "Paralelo", "Interseção aparente"} & ativos:   # J.19: a linha tocada fica adquirida
            self.linhas_adquiridas = sn.adquirir(cursor, refs, raio, self.linhas_adquiridas)
        snap = sn.resolver(cursor, refs, raio, self.ponto_de_referencia(), ativos, self.angulo_ortogonal(),
                           self.linhas_adquiridas)
        return (snap.ponto if snap else cursor), snap

    linhas_adquiridas: tuple = ()
    raio_snap_px: int = RAIO_SNAP_PX               # J.19: a caixa de configuração das capturas o muda

    _cache_andamento: tuple = (None, None)
    _cache_cotas: tuple = (None, None)

    def na_posicao_da_cota(self) -> bool:
        """J.15g3: o próximo clique é a posição da linha de cota (o último ponto das cotas reta, angular e de arco; na
        cota contínua, só no primeiro elo)."""
        if self.comando not in COMANDOS_COTA or self.comando in ("cota_raio", "cota_diametro"):
            return False
        if self.comando == "cota_continua" and self.cadeia_cota is not None:
            return False
        return len(self.cliques_forma) == COMANDOS_ANOTACAO[self.comando][2] - 1

    def _referencias_com_cotas(self, refs):
        """As referências mais as linhas de cota das cotas do pavimento (para o snap Sobre a linha), guardadas até o
        próximo redesenho."""
        chave = (refs, id(getattr(self, "itens_desenho", None)))
        anterior = self._cache_cotas[0]
        if anterior is None or anterior[0] is not refs or anterior[1] != chave[1]:
            from estructo.desenho import cotas as ct
            mapa = self.mapa_de_ancoras()
            linhas = []
            for d in self._desenhos_do_pavimento():
                if d.tipo in ("Cota linear", "Cota alinhada"):
                    g = self.geometria_da_cota(d.tipo, ct.pontos_da_cota(d, mapa)[0], d.orientacao)
                    if g is not None and g.linhas:
                        linhas.append(g.linhas[0])
            self._cache_cotas = (chave, sn.somar(refs, sn.referencias(segmentos=linhas)))
        return self._cache_cotas[1]

    def pontos_em_andamento(self) -> list[tuple[float, float]]:
        """Vértices já clicados da poligonal em andamento (viga, bordo, abertura, contorno de laje, linha, polilinha)."""
        if self.comando in ("viga", "bordo", "abertura", "laje"):
            return [tuple(p) for p in self.pontos_viga]
        if self.comando in ("linha", "polilinha"):
            return list(self.cliques_forma)
        return []

    def _referencias_do_cursor(self):
        """As referências da planta mais os vértices e trechos da poligonal em andamento (pedido de 10/11/2026
        00h11: snap na extremidade da linha, inclusive no primeiro ponto, para fechar a poligonal)."""
        andamento = self.pontos_em_andamento()
        if not andamento:
            return self.referencias
        chave = (self.referencias, tuple(andamento))
        if self._cache_andamento[0] is None or self._cache_andamento[0][0] is not chave[0] \
                or self._cache_andamento[0][1] != chave[1]:
            ref = self.referencias
            segs = [(andamento[i], andamento[i + 1]) for i in range(len(andamento) - 1)]
            self._cache_andamento = (chave, sn.somar(ref, sn.referencias(andamento, segs)))
        return self._cache_andamento[1]

    def fechar_poligonal(self) -> bool:
        """C (close, pedido de 10/11/2026 00h11): com três vértices ou mais, liga o último ao primeiro e conclui."""
        pontos = self.pontos_em_andamento()
        if len(pontos) < 3:
            return False
        primeiro, ultimo = tuple(pontos[0]), tuple(pontos[-1])
        ja_fechada = math.dist(primeiro, ultimo) <= 1e-9
        if ja_fechada:          # revisor m1: já clicou no primeiro; só conclui
            pontos = pontos[:-1]
            if self.comando in ("viga", "bordo", "abertura", "laje"):
                self.pontos_viga.pop()
            else:
                self.cliques_forma.pop()
            if len(pontos) < 3:
                return False
            ultimo = tuple(pontos[-1])
        if self.comando == "bordo":
            self.pontos_viga.append(primeiro)
            return self.concluir_viga()
        if self.comando == "viga":
            # revisor M1: o domínio não aceita viga em anel; o trecho de fechamento vira uma viga própria
            if not self.concluir_viga():
                return False
            self.pontos_viga = [ultimo, primeiro]
            return self.concluir_viga()
        if self.comando == "abertura":
            return self.concluir_viga()                 # a abertura já é um polígono fechado
        if self.comando == "laje":
            return self.confirmar_vazio()
        if not ja_fechada:                              # linha e polilinha: o trecho do último ao primeiro
            self.linhas_temporarias.append((ultimo, primeiro))
            self.referencias = self._referencias_com_linhas()
            self.redesenhar_linhas()
        self.cliques_forma, self.base = [], None
        self._atualizar_marcador()
        return True

    def mover_cursor(self, pos) -> None:
        self.cursor_na_planta = True
        if self._ponto_digitado is not None and self.comando is not None and self.entrada.text():
            return                                      # 18h36: a prévia fica na coordenada digitada
        self.ponto_cursor, self.ultimo_snap = self.resolver_ponto(pos)
        self._brilho_dos_grips(pos)
        if self.comando is None and self._grip_pendente_vale():
            self._previa_do_grip(*self._grip_pendente, self.ponto_cursor)
        self._atualizar_marcador()
        self.atualizar_brilho(pos)

    # --- J.15l: brilho de pré-seleção ----------------------------------------------------------------
    @property
    def comando(self) -> str | None:
        return self.__dict__.get("_comando_atual")

    @comando.setter
    def comando(self, valor: str | None) -> None:
        self.__dict__["_comando_atual"] = valor
        if valor is not None and "brilho" in self.__dict__:   # comando começou (até pelo teclado): o brilho some
            self.apagar_brilho()

    def apagar_brilho(self) -> None:
        self.brilho_id = ""
        self.brilho.setVisible(False)

    def atualizar_brilho(self, pos) -> None:
        """Brilho de seleção (pedidos de 11/11/2026 02h08–02h13 e 02h55; referência: "Brilho de seleção" do TQS V22):
        no Selecionar, o elemento estrutural que o clique escolheria (`elemento_em`, a mesma regra) brilha: a viga e a
        laje preenchidas em claro; o pilar com um retângulo claro menor por dentro. Elementos de desenho (linhas,
        textos, cotas) não brilham: só se escolhem pelo clique ou pela caixa. Some quando o cursor se afasta."""
        if self.comando in COMANDOS_COM_PARTE and not self.modo_plotagem:
            self._brilho_da_parte(pos)                  # J.15l3: a parte que o comando vai mudar
            return
        if self.comando is not None or self.modo_plotagem or getattr(self, "_arrasto_vertice", None) is not None:
            self.apagar_brilho()
            return
        titulo = self._titulo_no_pixel(pos)
        if titulo is not None:                          # pedido de 11/11/2026 18h27: título = retângulo pontilhado
            ident, caminho = titulo
            if "titulo:" + ident == self.brilho_id and self.brilho.isVisible():
                return
            cor = QColor("#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)
            cor.setAlpha(ALFA_BRILHO_TITULO)
            caneta = QPen(cor, 1.0, Qt.PenStyle.DotLine)
            caneta.setCosmetic(True)
            self.brilho.setPen(caneta)
            self.brilho.setBrush(QBrush(Qt.BrushStyle.NoBrush))
            self.brilho.setPath(caminho)
            self.brilho.setZValue(Z_ROTULO + 0.1)
            self.brilho.setVisible(True)
            self.brilho_id = "titulo:" + ident
            return
        ident = self.elemento_em(pos)
        figura = next((f for f in self.figuras if f.elemento_id == ident and f.camada == "ativo"
                       and f.tipo in ("Pilar", "Viga", "Laje", "Abertura")), None) if ident else None
        if figura is None and ident in self.contornos_furo_viga:
            # pedido de 11/11/2026 19h30: o furo de viga também brilha (o quadro preenchido em claro)
            if ident == self.brilho_id and self.brilho.isVisible():
                return
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in self.contornos_furo_viga[ident]]))
            caminho.closeSubpath()
            self._pintar_brilho(caminho, Z_ROTULO - 0.05, ident)
            return
        if figura is None:
            self.apagar_brilho()
            return
        if ident == self.brilho_id and self.brilho.isVisible():
            return
        caminho = QPainterPath()
        caminho.setFillRule(Qt.FillRule.OddEvenFill)
        if figura.tipo == "Pilar":                    # retângulo menor, no centro do pilar
            anel = figura.contornos[0]
            cx = sum(p[0] for p in anel) / len(anel)
            cy = sum(p[1] for p in anel) / len(anel)
            menor = [(cx + (x - cx) * FATOR_BRILHO_PILAR, cy + (y - cy) * FATOR_BRILHO_PILAR) for x, y in anel]
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in menor]))
            caminho.closeSubpath()
        else:
            for anel in (*figura.contornos, *figura.furos):
                caminho.addPolygon(QPolygonF([QPointF(*p) for p in anel]))
                caminho.closeSubpath()
            # pedido de 11/11/2026 09h05: o brilho contorna o que fica por cima (a laje, as vigas e os pilares; a viga,
            # os pilares): não pinta a seção deles
            por_cima = ("Viga", "Pilar") if figura.tipo == "Laje" else ("Pilar",)
            recorte = QPainterPath()
            for f in self.figuras:
                if f.camada == "ativo" and f.tipo in por_cima and f.elemento_id != ident:
                    for anel in f.contornos:            # a viga cortada nos pilares tem vários trechos
                        secao = QPainterPath()
                        secao.addPolygon(QPolygonF([QPointF(*p) for p in anel]))
                        secao.closeSubpath()
                        if secao.boundingRect().intersects(caminho.boundingRect()):
                            recorte = recorte.united(secao)     # união: anéis em sentidos opostos não se anulam
            if not recorte.isEmpty():
                caminho = caminho.subtracted(recorte)
        # logo acima do preenchimento do próprio elemento e abaixo do que vem depois dele (eixo das vigas, vigas sobre a
        # laje, pilares sobre a viga): o brilho não apaga as linhas por onde passa (pedido de 11/11/2026 08h59)
        self._pintar_brilho(caminho, Z[figura.tipo] + 0.25, ident, ciano=figura.tipo == "Pilar")

    def _pintar_brilho(self, caminho, z: float, ident: str, ciano: bool = False) -> None:
        """Brilho cheio, claro (branco no fundo escuro, petróleo no claro); no pilar, ciano (pedidos de 11/11/2026
        19h17 e 19h29: só no pilar)."""
        cor = QColor(COR_BRILHO_PILAR if ciano else "#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)
        cor.setAlpha(ALFA_BRILHO_PILAR if ciano else ALFA_BRILHO)
        self.brilho.setPen(QPen(Qt.PenStyle.NoPen))
        self.brilho.setBrush(QBrush(cor))
        self.brilho.setPath(caminho)
        self.brilho.setZValue(z)
        self.brilho.setVisible(True)
        self.brilho_id = ident

    def _titulo_no_pixel(self, pos):
        """Pedido de 11/11/2026 18h27: o cursor sobre o título de um elemento (pilar, viga, laje, fundação, marca de
        nível, furo de viga) → (id, retângulo em volta do texto, na rotação dele); senão None. O retângulo é o da
        união dos textos visíveis do título, com uma folga de 15 % da altura da linha."""
        px, py = round(pos.x()), round(pos.y())
        topo = next((i for i in self.canvas.items(px, py) if _ident_do_item(i)), None)
        if topo is None:
            return None
        ident = _ident_do_item(topo)
        if not self.passa_no_filtro(ident):
            return None
        quadro, item = None, topo
        while item is not None:
            if self.rotulos.get(ident) is item or item.data(1) == "furo_viga":
                quadro = item
                break
            item = _pai_do_item(item)
        if quadro is None or (quadro.data(1) == "furo_viga" and not isinstance(topo, QGraphicsSimpleTextItem)):
            return None                                 # no furo, só o texto é título (o X é o furo)
        textos = [t for t in (quadro, *_descendentes(quadro))
                  if isinstance(t, QGraphicsSimpleTextItem) and t.isVisible() and t.text().strip()]
        if not textos:
            return None
        caixa = QRectF()
        for t in textos:
            caixa = caixa.united(quadro.mapFromItem(t, t.boundingRect()).boundingRect())
        folga = 0.15 * min(quadro.mapFromItem(t, t.boundingRect()).boundingRect().height() for t in textos)
        caminho = QPainterPath()
        caminho.addPolygon(quadro.mapToScene(caixa.adjusted(-folga, -folga, folga, folga)))
        caminho.closeSubpath()
        return ident, caminho

    def titulo_sobre_vazio(self, ponto) -> bool:
        """J.15p (C-08): o ponto está sobre uma abertura (shaft) ou um furo de laje do pavimento ativo (borda conta)."""
        from estructo.geometria import poligonos as pg
        for f in self.figuras:
            if f.camada != "ativo":
                continue
            aneis = f.contornos if f.tipo == "Abertura" else (f.furos if f.tipo == "Laje" else ())
            if any(len(c) >= 3 and pg.ponto_no_poligono(tuple(ponto), c) != pg.FORA for c in aneis):
                return True
        return False

    def partes_do_comando(self, ponto) -> list[tuple[float, float]] | None:
        """J.15l3 (pedido de 02h22, referência "Brilho de seleção" do TQS V22): nos comandos que escolhem a parte de
        uma viga ou pilar, o polígono da parte que o clique em `ponto` escolheria (m), ou None.
        - Viga × viga, 1º clique: o pedaço da ponta da viga mais perto (até 1/3 do trecho final, no máximo 50 cm);
          2º clique: o trecho da outra viga mais perto.
        - Ajustar face, 1º clique: a face da viga mais perto do cursor; 2º: a face do pilar ou viga mais perto.
        - Dividir: a linha do corte, de face a face."""
        from estructo.geometria import poligonos as pg
        from estructo.geometria.solidos import faixa_viga
        from estructo.planta import aresta_mais_proxima
        if self.edificio is None:
            return None
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return None
        n_clique = len(self.cliques_forma)
        espessura = max(math.dist(self._modelo_no_pixel(0.0, 0.0), self._modelo_no_pixel(3.0, 0.0)), 1e-4)

        def faixa_fina(a, b):
            c = math.dist(a, b)
            if c <= 1e-9:
                return None
            nx, ny = -(b[1] - a[1]) / c * espessura / 2, (b[0] - a[0]) / c * espessura / 2
            return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]

        def viga_perto(fora=()):
            perto = []
            for v in pav.vigas:
                if v.id in fora or len(v.pontos) < 2:
                    continue
                for a, b in zip(v.pontos, v.pontos[1:]):
                    d = pg.distancia_ponto_segmento(ponto, tuple(a), tuple(b)) - (v.b / 2 + abs(v.excentricidade))
                    perto.append((d, v, (tuple(a), tuple(b))))
            perto = [x for x in perto if x[0] <= 0.10]
            return min(perto, key=lambda x: x[0])[1:] if perto else (None, None)

        if self.comando == "viga_viga":
            v, trecho = viga_perto(fora=self._ids_do_primeiro_clique())
            if v is None:
                return None
            if n_clique == 0:
                pts = [tuple(q) for q in v.pontos]
                fim, antes = (pts[0], pts[1]) if math.dist(pts[0], ponto) <= math.dist(pts[-1], ponto) else (pts[-1], pts[-2])
                c = math.dist(fim, antes)
                if c <= 1e-9:
                    return None
                comp = min(c / 3, 0.5)
                inicio = (fim[0] + (antes[0] - fim[0]) * comp / c, fim[1] + (antes[1] - fim[1]) * comp / c)
                return list(faixa_viga(inicio, fim, v.b, v.alinhamento, v.excentricidade))
            return list(faixa_viga(trecho[0], trecho[1], v.b, v.alinhamento, v.excentricidade))
        if self.comando == "dividir_viga":
            v, trecho = viga_perto()
            if v is None:
                return None
            a, b = trecho
            c = math.dist(a, b)
            u = max(0.0, min(1.0, ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1])) / (c * c)))
            q = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            faixa = faixa_viga(a, b, v.b, v.alinhamento, v.excentricidade)
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            lados = [(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in faixa]
            return faixa_fina((q[0] + n[0] * min(lados), q[1] + n[1] * min(lados)),
                              (q[0] + n[0] * max(lados), q[1] + n[1] * max(lados)))
        if self.comando == "ajustar_face":
            if n_clique == 0:
                v, trecho = viga_perto()
                if v is None:
                    return None
                faixa = list(faixa_viga(trecho[0], trecho[1], v.b, v.alinhamento, v.excentricidade))
                a, b = trecho
                faces = [(p, q) for p, q in zip(faixa, faixa[1:] + faixa[:1])
                         if abs((q[0] - p[0]) * (b[1] - a[1]) - (q[1] - p[1]) * (b[0] - a[0])) < 1e-9]
                if not faces:
                    return None
                face = min(faces, key=lambda f: pg.distancia_ponto_segmento(ponto, *f))
                return faixa_fina(*face)
            fora = self._ids_do_primeiro_clique()
            achadas = [f for f in self.figuras if f.tipo in ("Pilar", "Viga") and f.camada == "ativo"
                       and f.elemento_id not in fora and f.contornos
                       and any(len(c) >= 3 and pg.ponto_no_poligono(ponto, c) != pg.FORA for c in f.contornos)]
            if not achadas:
                return None
            aresta = aresta_mais_proxima(achadas[0].contornos, ponto)
            return faixa_fina(*aresta) if aresta else None
        return None

    def _ids_do_primeiro_clique(self) -> tuple[str, ...]:
        """A viga do primeiro clique do comando (fica de fora no segundo)."""
        if not self.cliques_forma or self.edificio is None:
            return ()
        from estructo.geometria import poligonos as pg
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        q = self.cliques_forma[0]
        perto = [(min(pg.distancia_ponto_segmento(q, tuple(a), tuple(b)) for a, b in zip(v.pontos, v.pontos[1:]))
                  - (v.b / 2 + abs(v.excentricidade)), v.id) for v in (pav.vigas if pav else ()) if len(v.pontos) > 1]
        perto = [x for x in perto if x[0] <= 0.10]
        return (min(perto)[1],) if perto else ()

    def _brilho_da_parte(self, pos) -> None:
        self.brilho_id = ""                             # o J.15l2 só usa o brilho do Selecionar
        ponto = self.ponto_cursor if self.ponto_cursor is not None else self._modelo_no_pixel(pos.x(), pos.y())
        poligono = self.partes_do_comando(tuple(ponto))
        if not poligono:
            self.brilho.setVisible(False)
            return
        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([QPointF(*p) for p in poligono]))
        caminho.closeSubpath()
        cor = QColor("#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)
        cor.setAlpha(min(255, ALFA_BRILHO * 2))
        self.brilho.setPen(QPen(Qt.PenStyle.NoPen))     # revisão J.16: não herda o pontilhado do título
        self.brilho.setBrush(QBrush(cor))
        self.brilho.setPath(caminho)
        self.brilho.setZValue(Z_ROTULO - 0.6)          # a parte do comando fica por cima de tudo
        self.brilho.setVisible(True)

    def _circulo_desnivel(self, pai, desnivel: float, fonte: QFont, x: float, y_centro: float) -> float:
        """Círculo com o desnível em cm (positivo: topo acima do nível da planta), à direita de x; devolve a largura."""
        texto = QGraphicsSimpleTextItem(f"{desnivel * 100:.4g}", pai)
        texto.setFont(fonte)
        texto.setBrush(QColor(self.cores["titulo"]))
        lt, at = texto.boundingRect().width(), texto.boundingRect().height()
        r = max(lt, at) / 2 + 3
        circulo = QGraphicsEllipseItem(x, y_centro - r, 2 * r, 2 * r, pai)
        circulo.setPen(QPen(QColor(self.cores["titulo"]), 1.0))
        circulo.setData(1, "circulo_desnivel")
        texto.setPos(x + r - lt / 2, y_centro - at / 2)
        texto.setData(1, "desnivel")
        return 2 * r

    def _texto_nivel_corte(self, nivel: float) -> str:
        """Texto do símbolo de nível no corte, como no bloco do Eng. Rodrigo: "N: +5,02m"."""
        unidade = un.unidade_de_apresentacao("comprimento")
        return f"N: {'+' if nivel >= -5e-4 else ''}{self._formatar(nivel)}{unidade}".replace("+-", "-")

    def _nivel(self, nivel: float) -> str:
        unidade = un.unidade_de_apresentacao("comprimento")
        return f"{'+' if nivel >= -5e-4 else ''}{self._formatar(nivel)} {unidade}".replace("+-", "-")

    def _formatar(self, valor: float) -> str:
        unidade = un.unidade_de_apresentacao("comprimento")
        return un.formatar_numero(un.de_interna(valor, "comprimento", unidade), un.casas_de_apresentacao("comprimento", 2))

    def _formatar_coordenada(self, valor: float) -> str:
        """Coordenadas e distâncias do modelador (pedido de 10/11/2026 00h15: em cm por padrão)."""
        unidade = un.unidade_de_apresentacao("coordenada")
        return un.formatar_numero(un.de_interna(valor, "coordenada", unidade), un.casas_de_apresentacao("coordenada", 1))

    def _atualizar_marcador(self) -> None:
        unidade = un.unidade_de_apresentacao("coordenada")
        self._desenhar_previa()
        if self.ponto_cursor is None:
            self._texto("")
            self.marcador.setVisible(False)
            self.elastico.setVisible(False)
            return
        x, y = self.ponto_cursor
        if self.coordenadas_compartilhadas:              # J.19c: a coordenada no sistema compartilhado
            x, y = self.referencial.compartilhada((x, y))
        texto = f"X = {self._formatar_coordenada(x)}   Y = {self._formatar_coordenada(y)} {unidade}"
        if self.coordenadas_compartilhadas:
            texto += " (compartilhada)"
        if self.ultimo_snap is not None:
            texto += f"   • {self.ultimo_snap.tipo}"
        ref = self.ponto_de_referencia()
        if ref is not None:
            texto += f"   d = {self._formatar_coordenada(math.dist(ref, self.ponto_cursor))} {unidade}"
        elif self.medida is not None:
            texto += f"   medida: {self._formatar_coordenada(self.medida)} {unidade}"
        self._texto(texto.strip())
        caneta = QPen(QColor(self.cores["marcador"]), 1.6)
        caneta.setCosmetic(True)
        self.marcador.setPen(caneta)
        if self.ultimo_snap is not None:
            self.marcador.setPath(_marcador(self.ultimo_snap.tipo))
            self.marcador.setPos(*self.ultimo_snap.ponto)
            self.marcador.setVisible(True)
        else:
            self.marcador.setVisible(False)
        self._mostrar_leitura(ref)
        if ref is not None:
            linha = QPainterPath()
            linha.moveTo(*ref)
            linha.lineTo(*self.ponto_cursor)
            self.elastico.setPath(linha)
            elastico = QPen(QColor(self.cores["marcador"]), 1.0, Qt.PenStyle.DashLine)
            elastico.setCosmetic(True)
            self.elastico.setPen(elastico)
            self.elastico.setVisible(True)
        else:
            self.elastico.setVisible(False)

    def ponto_de_referencia(self) -> tuple[float, float] | None:
        """De onde contam a linha tracejada, a leitura junto ao ponteiro e a distância digitada: o ponto de referência
        (A ou F), senão o ponto base do comando; no Colar, o ponto base da cópia (onde estava o original)."""
        if self.referencia is not None:
            return self.referencia
        if self.base is not None:
            return self.base
        if self.comando == "colar" and self.base_moveis is not None:
            return tuple(self.base_moveis)
        grip = None
        if self.comando is None:
            grip = self._arrasto_vertice or (self._grip_pendente if self._grip_pendente_vale() else None)
        if grip is not None:                            # 11/11/2026 19h34: o grip anda com o ortogonal a partir dele
            return tuple(grip[2][grip[1]])
        return None

    @staticmethod
    def leitura_relativa(ref, ponto) -> tuple[float, float, float, float]:
        """(DIST, DX, DY, ANG em graus de 0 a 360, anti-horário a partir de +x) do ponto de referência ao ponto."""
        dx, dy = ponto[0] - ref[0], ponto[1] - ref[1]
        ang = math.degrees(math.atan2(dy, dx)) % 360.0 if math.hypot(dx, dy) > 1e-12 else 0.0
        return math.hypot(dx, dy), dx, dy, ang

    def _mostrar_leitura(self, ref) -> None:
        if ref is None or self.ponto_cursor is None or self.comando is None:
            self.leitura.setVisible(False)
            return
        dist, dx, dy, ang = self.leitura_relativa(ref, self.ponto_cursor)
        cm = lambda v: un.formatar_numero(v * 100.0, 1)        # noqa: E731 (pedido de 23h07: em centímetros)
        # pedido de 23h08: empilhado (DIST, DX, DY, ANG), estilo de texto Standard
        self.leitura_texto.setText(f"DIST {cm(dist)} cm\nDX {cm(dx)} cm\nDY {cm(dy)} cm\n"
                                   f"ANG {un.formatar_numero(ang, 1)}°")
        fonte = QFont("Arial")                                  # estilo Standard: Arial, peso normal, sem itálico
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setWeight(QFont.Weight.Normal)
        fonte.setItalic(False)
        # pedido de 11/11/2026: do tamanho da letra do painel de propriedades (TIPOGRAFIA.tamanho_base_pt, 9 pt) e sem o quadro
        fonte.setPointSizeF(float(TIPOGRAFIA.tamanho_base_pt))
        self.leitura_texto.setFont(fonte)
        self.leitura_texto.setBrush(QColor(self.cores["marcador"]))
        caixa = self.leitura_texto.boundingRect()
        self.leitura_texto.setPos(14 + 3, 14 + 1)          # abaixo e à direita do ponteiro, em pixels
        self.leitura.setRect(QRectF(14, 14, caixa.width() + 6, caixa.height() + 2))
        self.leitura.setBrush(Qt.BrushStyle.NoBrush)
        self.leitura.setPen(QPen(Qt.PenStyle.NoPen))
        self.leitura.setPos(*self.ponto_cursor)
        self.leitura.setVisible(True)

    def tecla_auxiliar(self, letra: str) -> bool:
        """M: o próximo ponto é o meio de dois cliques; A ou F: o próximo clique é o ponto de referência (a distância e
        o @dx;dy digitados contam dele). Só durante um comando que pede pontos."""
        if self.comando in (None, "apoio"):
            return False
        letra = letra.upper()
        if letra == "F" and self.mover_por_dois_pontos():     # 11/11/2026: no Mover flutuante, F pede os dois pontos
            return True
        if letra == "M":
            self.auxiliar, self.pontos_auxiliares = "medio", []
            self.cursorMudou.emit("Ponto médio: clique o primeiro ponto")
        elif letra in ("A", "F"):
            self.auxiliar, self.pontos_auxiliares = "referencia", []
            self.cursorMudou.emit("Referência: clique o ponto de referência")
        else:
            return False
        return True

    def _texto(self, texto: str) -> None:
        if texto != self.texto_cursor:
            self.texto_cursor = texto
            self.cursorMudou.emit(texto)

    def clique(self, pos, aditivo: bool = False, ctrl: bool | None = None) -> None:
        """`aditivo`: Ctrl ou Shift somam à seleção. `ctrl`: só o Ctrl desfaz o deslocamento do título no grip e
        pula cadeado, grips e linhas de construção (revisão J.16: o Shift não tem esses efeitos)."""
        ctrl = aditivo if ctrl is None else ctrl
        if self.comando is None and self._grip_pendente_vale():   # J.15n: segundo clique do grip
            ponto, _snap = self.resolver_ponto(pos)
            if self.auxiliar == "referencia":           # 19h38: F no grip, o clique é o ponto de referência
                self.auxiliar, self.referencia = None, ponto
                self.cursorMudou.emit("Grip: clique a posição final ou digite x;y (a partir da referência) ou a "
                                      "distância na direção do mouse. Esc cancela.")
                return
            self.concluir_grip_pendente(ponto)
            return
        if self.comando is None and self.pegar_grip(pos, restaurar=ctrl):
            return
        if self.comando is None and not ctrl and (cota := self.cadeado_em(pos)):
            self.cadeadoClicado.emit(cota)              # J.15g1: o clique no cadeado alterna paramétrica e comum
            return
        if self.comando is None and not ctrl and self.pegar_grip_corte(pos):
            return
        if self.comando is None and not ctrl and self.pegar_vertice(pos):
            return
        if self.comando is None and not ctrl and (linha := self.linha_em(pos)) is not None:
            self.elementoClicado.emit("", False)        # J.15n: a linha de construção escolhida mostra 3 grips
            self.linha_escolhida = linha
            self._mostrar_grip()
            return
        if self.comando is None:
            if self.linha_escolhida is not None:
                self.linha_escolhida = None
                self._mostrar_grip()
            # a seleção se resolve ao soltar: sem arrasto é o clique no elemento (ou no vazio, que limpa); com arrasto
            # é a caixa, mesmo começando em cima de uma laje (dentro do edifício tudo é laje)
            self._caixa = (QPointF(pos), aditivo, self.elemento_em(pos))
            return
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        self.ponto_escolhido(ponto)

    def ponto_escolhido(self, ponto: tuple[float, float]) -> None:
        """Ponto do comando ativo (clique com snap ou valor digitado)."""
        if self.auxiliar == "referencia":               # A ou F: o clique só marca a referência
            self.referencia, self.auxiliar = tuple(ponto), None
            self._atualizar_marcador()
            return
        if self.auxiliar == "medio":                    # M: dois cliques, o ponto do comando é o meio
            if not self.pontos_auxiliares:
                self.pontos_auxiliares = [tuple(ponto)]
                self.cursorMudou.emit("Ponto médio: clique o segundo ponto")
                return
            a = self.pontos_auxiliares[0]
            self.auxiliar, self.pontos_auxiliares = None, []
            ponto = ((a[0] + ponto[0]) / 2, (a[1] + ponto[1]) / 2)
        self.referencia = None                          # a referência vale para um ponto só
        if self.comando == "origem":                    # J.19c: o ponto conhecido; o comando termina aqui
            self.ativar_selecionar()
            self.origemEscolhida.emit(float(ponto[0]), float(ponto[1]))
            return
        self.pontoClicado.emit(*ponto)
        if self.comando == "apoio":
            encontro = self.encontro_em(ponto)
            if encontro is not None:
                self.encontroClicado.emit(encontro[0], encontro[1], encontro[2])
            return
        if self.comando == "corte":
            if self.base is None:
                self.base = ponto
            elif self.base2 is None:
                if math.dist(self.base, ponto) <= 1e-6:
                    self.base = None
                elif self.tipo_corte == "local":
                    a, self.base = self.base, None
                    tipo = self.tipo_corte
                    self.ativar_selecionar()            # 11/11/2026: comando concluído volta ao Selecionar
                    self.corteDesenhado.emit(a, ponto, tipo, 0.0)
                    return
                else:
                    self.base2 = ponto          # o terceiro ponto dá a profundidade e o lado da vista
            else:
                a, b = self.base, self.base2
                comp = math.dist(a, b)
                n = (-(b[1] - a[1]) / comp, (b[0] - a[0]) / comp)
                h = (ponto[0] - a[0]) * n[0] + (ponto[1] - a[1]) * n[1]
                if abs(h) > 1e-6:               # ponto sobre a linha: continua esperando a profundidade
                    self.base = self.base2 = None
                    if h < 0:                   # vista para o outro lado: inverte o sentido para a vista à esquerda
                        a, b, h = b, a, -h
                    tipo = self.tipo_corte
                    self.ativar_selecionar()            # 11/11/2026: comando concluído volta ao Selecionar
                    self.corteDesenhado.emit(a, b, tipo, h)
                    return
        elif self.comando == "pilar":
            self.elementoLancado.emit("Pilar", [ponto])
        elif self.comando in ("bordo", "abertura") and self.forma_lancamento() != "Poligonal":
            if self.base is None:                       # 10/11/2026: primeiro canto ou centro
                self.pontos_viga, self.base = [ponto], ponto
            else:
                forma = self._forma_ate(ponto)
                if forma is None:
                    return True                         # sem área: espera outro ponto
                pontos = list(forma.pontos) + ([forma.pontos[0]] if self.comando == "bordo" else [])
                self.pontos_viga, self.base = [], None
                self.elementoLancado.emit({"bordo": "Bordo", "abertura": "Abertura"}[self.comando], pontos)
                self.ativar_selecionar()                # 11/11/2026: concluído, volta ao Selecionar
                return
        elif self.comando in ("viga", "bordo", "abertura"):        # PLA-39: cada clique é um vértice; Enter ou direito conclui
            if not self.pontos_viga or math.dist(self.pontos_viga[-1], ponto) > 1e-6:
                self.pontos_viga.append(ponto)
            self.base = self.pontos_viga[-1]
        elif self.comando == "laje":                    # J.2e (PLA-27): vazio, confirmação, título
            if self.fase_laje == "vazio":
                vazio = None if self.pontos_viga else next(
                    (c for c in self.vazios if pg_ponto_no_poligono(ponto, c) == pg_DENTRO), None)
                # só dentro escolhe o vazio: o clique na borda (eixo da viga, snap no vértice) começa o contorno
                if vazio is not None:
                    self.vazio_escolhido = vazio
                elif self.vazio_escolhido is None:      # J.3: fora de vazio, o contorno é desenhado por cliques
                    if not self.pontos_viga or math.dist(self.pontos_viga[-1], ponto) > 1e-6:
                        self.pontos_viga.append(ponto)
                    self.base = self.pontos_viga[-1]
            elif self.vazio_escolhido is not None and pg_ponto_no_poligono(ponto, self.vazio_escolhido) == pg_DENTRO:
                contorno = self.vazio_escolhido
                self.lajeLancada.emit(contorno, ponto)
                if not any(tuple(v) == tuple(contorno) for v in self.vazios):   # virou laje: volta ao Selecionar
                    self.ativar_selecionar()            # 11/11/2026 (antes seguia para o próximo vazio)
                    return
                # recusada (sem h, por exemplo): continua no título, com o mesmo vazio
        elif self.comando == "mover":                   # J.2d: ponto base e destino (flutuante: só o destino)
            if self.base is None:
                self.base = self.base_moveis = ponto
            else:
                a = self.base
                self.ativar_selecionar()
                self.moverPedido.emit(a, ponto)
                return
        elif self.comando == "estender":                # 10/11/2026: ponto base e destino, como o Mover
            if self.base is None:
                self.base = self.base_moveis = ponto
            else:
                a, caixa = self.base, self.caixa_cruzamento
                self.caixa_cruzamento = None            # repetir pede outra caixa (os vértices já saíram dela)
                self.ativar_selecionar()
                self.estenderPedido.emit(a, ponto, caixa)
                return
        elif self.comando == "linha":                   # linhas de construção encadeadas
            if self.base is not None and math.dist(self.base, ponto) > 1e-9:
                self.linhas_temporarias.append((tuple(self.base), tuple(ponto)))
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            if self.base is None:
                self.cliques_forma = []                 # 10/11/2026: a cadeia guarda o início para o C fechar
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
        elif self.comando == "cota_continua" and self.cadeia_cota is not None:
            # 11/11/2026: cada clique é a ponta da próxima cota, na mesma linha da anterior
            anterior, posicao, orientacao = self.cadeia_cota
            ponto = tuple(ponto)
            g = self.geometria_da_cota("Cota linear", [anterior, ponto, posicao], orientacao)
            if g is None:
                self.cursorMudou.emit("A cota contínua precisa de um ponto que avance na direção da cota")
            else:                                        # só avança se a cota foi criada (revisor J.12)
                antes = len(self._desenhos_do_pavimento())
                self.desenhoPedido.emit("Cota linear", orientacao, [anterior, ponto, posicao])
                if len(self._desenhos_do_pavimento()) > antes:
                    self.cadeia_cota = (ponto, posicao, orientacao)
                    self.base = ponto
        elif self.comando in COMANDOS_ANOTACAO:         # J.3h: texto e símbolos gravados
            tipo, estilo, cliques = COMANDOS_ANOTACAO[self.comando]
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
            if self.comando == "cota_continua" and len(self.cliques_forma) >= cliques:
                pontos, self.cliques_forma = list(self.cliques_forma), []
                from estructo.desenho.cotas import orientacao_linear
                orientacao = orientacao_linear(*pontos)
                if self.geometria_da_cota("Cota linear", pontos, orientacao) is None:
                    self.cursorMudou.emit("A cota precisa de dois pontos diferentes na direção medida")
                    self.base = None
                else:
                    antes = len(self._desenhos_do_pavimento())
                    self.cadeia_cota_id = ""            # primeiro elo: cadeia nova
                    self.desenhoPedido.emit("Cota linear", orientacao, pontos)
                    if len(self._desenhos_do_pavimento()) > antes:
                        self.cadeia_cota = (pontos[1], pontos[2], orientacao)
                        self.base = pontos[1]
                    else:
                        self.base = None
            elif len(self.cliques_forma) >= cliques:
                pontos, self.cliques_forma, self.base = list(self.cliques_forma), [], None
                if cliques == 2 and math.dist(*pontos) <= 1e-9:
                    self.cursorMudou.emit("São precisos dois pontos diferentes")
                else:
                    self.desenhoPedido.emit(tipo, estilo, pontos)   # criado, a janela volta ao Selecionar
        elif self.comando == "polilinha":               # J.3g: como a Linha; clicar no primeiro vértice fecha
            if self.base is not None and math.dist(self.base, ponto) > 1e-9:
                self.linhas_temporarias.append((tuple(self.base), tuple(ponto)))
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            if self.cliques_forma and len(self.cliques_forma) > 2 and math.dist(self.cliques_forma[0], ponto) < 1e-9:
                self.cliques_forma, self.base = [], None   # fechou: a próxima polilinha começa no próximo clique
            else:
                self.cliques_forma.append(tuple(ponto))
                self.base = tuple(ponto)
        elif self.comando in fm.CLIQUES:                # J.3g: retângulo, polígono, círculo, arco, elipse
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
            if len(self.cliques_forma) >= fm.CLIQUES[self.comando]:
                forma = fm.forma_dos_cliques(self.comando, self.cliques_forma, self.lados_poligono)
                self.cliques_forma, self.base = [], None
                if forma is not None:
                    self.adicionar_forma_temporaria(forma)
                    self.ativar_selecionar()            # 11/11/2026: concluído, volta ao Selecionar
                    return
                else:                                   # revisor m2: forma sem tamanho (ou arco alinhado)
                    self.cursorMudou.emit("Forma sem tamanho (ou pontos alinhados no arco): não foi desenhada")
            elif self.comando in ("circulo", "poligono"):
                self.base = self.cliques_forma[0]       # a distância digitada é o raio, a partir do centro
        elif self.comando == "espelhar":                # eixo de simetria por dois pontos
            if self.base is None:
                self.base = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                a = self.base
                self.ativar_selecionar()
                self.espelharPedido.emit(a, tuple(ponto))
                return
        elif self.comando == "rodar":                   # J.4: centro, direção de referência e direção final
            if self.base is None:
                self.base = tuple(ponto)
            elif self.base2 is None:
                if math.dist(self.base, ponto) > 1e-9:
                    self.base2 = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                angulo = self.angulo_do_rodar(self.base, self.base2, tuple(ponto))
                centro = self.base
                self.ativar_selecionar()
                self.rodarPedido.emit(centro, angulo)
                return
        elif self.comando == "escalar":                 # J.13: ponto base, comprimento de referência e o novo
            if self.base is None:
                self.base = tuple(ponto)
            elif self.base2 is None:
                if math.dist(self.base, ponto) > 1e-9:
                    self.base2 = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                self._concluir_escalar(math.dist(self.base, ponto) / math.dist(self.base, self.base2))
                return
        elif self.comando == "copiar":                  # PLA-41: só o ponto base
            self.ativar_selecionar()
            self.copiaBase.emit(ponto)
            return
        elif self.comando == "colar":                   # PLA-41: onde fica o ponto base da cópia
            self.ativar_selecionar()
            self.colarPedido.emit(ponto)
            return
        elif self.comando == "medir":
            if self.base is None:
                self.base = ponto
                self.medida = None
            else:
                medida = math.dist(self.base, ponto)
                self.ativar_selecionar()                # 11/11/2026: concluído, volta ao Selecionar
                self.medida = medida                    # a medida fica na barra de estado
                self.medidaFeita.emit(medida)
                self._atualizar_marcador()
                return
        self._atualizar_marcador()

    def digitar(self, texto: str) -> bool:
        """Entrada digitada (comprimentos na unidade da tela, ângulo em graus). Devolve se virou ponto."""
        grip = self._grip_pendente if self.comando is None and self._grip_pendente_vale() else None
        if (grip is not None and grip[1] == 2 and self._texto_do_grip(grip[0]) is not None
                and texto.strip().lower().endswith("x")):
            texto = texto.strip()[:-1]                  # J.15m: "2x" só no grip de escala do texto = multiplicador 2
        entrada = sn.ler_entrada(texto)
        self.entrada.clear()
        self.canvas.setFocus()
        if entrada is not None and grip is not None:
            return self._digitar_no_grip(entrada)
        if entrada is None or self.comando is None:
            return False
        unidade = un.unidade_de_apresentacao("coordenada")       # 10/11/2026: cm por padrão
        tipo, valor = entrada
        m = lambda v: un.para_interna(v, "coordenada", unidade)   # noqa: E731
        if self.comando == "escalar" and self.base is not None and tipo == "distancia":
            # J.13: depois do ponto base, o número é o fator; depois da referência, o novo comprimento (na unidade da
            # tela), e o fator é novo / referência (como o Scale › Reference dos CADs)
            fator = valor if self.base2 is None else m(valor) / math.dist(self.base, self.base2)
            from estructo.modelo.comandos import FATOR_ESCALA_MINIMO
            if fator >= FATOR_ESCALA_MINIMO and abs(fator - 1.0) > 1e-12:
                self._concluir_escalar(fator)
                return True
            self.cursorMudou.emit("Escalar: o fator deve ser positivo (pelo menos 0,001) e diferente de 1")
            return False
        if tipo == "distancia":
            entrada = (tipo, m(valor))
        elif tipo in ("relativo", "absoluto", "coordenada"):
            entrada = (tipo, (m(valor[0]), m(valor[1])))
        else:
            entrada = (tipo, (m(valor[0]), valor[1]))
        if (self.comando == "elipse" and len(self.cliques_forma) == 2 and tipo == "distancia"
                and self.referencia is None and entrada[1] > 0):
            # J.3g (revisor m1): na elipse, a distância digitada depois do eixo é o outro semi-eixo
            (cx, cy), (ex, ey) = self.cliques_forma
            a = math.hypot(ex - cx, ey - cy)
            ponto = (cx - (ey - cy) / a * entrada[1], cy + (ex - cx) / a * entrada[1])
            self.ponto_cursor, self.ultimo_snap = ponto, None
            self.ponto_escolhido(ponto)
            return True
        try:
            base = self.ponto_de_referencia()
            ponto = sn.ponto_digitado(self._entrada_no_modelo(entrada, base), base, self.ponto_cursor)
        except ValueError:
            return False
        self.ponto_cursor, self.ultimo_snap = ponto, None
        self.ponto_escolhido(ponto)
        return True

    def ponto_do_texto(self, texto: str):
        """Ponto (m) de uma coordenada digitada (x;y, @dx;dy, #x;y, r<ângulo) com a referência atual; distância e texto
        incompleto → None. É o mesmo cálculo do Enter (`digitar`)."""
        entrada = sn.ler_entrada(texto)
        if entrada is None or entrada[0] == "distancia":
            return None
        unidade = un.unidade_de_apresentacao("coordenada")
        m = lambda v: un.para_interna(v, "coordenada", unidade)   # noqa: E731
        tipo, valor = entrada
        entrada = (tipo, (m(valor[0]), m(valor[1]) if tipo != "polar" else valor[1]))
        try:
            base = self.ponto_de_referencia()
            return sn.ponto_digitado(self._entrada_no_modelo(entrada, base), base, self.ponto_cursor)
        except ValueError:
            return None

    def _previa_digitada(self, texto: str) -> None:
        """Pedido de 11/11/2026 18h36: no lançamento (pilar, viga, laje...) e nos comandos de ponto, enquanto a
        coordenada digitada se lê, o elemento solto no mouse (a prévia) vai para ela; o Enter confirma. Texto apagado
        ou incompleto: a prévia volta ao cursor no próximo movimento do mouse."""
        ponto = self.ponto_do_texto(texto) if self.comando is not None and texto else None
        self._ponto_digitado = ponto
        if ponto is not None:
            self.ponto_cursor, self.ultimo_snap = ponto, None
            self._atualizar_marcador()

    def _digitar_no_grip(self, entrada) -> bool:
        """J.15m/J.15n: com um grip escolhido no clique-clique, o número no grip de escala do texto é o multiplicador;
        o resto é o ponto (x;y relativo ao grip, #x;y absoluto, @dx;dy, distância na direção do cursor)."""
        ident, k, vertices = self._grip_pendente
        tipo, valor = entrada
        if self._texto_do_grip(ident) is not None and k == 2 and tipo == "distancia":
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
            self.textoMultiplicado.emit(ident, float(valor))
            return True
        unidade = un.unidade_de_apresentacao("coordenada")
        m = lambda v: un.para_interna(v, "coordenada", unidade)   # noqa: E731
        if tipo == "distancia":
            entrada = (tipo, m(valor))
        elif tipo in ("relativo", "absoluto", "coordenada"):
            entrada = (tipo, (m(valor[0]), m(valor[1])))
        else:
            entrada = (tipo, (m(valor[0]), valor[1]))
        try:
            base = tuple(self.referencia) if self.referencia is not None else tuple(vertices[k])
            ponto = sn.ponto_digitado(self._entrada_no_modelo(entrada, base), base, self.ponto_cursor)
        except ValueError:
            return False
        self.concluir_grip_pendente(ponto)
        return True

    def definir_tipo_corte(self, tipo: str) -> None:
        """Tipo dos próximos cortes; escolher no menu já liga o comando."""
        self.tipo_corte = tipo
        self.acoes_corte[tipo].setChecked(True)
        if not self.botao_corte.isChecked():
            self.botao_corte.setChecked(True)

    def _definir_corte(self, ligado: bool) -> None:
        if ligado and self.botao_medir.isChecked():
            self.botao_medir.blockSignals(True)
            self.botao_medir.setChecked(False)
            self.botao_medir.blockSignals(False)
        self.comando = "corte" if ligado else (None if self.comando == "corte" else self.comando)
        self.base = self.base2 = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()

    def _definir_medir(self, ligado: bool) -> None:
        if ligado and self.botao_corte.isChecked():
            self.botao_corte.blockSignals(True)
            self.botao_corte.setChecked(False)
            self.botao_corte.blockSignals(False)
        self.comando = "medir" if ligado else (None if self.comando == "medir" else self.comando)
        self.base = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()

    def cancelar(self, limpar_selecao: bool = True) -> None:
        """Esc: larga o ponto base; com nada pendente, sai do comando e volta ao Selecionar; já no Selecionar,
        limpa a seleção (como no Revit). Trocar de pavimento cancela sem limpar a seleção."""
        self._ponto_digitado = None                     # revisão J.16: a prévia volta ao cursor
        self._arrastando_selecao = False
        if self._grip_pendente is not None:            # J.15n: Esc larga o grip escolhido
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
            self._mostrar_grip()
        elif self.linha_escolhida is not None and self.comando is None:
            self.linha_escolhida = None
            self._mostrar_grip()
        elif self._caixa is not None:
            self._caixa = None
            self.caixa_selecao.setVisible(False)
        elif self.auxiliar is not None or self.referencia is not None:   # Esc larga M, A ou F primeiro
            self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        elif self.comando == "mover" and self.mover_flutuante:
            self.ativar_selecionar()                    # 11/11/2026: a seleção volta ao lugar e o Mover acaba
        elif self.comando == "laje" and self.pontos_viga:
            self.pontos_viga, self.base = [], None      # J.3: larga o contorno desenhado
        elif self.comando == "laje" and (self.vazio_escolhido is not None or self.fase_laje != "vazio"):
            if self.fase_laje == "titulo":
                self.fase_laje = "vazio"                # volta a escolher; o vazio continua marcado
            else:
                self.vazio_escolhido = None
        elif self.base is not None:
            self.base = self.base2 = None
            self.pontos_viga = []
            self.cliques_forma = []
            if self.comando in ("mover", "estender"):
                self.base_moveis = None                 # a prévia espera o novo ponto base
        elif self.comando is not None:
            self.ativar_selecionar()
        elif self.selecao and limpar_selecao:
            self.elementoClicado.emit("", False)
        if self.comando is None and limpar_selecao:
            self.escNoSelecionar.emit()                 # a janela encerra o que espera seleção (viga entre pilares)
        self._atualizar_marcador()

    def ativar_selecionar(self) -> None:
        """Botão Selecionar (e Esc): sai do comando ativo."""
        self.largar_grip_pendente()
        self._ponto_digitado = None                     # revisão J.16: a coordenada digitada não sobra
        if self.entrada.text():
            self.entrada.clear()
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        self.mover_flutuante = False
        self.cadeia_cota = None
        if self.comando not in (None,) + COMANDOS_DESENHO:   # outro comando terminou: as linhas de construção somem
            self.limpar_linhas_temporarias()
        self.cliques_forma = []
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.setChecked(False)
        lancando = self.lancamento is not None
        self.acao_forma.setVisible(False)
        self.comando = None
        self.lancamento = None
        self.pontos_viga = []
        self.moveis, self.base_moveis = [], None
        self.vazio_escolhido, self.fase_laje = None, "vazio"
        self.base = self.base2 = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        if lancando:
            self.lancamentoEncerrado.emit()

    # --- lançamento de pilares e vigas (J.2, PLA-39, PLA-46) -----------------------------------------
    def iniciar_lancamento(self, tipo: str) -> None:
        """Pilar: cada clique lança um pilar no ponto. Viga: cada clique é um vértice do eixo; Enter ou o botão
        direito concluem (dois pontos, viga reta; mais, uma viga contínua poligonal); U desfaz o último vértice.
        As opções (seção, ângulo, inserção, alinhamento, captura) vêm de `fonte_lancamento`."""
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.blockSignals(True)
                botao.setChecked(False)
                botao.blockSignals(False)
        self.comando = {"Pilar": "pilar", "Viga": "viga", "Laje": "laje", "Bordo": "bordo", "Abertura": "abertura"}[tipo]
        self.lancamento = {"tipo": tipo}
        self.pontos_viga = []
        com_forma = self.comando in self.formas_por_comando
        if com_forma:
            self.combo_forma.blockSignals(True)
            self.combo_forma.setCurrentIndex(self.combo_forma.findData(self.formas_por_comando[self.comando]))
            self.combo_forma.blockSignals(False)
        self.acao_forma.setVisible(com_forma)
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        self.vazio_escolhido, self.fase_laje = None, "vazio"
        self.base = self.base2 = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        self.canvas.setFocus()

    # --- mover, copiar e colar (J.2d, PLA-16, PLA-41) -----------------------------------------------
    def _ids_do_mover(self) -> set:
        """Revisão J.16: a prévia do Mover mostra o que o domínio leva (eixos do grupo). Os elos da cadeia
        acrescentados só andam na linha e ficam fora da prévia."""
        if self.edificio is None:
            return set(self.selecao)
        from estructo.modelo.comandos import grupo_de_mover
        todos, so_linha = grupo_de_mover(self.edificio, list(self.selecao))
        return {i for i in todos if i in self.selecao or i not in so_linha}

    def _contornos_da_selecao(self, ids=None) -> list:
        ids = self.selecao if ids is None else ids
        contornos = [c for f in self.figuras if f.camada == "ativo" and f.elemento_id in ids for c in f.contornos]
        for ident, itens in getattr(self, "itens_desenho", {}).items():   # J.3h: a caixa do texto ou do símbolo
            if ident in ids and itens:
                r = itens[0].sceneBoundingRect()
                for filho in itens[1:]:
                    r = r.united(filho.sceneBoundingRect())
                contornos.append([(r.left(), r.top()), (r.right(), r.top()), (r.right(), r.bottom()),
                                  (r.left(), r.bottom())])
        return contornos

    def _iniciar_comando_de_ponto(self, comando: str) -> None:
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None   # revisor m1 (J.3d)
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.blockSignals(True)
                botao.setChecked(False)
                botao.blockSignals(False)
        self.comando = comando
        self.base = self.base2 = None
        self.cliques_forma = []
        self.cadeia_cota = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        self.canvas.setFocus()

    def iniciar_apoios(self) -> None:
        """J.2c: os encontros de vigas sem pilar ficam marcados (círculo); o clique perto de um pede a escolha de qual
        viga apoia em qual."""
        self._iniciar_comando_de_ponto("apoio")

    def encontros(self) -> list:
        """Encontros de vigas sem pilar do pavimento ativo, guardados até o próximo redesenho (a prévia do comando
        Apoios roda a cada movimento do cursor)."""
        if getattr(self, "_encontros_guardados", None) is None:
            pilares = [f for f in self.figuras if f.camada == "ativo" and f.tipo == "Pilar"]
            self._encontros_guardados = pl.encontros_de_vigas(self.figuras, pilares)
        return self._encontros_guardados

    def encontro_em(self, ponto, raio_px: float = 12.0):
        """O encontro de vigas (sem pilar) mais perto do ponto do modelo, até `raio_px` pixels; None se nenhum."""
        raio = raio_px / max(self._escala, 1e-9)
        perto = [(math.dist(e[0], ponto), e) for e in self.encontros()]
        perto = [x for x in perto if x[0] <= raio]
        return min(perto, key=lambda x: x[0])[1] if perto else None

    # --- Desenhos gravados: texto, nível, inclinação e nota (J.3h) ----------------------------------
    def _mm_vista(self, v: float) -> float:
        return pl.altura_no_modelo(v, self.escala_vista)

    def geometria_da_cota(self, tipo: str, pontos, orientacao: str = "", exibido: str = ""):
        """Geometria da cota no estilo do projeto e na escala da vista (texto e símbolos em mm de papel). `exibido`: o
        texto próprio da cota ("<>" = a medida), para saber se ele cabe entre as linhas de chamada (J.15g4)."""
        from estructo.desenho import cotas as ct
        return ct.geometria(tipo, pontos, ct.ParametrosCota.do_estilo(self.estilo_projeto), self._mm_vista, orientacao,
                            exibido)

    def mapa_de_ancoras(self) -> dict:
        """Vértices de pilar e viga do pavimento ativo para amarrar e resolver as cotas paramétricas."""
        from estructo.desenho import cotas as ct
        pav = self._pavimento_ativo_obj()
        if pav is None:
            return {}
        return ct.mapa_de_ancoras(self.edificio, pav, getattr(self, "figuras", None))

    def _pavimento_ativo_obj(self):
        if self.edificio is None or not self.pavimento_ativo:
            return None
        return next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)

    def _caminho_da_cota(self, g) -> tuple[QPainterPath, QPainterPath]:
        est = self.estilo_projeto
        return caminho_da_cota(g, est.cota_simbolo, self._mm_vista(est.cota_simbolo_mm))

    def _desenhar_cota(self, d, mapa, raiz, itens, fonte) -> None:
        from estructo.desenho import cotas as ct
        est = self.estilo_projeto
        pontos, perdida = ct.pontos_da_cota(d, mapa)
        g = self.geometria_da_cota(d.tipo, pontos, d.orientacao, d.texto or "")
        if g is None:                                   # revisor J.12: a cota nunca some; sem medida, fica perdida
            perdida = True
            g = self.geometria_da_cota(d.tipo, pontos, "", d.texto or "")
        if g is None:
            g = ct.GeometriaCota(0.0, "?", tuple(pontos[-1]), 0.0,
                                 [(tuple(a), tuple(b)) for a, b in zip(pontos, pontos[1:])])
        vermelho = CORES.vermelho if not self.modo_plotagem else self.cor_parte("Cota", "linha")
        cor = QColor(vermelho if perdida else (est.cota_cor or self.cor_parte("Cota", "linha")))     # J.14b
        cor_texto = QColor(vermelho if perdida else (est.cota_cor_texto or self.cor_parte("Cota", "texto")))
        tracos, cheios = self._caminho_da_cota(g)
        raiz.setPath(tracos)
        raiz.setData(6, cor.name())                     # a seleção devolve as linhas a esta cor
        caneta = QPen(cor, 1.0, Qt.PenStyle.DashLine if perdida else Qt.PenStyle.SolidLine)
        caneta.setCosmetic(True)
        raiz.setPen(caneta)
        if not cheios.isEmpty():
            preenchido = QGraphicsPathItem(cheios, raiz)
            preenchido.setPen(Qt.PenStyle.NoPen)
            preenchido.setBrush(cor)
            preenchido.setData(5, "cheio")
            itens.append(preenchido)
        conteudo = g.texto if not d.texto else d.texto.replace("<>", g.texto)
        if perdida and not conteudo.endswith("?"):      # além da cor: tracejada e com "?" (revisor J.12)
            conteudo += " ?"
        familia, negrito_da_fonte = fonte_na_tela(est.cota_fonte)
        fonte.setFamily(familia)
        fonte.setBold(bool(est.cota_negrito) or negrito_da_fonte)
        fonte.setItalic(bool(est.cota_italico))
        linhas = conteudo.split("\n")
        altura = self._mm_vista(est.cota_texto_mm)
        for k, linha in enumerate(reversed(linhas)):     # de baixo para cima: a última linha encosta na cota
            t = QGraphicsSimpleTextItem(linha, raiz)
            t.setFont(fonte)
            t.setBrush(cor_texto)
            bw, bh = t.boundingRect().width(), t.boundingRect().height()
            t.setTransform(QTransform().rotate(-g.angulo_texto).translate(-bw / 2, -bh))
            fator = self._anotacao(t, est.cota_texto_mm, t.font())
            na = math.radians(g.angulo_texto + 90.0)
            dy = k * altura * 1.6
            t.setPos(g.ponto_texto[0] + math.cos(na) * dy, g.ponto_texto[1] + math.sin(na) * dy)
            t.setData(5, "texto_cota")
            t.setData(7, cor_texto.name())                # cor do texto do estilo fora da seleção
            itens.append(t)
            if k == 0 and not self.modo_plotagem:         # J.15g1: cadeado à direita da linha de baixo do texto
                self._desenhar_cadeado(d, g, bw * fator / 2, raiz, itens, cor_texto)
        raiz.setData(5, "cota_perdida" if perdida else "cota")

    def _desenhar_cadeado(self, d, g, meia_largura: float, raiz, itens, cor) -> None:
        """J.15g1 (pedido de 11/11/2026 01h56): cadeado fechado (paramétrica) ou aberto (comum) ao lado do texto da
        cota, na direção do texto; só no modelador e na verificação (não vai para a fôrma). O clique nele alterna."""
        from estructo.desenho import cotas as ct
        corpo, alca = ct.cadeado(ct.cota_parametrica(d))
        a = math.radians(g.angulo_texto)
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        avanco = meia_largura + self._mm_vista(ct.CADEADO_MM["folga"])
        if getattr(g, "texto_fora", False):               # J.15g4: texto fora, à esquerda: o cadeado vai além dele
            avanco = -(avanco + self._mm_vista(ct.CADEADO_MM["largura"]))
        o = (g.ponto_texto[0] + u[0] * avanco, g.ponto_texto[1] + u[1] * avanco)

        m = self._mm_vista(1.0)                         # 1 mm de papel no modelo

        def p(q):
            x, y = q[0] * m, q[1] * m
            return QPointF(o[0] + u[0] * x + n[0] * y, o[1] + u[1] * x + n[1] * y)

        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([p(q) for q in corpo]))
        caminho.closeSubpath()
        for linha in alca:
            caminho.moveTo(p(linha[0]))
            for q in linha[1:]:
                caminho.lineTo(p(q))
        item = QGraphicsPathItem(caminho, raiz)
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setData(5, "cadeado")
        item.setData(2, d.id)
        item.setToolTip("Cota paramétrica (cadeado fechado): clique para soltar" if ct.cota_parametrica(d)
                        else "Cota comum (cadeado aberto): clique para amarrar aos vértices")
        itens.append(item)

    def cadeado_em(self, pos) -> str:
        """J.15g1: ID da cota cujo cadeado está sob o pixel (com 3 px de folga; o mais perto, se houver mais de um),
        senão ""."""
        cena = self.canvas.mapToScene(QPoint(round(pos.x()), round(pos.y())))
        folga = 3.0 / max(self.canvas.transform().m11(), 1e-12)
        melhor, dmin = "", None
        for item in self.cena.items():
            if item.data(5) == "cadeado" and item.isVisible():
                # o retângulo do caminho (o sceneBoundingRect soma a caneta cosmética de 1 em unidades do modelo)
                caixa = item.mapRectToScene(item.path().boundingRect())
                if caixa.adjusted(-folga, -folga, folga, folga).contains(cena):
                    d = math.dist((caixa.center().x(), caixa.center().y()), (cena.x(), cena.y()))
                    if dmin is None or d < dmin:
                        melhor, dmin = item.data(2), d
        return melhor

    def _desenhos_do_pavimento(self) -> list:
        if self.edificio is None or not self.pavimento_ativo:
            return []
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return list(getattr(pav, "desenhos", ())) if pav is not None else []

    @staticmethod
    def texto_inclinacao(valor: float) -> str:
        """ "i = 8,33%": até duas casas, sem zeros à direita."""
        texto = un.formatar_numero(valor, 2)
        if "," in texto:
            texto = texto.rstrip("0").rstrip(",")
        return f"i = {texto}%"

    def desnivel_no_ponto(self, ponto) -> float:
        """Desnível do topo do elemento sob o ponto, em relação à cota da planta (pedido de 11/11/2026 09h17: o nível
        em planta acompanha o DFS da viga e o rebaixo da laje). A viga vale sobre a laje, como no desenho; fora de
        viga e laje, 0."""
        p = (float(ponto[0]), float(ponto[1]))
        for tipo in ("Viga", "Laje"):
            for f in self.figuras:
                if (f.tipo == tipo and f.camada == "ativo"
                        and any(len(c) >= 3 and pg_ponto_no_poligono(p, c) != pg_FORA for c in f.contornos)):
                    return f.desnivel or 0.0
        return 0.0

    def ponto_do_texto_do_nivel(self, d) -> tuple[float, float]:
        """Grip do texto do nível em planta: o começo do traço sob o texto (o segundo ponto) ou, sem chamada, o
        começo do texto junto do símbolo."""
        if len(d.pontos) >= 2:
            return tuple(d.pontos[1])
        x, y = d.pontos[0]
        sm = SIMBOLO_NIVEL_PLANTA_MM
        return (x + pl.altura_no_modelo(sm["raio"] + sm["folga"], self.escala_vista), y)

    def texto_do_nivel(self, d) -> str:
        """O texto do nível: o digitado ou, vazio, a cota da planta (planta: "+3,00"; vista: "N: +3,00m")."""
        if d.texto:
            return d.texto
        inst = self.edificio.instancias_de(self.pavimento_ativo) if self.edificio else []
        cota = inst[0].cota if inst else 0.0
        if d.estilo == "vista":
            return self._texto_nivel_corte(cota)
        cota += self.desnivel_no_ponto(d.pontos[0]) if d.pontos else 0.0
        return f"{'+' if cota >= -5e-4 else ''}{self._formatar(cota)}".replace("+-", "-")

    def _desenhar_desenhos(self) -> None:
        self.itens_desenho: dict[str, list] = {}
        self.pontos_auto_furo: dict[str, tuple[float, float]] = {}   # ponto automático do texto de cada furo (m)
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731 (mm de papel)
        cor_layer = QColor(self.cores["titulo"])
        desenhos = self._expandir_detalhes(self._desenhos_do_pavimento(), cor_layer)
        from estructo.desenho.cotas import TIPOS_COTA
        mapa = self.mapa_de_ancoras() if any(getattr(d, "ancoras", None) for d in desenhos) else {}
        for d in desenhos:
            if not d.pontos:
                continue
            dono = getattr(d, "_dono", d.id)                         # J.20: parte de um detalhe típico
            familia, negrito_da_fonte = fonte_na_tela(getattr(d, "fonte", FONTE_PADRAO))   # 20h19: SHX → TrueType
            fonte = QFont(familia)                                   # estilo Standard (pedido de 23h08)
            fonte.setStyleHint(QFont.StyleHint.SansSerif)
            fonte.setPointSizeF(10.0)
            fonte.setBold(bool(getattr(d, "negrito", False)) or negrito_da_fonte)   # pedido de 10/11/2026 04h59
            fonte.setItalic(bool(getattr(d, "italico", False)))
            raiz = QGraphicsPathItem()
            raiz.setData(4, dono)                                    # o clique escolhe o desenho (_ident_do_item)
            raiz.setData(1, "desenho")
            cor = QColor(d.cor) if getattr(d, "cor", "") else cor_layer   # pedido de 11/11/2026 09h20
            if getattr(d, "cor", ""):
                raiz.setData(6, d.cor)                               # a seleção volta para esta cor
            raiz.setZValue(Z_ROTULO)
            caneta = QPen(cor, 1.0)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            itens = [raiz]

            def texto_simples(conteudo, ponto, altura, angulo_graus=0.0, ancora="baixo-esquerda"):
                t = QGraphicsSimpleTextItem(conteudo, raiz)
                t.setFont(fonte)
                t.setBrush(cor)
                bw, bh = t.boundingRect().width(), t.boundingRect().height()
                dx = {"baixo-esquerda": 0.0, "centro-baixo": -bw / 2, "centro-cima": -bw / 2, "meio-esquerda": 0.0,
                      "cima-esquerda": 0.0, "centro": -bw / 2, "meio-direita": -bw, "baixo-direita": -bw}
                dy = {"baixo-esquerda": -bh, "centro-baixo": -bh, "centro-cima": 0.0, "meio-esquerda": -bh / 2,
                      "cima-esquerda": 0.0, "centro": -bh / 2, "meio-direita": -bh / 2, "baixo-direita": -bh}
                t.setTransform(QTransform().rotate(-angulo_graus).translate(dx[ancora], dy[ancora]))
                self._anotacao(t, altura, t.font())
                t.setPos(*ponto)
                itens.append(t)
                return t

            if d.tipo in TIPOS_COTA:                    # 11/11/2026: cotas (paramétricas resolvidas no modelo)
                self._desenhar_cota(d, mapa, raiz, itens, fonte)
                self.cena.addItem(raiz)
                self.itens_desenho.setdefault(dono, []).extend(itens)
                continue
            x, y = d.pontos[0]
            caminho = QPainterPath()
            if d.tipo == "Texto":
                texto_simples(d.texto, (x, y), d.altura_texto, math.degrees(d.angulo))
            elif d.tipo == "Nível" and d.estilo == "vista":
                # como o símbolo de nível dos cortes (bloco DXF do Eng. Rodrigo): triângulo com a ponta no nível,
                # haste, linha de chamada e o texto em cima
                sm = SIMBOLO_NIVEL_MM
                topo = y + mm(sm["triangulo"])
                chamada = topo + mm(sm["haste"])
                caminho.moveTo(x, y)
                caminho.lineTo(x + mm(sm["triangulo"] / 2), topo)
                caminho.lineTo(x - mm(sm["triangulo"] / 2), topo)
                caminho.closeSubpath()
                caminho.moveTo(x, topo)
                caminho.lineTo(x, chamada)
                caminho.lineTo(x + mm(sm["chamada"]), chamada)
                texto_simples(self.texto_do_nivel(d), (x, chamada + mm(sm["folga_texto"])), sm["texto"])
            elif d.tipo == "Nível":
                # nível em planta: círculo com dois quadrantes cheios e o texto à direita
                r = mm(SIMBOLO_NIVEL_PLANTA_MM["raio"])
                caminho.addEllipse(QPointF(x, y), r, r)
                caminho.moveTo(x - r, y)
                caminho.lineTo(x + r, y)
                caminho.moveTo(x, y - r)
                caminho.lineTo(x, y + r)
                cheio = QPainterPath()
                for a0 in (0.0, 180.0):
                    cheio.moveTo(x, y)
                    cheio.arcTo(QRectF(x - r, y - r, 2 * r, 2 * r), a0, 90.0)
                    cheio.closeSubpath()
                quadrantes = QGraphicsPathItem(cheio, raiz)
                quadrantes.setPen(Qt.PenStyle.NoPen)
                quadrantes.setBrush(cor)
                quadrantes.setData(5, "cheio")
                itens.append(quadrantes)
                if len(d.pontos) >= 2 and math.dist(d.pontos[0], d.pontos[1]) > r:
                    # pedido de 11/11/2026 09h16: o texto arrastado pelo grip puxa uma linha de chamada do símbolo
                    # até o começo de um traço horizontal sob o texto
                    bx, by = d.pontos[1]
                    lado = 1.0 if bx >= x else -1.0
                    folga = mm(SIMBOLO_NIVEL_PLANTA_MM["folga"])
                    t = texto_simples(self.texto_do_nivel(d), (bx + lado * folga, by + folga / 2),
                                      SIMBOLO_NIVEL_PLANTA_MM["texto"],
                                      ancora="baixo-esquerda" if lado > 0 else "baixo-direita")
                    largura = t.mapRectToParent(t.boundingRect()).width()
                    dist = math.hypot(bx - x, by - y)
                    caminho.moveTo(x + (bx - x) / dist * r, y + (by - y) / dist * r)
                    caminho.lineTo(bx, by)
                    caminho.lineTo(bx + lado * (largura + 2 * folga), by)
                else:
                    texto_simples(self.texto_do_nivel(d), (x + r + mm(SIMBOLO_NIVEL_PLANTA_MM["folga"]), y),
                                  SIMBOLO_NIVEL_PLANTA_MM["texto"], ancora="meio-esquerda")
            elif d.tipo == "Inclinação" and len(d.pontos) == 2:
                (ax, ay), (bx, by) = d.pontos
                comp = math.hypot(bx - ax, by - ay)
                if comp > 1e-9:
                    ux, uy = (bx - ax) / comp, (by - ay) / comp
                    s_ = SETA_INCLINACAO_MM
                    caminho.moveTo(ax, ay)
                    caminho.lineTo(bx, by)
                    ponta = QPainterPath()                        # cabeça cheia na ponta final (sentido da descida)
                    base = (bx - ux * mm(s_["comprimento"]), by - uy * mm(s_["comprimento"]))
                    w = mm(s_["largura"]) / 2
                    ponta.moveTo(bx, by)
                    ponta.lineTo(base[0] - uy * w, base[1] + ux * w)
                    ponta.lineTo(base[0] + uy * w, base[1] - ux * w)
                    ponta.closeSubpath()
                    cabeca = QGraphicsPathItem(ponta, raiz)
                    cabeca.setPen(Qt.PenStyle.NoPen)
                    cabeca.setBrush(cor)
                    cabeca.setData(5, "cheio")
                    itens.append(cabeca)
                    ang = math.degrees(math.atan2(uy, ux))
                    if ang > 90.0 + 1e-9 or ang <= -90.0 + 1e-9:  # texto sempre legível (da esquerda para a direita)
                        ang -= 180.0 if ang > 0 else -180.0
                    na = math.radians(ang + 90.0)                 # normal "para cima" do texto
                    meio = ((ax + bx) / 2, (ay + by) / 2)
                    folga = mm(s_["folga_texto"])
                    cima = (meio[0] + math.cos(na) * folga, meio[1] + math.sin(na) * folga)
                    baixo = (meio[0] - math.cos(na) * folga, meio[1] - math.sin(na) * folga)
                    if d.texto:
                        texto_simples(d.texto, cima, d.altura_texto, ang, "centro-baixo")
                    texto_simples(self.texto_inclinacao(d.inclinacao), baixo, d.altura_texto, ang, "centro-cima")
            elif d.tipo == "Nota":
                t = QGraphicsTextItem(raiz)
                t.setFont(fonte)
                t.setPlainText(d.texto)
                t.setDefaultTextColor(QColor(TEXTO_NOTA))
                k = mm(d.altura_texto) / QFontMetricsF(fonte).capHeight()
                t.setTextWidth(mm(d.largura) / k)
                # margem do texto à caixa (pedido de 10/11/2026 04h59): o QTextDocument já põe 4 px de margem interna;
                # ela sai para valer só a margem pedida
                t.document().setDocumentMargin(0.0)
                t.setTextWidth(mm(d.largura) / k)
                margem = getattr(d, "margem", FOLGA_NOTA_MM)
                folga = (mm(margem) if margem > 0 else 0.0) / k
                r = t.boundingRect().adjusted(-folga, -folga, folga, folga)
                fundo = QGraphicsRectItem(r, t)
                fundo.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent)
                fundo_cor = QColor(d.cor_fundo)
                fundo_cor.setAlphaF(max(0.0, min(1.0, d.opacidade)))
                fundo.setBrush(fundo_cor)
                fundo.setPen(self._caneta_borda(cor, getattr(d, "borda", "Contínua"),
                                                mm(getattr(d, "espessura_borda", 0.25)) / k))
                fundo.setData(1, "fundo_nota")
                t.setTransform(QTransform().rotate(-math.degrees(d.angulo)).translate(folga, -r.bottom())
                               * QTransform.fromScale(k, -k))
                t.setPos(x, y)                                     # o ponto é o canto de baixo à esquerda da caixa
                itens += [t, fundo]
            elif d.tipo == "Título":
                # pedido de 10/11/2026 04h59: o título (8 mm) e, logo abaixo, a escala da vista (4 mm), que muda com ela
                titulo = texto_simples(d.texto, (x, y), d.altura_texto, ancora="baixo-esquerda")
                titulo.setData(5, "titulo_planta")
                # pedido de 11/11/2026 18h30: a escala é sempre a metade do título (8 mm → 4 mm), nunca maior que ele
                escala = texto_simples(self.texto_escala_titulo(), (x, y - mm(TITULO_PLANTA_MM["entrelinha"])),
                                       d.altura_texto * ALTURA_ESCALA_MM / ALTURA_TITULO_MM, ancora="cima-esquerda")
                escala.setData(5, "escala_planta")
            elif d.tipo == "Hachura" and len(d.pontos) >= 3:
                # pedido de 11/11/2026 19h27: polígono fechado com o padrão, a cor e a transparência da hachura
                caminho.moveTo(*d.pontos[0])
                for q in d.pontos[1:]:
                    caminho.lineTo(*q)
                caminho.closeSubpath()
                tinta = QColor(cor)
                tinta.setAlphaF(max(0.0, min(1.0, float(d.opacidade))))
                raiz.setBrush(QBrush(tinta, ESTILOS_HACHURA.get(d.padrao_hachura, Qt.BrushStyle.BDiagPattern)))
                raiz.setZValue(Z["Laje"] + 0.5)          # por baixo das vigas, pilares e textos
                raiz.setData(5, "hachura")
            elif d.tipo == "Nuvem" and len(d.pontos) == 2:
                # pedido de 10/11/2026 05h00: retângulo de arcos com o número da revisão em vermelho no meio
                self._caminho_nuvem(caminho, d.pontos[0], d.pontos[1], mm(NUVEM_MM["arco"]))
                raiz.setPen(QPen(cor, mm(d.espessura_borda)))     # espessura impressa (mm de papel)
                if d.texto:
                    cx, cy = (d.pontos[0][0] + d.pontos[1][0]) / 2, (d.pontos[0][1] + d.pontos[1][1]) / 2
                    numero = texto_simples(d.texto, (cx, cy), d.altura_texto, ancora="centro")
                    numero.setBrush(QColor(CORES.vermelho))
                    numero.setData(7, CORES.vermelho)          # cor fixa fora da seleção
            elif d.tipo in ("Chamada", "Tag") and len(d.pontos) == 2:
                (ax, ay), (bx, by) = d.pontos
                if math.dist((ax, ay), (bx, by)) > 1e-9:
                    if d.tipo == "Chamada":
                        # pedido de 05h00: texto de uma ou várias linhas com patamar horizontal no fim da chamada
                        lado = 1.0 if bx >= ax else -1.0
                        fim = (bx + lado * mm(CHAMADA_MM["patamar"]), by)
                        ponto_texto = (fim[0] + lado * mm(CHAMADA_MM["folga"]), by)
                        texto_simples(d.texto, ponto_texto, d.altura_texto,
                                      ancora="meio-esquerda" if lado > 0 else "meio-direita")
                        inicio_linha = (bx, by)
                        caminho.moveTo(*fim)
                        caminho.lineTo(bx, by)
                    else:
                        # pedido de 05h01: tag com círculo, slot ou retângulo em volta do texto
                        t = texto_simples(d.texto, (bx, by), d.altura_texto, ancora="centro")
                        caixa = t.sceneBoundingRect() if t.scene() else t.mapRectToParent(t.boundingRect())
                        m = mm(d.margem) if d.margem > 0 else 0.0
                        contorno = QPainterPath()
                        dentro = self._forma_tag(contorno, (bx, by), caixa.width() / 2 + m, caixa.height() / 2 + m,
                                                 d.forma_tag)
                        figura = QGraphicsPathItem(contorno, raiz)        # a forma com o estilo de borda escolhido
                        figura.setPen(self._caneta_borda(cor, d.borda, mm(d.espessura_borda)))
                        figura.setData(5, "forma_tag")
                        itens.append(figura)
                        inicio_linha = self._borda_da_forma(dentro, (bx, by), (ax, ay))
                    fim_linha = self._ponta_chamada(raiz, itens, caminho, (ax, ay), inicio_linha, d.terminacao, cor)
                    caminho.moveTo(*inicio_linha)
                    caminho.lineTo(*fim_linha)
            raiz.setPath(caminho)
            self.cena.addItem(raiz)
            self.itens_desenho.setdefault(dono, []).extend(itens)

    def _expandir_detalhes(self, desenhos: list, cor_layer: QColor) -> list:
        """J.20: cada detalhe típico desenha a geometria (linhas, polilinhas, círculos e arcos) aqui e devolve as
        anotações dele, na posição da planta, para o laço dos desenhos; todas as partes respondem pelo ID do detalhe.
        A geometria cresce com a escala da vista (estructo.desenho.detalhes_tipicos); textos e cotas ficam em mm de
        papel, e a cota mostra a medida do objeto detalhado."""
        from estructo.desenho import detalhes_tipicos as dt
        saida = []
        for d in desenhos:
            if d.tipo != "Detalhe" or not d.pontos:
                saida.append(d)
                continue
            try:
                prims, anots = dt.expandir(d, self.escala_vista)
            except (dt.ArquivoInvalido, TypeError, ValueError):
                continue                                      # a validação do projeto acusa o conteúdo ruim
            cor = QColor(d.cor) if d.cor else cor_layer
            caminho = QPainterPath()
            for p in prims:
                if p.tipo in ("Linha", "Polilinha"):
                    caminho.moveTo(*p.pontos[0])
                    for q in p.pontos[1:]:
                        caminho.lineTo(*q)
                    if p.fechada:
                        caminho.closeSubpath()
                elif p.tipo == "Círculo":
                    caminho.addEllipse(QPointF(*p.pontos[0]), p.raio, p.raio)
                else:                                         # Arco: no Qt o y da cena cresce para cima (vista)
                    cx, cy = p.pontos[0]
                    caminho.moveTo(cx + p.raio * math.cos(p.inicio), cy + p.raio * math.sin(p.inicio))
                    caminho.arcTo(QRectF(cx - p.raio, cy - p.raio, 2 * p.raio, 2 * p.raio),
                                  -math.degrees(p.inicio), -math.degrees(p.varredura))
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, d.id)
            raiz.setData(1, "desenho")
            if d.cor:
                raiz.setData(6, d.cor)
            caneta = QPen(cor, 1.0)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            raiz.setZValue(Z_ROTULO)
            self.cena.addItem(raiz)
            self.itens_desenho.setdefault(d.id, []).append(raiz)
            for parte, original in anots:
                if parte.tipo.startswith("Cota "):           # a medida do objeto, não a do modelo aumentado
                    g = self.geometria_da_cota(original.tipo, original.pontos, original.orientacao, "")
                    if g is not None:
                        parte.texto = original.texto.replace("<>", g.texto) if original.texto else g.texto
                if not parte.cor and d.cor:
                    parte.cor = d.cor
                parte._dono = d.id
                saida.append(parte)
        return saida

    def _desenhar_furos_viga(self) -> None:
        """J.3b (PLA-09): o quadro do furo com o X na faixa da viga e o título vermelho embaixo, em três linhas
        ("Furo", "20×20", "H25"), 2 mm no papel e sem linha de chamada (pedido de 11/11/2026), justificadas à esquerda
        no vértice inferior direito do furo (pedido de 11/11/2026 01h25). Vai em
        `itens_desenho` (o clique escolhe; a seleção pinta)."""
        if self.edificio is None or not self.pavimento_ativo or not self.visivel_no_modelo("Viga"):
            return
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return
        vigas = {v.id: v for v in pav.vigas}
        cor = QColor(self.cor_parte("Furo de viga", "quadro"))           # J.14b: partes do esquema
        cor_titulo = self.cor_parte("Furo de viga", "titulo")
        titulo_visivel = self.parte_visivel("Furo de viga", "titulo")
        fonte = QFont(FONTE_PADRAO)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        metricas = QFontMetricsF(fonte)
        altura_mm = pl.ALTURAS_TEXTO_MM["furo_viga"]
        folga = pl.altura_no_modelo(altura_mm / 2, self.escala_vista)       # 1 mm no papel entre o furo e o texto
        self.contornos_furo_viga = {}
        for furo in getattr(pav, "furos_viga", ()):
            viga = vigas.get(furo.viga_id)
            contorno = pl.contorno_do_furo(viga, furo) if viga is not None else None
            if not contorno:
                continue
            caminho = QPainterPath()
            caminho.moveTo(*contorno[0])
            for q in contorno[1:]:
                caminho.lineTo(*q)
            caminho.closeSubpath()
            caminho.moveTo(*contorno[0])                  # o X
            caminho.lineTo(*contorno[2])
            caminho.moveTo(*contorno[1])
            caminho.lineTo(*contorno[3])
            direita = max(q[0] for q in contorno)        # x do vértice inferior direito (na tela)
            base = min(q[1] for q in contorno) - folga    # embaixo do furo na tela (y do modelo para cima)
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, furo.id)
            raiz.setData(1, "furo_viga")
            self.contornos_furo_viga[furo.id] = [tuple(q) for q in contorno]
            raiz.setZValue(Z_ROTULO)
            raiz.setPen(self.caneta_parte("Furo de viga", "quadro", cor))
            itens = [raiz]
            self.pontos_auto_furo[furo.id] = (direita, base)
            dx, dy = furo.deslocamento_texto or (0.0, 0.0)     # grips do texto (pedido de 11/11/2026 18h27)
            for n, linha in enumerate(furo.linhas_titulo() if titulo_visivel else ()):
                t = QGraphicsSimpleTextItem(linha, raiz)
                t.setFont(fonte)
                t.setBrush(QColor(cor_titulo))
                t.setData(7, cor_titulo)                  # título na cor da parte fora da seleção (PLA-09, J.14b)
                # justificada à esquerda no x do vértice inferior direito; a linha de cima encosta na folga (o topo
                # da caixa é o ascendente)
                t.setTransform(QTransform().translate(0.0, n * metricas.lineSpacing()))
                self._anotacao(t, altura_mm, t.font())
                # o Qt gira antes da transformação do item, que inverte o y (texto legível): o ângulo vai negativo para
                # o texto girar no sentido anti-horário do modelo
                t.setRotation(-math.degrees(furo.angulo_texto))
                t.setPos(direita + dx, base + dy)
                t.setData(5, "texto_furo")
                itens.append(t)
            self.cena.addItem(raiz)
            self.itens_desenho[furo.id] = itens

    def _volumetria_do_pavimento(self) -> list:
        if self.edificio is None or not self.pavimento_ativo:
            return []
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return list(getattr(pav, "volumetria", ())) if pav is not None else []

    def _desenhar_volumetria(self) -> None:
        """N.2 (PLANEJAMENTO 15.4): a projeção dos sólidos de volumetria, tracejada, na parte Volumetria › Projeção do
        esquema (liga e desliga nos Parâmetros de visualização; de fábrica, fora das fôrmas). Vai em `itens_desenho`:
        o clique e a caixa escolhem, a seleção pinta, Mover/Copiar/Rodar/Espelhar/Escalar levam a silhueta na prévia."""
        if not self.parte_visivel("Volumetria", "projecao"):
            return
        from estructo.geometria.volumetria import projecao_planta
        for obj in self._volumetria_do_pavimento():
            try:
                aneis = projecao_planta(obj)
            except (TypeError, ValueError, IndexError):
                continue                                  # sólido inválido (a consistência acusa): fica sem desenho
            caminho = QPainterPath()
            for anel in aneis:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in anel]))
                caminho.closeSubpath()
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, obj.id)
            raiz.setData(1, "volumetria")
            raiz.setData(6, self.cor_parte("Volumetria", "projecao"))
            raiz.setZValue(Z_ROTULO)
            raiz.setPen(self.caneta_parte("Volumetria", "projecao"))
            self.cena.addItem(raiz)
            self.itens_desenho[obj.id] = [raiz]

    def texto_escala_titulo(self) -> str:
        """Segunda linha do título da planta: a escala da vista (muda com ela)."""
        return f"ESCALA 1/{int(round(self.denominador()))}"

    @staticmethod
    def _caneta_borda(cor: QColor, estilo: str, largura: float) -> QPen:
        """Caneta da borda da nota no estilo escolhido (largura em unidades do item, não cosmética)."""
        if estilo == "Sem borda":
            return QPen(Qt.PenStyle.NoPen)
        caneta = QPen(cor, max(largura, 1e-9))
        padrao = PADROES_BORDA.get(estilo)
        if padrao:
            caneta.setDashPattern(padrao)
        return caneta

    @staticmethod
    def _caminho_nuvem(caminho: QPainterPath, p0, p1, arco: float) -> None:
        """Nuvem de revisão: o retângulo dos dois cantos com arcos para fora em cada lado (anti-horário)."""
        x0, x1 = sorted((p0[0], p1[0]))
        y0, y1 = sorted((p0[1], p1[1]))
        cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        caminho.moveTo(*cantos[0])
        for i in range(4):
            a, b = cantos[i], cantos[(i + 1) % 4]
            comp = math.dist(a, b)
            if comp <= 1e-12:
                continue
            ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
            nx, ny = uy, -ux                              # normal para fora (contorno anti-horário, y para cima)
            n = max(1, round(comp / max(arco, 1e-9)))
            corda = comp / n
            for k in range(n):
                fim = (a[0] + ux * corda * (k + 1), a[1] + uy * corda * (k + 1))
                meio = (a[0] + ux * corda * (k + 0.5), a[1] + uy * corda * (k + 0.5))
                h = 2 * NUVEM_MM["bojo"] * corda          # controle da quadrática: o dobro da flecha
                caminho.quadTo(meio[0] + nx * h, meio[1] + ny * h, *fim)

    @staticmethod
    def _forma_tag(caminho: QPainterPath, centro, meia_l: float, meia_a: float, forma: str):
        """Desenha a forma da tag e devolve o teste "ponto dentro" (para cortar a linha de chamada na borda)."""
        cx, cy = centro
        if forma == "Círculo":
            r = math.hypot(meia_l, meia_a) if meia_l > meia_a * 1.2 else max(meia_l, meia_a)
            caminho.addEllipse(QPointF(cx, cy), r, r)
            return lambda p: math.dist(p, centro) <= r
        if forma == "Slot":
            r = meia_a
            a = max(0.0, meia_l)                          # semicírculos nas pontas, além do texto
            caminho.addRoundedRect(QRectF(cx - a - r, cy - r, 2 * (a + r), 2 * r), r, r)

            def dentro(p):
                dx = max(abs(p[0] - cx) - a, 0.0)
                return math.hypot(dx, p[1] - cy) <= r
            return dentro
        caminho.addRect(QRectF(cx - meia_l, cy - meia_a, 2 * meia_l, 2 * meia_a))
        return lambda p: abs(p[0] - cx) <= meia_l and abs(p[1] - cy) <= meia_a

    @staticmethod
    def _borda_da_forma(dentro, centro, alvo):
        """Ponto da borda da forma no segmento centro → alvo (bissecção); o alvo dentro da forma: o próprio centro."""
        if dentro(alvo):
            return centro
        lo, hi = 0.0, 1.0
        for _ in range(40):
            m = (lo + hi) / 2
            p = (centro[0] + (alvo[0] - centro[0]) * m, centro[1] + (alvo[1] - centro[1]) * m)
            lo, hi = (m, hi) if dentro(p) else (lo, m)
        return (centro[0] + (alvo[0] - centro[0]) * hi, centro[1] + (alvo[1] - centro[1]) * hi)

    def _ponta_chamada(self, raiz, itens, caminho, ponta, origem, terminacao, cor):
        """Símbolo na ponta da chamada (seta cheia, seta vazada, círculo ou ponto); devolve onde a linha termina."""
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731
        comp = math.dist(ponta, origem)
        if comp <= 1e-12:
            return ponta
        ux, uy = (ponta[0] - origem[0]) / comp, (ponta[1] - origem[1]) / comp
        px, py = ponta
        cheio = QPainterPath()
        fim = ponta
        if terminacao in ("Seta cheia", "Seta vazada"):
            c, w = mm(CHAMADA_MM["seta_comprimento"]), mm(CHAMADA_MM["seta_largura"]) / 2
            base = (px - ux * c, py - uy * c)
            alvo = cheio if terminacao == "Seta cheia" else caminho
            alvo.moveTo(px, py)
            alvo.lineTo(base[0] - uy * w, base[1] + ux * w)
            alvo.lineTo(base[0] + uy * w, base[1] - ux * w)
            alvo.closeSubpath()
            fim = base if c < comp else ponta
        elif terminacao == "Círculo":
            r = mm(CHAMADA_MM["circulo"])
            caminho.addEllipse(QPointF(px, py), r, r)
            fim = (px - ux * r, py - uy * r) if r < comp else ponta
        else:                                             # Ponto
            r = mm(CHAMADA_MM["ponto"])
            cheio.addEllipse(QPointF(px, py), r, r)
        if not cheio.isEmpty():
            item = QGraphicsPathItem(cheio, raiz)
            item.setPen(Qt.PenStyle.NoPen)
            item.setBrush(cor)
            item.setData(5, "cheio")
            itens.append(item)
        return fim

    # --- Linha (temporária) e Espelhar (pedidos de 09/11/2026 22h34 a 22h36) ---------------------------
    def _segmentos_dos_eixos(self) -> list:
        return [tuple(tuple(q) for q in x.pontos) for x in (self.edificio.eixos if self.edificio is not None else ())
                if len(x.pontos) == 2]

    def _desenhar_eixos(self) -> None:
        """J.3i: eixos de locação do edifício (em todas as plantas): traço-ponto com a bolha do nome nas duas pontas."""
        if self.edificio is None:
            return
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731
        estilo = self.estilo_projeto                                 # Estilos da planta (10/11/2026 05h11)
        nome_cor = estilo.eixo_cor or self.cor_parte("Eixo", "linha")      # J.14b: parte do esquema
        cor = QColor(nome_cor)
        fonte = QFont(FONTE_PADRAO)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        r = mm(estilo.eixo_raio_bolha_mm)
        for eixo in self.edificio.eixos:
            if len(eixo.pontos) != 2 or math.dist(*eixo.pontos) <= 1e-9:
                continue
            (ax, ay), (bx, by) = eixo.pontos
            comp = math.hypot(bx - ax, by - ay)
            ux, uy = (bx - ax) / comp, (by - ay) / comp
            linha = QPainterPath()
            linha.moveTo(ax, ay)
            linha.lineTo(bx, by)
            raiz = QGraphicsPathItem(linha)
            raiz.setData(4, eixo.id)
            raiz.setData(1, "eixo_locacao")
            raiz.setData(6, nome_cor)
            raiz.setZValue(Z_ROTULO - 0.5)
            # espessura impressa (mm de papel): a caneta fica no modelo e o traço segue a escala, como no papel
            caneta = QPen(cor, mm(estilo.eixo_espessura_mm))
            padrao = LINHAS_EIXO_MM.get(estilo.eixo_tipo_linha, LINHAS_EIXO_MM["Traço-ponto"])
            if padrao:                                   # o Qt mede o padrão em larguras da caneta
                caneta.setDashPattern([v / estilo.eixo_espessura_mm for v in padrao])
            raiz.setPen(caneta)
            itens = [raiz]
            for (px, py), s_ in (((ax, ay), -1.0), ((bx, by), 1.0)):   # a bolha fica para fora da ponta
                c = (px + s_ * ux * r, py + s_ * uy * r)
                bolha = QGraphicsEllipseItem(c[0] - r, c[1] - r, 2 * r, 2 * r, raiz)
                cheia = QPen(cor, 1.0)
                cheia.setCosmetic(True)
                bolha.setPen(cheia)
                bolha.setData(1, "bolha_eixo")
                t = QGraphicsSimpleTextItem(eixo.nome, raiz)
                t.setFont(fonte)
                t.setBrush(cor)
                bw, bh = t.boundingRect().width(), t.boundingRect().height()
                t.setTransform(QTransform().translate(-bw / 2, -bh / 2))
                self._anotacao(t, estilo.eixo_texto_mm, t.font())
                t.setPos(*c)
                itens += [bolha, t]
            self.cena.addItem(raiz)
            self.itens_desenho[eixo.id] = itens

    def _referencias_com_linhas(self):
        base = pl.referencias_de_snap([f for f in self.figuras if self.visivel_no_modelo(f.tipo)])  # ocultos: sem snap
        eixos = self._segmentos_dos_eixos() if self.visivel_no_modelo("Eixo") else []           # J.3i: os eixos dão snap (pontas e cruzamentos)
        if eixos:
            base = sn.somar(base, sn.referencias([p for seg in eixos for p in seg], eixos))
        base = sn.somar(base, self._referencias_dos_desenhos())
        if not self.linhas_temporarias and not self.pontos_temporarios and not self.curvas_temporarias:
            return base
        pontos = [p for seg in self.linhas_temporarias for p in seg] + list(self.pontos_temporarios)
        return sn.somar(sn.somar(base, sn.referencias(pontos, list(self.linhas_temporarias),
                                                      curvas=list(self.curvas_temporarias))),
                        self.formas_temporarias)

    def _referencias_dos_desenhos(self):
        """J.19: Nó nos pontos de definição das cotas e nas marcas de nível; Inserção no ponto dos textos, notas,
        títulos e símbolos; as hachuras dão os lados e o centro geométrico."""
        from estructo.desenho.cotas import TIPOS_COTA
        nos, insercoes, segmentos, desenhados = [], [], [], []
        for d in self._desenhos_do_pavimento() if self.edificio is not None else ():
            pts = [tuple(q) for q in d.pontos or ()]
            if not pts:
                continue
            if d.tipo in TIPOS_COTA:
                nos += pts
            elif d.tipo == "Hachura":
                desenhados.append(pts)
                segmentos += list(zip(pts, pts[1:] + pts[:1]))
            elif d.tipo == "Nível":
                nos.append(pts[0])
            else:
                insercoes.append(pts[0])
        return sn.referencias(segmentos=segmentos, desenhados=desenhados, insercoes=insercoes, nos=nos)

    def _desenhar_linhas_temporarias(self) -> None:
        if not self.linhas_temporarias and not self.curvas_temporarias:
            return
        caminho = QPainterPath()
        for a, b in self.linhas_temporarias + self.curvas_temporarias:
            caminho.moveTo(*a)
            caminho.lineTo(*b)
        item = QGraphicsPathItem(caminho)
        caneta = QPen(QColor(self.cores["marcador"]), 1.0)
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setZValue(Z_MARCADOR - 1)
        item.setData(1, "linha_temporaria")
        self.cena.addItem(item)

    def redesenhar_linhas(self) -> None:
        for item in [i for i in self.cena.items() if i.data(1) == "linha_temporaria"]:
            self.cena.removeItem(item)
        self._desenhar_linhas_temporarias()

    def adicionar_forma_temporaria(self, forma: fm.Forma) -> None:
        """J.3g: a forma vira linhas de construção (somem como a Linha) e os pontos notáveis entram nos snaps."""
        # J.19: o círculo e o arco dão Centro, Quadrante, Tangente e Mais próximo; a elipse, o centro e os vértices
        # (como quadrantes); retângulo e polígono, o centro geométrico
        if forma.tipo in ("Círculo", "Arco", "Elipse"):  # revisor m3: só os pontos notáveis (e as pontas do arco)
            self.curvas_temporarias.extend(forma.segmentos())
            if not forma.fechada:
                self.pontos_temporarios.extend((forma.pontos[0], forma.pontos[-1]))
            if forma.circulo is not None:          # o arco também dá o ponto médio (o meio dele)
                extra = sn.referencias(circulos=[forma.circulo],
                                       medios_extra=forma.notaveis[1:2] if forma.tipo == "Arco" else ())
            else:
                extra = sn.referencias(centros=forma.notaveis[:1], quadrantes=forma.notaveis[1:])
        else:
            self.linhas_temporarias.extend(forma.segmentos())
            extra = sn.referencias(desenhados=[forma.pontos] if forma.fechada else [])
        self.formas_temporarias = sn.somar(self.formas_temporarias, extra)
        self.referencias = self._referencias_com_linhas()
        self.redesenhar_linhas()

    def iniciar_anotacao(self, comando: str) -> None:
        """J.3h: Texto, Nível (planta ou vista), Inclinação (dois pontos) ou Nota; cada clique pede um desenho."""
        if comando not in COMANDOS_ANOTACAO:
            raise ValueError(comando)
        self._iniciar_comando_de_ponto(comando)

    def iniciar_forma(self, comando: str) -> None:
        """J.3g: Polilinha, Retângulo, Polígono, Círculo, Arco ou Elipse (temporários, decisão de 09/11/2026 22h39)."""
        if comando not in COMANDOS_DESENHO:
            raise ValueError(comando)
        self._iniciar_comando_de_ponto(comando)

    def limpar_linhas_temporarias(self) -> None:
        if self.linhas_temporarias or self.pontos_temporarios or self.curvas_temporarias:
            self.linhas_temporarias, self.pontos_temporarios, self.curvas_temporarias = [], [], []
            self.formas_temporarias = sn.Referencias()
            self.linha_escolhida = None
            self.largar_grip_pendente()
            for item in [i for i in self.cena.items() if i.data(1) == "linha_temporaria"]:
                self.cena.removeItem(item)
            if getattr(self, "grips_vertice", None):
                self._mostrar_grips_vertice()
            self.referencias = self._referencias_com_linhas()

    def iniciar_linha(self) -> None:
        """Linha (L): cliques encadeados desenham linhas de construção (snaps, ortogonal, M/A/F, distância digitada)."""
        self._iniciar_comando_de_ponto("linha")

    def iniciar_espelhar(self) -> bool:
        """Espelhar a seleção: dois pontos do eixo de simetria (como a Linha); a prévia mostra o espelho."""
        if not self.elementos_escolhidos():
            return False
        self._iniciar_comando_de_ponto("espelhar")
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def iniciar_rodar(self) -> bool:
        """J.4 Rodar a seleção: o centro, um ponto da direção de referência e um da direção final (como no CAD);
        a prévia gira os contornos com o cursor."""
        if not self.elementos_escolhidos():
            return False
        self._iniciar_comando_de_ponto("rodar")
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def ids_escalaveis(self) -> frozenset[str]:
        """J.13: da seleção, o que escala (textos, desenhos e anotações); os elementos estruturais ficam."""
        return frozenset(i for i in self.elementos_escolhidos() if self.itens_desenho.get(i))

    def iniciar_escalar(self) -> bool:
        """J.13 Escalar a seleção: o ponto base e o fator digitado, ou dois cliques (o comprimento de referência e o
        novo; fator = novo / referência). A prévia escala as caixas dos desenhos com o cursor. False sem desenho."""
        escalaveis = self.ids_escalaveis()
        if not escalaveis:
            return False
        self._iniciar_comando_de_ponto("escalar")
        selecao = self.selecao
        self.selecao = escalaveis                       # a prévia mostra só o que escala
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        self.selecao = selecao
        return True

    def _concluir_escalar(self, fator: float) -> None:
        base = self.base
        self.ativar_selecionar()
        self.escalarPedido.emit(base, float(fator))

    @staticmethod
    def angulo_do_rodar(centro, referencia, final) -> float:
        """Ângulo (rad, anti-horário, em (−π, π]) da direção centro→referência até centro→final."""
        a = math.atan2(final[1] - centro[1], final[0] - centro[0]) - math.atan2(referencia[1] - centro[1],
                                                                                   referencia[0] - centro[0])
        while a <= -math.pi:
            a += 2 * math.pi
        while a > math.pi:
            a -= 2 * math.pi
        return a

    def iniciar_estender(self) -> bool:
        """F12 ou S+Enter (pedido de 10/11/2026): com a seleção feita pela caixa da direita para a esquerda, ponto base
        e destino; os vértices dentro da caixa andam (os pilares inteiros). False sem a caixa de cruzamento."""
        escolhidos = self.elementos_escolhidos()
        if not escolhidos or self.caixa_cruzamento is None or not escolhidos <= self.ids_da_caixa:
            return False                                # sem caixa, ou a seleção mudou por outra via
        caixa = self.caixa_cruzamento
        self._iniciar_comando_de_ponto("estender")
        self.caixa_cruzamento = caixa
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def iniciar_mover(self) -> bool:
        """F4 ou M+Enter com seleção (pedido de 11/11/2026): a seleção "descola" e segue o mouse, presa pelo ponto onde
        o cursor estava (sem cursor na planta, pelo centro da seleção); o clique (ou x;y digitado) é a posição final.
        F (ou F+Enter na linha de comando) devolve a seleção ao lugar e pede o ponto inicial e o final: o deslocamento
        é o da reta entre os dois (snaps, ortogonal, distância digitada; depois do ponto inicial, F volta a ser a
        referência)."""
        if not self.elementos_escolhidos():   # cortes não se movem nem copiam (J.1h)
            return False
        self._iniciar_comando_de_ponto("mover")
        self.moveis = self._contornos_da_selecao(self._ids_do_mover())
        if self.ponto_cursor is not None and self.cursor_na_planta:
            base = (float(self.ponto_cursor[0]), float(self.ponto_cursor[1]))
        else:
            xs = [x for c in self.moveis for x, _y in c] or [0.0]
            ys = [y for c in self.moveis for _x, y in c] or [0.0]
            base = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        self.base = self.base_moveis = base
        self.mover_flutuante = True
        self._atualizar_marcador()
        return True

    mover_flutuante = False

    def mover_por_dois_pontos(self) -> bool:
        """F durante o Mover flutuante: a seleção volta ao lugar; o próximo clique é o ponto inicial e o seguinte o
        final."""
        if self.comando != "mover" or not self.mover_flutuante:
            return False
        self.mover_flutuante = False
        self.base = self.base_moveis = None
        self.cursorMudou.emit("Mover: clique o ponto inicial (F de novo: ponto de referência)")
        self._atualizar_marcador()
        return True

    def iniciar_copia(self) -> bool:
        """Ctrl+Shift+C com seleção: pede o ponto base (clique ou x;y digitado)."""
        if not self.elementos_escolhidos():   # cortes não se movem nem copiam (J.1h)
            return False
        self._iniciar_comando_de_ponto("copiar")
        return True

    def iniciar_colar(self, base, contornos) -> None:
        """Ctrl+V: a cópia acompanha o cursor pelo ponto base; o clique (ou x;y digitado) fixa onde ele vai."""
        self._iniciar_comando_de_ponto("colar")
        self.moveis, self.base_moveis = list(contornos), tuple(base)

    def _opcoes_lancamento(self) -> dict:
        if self.lancamento is None:
            return {}
        return dict(self.fonte_lancamento() if self.fonte_lancamento is not None else {})

    def confirmar_vazio(self) -> bool:
        """Enter ou botão direito no comando Laje: confirma o vazio escolhido; o título passa a seguir o cursor e o
        próximo clique dentro do contorno fixa a posição (e cria a laje)."""
        if self.comando != "laje":
            return False
        if self.pontos_viga:                            # J.3: contorno desenhado, fechado pelo Enter
            if len(self.pontos_viga) < 3:
                return False
            self.vazio_escolhido = [tuple(p) for p in self.pontos_viga]
            self.pontos_viga, self.base = [], None
        if self.vazio_escolhido is None:
            return False
        self.fase_laje = "titulo"
        self._atualizar_marcador()
        return True

    def forma_lancamento(self) -> str:
        """Forma da abertura ou do fechamento de bordo: "Retangular", "Circular" ou "Poligonal"."""
        return self.combo_forma.currentData() or "Poligonal"

    def definir_forma(self, forma: str) -> None:
        self.combo_forma.setCurrentIndex(self.combo_forma.findData(forma))

    def _forma_escolhida(self) -> None:
        if self.comando in self.formas_por_comando:
            self.formas_por_comando[self.comando] = self.forma_lancamento()
            self.pontos_viga, self.base = [], None      # troca de forma recomeça o desenho
            self._atualizar_marcador()
            self.canvas.setFocus()

    def _forma_ate(self, ponto):
        """Retângulo (cantos base e ponto) ou círculo (centro na base, ponto no círculo), como no Desenho (J.3g)."""
        if self.forma_lancamento() == "Retangular":
            return fm.retangulo(tuple(self.base), tuple(ponto))
        return fm.circulo(tuple(self.base), tuple(ponto))

    def concluir_cadeia(self) -> bool:
        """Linha e Polilinha: a cadeia em andamento termina (as linhas de construção ficam)."""
        if self.comando not in ("linha", "polilinha"):
            return False
        pendente = self.base is not None or bool(self.cliques_forma)
        self.base, self.cliques_forma = None, []
        self._atualizar_marcador()
        return pendente

    def concluir_e_selecionar(self) -> bool:
        """Enter ou botão direito na viga, bordo, abertura, linha e polilinha (pedidos de 11/11/2026 00h16 e 00h17):
        conclui o que está sendo desenhado e já volta ao Selecionar. A abertura com menos de três pontos continua
        desenhando (não fecha polígono)."""
        if self.comando == "hachura":
            return self.concluir_hachura()
        if self.comando == "vol_extrusao":
            return self.concluir_extrusao()
        if self.comando == "abertura" and 0 < len(self.pontos_viga) < 3:
            return False
        self.concluir_viga()
        self.ativar_selecionar()
        return True

    def concluir_extrusao(self) -> bool:
        """N.2, Enter na extrusão de volumetria: três vértices ou mais fecham o contorno; dois são os cantos opostos de
        um retângulo, como na hachura."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        from estructo.modelo.volumetria import campos_dos_pontos
        if campos_dos_pontos("Extrusão", pontos) is None:
            self.cursorMudou.emit("Extrusão: clique os vértices de um contorno simples (dois cantos opostos e Enter "
                                  "fazem um retângulo)")
            return False
        self.cliques_forma, self.base = [], None
        self.desenhoPedido.emit("Volumetria", "Extrusão", pontos)
        return True

    def concluir_hachura(self) -> bool:
        """Enter na hachura: três vértices ou mais fecham o polígono; dois são os cantos opostos do retângulo; menos,
        continua pedindo pontos."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            if abs(x1 - x0) <= 1e-9 or abs(y1 - y0) <= 1e-9:
                self.cursorMudou.emit("Hachura: o retângulo precisa de largura e altura")
                return False
            pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        elif len(pontos) < 3:
            self.cursorMudou.emit("Hachura: clique os vértices (dois cantos opostos e Enter fazem um retângulo)")
            return False
        self.cliques_forma, self.base = [], None
        self.desenhoPedido.emit("Hachura", "", pontos)  # criada, a janela volta ao Selecionar
        return True

    def concluir_viga(self) -> bool:
        """Enter ou botão direito no lançamento da viga: com dois pontos ou mais, lança a viga e segue no comando."""
        if self.comando in ("linha", "polilinha"):
            return self.concluir_cadeia()
        if self.comando not in ("viga", "bordo", "abertura"):
            return False
        minimo = 3 if self.comando == "abertura" else 2      # J.3: a abertura é um polígono fechado
        if self.comando == "abertura" and 0 < len(self.pontos_viga) < minimo:
            return False                                # poucos pontos: continua desenhando
        pontos, self.pontos_viga, self.base = list(self.pontos_viga), [], None
        if len(pontos) >= minimo:
            self.elementoLancado.emit({"viga": "Viga", "bordo": "Bordo", "abertura": "Abertura"}[self.comando], pontos)
        self._atualizar_marcador()
        return len(pontos) >= minimo

    def desfazer_ponto(self) -> bool:
        """U (MOD-22): tira o último vértice sem sair do comando. Viga, bordo, abertura e laje; desde 11/11/2026 também a
        Linha e a Polilinha (o último segmento sai e o ponto volta ao início dele), as formas e as anotações de vários
        cliques (o último clique sai)."""
        if self.comando in ("viga", "bordo", "abertura", "laje"):
            if not self.pontos_viga:
                return False
            self.pontos_viga.pop()
            self.base = self.pontos_viga[-1] if self.pontos_viga else None
        elif self.comando in ("linha", "polilinha"):
            if self.comando == "polilinha" and self.cliques_forma:
                self.cliques_forma.pop()
            ultimo = self.linhas_temporarias[-1] if self.linhas_temporarias else None
            if ultimo is not None and self.base is not None and math.dist(ultimo[1], self.base) <= 1e-9:
                self.linhas_temporarias.pop()
                self.redesenhar_linhas()
                self.referencias = self._referencias_com_linhas()
                self.base = tuple(ultimo[0])
            elif self.base is not None:              # só o primeiro ponto: a cadeia recomeça
                self.base = None
                if self.comando == "polilinha":
                    self.cliques_forma = []
            else:
                return False
        elif self.comando in ("rodar", "escalar"):        # J.13 (revisor): a referência sai, depois o ponto base
            if self.base2 is not None:
                self.base2 = None
            elif self.base is not None:
                self.base = None
            else:
                return False
        elif self.comando in fm.CLIQUES or self.comando in COMANDOS_ANOTACAO:
            if not self.cliques_forma:
                return False
            self.cliques_forma.pop()
            self.base = self.cliques_forma[-1] if self.cliques_forma else None
            if self.comando in ("circulo", "poligono") and self.cliques_forma:
                self.base = self.cliques_forma[0]
        else:
            return False
        self._atualizar_marcador()
        return True

    def _desenhar_previa(self) -> None:
        """Prévia tracejada: a seção do pilar no cursor, com o ponto de inserção e o ângulo; ou o eixo da viga pelos
        vértices já clicados até o cursor."""
        caminho = QPainterPath()
        op = self._opcoes_lancamento()
        if self.comando == "pilar" and self.ponto_cursor is not None and op.get("b") and op.get("h"):
            cantos = retangulo_pilar(self.ponto_cursor[0], self.ponto_cursor[1], op["b"], op["h"],
                                     op.get("angulo") or 0.0, op.get("insercao") or "Centro")
            caminho.addPolygon(QPolygonF([QPointF(*c) for c in cantos]))
            caminho.closeSubpath()
        elif (self.comando in ("bordo", "abertura") and self.forma_lancamento() != "Poligonal"
              and self.base is not None and self.ponto_cursor is not None):
            forma = self._forma_ate(self.ponto_cursor)
            if forma is not None:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in forma.pontos]))
                caminho.closeSubpath()
        elif self.comando in ("viga", "bordo") and self.pontos_viga and self.ponto_cursor is not None:
            caminho.moveTo(*self.pontos_viga[0])
            for q in self.pontos_viga[1:] + [self.ponto_cursor]:
                caminho.lineTo(*q)
        elif self.comando in ("abertura", "laje") and self.pontos_viga and self.ponto_cursor is not None:
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in self.pontos_viga + [self.ponto_cursor]]))
            caminho.closeSubpath()                      # J.3: contorno desenhado, fechado até o cursor
        elif self.comando == "laje" and self.vazio_escolhido is not None:
            c = self.vazio_escolhido
            caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in c]))
            caminho.closeSubpath()
            if self.fase_laje == "titulo" and self.ponto_cursor is not None:
                x, y = self.ponto_cursor                # marca do título: cruz de 2 mm no papel
                r = pl.altura_no_modelo(2.0, self.escala_vista)
                caminho.moveTo(x - r, y)
                caminho.lineTo(x + r, y)
                caminho.moveTo(x, y - r)
                caminho.lineTo(x, y + r)
        elif self.comando in COMANDOS_VOLUMETRIA and self.ponto_cursor is not None:   # N.2: a silhueta do sólido
            from estructo.geometria.volumetria import projecao_planta
            from estructo.modelo.volumetria import objeto_dos_pontos
            pts = [tuple(q) for q in self.cliques_forma] + [tuple(self.ponto_cursor)]
            obj = objeto_dos_pontos(COMANDOS_ANOTACAO[self.comando][1], pts)
            if obj is not None:
                for anel in projecao_planta(obj):
                    caminho.addPolygon(QPolygonF([QPointF(*q) for q in anel]))
                    caminho.closeSubpath()
            elif len(pts) > 1:                          # extrusão com menos de três vértices: a linha até o cursor
                caminho.moveTo(*pts[0])
                for q in pts[1:]:
                    caminho.lineTo(*q)
        elif self.comando == "apoio":                  # J.2c: círculo de 2 mm de papel em cada encontro sem pilar
            r = pl.altura_no_modelo(2.0, self.escala_vista)
            for ponto, *_ in self.encontros():
                caminho.addEllipse(QPointF(*ponto), r, r)
        elif (self.comando == "espelhar" and self.base is not None and self.ponto_cursor is not None
              and math.dist(self.base, self.ponto_cursor) > 1e-9):
            (ax, ay), (bx, by) = self.base, self.ponto_cursor
            th = math.atan2(by - ay, bx - ax)
            c2, s2 = math.cos(2 * th), math.sin(2 * th)
            for c in self.moveis:                       # reflexão pela reta: Ref = R(2θ)·diag(1, −1)
                caminho.addPolygon(QPolygonF([QPointF(ax + c2 * (x - ax) + s2 * (y - ay),
                                                      ay + s2 * (x - ax) - c2 * (y - ay)) for x, y in c]))
                caminho.closeSubpath()
        elif self.comando == "rodar" and self.base is not None and self.ponto_cursor is not None:
            caminho.moveTo(*self.base)                  # J.4: linha do centro ao cursor e, com a referência, o giro
            caminho.lineTo(*self.ponto_cursor)
            if self.base2 is not None and math.dist(self.base, self.ponto_cursor) > 1e-9:
                ang = self.angulo_do_rodar(self.base, self.base2, self.ponto_cursor)
                c, s_ = math.cos(ang), math.sin(ang)
                cx, cy = self.base
                caminho.moveTo(*self.base)
                caminho.lineTo(*self.base2)
                for contorno in self.moveis:
                    caminho.addPolygon(QPolygonF([QPointF(cx + c * (x - cx) - s_ * (y - cy),
                                                          cy + s_ * (x - cx) + c * (y - cy)) for x, y in contorno]))
                    caminho.closeSubpath()
        elif self.comando == "escalar" and self.base is not None and self.ponto_cursor is not None:
            caminho.moveTo(*self.base)                  # J.13: a referência e, depois dela, as caixas escaladas
            caminho.lineTo(*self.ponto_cursor)
            if self.base2 is not None:
                f = math.dist(self.base, self.ponto_cursor) / math.dist(self.base, self.base2)
                cx, cy = self.base
                caminho.moveTo(*self.base)
                caminho.lineTo(*self.base2)
                for contorno in self.moveis:
                    caminho.addPolygon(QPolygonF([QPointF(cx + f * (x - cx), cy + f * (y - cy)) for x, y in contorno]))
                    caminho.closeSubpath()
        elif self.comando in fm.CLIQUES and self.cliques_forma and self.ponto_cursor is not None:
            cliques = self.cliques_forma + [tuple(self.ponto_cursor)]
            forma = fm.forma_dos_cliques(self.comando, cliques, self.lados_poligono)
            if forma is not None:                       # J.3g: a forma até o cursor
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in forma.pontos]))
                if forma.fechada:
                    caminho.closeSubpath()
            elif len(cliques) == 2:                     # arco e elipse antes do terceiro clique: a corda ou o eixo
                caminho.moveTo(*cliques[0])
                caminho.lineTo(*cliques[1])
        elif self.comando in COMANDOS_COTA:
            if self.ponto_cursor is not None:             # 11/11/2026: a cota até o cursor
                tipo, _e, cliques = COMANDOS_ANOTACAO[self.comando]
                cursor = tuple(self.ponto_cursor)
                if self.comando == "cota_continua" and self.cadeia_cota is not None:
                    anterior, posicao, orientacao = self.cadeia_cota
                    pontos, orientacao = [anterior, cursor, posicao], orientacao
                else:
                    pontos, orientacao = self.cliques_forma + [cursor], ""
                g = self.geometria_da_cota(tipo, pontos, orientacao) if len(pontos) == cliques else None
                if g is not None:
                    tracos, cheios = self._caminho_da_cota(g)
                    caminho.addPath(tracos)
                    caminho.addPath(cheios)
                elif len(pontos) >= 2:
                    caminho.moveTo(*pontos[0])
                    for q in pontos[1:]:
                        caminho.lineTo(*q)
        elif self.comando in ("mover", "colar") and self.base_moveis is not None and self.ponto_cursor is not None:
            dx, dy = self.ponto_cursor[0] - self.base_moveis[0], self.ponto_cursor[1] - self.base_moveis[1]
            for c in self.moveis:
                caminho.addPolygon(QPolygonF([QPointF(x + dx, y + dy) for x, y in c]))
                caminho.closeSubpath()
        elif self.comando == "estender" and self.base_moveis is not None and self.ponto_cursor is not None:
            dx, dy = self.ponto_cursor[0] - self.base_moveis[0], self.ponto_cursor[1] - self.base_moveis[1]
            x0, y0, x1, y1 = self.caixa_cruzamento
            t = 1e-6                                    # a mesma tolerância do domínio (pg.TOL)
            for c in self.moveis:                       # só os vértices dentro da caixa andam
                caminho.addPolygon(QPolygonF([QPointF(x + dx, y + dy) if x0 - t <= x <= x1 + t and y0 - t <= y <= y1 + t
                                              else QPointF(x, y) for x, y in c]))
                caminho.closeSubpath()
        self.previa.setPath(caminho)
        self._avisar_previa()
        texto_laje = self.comando == "laje" and self.fase_laje == "titulo" and self.ponto_cursor is not None
        if texto_laje:
            h = op.get("h")
            self.previa_texto.setText(f"h={h * 100:.4g}" if h else "h=?")
            sobre_vazio = self.titulo_sobre_vazio(self.ponto_cursor)     # J.15p: ali a laje não fecha (vermelho)
            self.previa_texto.setBrush(QColor(CORES.vermelho if sobre_vazio else self.cores["marcador"]))
            self.previa_texto.setPos(*self.ponto_cursor)
        self.previa_texto.setVisible(texto_laje)
        caneta = QPen(QColor(self.cores["marcador"]), 1.4, Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        self.previa.setPen(caneta)
        cor = QColor(self.cores["marcador"])
        cor.setAlpha(60)
        self.previa.setBrush(QBrush(cor) if self.comando == "pilar" else Qt.BrushStyle.NoBrush)
        self.previa.setVisible(not caminho.isEmpty())
        # pedido de 10/11/2026 01h08: a viga em lançamento mostra a faixa (largura b) transparente, na posição da
        # referência (eixo ou face) em relação aos pontos clicados
        faixa = QPainterPath()
        faixa.setFillRule(Qt.FillRule.WindingFill)
        for f in self.faixas_da_previa_viga():
            faixa.addPolygon(QPolygonF([QPointF(*c) for c in f]))
            faixa.closeSubpath()
        self.previa_faixa.setPath(faixa)
        caneta = QPen(QColor(self.cores["marcador"]), 1.0)
        caneta.setCosmetic(True)
        self.previa_faixa.setPen(caneta)
        self.previa_faixa.setBrush(QBrush(cor))
        self.previa_faixa.setVisible(not faixa.isEmpty())

    def faixas_da_previa_viga(self) -> tuple:
        """Faixas (largura b) da viga em lançamento, dos vértices clicados até o cursor, na posição que a referência
        da barra dá (eixo, face inferior ou superior) e com os vértices em esquadria, como a viga lançada."""
        from estructo.geometria.solidos import faixas_da_polilinha
        op = self._opcoes_lancamento()
        b = op.get("b")
        if self.comando != "viga" or not self.pontos_viga or self.ponto_cursor is None or not b:
            return ()
        try:
            return faixas_da_polilinha(list(self.pontos_viga) + [tuple(self.ponto_cursor)], b,
                                       op.get("alinhamento") or "Eixo", op.get("excentricidade") or 0.0)
        except (TypeError, ValueError):
            return ()

    def previa_do_lancamento(self):
        """(tipo, pontos) do elemento que o próximo clique (ou Enter) cria, para a prévia fantasma no 3D (J.2g)."""
        if self.comando == "pilar" and self.ponto_cursor is not None:
            return ("Pilar", (tuple(self.ponto_cursor),))
        if self.comando == "viga" and self.pontos_viga and self.ponto_cursor is not None:
            return ("Viga", tuple(tuple(p) for p in self.pontos_viga) + (tuple(self.ponto_cursor),))
        if self.comando == "laje" and self.vazio_escolhido is not None:
            return ("Laje", tuple(tuple(p) for p in self.vazio_escolhido))
        if self.comando in COMANDOS_VOLUMETRIA and self.ponto_cursor is not None:      # N.2
            return ("Volumetria:" + COMANDOS_ANOTACAO[self.comando][1],
                    tuple(tuple(p) for p in self.cliques_forma) + (tuple(self.ponto_cursor),))
        return None

    def _avisar_previa(self) -> None:
        atual = self.previa_do_lancamento()
        if atual != getattr(self, "_previa_avisada", None):
            self._previa_avisada = atual
            self.previaMudou.emit(atual)

    def _atualizar_selecionar(self) -> None:
        self.botao_selecionar.blockSignals(True)
        self.botao_selecionar.setChecked(self.comando is None)
        self.botao_selecionar.blockSignals(False)

    # --- caixa de seleção (pedido de 09/11/2026) -------------------------------------------------
    def _retangulo_da_caixa(self, pos) -> tuple[QRectF, bool]:
        """Retângulo (cena) entre o pixel inicial e o atual, e se é "janela" (arrasto para a direita)."""
        inicio = self._caixa[0]
        a = self.canvas.mapToScene(round(inicio.x()), round(inicio.y()))
        b = self.canvas.mapToScene(round(pos.x()), round(pos.y()))
        return QRectF(a, b).normalized(), pos.x() >= inicio.x()

    def arrastar_caixa(self, pos) -> None:
        if self._caixa is None:
            return
        if (pos - self._caixa[0]).manhattanLength() < 3:
            self.caixa_selecao.setVisible(False)
            return
        inicio, aditivo, ident = self._caixa
        if (ident and not aditivo and ident in self.selecao and self._no_corpo_do_elemento(inicio)
                and self._comecar_arrasto_da_selecao(inicio)):
            self.mover_cursor(pos)
            return
        retangulo, janela = self._retangulo_da_caixa(pos)
        cor = QColor(CORES.selecao_vista)
        caneta = QPen(cor, 1.0, Qt.PenStyle.SolidLine if janela else Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        fundo = QColor(cor)
        fundo.setAlpha(30)
        self.caixa_selecao.setPen(caneta)
        self.caixa_selecao.setBrush(fundo)
        self.caixa_selecao.setRect(retangulo)
        self.caixa_selecao.setVisible(True)

    _arrastando_selecao = False

    def _no_corpo_do_elemento(self, pos) -> bool:
        """O arrasto (19h08) parte do corpo do elemento, com o botão pressionado sobre ele: perto (no raio do clique) ou
        sobre o rótulo (nome e seção do pilar, título da viga), o botão pressionado abre a caixa de seleção, como
        antes."""
        px, py = round(pos.x()), round(pos.y())
        no_pixel = [i for i in self.canvas.items(px, py) if _ident_do_item(i)]
        return bool(no_pixel) and not isinstance(no_pixel[0], (QGraphicsSimpleTextItem, QGraphicsTextItem))

    def _comecar_arrasto_da_selecao(self, inicio) -> bool:
        """Regra de 11/11/2026 19h08: o elemento selecionado se arrasta com o botão esquerdo pressionado sobre ele. É o
        Mover (o mesmo comando de domínio, um Ctrl+Z, com os eixos do grupo e a cadeia travada), preso pelo ponto onde
        o botão desceu; soltar o botão é a posição final (com snaps e ortogonal a partir dele)."""
        if not self.elementos_escolhidos():              # só corte escolhido: o Mover não vale, a caixa segue
            return False
        ponto, _snap = self.resolver_ponto(inicio)
        self.ponto_cursor, self.cursor_na_planta = ponto, True
        if not self.iniciar_mover():
            return False
        self._caixa = None
        self.caixa_selecao.setVisible(False)
        self._arrastando_selecao = True
        self.cursorMudou.emit("Arraste e solte na posição final (ortogonal e snaps valem); Esc cancela")
        return True

    def soltar_arrasto_da_selecao(self, pos) -> None:
        if not self._arrastando_selecao:
            return
        self._arrastando_selecao = False
        if self.comando == "mover" and self.base is not None:
            self.clique(pos)                            # o destino: o Mover emite o pedido e volta ao Selecionar

    def soltar_caixa(self, pos) -> None:
        """Fim do arrasto: da esquerda para a direita, os elementos todos dentro; da direita para a esquerda, os que a
        caixa cruza. Sem arrasto é um clique: o elemento do ponto (Ctrl soma ou tira), ou no vazio limpa (Ctrl: mantém)."""
        if self._caixa is None:
            return
        aditivo, ident = self._caixa[1], self._caixa[2]
        if (pos - self._caixa[0]).manhattanLength() < 3:
            self._caixa = None
            self.caixa_selecao.setVisible(False)
            if ident or not aditivo:
                self.caixa_cruzamento = None                # seleção por clique: o Estender pede a caixa de novo
                self.elementoClicado.emit(ident, aditivo)
            return
        retangulo, janela = self._retangulo_da_caixa(pos)
        self._caixa = None
        self.caixa_selecao.setVisible(False)
        pegos = [i for i in self.elementos_na_caixa(retangulo, janela) if self.passa_no_filtro(i)]
        # Estender: só a caixa de cruzamento sem Ctrl vale (com Ctrl a seleção soma o que outra caixa pegou)
        self.caixa_cruzamento = None if janela or aditivo else (retangulo.left(), retangulo.top(), retangulo.right(),
                                                                retangulo.bottom())
        self.ids_da_caixa = frozenset(pegos)
        self.caixaSelecionou.emit(pegos, aditivo)

    def elementos_na_caixa(self, retangulo: QRectF, janela: bool) -> list[str]:
        """IDs dos elementos do pavimento ativo 100 % dentro (janela) ou cruzados (cruzamento) pela caixa (m)."""
        saida = []
        for ident, itens in self.itens.items():
            item = itens[0]
            if item.data(1) != "ativo":
                continue
            forma = item.mapToScene(item.shape())
            if janela:
                pega = retangulo.contains(forma.boundingRect())
            else:
                pega = forma.intersects(retangulo)
            if pega:
                saida.append(ident)
        # pedido de 11/11/2026 18h26: a caixa também pega os desenhos (linhas, textos, cotas, símbolos, eixos de
        # locação, furos de viga). A forma é a união das partes visíveis (texto: o retângulo dele)
        for ident, itens in getattr(self, "itens_desenho", {}).items():
            if ident in saida:
                continue
            partes = [i for i in itens if i.isVisible() and i.scene() is self.cena]
            partes += [f for i in partes for f in _descendentes(i) if f.isVisible()]
            formas = []
            for i in partes:
                if isinstance(i, QGraphicsSimpleTextItem):
                    caminho = QPainterPath()
                    caminho.addPolygon(i.mapToScene(i.boundingRect()))
                    caminho.closeSubpath()
                    formas.append(caminho)
                elif isinstance(i, QGraphicsPathItem) and not i.path().isEmpty():
                    formas.append(i.mapToScene(i.path()))
            if not formas:
                continue
            if janela:
                caixa = QRectF()
                for f in formas:
                    caixa = caixa.united(f.boundingRect())
                pega = retangulo.contains(caixa)
            else:
                pega = any(_caminho_cruza(f, retangulo) for f in formas)
            if pega:
                saida.append(ident)
        return saida
