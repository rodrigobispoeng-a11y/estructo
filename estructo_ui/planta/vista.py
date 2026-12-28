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
- Snaps (ponto, interseção, perpendicular, ortogonal) com marcador; F10 (ou Shift+F10) liga e desliga o ortogonal, que
  trava em 0° e 90° ou, com o Sistema local do rodapé, no ângulo do usuário e nesse ângulo + 90°. Nos comandos que
  pedem ponto, digitar um número (distância), "x;y" (J.15f: a partir do ponto de referência ou do ponto base;
  "@dx;dy" é sinônimo), "#x;y" (absoluta) ou "r<ângulo" dá o ponto.

Item 10b da revisão de otimização (27/11/2026): o topo do arquivo foi para `planta/comum.py` (reexportado aqui) e as
seções da `VistaPlanta` para mixins (`desenho`, `selecao`, `cursor`, `lancamento`, `cargas`, `temporarias`,
`enchimentos`), sem mudança de texto. Aqui ficam os sinais, o início da classe, Enquadrar, a prévia da IA e a caixa
de seleção.
"""
from __future__ import annotations


from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QPolygonF, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem,
                               QGraphicsSimpleTextItem, QGraphicsTextItem,
                               QLabel, QLineEdit, QMenu, QToolBar, QToolButton, QVBoxLayout, QWidget)

from estructo import planta as pl
from estructo_ui.desenho2d.anotacoes import (CHAMADA_MM, ESTILOS_HACHURA, FOLGA_NOTA_MM, NUVEM_MM,  # noqa: F401
                                             PADROES_BORDA, SETA_INCLINACAO_MM, SIMBOLO_NIVEL_MM,
                                             SIMBOLO_NIVEL_PLANTA_MM, TEXTO_NOTA, TITULO_PLANTA_MM, caminho_da_cota)
from estructo_ui.cota_direta import CotaDireta
from estructo_ui.desenho2d import selecao as sel
from estructo_ui.desenho2d.imagem_guardada import ItemCaminhoCamada, ItemRetanguloCamada, ItemTextoCamada
from estructo_ui.desenho2d.vista import ESCALA_MAX, ESCALA_MIN, CanvasDesenho2D, VistaDesenho2D  # noqa: F401
from estructo.geometria import snaps as sn
from estructo.estilo_planta import EstiloPlanta
from estructo_ui.tema import CORES


from estructo_ui.planta.comum import (  # noqa: F401  (reexportados: testes e outras telas importam daqui)
    COMANDOS_DESENHO, COMANDOS_QUE_CONCLUEM, COMANDOS_ANOTACAO, COMANDOS_VOLUMETRIA, COMANDOS_COTA, COMANDOS_COM_PARTE,
    LINHAS_EIXO_MM, SNAPS_PADRAO, RAIO_CLIQUE_PX, RAIO_SNAP_PX, RAIO_IMA_PX, RAIO_CANTO_PX,
    TIPOS_COM_GRIP, GRIP_PX, MARCADOR_CONSISTENCIA_PX, MARGEM_CENA, Z, Z_VIZINHO,
    Z_ROTULO, Z_MARCADOR, COR_PREVIA_IA, COR_PREVIA_IA_APAGADO, CORES_CARGAS, _CORES,
    el_escada_largura, RAIO_CANTO_CUBETA, _poligono_arredondado, _aneis, FOLGA_TITULO_VIGA, FATOR_BRILHO_PILAR,
    ALFA_BRILHO, ALFA_BRILHO_TITULO, COR_BRILHO_PILAR, ALFA_BRILHO_PILAR, RAIO_APOIO, NIVEL_HACHURA_CLARA,
    CHAVES_DO_ESQUEMA, PARTES_DA_FIGURA, CINZA_FACE_SAPATA, COR_CONCRETO, PASSO_CONCRETO_MM, TRIANGULO_CONCRETO_MM,
    PONTO_CONCRETO_MM, BRANCO_PILAR_NASCE, ESPACAMENTO_HACHURA, _detalhes, _caminho, _marcador,
    _misturar, LADO_PONTO_FIXO_MM, _triangulo_do_canto, SIMBOLO_CORTE_MM, ITENS_DO_CORTE, _pai_do_item,
    _caminho_cruza, _descendentes, _ident_do_item, TEXTO_NIVEL_X, FOLGA_TRACO_NIVEL, _simbolo_de_nivel,
    ESPESSURA_TITULO_MM, ESPESSURA_DIMENSAO_MM, FOLGA_ROTULO_PILAR_MM, _caneta_1px, _ItemTraco, _ItemFigura,
    _Canvas, CenaPlanta)
from estructo_ui.planta.adiado import RedesenhoAdiadoMixin
from estructo_ui.planta.cenas import CenasGuardadasMixin
from estructo_ui.planta.desenho import DesenhoPlantaMixin
from estructo_ui.planta.selecao import SelecaoGripsMixin
from estructo_ui.planta.cursor import CursorSnapsMixin
from estructo_ui.planta.lancamento import LancamentoDesenhosMixin
from estructo_ui.planta.cargas import CargasPlantaMixin
from estructo_ui.planta.temporarias import LinhasTemporariasMixin
from estructo_ui.planta.enchimentos import EnchimentosMixin


class VistaPlanta(RedesenhoAdiadoMixin, EnchimentosMixin, LinhasTemporariasMixin, CargasPlantaMixin, LancamentoDesenhosMixin,
                  CursorSnapsMixin, SelecaoGripsMixin, CenasGuardadasMixin, DesenhoPlantaMixin, VistaDesenho2D):
    # estilos do desenho da planta do projeto aberto (a janela principal atualiza, como o Vista3D.estilo_projeto)
    estilo_projeto: EstiloPlanta = EstiloPlanta()
    fundo_fixo: str | None = None            # 29/11/2026: cor fixa do fundo (a prévia da janela principal é preta)
    z_temporarias = Z_MARCADOR - 1           # linhas temporárias logo abaixo dos marcadores (núcleo, P.1d2)
    z_anotacao = Z_ROTULO                    # anotações (núcleo, P.1e1)
    z_hachura = Z["Laje"] + 0.5              # hachura por baixo das vigas, pilares e textos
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
    comprimentoPedido = Signal(str, float, bool)   # IU.TM3: ID da viga, comprimento (m) e se anda a ponta inicial
    textoMultiplicado = Signal(str, float)    # J.15m: valor digitado no grip de escala do texto (2 = 2x)
    verticeMovido = Signal(str, int, object)  # grip no vértice (09/11/2026): ID do pilar/viga, índice e ponto novo (m)
    rotuloMovido = Signal(str, object)        # grip do título: ID da viga e o deslocamento novo (m) ou None (automático)
    pontoClicado = Signal(float, float)       # ponto (m) depois dos snaps, para os comandos de lançamento (J.2)
    origemEscolhida = Signal(float, float)    # J.19c: o ponto conhecido (interno) da Transformação global
    elementoLancado = Signal(str, object)     # J.2: "Pilar" com [ponto] ou "Viga" com os pontos do eixo (m)
    teclaLancamento = Signal(str)             # J.2: F2 (ponto de inserção ou alinhamento) e F4 (gira o pilar 90°)
    encontroClicado = Signal(object, str, str)   # J.2c: (ponto, id_a, id_b) do encontro de vigas escolhido
    escNoSelecionar = Signal()                # Esc no Selecionar (18h38: encerra a viga entre dois pilares)
    confirma_selecao = False                  # Q.2b4: a janela espera seleção; o botão direito confirma (sem menu)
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
    enchimentoConcluido = Signal(object)      # P.14: IDs das lajes escolhidas no Distribuir (Enter ou botão direito)
    cubetaPedida = Signal(float, float)       # P.14: ponto (m) do clique no Inserir cubeta
    justapostasPedidas = Signal(float, float, float, float)   # P.14e: linha (m) das vigotas justapostas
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
        self.lajes_enchimento: list[str] = []     # P.14: lajes escolhidas no Distribuir enchimentos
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
        # 13/12/2026 (TQS V26, «Trecho 3» do Modelador): o trecho da viga escolhido pela face, (id, índice) ou None, e
        # o realce dele por cima da viga selecionada
        self.trecho_escolhido: tuple[str, int] | None = None
        self._trecho_no_clique: int | None = None
        self.realce_trecho = QGraphicsPathItem()
        self.realce_trecho.setZValue(Z_MARCADOR - 1)
        self.realce_trecho.setData(1, "realce_trecho")
        self.realce_trecho.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.realce_trecho.setVisible(False)
        # comandos transparentes (F8, Alt+F8): {"tipo": "janela" | "deslocar", "pontos": [...]} enquanto esperam cliques
        self.transparente: dict | None = None
        self.vistas_anteriores: list = []               # Ctrl+F8: o zoom antes de cada comando transparente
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

        self.cena = CenaPlanta(self)          # MS.2: anota os itens de cada parte do desenho
        self.canvas = _Canvas(self)
        self.canvas.setScene(self.cena)
        from estructo_ui.desenho2d import placa
        if placa.ligada():                    # M1c (ADR-0018): planta pela placa de vídeo, só com a chave ligada
            placa.ligar(self.canvas)
        coluna.addWidget(self.canvas, 1)
        # 20/12/2026 (Eng. Rodrigo, inserção por coordenadas): a entrada fica na barra da janela e some no «»
        # quando a barra de opções do lançamento ocupa a largura; o que se digita aparece junto ao ponteiro (como a
        # entrada dinâmica dos CADs), num quadro sobre a planta, enquanto houver texto
        self.eco_entrada = QLabel(self.canvas.viewport())
        self.eco_entrada.setObjectName("plantaEcoEntrada")
        self.eco_entrada.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        from estructo_ui.tema.qt import pintar
        pintar(self.eco_entrada, lambda: f"QLabel#plantaEcoEntrada {{ background: {CORES.fundo_campo};"
                                         f" color: {CORES.texto}; border: 1px solid {CORES.petroleo};"
                                         " padding: 2px 6px; }")
        self.eco_entrada.setVisible(False)
        self.entrada.textChanged.connect(self._mostrar_eco_entrada)
        self.cota_direta = CotaDireta(self.canvas.viewport(), "coordenada", 1)      # IU.TM3: o comprimento da viga escolhida
        self.cota_direta.aplicada.connect(self.comprimentoPedido)
        self.cota_direta.pontaMudou.connect(self._marcar_ponta_da_cota)
        self.cota_ligada = True
        for rolagem in (self.canvas.horizontalScrollBar(), self.canvas.verticalScrollBar()):
            rolagem.valueChanged.connect(self._por_a_cota_direta)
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
        self.botao_cota = menu_exibir.addAction("Cota da viga escolhida")
        self.botao_cota.setObjectName("plantaCotaDireta")
        self.botao_cota.setToolTip("O comprimento da viga escolhida, sobre a planta: clique nele para digitar outro")
        self.botao_cota.setCheckable(True)
        self.botao_cota.setChecked(True)
        self.botao_cota.toggled.connect(self.ligar_cota_direta)
        # pedidos de 11/11/2026 10h02 e 10h16: parâmetros de visualização como os do TQS (o que aparece nesta vista)
        self.botao_parametros = menu_exibir.addAction("Parâmetros de visualização…")
        self.botao_parametros.setObjectName("plantaParametrosVisualizacao")
        self.botao_parametros.setToolTip("O que aparece nesta planta: faces, títulos, eixos, nós, cotas... com os "
                                         "grupos Modelo, Fôrmas, Verificação, Predefinido 1 e Predefinido 2")
        self.botao_parametros.triggered.connect(lambda: self.parametrosPedidos.emit())
        self.botao_exibir.setMenu(menu_exibir)
        expandir_ao_passar.ligar(self.botao_exibir)
        self.rodape.addWidget(self.botao_exibir)
        # R.12: cores pelo aproveitamento; aparece quando a janela principal liga a planta aos resultados
        self.botao_mapa = QToolButton()
        self.botao_mapa.setText("Aproveitamento")
        self.botao_mapa.setObjectName("plantaMapa")
        self.botao_mapa.setCheckable(True)
        self.botao_mapa.setToolTip("Colorir os elementos pelo aproveitamento ou pela situação do último processamento, ou as peças de aço pelo lote ou pela fase")
        self._acao_mapa = self.rodape.addWidget(self.botao_mapa)
        self._acao_mapa.setVisible(False)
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
        # 21/11/2026 (Eng. Rodrigo): o Ortogonal já está nas capturas da barra de estado; aqui fica só o estado (oculto)
        self.rodape.addWidget(self.botao_ortogonal).setVisible(False)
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
        self.marcador = ItemCaminhoCamada()           # M1a: avisa a camada a cada mudança (ignora a escala)
        self.marcador.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.marcador.setZValue(Z_MARCADOR)
        self.elastico = QGraphicsPathItem()           # linha do ponto base ao cursor
        self.elastico.setZValue(Z_MARCADOR)
        # 23/11/2026 (Eng. Rodrigo): a Consistência da planta aponta o erro com uma linha elástica, como o TQS: do
        # marcador do erro ao cursor, acompanhando o mouse até o Esc
        self.linha_erro = QGraphicsPathItem()
        self.linha_erro.setZValue(Z_MARCADOR)
        self.linha_erro.setData(1, "linha_erro")
        self.linha_erro.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.alvo_erro: tuple[float, float] | None = None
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
        # 13/12/2026 (Eng. Rodrigo): a chamada em inserção — linha elástica, ponta, letras (contínuo) e a caixa onde
        # o texto vai ficar (tracejada); nas cotas, o número da medida junto da linha presa ao mouse
        self.previa_chamada = QGraphicsPathItem()
        self.previa_chamada.setZValue(Z_MARCADOR)
        self.previa_chamada.setData(1, "previa_chamada")
        self.previa_chamada.setVisible(False)
        self.previa_cheia = QGraphicsPathItem()          # a seta cheia (ou o ponto) da chamada em inserção
        self.previa_cheia.setZValue(Z_MARCADOR)
        self.previa_cheia.setData(1, "previa_cheia")
        self.previa_cheia.setPen(QPen(Qt.PenStyle.NoPen))
        self.previa_cheia.setVisible(False)
        self.previa_caixa = QGraphicsPathItem()
        self.previa_caixa.setZValue(Z_MARCADOR)
        self.previa_caixa.setData(1, "previa_caixa")
        self.previa_caixa.setVisible(False)
        self.previa_texto = ItemTextoCamada()           # J.2e: "h=12" da laje junto do cursor
        self.previa_texto.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        # M.2b2 (ADR-0008, 4): prévia fantasma da proposta da IA selecionada no painel (tracejada; apagados em vermelho)
        self.previa_ia = QGraphicsPathItem()
        self.previa_ia_apagados = QGraphicsPathItem()
        # o que some também se distingue sem a cor: traço pontilhado e hachura diagonal (o novo é tracejado e cheio)
        for item, cor, nome, traco, padrao in (
                (self.previa_ia, COR_PREVIA_IA, "previa_ia", Qt.PenStyle.DashLine, Qt.BrushStyle.SolidPattern),
                (self.previa_ia_apagados, COR_PREVIA_IA_APAGADO, "previa_ia_apagados", Qt.PenStyle.DotLine,
                 Qt.BrushStyle.BDiagPattern)):
            caneta = QPen(QColor(cor), 2.0, traco)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            fundo = QColor(cor)
            fundo.setAlpha(40 if padrao == Qt.BrushStyle.SolidPattern else 160)
            item.setBrush(QBrush(fundo, padrao))
            item.setZValue(Z_MARCADOR - 0.25)
            item.setData(1, nome)
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            item.setVisible(False)
        self.dados_previa_ia = None
        # pedido de 09/11/2026 22h32: DIST, DX, DY e ANG junto ao ponteiro, do ponto de referência ao cursor
        self.leitura = ItemRetanguloCamada()
        self.leitura.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.leitura.setZValue(Z_MARCADOR + 1)
        self.leitura.setData(1, "leitura")
        self.leitura_texto = ItemTextoCamada(self.leitura)
        self.leitura.setVisible(False)
        # pedido de 09/11/2026 22h27: teclas auxiliares no comando (M: ponto médio de dois cliques; A ou F: ponto de
        # referência para a distância e o @dx;dy digitados)
        self.auxiliar: str | None = None              # "medio" ou "referencia" enquanto espera os cliques
        self.pontos_auxiliares: list = []             # o primeiro clique do ponto médio
        self.referencia: tuple[float, float] | None = None
        # pedido de 09/11/2026 22h35/22h36: linhas de construção do comando Linha (L); somem no zoom ou quando outro
        # comando termina; não vão para o modelo, mas dão snap enquanto aparecem
        # J.3g (aba Desenho): pontos notáveis das formas temporárias (centro, quadrantes) para os snaps (no núcleo,
        # P.1d2), os cliques da forma em andamento e o número de lados do polígono
        self._iniciar_temporarias()
        self.cliques_forma: list[tuple[float, float]] = []
        self.lados_poligono = 6
        self.previa_texto.setZValue(Z_MARCADOR)
        self.previa_texto.setVisible(False)
        # M1a (12/12/2026): o que segue o mouse (prévias, caixa, elástico, marcador, leitura) fica na camada
        # transitória, pintada por cima da imagem guardada da planta (mexer nela não repinta a planta). Ficam na cena
        # da planta os grips (pequenos) e o brilho (por baixo das linhas, pela ordem Z)
        for item in self.itens_da_camada():
            self.canvas.camada.addItem(item)
        self.lancamento: dict | None = None           # J.2: tipo e opções do elemento a lançar
        self.fonte_lancamento = None                  # J.2: função que devolve as opções atuais (barra de opções)
        self.pontos_viga: list[tuple[float, float]] = []
        # K.10h: lançamento da escada pela janela inicial; a janela principal conduz os passos (clique, direito)
        self.fluxo_escada = None
        self.forma_da_rampa = lambda pontos, cursor: [*pontos, cursor]     # VI.10e7: a janela troca no lançamento
        self.vazio_escolhido = None                   # J.2e: painel vazio escolhido para a laje
        self.fase_laje = "vazio"                      # J.2e: "vazio" (escolher) ou "titulo" (posicionar o título)
        # P.16a: modo da aba «Colocar laje»: "auto" (clique no vazio escolhe, fora começa o contorno), "ponto" (só o
        # vazio), "contorno" (todo clique é vértice, mesmo dentro de um vazio) ou "retangulo" (dois cantos opostos)
        self.modo_laje = "auto"
        self.modo_viga = "linha"                      # P.16b: "linha" (Enter conclui) ou "cadeia" (cada trecho é uma viga)
        self.moveis: list = []                        # J.2d: contornos que acompanham o cursor (Mover, Colar)
        self.caixa_cruzamento: tuple | None = None    # Estender: a última caixa da direita para a esquerda (m)
        self.ids_da_caixa: frozenset = frozenset()    # o que essa caixa pegou: outra seleção invalida a caixa
        self.base_moveis: tuple[float, float] | None = None
        self._escala = 40.0
        self.escala_vista = pl.ESCALA_VISTA_PADRAO     # N de 1:N: tamanho das anotações (hipótese D-32)
        self.canvas.setTransform(self.canvas.transform().fromScale(self._escala, -self._escala))
        self._mostrar_escala()

    def mostrar_botao_do_mapa(self) -> None:
        self._acao_mapa.setVisible(True)

    def itens_da_camada(self) -> tuple:
        """M1a: itens da camada transitória (fora da cena da planta: não vão ao DXF, à folha nem ao Enquadrar)."""
        return (self.marcador, self.elastico, self.linha_erro, self.previa, self.previa_faixa, self.previa_texto,
                self.previa_chamada, self.previa_caixa, self.previa_cheia,
                self.previa_ia, self.previa_ia_apagados, self.caixa_selecao, self.leitura, self.realce_trecho)

    def chave_do_fundo(self) -> tuple:
        """M1a: o que muda o fundo pintado (cor, grade, eixos da origem); mudou, a imagem guardada é refeita."""
        return (self.fundo_pintado().rgba(), self.grade_ligada, bool(self.modo_plotagem),
                getattr(self, "eixos_ligados", True), self.fundo_escuro)

    def fundo_pintado(self) -> QColor:
        if self.modo_plotagem:
            return QColor("#FFFFFF")
        if self.fundo_fixo:
            return QColor(self.fundo_fixo)
        return QColor(CORES.fundo_vista_escuro if self.fundo_escuro else CORES.fundo_vista)

    # --- Enquadrar: o que entra na caixa (zoom, arrasto, escala 1:N e grade estão no núcleo, estructo_ui.desenho2d) --
    def _caixa_total(self) -> tuple[float, float, float, float]:
        """Caixa das figuras da planta mais a dos cortes desenhados fora dela (pavimento inteiro, abaixo)."""
        caixa = self._caixa_das_figuras() or (0.0, 0.0, 10.0, 10.0)
        fora = self.caixa_cortes
        if fora is None or fora.isNull():
            return caixa
        return (min(caixa[0], fora.left()), min(caixa[1], fora.top()),
                max(caixa[2], fora.right()), max(caixa[3], fora.bottom()))

    # --- M.2b2: prévia da proposta da IA ----------------------------------------------------------
    def definir_previa_ia(self, previa) -> None:
        """`estructo.mcp.previa.PreviaProposta` ou None (tira a prévia)."""
        self.dados_previa_ia = previa
        self._desenhar_previa_ia()

    def _desenhar_previa_ia(self) -> None:
        previa = self.dados_previa_ia
        for item, contornos in ((self.previa_ia, previa.contornos if previa else {}),
                                (self.previa_ia_apagados, previa.contornos_apagados if previa else {})):
            caminho = QPainterPath()
            for c in contornos.get(self.pavimento_ativo, []):
                if len(c) >= 2:
                    caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in c]))
                    caminho.closeSubpath()
            item.setPath(caminho)
            item.setVisible(not caminho.isEmpty())

    # --- caixa de seleção (pedido de 09/11/2026) -------------------------------------------------
    def _retangulo_da_caixa(self, pos) -> tuple[QRectF, bool]:
        return self.retangulo_da_caixa(self._caixa[0], pos)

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
        self.pintar_caixa(self.caixa_selecao, retangulo, janela, CORES.selecao_vista)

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
                trecho = self._trecho_no_clique
                self.trecho_escolhido = (ident, trecho) if ident and not aditivo and trecho is not None else None
                self._clique_de_selecao = True              # IU.F115: a janela deixa o painel para depois do quadro
                try:
                    self.elementoClicado.emit(ident, aditivo)
                finally:
                    self._clique_de_selecao = False
                self._mostrar_trecho()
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
            if item.data(1) != "ativo" or not item.isVisible():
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
            if sel.pega_na_caixa(sel.formas_dos_itens(itens, self.cena), retangulo, janela):
                saida.append(ident)
        return saida
