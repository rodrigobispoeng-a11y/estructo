"""Constantes, auxiliares e itens gráficos da planta de lançamento (item 10b da revisão de otimização,
27/11/2026).

Copiados sem mudança do topo de `planta/vista.py`, que os reexporta; os mixins da `VistaPlanta`
(`desenho`, `selecao`, `cursor`, `lancamento`, `cargas`, `temporarias`, `enchimentos`) importam daqui.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QCoreApplication
from PySide6.QtCore import QEvent
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPainterPathStroker
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QGraphicsPathItem
from PySide6.QtWidgets import QGraphicsScene
from estructo import planta as pl
from estructo_ui.comandos_modelador import COMANDOS_POLIGONO_MODELADOR
from estructo_ui.comandos_modelador import COMANDOS_PONTO_MODELADOR
from estructo_ui.desenho2d import captura as cap
from estructo_ui.desenho2d import grips as gr
from estructo_ui.desenho2d import selecao as sel
from estructo_ui.desenho2d.imagem_guardada import ImagemGuardada
from estructo_ui.desenho2d.vista import CanvasDesenho2D

# J.3g: comandos de desenho temporário (aba Desenho); entre eles as linhas de construção continuam
COMANDOS_DESENHO = ("linha", "polilinha", "retangulo", "poligono", "circulo", "arco", "elipse")
# Enter ou botão direito concluem e voltam ao Selecionar (pedidos de 11/11/2026: o Selecionar é a base); o pilar,
# lançado a cada clique, termina assim
COMANDOS_QUE_CONCLUEM = ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "sondagem", "bordo", "abertura", "linha", "polilinha", "pilar", "cota_continua", "hachura",
                         "vol_extrusao", "vol_varredura",
                         "enchimento", "cubeta",       # P.14: distribuir enchimentos e inserir cubeta
                         "justapostas",                # P.14e: linha das vigotas justapostas
                         # 23/11/2026 («nada acontece»): parede sobre laje e carga em região concluem no Enter
                         "parede_laje", "carga_regiao",
                         *COMANDOS_POLIGONO_MODELADOR)  # Ver e modelador: polígono clicado até o Enter
# J.3h: comandos que gravam desenho (texto e símbolos) na planta → (tipo do DesenhoPlanta, estilo, cliques)
COMANDOS_ANOTACAO = {**COMANDOS_PONTO_MODELADOR,"texto": ("Texto", "planta", 1), "nivel": ("Nível", "planta", 1),
                     "nivel_vista": ("Nível", "vista", 1), "inclinacao": ("Inclinação", "planta", 2),
                     "nota": ("Nota", "planta", 1), "eixo": ("Eixo", "Inclinado", 2),
                     "detalhes_tipicos": ("Detalhe", "", 1),          # J.20: ponto de inserção do detalhe típico escolhido
                     # pedido de 11/11/2026 09h04: três tipos de eixo; o estilo é a orientação
                     "eixo_horizontal": ("Eixo", "Horizontal", 2), "eixo_vertical": ("Eixo", "Vertical", 2),
                     "nivel_laje": ("NivelLaje", "", 1),       # 10/11/2026: marca de nível da laje no clique
                     "tipo_vazio": ("TipoVazio", "", 1),       # D-2391: clique no vazio e escolha o nome
                     # pedidos de 10/11/2026 04h59 a 05h01
                     "titulo_planta": ("Título", "planta", 1), "nuvem": ("Nuvem", "planta", 2),
                     "chamada": ("Chamada", "planta", 2), "tag": ("Tag", "planta", 2),
                     "tag_inteligente": ("TagInteligente", "tag", 2),   # CD.2: a descrição do elemento clicado
                     "furo_viga": ("FuroViga", "", 1),         # J.3b: clique na viga, no centro do furo
                     "consolo": ("Consolo", "", 1),            # P.12e1c: clique na face do pilar ou da viga
                     "carga_pontual": ("CargaPontual", "", 1),  # D-461: clique no ponto da carga
                     "cobertura": ("CargaCobertura", "", 2),   # D-464: dois cantos opostos do retângulo
                     "impacto_pilar": ("ImpactoPilar", "", 1),  # D-465: clique no pilar
                     "empuxo": ("CargaEmpuxo", "", 2),         # EMP.3 (D-2274): início e fim da linha, aterro à esquerda
                     "parede_laje": ("ParedeLaje", "", 10 ** 6),  # D-467: vértices até o Enter
                     "carga_viga": ("CargaViga", "", 2),        # D-467: início e fim do trecho
                     "carga_regiao": ("CargaRegiao", "", 10 ** 6),   # D-468: vértices da região até o Enter
                     "adicional_laje": ("AdicionalLaje", "", 1),        # D-468: um clique dentro da laje
                     "reservatorio": ("CargaReservatorio", "", 1),      # D-470: o centro da caixa d'água
                     "reservatorio_concreto": ("ReservatorioConcreto", "", 1),   # RS.4: o canto externo de baixo, à esquerda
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
                     # 22/11/2026 20h48: retângulo por dois cantos; o segundo fica no cursor até o clique
                     "hachura_retangulo": ("Hachura", "", 2),
                     # N.2: sólidos de volumetria (o estilo é o tipo do sólido); a extrusão pede vértices até o Enter
                     "vol_caixa": ("Volumetria", "Caixa", 2), "vol_cilindro": ("Volumetria", "Cilindro", 2),
                     "vol_cone": ("Volumetria", "Cone", 2), "vol_extrusao": ("Volumetria", "Extrusão", 10 ** 6),
                     "vol_revolucao": ("Volumetria", "Revolução", 1),
                     "vol_varredura": ("Volumetria", "Varredura", 10 ** 6),    # N.4c1: o caminho até o Enter
                     "vol_trelica": ("Volumetria", "Treliça", 2),               # N.7b: os dois apoios, depois a janela
                     "vol_parametrico": ("Volumetria", "Paramétrico", 1)}      # N.4c2: o objeto da biblioteca
# 13/12/2026 (Eng. Rodrigo): as linhas de chamada — 1º clique na ponta da seta (osnap), depois a prévia até o texto
# 20/12/2026 (Eng. Rodrigo: «todas as linhas de chamada e tags»): a chamada de detalhe (Ver) também
COMANDOS_CHAMADA = ("chamada", "tag", "tag_inteligente", "chamada_detalhe")
COMANDOS_VOLUMETRIA = tuple(k for k, v in COMANDOS_ANOTACAO.items() if v[0] == "Volumetria")
COMANDOS_COTA = tuple(k for k in COMANDOS_ANOTACAO if k.startswith("cota_"))
COMANDOS_COM_PARTE = ("viga_viga", "ajustar_face", "dividir_viga", "articular_trecho", "ligacao_9062")   # AT.1b: a ponta do trecho   # J.15l3: o brilho mostra a parte escolhida
# tipo de linha dos eixos (Estilos da planta, 10/11/2026)
# traços em mm de papel (traço, espaço, ...): no papel o padrão não depende da espessura da linha
LINHAS_EIXO_MM = {"Traço-ponto": [6.0, 1.5, 0.5, 1.5], "Tracejada": [4.0, 2.0], "Contínua": [],
                  "Pontilhada": [0.5, 1.5], "Traço-dois-pontos": [6.0, 1.5, 0.5, 1.5, 0.5, 1.5]}
# os mesmos marcados nas Capturas da barra de estado (J.19: o antigo "Ponto" virou Extremidade, Inserção, Centro,
# Quadrante e Nó)
SNAPS_PADRAO = ("Extremidade", "Inserção", "Centro", "Centro geométrico", "Quadrante", "Nó", "Interseção", "No eixo")
RAIO_CLIQUE_PX = sel.RAIO_CLIQUE_PX
RAIO_SNAP_PX = cap.RAIO_SNAP_PX
RAIO_IMA_PX = 14                               # px: captura magnética da viga no pilar (PLA-46)
RAIO_CANTO_PX = 8                              # px: o botão direito a até isso de um canto do pilar oferece o Ponto fixo
TIPOS_COM_GRIP = ("Pilar", "Viga", "Laje")     # PLA-37: títulos que se movem pelo grip (fundações quando existirem)
GRIP_PX = gr.GRIP_PX                           # lado do grip do título da viga (px de tela)
MARCADOR_CONSISTENCIA_PX = 18                  # J.6: diâmetro do marcador da consistência (px de tela)
MARGEM_CENA = 1.0e5          # m em volta do desenho: no zoom mínimo a cena ainda é maior que qualquer monitor
Z = {"Laje": 0, "Cubeta": 0.5, "Abertura": 1, "Bordo": 1.5, "Escada": 1.7, "Muro": 1.8, "Parede": 1.8, "Cortina": 1.85, "Bloco": 1.9, "Sondagem": 2.5, "Viga": 2, "Pilar": 3}
Z_VIZINHO, Z_ROTULO, Z_MARCADOR = -10, 5, 10
COR_PREVIA_IA, COR_PREVIA_IA_APAGADO = "#2F8FD8", "#D64545"
# cargas na planta (pedidos de 22/11/2026, modelo do TQS): laje carregada verde, faixa da parede salmão, retângulo
# interno da viga carregada verde-oliva, textos claros no fundo escuro (claro: tons mais leves, texto escuro)
CORES_CARGAS = {True: {"laje": "#0B4E4C", "faixa": "#A8685A", "viga": "#3A5418", "texto": "#F2F2F2",
                      "cobertura": "#F2B33D", "impacto": "#FF5C5C", "regiao": "#5B3F86", "reservatorio": "#4FC3F7"},
                False: {"laje": "#CFE8DF", "faixa": "#E2B7AC", "viga": "#B7CF95", "texto": "#1F2925",
                        "cobertura": "#B26B00", "impacto": "#C62828", "regiao": "#DCCCF0", "reservatorio": "#0277BD"}}   # M.2b2: proposta da IA (nova e o que some)

# Cores da planta (claro, escuro): contorno e preenchimento por tipo; vizinhos só com contorno claro.
_CORES = {
    False: {"Cubeta": ("#7D8C87", "#00000000"), "Bordo": ("#C0392B", "#FFFFFF"), "Escada": ("#5D4037", "#00000000"), "Muro": ("#3E4A46", "#C9D1CE"), "Parede": ("#3E4A46", "#C9D1CE"), "Cortina": ("#3E4A46", "#C9D1CE"), "Sondagem": ("#3E4A46", "#00000000"), "Bloco": ("#3E4A46", "#E3E8E6"), "Laje": ("#6B7A75", "#F1F4F3"), "Abertura": ("#1F5BB5", "#FFFFFF"), "Viga": ("#2E3B37", "#DCE2E0"),
            "Pilar": ("#1F2925", "#A3AEAA"), "vizinho": "#C3CBC8", "eixo": "#8A9894", "texto": "#2E3B37",
            "titulo": "#2E7D32", "nivel": "#00897B", "apoio": "#E0A800", "apoio_circulo": "#5B6B66", "dim_pilar": "#1F5BB5", "morre": "#8C8C8C", "hachura": "#C0392B", "hachura_clara": "#AEB6B3",
            "grade": "#EEF1F0", "grade_forte": "#DDE3E1", "x": "#C0504D", "y": "#4E9A57", "marcador": "#D98E04"},
    True: {"Cubeta": ("#8E9C98", "#00000000"), "Bordo": ("#E06A5E", "#15191E"), "Escada": ("#C8A27C", "#00000000"), "Muro": ("#B9C4C0", "#3A4650"), "Parede": ("#B9C4C0", "#3A4650"), "Cortina": ("#B9C4C0", "#3A4650"), "Sondagem": ("#B9C4C0", "#00000000"), "Bloco": ("#B9C4C0", "#2B353F"), "Laje": ("#93A29D", "#1F262E"), "Abertura": ("#4F7FD9", "#15191E"), "Viga": ("#C9D3CF", "#33404A"),
           "Pilar": ("#E3E9E7", "#5E6C76"), "vizinho": "#3E4A55", "eixo": "#6F7E79", "texto": "#D5DDDA",
           "titulo": "#6CCB72", "nivel": "#3FD9C2", "apoio": "#F7D774", "apoio_circulo": "#E3E9E7", "dim_pilar": "#6FA3FF", "morre": "#6E737A", "hachura": "#E06A5E", "hachura_clara": "#6A757D",
           "grade": "#1C2229", "grade_forte": "#252D36", "x": "#D06A66", "y": "#68B070", "marcador": "#F0A92B"},
}


def el_escada_largura() -> float:
    """K.9b3: largura (m) da escada que o comando cria (o padrão do domínio; o painel muda depois)."""
    from estructo.modelo.elementos import Escada
    return float(Escada().largura)


RAIO_CANTO_CUBETA = 0.05     # m: canto arredondado da cubeta na plotagem (pedido de 21/11/2026, hipótese D-454)


def _poligono_arredondado(anel, raio: float) -> QPainterPath:
    """Polígono fechado com os cantos arredondados: em cada vértice, o trecho de `raio` (no máximo 1/3 de cada lado
    vizinho) vira uma curva quadrática com o vértice como ponto de controle."""
    pts = [tuple(q) for q in anel]
    n = len(pts)
    caminho = QPainterPath()
    if n < 3:
        return caminho

    def recuo(v, w):
        d = math.dist(v, w)
        k = min(raio, d / 3) / d if d > 1e-12 else 0.0
        return (v[0] + (w[0] - v[0]) * k, v[1] + (w[1] - v[1]) * k)
    for i, v in enumerate(pts):
        antes, depois = recuo(v, pts[i - 1]), recuo(v, pts[(i + 1) % n])
        if i == 0:
            caminho.moveTo(*antes)
        else:
            caminho.lineTo(*antes)
        caminho.quadTo(QPointF(*v), QPointF(*depois))
    caminho.closeSubpath()
    return caminho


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
# unidades de anotação entre a face da viga e a linha de base do título e da dimensão (05/12/2026, Eng. Rodrigo:
# «aumente um pouco a distância», era 1,0)
FOLGA_TITULO_VIGA = 2.0
FATOR_BRILHO_PILAR = 0.6   # J.15l: o retângulo do brilho do pilar, em relação ao pilar
ALFA_BRILHO = 90           # J.15l: transparência do brilho (0–255)
ALFA_BRILHO_TITULO = 255  # 11/11/2026 18h27: a caixa em volta do título (IU.F88, 14/12: cheia como no TQS)
# IU.F88 (14/12/2026, referência do TQS enviada pelo Eng. Rodrigo): o quadrado do pilar é branco e quase cheio no fundo
# escuro (petróleo no claro); substitui o ciano de 11/11/2026 19h17
COR_BRILHO_PILAR = "#FFFFFF"
ALFA_BRILHO_PILAR = 235   # transparência do quadrado do pilar (0–255)
LADO_MIN_BRILHO_PILAR_PX = 6   # IU.F88: no zoom do edifício inteiro, o quadrado não some (pilar de poucos pixels)
RAIO_APOIO = 3.5          # J.15b: raio do símbolo de apoio, em unidades de anotação (era 6)
NIVEL_HACHURA_CLARA = 11      # cinza da hachura clara no modelador (o nível da hachura do pilar até 22/11/2026)
CHAVES_DO_ESQUEMA = {"vizinho": ("Vizinho", "linha"), "eixo": ("Viga", "eixo"), "texto": ("Texto", "texto"),
                     "titulo": ("Pilar", "titulo"), "nivel": ("Nível", "simbolo"), "apoio": ("Viga", "apoio"),
                     "apoio_circulo": ("Viga", "apoio"), "dim_pilar": ("Pilar", "dimensao"),
                     "morre": ("Pilar", "morre"), "hachura": ("Pilar", "hachura_continua"),
                     "hachura_clara": ("Pilar", "hachura_continua")}
# figura → (parte do contorno, parte do preenchimento)
PARTES_DA_FIGURA = {"Pilar": ("contorno", "preenchimento"), "Viga": ("face", "preenchimento"),
                    "Laje": ("contorno", "preenchimento"), "Abertura": ("contorno", ""), "Bordo": ("linha", ""),
                    "Escada": ("contorno", ""), "Muro": ("contorno", "preenchimento"),
                    "Parede": ("contorno", "preenchimento"),     # PS.3b
                    "Cubeta": ("contorno", ""),                  # P.14
                    "Bloco": ("contorno", "preenchimento"),
                    "Cortina": ("contorno", "preenchimento"),   # P.6h1: viga de coroamento sobre as estacas
                    "Sondagem": ("contorno", "preenchimento")}  # P.17f: furo de sondagem
# 21/11/2026 (Eng. Rodrigo): sapata no modo de plotagem (faces em dois cinzas e hachura de concreto, mm de papel)
# (07/12/2026 21h11 Rodrigo: «um pouco mais clara»; eram #C8C8C8 e #8C8C8C)
CINZA_FACE_SAPATA = {"clara": "#DCDCDC", "escura": "#B4B4B4"}   # cinzas neutros: a plotagem
#                                                                     troca por branco o que tem saturação
COR_CONCRETO = "#6E6E6E"   # 07/12/2026 21h11 (Rodrigo: mais clara; era #3C3C3C)
PASSO_CONCRETO_MM, TRIANGULO_CONCRETO_MM, PONTO_CONCRETO_MM = 3.0, 1.0, 0.12
BRANCO_PILAR_NASCE = "#FFFFFF"   # pedido de 11/11/2026: o pilar que nasce fica branco opaco nos dois fundos
ESPACAMENTO_HACHURA = 0.07     # m entre as linhas da hachura do pilar que continua (escala com o desenho)


def _detalhes(figura: pl.Figura, sem_cantos: bool = False) -> QPainterPath:
    """Hachura do pilar que continua e traços dos cantos do pilar que nasce (legenda do TQS); não pegam clique.
    `sem_cantos` (21/11/2026): pilar que nasce na fundação, no modo de plotagem, sem os traços a 45°."""
    caminho = QPainterPath()
    segmentos = []
    if figura.preenchimento == "hachura":
        for anel in figura.contornos:
            segmentos += pl.linhas_hachura(anel, ESPACAMENTO_HACHURA)
    if figura.tracos_nos_cantos and not sem_cantos:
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
# 21/11/2026 23h12 (figura do Eng. Rodrigo): o triângulo vai da ponta (8,11 − 8,11 = 0) a 2,86 mm dela, com contorno e
# hachura de linhas paralelas à linha de corte a cada 0,27 mm (era cheio, de 0,03 a 2,75)
SIMBOLO_CORTE_MM = {"trecho": 8.11, "tri_ini": 5.25, "tri_fim": 8.11, "tri_altura": 2.73, "letra": 3.1,
                    "texto": 2.67, "folga_letra": 0.67, "passo_hachura": 0.27}

ITENS_DO_CORTE = ("corte", "interrupcao", "escopo_corte", "linha_corte", "titulo_corte", "vista_corte", "nivel_corte",
                  "seta_corte")


# P.1b: as funções de item da seleção estão no núcleo (estructo_ui.desenho2d.selecao)
_pai_do_item, _caminho_cruza, _descendentes = sel.pai_do_item, sel.caminho_cruza, sel.descendentes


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


ESPESSURA_TITULO_MM = 0.30      # 21/11/2026 23h (Eng. Rodrigo): traço dos títulos na plotagem
ESPESSURA_DIMENSAO_MM = 0.20    # e o das dimensões
FOLGA_ROTULO_PILAR_MM = 1.2     # 21/11/2026 23h29: do rótulo da fundação ao do pilar que nasce nela (plotagem)


def _caneta_1px(cor) -> QPen:
    """Caneta de 1 px na tela (cosmética: não engrossa com o zoom nem com a escala da anotação)."""
    caneta = QPen(QColor(cor), 1.0)
    caneta.setCosmetic(True)
    return caneta


class _ItemTraco(QGraphicsPathItem):
    """Linha do corte (escopo, vista, nível...): o clique pega só o traço. O padrão do Qt fecha o caminho e pega a área
    de dentro, e a caixa de escopo roubava o clique dos elementos dentro dela (Eng. Rodrigo, 22/11/2026)."""

    def shape(self) -> QPainterPath:  # noqa: D102
        tracador = QPainterPathStroker()
        tracador.setWidth(1e-4)
        return tracador.createStroke(self.path())


class CenaPlanta(QGraphicsScene):
    """Cena da planta que anota, em `gravados`, os itens de cima postos por `addItem` (MS.2, 11/12/2026): o redesenho
    por partes sabe quais itens são de cada figura e tira os que não ficam (o `clear` do Qt tirava tudo)."""

    placa = None        # M1c (ADR-0018): a `CenaNaPlaca` que acompanha esta cena, com a placa de vídeo ligada
    cubetas = None      # IU.F131: as cubetas pintadas juntas por laje (`cubetas_juntas.EstadoCubetas`)

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.gravados: list | None = None

    def addItem(self, item) -> None:  # noqa: N802 (nome do Qt)
        super().addItem(item)
        if self.placa is not None:
            self.placa.posto(item)
        gravados = self.gravados
        if gravados is not None:
            gravados.append(item)

    def removeItem(self, item) -> None:  # noqa: N802 (nome do Qt)
        if self.cubetas is not None:
            self.cubetas.tirado(item)
        placa = self.placa
        if placa is None:
            super().removeItem(item)
            return
        placa.antes_de_tirar(item)            # o `changed` não traz a caixa de quem sai (ver CenaNaPlaca)
        try:
            super().removeItem(item)
        finally:
            placa.depois_de_tirar()

    def event(self, evento) -> bool:  # noqa: D102
        placa = self.placa
        if placa is None or evento.type() != QEvent.Type.MetaCall:
            return super().event(evento)
        placa.ligar_aviso()                     # ver CenaNaPlaca.__init__: o aviso só fica ligado aqui
        try:
            return super().event(evento)
        finally:
            placa.desligar_aviso()

    def clear(self) -> None:  # noqa: D102
        if self.placa is not None:
            self.placa.refazer_tudo()
        self.cubetas = None                     # IU.F131: as cubetas saem com a cena
        super().clear()


class _ItemFigura(QGraphicsPathItem):
    """Figura de um elemento. A forma do clique é só a área dos anéis: o padrão do Qt soma a largura da caneta em
    unidades da cena (1 m com a caneta cosmética) e as diagonais do X."""

    def __init__(self, figura: pl.Figura) -> None:
        self._forma = _aneis(figura, com_abaixo=True)
        super().__init__(_caminho(figura))

    def shape(self) -> QPainterPath:  # noqa: D102 (nome do Qt)
        return self._forma

    def setPath(self, caminho) -> None:  # noqa: N802 (nome do Qt)
        """Caminho que sai da caixa dos anéis (nas plantas, só as linhas dos vizinhos, que voltam do Clipper
        arredondadas e passam dos anéis em até ~5e-7 m; vizinhos não são escolhidos): a diagonal da caixa unida entra na forma, ida e volta, sem área (o clique dentro não muda) e
        a caixa do Qt é a união, como antes."""
        caixa = caminho.boundingRect()
        if not self._forma.controlPointRect().contains(caixa):
            uniao = caixa.united(self._forma.boundingRect())
            forma = QPainterPath(self._forma)
            forma.moveTo(uniao.topLeft())
            forma.lineTo(uniao.bottomRight())
            forma.lineTo(uniao.topLeft())
            self._forma = forma
        super().setPath(caminho)

    # IU.F129 (16/12/2026): sem `boundingRect` em Python. O Qt pede a caixa a cada item em cada pintura; a resposta em
    # Python (mesmo guardada, IU.F91) custava a ida ao Python por item: ~10 ms na repintura inteira do LAZER da OBRA-7
    # (3.284 cubetas). A do QGraphicsPathItem fica guardada no C++ e, com caneta, é a caixa de `shape()` (os anéis, que
    # contêm o caminho: a mesma caixa de antes, conferida item a item); refeita quando muda o caminho ou a caneta.
    # Sem caneta, o Qt usa a caixa do caminho: o pilar com variação de seção (a de baixo só na forma) é
    # `_ItemFiguraAbaixo`, que segue com a caixa em Python (poucos itens).


class _ItemFiguraAbaixo(_ItemFigura):
    """Pilar que passa com variação de seção: a seção de baixo está na forma do clique e não no caminho; sem caneta
    (estado «formas» com o contorno do pilar oculto), a caixa do Qt seria só a do caminho. A caixa fica em Python, a
    união do caminho com a forma (a regra do IU.F91)."""

    def __init__(self, figura: pl.Figura) -> None:
        super().__init__(figura)
        self._caixa = self.path().boundingRect().united(self._forma.boundingRect())

    def setPath(self, caminho) -> None:  # noqa: N802 (nome do Qt)
        super().setPath(caminho)
        self._caixa = caminho.boundingRect().united(self._forma.boundingRect())

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._caixa


def item_da_figura(figura: pl.Figura) -> _ItemFigura:
    """IU.F129: o item da figura (com a caixa em Python só no pilar com variação de seção)."""
    return _ItemFiguraAbaixo(figura) if figura.contorno_abaixo else _ItemFigura(figura)




def _tecla_transparente(evento) -> str | None:
    """Comandos transparentes do TQS V26 (Exibir › Zoom e Pan; rodada de 12/12/2026, pedido do Eng. Rodrigo em 13/12):
    F8 janela por 2 pontos, Shift+F8 janela total, Ctrl+F8 janela anterior, Alt+F8 deslocamento de janela, F11 afastar
    0,5×. O ortogonal, que estava também no F8, fica no F10 e no Shift+F10."""
    mods = evento.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier
                                 | Qt.KeyboardModifier.AltModifier)
    if evento.key() == Qt.Key.Key_F8:
        return {Qt.KeyboardModifier.NoModifier: "janela", Qt.KeyboardModifier.ShiftModifier: "total",
                Qt.KeyboardModifier.ControlModifier: "anterior", Qt.KeyboardModifier.AltModifier: "deslocar"}.get(mods)
    if evento.key() == Qt.Key.Key_F11 and mods == Qt.KeyboardModifier.NoModifier:
        return "afastar"
    return None


class _Canvas(ImagemGuardada, CanvasDesenho2D):
    """O canvas do núcleo (zoom na roda, arrasto no meio, fundo e grade) com os cliques e teclas da planta. M1a
    (12/12/2026): a planta fica numa imagem guardada e o que segue o mouse vai na camada transitória (`self.camada`,
    `desenho2d/imagem_guardada.py`)."""

    textos_no_cpp = True                        # IU.F138: os textos da planta pintados pelo C++ depois da 1ª pintura

    def __init__(self, dona: "VistaPlanta") -> None:
        super().__init__(dona)
        self._iniciar_imagem_guardada()
        self.setObjectName("plantaCanvas")

    _itens_do_pixel: dict | None = None

    def items(self, *args):  # noqa: D102 (o do Qt, com a memória do clique)
        """IU.F115 (15/12/2026, selecionar ≤ 50 ms): dentro de `uma_consulta_por_pixel` (um clique, em que a cena não
        muda), os itens de um pixel (x, y inteiros) vêm da cena uma vez só: o clique os pedia três vezes (o elemento,
        o raio do clique e o título), 3 a 5 ms cada na OBRA-7 (a forma de cada item que encosta no pixel)."""
        memo = self._itens_do_pixel
        if memo is None or len(args) != 2 or not all(isinstance(a, int) for a in args):
            return super().items(*args)
        achado = memo.get(args)
        if achado is None:
            achado = memo[args] = super().items(*args)
        return list(achado)

    def uma_consulta_por_pixel(self):
        """Bloco em que a cena não muda: `items(x, y)` do mesmo pixel é consultado uma vez (aninhado usa o de fora)."""
        import contextlib

        @contextlib.contextmanager
        def bloco():
            if self._itens_do_pixel is not None:
                yield
                return
            self._itens_do_pixel = {}
            try:
                yield
            finally:
                self._itens_do_pixel = None
        return bloco()

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.dona.cursor_na_planta = False         # Mover pelo ribbon ou pelo 3D: prende pelo centro da seleção
        self.dona.apagar_brilho()                  # J.15l: o mouse saiu, o brilho some
        super().leaveEvent(evento)

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        self.pixel_do_mouse = (round(evento.position().x()), round(evento.position().y()))   # IU.F115
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.comecar_arrasto(evento.position())
        elif evento.button() == Qt.MouseButton.LeftButton:
            # Ctrl ou Shift somam à seleção (Shift: pedido de 11/11/2026 18h38, viga entre dois pilares)
            mods = evento.modifiers()
            ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            self.dona.clique(evento.position(), ctrl or bool(mods & Qt.KeyboardModifier.ShiftModifier), ctrl)
        elif evento.button() == Qt.MouseButton.RightButton:
            self.dona.botao_direito(evento.position(), evento.globalPosition().toPoint())
        evento.accept()

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        self.pixel_do_mouse = (round(evento.position().x()), round(evento.position().y()))   # IU.F115
        if self.dona._arrasto_rotulo is not None:
            self.dona.arrastar_rotulo(evento.position())
        elif self.dona._arrasto_corte is not None:
            self.dona.arrastar_grip_corte(evento.position())
        elif self.dona._arrasto_vertice is not None:
            self.dona.arrastar_vertice(evento.position())
        elif self.dona._caixa is not None:
            self.dona.arrastar_caixa(evento.position())
        elif self._arrasto is not None:
            self.continuar_arrasto(evento.position())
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
            self.terminar_arrasto()
        evento.accept()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.dona.enquadrar()
        elif evento.button() == Qt.MouseButton.LeftButton and self.dona.comando is None:
            # pedido de 10/11/2026: dois cliques no vazio maximizam a vista; num elemento, abrem as propriedades
            self.dona.duploClique.emit(self.dona.elemento_em(evento.position()))
        evento.accept()

    def event(self, evento) -> bool:  # noqa: D102
        # 13/12/2026: na planta, o F11 é o Afastar transparente do TQS (fora dela continua a área máxima)
        if evento.type() == QEvent.Type.ShortcutOverride and _tecla_transparente(evento) is not None:
            evento.accept()
            return True
        return super().event(evento)

    def _tecla_da_entrada_escondida(self, evento) -> bool:
        """MA.1: numa janela estreita a entrada de distância vai para o «»» da barra e não recebe o foco. O valor já
        começado na planta continua nela: o «;», o «<», o Backspace e o Enter chegavam à planta, e o Enter encerrava
        o comando em vez de confirmar o ponto."""
        entrada = self.dona.entrada
        if entrada.isVisible() or not entrada.text():
            return False
        if evento.key() == Qt.Key.Key_Escape:
            entrada.clear()                             # e segue: o Esc também cancela o comando
            return False
        texto = evento.text()
        if evento.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Backspace) \
                and not (texto and (texto[0].isdigit() or texto[0] in "@#-+.,;<")):
            return False
        QCoreApplication.sendEvent(entrada, evento)
        return True

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        transparente = _tecla_transparente(evento)
        if transparente is not None:
            self.dona.comando_transparente(transparente)
        elif self._tecla_da_entrada_escondida(evento):
            pass
        elif evento.key() == Qt.Key.Key_F10:
            self.dona.alternar_ortogonal()              # F10 (e Shift+F10 na janela): o ortogonal
        elif evento.key() == Qt.Key.Key_Escape:
            self.dona.cancelar()
        elif (evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.dona.comando in ("escada", "rampa", "pilar_inclinado")
              and self.dona.fluxo_escada is not None):
            self.dona.fluxo_escada("direito", None)     # K.10h: Enter faz o mesmo que o botão direito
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
