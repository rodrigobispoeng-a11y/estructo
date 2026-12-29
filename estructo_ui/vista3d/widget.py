"""Vista 3D do modelo no shell (I.3b, ADR-0005: VTK no Qt).

Barra própria: modo (pavimento isolado, vizinhos esmaecidos, edifício inteiro), vistas padrão (topo, frente, trás,
esquerda, direita, isométrica), perspectiva ou ortogonal e enquadrar. Navegação na área de desenho:
- botão esquerdo arrastado ou Shift + botão do meio: órbita em torno do alvo;
- botão do meio ou direito arrastado: pan;
- roda: zoom no ponto sob o cursor (o ponto fica parado na tela);
- cubo de orientação no canto (clique num eixo gira a vista para ele);
- clique escolhe o elemento pelo buffer de IDs (I.4), Ctrl + clique soma ou tira da seleção, clique no vazio limpa.
Comandos da barra (I.4): ocultar, isolar, mostrar tudo e transparência agem na seleção desta vista (como as vistas
temporárias do Revit); plano de corte horizontal e caixa de corte, manipuláveis na tela.

Sem OpenGL na tela (plataforma "offscreen" do Qt nos testes) o VTK desenha fora da tela e a área mostra só um aviso;
a cena, os modos e a câmera continuam funcionando.
"""
from __future__ import annotations

import math
import os
import time
import weakref

import numpy as np
import shiboken6

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QGuiApplication
from PySide6.QtWidgets import QComboBox, QLabel, QMenu, QToolBar, QToolButton, QVBoxLayout, QWidget

from estructo.cena3d import (MODOS, NORMAL, OCULTO, CaixaCorte, Cena3D, caixa_dos_cantos, PlanoCorte, elemento_da_chave,
                             planos_do_corte, regiao_do_corte_da_planta)
from estructo.aplicacoes import caixa_da_ligacao as cx
from estructo.estilo3d import EXIBICOES, UNIFILAR, EstiloVisualizacao
from estructo.desenho import marcacao_tela as mt
from estructo.modelo.anotacoes import COR_MARCACAO, Marcacao
from estructo_ui.comandos import ATALHOS_PADRAO
from estructo_ui.observadores_vtk import soltar_na_destruicao
from estructo_ui.tema import CORES
from estructo_ui.vista3d.nomes_em_bloco import NomesEmBloco
from estructo_ui.vista3d.planos_de_corte import (COR_BORDA_PLANO, COR_PLANO, OPACIDADE_PLANO, TITULO_PLANOS,
                                                 PlanosDeCorte)
from estructo_ui.vista3d.renderer_vtk import RendererVTK

# PLA-44 (09/11/2026): Topo, Frente, Trás, Esquerda e Direita saíram da barra; o eixo de orientação no canto já
# leva a cada uma (clique no eixo ou no ponto do eixo oposto). `vista_padrao` continua para a busca e o código.
# 10/11/2026: sem o botão Isométrica (o Eng. Rodrigo: sobra, a projeção é o botão Perspectiva/Ortogonal e as vistas
# vêm do eixo de orientação)
ROTULOS_VISTAS: tuple = ()
FATOR_ZOOM = 1.15                     # por clique da roda
# seleção por área (fatia 4, 28/11/2026): janela em azul (da esquerda, só os inteiros), cruzamento em verde (da direita,
# os que tocam), como a convenção dos CAD que o Trimble segue
COR_AREA_JANELA = (0.12, 0.53, 0.90)
COR_AREA_CRUZAMENTO = (0.26, 0.63, 0.28)
OPACIDADE_AREA = 0.12
PERTO_DA_LIGACAO = 0.30               # m: da caixa à face sob o mouse; a mesa da viga na frente da chapa ainda é a ligação, a parede não
TOLERANCIA_CLIQUE = 4                 # px: soltar mais longe que isso é arrastar (órbita), não clique
COR_MEDICAO = (0xEC / 255, 0.0, 0xB6 / 255)   # magenta da paleta (pedido de 10/11/2026)
RAIO_MARCADOR_PX = 12                          # J.6: raio de clique do marcador da consistência
RAIO_VERTICE_PX = 10                   # magnetismo da medição nos vértices
LADO_MINIMO_CAIXA = 0.5               # m: caixa livre de dois cliques muito perto em x ou y
EIXOS_GLOBAIS = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
FOLGA_CAIXA = 0.05                    # caixa de corte inicial: caixa do que aparece + 5 % de cada lado


def _rgb(hexa: str) -> tuple[float, float, float]:
    hexa = hexa.lstrip("#")
    return tuple(int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4))


def tela_tem_opengl() -> bool:
    return QGuiApplication.platformName() not in ("offscreen", "minimal", "")


def zoom_no_ponto(camera, ponto, fator: float) -> None:
    """Aproxima (fator > 1) ou afasta a câmera mantendo `ponto` (no plano focal, sob o cursor) parado na tela:
    posição e alvo andam para o ponto na razão 1/fator; na ortogonal, a escala também divide por fator."""
    f = 1.0 / fator
    pos, alvo = camera.GetPosition(), camera.GetFocalPoint()
    camera.SetPosition(*(ponto[i] + (pos[i] - ponto[i]) * f for i in range(3)))
    camera.SetFocalPoint(*(ponto[i] + (alvo[i] - ponto[i]) * f for i in range(3)))
    if camera.GetParallelProjection():
        camera.SetParallelScale(camera.GetParallelScale() * f)
        # na ortogonal a distância não muda o tamanho: volta a câmera para a distância de antes
        d = [pos[i] - alvo[i] for i in range(3)]
        novo_alvo = camera.GetFocalPoint()
        camera.SetPosition(*(novo_alvo[i] + d[i] for i in range(3)))


GRAUS_POR_LARGURA = 200.0            # órbita: arrastar a largura toda gira 200° (mesma taxa do trackball do VTK)
# modos de câmera para andar no edifício (28/11/2026, como os do Trimble Connect)
MODOS_NAVEGACAO = ("olhar", "caminhar", "percurso")
GRAUS_OLHAR = 120.0                  # olhar em volta / virar: arrastar a largura toda gira 120°
METROS_POR_ALTURA = 12.0             # caminhada: arrastar a altura toda anda 12 m
PASSO_TECLA = 0.5                    # m por toque de W A S D / setas (Q e E sobem e descem no percurso)
VELOCIDADE_PERCURSO = 6.0            # m/s com o mouse no canto da tela (percurso)
GIRO_PERCURSO = 60.0                 # graus/s com o mouse no canto da tela (percurso)
INTERVALO_ANIMACAO_MS = 33           # ~30 quadros por segundo (percurso e giro contínuo)
ELEVACAO_MAXIMA = 89.0               # graus: a órbita para antes do zênite e do nadir (o prédio nunca vira)


def orbitar_turntable(camera, d_azimute: float, d_elevacao: float) -> None:
    """Órbita com o Z sempre na vertical (pedido de 09/11/2026, VIS-08): a câmera gira em torno do eixo Z que passa
    pelo alvo (azimute) e sobe ou desce no plano vertical (elevação, limitada a ±ELEVACAO_MAXIMA); a vista nunca
    rola. Ângulos em graus: azimute positivo é anti-horário visto de cima; elevação positiva sobe a câmera."""
    import math
    pos, alvo = camera.GetPosition(), camera.GetFocalPoint()
    d = [pos[i] - alvo[i] for i in range(3)]
    r = math.sqrt(sum(c * c for c in d)) or 1.0
    horizontal = math.hypot(d[0], d[1])
    if horizontal < 1e-9 * r:                       # vista de topo ou de baixo: o rumo vem do "para cima" da tela
        cima = camera.GetViewUp()
        sinal = 1.0 if d[2] > 0 else -1.0           # de cima, a câmera fica atrás do "para cima" da tela
        rumo = math.atan2(-sinal * cima[1], -sinal * cima[0]) if math.hypot(cima[0], cima[1]) > 1e-9 else 0.0
    else:
        rumo = math.atan2(d[1], d[0])
    elevacao = math.degrees(math.asin(max(-1.0, min(1.0, d[2] / r))))
    rumo += math.radians(d_azimute)
    elevacao = max(-ELEVACAO_MAXIMA, min(ELEVACAO_MAXIMA, elevacao + d_elevacao))
    e = math.radians(elevacao)
    camera.SetPosition(alvo[0] + r * math.cos(e) * math.cos(rumo),
                       alvo[1] + r * math.cos(e) * math.sin(rumo),
                       alvo[2] + r * math.sin(e))
    camera.SetViewUp(0.0, 0.0, 1.0)
    camera.OrthogonalizeViewUp()


def _dist(a, b) -> float:
    return sum((float(i) - float(j)) ** 2 for i, j in zip(a, b)) ** 0.5


DICA_PECAS_EXATAS = "Metálica: chapas, parafusos, chumbadores e nomes dos nós"
OPCOES_EXATAS = (
    ("pecas", "Chapas, parafusos e chumbadores", "Mostra os perfis cortados, as chapas, os parafusos e os chumbadores das pranchas"),
    ("nomes", "Nomes dos nós", "Mostra em cada nó e em cada base o nome do detalhe nas pranchas, como DET. 01"),
    ("soltas", "Treliças, terças e outras peças do IFC", "Mostra os perfis lidos do IFC que não são pilar nem viga do modelo"),
    ("marca", "Marca da peça escolhida", "Mostra a marca de fábrica em cima da peça de aço escolhida, como VG12"))


LONGE = 3.0


