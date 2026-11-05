"""Janela principal do Estructo: shell do Conceito A (B.2).

Barra superior azul-marinho, ribbon, painel Projeto (árvore) à esquerda, vistas no centro,
Propriedades à direita, Ocorrências/Processamento/Comandos embaixo e barra de estado.
Enquanto não há cálculo, nada aqui mostra resultado de engenharia: as vistas estão vazias e
identificadas como "em construção".
"""
from __future__ import annotations

from PySide6.QtCore import QSettings, QSize, QStringListModel, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel, QUndoStack
from PySide6.QtWidgets import (
    QCheckBox, QCompleter, QDockWidget, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow, QMenu,
    QSplitter, QTabWidget, QToolBar, QToolButton, QTreeView, QVBoxLayout, QWidget,
)

import shiboken6

import estructo
from estructo.propriedades import ESCOLHA, TEXTO, DescricaoObjeto, Propriedade
from estructo.unidades import PERFIS, unidade_de_apresentacao
from estructo_ui.comandos import RegistroComandos
from estructo_ui.desfazer import AlterarValor
from estructo_ui.inspector import Inspector
from estructo_ui.ribbon import ABAS, Ribbon
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, icone_claro

TITULO = "ESTRUCTO"
SEM_PROJETO = "Sem projeto"
VERSAO_LAYOUT = 1  # aumentar quando a disposição padrão dos painéis mudar
# Provisório até o modelo de domínio (C.1): só identificação e unidades de apresentação.
DESCRICAO_PROJETO = DescricaoObjeto("Projeto", "edificio", (
    Propriedade("nome", "Nome", "Geral", TEXTO),
    Propriedade("perfil_unidades", "Unidades de apresentação", "Unidades", ESCOLHA,
                opcoes=tuple((f"{nome} ({unidade_de_apresentacao('forca', nome)})", nome) for nome in PERFIS)),
))
NOS_PROJETO = (
    ("Critérios", "criterios"), ("Materiais", "materiais"), ("Pavimentos", "pavimentos"),
    ("Vistas", "planta"), ("Ações", "cargas"), ("Modelo analítico", "eixos"),
    ("Resultados", "resultados"), ("Pranchas", "pranchas"),
)


def configuracoes_do_usuario() -> QSettings:
    """Configurações por usuário do Windows (registro HKCU\\Software\\EstructoCalc\\Estructo)."""
    return QSettings("EstructoCalc", "Estructo")


def faixa_aviso(texto: str, tipo: str = "ambar", nome_icone: str = "aviso") -> QFrame:
    quadro = QFrame()
    quadro.setProperty("aviso", tipo)
    linha = QHBoxLayout(quadro)
    linha.setContentsMargins(8, 4, 8, 4)
    simbolo = QLabel()
    simbolo.setPixmap(icone(nome_icone).pixmap(16, 16))
    linha.addWidget(simbolo)
    linha.addWidget(QLabel(texto), 1)
    return quadro