class Vista3D(PlanosDeCorte, QWidget):
    """Mostra um edifício na `Cena3D` com o `RendererVTK`."""
    cameraMudou = Signal()
    elementoClicado = Signal(str, bool)      # ID do elemento ("" = vazio) e se é Ctrl + clique
    areaEscolhida = Signal(object, bool)     # fatia 4 (28/11/2026): chaves pegas pela área e se é Ctrl (soma)
    menuPedido3d = Signal(object, object, str)   # R.15: botão direito num elemento: esta vista, posição global, elemento
    duploCliqueVazio = Signal()              # 10/11/2026: dois cliques no vazio maximizam a vista no editor
    elementoSobCursor = Signal(str)          # pré-seleção (27/11/2026): elemento sob o mouse ("" = nada)
    caixaLivreCriada = Signal()              # 28/11/2026: os 2 cliques da caixa de corte livre criaram a caixa
    exibicaoMudou = Signal(str)              # 25/12/2026: estilo de exibição (`estilo3d.EXIBICOES`)
    abrirEmJanela = Signal()                 # I.6: pedir a vista 3D em janela própria (VIS-05)
    pedirEstilos = Signal(object)            # I.6d: abrir Estilos de visualização para esta vista (VIS-07)
    selecaoMudou = Signal(object)            # G.2: seleção mostrada nesta vista (frozenset de IDs) mudou
    visibilidadeMudou = Signal()             # G.2: ocultar, isolar, mostrar tudo, cor ou transparência mudou
    escopoMudou = Signal()                   # o modo ou o pavimento ativo mudou: outros sólidos à mostra
    modeloRecarregado = Signal()             # organizador (28/11/2026): os grupos por regra se refazem
    # barra flutuante (pedido de 10/11/2026 04h54): comandos de edição do modelo pedidos à janela pelo ID do ribbon
    comandoModelo = Signal(str)
    escolha_por_peca = True                  # 28/11/2026: o clique escolhe a ocorrência (peça), como no Trimble
    # N.2b: sólido de volumetria pedido por cliques no 3D: tipo do sólido e os pontos (m, absolutos)
    volumetriaPedida = Signal(str, object)
    # estilo do projeto aberto (I.6c/I.6d): a janela principal troca ao abrir projeto e ao aplicar a caixa Estilos;
    # toda vista nova e toda remontagem usam este
    estilo_projeto = EstiloVisualizacao()

    def __init__(self, parent: QWidget | None = None, fundo_escuro: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("vista3d")
        self.na_tela = tela_tem_opengl()
        self._todas_as_caixas, self._pos_caixa = cx.SobOCursor(), None          # MET.40
        self._tempo_caixa = QTimer(self)
        self._tempo_caixa.setSingleShot(True)
        self._tempo_caixa.timeout.connect(lambda: None if self.fechada else self.apontar_caixa(*self._pos_caixa))
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.barra = QToolBar()
        self.barra.setObjectName("barraVista3d")
        self.modo = QComboBox()
        self.modo.setObjectName("modoVista3d")
        for chave, rotulo in MODOS.items():
            self.modo.addItem(rotulo, chave)
        self.modo.setCurrentIndex(list(MODOS).index("edificio"))
        self.modo.currentIndexChanged.connect(lambda _i: self.definir_modo(self.modo.currentData()))
        self.barra.addWidget(self.modo)
        self.barra.addSeparator()
        self.botoes: dict[str, QToolButton] = {}
        for chave, rotulo in ROTULOS_VISTAS:
            b = QToolButton()
            b.setText(rotulo)
            b.setObjectName(f"vista3d_{chave}")
            b.clicked.connect(lambda _c=False, k=chave: self.vista_padrao(k))
            self.barra.addWidget(b)
            self.botoes[chave] = b
        enquadrar = QToolButton()
        enquadrar.setText("Enquadrar")
        enquadrar.setObjectName("vista3d_enquadrar")
        enquadrar.clicked.connect(lambda: self.enquadrar())
        self.barra.addWidget(enquadrar)
        # PLA-40: a projeção é um botão só, que mostra a atual e alterna ao clicar
        self.ortogonal = QToolButton()
        self.ortogonal.setObjectName("vista3d_ortogonal")
        self.ortogonal.setCheckable(True)
        self.ortogonal.setToolTip("Projeção: clique para alternar entre perspectiva e ortogonal")
        self.ortogonal.toggled.connect(self.definir_ortogonal)
        self._rotular_projecao()
        self.barra.addWidget(self.ortogonal)
        self.barra.addSeparator()
        # PLA-40: Ocultar, Isolar, Mostrar tudo, Transparência e Cor num grupo de visibilidade
        self.visibilidade = QToolButton()
        self.visibilidade.setText("Visibilidade")
        self.visibilidade.setObjectName("vista3d_visibilidade")
        self.visibilidade.setToolTip("Ocultar, isolar, transparência e cor dos selecionados nesta vista")
        self.visibilidade.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu_vis = QMenu(self.visibilidade)
        self.comandos: dict[str, QAction] = {}
        for chave, rotulo, dica, acao in (
                ("ocultar", "Ocultar", "Oculta os elementos selecionados nesta vista", self.ocultar_selecao),
                ("isolar", "Isolar", "Mostra só os elementos selecionados nesta vista", self.isolar_selecao),
                ("mostrar_tudo", "Mostrar tudo", "Desfaz o ocultar e o isolar desta vista", self.mostrar_tudo),
                ("transparencia", "Transparência", "Liga ou desliga a transparência dos selecionados",
                 self.alternar_transparencia)):
            act = menu_vis.addAction(rotulo)
            act.setToolTip(dica)
            act.setObjectName(f"vista3d_{chave}")
            act.triggered.connect(lambda _c=False, f=acao: f())
            self.comandos[chave] = act
        self.cor = menu_vis.addMenu("Cor")
        self.cor.setObjectName("vista3d_cor")
        self.cor.setToolTip("Cor própria dos elementos selecionados nesta vista")
        self.cor.addAction("Escolher cor…", self.escolher_cor)
        self.cor.addAction("Cor original", lambda: self.definir_cor_selecao(None))
        self.cor.addAction("Todas as cores originais", self.limpar_cores)
        menu_vis.setToolTipsVisible(True)
        self.visibilidade.setMenu(menu_vis)
        self.barra.addWidget(self.visibilidade)
        self.estilos = QToolButton()
        self.estilos.setText("Estilos")
        self.estilos.setToolTip("Estilos de visualização: cor e transparência por tipo, dos selecionados e de todo o "
                                "modelo; preenchimento e hachura da seção cortada")
        self.estilos.setObjectName("vista3d_estilos")
        self.estilos.clicked.connect(lambda: self.pedirEstilos.emit(self))
        self.barra.addWidget(self.estilos)
        self.barra.addSeparator()
        # PLA-40: plano e caixa de corte num grupo (um exclui o outro)
        self.corte = QToolButton()
        self.corte.setText("Corte")
        self.corte.setObjectName("vista3d_corte")
        self.corte.setToolTip("Plano de corte ou caixa de corte")
        self.corte.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu_corte = QMenu(self.corte)
        # planos pré-definidos (pedido de 10/11/2026): em Z (horizontal, no topo do pavimento ativo), em X e em Y
        # (verticais, no meio do que aparece) e livre (inclinado, gira pelo manipulador)
        # 22/12/2026: o plano nasce na face clicada (`planos_de_corte`); concluído, fica só a tesoura nela
        self._iniciar_planos_de_corte()
        self.acao_corte_face = menu_corte.addAction("Plano de corte pela face")
        self.acao_corte_face.setObjectName("vista3d_corte_face")
        self.acao_corte_face.setToolTip("Clique numa face: o plano nasce nela, paralelo a X, Y ou Z quando a face está "
                                        "perto do eixo. Arraste para a frente ou para trás; a tesoura acende de novo")
        self.acao_corte_face.setCheckable(True)
        self.acao_corte_face.toggled.connect(self.definir_corte_pela_face)
        self.planos: dict[str, object] = {}
        for direcao, rotulo, dica in (
                ("Z", "Plano de corte em Z", "Corte horizontal no topo do pavimento ativo (arraste o plano para mover)"),
                ("X", "Plano de corte em X", "Corte vertical perpendicular a X, no meio do que aparece"),
                ("Y", "Plano de corte em Y", "Corte vertical perpendicular a Y, no meio do que aparece"),
                ("Livre", "Plano de corte livre", "Plano inclinado; arraste a seta para girar e o plano para mover")):
            acao = menu_corte.addAction(rotulo)
            acao.setToolTip(dica)
            acao.setObjectName("vista3d_plano_corte" if direcao == "Z" else f"vista3d_plano_corte_{direcao.lower()}")
            acao.setCheckable(True)
            acao.toggled.connect(lambda ligado, d=direcao: self.definir_plano_corte(ligado, d))
            self.planos[direcao] = acao
        self.plano_corte = self.planos["Z"]
        # o plano aceso é transparente; Concluir (Enter ou Esc) deixa só a tesoura (22/12/2026; antes, o contorno)
        self.concluir_plano_acao = menu_corte.addAction("Concluir plano (Enter)")
        self.concluir_plano_acao.setObjectName("vista3d_concluir_plano")
        self.concluir_plano_acao.triggered.connect(self.concluir_plano)
        self.concluir_plano_acao.setEnabled(False)
        self.inverter_plano_acao = menu_corte.addAction("Inverter plano")
        self.inverter_plano_acao.setObjectName("vista3d_inverter_plano")
        self.inverter_plano_acao.triggered.connect(self.inverter_plano)
        self.inverter_plano_acao.setEnabled(False)
        self.excluir_plano_acao = menu_corte.addAction("Apagar plano (Delete)")
        self.excluir_plano_acao.setObjectName("vista3d_excluir_plano")
        self.excluir_plano_acao.triggered.connect(self.excluir_plano)
        self.excluir_plano_acao.setEnabled(False)
        from PySide6.QtGui import QKeySequence, QShortcut
        for tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):    # Enter conclui o plano em edição
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            # N.2b: Enter conclui a extrusão em criação; sem ela, o plano em edição
            atalho.activated.connect(lambda: self.concluir_volumetria() or self.concluir_plano())
        self.modo_volumetria: str | None = None      # N.2b: tipo do sólido em criação pelo 3D
        self._pontos_volumetria: list[tuple[float, float, float]] = []
        self._volumetria_ativa = None                 # quem iniciou diz se o comando continua (a planta, D-103)
        self.atalho_esc_medicao = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)   # Esc conclui a medição
        self.atalho_esc_medicao.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_esc_medicao.activated.connect(lambda: self.definir_modo_medicao(None))
        self.atalho_esc_medicao.setEnabled(False)    # só com medição ativa: não disputa o Esc da janela
        # marcações da vista (27/11/2026, como as do Trimble): o arrasto do botão esquerdo desenha a marcação
        self.modo_marcacao: str | None = None
        self.cor_marcacao = COR_MARCACAO
        self.camada_marcacoes = None
        self._traco: list[tuple[float, float]] = []
        # seleção das marcações (pedido do Eng. Rodrigo de 04/12/2026: «selecionar anotações e nuvens de revisão na
        # vista 3D, para deletar, ou mudar a posição»), como na planta: clique escolhe, arrasto move (grips nos
        # pontos), Delete apaga, Esc tira a escolha, Ctrl+Z desfaz. Os atalhos só ligam quando têm o que fazer, para não
        # disputar a tecla com a janela principal e com os outros modos
        self._edicao_marcacao: dict | None = None
        # 05/12/2026: duplo clique na marcação Texto edita o texto no lugar (caixa criada no primeiro uso)
        self._clique_marcacao: tuple | None = None       # (instante, x, y, id) do último clique numa marcação
        self.editor_texto_marcacao = None
        self._texto_em_edicao: Marcacao | None = None
        self.atalho_apagar_marcacao = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self.atalho_apagar_marcacao.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_apagar_marcacao.activated.connect(self.apagar_marcacao_selecionada)
        self.atalho_apagar_marcacao.setEnabled(False)
        self.atalho_desfazer_marcacao = QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), self)
        self.atalho_desfazer_marcacao.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_desfazer_marcacao.activated.connect(self.desfazer_marcacao)
        self.atalho_desfazer_marcacao.setEnabled(False)
        self.atalho_esc_marcacao = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)   # fora da Marcação: Esc solta
        self.atalho_esc_marcacao.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_esc_marcacao.activated.connect(self.desselecionar_marcacao)
        self.atalho_esc_marcacao.setEnabled(False)
        self.atalho_esc_volumetria = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)   # N.2b: Esc cancela
        self.atalho_esc_volumetria.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_esc_volumetria.activated.connect(self.encerrar_volumetria)
        self.atalho_esc_volumetria.setEnabled(False)
        self.atalho_esc_plano = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.atalho_esc_plano.activated.connect(self._esc_do_plano)
        self.atalho_apagar_plano = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self.atalho_apagar_plano.activated.connect(self.excluir_plano)
        for atalho in (self.atalho_esc_plano, self.atalho_apagar_plano):
            atalho.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atalho.setEnabled(False)
        self.caixa_corte = menu_corte.addAction("Caixa de corte")
        self.caixa_corte.setToolTip("Caixa em volta do que aparece (arraste as faces para recortar)")
        self.caixa_corte.setObjectName("vista3d_caixa_corte")
        self.caixa_corte.setCheckable(True)
        self.caixa_corte.toggled.connect(self.definir_caixa_corte)
        # caixa de corte livre (pedido do Eng. Rodrigo de 28/11/2026 15h06 Cuiabá: «quero poder criar caixas de corte
        # de forma livre»): dois cliques no modelo dão os cantos opostos em planta; a caixa nasce com a altura do que
        # aparece e gira, além de ter as faces arrastadas (a «Caixa de corte» continua alinhada aos eixos, a do Trimble)
        self.caixa_livre = menu_corte.addAction("Caixa de corte livre (2 cliques)")
        self.caixa_livre.setToolTip("Clique em dois cantos opostos no modelo; depois arraste as faces e gire a caixa "
                                    "pelo meio dela. Enter conclui, Esc cancela o desenho.")
        self.caixa_livre.setObjectName("vista3d_caixa_livre")
        self.caixa_livre.triggered.connect(self.iniciar_caixa_livre)
        self._pontos_caixa: list | None = None          # None = fora do desenho da caixa livre
        self.atalho_esc_caixa = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.atalho_esc_caixa.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_esc_caixa.activated.connect(self.cancelar_caixa_livre)
        self.atalho_esc_caixa.setEnabled(False)
        self.corte_planta = menu_corte.addAction("Corte da planta")
        self.corte_planta.setToolTip("Corte escolhido na planta (botão direito no corte: Mostrar no 3D); "
                                     "desmarque para tirar")
        self.corte_planta.setObjectName("vista3d_corte_planta")
        self.corte_planta.setCheckable(True)
        self.corte_planta.setEnabled(False)
        self.corte_planta.toggled.connect(self._alternar_corte_planta)
        menu_corte.setToolTipsVisible(True)
        self.corte.setMenu(menu_corte)
        self.barra.addWidget(self.corte)
        # medição (pedidos de 10/11/2026 01h42–01h44): distância (perpendicular à face sob o ponteiro, ou inclinada
        # até um vértice), ponto único, ângulo e inclinação
        self.medir = QToolButton()
        self.medir.setText("Medir")
        self.medir.setObjectName("vista3d_medir")
        self.medir.setToolTip("Medir no 3D: distância, coordenadas de um ponto, ângulo e inclinação. Captura nos "
                              "vértices; na distância, de vértice a vértice, de vértice perpendicular à face, ou de "
                              "face a face ao longo do eixo X, Y ou Z; Shift mede até o ponto clicado, livre")
        self.medir.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu_medir = QMenu(self.medir)
        self.modos_medicao: dict[str, object] = {}
        for modo, dica in (("Distância", "Dois cliques; numa face, vale a perpendicular a ela; num vértice, a "
                                         "distância inclinada"),
                           ("Ponto único", "Um clique: coordenadas do ponto, em cm"),
                           ("Ângulo", "Três cliques: o vértice e um ponto em cada lado"),
                           ("Inclinação", "Dois cliques: Δz sobre a distância horizontal, em % e graus")):
            acao = menu_medir.addAction(modo)
            acao.setCheckable(True)
            acao.setToolTip(dica)
            acao.toggled.connect(lambda ligado, m=modo: self.definir_modo_medicao(m if ligado else None))
            self.modos_medicao[modo] = acao
        menu_medir.addSeparator()
        menu_medir.addAction("Limpar medições", self.limpar_medicoes).setObjectName("vista3d_limpar_medicoes")
        menu_medir.addAction("Concluir (Esc)", lambda: self.definir_modo_medicao(None))
        menu_medir.setToolTipsVisible(True)
        self.medir.setMenu(menu_medir)
        self.barra.addWidget(self.medir)
        self.modo_medicao: str | None = None
        self.medicoes: list = []
        self._pontos_medicao: list = []
        self._atores_medicao: list = []
        self._tipo_primeiro_ponto = "livre"         # J.21: "vertice", "face" ou "livre"
        self._previa_medicao = None                 # J.21: (ponto, como) sob o mouse
        self.marcadores: list = []                 # J.6: (consistencia_planta.Marcador, ponto 3D)
        self._atores_marcadores: list = []
        self._atores_rotulos: list = []
        self._chave_rotulos = None
        self.separador_em_janela = self.barra.addSeparator()
        self.em_janela = QToolButton()
        self.em_janela.setText("Janela própria")
        self.em_janela.setToolTip("Abre esta vista 3D numa janela separada (para outro monitor)")
        self.em_janela.setObjectName("vista3d_janela")
        self.em_janela.clicked.connect(self.abrirEmJanela)
        self.acao_em_janela = self.barra.addWidget(self.em_janela)     # esconder pela ação (widget da QToolBar)
        self._manipulador = None
        self._apertou_em = None
        self._pedida: frozenset[str] = frozenset()
        from estructo_ui.vista3d.simbolos import SimbolosNo3D
        self.simbolos = SimbolosNo3D(self)          # MET.41: o + de cada conjunto soldado
        coluna.addWidget(self.barra)

        self.interator = None
        self.fechada = False
        self._quadro_pendente = False      # J.7: um quadro por volta do laço de eventos
        self._suja_escondida = False       # J.7: mudou enquanto escondida; desenha ao aparecer
        self._difs_escondida: list = []    # 11/12/2026: diferenças que chegaram escondida; aplicadas ao aparecer
        if self.na_tela:
            import vtkmodules.qt
            vtkmodules.qt.PyQtImpl = "PySide6"
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
            self.interator = QVTKRenderWindowInteractor(self)
            janela = self.interator.GetRenderWindow()
            janela.SetMultiSamples(8)
            coluna.addWidget(self.interator, 1)
        else:
            from vtkmodules.vtkRenderingCore import vtkRenderWindow
            janela = vtkRenderWindow()
            janela.SetOffScreenRendering(1)
            janela.SetSize(320, 240)
            aviso = QLabel("Vista 3D sem OpenGL nesta tela (desenho fora da tela)")
            aviso.setObjectName("avisoSemOpenGL")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso, 1)
        # 05/12/2026: o widget onde o VTK desenha (no fora da tela, o aviso ocupa o lugar): ponto do VTK ↔ ponto do Qt
        self.area_desenho = self.interator if self.interator is not None else aviso
        self.janela = janela
        self.renderer = RendererVTK(janela, ssao=self.na_tela)
        self.renderer.antes_de_escolher = self._descarregar_quadro
        # MS.4 (11/12/2026, modelador sem travar): na tela, a malha nova de um lote sai noutra linha (o lote antigo
        # fica até ela chegar); fora da tela (testes, capturas) tudo como antes, na hora
        self.renderer.malhas_em_segundo_plano = self.na_tela
        self.renderer.antes_de_colher = self._concluir_recorte
        self._relogio_malhas = QTimer(self)
        self._relogio_malhas.setSingleShot(True)
        self._relogio_malhas.setInterval(self.FUNDO_DO_COMANDO_MS)
        self._relogio_malhas.timeout.connect(self._colher_malhas)
        self.cena = Cena3D(self.renderer)
        self.cena.recorte_em_segundo_plano = self.na_tela      # MS.4b: o recorte da edição também sai noutra linha
        self.cena.definir_estilo(Vista3D.estilo_projeto)
        self.definir_fundo_escuro(fundo_escuro)
        self.cubo = None
        # cubo de navegação no canto superior direito: o modelo único de todas as janelas 3D (Eng. Rodrigo,
        # 26/11/2026), também nas capturas; o clique nele não chega à órbita (observadores de prioridade alta)
        from estructo_ui.vista3d.cubo_navegacao import CuboNavegacao
        self.cubo_vistas = CuboNavegacao(janela, self.renderer.ren, self.interator, orientar=self.orientar,
                                         projecao=self.ortogonal.setChecked, enquadrar=self._enquadrar_pelo_cubo,
                                         depois=self._depois_do_cubo, widget=self.interator or self)
        self._montar_barra_flutuante()
        self._montar_barra_plano()
        if self.interator is not None:
            self._configurar_interacao()
            self.interator.Initialize()

    # --- barra flutuante (pedido do Eng. Rodrigo, 10/11/2026 04h54; grupos em 11/11/2026) ---------------------------
    # Botões só com ícone, embaixo e no meio da área de desenho (pedido de 11/11/2026 19h20: só ferramentas da vista
    # 3D; as edições do modelo saíram da barra). Os controles da vista ficam em Vista, Visibilidade, Corte e Medir, mais
    # o Enquadrar; os itens das listas são as mesmas ações (o estado marcado é um só).
    GRUPOS_VISTA = (("vista", "vistas", "Vista: modo de exibição, modelo de vista, projeção, enquadrar e janela própria"),
                    ("visibilidade", "visibilidade", "Visibilidade: ocultar, isolar, mostrar tudo, transparência, cor "
                                                     "e estilos de visualização"),
                    ("exibicao", "estilo_3d_opaco", "Estilo: faces opacas, transparente, raio X, wireframe, só as ligações opacas ou unifilar"),
                    ("corte", "plano_corte", "Corte: plano pela face, planos em Z, X, Y e livre, caixa de corte e corte da planta"),
                    ("medir", "medir", "Medir: distância, ponto único, ângulo e inclinação (Esc conclui)"))
    MARGEM_BARRA_FLUTUANTE = 14       # px da borda de baixo da área de desenho
    ATRASO_EXPANDIR_MS = 150          # J.24: o mouse que só passa pela barra não a abre
    ATRASO_RECOLHER_MS = 600          # J.24: tempo para voltar o mouse antes de a barra recolher

    def _montar_menu_vista(self) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("menuVista3d")
        menu.setToolTipsVisible(True)
        from PySide6.QtGui import QActionGroup
        grupo = QActionGroup(menu)
        self.acoes_modo: dict[str, QAction] = {}
        for k in range(self.modo.count()):
            acao = menu.addAction(self.modo.itemText(k))
            acao.setCheckable(True)
            acao.setChecked(k == self.modo.currentIndex())
            acao.triggered.connect(lambda _c=False, i=k: self.modo.setCurrentIndex(i))
            grupo.addAction(acao)
            self.acoes_modo[self.modo.itemData(k)] = acao
        self.modo.currentIndexChanged.connect(
            lambda i: self.acoes_modo[self.modo.itemData(i)].setChecked(True) if i >= 0 else None)
        self.menu_janela_vista = menu.addSeparator()       # a janela do editor põe aqui o modelo de vista e o lado
        for chave, rotulo in ROTULOS_VISTAS:
            menu.addAction(rotulo, lambda k=chave: self.vista_padrao(k))
        menu.addSeparator()
        self.acao_ortogonal = menu.addAction("Projeção ortogonal")
        self.acao_ortogonal.setObjectName("vista3d_acao_ortogonal")
        self.acao_ortogonal.setCheckable(True)
        self.acao_ortogonal.setChecked(self.ortogonal.isChecked())
        self.acao_ortogonal.toggled.connect(self.ortogonal.setChecked)
        self.ortogonal.toggled.connect(self.acao_ortogonal.setChecked)
        menu.addAction("Enquadrar tudo", lambda: self.enquadrar())
        self.acao_menu_em_janela = menu.addAction("Janela própria", self.abrirEmJanela)
        self.acao_menu_em_janela.setToolTip(self.em_janela.toolTip())
        return menu

    # --- estilo de exibição (pedidos do Eng. Rodrigo de 25/12/2026, como no Tekla) -----------------------------------
    _menu_exibicao: QMenu | None = None

    def menu_exibicao(self) -> QMenu:
        """Os estilos, com a tecla de cada um: o mesmo menu na barra flutuante e na da janela 3D."""
        if self._menu_exibicao is not None:
            return self._menu_exibicao
        from PySide6.QtGui import QActionGroup
        from estructo_ui.tema.qt import icone
        menu = self._menu_exibicao = QMenu(self)
        menu.setObjectName("menuExibicao3d")
        menu.setToolTipsVisible(True)
        grupo = QActionGroup(menu)
        self.acoes_exibicao: dict[str, QAction] = {}
        for chave, (rotulo, dica) in EXIBICOES.items():
            acao = menu.addAction(icone(f"estilo_3d_{chave}"), rotulo)
            acao.setObjectName(f"vista3d_exibicao_{chave}")
            acao.setToolTip(dica)
            acao.setCheckable(True)
            acao.setChecked(chave == self.cena.exibicao)
            acao.triggered.connect(lambda _c=False, k=chave: self.definir_exibicao(k))
            grupo.addAction(acao)
            self.acoes_exibicao[chave] = acao
        self.mostrar_atalhos_da_exibicao({k: ATALHOS_PADRAO[f"ver.exibicao_{k}"] for k in EXIBICOES})
        return menu

    def mostrar_atalhos_da_exibicao(self, teclas: dict[str, str]) -> None:
        """A tecla ao lado do nome; quem responde a ela é a janela (a ação com a tecla disputaria com o comando)."""
        for chave, acao in self.acoes_exibicao.items():
            tecla = teclas.get(chave, "")
            acao.setText(EXIBICOES[chave][0] + (f"\t{tecla}" if tecla else ""))

    def definir_exibicao(self, chave: str) -> None:
        if chave == self.cena.exibicao:
            return
        self.cena.definir_exibicao(chave)
        self._desenhar_caixas()
        somem = {i for i in self.cena.selecao if (ps := self.cena.por_elemento.get(elemento_da_chave(i))) and all(map(self.renderer.sem_a_ligacao, ps))}
        if somem:                                                # MET.26: o Delete não alcança o que deixou de aparecer
            self.areaEscolhida.emit(frozenset(self.cena.selecao - somem), False)
        self.acoes_exibicao[chave].setChecked(True)
        botao = self.botoes_flutuantes.get("exibicao")
        if botao is not None and shiboken6.isValid(botao):       # a janela do 3D troca a barra flutuante pela dela
            from estructo_ui.tema.qt import icone
            botao.setIcon(icone(f"estilo_3d_{chave}"))
        self.exibicaoMudou.emit(chave)
        self.desenhar()

    def adicionar_opcoes_da_janela(self, titulo: str, opcoes: list[tuple[str, object]], atual, ao_escolher) -> QMenu:
        """Submenu no grupo Vista com opções da janela do editor (modelo de vista, lado da elevação), que saíram da
        barra da janela com o pedido de 11/11/2026. `ao_escolher(dado)` recebe o dado da opção."""
        from PySide6.QtGui import QActionGroup
        menu = self.botoes_flutuantes["vista"].menu()
        sub = QMenu(titulo, menu)
        sub.setObjectName(f"opcoes_{titulo}")
        grupo = QActionGroup(sub)
        for rotulo, dado in opcoes:
            acao = sub.addAction(rotulo)
            acao.setCheckable(True)
            acao.setChecked(dado == atual)
            acao.setData(dado)
            acao.triggered.connect(lambda _c=False, d=dado: ao_escolher(d))
            grupo.addAction(acao)
        menu.insertMenu(self.menu_janela_vista, sub)
        return sub

    def _montar_barra_flutuante(self) -> None:
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QFrame, QHBoxLayout
        from estructo_ui.tema.qt import icone
        self.barra.setVisible(False)                        # 11/11/2026: tudo na barra flutuante
        barra = QFrame(self)
        barra.setObjectName("barraFlutuante3d")
        # janela nativa própria: fica por cima da área do VTK (também nativa, OpenGL) em vez de ser coberta por ela
        barra.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        barra.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        linha = QHBoxLayout(barra)
        linha.setContentsMargins(6, 4, 6, 4)
        linha.setSpacing(2)
        self.botoes_flutuantes: dict[str, QToolButton] = {}

        def botao(chave: str, nome_icone: str, dica: str, menu: QMenu | None = None) -> QToolButton:
            b = QToolButton(barra)
            b.setObjectName(f"flutuante_{chave}")
            b.setAutoRaise(True)
            b.setIcon(icone(nome_icone))
            b.setToolTip(dica)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setIconSize(QSize(20, 20))
            if menu is not None:                     # um botão por grupo: o clique abre a lista
                b.setMenu(menu)
                b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                from estructo_ui import expandir_ao_passar
                expandir_ao_passar.ligar(b)              # J.25: a lista abre ao parar o mouse no grupo
            linha.addWidget(b)
            self.botoes_flutuantes[chave] = b
            return b

        def separador() -> None:
            s = QFrame(barra)
            s.setFrameShape(QFrame.Shape.VLine)
            s.setObjectName("separadorFlutuante3d")
            linha.addWidget(s)

        # pedido de 11/11/2026 19h20: a barra flutuante só tem ferramentas da vista 3D (desfazer, apagar, mover, copiar
        # e espelhar ficam no ribbon e nos atalhos, que valem com o 3D em foco)
        menu_vis = self.visibilidade.menu()
        menu_vis.addSeparator()
        estilos = menu_vis.addAction("Estilos de visualização…", lambda: self.pedirEstilos.emit(self))
        estilos.setToolTip(self.estilos.toolTip())
        menus = {"vista": self._montar_menu_vista(), "visibilidade": menu_vis, "exibicao": self.menu_exibicao(), "corte": self.corte.menu(),
                 "medir": self.medir.menu()}
        for chave, nome_icone, dica in self.GRUPOS_VISTA:
            botao(chave, nome_icone, dica, menus[chave])
        # R.12: cores pelo aproveitamento; aparece quando a janela principal liga a vista aos resultados
        self.botao_mapa = botao("mapa", "escala_cores", "Aproveitamento: colorir os elementos pelo aproveitamento ou pela "
                                "situação do último processamento, ou as peças de aço pelo lote ou pela fase")
        self.botao_mapa.setCheckable(True)
        self.botao_mapa.setVisible(False)
        self.botoes_flutuantes.pop("mapa")           # não é um dos grupos de sempre da barra
        # MET.22f: aparece quando a janela principal mostra um edifício com peças de aço
        self.botao_exatas = botao("pecas_exatas", "parafusos", DICA_PECAS_EXATAS, self.menu_pecas_exatas())
        self.botao_exatas.setVisible(False)
        self.botoes_flutuantes.pop("pecas_exatas")
        separador()
        botao("enquadrar", "enquadrar", "Enquadrar a seleção (ou tudo, sem seleção)").clicked.connect(
            lambda: self.enquadrar(self.cena.selecao or None))
        # J.24 (pedidos de 11/11/2026 22h35 e 22h36): as funções mais usadas ficam num trecho que aparece ao passar o
        # mouse na barra e some sozinho ao afastá-lo; os grupos acima continuam com a lista completa
        extras = QFrame(barra)
        extras.setObjectName("extrasFlutuante3d")
        linha_extras = QHBoxLayout(extras)
        linha_extras.setContentsMargins(0, 0, 0, 0)
        linha_extras.setSpacing(2)
        self.botoes_rapidos: dict[str, QToolButton] = {}

        def rapido(chave: str, nome_icone: str, dica: str, acao, marcavel: bool = False) -> QToolButton:
            b = QToolButton(extras)
            b.setObjectName(f"rapido_{chave}")
            b.setAutoRaise(True)
            b.setIcon(icone(nome_icone))
            b.setToolTip(dica)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setIconSize(QSize(20, 20))
            b.setCheckable(marcavel)
            b.clicked.connect(acao)
            linha_extras.addWidget(b)
            self.botoes_rapidos[chave] = b
            return b

        def separador_extras() -> None:
            s = QFrame(extras)
            s.setFrameShape(QFrame.Shape.VLine)
            s.setObjectName("separadorFlutuante3d")
            linha_extras.addWidget(s)

        separador_extras()
        rapido("topo", "vista_topo", "Vista superior (ortogonal)", lambda: self.vista_padrao("topo"))
        rapido("frente", "vista_frente", "Vista frontal (ortogonal)", lambda: self.vista_padrao("frente"))
        rapido("iso", "vista_iso", "Vista isométrica (perspectiva)", lambda: self.vista_padrao("iso"))
        rapido("ortogonal", "ortogonal", "Projeção ortogonal (desmarcado: perspectiva)",
               lambda ligado: self.ortogonal.setChecked(ligado), marcavel=True)
        separador_extras()
        rapido("ocultar", "ocultar", "Ocultar os selecionados nesta vista", lambda: self.ocultar_selecao())
        rapido("isolar", "isolar", "Isolar os selecionados nesta vista", lambda: self.isolar_selecao())
        rapido("mostrar_tudo", "mostrar_tudo", "Mostrar tudo (desfaz o ocultar e o isolar)",
               lambda: self.mostrar_tudo())
        rapido("transparencia", "transparencia", "Transparência dos selecionados (liga ou desliga)",
               lambda: self.alternar_transparencia())
        rapido("estilos", "parametros_visualizacao", "Estilos de visualização…", lambda: self.pedirEstilos.emit(self))
        separador_extras()
        rapido("distancia", "distancia", "Medir distância (Esc conclui)",
               lambda ligado: self.definir_modo_medicao("Distância" if ligado else None), marcavel=True)
        rapido("limpar_medicoes", "limpar_medicoes", "Limpar as medições", lambda: self.limpar_medicoes())
        linha.addWidget(extras)
        extras.setVisible(False)
        self.extras_flutuantes = extras
        self._sincronizar_rapidos()
        self._tempo_expandir = QTimer(self)
        self._tempo_expandir.setSingleShot(True)
        self._tempo_expandir.setInterval(self.ATRASO_EXPANDIR_MS)
        self._tempo_expandir.timeout.connect(lambda: self.expandir_barra(True))
        self._tempo_recolher = QTimer(self)
        self._tempo_recolher.setSingleShot(True)
        self._tempo_recolher.setInterval(self.ATRASO_RECOLHER_MS)
        self._tempo_recolher.timeout.connect(self._recolher_se_fora)
        barra.installEventFilter(self)
        barra.adjustSize()
        self.barra_flutuante = barra
        self._posicionar_barra_flutuante()
        barra.raise_()

    _rotulos_dos_nos: tuple = ()

    def mostrar_botao_do_mapa(self) -> None:
        self.botao_mapa.setVisible(True)
        self._posicionar_barra_flutuante()

    # --- as peças exatas do aço (MET.22f) -----------------------------------------------------------------------------
    pecasExatasPedidas = Signal(str, bool)               # "pecas" ou "nomes", ligar
    _menu_exatas: QMenu | None = None
    _nomes_dos_nos = None                                # (chave, ator)
    nomes_dos_nos_ligados = False

    def menu_pecas_exatas(self) -> QMenu:
        if self._menu_exatas is None:
            menu = self._menu_exatas = QMenu(self)
            menu.setObjectName("menuPecasExatas3d")
            menu.setToolTipsVisible(True)
            self.acoes_exatas: dict[str, QAction] = {}
            for chave, rotulo, dica in OPCOES_EXATAS:
                a = menu.addAction(rotulo)
                a.setObjectName(f"vista3d_exatas_{chave}")
                a.setToolTip(dica)
                a.setCheckable(True)
                a.triggered.connect(lambda ligar, k=chave: self.pecasExatasPedidas.emit(k, ligar))
                self.acoes_exatas[chave] = a
        return self._menu_exatas

    def mostrar_botao_das_exatas(self, mostrar: bool) -> None:
        self.botao_exatas.setVisible(mostrar)
        self._posicionar_barra_flutuante()

    def definir_pecas_exatas(self, detalhe, rotulos=(), nomes: bool = False) -> None:
        """`detalhe`: `aplicacoes.metalica_3d.Detalhe3D` ou None (o modelo como é); `rotulos`: os nomes dos nós."""
        self.nomes_dos_nos_ligados, self._rotulos_dos_nos = nomes, tuple(rotulos)
        self.cena.definir_detalhe(detalhe)
        self.desenhar()

    def rotulos_dos_nos_a_vista(self) -> list:
        """Os dos nós com algum elemento à mostra, dentro do corte."""
        if not self.nomes_dos_nos_ligados:
            return []
        rotulos = self._rotulos_a_vista(self._rotulos_dos_nos)
        if not rotulos:
            return []
        # de perto, os nós do fundo apareceriam através da estrutura: ficam os que estão a até LONGE vezes a distância do mais próximo
        cam = self.renderer.camera()
        olho = np.array(cam.posicao)
        frente = np.array(cam.alvo) - olho
        v = np.array([r.ponto for r in rotulos]) - olho
        d = np.linalg.norm(v, axis=1)
        a_frente = v @ frente > 0
        if cam.ortogonal or not a_frente.any():
            return rotulos
        limite = LONGE * max(1.0, float(d[a_frente].min()))
        return [r for r, longe, sim in zip(rotulos, d, a_frente) if sim and longe <= limite]

    def _rotulos_a_vista(self, rotulos) -> list:
        fora, planos = self.renderer.escondidos, planos_do_corte(self.cena.corte)
        estados = self.renderer.estados
        ocultos = {e for e, ps in self.cena.por_elemento.items() if all(estados.get(p.pavimento_id, NORMAL) == OCULTO for p in ps)} \
            if OCULTO in estados.values() else ()
        return [r for r in rotulos if not all(i in fora or i in ocultos for i in r.elementos)
                and all(p.distancia(r.ponto) >= 0 for p in planos)]

    # AS.2n: as marcas das peças escolhidas, num desenho à parte do dos nós
    _rotulos_das_marcas: tuple = ()
    _marcas_no_3d = None                                 # (chave, ator)

    def definir_marcas(self, rotulos=()) -> None:
        """`rotulos`: [`aplicacoes.metalica_3d.Rotulo`] das peças de aço escolhidas; vazio tira."""
        rotulos = tuple(rotulos)
        if rotulos != self._rotulos_das_marcas:
            self._rotulos_das_marcas = rotulos
            self.desenhar()

    def _desenhar_marcas(self) -> None:
        guardado = self._marcas_no_3d
        if not self._rotulos_das_marcas and guardado is None:
            return
        rotulos = self._rotulos_a_vista(self._rotulos_das_marcas)
        chave = (tuple(rotulos), self.renderer.escuro)
        if guardado is not None and guardado[0] == chave:
            return
        camada = self.renderer.camada_de_cima() or self.renderer.ren          # por cima do contorno da seleção
        if guardado is not None:
            camada.RemoveActor(guardado[1])
            self._marcas_no_3d = None
        if rotulos:
            ator = NomesEmBloco(rotulos, self.renderer.escuro, centrado=True).ator
            camada.AddActor(ator)
            self._marcas_no_3d = (chave, ator)
            self._ligar_nomes_ao_quadro()

    def _ligar_nomes_ao_quadro(self) -> None:
        if not self._nomes_no_quadro:
            self._nomes_no_quadro = True
            eu = weakref.ref(self)                           # sem ciclo renderer VTK ↔ objeto Python
            self.renderer.ren.AddObserver("StartEvent", lambda *_: (v := eu()) is not None and v._colocar_nomes_dos_nos())

    _nomes_no_quadro = False                             # a escolha dos nomes já está ligada ao começo do quadro

    def _colocar_nomes_dos_nos(self) -> None:
        for guardado in (self._nomes_dos_nos, self._marcas_no_3d):
            if guardado is not None and guardado[1] is not None:
                guardado[1].nomes.atualizar(self.renderer.ren)

    def _desenhar_nomes_dos_nos(self) -> None:
        guardado = self._nomes_dos_nos
        if not self.nomes_dos_nos_ligados and guardado is None:
            return
        rotulos = self.rotulos_dos_nos_a_vista()
        chave = (self.nomes_dos_nos_ligados, tuple(map(id, rotulos)), self.renderer.escuro)
        if guardado is not None and guardado[0] == chave:
            return
        ator = guardado[1] if guardado is not None else None
        if ator is not None and (not rotulos or ator.nomes.de[0] is not self._rotulos_dos_nos or ator.nomes.de[1] != self.renderer.escuro):
            self.renderer.ren.RemoveActor(ator)
            ator = None
        if ator is not None:
            ator.nomes.mostrar(rotulos)
        elif rotulos:
            ator = NomesEmBloco(self._rotulos_dos_nos, self.renderer.escuro).ator
            ator.nomes.mostrar(rotulos)
            self.renderer.ren.AddActor(ator)
            self._ligar_nomes_ao_quadro()
        self._nomes_dos_nos = (chave, ator) if self.nomes_dos_nos_ligados else None

    def definir_mapa(self, cores: dict | None, soldas: dict | None = None, chapas: bool = False) -> None:
        """R.12: {elemento ou peça: (r, g, b)} do mapa do aproveitamento; None desliga. `soldas` e `chapas`: as da cena."""
        if cores is not self.cena.mapa_cores:
            self.cena.definir_mapa(cores, soldas, chapas)
            self.desenhar()

    def barra_expandida(self) -> bool:
        extras = getattr(self, "extras_flutuantes", None)
        return extras is not None and not extras.isHidden()

    def expandir_barra(self, expandir: bool) -> None:
        """J.24: mostra (ou esconde) as funções rápidas. Ao expandir, os botões dos grupos ficam onde estavam (o que
        está sob o mouse não foge) e a barra cresce para a direita; só recua se passar da borda da vista."""
        barra = self.barra_flutuante
        if barra is None or expandir == self.barra_expandida():
            return
        x0 = barra.x()
        self.extras_flutuantes.setVisible(expandir)
        if expandir:
            self._sincronizar_rapidos()
            barra.adjustSize()
            x = max(0, min(x0, self.width() - barra.width()))
            barra.move(x, barra.y())
            barra.raise_()
        else:
            self._posicionar_barra_flutuante()

    def _recolher_se_fora(self) -> None:
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        barra = self.barra_flutuante
        if barra is None:
            return
        sob_o_mouse = barra.rect().contains(barra.mapFromGlobal(QCursor.pos()))
        if QApplication.activePopupWidget() is not None or sob_o_mouse:   # lista aberta ou mouse de volta: espera
            self._tempo_recolher.start()
            return
        self.expandir_barra(False)

    def _sincronizar_rapidos(self) -> None:
        rapidos = getattr(self, "botoes_rapidos", None)
        if not rapidos:
            return
        for chave, marcado in (("ortogonal", self.ortogonal.isChecked()),
                               ("distancia", getattr(self, "modo_medicao", None) == "Distância")):
            rapidos[chave].blockSignals(True)
            rapidos[chave].setChecked(marcado)
            rapidos[chave].blockSignals(False)

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        if objeto is getattr(self, "barra_flutuante", None):
            tipo = evento.type()
            if tipo == QEvent.Type.Enter:
                self._tempo_recolher.stop()
                if not self.barra_expandida():
                    self._tempo_expandir.start()
            elif tipo == QEvent.Type.Leave:
                self._tempo_expandir.stop()
                if self.barra_expandida():
                    self._tempo_recolher.start()
        return super().eventFilter(objeto, evento)

    def _posicionar_barra_flutuante(self) -> None:
        barra = getattr(self, "barra_flutuante", None)
        if barra is None:
            return
        barra.adjustSize()
        topo = self.barra.geometry().bottom() + 1 if self.barra.isVisible() else 0
        largura = barra.width()
        if self.barra_expandida():          # J.24: centra pela barra recolhida, para os grupos não andarem
            largura -= self.extras_flutuantes.sizeHint().width() + barra.layout().spacing()
        x = max(0, min((self.width() - largura) // 2, self.width() - barra.width()))
        y = max(topo, self.height() - barra.height() - self.MARGEM_BARRA_FLUTUANTE)
        barra.move(x, y)
        barra.raise_()

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        self._posicionar_barra_flutuante()
        self._posicionar_barra_plano()

    # --- interação -----------------------------------------------------------------------------
    modo_esquerdo = "rotacionar"            # janela tipo Trimble: «rotacionar» (Ctrl+U) ou «panorama» (Ctrl+I)
    rotacao_livre = False                   # K.5: trackball livre em vez da órbita com Z vertical
    preselecao_ligada = False               # 27/11/2026: brilho no elemento sob o mouse (janela «Ferros em 3D»)
    ATRASO_PRESELECAO_MS = 35               # a escolha pelo buffer de IDs redesenha a cena: no máximo ~30 por segundo

    def ligar_preselecao(self, ligada: bool = True) -> None:
        """Brilho de pré-seleção (Eng. Rodrigo, 27/11/2026: «ao aproximar o mouse de uma barra no 3D, gere o brilho
        de pré-seleção»): parado o mouse sobre um elemento escolhível, ele brilha; fora dele, apaga."""
        self.preselecao_ligada = ligada
        if not hasattr(self, "_tempo_preselecao"):
            self._tempo_preselecao = QTimer(self)
            self._tempo_preselecao.setSingleShot(True)
            self._tempo_preselecao.timeout.connect(self._atualizar_preselecao)
            self._pos_preselecao = None
        if not ligada:
            self.preselecionar_no_pixel(None)

    def _pedir_preselecao(self, x: int, y: int) -> None:
        self._pos_preselecao = (x, y)
        if not self._tempo_preselecao.isActive():
            self._tempo_preselecao.start(self.ATRASO_PRESELECAO_MS)

    def _atualizar_preselecao(self) -> None:
        if self._pos_preselecao is not None:
            self.preselecionar_no_pixel(*self._pos_preselecao)

    def preselecionar_no_pixel(self, x: int | None, y: int | None = None) -> str:
        """Pré-seleção no pixel (VTK) ou nenhuma (x None); devolve o elemento ("" = nada)."""
        elemento = ""
        if x is not None and self.cena.tem_conteudo:
            elemento = self.escolher_no_pixel(x, y) or ""
        if self.renderer.definir_preselecao(elemento or None):
            self.elementoSobCursor.emit(elemento)
            self.renderer.desenhar()
        return elemento

    def leaveEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self.preselecao_ligada:
            self._pos_preselecao = None
            self.preselecionar_no_pixel(None)
        self._largar_caixa()
        super().leaveEvent(evento)

    def _configurar_interacao(self) -> None:
        from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
        estilo = vtkInteractorStyleTrackballCamera()
        estilo.SetDefaultRenderer(self.renderer.ren)
        interator = self.interator

        def roda(fator):
            def tratar(_obj, _evento):
                x, y = interator.GetEventPosition()
                self._zoom_no_cursor(x, y, fator)
            return tratar
        estilo.AddObserver("MouseWheelForwardEvent", roda(FATOR_ZOOM))
        estilo.AddObserver("MouseWheelBackwardEvent", roda(1 / FATOR_ZOOM))

        def meio_aperta(_obj, _evento):
            if interator.GetShiftKey():
                estilo.StartRotate()
            else:
                estilo.StartPan()

        def meio_solta(_obj, _evento):
            estilo.EndRotate() if estilo.GetState() == 1 else estilo.EndPan()
            self._camera_mudou()

        # JA.9 (15/12/2026): girar, arrastar ou aproximar com as nervuras na tela desenhava a camada inteira a cada
        # quadro; enquanto a câmera anda, as barras ficam lisas e as nervuras voltam quando ela para
        estilo.AddObserver("StartInteractionEvent", lambda _o, _e: self._camera_andando())
        estilo.AddObserver("MiddleButtonPressEvent", meio_aperta)
        estilo.AddObserver("MiddleButtonReleaseEvent", meio_solta)

        def direito_aperta(_obj, _evento):
            self._direito_em = interator.GetEventPosition()
            estilo.StartPan()

        def direito_solta(_obj, _evento):
            estilo.EndPan()
            antes, self._direito_em = self._direito_em, None
            x, y = interator.GetEventPosition()
            if antes is not None and max(abs(x - antes[0]), abs(y - antes[1])) <= TOLERANCIA_CLIQUE:
                self.pedir_menu(x, y)               # R.15: parado é menu; arrastado continua o panorama
            self._camera_mudou()
        estilo.AddObserver("RightButtonPressEvent", direito_aperta)
        estilo.AddObserver("RightButtonReleaseEvent", direito_solta)

        def esquerdo_aperta(_obj, _evento):
            self._apertou_em = interator.GetEventPosition()
            if self._texto_em_edicao is not None:        # 05/12/2026: clicar na vista confirma o texto em edição
                self.confirmar_texto_marcacao()
            if self.pegar_marcacao(*self._apertou_em):   # 04/12/2026: arrasto da marcação escolhida (ou do grip)
                return
            if self.pegar_plano(*self._apertou_em):      # 22/12/2026: a tesoura ou o plano aceso
                return
            if (self.modo_esquerdo in MODOS_NAVEGACAO and self.modo_marcacao is None and self.modo_medicao is None
                    and not (interator.GetControlKey() or interator.GetShiftKey())):
                self._nav_inicio = self._nav_ultimo = tuple(self._apertou_em)   # 28/11/2026: andar no edifício
                if self.modo_esquerdo == "percurso":
                    self._tempo_percurso().start()
                return
            if self.modo_marcacao is not None:       # desenhando: o arrasto é a marcação, a câmera fica parada
                self.comecar_marcacao(*self._apertou_em)
                return
            if (self.modo_esquerdo == "area" and self.modo_medicao is None and self.modo_volumetria is None
                    and not interator.GetShiftKey()):
                self._area_inicio = tuple(self._apertou_em)     # fatia 4: o arrasto desenha a área, câmera parada
                return
            if self.modo_esquerdo == "panorama" and not (interator.GetControlKey() or interator.GetShiftKey()):
                estilo.StartPan()                   # Trimble: modo Panorama (Ctrl+I) arrasta com o esquerdo
            elif interator.GetControlKey() or interator.GetShiftKey():
                estilo.StartRotate()                # Ctrl (somar à seleção) e Shift: órbita, nunca o giro que rola
            else:
                estilo.OnLeftButtonDown()

        def esquerdo_solta(_obj, _evento):
            if self._edicao_marcacao is not None:
                self._apertou_em = None
                self.soltar_marcacao(*interator.GetEventPosition())
                return
            if self._puxando is not None:
                self._apertou_em = None
                self.soltar_plano()
                return
            if self._nav_inicio is not None:
                inicio, self._nav_inicio, self._apertou_em = self._nav_inicio, None, None
                self._tempo_percurso().stop()
                x, y = interator.GetEventPosition()
                if max(abs(x - inicio[0]), abs(y - inicio[1])) <= TOLERANCIA_CLIQUE:
                    self.clicar(x, y, False)
                else:
                    self._camera_mudou()
                return
            if self.modo_marcacao is not None:
                self._apertou_em = None
                self.terminar_marcacao(*interator.GetEventPosition())
                return
            if self._area_inicio is not None:
                inicio, self._area_inicio, self._apertou_em = self._area_inicio, None, None
                x, y = interator.GetEventPosition()
                self._mostrar_area(None)
                if max(abs(x - inicio[0]), abs(y - inicio[1])) <= TOLERANCIA_CLIQUE:
                    self.clicar(x, y, bool(interator.GetControlKey()))
                else:
                    self.selecionar_area(inicio, (x, y), bool(interator.GetControlKey()))
                return
            if estilo.GetState() == 2:              # VTKIS_PAN (modo Panorama)
                estilo.EndPan()
            elif estilo.GetState() == 1 and (interator.GetControlKey() or interator.GetShiftKey()):
                estilo.EndRotate()
            else:
                estilo.OnLeftButtonUp()
            x, y = interator.GetEventPosition()
            antes, self._apertou_em = self._apertou_em, None
            if antes is not None and max(abs(x - antes[0]), abs(y - antes[1])) <= TOLERANCIA_CLIQUE:
                self.clicar(x, y, bool(interator.GetControlKey()))
            else:
                self._camera_mudou()

        def mover(_obj, _evento):
            # VIS-08: a rotação é a órbita com Z vertical, não o trackball livre (que inclina o prédio); a vista
            # analítica (K.5) pode ligar a rotação livre, como no TQS
            if self._edicao_marcacao is not None:
                self.arrastar_marcacao(*interator.GetEventPosition())
                return
            if self.puxar_plano(*interator.GetEventPosition()):
                return
            if self.modo_marcacao is not None:
                if self._traco:
                    self.continuar_marcacao(*interator.GetEventPosition())
                return
            if self._area_inicio is not None:
                self._mostrar_area(self._area_inicio, interator.GetEventPosition())
                return
            if self._nav_inicio is not None:
                x, y = interator.GetEventPosition()
                if self.modo_esquerdo != "percurso":       # o percurso anda pelo relógio, com o mouse onde está
                    x0, y0 = self._nav_ultimo
                    self.navegar(self.modo_esquerdo, x - x0, y - y0)
                self._nav_ultimo = (x, y)
                return
            if estilo.GetState() != 1 or self.rotacao_livre:              # VTKIS_ROTATE
                estilo.OnMouseMove()
                if self.corte_pela_face and estilo.GetState() == 0:              # a tesoura na face sob o ponteiro
                    self._pedir_previa_plano(*interator.GetEventPosition())
                elif self.modo_medicao is not None and estilo.GetState() == 0:     # J.21: prévia da captura
                    self.previa_de_medicao(*interator.GetEventPosition())
                elif self.modo_volumetria is not None and estilo.GetState() == 0:   # N.2b: prévia do sólido
                    self.previa_de_volumetria(*interator.GetEventPosition())
                elif self.preselecao_ligada and estilo.GetState() == 0:          # 27/11/2026: pré-seleção
                    self._pedir_preselecao(*interator.GetEventPosition())
                elif self.preselecao_ligada and self.renderer.preselecao is not None:   # girando: apaga
                    self.preselecionar_no_pixel(None)
                elif estilo.GetState() == 0:
                    self._pedir_caixa(*interator.GetEventPosition())
                return
            x, y = interator.GetEventPosition()
            x0, y0 = interator.GetLastEventPosition()
            largura, altura = (max(1, n) for n in self.renderer.ren.GetSize())
            orbitar_turntable(self.renderer.ren.GetActiveCamera(),
                              -(x - x0) * GRAUS_POR_LARGURA / largura, -(y - y0) * GRAUS_POR_LARGURA / altura)
            self.renderer.ren.ResetCameraClippingRange()
            interator.Render()

        def tecla(_obj, _evento):
            if self.modo_esquerdo in ("caminhar", "percurso") and self.tecla_navegacao(interator.GetKeySym() or ""):
                return
            estilo.OnKeyPress()

        def caractere(_obj, _evento):
            """Os atalhos de letra do VTK não valem aqui (w = arame, s = sólido, 3 = estéreo, f = voar, e = sair): mudavam
            o desenho sem nenhum botão da tela para voltar."""

        estilo.AddObserver("KeyPressEvent", tecla)
        estilo.AddObserver("CharEvent", caractere)
        estilo.AddObserver("LeaveEvent", lambda _o, _e: self._largar_caixa())          # MET.40
        estilo.AddObserver("MouseMoveEvent", mover)
        estilo.AddObserver("LeftButtonPressEvent", esquerdo_aperta)
        estilo.AddObserver("LeftButtonReleaseEvent", esquerdo_solta)
        interator.SetInteractorStyle(estilo)
        self.estilo = estilo
        soltar_na_destruicao(interator, estilo)

    def _zoom_no_cursor(self, x: int, y: int, fator: float) -> None:
        ren = self.renderer.ren
        cam = ren.GetActiveCamera()
        # ponto sob o cursor na profundidade do plano focal
        ren.SetWorldPoint(*cam.GetFocalPoint(), 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(x, y, z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        ponto = (w[0] / w[3], w[1] / w[3], w[2] / w[3]) if w[3] else cam.GetFocalPoint()
        zoom_no_ponto(cam, ponto, fator)
        self._camera_andando()
        self._camera_mudou()
        self.desenhar()

    def _camera_mudou(self) -> None:
        if self._texto_em_edicao is not None:            # 05/12/2026: a caixa do texto não acompanha a câmera
            self.confirmar_texto_marcacao()
        self.cena.camera = self.renderer.camera()
        self._desenhar_nomes_dos_nos()
        self.cameraMudou.emit()
        if getattr(self.renderer, "nervuras", None) is not None:
            self._pedir_nervuras()

    # nervuras realistas das barras (10/12/2026): refeitas quando a câmera para, nunca durante o arrasto
    ESPERA_NERVURAS_MS = 120
    _relogio_nervuras = None

    def _pedir_nervuras(self, espera: int | None = None) -> None:
        if self._relogio_nervuras is None:
            self._relogio_nervuras = QTimer(self)
            self._relogio_nervuras.setSingleShot(True)
            self._relogio_nervuras.timeout.connect(self._camera_parou)
        self._relogio_nervuras.start(self.ESPERA_NERVURAS_MS if espera is None else espera)

    def _camera_andando(self) -> None:
        """JA.9: a câmera começou a andar (arrasto ou roda): as nervuras saem da tela até ela parar."""
        r = self.renderer
        if getattr(r, "nervuras", None) is not None and hasattr(r, "pausar_nervuras"):
            r.pausar_nervuras(True)
            self._pedir_nervuras()

    def _camera_parou(self) -> None:
        r = self.renderer
        if hasattr(r, "pausar_nervuras"):
            r.pausar_nervuras(False)
        self.desenhar()

    # --- modos de câmera e giro contínuo (28/11/2026) ---------------------------------------------------------------
    _nav_inicio = None
    _nav_ultimo = None
    girando = False

    def _olho_alvo(self):
        cam = self.renderer.ren.GetActiveCamera()
        return cam.GetPosition(), cam.GetFocalPoint()

    def _por_olho_alvo(self, olho, alvo) -> None:
        cam = self.renderer.ren.GetActiveCamera()
        cam.SetPosition(*map(float, olho))
        cam.SetFocalPoint(*map(float, alvo))
        cam.SetViewUp(0.0, 0.0, 1.0)
        cam.OrthogonalizeViewUp()
        self.renderer.ren.ResetCameraClippingRange()
        self._camera_andando()                          # JA.9: andar, voar e giro contínuo sem as nervuras
        self.renderer.desenhar()

    def topos_dos_pisos(self) -> list[float]:
        """Os topos das lajes que aparecem: os pisos em que se anda."""
        return sorted({round(p.z1, 4) for p in self.cena.mostrados() if p.tipo == "Laje"})

    def entrar_navegacao(self, modo: str) -> None:
        """Os modos de andar usam perspectiva; a caminhada põe o olho à altura dos olhos sobre o piso de baixo."""
        from estructo.geometria.navegacao import na_altura_dos_olhos
        if self.ortogonal.isChecked():
            self.ortogonal.setChecked(False)          # o botão e o menu acompanham
        elif self.renderer.ren.GetActiveCamera().GetParallelProjection():
            self.definir_ortogonal(False)
        if modo == "caminhar":
            self._por_olho_alvo(*na_altura_dos_olhos(*self._olho_alvo(), self.topos_dos_pisos()))
            self._camera_mudou()

    def navegar(self, modo: str, dx: float, dy: float) -> None:
        """Arrasto do botão esquerdo (pixels): olhar em volta gira no lugar; a caminhada anda (vertical) e vira
        (horizontal) e fica à altura dos olhos sobre o piso."""
        from estructo.geometria import navegacao as nv
        largura, altura = (max(1, n) for n in self.renderer.ren.GetSize())
        olho, alvo = self._olho_alvo()
        if modo == "olhar":
            olho, alvo = nv.olhar_em_volta(olho, alvo, -dx * GRAUS_OLHAR / largura, dy * GRAUS_OLHAR / altura)
        elif modo == "caminhar":
            olho, alvo = nv.olhar_em_volta(olho, alvo, -dx * GRAUS_OLHAR / largura, 0.0)
            olho, alvo = nv.andar(olho, alvo, dy * METROS_POR_ALTURA / altura)
            olho, alvo = nv.na_altura_dos_olhos(olho, alvo, self.topos_dos_pisos())
        self._por_olho_alvo(olho, alvo)

    def tecla_navegacao(self, tecla: str) -> bool:
        """W/seta acima anda, S/seta abaixo volta, A e D andam de lado, setas laterais viram; no percurso, Q e E
        descem e sobem. Devolve se a tecla era de andar."""
        from estructo.geometria import navegacao as nv
        t = tecla.lower()
        frente = {"w": 1, "up": 1, "s": -1, "down": -1}.get(t, 0)
        lado = {"d": 1, "a": -1}.get(t, 0)
        giro = {"left": 1, "right": -1}.get(t, 0)
        subir = {"e": 1, "q": -1}.get(t, 0) if self.modo_esquerdo == "percurso" else 0
        if not (frente or lado or giro or subir):
            return False
        olho, alvo = self._olho_alvo()
        if giro:
            olho, alvo = nv.olhar_em_volta(olho, alvo, giro * 10.0, 0.0)
        caminhar = self.modo_esquerdo == "caminhar"
        olho, alvo = nv.andar(olho, alvo, frente * PASSO_TECLA, lado * PASSO_TECLA, subir * PASSO_TECLA,
                              horizontal=caminhar)
        if caminhar:
            olho, alvo = nv.na_altura_dos_olhos(olho, alvo, self.topos_dos_pisos())
        self._por_olho_alvo(olho, alvo)
        self._camera_mudou()
        return True

    def _tempo_percurso(self) -> QTimer:
        if not hasattr(self, "_relogio_percurso"):
            self._relogio_percurso = QTimer(self)
            self._relogio_percurso.setInterval(INTERVALO_ANIMACAO_MS)
            self._relogio_percurso.timeout.connect(lambda: self.passo_percurso(INTERVALO_ANIMACAO_MS / 1000.0))
        return self._relogio_percurso

    def passo_percurso(self, dt: float, mouse=None) -> None:
        """Percurso (voo): enquanto o botão está apertado, anda na direção de vista com a velocidade do quanto o
        mouse subiu ou desceu desde o clique e vira com o quanto foi para os lados."""
        from estructo.geometria import navegacao as nv
        inicio, atual = self._nav_inicio, mouse or self._nav_ultimo
        if inicio is None or atual is None:
            return
        largura, altura = (max(1, n) for n in self.renderer.ren.GetSize())
        v = nv.velocidade_do_arrasto(atual[1] - inicio[1], altura, VELOCIDADE_PERCURSO)
        w = nv.velocidade_do_arrasto(atual[0] - inicio[0], largura, GIRO_PERCURSO)
        olho, alvo = nv.olhar_em_volta(*self._olho_alvo(), -w * dt, 0.0)
        self._por_olho_alvo(*nv.andar(olho, alvo, v * dt, horizontal=False))

    def _tempo_giro(self) -> QTimer:
        if not hasattr(self, "_relogio_giro"):
            self._relogio_giro = QTimer(self)
            self._relogio_giro.setInterval(INTERVALO_ANIMACAO_MS)
            self._relogio_giro.timeout.connect(lambda: self.passo_giro(INTERVALO_ANIMACAO_MS / 1000.0))
        return self._relogio_giro

    def definir_giro_continuo(self, ligado: bool) -> None:
        """Giro contínuo (pedido do Eng. Rodrigo de 28/11/2026): o edifício gira em torno do eixo vertical do meio
        dele até desligar; enquanto um botão do mouse está apertado, o giro espera."""
        self.girando = ligado
        (self._tempo_giro().start if ligado else self._tempo_giro().stop)()
        if not ligado:
            self._camera_mudou()

    def passo_giro(self, dt: float) -> None:
        from PySide6.QtWidgets import QApplication

        from estructo.geometria.navegacao import GIRO_CONTINUO, girar_em_torno
        if self.fechada or self._apertou_em is not None or self._nav_inicio is not None or \
                QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return
        caixa = self.cena.caixa(self.cena.mostrados() or None)
        if caixa is None:
            return
        centro = ((caixa[0] + caixa[3]) / 2.0, (caixa[1] + caixa[4]) / 2.0)
        self._por_olho_alvo(*girar_em_torno(*self._olho_alvo(), centro, GIRO_CONTINUO * dt))

    # --- seleção por área (fatia 4, 28/11/2026) ---------------------------------------------------------------------
    _area_inicio = None
    _atores_area: tuple = ()

    def chaves_por_area(self, a, b) -> list[str]:
        """O que a área de a a b (pixels do VTK) pega: da esquerda para a direita, só o que fica inteiro dentro (janela);
        da direita para a esquerda, o que toca (cruzamento). Conta o que aparece: pavimento normal, sem oculto, dentro
        do corte; peça ou elemento, como o clique (`escolha_por_peca`)."""
        from estructo.cena3d import NORMAL, peca_de
        from estructo.geometria.selecao_area import escolher_por_area, modo_do_arrasto, retangulo
        cena = self.cena
        if not cena.tem_conteudo:
            return []
        estados = cena.estados_pavimentos()
        mostrados = {p.id for p in cena.mostrados()}
        grupos: dict[str, list] = {}
        for p in cena.visiveis():
            if p.id in mostrados and estados.get(p.pavimento_id, NORMAL) == NORMAL and not self.renderer.sem_a_ligacao(p):
                grupos.setdefault(peca_de(p) if self.escolha_por_peca else p.elemento_id, []).append(p)
        ren = self.renderer.ren
        largura, altura = (max(1, n) for n in ren.GetSize())
        cam = ren.GetActiveCamera()
        m = cam.GetCompositeProjectionTransformMatrix(largura / altura, -1, 1)
        matriz = np.array([[m.GetElement(i, j) for j in range(4)] for i in range(4)])
        return escolher_por_area(grupos, matriz, largura, altura, retangulo(a, b), modo_do_arrasto(a[0], b[0]))

    def selecionar_area(self, a, b, aditivo: bool = False) -> list[str]:
        """Escolhe pela área e avisa (a janela principal leva à árvore; a janela própria seleciona nela)."""
        chaves = self.chaves_por_area(a, b)
        self.areaEscolhida.emit(frozenset(chaves), aditivo)
        return chaves

    def _mostrar_area(self, a, b=None) -> None:
        """O retângulo da área por cima do modelo (azul na janela, verde no cruzamento); a None tira."""
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        ren = self.renderer.ren
        for ator in self._atores_area:
            ren.RemoveActor2D(ator)
        self._atores_area = ()
        if a is not None and b is not None:
            cor = COR_AREA_JANELA if b[0] >= a[0] else COR_AREA_CRUZAMENTO
            pts = vtkPoints()
            for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])):
                pts.InsertNextPoint(float(x), float(y), 0.0)
            atores = []
            for preenchido in (True, False):
                celulas = vtkCellArray()
                if preenchido:
                    celulas.InsertNextCell(4, [0, 1, 2, 3])
                else:
                    celulas.InsertNextCell(5, [0, 1, 2, 3, 0])
                poly = vtkPolyData()
                poly.SetPoints(pts)
                (poly.SetPolys if preenchido else poly.SetLines)(celulas)
                mapper = vtkPolyDataMapper2D()
                mapper.SetInputData(poly)
                ator = vtkActor2D()
                ator.SetMapper(mapper)
                pr = ator.GetProperty()
                pr.SetColor(*cor)
                pr.SetOpacity(OPACIDADE_AREA if preenchido else 1.0)
                pr.SetLineWidth(1.5)
                ren.AddActor2D(ator)
                atores.append(ator)
            self._atores_area = tuple(atores)
        if self.interator is not None:
            self.interator.Render()

    escolha_ifc = None            # janela 3D com IFC: (x, y) → (modelo, malha, ponto) ou None
    face_ifc = None               # janela 3D com IFC: (x, y) → (ponto, normal) da face, ou None
    aplicar_escolha_ifc = None    # janela 3D com IFC: seleciona (ou limpa, com None) o elemento de IFC

    # --- seleção, ocultar, isolar, transparência (I.4) ------------------------------------------
    def clicar(self, x: int, y: int, aditivo: bool = False) -> str:
        """Clique na área de desenho (pixel do VTK): avisa qual elemento está sob o cursor ("" = nada)."""
        import time

        from PySide6.QtWidgets import QApplication
        if self.modo_medicao is not None:              # medindo: o clique é um ponto da medição
            self._clique_de_medicao(x, y)
            return ""
        if self.modo_volumetria is not None and self._volumetria_continua():   # N.2b: ponto do sólido
            self._clique_de_volumetria(x, y)
            return ""
        if self.corte_pela_face:                       # 22/12/2026: o plano nasce na face clicada
            self.criar_plano_na_face(x, y)
            return ""
        if self._pontos_caixa is not None:             # caixa de corte livre: canto da caixa
            self._clique_de_caixa(x, y)
            return ""
        if self.escolher_marcacao_no_pixel(x, y):      # 04/12/2026: a marcação sob o clique fica escolhida
            return ""
        tesoura = self.tesoura_no_pixel(x, y)          # a tesoura acende o plano dela
        if tesoura is not None:
            self.acender_plano(tesoura if tesoura != self.plano_aceso else None)
            return ""
        self.escolher_icone_plano(False)
        marcador = self.marcador_no_pixel(x, y)        # J.6: o marcador da consistência escolhe o elemento dele
        if marcador is not None and marcador.ids:
            self.elementoClicado.emit(marcador.ids[0], aditivo)
            return marcador.ids[0]
        if (simbolo := self.simbolos.no_pixel(x, y)) is not None:        # MET.41
            self.elementoClicado.emit(simbolo.id, aditivo)
            return simbolo.id
        caixa = self.caixa_no_pixel(x, y)              # MET.40: a caixa escolhe a ligação inteira
        if caixa is not None:
            self.areaEscolhida.emit(frozenset(caixa.pecas), aditivo)
            return caixa.ligacao
        elemento = self.escolher_no_pixel(x, y) if self.cena.tem_conteudo else None
        # IFC das disciplinas (27/11/2026): o elemento de IFC mais perto da câmera que a estrutura ganha o clique
        if self.escolha_ifc is not None:
            achado = self.escolha_ifc(x, y)
            if achado is not None and elemento:
                p = self.renderer.ponto_na_superficie(x, y)
                cam = self.renderer.ren.GetActiveCamera().GetPosition()
                if p is not None and _dist(cam, p[0]) < _dist(cam, achado[2]) - 1e-6:
                    achado = None
            if self.aplicar_escolha_ifc is not None:
                self.aplicar_escolha_ifc(None)
            if achado is not None:
                self._ultimo_clique = None
                self.elementoClicado.emit("", aditivo)
                if self.aplicar_escolha_ifc is not None:
                    self.aplicar_escolha_ifc(achado)
                return ""
        agora = time.monotonic()
        anterior, self._ultimo_clique = getattr(self, "_ultimo_clique", None), (agora, x, y, elemento or "")
        if (elemento and anterior is not None and anterior[3] == elemento and elemento_da_chave(elemento) != elemento
                and agora - anterior[0] <= QApplication.doubleClickInterval() / 1000.0
                and max(abs(x - anterior[1]), abs(y - anterior[2])) <= TOLERANCIA_CLIQUE):
            # clique duplo numa peça: o elemento todo (as repetições todas), pedido de 28/11/2026
            elemento = elemento_da_chave(elemento)
            self._ultimo_clique = None
        self.elementoClicado.emit(elemento or "", aditivo)
        if (not elemento and anterior is not None and not anterior[3]
                and agora - anterior[0] <= QApplication.doubleClickInterval() / 1000.0
                and max(abs(x - anterior[1]), abs(y - anterior[2])) <= TOLERANCIA_CLIQUE):
            self._ultimo_clique = None
            self.duploCliqueVazio.emit()
        return elemento or ""

    _direito_em = None

    def pedir_menu(self, x: int, y: int) -> str:
        """R.15: botão direito parado num elemento (pixel do VTK): ele fica escolhido, se ainda não estava, e o menu é pedido
        (`menuPedido3d`). Medindo, marcando ou no vazio, nada. Devolve o elemento ("" = nada)."""
        if self._outro_modo_ligado() or self.modo_marcacao is not None or self.corte_pela_face or not self.cena.tem_conteudo:
            return ""
        chave = self.escolher_no_pixel(x, y)
        if not chave:
            return ""
        elemento = elemento_da_chave(chave)
        if elemento not in {elemento_da_chave(k) for k in self.cena.selecao}:
            self.elementoClicado.emit(chave, False)
        k = self.devicePixelRatioF()
        altura = self.renderer.janela.GetSize()[1]
        area = self.interator if isinstance(self.interator, QWidget) else self
        self.menuPedido3d.emit(self, area.mapToGlobal(QPoint(round(x / k), round((altura - 1 - y) / k))), elemento)
        return elemento

    def escolher_no_pixel(self, x: int, y: int) -> str | None:
        """O que o clique escolhe no pixel: a peça (a ocorrência daquele pavimento, como um objeto do IFC no Trimble)
        quando o elemento se repete; senão o elemento (decisão do Eng. Rodrigo, 28/11/2026)."""
        if self.escolha_por_peca:
            return self.cena.chave_escolhida(self.renderer.escolher(x, y, peca=True))
        return self.renderer.escolher(x, y)

    conjunto = None              # MET.26: `ConjuntoMarcado`, posto pela janela

    def selecionar(self, ids) -> frozenset:
        """Seleção pedida (árvore, outra vista); o escondido fica de fora até voltar a aparecer."""
        self._pedida = frozenset(ids)
        em_conjunto = self.conjunto is not None and self.conjunto.e_a_selecao(self._pedida)             # MET.26
        self.renderer.definir_cor_do_conjunto(QColor(CORES.vermelho).getRgbF()[:3] if em_conjunto else None)
        sel = self.cena.selecionar(self._pedida)
        self.desenhar()
        self.selecaoMudou.emit(sel)
        return sel

    caixas: list = []            # MET.40: as das ligações com alguma peça escolhida à vista
    apontada = None              # a da ligação sob o mouse
    _caixas_desenhadas: list = []

    def _mostrar_caixas(self) -> None:
        e, self.apontada = self.cena.edificio, None                             # o mouse, ao andar, acha a dele de novo
        self.caixas = cx.das_pecas(e, map(elemento_da_chave, self.cena.selecao)) if e is not None and e.ligacoes_metalicas else []
        self._desenhar_caixas()

    def _desenhar_caixas(self) -> bool:
        caixas = self._caixas_a_vista()
        if caixas == self._caixas_desenhadas:
            return False
        self._caixas_desenhadas = list(caixas)
        self.renderer.definir_caixas([r for c in caixas for r in c.arestas], _rgb(CORES.caixa_ligacao))
        return True

    def _caixas_a_vista(self) -> list:
        if self.cena.exibicao == UNIFILAR:
            return []
        return self.caixas if self.apontada is None or self.apontada in self.caixas else [*self.caixas, self.apontada]

    def _pedir_caixa(self, x: int, y: int) -> None:
        """O mouse andou: a caixa sob ele sai na próxima vez do relógio, com a última posição."""
        if self.cena.edificio is None or not self.cena.edificio.ligacoes_metalicas:
            return
        self._pos_caixa = (x, y)
        if not self._tempo_caixa.isActive():
            self._tempo_caixa.start(self.ATRASO_PRESELECAO_MS)

    def _largar_caixa(self) -> None:
        """O mouse saiu do desenho, também para a barra desta mesma vista."""
        self._tempo_caixa.stop()
        if self.apontada is not None:
            self.apontar_caixa(None)

    def _esquecer_caixas(self) -> None:
        self._todas_as_caixas.esquecer()
        self.apontada = None

    def apontar_caixa(self, x: int | None, y: int | None = None) -> None:
        """MET.40: o mouse sobre a ligação, no pixel do VTK, mostra a caixa dela (x None: tira). A que está atrás de outra peça não aparece; a que já
        apareceu fica enquanto o mouse estiver nela, para dar tempo de clicar na aresta."""
        achadas = self._todas_as_caixas.achar(self.cena.edificio, self.renderer.pontos_na_tela, (x, y), TOLERANCIA_CLIQUE) if x is not None else []
        if self.apontada in achadas:
            atual, achadas = self.apontada, achadas[:achadas.index(self.apontada)]                  # só uma menor, de outra ligação, toma o lugar
        else:
            atual = None
        escondidos = self.cena.escondidos() if achadas else frozenset()
        achadas = [c for c in achadas if not c.pecas or any(self.cena.existe(i) and not self.cena._escondido(i, escondidos) for i in c.pecas)]  # noqa: SLF001
        sob = self.renderer.ponto_na_superficie(x, y, com_folga=False) if achadas else None
        self.apontada = next((c for c in achadas if c.perto(sob[0], PERTO_DA_LIGACAO)), atual) if sob is not None else atual
        if self._desenhar_caixas():
            self.renderer.desenhar()

    def caixa_no_pixel(self, x: int, y: int):
        """A caixa de ligação com uma aresta sob o pixel (do VTK), ou None."""
        return cx.no_ponto(self._caixas_a_vista(), lambda p: self.renderer.pontos_na_tela([p])[0], (x, y), TOLERANCIA_CLIQUE)

    # Ocultar e isolar são desta vista (D-27): a seleção do projeto (árvore, inspector, outras vistas) não muda; esta
    # vista só deixa de destacar o que escondeu e volta a destacar no "Mostrar tudo".
    def ocultar_selecao(self) -> None:
        if self.cena.selecao:
            self.cena.ocultar(self.cena.selecao)
            self.desenhar()
            self._avisar_mudancas()

    def isolar_selecao(self) -> None:
        if self.cena.selecao:
            self.cena.isolar(self.cena.selecao)
            self.desenhar()
            self._avisar_mudancas()

    def mostrar_tudo(self) -> None:
        self.cena.mostrar_tudo()
        self.cena.selecionar(self._pedida | self.cena.selecao)    # o pedido na árvore enquanto oculto aparece
        self.desenhar()
        self._avisar_mudancas()

    def layers_mudaram(self) -> None:
        """IU.LM1: a caixa de layers mudou o que aparece."""
        self.cena._avisar_visibilidade()  # noqa: SLF001
        self.cena.selecionar(self._pedida | self.cena.selecao)
        self.desenhar()
        self._avisar_mudancas()

    def alternar_transparencia(self) -> None:
        """Seleção toda transparente: volta ao normal; senão, fica toda transparente."""
        sel = self.cena.selecao
        if sel:
            self.cena.definir_transparencia(sel, not sel <= self.cena.transparentes)
            self.desenhar()
            self._avisar_mudancas()

    def _avisar_mudancas(self) -> None:
        """G.2: visibilidade, cor ou transparência mudou; a seleção pode ter perdido os ocultos."""
        self.visibilidadeMudou.emit()
        self.selecaoMudou.emit(self.cena.selecao)

    # --- cor por elemento (I.6, VIS-05) ---------------------------------------------------------
    def definir_cor_selecao(self, cor) -> None:
        """Cor (r, g, b de 0 a 1) dos selecionados nesta vista; None volta à cor do tipo."""
        if self.cena.selecao:
            self.cena.definir_cor(self.cena.selecao, cor)
            self.desenhar()
            self._avisar_mudancas()

    def limpar_cores(self) -> None:
        self.cena.definir_cor(list(self.cena.cores), None)
        self.desenhar()
        self._avisar_mudancas()

    def escolher_cor(self) -> None:
        from PySide6.QtWidgets import QColorDialog
        if not self.cena.selecao:
            return
        cor = QColorDialog.getColor(parent=self, title="Cor dos elementos selecionados")
        if cor.isValid():
            self.definir_cor_selecao((cor.redF(), cor.greenF(), cor.blueF()))

    # --- corte (I.4) ---------------------------------------------------------------------------
    def _caixa_mostrada(self):
        return self.cena.caixa(self.cena.mostrados() + self.cena.soltas_a_vista())

    def _desmarcar_planos(self, exceto: str | None = None) -> None:
        self.limpar_planos()
        for d, acao in self.planos.items():
            if d != exceto:
                acao.blockSignals(True)
                acao.setChecked(False)
                acao.blockSignals(False)

    def definir_plano_corte(self, ligado: bool, direcao: str = "Z") -> None:
        """Plano de corte pré-definido. Z: horizontal, mantém o que está abaixo, no topo do pavimento ativo (ou no meio
        do que aparece). X e Y: verticais no meio do que aparece, mantendo o lado longe da câmera da isométrica (ela
        fica em (1; −1; 1): mantém −X e +Y), que assim vê a seção cortada. Livre: inclinado (normal (1; 1; −1)/√3), mantém o lado para onde ela aponta. X, Y e Z
        só andam na própria direção; o livre também gira pelo manipulador."""
        self._tirar_manipulador()
        if not ligado:
            if not any(a.isChecked() for a in self.planos.values()):
                self.definir_planos([])
            return
        self._desmarcar_planos(exceto=direcao)
        self.caixa_corte.blockSignals(True)
        self.caixa_corte.setChecked(False)
        self.caixa_corte.blockSignals(False)
        self._desmarcar_corte_planta()
        caixa = self._caixa_mostrada()
        if caixa is None:
            self.planos[direcao].setChecked(False)
            return
        meio = ((caixa[0] + caixa[3]) / 2, (caixa[1] + caixa[4]) / 2, (caixa[2] + caixa[5]) / 2)
        if direcao == "Z":
            z = self._topo_do_pavimento_ativo()
            centro, normal = (meio[0], meio[1], meio[2] if z is None else z), (0.0, 0.0, -1.0)
        else:
            r = 1 / math.sqrt(3)
            centro, normal = meio, {"X": (-1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Livre": (r, r, -r)}[direcao]
        self.definir_planos([PlanoCorte(centro, normal)], 0)

    def _topo_do_pavimento_ativo(self) -> float | None:
        """Logo acima (1 cm) do topo das vigas e lajes do pavimento ativo, na primeira ocorrência: o corte mostra a
        forma do pavimento com os pilares que chegam de baixo cortados, como a planta de formas (o lance do pilar vai
        até o pavimento de cima e não entra na conta, D-27). Sem vigas nem lajes, a cota do pavimento."""
        ativo = self.cena.pavimento_ativo
        if ativo is None or self.cena.edificio is None:
            return None
        zs = [p.z1 for p in self.cena.prismas() if p.pavimento_id == ativo and p.tipo != "Pilar" and p.ocorrencia == 1]
        if zs:
            return max(zs) + 0.01
        pav = next((p for p in self.cena.edificio.pavimentos if p.id == ativo), None)
        return pav.cota + 0.01 if pav is not None else None

    def definir_caixa_corte(self, ligada: bool) -> None:
        """Caixa alinhada aos eixos em volta do que aparece, com folga; na tela, as faces se arrastam."""
        self._tirar_manipulador()
        if not ligada:
            self.cena.cortar(None)
            self.desenhar()
            return
        self._desmarcar_planos()
        self._desmarcar_corte_planta()
        caixa = self._caixa_mostrada()
        if caixa is None:
            self.caixa_corte.setChecked(False)
            return
        folga = [max((caixa[i + 3] - caixa[i]) * FOLGA_CAIXA, 0.05) for i in range(3)]
        minimo = tuple(caixa[i] - folga[i] for i in range(3))
        maximo = tuple(caixa[i + 3] + folga[i] for i in range(3))
        self.cena.cortar(CaixaCorte(minimo, maximo))
        if self.interator is not None:
            self._manipular_caixa(minimo, maximo)
        self.desenhar()

    def _sair_dos_outros_modos(self, novo: str) -> None:
        """Um modo de cliques de cada vez: o que começa (`novo`) desliga os outros, e só um atalho de Esc fica ligado (dois
        ligados são ambíguos para o Qt, que não dispara nenhum)."""
        if novo != "medicao" and self.modo_medicao is not None:
            self.definir_modo_medicao(None)
        if novo != "volumetria":
            self.encerrar_volumetria()
        if novo != "face" and self.corte_pela_face:
            self.definir_corte_pela_face(False)
        if novo != "caixa" and self._pontos_caixa is not None:
            self.cancelar_caixa_livre()
        if novo != "marcacao":
            if self.modo_marcacao is not None:
                self.definir_modo_marcacao(None)
            self.selecionar_marcacao(None)            # 04/12/2026: o Esc passa a ser do modo novo

    # --- caixa de corte livre (28/11/2026) ----------------------------------------------------------------------
    def iniciar_caixa_livre(self) -> None:
        """Os dois próximos cliques no modelo são os cantos opostos da caixa (em planta)."""
        self._sair_dos_outros_modos("caixa")
        self._pontos_caixa = []
        self.atalho_esc_caixa.setEnabled(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def cancelar_caixa_livre(self) -> None:
        self._pontos_caixa = None
        self.atalho_esc_caixa.setEnabled(False)
        self.unsetCursor()

    def _clique_de_caixa(self, x: int, y: int) -> None:
        captura = self._captura_no_pixel(x, y, self._shift_apertado())
        if captura is not None:
            self.registrar_canto_caixa(captura[0])

    def registrar_canto_caixa(self, ponto) -> bool:
        """Um canto da caixa livre; no segundo, cria a caixa (`criar_caixa_livre`). Devolve se criou."""
        if self._pontos_caixa is None:
            return False
        self._pontos_caixa.append(tuple(float(c) for c in ponto))
        if len(self._pontos_caixa) < 2:
            return False
        a, b = self._pontos_caixa
        self.cancelar_caixa_livre()
        return self.criar_caixa_livre(a, b)

    def criar_caixa_livre(self, a, b) -> bool:
        """Caixa de corte livre com os cantos opostos `a` e `b` em planta (lado mínimo de 0,5 m) e a altura do que
        aparece (com a folga da caixa); nasce alinhada aos eixos e gira no manipulador."""
        mostrada = self._caixa_mostrada()
        if mostrada is None:
            return False
        minimo, maximo = [], []
        for i in range(2):
            lo, hi = min(a[i], b[i]), max(a[i], b[i])
            if hi - lo < LADO_MINIMO_CAIXA:
                meio = (lo + hi) / 2
                lo, hi = meio - LADO_MINIMO_CAIXA / 2, meio + LADO_MINIMO_CAIXA / 2
            minimo.append(lo)
            maximo.append(hi)
        folga = max((mostrada[5] - mostrada[2]) * FOLGA_CAIXA, 0.05)
        minimo.append(mostrada[2] - folga)
        maximo.append(mostrada[5] + folga)
        self.ajustar_caixa_corte(minimo, maximo, livre=True)
        self.caixaLivreCriada.emit()
        return True

    def ajustar_caixa_corte(self, minimo, maximo, livre: bool = False, eixos=None) -> None:
        """Caixa de corte com limites dados (liga a caixa se estiver desligada). `livre`: a caixa gira no manipulador
        (`eixos` = os dela; sem eixos, os globais)."""
        if not self.caixa_corte.isChecked():
            self.caixa_corte.blockSignals(True)          # sem criar a caixa padrão em volta de tudo
            self.caixa_corte.setChecked(True)
            self.caixa_corte.blockSignals(False)
            self._desmarcar_planos()
            self._desmarcar_corte_planta()
        self._tirar_manipulador()
        if livre and eixos is None:
            eixos = EIXOS_GLOBAIS
        self.cena.cortar(CaixaCorte(tuple(minimo), tuple(maximo), tuple(eixos) if livre else None))
        if self.interator is not None:
            self._manipular_caixa(minimo, maximo, livre=livre, eixos=eixos if livre else None)
        self.desenhar()

    def mostrar_corte_da_planta(self, corte) -> bool:
        """J.1q (PLA-10): o corte da planta no 3D. Fica só o que está entre o plano do corte e o fundo da caixa de
        escopo, no trecho a → b, com a seção cortada hachurada; a câmera vai de frente para o plano (ortogonal),
        como o desenho do corte, mas com as faces iluminadas (corte renderizado, D-40). Falso se o corte não tem
        comprimento."""
        try:
            regiao = regiao_do_corte_da_planta(corte)
        except ValueError:
            return False
        self._tirar_manipulador()
        self._desmarcar_planos()
        for botao in (self.caixa_corte,):
            botao.blockSignals(True)
            botao.setChecked(False)
            botao.blockSignals(False)
        self.corte_planta.blockSignals(True)
        self.corte_planta.setEnabled(True)
        self.corte_planta.setChecked(True)
        self.corte_planta.setText(f"Corte da planta {regiao.titulo}".strip())
        self.corte_planta.blockSignals(False)
        cam = self.cena.ver_corte(regiao, corte.a, corte.b, corte.profundidade)
        self.ortogonal.blockSignals(True)
        self.ortogonal.setChecked(cam.ortogonal)
        self.ortogonal.blockSignals(False)
        self._rotular_projecao()
        self.desenhar()
        return True

    def _alternar_corte_planta(self, ligado: bool) -> None:
        if not ligado:                                # desmarcado no menu: tira o corte
            self.corte_planta.setEnabled(False)
            self.cena.cortar(None)
            self.desenhar()

    def _desmarcar_corte_planta(self) -> None:
        self.corte_planta.blockSignals(True)
        self.corte_planta.setChecked(False)
        self.corte_planta.setEnabled(False)
        self.corte_planta.blockSignals(False)

    def _tirar_manipulador(self) -> None:
        if self._manipulador is not None:
            self._manipulador.Off()
            self._manipulador = None
        self.plano_aceso = None
        self.concluir_plano_acao.setEnabled(False)
        self.inverter_plano_acao.setEnabled(False)
        self._desenhar_planos()

    # --- estado da vista (Vistas salvas, 28/11/2026) --------------------------------------------------------------
    def estado_3d(self, ifc_ocultos=()) -> dict:
        """Corte, modo, pavimento, ocultar, isolar, transparência e cor desta vista (`estructo.modelo.estado_vista`)."""
        from estructo.modelo.estado_vista import estado_da_cena
        return estado_da_cena(self.cena, self.plano_ligado() or "", ifc_ocultos)

    def aplicar_camera(self, camera: dict) -> None:
        """A câmera guardada (anotação ou vista salva), com o botão da projeção acompanhando."""
        from estructo.modelo.estado_vista import camera_de_dados
        cam = camera_de_dados(camera)
        self.cena.camera = cam
        self.renderer.definir_camera(cam)
        self.ortogonal.blockSignals(True)
        self.ortogonal.setChecked(cam.ortogonal)
        self.ortogonal.blockSignals(False)
        self._rotular_projecao()

    def aplicar_estado_3d(self, estado: dict, camera: dict | None = None) -> None:
        """Volta ao estado guardado: modo e pavimento, visibilidade, corte (concluído, como no Trimble) e câmera.
        Chaves de elementos que não existem mais ficam de fora sem erro (a cena só esconde o que existe)."""
        from estructo.cena3d import RegiaoCorte
        from estructo.modelo.estado_vista import completar, corte_de_dados
        e = completar(estado)
        cena = self.cena
        pavs = {p.id for p in cena.edificio.pavimentos} if cena.edificio is not None else set()
        pav = e["pavimento"] if e["pavimento"] in pavs else None
        self.modo.blockSignals(True)
        self.modo.setCurrentIndex(max(0, self.modo.findData(e["modo"])))
        self.modo.blockSignals(False)
        cena.definir_modo(e["modo"], pav)
        cena.ocultos = frozenset(e["ocultos"])
        cena.isolados = None if e["isolados"] is None else frozenset(e["isolados"])
        cena.transparentes = frozenset(e["transparentes"])
        cena.opacidades = {k: float(v) for k, v in e["opacidades"].items()}
        cena.cores = {k: tuple(float(c) for c in v) for k, v in e["cores"].items()}
        cena.renderer.definir_cores(cena.cores_efetivas())
        cena._avisar_visibilidade()
        self.definir_exibicao(e["exibicao"])
        # corte: tudo desligado e o guardado ligado sem disparar os botões (que criariam um corte padrão)
        self._tirar_manipulador()
        self._desmarcar_planos()
        self.caixa_corte.blockSignals(True)
        self.caixa_corte.setChecked(False)
        self.caixa_corte.blockSignals(False)
        self._desmarcar_corte_planta()
        corte = corte_de_dados(e["corte"])
        cena.cortar(corte)
        tipo = e["corte"].get("tipo") if e["corte"] else None
        if tipo == "plano":
            acao = self.planos.get(e["corte"].get("direcao", "Livre")) or self.planos["Livre"]
            acao.blockSignals(True)
            acao.setChecked(True)
            acao.blockSignals(False)
            self.definir_planos([corte])
        elif tipo == "caixa":
            self.caixa_corte.blockSignals(True)
            self.caixa_corte.setChecked(True)
            self.caixa_corte.blockSignals(False)
        elif isinstance(corte, RegiaoCorte) and corte.titulo == TITULO_PLANOS:
            self.definir_planos(corte.planos())
        elif isinstance(corte, RegiaoCorte):
            self.corte_planta.blockSignals(True)
            self.corte_planta.setEnabled(True)
            self.corte_planta.setChecked(True)
            self.corte_planta.setText(f"Corte da planta {corte.titulo}".strip())
            self.corte_planta.blockSignals(False)
        if camera:
            self.aplicar_camera(camera)
        self.desenhar()
        self._avisar_mudancas()
        self._camera_mudou()

    # --- marcações (thread «Visualizador 3D», 27/11/2026) ------------------------------------------------------
    def marcacoes(self):
        """A camada das marcações desta vista (criada na primeira vez)."""
        if self.camada_marcacoes is None:
            from estructo_ui.vista3d.marcacoes import CamadaMarcacoes
            self.camada_marcacoes = CamadaMarcacoes(self.renderer)
        return self.camada_marcacoes

    def definir_modo_marcacao(self, tipo: str | None) -> None:
        """Liga a ferramenta de marcação `tipo` (Nuvem, Seta, Linha, Texto, Desenho) ou desliga (None)."""
        if tipo is not None:
            self._sair_dos_outros_modos("marcacao")
        self.modo_marcacao = tipo
        self._traco = []
        if self.camada_marcacoes is not None:
            self.camada_marcacoes.previa = None
        self._sincronizar_atalhos_marcacao()
        self.desenhar()

    def _marcacao_do_traco(self, tela) -> Marcacao:
        c = self.marcacoes()
        if self.modo_marcacao == "Desenho":
            pontos = [c.ponto_3d(*p) for p in tela]
        else:
            pontos = [c.ponto_3d(*tela[0]), c.ponto_3d(*tela[-1])]
        return Marcacao(self.modo_marcacao, pontos, cor=self.cor_marcacao)

    def comecar_marcacao(self, x: float, y: float) -> None:
        if self.camada_marcacoes is not None and self.camada_marcacoes.selecionada is not None:
            self.camada_marcacoes.selecionada = None     # desenhar outra solta a escolhida
            self._sincronizar_atalhos_marcacao()
        self._traco = [(float(x), float(y))]

    def continuar_marcacao(self, x: float, y: float) -> None:
        if not self._traco:
            return
        if self.modo_marcacao == "Desenho":
            if math.dist(self._traco[-1], (x, y)) >= 3.0:        # um ponto a cada 3 px do traço
                self._traco.append((float(x), float(y)))
        else:
            self._traco[1:] = [(float(x), float(y))]
        c = self.marcacoes()
        c.previa = self._marcacao_do_traco(self._traco) if len(self._traco) >= 2 else None
        self.desenhar()

    def terminar_marcacao(self, x: float, y: float) -> Marcacao | None:
        """Fim do arrasto: a marcação entra na vista (um clique sem arrasto não marca nada). No texto, pede o texto."""
        if not self._traco:
            return None
        self.continuar_marcacao(x, y)
        tela, self._traco = self._traco, []
        c = self.marcacoes()
        c.previa = None
        if len(tela) < 2 or math.dist(tela[0], tela[-1]) <= TOLERANCIA_CLIQUE and self.modo_marcacao != "Desenho":
            self.desenhar()
            return None
        m = self._marcacao_do_traco(tela)
        if m.tipo == "Texto":
            m.texto = (self.pedir_texto() or "").strip()
            if not m.texto:
                self.desenhar()
                return None
        c.registrar()
        c.marcacoes.append(m)
        self._sincronizar_atalhos_marcacao()
        self.desenhar()
        return m

    def pedir_texto(self) -> str:
        """O texto da marcação Texto (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getText(self, "Texto da marcação", "Texto:")
        return texto if ok else ""

    def desfazer_marcacao(self) -> None:
        """Desfazer (botão da barra ou Ctrl+Z): volta a última mudança das marcações (nova, apagada, movida, todas
        apagadas); sem histórico (marcações de uma vista salva), tira a última, como antes."""
        c = self.camada_marcacoes
        if c is None:
            return
        if not c.desfazer() and c.marcacoes:
            c.marcacoes.pop()
        self._sincronizar_atalhos_marcacao()
        self.desenhar()

    def limpar_marcacoes(self, registrar: bool = True) -> None:
        """Lixeira da barra: apaga todas as marcações da vista (Ctrl+Z traz de volta). `registrar=False` (captura que
        levou as marcações para a anotação): sai também o histórico."""
        c = self.camada_marcacoes
        if c is None:
            return
        if registrar:
            if c.marcacoes:
                c.registrar()
            c.marcacoes, c.selecionada, c.previa = [], None, None
            c.atualizar()
        else:
            c.limpar()
        self._sincronizar_atalhos_marcacao()
        self.desenhar()

    # --- seleção e edição das marcações (pedido do Eng. Rodrigo de 04/12/2026) ---------------------------------------
    def marcacao_selecionada(self) -> Marcacao | None:
        return self.camada_marcacoes.selecionada if self.camada_marcacoes is not None else None

    def _outro_modo_ligado(self) -> bool:
        return self.modo_medicao is not None or self.modo_volumetria is not None or self._pontos_caixa is not None

    def selecionar_marcacao(self, m: Marcacao | None) -> None:
        c = self.marcacoes() if m is not None else self.camada_marcacoes
        if c is None or c.selecionada is m:
            return
        c.selecionada = m
        self._sincronizar_atalhos_marcacao()
        self.desenhar()

    def desselecionar_marcacao(self) -> bool:
        """Esc com uma marcação escolhida: solta a escolha (True); sem escolha, False (o Esc segue para quem for)."""
        if self.marcacao_selecionada() is None:
            return False
        self.selecionar_marcacao(None)
        return True

    def escolher_marcacao_no_pixel(self, x: float, y: float) -> bool:
        """Clique: a marcação sob o pixel fica escolhida (True); no resto, solta a escolhida e o clique segue."""
        c = self.camada_marcacoes
        if c is None or not c.marcacoes:
            return False
        m = c.marcacao_no_pixel(x, y)
        self.selecionar_marcacao(m)
        if m is not None and self._segundo_clique(m, x, y):
            self.editar_texto_marcacao(m)
        return m is not None

    def pegar_marcacao(self, x: float, y: float) -> bool:
        """Botão esquerdo apertado: começa a arrastar o grip da marcação escolhida, a escolhida inteira (sobre a linha
        dela) ou, na Marcação, a que estiver sob o cursor (escolhe e arrasta, como na planta). True se pegou."""
        c = self.camada_marcacoes
        if c is None or not c.marcacoes or self._outro_modo_ligado():
            return False
        m, alvos = c.selecionada, None
        if m is not None:
            lista = c.grips(m)
            k = mt.grip_no_ponto((x, y), lista)
            if k is not None:
                alvos = lista[k][1]
            elif c.marcacao_no_pixel(x, y) is m:
                alvos = mt.todos_os_alvos(len(m.pontos))
        if alvos is None and self.modo_marcacao is not None:
            m = c.marcacao_no_pixel(x, y)
            if m is not None:
                self.selecionar_marcacao(m)
                alvos = mt.todos_os_alvos(len(m.pontos))
        if alvos is None:
            return False
        self._edicao_marcacao = {"m": m, "alvos": alvos, "inicio": (float(x), float(y)),
                                 "tela": [c.na_tela(p) for p in m.pontos], "z": c.profundidades(m),
                                 "pontos": list(m.pontos), "registrado": False}
        return True

    def arrastar_marcacao(self, x: float, y: float) -> None:
        """Arrasto: os pontos andam na tela e voltam ao 3D na mesma profundidade (a marcação fica presa ao modelo)."""
        e, c = self._edicao_marcacao, self.camada_marcacoes
        if e is None or c is None:
            return
        dx, dy = float(x) - e["inicio"][0], float(y) - e["inicio"][1]
        if not e["registrado"]:
            if max(abs(dx), abs(dy)) <= TOLERANCIA_CLIQUE:
                return
            c.registrar()                                 # um Ctrl+Z desfaz o arrasto inteiro
            e["registrado"] = True
        tela = mt.arrastar(e["tela"], e["alvos"], dx, dy)
        e["m"].pontos = [c.do_pixel_na_profundidade(px, py, z) for (px, py), z in zip(tela, e["z"])]
        self.desenhar()

    def soltar_marcacao(self, x: float, y: float) -> None:
        if self._edicao_marcacao is None:
            return
        e = self._edicao_marcacao
        self.arrastar_marcacao(x, y)
        self._edicao_marcacao = None
        self._sincronizar_atalhos_marcacao()
        self.desenhar()
        if not e["registrado"] and self._segundo_clique(e["m"], *e["inicio"]):   # soltou sem arrastar: um clique
            self.editar_texto_marcacao(e["m"])

    # --- texto da marcação editado no lugar (pedido do Eng. Rodrigo de 05/12/2026) ----------------------------------
    def _segundo_clique(self, m: Marcacao, x: float, y: float) -> bool:
        """Guarda o clique na marcação `m`; True se ele fecha um duplo clique (o anterior foi na mesma marcação, no
        mesmo lugar e dentro do intervalo do duplo clique do sistema). Pelo tempo, e não pelo evento de duplo clique do
        Qt, porque o 1º clique pode ter passado pela seleção e o 2º pelo arrasto da escolhida (como em `clicar`)."""
        from PySide6.QtWidgets import QApplication
        agora = time.monotonic()
        anterior, self._clique_marcacao = self._clique_marcacao, (agora, float(x), float(y), m.id)
        if (anterior is not None and anterior[3] == m.id
                and agora - anterior[0] <= QApplication.doubleClickInterval() / 1000.0
                and max(abs(x - anterior[1]), abs(y - anterior[2])) <= TOLERANCIA_CLIQUE):
            self._clique_marcacao = None
            return True
        return False

    def editando_texto_marcacao(self) -> bool:
        return self._texto_em_edicao is not None

    def editar_texto_marcacao(self, m: Marcacao) -> bool:
        """Abre a caixa de edição por cima das letras da marcação Texto `m`, com o texto atual escolhido (digitar
        troca tudo). Enter ou clicar fora confirma; Esc cancela. Outros tipos: False."""
        from estructo_ui.vista3d import marcacoes as mk
        c = self.camada_marcacoes
        if c is None or m not in c.marcacoes or m.tipo != "Texto" or len(m.pontos) != 2:
            return False
        if self._texto_em_edicao is not None:
            self.confirmar_texto_marcacao()
        caixa = c._caixa_texto(m)
        if caixa is None:
            return False
        self.selecionar_marcacao(m)
        ed = self.editor_texto_marcacao
        if ed is None:
            ed = self.editor_texto_marcacao = mk.editor_texto(self)
            ed.returnPressed.connect(self.confirmar_texto_marcacao)
            ed.editingFinished.connect(self.confirmar_texto_marcacao)     # perdeu o foco (clique fora, órbita)
            ed.cancelado.connect(self.cancelar_texto_marcacao)
            ed.textChanged.connect(lambda _t: mk.ajustar_largura(ed))
        area = self.area_desenho
        escala = area.devicePixelRatioF() or 1.0
        self._texto_em_edicao = m
        mk.preparar_editor(ed, m, caixa, escala)
        # pixel do VTK (origem embaixo, pixels físicos) → ponto do Qt na vista (o inverso de
        # QVTKRenderWindowInteractor._setEventInformation); a caixa centrada na altura das letras
        x0, y0, _x1, y1 = caixa
        altura_vtk = self.renderer.ren.GetSize()[1] / escala
        topo = area.mapTo(self, QPoint(round(x0 / escala), round(altura_vtk - 1 - y1 / escala)))
        altura_letras = (y1 - y0) / escala
        ed.move(topo.x() - 2, round(topo.y() + (altura_letras - ed.height()) / 2))
        ed.show()
        ed.raise_()
        ed.setFocus()
        return True

    def confirmar_texto_marcacao(self) -> bool:
        """Enter (ou a caixa perdeu o foco): o texto novo entra na marcação (um Ctrl+Z volta o anterior). Texto vazio
        ou igual não muda nada (a marcação sai pelo Delete)."""
        m, self._texto_em_edicao = self._texto_em_edicao, None
        if m is None:
            return False
        ed = self.editor_texto_marcacao
        novo = ed.text().strip()
        ed.hide()
        c = self.camada_marcacoes
        mudou = c is not None and m in c.marcacoes and bool(novo) and novo != m.texto
        if mudou:
            c.registrar()
            m.texto = novo
        self._sincronizar_atalhos_marcacao()
        self.area_desenho.setFocus()
        self.desenhar()
        return mudou

    def cancelar_texto_marcacao(self) -> None:
        """Esc na caixa: fecha sem mudar o texto (a marcação continua escolhida)."""
        if self._texto_em_edicao is None:
            return
        self._texto_em_edicao = None
        self.editor_texto_marcacao.hide()
        self.area_desenho.setFocus()
        self.desenhar()

    def apagar_marcacao_selecionada(self) -> bool:
        """Delete (ou o mesmo pela barra): a marcação escolhida sai da vista (Ctrl+Z traz de volta)."""
        c = self.camada_marcacoes
        m = self.marcacao_selecionada()
        if c is None or m is None:
            return False
        c.registrar()
        c.marcacoes = [k for k in c.marcacoes if k is not m]
        c.selecionada = None
        self._sincronizar_atalhos_marcacao()
        self.desenhar()
        return True

    def _sincronizar_atalhos_marcacao(self) -> None:
        """Delete, Ctrl+Z e Esc das marcações só ligados com o que fazer (nunca dois atalhos da mesma tecla)."""
        c = self.camada_marcacoes
        escolhida = c is not None and c.selecionada is not None
        livre = not self._outro_modo_ligado()
        self.atalho_apagar_marcacao.setEnabled(escolhida and livre)
        self.atalho_desfazer_marcacao.setEnabled(c is not None and bool(c.historico) and livre)
        # na Marcação o Esc é da janela (solta a escolhida e, sem escolha, conclui): JanelaVista3D.marcar
        self.atalho_esc_marcacao.setEnabled(escolhida and livre and self.modo_marcacao is None)

    # --- medição 3D (pedidos de 10/11/2026) -----------------------------------------------------
    def definir_modo_medicao(self, modo: str | None) -> None:
        if modo is not None:
            self._sair_dos_outros_modos("medicao")
        for m, acao in self.modos_medicao.items():
            acao.blockSignals(True)
            acao.setChecked(m == modo)
            acao.blockSignals(False)
        self.modo_medicao = modo
        self._pontos_medicao = []
        self._previa_medicao = None
        self.medir.setText(f"Medir: {modo.lower()}" if modo else "Medir")
        self.medir.setDown(modo is not None)
        self.atalho_esc_medicao.setEnabled(modo is not None)
        self._sincronizar_rapidos()
        self._desenhar_medicoes()
        self.desenhar()

    def _captura_no_pixel(self, x: int, y: int, livre: bool = False):
        """J.21: o que a medição captura sob o pixel: (ponto, normal, tipo) com tipo "vertice" (o vértice do
        triângulo a até RAIO_VERTICE_PX na tela) ou "face" (o ponto da face); None no vazio. Livre (Shift): sem o ímã
        do vértice, o ponto clicado."""
        achado = self.renderer.ponto_na_superficie(x, y)
        if achado is None:
            return None
        ponto, normal, vertices = achado
        if livre:
            return tuple(ponto), normal, "face"
        perto = min(vertices, key=lambda v: math.dist(self.renderer.ponto_na_tela(v), (x, y)), default=None)
        if perto is not None and math.dist(self.renderer.ponto_na_tela(perto), (x, y)) <= RAIO_VERTICE_PX:
            return tuple(perto), normal, "vertice"
        return tuple(ponto), normal, "face"

    @staticmethod
    def _shift_apertado() -> bool:
        from PySide6.QtWidgets import QApplication
        return bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)

    def _clique_de_medicao(self, x: int, y: int) -> None:
        livre = self._shift_apertado()
        captura = self._captura_no_pixel(x, y, livre)
        if captura is None:
            return
        ponto, normal, tipo = captura
        self.registrar_ponto_medicao(ponto, normal, vertice=tipo == "vertice", livre=livre)

    def _segundo_ponto(self, ponto, normal, vertice: bool, livre: bool):
        """J.21: o 2º ponto da distância pela captura do domínio (vértice, perpendicular, ortogonal ou livre)."""
        from estructo.geometria import medicao3d as md
        tipo1 = self._tipo_primeiro_ponto
        tipo2 = "vertice" if vertice else ("face" if normal is not None else "livre")
        return md.segundo_ponto_distancia(self._pontos_medicao[0], tipo1, ponto, tipo2, normal, livre)

    def registrar_ponto_medicao(self, ponto, normal=None, vertice: bool = False, livre: bool = False):
        """Um ponto da medição em curso. Na distância (J.21), o segundo ponto é capturado pela regra de
        `medicao3d.segundo_ponto_distancia`: vértice → vértice livre; vértice → face, o pé da perpendicular;
        face → face, ao longo do eixo global da normal da outra face; Shift, o ponto clicado. Devolve a medição
        pronta, ou None."""
        from estructo.geometria import medicao3d as md
        if self.modo_medicao is None:
            return None
        ponto = tuple(float(c) for c in ponto)
        como = ""
        if self.modo_medicao == "Distância" and len(self._pontos_medicao) == 1:
            ponto, como = self._segundo_ponto(ponto, normal, vertice, livre)
        elif not self._pontos_medicao:
            self._tipo_primeiro_ponto = ("vertice" if vertice else
                                         ("face" if normal is not None and not livre else "livre"))
        self._pontos_medicao.append(ponto)
        self._previa_medicao = None
        pronta = None
        if len(self._pontos_medicao) == md.PONTOS_POR_MODO[self.modo_medicao]:
            try:
                pronta = md.Medicao(self.modo_medicao, tuple(self._pontos_medicao),
                                    como == "perpendicular" or como.startswith("ortogonal"), como)
                pronta.texto()
                self.medicoes.append(pronta)
            except ValueError:
                pronta = None                         # ângulo com lado nulo: descarta e recomeça
            self._pontos_medicao = []
        self._desenhar_medicoes()
        self.desenhar()
        return pronta

    def previa_de_medicao(self, x: int, y: int):
        """J.21: ao passar o mouse medindo, o ponto que o clique capturaria (marca) e, na distância com o 1º ponto
        dado, a linha até ele com o valor. Devolve (ponto, como) ou None."""
        if self.modo_medicao is None:
            return None
        livre = self._shift_apertado()
        captura = self._captura_no_pixel(x, y, livre)
        previa = None
        if captura is not None:
            ponto, normal, tipo = captura
            como = "livre" if livre else tipo
            if self.modo_medicao == "Distância" and len(self._pontos_medicao) == 1:
                ponto, como = self._segundo_ponto(ponto, normal, tipo == "vertice", livre)
            previa = (tuple(float(c) for c in ponto), como)
        if previa != self._previa_medicao:
            self._previa_medicao = previa
            self._desenhar_medicoes()
            self.desenhar()
        return previa

    # --- criação de sólidos de volumetria pelo 3D (N.2b, D-103) -------------------------------------
    def iniciar_volumetria(self, tipo: str, ativa=None) -> None:
        """Os cliques passam a ser pontos do sólido `tipo` (Caixa, Cilindro, Cone, Extrusão, Revolução). `ativa`: diz
        se o comando continua (o mesmo comando corre na planta; terminado lá, o 3D volta a selecionar)."""
        from estructo.modelo.volumetria import CLIQUES
        if tipo not in CLIQUES:                          # os sólidos e o objeto paramétrico (N.4c2)
            raise ValueError(tipo)
        self._sair_dos_outros_modos("volumetria")
        self.modo_volumetria, self._volumetria_ativa, self._pontos_volumetria = tipo, ativa, []
        self.atalho_esc_volumetria.setEnabled(True)
        self.definir_previa([])

    def encerrar_volumetria(self) -> None:
        if self.modo_volumetria is None:
            return
        self.modo_volumetria, self._volumetria_ativa, self._pontos_volumetria = None, None, []
        self.atalho_esc_volumetria.setEnabled(False)
        self.definir_previa([])

    def _volumetria_continua(self) -> bool:
        if self._volumetria_ativa is not None and not self._volumetria_ativa():
            self.encerrar_volumetria()
            return False
        return True

    def ponto_de_volumetria(self, x: int, y: int, livre: bool = False):
        """O ponto (m) que o clique em (x, y) dá: o 1º na superfície sob o cursor (vértice com o ímã, como na medição);
        os seguintes no plano horizontal da base, o vértice capturado levado para esse plano (D-103). None no vazio."""
        from estructo.modelo.volumetria import ponto_no_plano_horizontal
        captura = self._captura_no_pixel(x, y, livre)
        if not self._pontos_volumetria:
            return None if captura is None else tuple(float(c) for c in captura[0])
        z0 = self._pontos_volumetria[0][2]
        if captura is not None and captura[2] == "vertice":
            return float(captura[0][0]), float(captura[0][1]), z0
        raio = self.renderer.raio_no_pixel(x, y)
        xy = ponto_no_plano_horizontal(*raio, z0) if raio is not None else None
        return None if xy is None else (xy[0], xy[1], z0)

    def _clique_de_volumetria(self, x: int, y: int) -> None:
        ponto = self.ponto_de_volumetria(x, y, self._shift_apertado())
        if ponto is not None:
            self.registrar_ponto_volumetria(ponto)

    def registrar_ponto_volumetria(self, ponto) -> bool:
        """Um ponto do sólido em criação; com os pontos que o tipo pede (a extrusão termina no Enter), pede o sólido
        (`volumetriaPedida`) e encerra. Devolve se pediu."""
        from estructo.modelo.volumetria import ATE_O_ENTER, CLIQUES
        if self.modo_volumetria is None:
            return False
        self._pontos_volumetria.append(tuple(float(c) for c in ponto))
        if self.modo_volumetria not in ATE_O_ENTER and len(self._pontos_volumetria) >= CLIQUES[self.modo_volumetria]:
            return self._pedir_volumetria()
        return False

    def concluir_volumetria(self) -> bool:
        """Enter: conclui a extrusão (contorno) ou a varredura (caminho, N.4c1) com os pontos já clicados."""
        from estructo.modelo.volumetria import ATE_O_ENTER, CLIQUES
        if self.modo_volumetria not in ATE_O_ENTER or len(self._pontos_volumetria) < CLIQUES[self.modo_volumetria]:
            return False
        return self._pedir_volumetria()

    def _pedir_volumetria(self) -> bool:
        tipo, pontos = self.modo_volumetria, list(self._pontos_volumetria)
        self.encerrar_volumetria()
        self.volumetriaPedida.emit(tipo, pontos)
        return True

    def previa_de_volumetria(self, x: int, y: int) -> list:
        """A prévia do sólido com o ponto sob o cursor (a mesma geometria do modelo); devolve os prismas."""
        from estructo.geometria.previa import solidos_da_previa_3d
        if self.modo_volumetria is None or not self._volumetria_continua() or self.cena.edificio is None:
            return []
        from estructo.modelo.volumetria import PARAMETRICO
        if not self._pontos_volumetria and self.modo_volumetria != PARAMETRICO:   # antes do 1º ponto: nenhuma prévia
            # sobra na vista (o paramétrico, N.4c2, já aparece no cursor)
            self.definir_previa([])
            return []
        ponto = self.ponto_de_volumetria(x, y, self._shift_apertado())
        pontos = self._pontos_volumetria + ([ponto] if ponto is not None else [])
        prismas = solidos_da_previa_3d(self.cena.edificio, self.modo_volumetria, pontos)
        self.definir_previa(prismas)
        return prismas

    def limpar_medicoes(self) -> None:
        self.medicoes = []
        self._pontos_medicao = []
        self._previa_medicao = None
        self._desenhar_medicoes()
        self.desenhar()

    def _desenhar_medicoes(self) -> None:
        def _rotulo_por_cima(texto, posicao):
            """J.21: rótulo da medição sempre à frente do modelo (texto 2D ancorado no ponto 3D), para não sumir atrás
            de laje ou pilar como o texto em 3D sumia."""
            from vtkmodules.vtkRenderingCore import vtkTextActor
            rotulo = vtkTextActor()
            rotulo.SetInput(texto)
            rotulo.GetPositionCoordinate().SetCoordinateSystemToWorld()
            rotulo.GetPositionCoordinate().SetValue(*posicao)
            rotulo.PickableOff()
            return rotulo

        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        for ator in self._atores_medicao:
            self.renderer.ren.RemoveActor(ator)
        self._atores_medicao = []
        pts, linhas, marcas = vtkPoints(), vtkCellArray(), vtkCellArray()

        def ponto(p) -> int:
            return pts.InsertNextPoint(*p)

        def linha(a, b) -> None:
            linhas.InsertNextCell(2)
            linhas.InsertCellPoint(ponto(a))
            linhas.InsertCellPoint(ponto(b))

        def marca(p) -> None:
            marcas.InsertNextCell(1)
            marcas.InsertCellPoint(ponto(p))
        for m in self.medicoes:
            for p in m.pontos:
                marca(p)
            if m.modo in ("Distância", "Inclinação"):
                linha(*m.pontos)
            elif m.modo == "Ângulo":
                v, a, b = (np.asarray(q, dtype=float) for q in m.pontos)
                linha(v, a)
                linha(v, b)
                r = 0.3 * min(np.linalg.norm(a - v), np.linalg.norm(b - v))
                ua, ub = (a - v) / np.linalg.norm(a - v), (b - v) / np.linalg.norm(b - v)
                arco = [v + r * (ua * (1 - t) + ub * t) / max(np.linalg.norm(ua * (1 - t) + ub * t), 1e-9)
                        for t in np.linspace(0.0, 1.0, 17)]
                for q0, q1 in zip(arco, arco[1:]):
                    linha(q0, q1)
            rotulo = _rotulo_por_cima(m.texto(), m.posicao_do_texto())
            tp = rotulo.GetTextProperty()
            tp.SetFontSize(12)
            tp.BoldOn()
            tp.SetColor(1.0, 1.0, 1.0)
            tp.SetBackgroundColor(*COR_MEDICAO)
            tp.SetBackgroundOpacity(1.0)
            if m.modo == "Ponto único":
                tp.SetJustificationToLeft()
                rotulo.SetInput("   " + m.texto())          # afastado da marca do ponto
            else:
                tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToCentered()
            self.renderer.ren.AddActor(rotulo)
            self._atores_medicao.append(rotulo)
        for p in self._pontos_medicao:              # pontos da medição em curso
            marca(p)
        previa = self._previa_medicao
        if previa is not None:                      # J.21: o ponto capturado sob o mouse e a linha até ele
            marca(previa[0])
            if self.modo_medicao == "Distância" and len(self._pontos_medicao) == 1:
                linha(self._pontos_medicao[0], previa[0])
                from estructo.geometria import medicao3d as md
                m = md.Medicao("Distância", (self._pontos_medicao[0], previa[0]),
                               previa[1] == "perpendicular" or previa[1].startswith("ortogonal"), previa[1])
                rotulo = _rotulo_por_cima(m.texto(), m.posicao_do_texto())
                tp = rotulo.GetTextProperty()
                tp.SetFontSize(12)
                tp.SetColor(*COR_MEDICAO)
                tp.SetBackgroundColor(1.0, 1.0, 1.0)
                tp.SetBackgroundOpacity(0.85)
                tp.SetJustificationToCentered()
                tp.SetVerticalJustificationToCentered()
                self.renderer.ren.AddActor(rotulo)
                self._atores_medicao.append(rotulo)
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(linhas)
        poly.SetVerts(marcas)
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(poly)
        ator = vtkActor()
        ator.SetMapper(mapper)
        ator.PickableOff()
        pr = ator.GetProperty()
        pr.LightingOff()
        pr.SetColor(*COR_MEDICAO)
        pr.SetLineWidth(2.0)
        pr.SetPointSize(9.0)
        pr.RenderPointsAsSpheresOn()
        self.renderer.ren.AddActor(ator)
        self._atores_medicao.append(ator)

    # --- J.6 (5.1, MOD-04): marcadores da consistência --------------------------------------------------------
    def definir_marcadores(self, marcadores) -> None:
        """Ocorrências da consistência no 3D: um "!" vermelho (erro) ou âmbar (aviso) logo acima da planta do
        elemento, na primeira ocorrência do pavimento; o clique no marcador escolhe o elemento."""
        edificio = self.cena.edificio
        cotas = {p.id: p.cota for p in edificio.pavimentos} if edificio is not None else {}
        novos = [(m, (m.ponto[0], m.ponto[1], cotas[m.pavimento_id] + 0.10))
                 for m in marcadores if m.pavimento_id in cotas]
        if novos == self.marcadores and len(self._atores_marcadores) == len(novos):
            return                          # J.7: os mesmos marcadores; os atores ficam
        self.marcadores = novos
        self._desenhar_marcadores()
        self.desenhar()

    def _desenhar_marcadores(self) -> None:
        from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
        for ator in self._atores_marcadores:
            self.renderer.ren.RemoveActor(ator)
        self._atores_marcadores = []
        for m, ponto in self.marcadores:
            ator = vtkBillboardTextActor3D()
            ator.SetInput(" ! ")
            ator.SetPosition(*ponto)
            ator.PickableOff()
            tp = ator.GetTextProperty()
            tp.SetFontSize(14)
            tp.BoldOn()
            tp.SetColor(1.0, 1.0, 1.0)
            tp.SetBackgroundColor(*_rgb(CORES.vermelho if m.severidade == "erro" else CORES.ambar))
            tp.SetBackgroundOpacity(1.0)
            tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToCentered()
            self.renderer.ren.AddActor(ator)
            self._atores_marcadores.append(ator)

    def _desenhar_rotulos_inclinados(self) -> None:
        """Título e seção de cada pilar inclinado no 3D (D-576, Eng. Rodrigo, 27/11/2026 23h55), só dos que estão
        à mostra. O texto vem do domínio (`pilar_inclinado.rotulos_3d`)."""
        edificio = self.cena.edificio
        rotulos = []
        if edificio is not None:
            from estructo.modelo import pilar_inclinado as pinc
            rotulos = pinc.rotulos_3d(edificio)
            if rotulos:                                 # quase nenhum edifício tem: a lista das peças só se faz aqui
                mostrados = {p.elemento_id for lote in self.renderer.lotes.values() for p in lote.prismas.values()}
                rotulos = [r for r in rotulos if r[0] in mostrados and r[0] not in self.renderer.escondidos]
        chave = tuple((t, tuple(round(c, 6) for c in pt)) for _i, t, pt in rotulos)
        if chave == self._chave_rotulos:
            return
        self._chave_rotulos = chave
        from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
        for ator in self._atores_rotulos:
            self.renderer.ren.RemoveActor(ator)
        self._atores_rotulos = []
        for _i, texto, ponto in rotulos:
            ator = vtkBillboardTextActor3D()
            ator.SetInput(texto)
            ator.SetPosition(*ponto)
            ator.SetDisplayOffset(10, 0)            # px para a direita, para o texto sair de trás da face do pilar
            ator.PickableOff()
            tp = ator.GetTextProperty()
            tp.SetFontSize(13)
            tp.SetColor(*_rgb(CORES.texto))
            tp.SetBackgroundColor(*_rgb(CORES.fundo_vista))
            tp.SetBackgroundOpacity(0.75)
            tp.SetJustificationToLeft()
            tp.SetVerticalJustificationToCentered()
            self.renderer.ren.AddActor(ator)
            self._atores_rotulos.append(ator)

    def pixel_do_ponto(self, ponto) -> tuple[float, float]:
        ren = self.renderer.ren
        ren.SetWorldPoint(*ponto, 1.0)
        ren.WorldToDisplay()
        dx, dy, _ = ren.GetDisplayPoint()
        return dx, dy

    def marcador_no_pixel(self, x: int, y: int):
        """Marcador à vista mais perto do pixel, até RAIO_MARCADOR_PX (ou None)."""
        perto = [(math.hypot(px - x, py - y), k) for k, (_m, p) in enumerate(self.marcadores)
                 for px, py in (self.pixel_do_ponto(p),)]
        return next((self.marcadores[k][0] for d, k in sorted(perto) if d <= RAIO_MARCADOR_PX and self._marcador_a_vista(k)), None)

    def _marcador_a_vista(self, k: int) -> bool:
        """Se o marcador está na frente da câmera e nenhuma peça que não é dele o esconde: o clique era na peça da frente."""
        m, ponto = self.marcadores[k]
        cam = self.renderer.ren.GetActiveCamera()
        olho, d = cam.GetPosition(), cam.GetDirectionOfProjection()
        fundo = sum((ponto[i] - olho[i]) * d[i] for i in range(3))
        if fundo <= 0 and not cam.GetParallelProjection():
            return False
        px, py = (round(c) for c in self.pixel_do_ponto(ponto))
        achado = self.renderer.ponto_na_superficie(px, py)
        if achado is None or sum((achado[0][i] - olho[i]) * d[i] for i in range(3)) >= fundo - 0.01:
            return True
        return elemento_da_chave(self.escolher_no_pixel(px, py) or "") in m.ids

    def _manipular_plano(self, caixa) -> None:
        """O «Plano de corte livre» anda e gira pelo manipulador do VTK."""
        from vtkmodules.vtkInteractionWidgets import vtkImplicitPlaneRepresentation, vtkImplicitPlaneWidget2
        rep = vtkImplicitPlaneRepresentation()
        rep.SetPlaceFactor(1.1)
        rep.PlaceWidget((caixa[0], caixa[3], caixa[1], caixa[4], caixa[2], caixa[5]))
        rep.SetOrigin(*self.cena.corte.ponto)
        rep.SetNormal(*self.cena.corte.normal)
        # em edição: plano transparente com borda amarela, sem a caixa em volta (pedido de 10/11/2026 01h39)
        rep.SetDrawPlane(True)
        rep.DrawOutlineOff()
        rep.OutlineTranslationOff()
        for prop, opac in ((rep.GetPlaneProperty(), OPACIDADE_PLANO), (rep.GetSelectedPlaneProperty(), OPACIDADE_PLANO + 0.1)):
            prop.SetColor(*COR_PLANO)
            prop.SetOpacity(opac)
        rep.SetEdgeColor(*COR_BORDA_PLANO)
        w = vtkImplicitPlaneWidget2()
        w.SetInteractor(self.interator)
        w.SetRepresentation(rep)

        def mudou(_obj, _evento):
            self.planos_da_vista = [PlanoCorte(tuple(rep.GetOrigin()), tuple(rep.GetNormal()))]
            self.cena.cortar(self.planos_da_vista[0])
            self._desenhar_planos()
            self.desenhar()
        w.AddObserver("InteractionEvent", mudou)
        w.On()
        self._manipulador = w

    @staticmethod
    def _caixa_como_trimble(rep) -> None:
        """Caixa em edição como a do Trimble (tm-61): faces amarelas translúcidas, contorno e alças amarelos."""
        amarelo, claro = (0.992, 0.796, 0.078), (1.0, 0.91, 0.62)
        for prop, cor in ((rep.GetOutlineProperty(), amarelo), (rep.GetSelectedOutlineProperty(), amarelo),
                          (rep.GetHandleProperty(), amarelo), (rep.GetSelectedHandleProperty(), claro)):
            prop.SetColor(*cor)
        rep.GetOutlineProperty().SetLineWidth(1.5)
        for prop in (rep.GetFaceProperty(), rep.GetSelectedFaceProperty()):
            prop.SetColor(*claro)
            prop.SetOpacity(0.35)

    def _manipular_caixa(self, minimo, maximo, livre: bool = False, eixos=None) -> None:
        from vtkmodules.vtkInteractionWidgets import vtkBoxRepresentation, vtkBoxWidget2
        rep = vtkBoxRepresentation()
        rep.SetPlaceFactor(1.0)
        rep.PlaceWidget((minimo[0], maximo[0], minimo[1], maximo[1], minimo[2], maximo[2]))
        if eixos is not None and tuple(map(tuple, eixos)) != EIXOS_GLOBAIS:
            # caixa livre girada (vista salva): limites nos eixos dela, girados para o global (colunas = eixos)
            from vtkmodules.vtkCommonTransforms import vtkTransform
            t = vtkTransform()
            u, v, w_ = eixos
            t.SetMatrix([u[0], v[0], w_[0], 0.0, u[1], v[1], w_[1], 0.0, u[2], v[2], w_[2], 0.0, 0.0, 0.0, 0.0, 1.0])
            rep.SetTransform(t)
        rep.HandlesOn()
        if getattr(self.renderer, "aparencia_trimble", False):
            self._caixa_como_trimble(rep)
        w = vtkBoxWidget2()
        w.SetInteractor(self.interator)
        w.SetRepresentation(rep)
        # a «Caixa de corte» fica alinhada aos eixos (a do Trimble); a livre gira (arrasto no meio de uma face)
        w.SetRotationEnabled(bool(livre))

        def mudou(_obj, _evento):
            try:
                if livre:
                    from vtkmodules.vtkCommonDataModel import vtkPolyData
                    pd_ = vtkPolyData()
                    rep.GetPolyData(pd_)
                    self.cena.cortar(caixa_dos_cantos([pd_.GetPoint(i) for i in range(8)]))
                else:
                    b = rep.GetBounds()
                    self.cena.cortar(CaixaCorte((b[0], b[2], b[4]), (b[1], b[3], b[5])))
            except ValueError:
                return                             # caixa achatada no arraste: fica a última válida
            self.desenhar()
        w.AddObserver("InteractionEvent", mudou)
        w.On()
        self._manipulador = w
        self.concluir_plano_acao.setEnabled(True)          # Enter conclui a caixa também

    # --- conteúdo ------------------------------------------------------------------------------
    def carregar(self, edificio, pavimento_id: str | None = None, modo: str | None = None,
                 enquadrar: bool = True) -> None:
        """Mostra o edifício (abrir projeto, trocar de edifício, mudar plantas ou cotas)."""
        self._difs_escondida = []                       # a cena nova já tem o que elas traziam
        if edificio is not self.cena.edificio:          # o corte era do outro edifício
            self._tirar_manipulador()
            self._desmarcar_planos()
            if self.cena.corte is not None:
                self.definir_planos([])
            for botao in (self.caixa_corte, self.corte_planta):
                botao.setChecked(False)
        if self.cena.estilo != Vista3D.estilo_projeto:
            self.cena.definir_estilo(Vista3D.estilo_projeto)
        self.cena.carregar(edificio)
        self._esquecer_caixas()
        self.simbolos.mudou()
        self._enquadrar_apos_carga = enquadrar and self.cena.carga_pendente()     # MS.4: a cena chega depois
        self._vista_apos_carga = None
        if modo is not None:
            self.modo.blockSignals(True)
            self.modo.setCurrentIndex(list(MODOS).index(modo))
            self.modo.blockSignals(False)
        self.cena.definir_modo(self.modo.currentData(), pavimento_id)
        if enquadrar:
            self.cena.vista_padrao("iso")
        if self.medicoes or self._pontos_medicao:      # medições são do modelo mostrado
            self.medicoes, self._pontos_medicao = [], []
            self._desenhar_medicoes()
        self._desenhar_planos()
        self.modeloRecarregado.emit()
        self.desenhar()

    def aplicar(self, diferenca, depois_do_quadro=None, esperar=None) -> set[str]:
        """Diferença do domínio (comando, desfazer, refazer): refaz só os elementos afetados.

        Escondida (atrás de outra aba, como a do Início com o modelador aberto), a diferença fica guardada e é aplicada,
        na mesma ordem, quando a vista aparece ou alguém pede a cena (`em_dia`): o recorte do 3D que ninguém vê não
        segura a tela a cada comando (11/12/2026, modelador sem travar; antes, mover um pilar da OBRA-7 recortava o
        edifício duas vezes).

        IU.F145 (20/12/2026, comandos ≤ 50 ms com o 3D à vista): `depois_do_quadro` (o `depois_de_pintar` da planta do
        comando, em duas etapas, IU.F105) guarda a diferença como a da vista escondida e a aplica logo depois do quadro
        da planta (ou em 200 ms, sem quadro), na mesma ordem. O 3D chega ao mesmo desenho uma volta da tela depois; o
        quadro do clique não espera o recorte e o desenho do 3D (apagar viga no LAZER da OBRA-7 importada: ~13 + ~25 ms
        na nuvem).

        IU.F148 (20/12/2026): `esperar` (a 2ª etapa da planta ainda pendente) faz o 3D esperar a planta terminar, uma volta
        da tela de cada vez, até `ESPERA_MAXIMA_S`: as duas juntas na mesma volta seguravam a tela de uma vez (apagar
        viga no LAZER da OBRA-7 no notebook: figuras da planta + recorte do 3D, ~100 ms depois do comando)."""
        if self.cena.edificio is None or (diferenca.edificio_id and diferenca.edificio_id != self.cena.edificio.id):
            return set()
        if self.escondida():
            self._difs_escondida.append(diferenca)
            self._suja_escondida = True
            return set()
        if depois_do_quadro is not None and self.adiar_para_depois_do_quadro:
            self._difs_escondida.append(diferenca)
            self._esperar_planta = esperar
            self._adiado_desde = time.perf_counter()
            depois_do_quadro(self._em_dia_depois_do_quadro)
            QTimer.singleShot(200, self._em_dia_depois_do_quadro)
            return set()
        return self._aplicar_agora(diferenca)

    # IU.F145: ESTRUCTO_3D_DEPOIS_DO_QUADRO=0 desliga (o 3D se refaz antes do quadro da planta, como antes)
    adiar_para_depois_do_quadro = os.environ.get("ESTRUCTO_3D_DEPOIS_DO_QUADRO", "1") != "0"
    # IU.F158: ESTRUCTO_3D_UM_QUADRO=0 desliga (cada pedido de quadro sai na volta seguinte, mesmo com diferença à espera)
    um_quadro_com_a_diferenca = os.environ.get("ESTRUCTO_3D_UM_QUADRO", "1") != "0"

    def _em_dia_depois_do_quadro(self) -> None:
        """IU.F145: as diferenças guardadas para depois do quadro da planta (a vista que sumiu no meio fica com elas
        até aparecer, como a escondida)."""
        if not shiboken6.isValid(self) or not self._difs_escondida:
            return
        if self.escondida():
            self._suja_escondida = True
            return
        esperar = getattr(self, "_esperar_planta", None)
        if esperar is not None and esperar() and \
                time.perf_counter() - getattr(self, "_adiado_desde", 0.0) < self.ESPERA_MAXIMA_S:
            QTimer.singleShot(0, self._em_dia_depois_do_quadro)      # IU.F148: a planta termina antes, noutra volta
            return
        self._esperar_planta = None
        self.em_dia()

    # IU.F148: o 3D espera a 2ª etapa da planta até isto (só uma rede de segurança: a 2ª etapa sempre termina, pelo
    # quadro ou pelo relógio de 200 ms dela). Era 0,5 s: com a máquina carregada (CI do Linux, notebook ocupado) a
    # planta passava disso, o 3D se punha em dia no meio das voltas dela e as duas contas voltavam a cair juntas (o
    # teste do IU.F148 caía nos lotes). Corrigido em 20/12/2026 (IU.F148b)
    ESPERA_MAXIMA_S = 5.0

    def em_dia(self) -> None:
        """Aplica as diferenças guardadas enquanto escondida (quem vai ler a cena chama antes)."""
        difs, self._difs_escondida = self._difs_escondida, []
        for diferenca in difs:
            self._aplicar_agora(diferenca)

    def em_dia_um_passo(self) -> bool:
        """IU.F127: aplica só a mais antiga das diferenças guardadas; True se ainda sobra alguma. A miniatura do
        edifício põe a vista escondida em dia uma diferença por volta do laço (cada uma custa o que custou o comando no
        3D: ~40 ms ao apagar uma viga que ajusta a laje nervurada do LAZER da OBRA-7), sem parar a tela de uma vez."""
        if self._difs_escondida:
            self._aplicar_agora(self._difs_escondida.pop(0))
        return bool(self._difs_escondida)

    def _aplicar_agora(self, diferenca) -> set[str]:
        afetados = self.cena.aplicar(diferenca)
        self._esquecer_caixas()
        self.simbolos.mudou(diferenca)              # MET.41
        if afetados:
            self.modeloRecarregado.emit()
        self._fundo_desde = None             # IU.F158: o prazo de esperar o fundo conta a partir deste comando
        self.desenhar()
        return afetados

    def definir_previa(self, prismas) -> None:
        """Prévia fantasma do elemento que o lançamento na planta vai criar (J.2g); lista vazia tira."""
        self.renderer.definir_previa(prismas)
        self.desenhar()

    def definir_pavimento(self, pavimento_id: str | None) -> None:
        self.cena.definir_modo(self.cena.modo, pavimento_id)
        if self.plano_corte.isChecked():
            self.definir_plano_corte(True, "Z")     # o plano horizontal acompanha o pavimento ativo
        self.escopoMudou.emit()
        self.desenhar()

    def definir_modo(self, modo: str) -> None:
        self.cena.camera = self.renderer.camera()
        self.cena.definir_modo(modo, self.cena.pavimento_ativo)     # a câmera fica onde está
        self.escopoMudou.emit()
        self._desenhar_planos()
        self.desenhar()

    def vista_padrao(self, nome: str) -> None:
        if self.cena.carga_pendente():            # MS.4: enquadra quando a cena chegar da outra linha
            self._vista_apos_carga = nome
        self.cena.camera = self.renderer.camera()
        cam = self.cena.vista_padrao(nome)
        self.ortogonal.blockSignals(True)
        self.ortogonal.setChecked(cam.ortogonal)
        self.ortogonal.blockSignals(False)
        self._rotular_projecao()
        self.desenhar()

    def orientar(self, direcao) -> None:
        """Cubo de vistas: olha do lado `direcao` (face: ortogonal; aresta ou vértice: perspectiva), enquadrando."""
        from estructo.cena3d import Camera
        cam = self.renderer.camera()
        n = sum(1 for c in direcao if c)
        so_z = direcao[0] == 0 and direcao[1] == 0
        cima = (0.0, 1.0, 0.0) if so_z else (0.0, 0.0, 1.0)
        alvo = cam.alvo
        self.cena.camera = Camera(alvo, tuple(alvo[i] + direcao[i] for i in range(3)), cima, n == 1,
                                  cam.campo_visao, cam.escala_ortogonal)
        self.cena.enquadrar()
        self.ortogonal.blockSignals(True)
        self.ortogonal.setChecked(n == 1)
        self.ortogonal.blockSignals(False)
        self._rotular_projecao()
        self.desenhar()
        self._camera_mudou()

    def _enquadrar_pelo_cubo(self) -> None:
        self.cena.camera = self.renderer.camera()
        self.cena.enquadrar()

    def _depois_do_cubo(self) -> None:
        """Giro pelas setas do cubo (mexe direto na câmera VTK): a cena guarda a câmera nova e redesenha."""
        self._camera_mudou()
        self.desenhar()

    def _rotular_projecao(self) -> None:
        self.ortogonal.setText("Ortogonal" if self.ortogonal.isChecked() else "Perspectiva")
        self._sincronizar_rapidos()

    def definir_ortogonal(self, ortogonal: bool) -> None:
        from dataclasses import replace
        self._rotular_projecao()
        self.cena.camera = replace(self.renderer.camera(), ortogonal=ortogonal)
        self.cena.enquadrar()
        self.desenhar()

    def enquadrar(self, ids=None) -> None:
        self.cena.camera = self.renderer.camera()
        self.cena.enquadrar(ids)
        self.desenhar()

    def definir_fundo_escuro(self, escuro: bool) -> None:
        """Fundo do tema; o estilo de visualização pode trocar por um fixo ou esmaecido (10/11/2026). Regra 14
        (27/11/2026, aplicada a toda `Vista3D` em 28/11): no claro, o cinza #EEEEEE do Trimble Connect, não o branco."""
        claro = _rgb(CORES.fundo_vista)
        if getattr(self.renderer, "aparencia_trimble", False):
            from estructo_ui.vista3d.renderer_vtk import COR_FUNDO
            claro = COR_FUNDO
        self.renderer.fundos_do_tema = (claro, _rgb(CORES.fundo_vista_escuro))
        self.renderer.definir_fundo_escuro(escuro)
        self.desenhar()

    def desenhar(self) -> None:
        """Atualiza os lotes já e pede um quadro para a próxima volta do laço de eventos (J.7, latência do G05A): os
        vários pedidos de um mesmo comando (diferença, seleção, marcadores) viram um só Render."""
        self._rotular_corte()
        if hasattr(self, "atalho_esc_marcacao"):
            self._sincronizar_atalhos_marcacao()
            self._sincronizar_atalhos_plano()
        if self.fechada:
            return
        if self.escondida():
            # J.7 (latência do G05A): vista na tela mas escondida (atrás de outra aba, por exemplo a Estrutura 3D com
            # o modelador aberto) não refaz lotes nem desenha; a cena fica em dia e o quadro sai quando ela aparece
            self._suja_escondida = True
            return
        self._mostrar_caixas()
        self._desenhar_rotulos_inclinados()
        self._desenhar_nomes_dos_nos()
        self._desenhar_marcas()
        self.simbolos.atualizar()
        self.renderer.atualizar()
        no_fundo = bool(self.renderer.malhas_pendentes() or self.cena.recorte_pendente())
        if no_fundo and not self._relogio_malhas.isActive():
            # MS.4: a conta noutra linha começa depois que o comando termina na tela (`_iniciar_segundo_plano`)
            QTimer.singleShot(0, self._iniciar_segundo_plano)
            self._relogio_malhas.setInterval(self._intervalo_do_fundo())
            self._relogio_malhas.start()
        if self.um_quadro_com_a_diferenca and not self._quadro_pendente and self._adiar_quadro(no_fundo):
            return
        if not self._quadro_pendente:
            self._quadro_pendente = True
            QTimer.singleShot(0, self._desenhar_quadro_pendente)

    # IU.F158: quanto o quadro pode esperar pelo recorte e pelas malhas que saem noutra linha; passado isso, ele sai com
    # o que já chegou (abrir o 3D: um quadro a cada 0,1 s, como antes)
    ESPERA_DO_FUNDO_S = 0.3
    _quadro_no_fundo = False
    _fundo_desde = None

    def _adiar_quadro(self, no_fundo: bool) -> bool:
        """IU.F158 (21/12/2026, desenho do 3D por comando): um Render por comando, não dois ou três. O pedido de quadro
        espera (e sai junto com o seguinte) enquanto:
        - a diferença do comando aguarda o quadro da planta (IU.F145): quem a aplica (`_aplicar_agora`) pede o quadro;
          a seleção que o comando sincroniza antes dela não desenha sozinha (um dos Render caía antes do 1º quadro da
          planta);
        - o recorte da cena ou as malhas dos lotes mudados estão noutra linha (MS.4), até `ESPERA_DO_FUNDO_S`:
          `_colher_malhas` pede o quadro quando chegam. O quadro de antes delas mostrava os lotes antigos, iguais aos
          que já estavam na tela.
        O desenho final é o mesmo; os quadros intermediários (seleção nova com a geometria antiga) deixam de sair."""
        if self._difs_escondida:
            return True
        if not no_fundo:
            self._fundo_desde = None
            return False
        agora = time.perf_counter()
        if self._fundo_desde is None:
            self._fundo_desde = agora
        if agora - self._fundo_desde >= self.ESPERA_DO_FUNDO_S:
            return False
        self._quadro_no_fundo = True
        return True

    def escondida(self) -> bool:
        """Vista na tela (OpenGL) que o usuário não vê: janela fechada ou minimizada, ou atrás de outra aba. A vista
        fora da tela (sem OpenGL: testes, captura) nunca conta como escondida."""
        return self.na_tela and not self.isVisible()

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        if self._difs_escondida:
            self.em_dia()
        if self._suja_escondida:
            self._suja_escondida = False
            self.desenhar()

    def _desenhar_quadro_pendente(self) -> None:
        import shiboken6
        if not shiboken6.isValid(self) or not self._quadro_pendente:
            return
        self.desenhar_agora(completo=False)

    def _colher_malhas(self) -> None:
        """MS.4: aplica o recorte e monta os lotes cujas malhas chegaram da outra linha e pede o quadro; volta enquanto
        faltar algum."""
        import shiboken6
        if not shiboken6.isValid(self) or self.fechada:
            return
        self._iniciar_segundo_plano()
        carga = self.cena.carga_pendente()
        if self.cena.concluir_recorte():
            self.renderer.atualizar()
            self.renderer.iniciar_malhas()
            if carga:
                self._depois_da_carga()
            self.desenhar()
        if self.renderer.colher_malhas():
            self.desenhar()
        if self._quadro_no_fundo:            # IU.F158: o quadro que esperou o fundo (sai agora ou no prazo)
            self._quadro_no_fundo = False
            self.desenhar()
        if ((self.renderer.malhas_pendentes() or self.cena.recorte_pendente())
                and not self._relogio_malhas.isActive()):
            self._relogio_malhas.setInterval(self._intervalo_do_fundo())
            self._relogio_malhas.start()
        elif not (self.renderer.malhas_pendentes() or self.cena.recorte_pendente()):
            self._fundo_desde = None         # IU.F158: o fundo terminou; o próximo comando conta o prazo de novo

    # MT.2: o recorte e as malhas de um comando levam 1 a 2 ms cada, e o relógio de 15 ms os deixava prontos à espera, duas vezes seguidas
    FUNDO_DO_COMANDO_MS = 3
    # IU.F159: acima de quantos lotes à espera da malha a vista colhe a cada 0,1 s (abrir o 3D, trocar o estilo)
    MUITOS_LOTES_NO_FUNDO = 16

    def _intervalo_do_fundo(self) -> int:
        """Espera do relógio que colhe o recorte e as malhas da outra linha (ms). Muitas malhas a caminho (abrir o 3D, a
        cena sendo montada): um quadro a cada 0,1 s, não um por lote. As de um comando (apagar viga no LAZER da OBRA-7:
        5 lotes) a cada 15 ms. IU.F159 (21/12/2026): antes o limite era 4 lotes e o relógio ficava com o último
        intervalo usado, também para o recorte do comando seguinte: o recorte e as malhas do apagar viga chegavam
        ~0,1 s cada um depois de prontos (o fundo passava dos 0,3 s do IU.F158 e o 3D desenhava duas vezes)."""
        if self.cena.carga_pendente() or self.renderer.malhas_pendentes() > self.MUITOS_LOTES_NO_FUNDO:
            return 100
        return self.FUNDO_DO_COMANDO_MS

    def _iniciar_segundo_plano(self) -> None:
        import shiboken6
        if not shiboken6.isValid(self) or self.fechada:
            return
        self.cena.iniciar_recorte()
        self.renderer.iniciar_malhas()

    def _concluir_recorte(self) -> None:
        """MS.4b: o recorte da cena que ainda está noutra linha entra agora (captura, quadro completo)."""
        carga = self.cena.carga_pendente()
        if self.cena.concluir_recorte(esperar=True):
            self.renderer.atualizar()
            if carga:
                self._depois_da_carga()

    def _depois_da_carga(self) -> None:
        """A cena montada noutra linha chegou: o enquadramento pedido no `carregar` e quem acompanha o modelo."""
        vista = getattr(self, "_vista_apos_carga", None) or ("iso" if getattr(self, "_enquadrar_apos_carga", False)
                                                               else None)
        self._vista_apos_carga, self._enquadrar_apos_carga = None, False
        if vista is not None:
            self.vista_padrao(vista)
        self._desenhar_planos()
        self.modeloRecarregado.emit()

    def _descarregar_quadro(self) -> None:
        if (self._quadro_pendente or self._quadro_no_fundo) and not self.fechada:
            self.desenhar_agora()

    def desenhar_agora(self, completo: bool = True) -> None:
        """Render imediato (captura, medição): o quadro pendente, se houver, já sai neste. `completo` (quem chama de
        fora): espera as malhas que estão sendo feitas noutra linha (MS.4), para o quadro mostrar o modelo atual."""
        self._quadro_pendente = False
        self._rotular_corte()
        if not self.fechada:
            if completo:
                self._quadro_no_fundo = False
                self.renderer.colher_malhas(esperar=True)
            self.renderer.desenhar()
            if getattr(self.renderer, "nervuras_pendentes", False):
                self._pedir_nervuras(15)         # malhas que não couberam no prazo do quadro saem no próximo

    def _rotular_corte(self) -> None:
        """PLA-40: o grupo Corte mostra qual corte está ligado (afundado e com o nome)."""
        plano = self.plano_ligado()
        varios = len(self.planos_da_vista)
        ativo = (f"{varios} planos" if varios > 1 else (f"plano {plano}" if plano != "Livre" else "plano livre") if plano else "caixa" if self.caixa_corte.isChecked()
                 else self.corte_planta.text().removeprefix("Corte da planta").strip() or "planta"
                 if self.corte_planta.isChecked() else "")
        self.corte.setCheckable(bool(ativo))
        self.corte.setChecked(bool(ativo))
        self.corte.setText(f"Corte: {ativo}" if ativo else "Corte")

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.fechar()
        super().closeEvent(evento)

    def fechar(self) -> None:
        """Libera a janela VTK (contexto OpenGL). Chamar antes de destruir o widget; chamar de novo não faz nada."""
        if self.fechada:
            return
        self.fechada = True
        for relogio in (getattr(self, "_relogio_giro", None), getattr(self, "_relogio_percurso", None)):
            if relogio is not None:
                relogio.stop()
        self._tirar_manipulador()
        if self.cubo is not None:
            self.cubo.Off()
            self.cubo = None
        if self.interator is not None:
            # J.7 (rodada 6, Windows): um paintEvent ainda na fila redesenhava depois do Finalize e recriava o contexto
            # numa janela que o Qt ia destruir; na saída, o VTK enchia o console de "wglMakeCurrent failed"
            self.interator.setUpdatesEnabled(False)
            self.interator.hide()
            self.interator.Finalize()
            self.estilo.RemoveAllObservers()       # as funções dos gestos guardam a vista (`observadores_vtk`)
        else:
            self.janela.Finalize()