class BarraTopo(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("barraTitulo")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(10, 4, 10, 4)
        logo = QLabel()
        logo.setPixmap(icone_claro("pavimentos").pixmap(22, 22))
        linha.addWidget(logo)
        self.titulo = QLabel(f"{TITULO} | {SEM_PROJETO}")
        self.titulo.setObjectName("tituloObra")
        linha.addWidget(self.titulo)
        separador = QLabel("|")
        separador.setObjectName("ambiente")
        linha.addWidget(separador)
        self.ambiente = QLabel("")
        self.ambiente.setObjectName("ambiente")
        linha.addWidget(self.ambiente)
        linha.addStretch(1)
        self.botoes: dict[str, QToolButton] = {}
        for id_, nome_icone, dica in (("projeto.salvar", "salvar", "Salvar (Ctrl+S)"),
                                      ("editar.desfazer", "desfazer", "Desfazer (Ctrl+Z)"),
                                      ("editar.refazer", "refazer", "Refazer (Ctrl+Y)")):
            botao = QToolButton()
            botao.setObjectName(f"topo_{id_}")
            botao.setIcon(icone_claro(nome_icone))
            botao.setIconSize(QSize(18, 18))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            linha.addWidget(botao)
            self.botoes[id_] = botao
        self.pesquisa = QLineEdit()
        self.pesquisa.setObjectName("pesquisaComandos")
        self.pesquisa.setPlaceholderText("Pesquisar comando (Ctrl+F)")
        self.pesquisa.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.pesquisa.setFixedWidth(260)
        linha.addWidget(self.pesquisa)


class Vista(QWidget):
    """Vista vazia com a barra de ferramentas do Conceito A e o aviso de construção."""

    def __init__(self, tipo: str) -> None:
        super().__init__()
        self.setObjectName(f"vista_{tipo}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(18, 18))
        nomes = ["selecionar", "mao", "zoom_mais", "zoom_menos", "enquadrar", "janela", "camadas"]
        if tipo == "3d":
            nomes = ["selecionar", "vista3d", "mao", "zoom_mais", "enquadrar", "camadas"]
        for nome in nomes:
            acao = barra.addAction(icone(nome), nome)
            acao.setEnabled(nome == "selecionar")
        coluna.addWidget(barra)
        corpo = QWidget()
        corpo.setStyleSheet(f"background:{CORES.fundo_vista};")
        caixa = QVBoxLayout(corpo)
        caixa.addStretch(1)
        aviso = faixa_aviso(f"Vista {'3D' if tipo == '3d' else 'em planta'} em construção • "
                            "o desenho entra depois do ADR do renderer (G02)")
        aviso.setObjectName(f"avisoConstrucao_{tipo}")
        caixa.addWidget(aviso, 0, Qt.AlignmentFlag.AlignCenter)
        caixa.addStretch(1)
        coluna.addWidget(corpo, 1)


class JanelaPrincipal(QMainWindow):
    def __init__(self, configuracoes: QSettings | None = None) -> None:
        super().__init__()
        self.configuracoes = configuracoes or configuracoes_do_usuario()
        self.setObjectName("janelaPrincipal")
        self.setWindowTitle(f"{TITULO} {estructo.__version__}")
        self.resize(1366, 768)
        self.setDockOptions(QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowTabbedDocks
                            | QMainWindow.DockOption.AllowNestedDocks)

        # Barra superior + ribbon ficam acima dos painéis
        self.barra_topo = BarraTopo()
        self.ribbon = Ribbon()
        topo = QWidget()
        coluna_topo = QVBoxLayout(topo)
        coluna_topo.setContentsMargins(0, 0, 0, 0)
        coluna_topo.setSpacing(0)
        coluna_topo.addWidget(self.barra_topo)
        coluna_topo.addWidget(self.ribbon)
        self.setMenuWidget(topo)
        self.ribbon.currentChanged.connect(self._ao_trocar_aba)
        self.ribbon.setCurrentIndex(1)  # Modelagem, como no Conceito A
        self._ao_trocar_aba(1)
        self.registro = RegistroComandos(self.configuracoes, self)
        self.pilha_desfazer = QUndoStack(self)
        self.ribbon.comandoAcionado.connect(self.registro.executar)
        for id_, botao in self.barra_topo.botoes.items():
            botao.clicked.connect(lambda _=False, i=id_: self.registro.executar(i))

        # Centro: duas áreas de vistas lado a lado
        self.vistas_esquerda = self._area_de_vistas("Planta", "planta")
        self.vistas_direita = self._area_de_vistas("3D", "3d")
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.setObjectName("divisorVistas")
        divisor.addWidget(self.vistas_esquerda)
        divisor.addWidget(self.vistas_direita)
        divisor.setChildrenCollapsible(False)
        self.setCentralWidget(divisor)

        # Painéis
        self.painel_projeto = self._dock("Projeto", "painelProjeto", self._conteudo_projeto(),
                                         Qt.DockWidgetArea.LeftDockWidgetArea)
        self.painel_propriedades = self._dock("Propriedades", "painelPropriedades", self._conteudo_propriedades(),
                                              Qt.DockWidgetArea.RightDockWidgetArea)
        self.lista_ocorrencias = QListWidget()
        self.lista_processamento = QListWidget()
        self.lista_comandos = QListWidget()
        self.lista_processamento.addItem("Nenhum processamento executado.")
        self.painel_ocorrencias = self._dock("Ocorrências", "painelOcorrencias", self.lista_ocorrencias,
                                             Qt.DockWidgetArea.BottomDockWidgetArea)
        self.painel_processamento = self._dock("Processamento", "painelProcessamento", self.lista_processamento,
                                               Qt.DockWidgetArea.BottomDockWidgetArea)
        self.painel_comandos = self._dock("Comandos", "painelComandos", self.lista_comandos,
                                          Qt.DockWidgetArea.BottomDockWidgetArea)
        self.tabifyDockWidget(self.painel_ocorrencias, self.painel_processamento)
        self.tabifyDockWidget(self.painel_processamento, self.painel_comandos)
        self.painel_ocorrencias.raise_()
        self.resizeDocks([self.painel_projeto, self.painel_propriedades], [240, 280], Qt.Orientation.Horizontal)
        self.resizeDocks([self.painel_ocorrencias], [130], Qt.Orientation.Vertical)

        self._montar_barra_de_estado()

        self.menu_paineis = QMenu("Painéis", self)
        for dock in self.paineis():
            self.menu_paineis.addAction(dock.toggleViewAction())
        self._ligar_comandos()
        self.arvore.selectionModel().selectionChanged.connect(lambda *_: self._ao_selecionar())
        self.inspector.aplicado.connect(self._aplicar_propriedades)
        self.pilha_desfazer.indexChanged.connect(self._apos_alteracao)

        # Layout padrão guardado antes de aplicar o do usuário (B.3)
        self._geometria_padrao = self.saveGeometry()
        self._estado_padrao = self.saveState(VERSAO_LAYOUT)
        self.restaurar_layout_do_usuario()

    # --- construção -------------------------------------------------------------------
    def _area_de_vistas(self, titulo: str, tipo: str) -> QTabWidget:
        abas = QTabWidget()
        abas.setObjectName("vistas")
        abas.setTabsClosable(False)  # fechar/abrir vistas entra com as vistas reais (G02)
        abas.setMovable(True)
        abas.addTab(Vista(tipo), titulo)
        return abas

    def _dock(self, titulo: str, nome: str, conteudo: QWidget, area) -> QDockWidget:
        dock = QDockWidget(titulo, self)
        dock.setObjectName(nome)
        conteudo.setProperty("class", "painel")
        dock.setWidget(conteudo)
        self.addDockWidget(area, dock)
        return dock

    def _conteudo_projeto(self) -> QWidget:
        caixa = QWidget()
        coluna = QVBoxLayout(caixa)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(16, 16))
        for nome, dica in (("novo", "Novo projeto"), ("abrir", "Abrir projeto"), ("salvar", "Salvar")):
            barra.addAction(icone(nome), dica)
        coluna.addWidget(barra)
        self.modelo_arvore = QStandardItemModel()
        self.projeto = {"nome": SEM_PROJETO, "perfil_unidades": "TQS"}
        raiz = QStandardItem(icone("edificio"), SEM_PROJETO)
        self.item_projeto = raiz
        for nome, nome_icone in NOS_PROJETO:
            raiz.appendRow(QStandardItem(icone(nome_icone), nome))
        self.modelo_arvore.appendRow(raiz)
        self.arvore = QTreeView()
        self.arvore.setObjectName("arvoreProjeto")
        self.arvore.setHeaderHidden(True)
        self.arvore.setModel(self.modelo_arvore)
        self.arvore.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.arvore.expandAll()
        self.arvore.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        coluna.addWidget(self.arvore, 1)
        caixa.setMinimumWidth(220)
        return caixa

    def _conteudo_propriedades(self) -> QWidget:
        self.inspector = Inspector()
        self.inspector.setMinimumWidth(260)
        return self.inspector

    def _montar_barra_de_estado(self) -> None:
        barra = self.statusBar()
        self.estado_modelo = QWidget()
        linha = QHBoxLayout(self.estado_modelo)
        linha.setContentsMargins(4, 0, 4, 0)
        simbolo = QLabel()
        simbolo.setPixmap(icone("info").pixmap(16, 16))
        linha.addWidget(simbolo)
        self.texto_estado = QLabel("Nenhum projeto aberto")
        self.texto_estado.setObjectName("textoEstado")
        linha.addWidget(self.texto_estado)
        barra.addWidget(self.estado_modelo)
        barra.addWidget(QLabel("Comando:"))
        self.linha_comando = QLineEdit()
        self.linha_comando.setObjectName("linhaComando")
        self.linha_comando.setPlaceholderText("digite um comando")
        self.linha_comando.setMinimumWidth(160)
        barra.addWidget(self.linha_comando, 1)
        self.coordenadas = QLabel("X = —   Y = —   Z = —")
        self.coordenadas.setObjectName("coordenadas")
        barra.addPermanentWidget(self.coordenadas)
        self.unidades = QLabel("Unidades: tf · m · cm")
        self.unidades.setObjectName("unidades")
        barra.addPermanentWidget(self.unidades)
        barra.addPermanentWidget(QLabel("Capturas:"))
        self.capturas: dict[str, QCheckBox] = {}
        for nome, marcado in (("Ponto", True), ("Extrem.", True), ("Interseção", True),
                              ("Perpend.", False), ("Ortog.", False)):
            caixa = QCheckBox(nome)
            caixa.setChecked(marcado)
            barra.addPermanentWidget(caixa)
            self.capturas[nome] = caixa

    # --- layout (B.3) --------------------------------------------------------------------
    def paineis(self) -> list[QDockWidget]:
        return [self.painel_projeto, self.painel_propriedades, self.painel_ocorrencias,
                self.painel_processamento, self.painel_comandos]

    def salvar_layout_do_usuario(self) -> None:
        self.configuracoes.setValue("janela/geometria", self.saveGeometry())
        self.configuracoes.setValue("janela/estado", self.saveState(VERSAO_LAYOUT))
        self.configuracoes.setValue("janela/versao_layout", VERSAO_LAYOUT)
        self.configuracoes.sync()

    def restaurar_layout_do_usuario(self) -> bool:
        if self.configuracoes.value("janela/versao_layout", 0, type=int) != VERSAO_LAYOUT:
            return False  # layout salvo de outra versão: fica o padrão
        geometria = self.configuracoes.value("janela/geometria")
        estado = self.configuracoes.value("janela/estado")
        if geometria is not None:
            self.restoreGeometry(geometria)
        return bool(estado is not None and self.restoreState(estado, VERSAO_LAYOUT))

    def restaurar_layout_padrao(self) -> None:
        self.restoreState(self._estado_padrao, VERSAO_LAYOUT)
        for dock in self.paineis():
            dock.setFloating(False)
            dock.show()
        self.painel_ocorrencias.raise_()
        self.statusBar().showMessage("Layout padrão restaurado", 4000)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.salvar_layout_do_usuario()
        super().closeEvent(evento)

    def _mostrar_menu_paineis(self) -> None:
        botao = self.ribbon.botoes["janela.paineis"]
        self.menu_paineis.popup(botao.mapToGlobal(botao.rect().bottomLeft()))

    # --- seleção ↔ inspector (B.6) --------------------------------------------------------
    def _ao_selecionar(self) -> None:
        itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
        if not itens:
            self.inspector.limpar()
        elif itens == [self.item_projeto]:
            self.inspector.mostrar(DESCRICAO_PROJETO, [self.projeto], self.projeto["nome"])
        elif len(itens) == 1:
            self.inspector.limpar(itens[0].text(), "Os dados deste item entram nas janelas de entrada da Fase C.")
        else:
            self.inspector.limpar(f"{len(itens)} itens selecionados", "Seleção de tipos diferentes.")

    def _aplicar_propriedades(self, alteracoes: dict) -> None:
        objetos = self.inspector.objetos
        self.pilha_desfazer.beginMacro("Alterar propriedades")
        for objeto in objetos:
            for chave, valor in alteracoes.items():
                self.pilha_desfazer.push(AlterarValor(
                    f"Alterar {chave}", f"{id(objeto)}:{chave}", lambda o=objeto, k=chave: o.get(k),
                    lambda v, o=objeto, k=chave: o.__setitem__(k, v), valor))
        self.pilha_desfazer.endMacro()

    def _apos_alteracao(self, _indice: int = 0) -> None:
        if not shiboken6.isValid(self.modelo_arvore):
            return  # janela sendo destruída
        self.item_projeto.setText(self.projeto["nome"])
        self.barra_topo.titulo.setText(f"{TITULO} | {self.projeto['nome']}")
        perfil = self.projeto["perfil_unidades"]
        self.unidades.setText(f"Unidades: {unidade_de_apresentacao('forca', perfil)} · m · cm")
        self._ao_selecionar()

    # --- comportamento -----------------------------------------------------------------
    def _ligar_comandos(self) -> None:
        r = self.registro
        r.definir_acao("janela.restaurar_layout", self.restaurar_layout_padrao)
        r.definir_acao("janela.paineis", self._mostrar_menu_paineis)
        r.definir_acao("editar.desfazer", self.pilha_desfazer.undo)
        r.definir_acao("editar.refazer", self.pilha_desfazer.redo)
        r.definir_acao("programa.pesquisar", self._focar_pesquisa)
        r.emConstrucao.connect(self._comando_em_construcao)
        for comando in r.todos():
            acao = r.qaction(comando.id, self)
            if self._tecla_simples(r.atalho(comando.id)):
                # P, V, L...: só nas vistas, para não roubar a digitação em tabelas, listas e campos
                acao.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                self.centralWidget().addAction(acao)
            else:
                self.addAction(acao)
        for id_, botao in self.barra_topo.botoes.items():
            botao.setToolTip(f"{r.obter(id_).rotulo} ({r.atalho(id_)})" if r.atalho(id_) else r.obter(id_).rotulo)
        for id_, botao in self.ribbon.botoes.items():
            if r.atalho(id_):
                botao.setToolTip(f"{botao.text()} ({r.atalho(id_)})")
        self.pilha_desfazer.canUndoChanged.connect(self.barra_topo.botoes["editar.desfazer"].setEnabled)
        self.pilha_desfazer.canRedoChanged.connect(self.barra_topo.botoes["editar.refazer"].setEnabled)
        self.barra_topo.botoes["editar.desfazer"].setEnabled(False)
        self.barra_topo.botoes["editar.refazer"].setEnabled(False)
        # Pesquisa de comandos na barra superior
        self._texto_para_comando = {r.texto_de_pesquisa(c): c.id for c in r.todos()}
        self.completador = QCompleter(QStringListModel(sorted(self._texto_para_comando)), self)
        self.completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completador.setFilterMode(Qt.MatchFlag.MatchContains)
        self.barra_topo.pesquisa.setCompleter(self.completador)
        self.completador.activated.connect(self._executar_da_pesquisa)
        self.barra_topo.pesquisa.returnPressed.connect(
            lambda: self._executar_da_pesquisa(self.barra_topo.pesquisa.text()))

    @staticmethod
    def _tecla_simples(atalho: str) -> bool:
        from PySide6.QtGui import QKeySequence
        sequencia = QKeySequence(atalho)
        if sequencia.isEmpty():
            return False
        return sequencia[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier

    def _focar_pesquisa(self) -> None:
        self.barra_topo.pesquisa.setFocus()
        self.barra_topo.pesquisa.selectAll()

    def _executar_da_pesquisa(self, texto: str) -> None:
        id_comando = self._texto_para_comando.get(texto)
        if id_comando is None:
            achados = self.registro.pesquisar(texto)
            if not achados:
                self.statusBar().showMessage(f"Nenhum comando encontrado para '{texto}'", 4000)
                return
            id_comando = achados[0].id
        self.barra_topo.pesquisa.clear()
        self.registro.executar(id_comando)

    def _ao_trocar_aba(self, indice: int) -> None:
        self.barra_topo.ambiente.setText(self.ribbon.tabText(indice))

    def _comando_em_construcao(self, id_comando: str) -> None:
        rotulo = self.registro.obter(id_comando).rotulo
        mensagem = f"{rotulo}: comando em construção"
        self.lista_comandos.addItem(mensagem)
        self.statusBar().showMessage(mensagem, 4000)


__all__ = ["JanelaPrincipal", "ABAS"]
