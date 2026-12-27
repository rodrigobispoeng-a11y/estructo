"""MET.22g: a caixa de grupos do modelador, no jeito da caixa de layers: o olho e o cadeado de cada grupo numa clicada, e os comandos com a
seleção do modelador e com o grupo escolhido na lista. Fica aberta ao lado do modelador."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QDialog, QGridLayout, QHeaderView, QLabel, QSizePolicy, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from estructo.modelo import organizador as org
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

NOME, OLHO, CADEADO, QUANTOS = range(4)
DICAS = {OLHO: "Lâmpada: clique para ocultar ou reexibir o grupo", CADEADO: "Trava: o grupo bloqueado não se escolhe nem se altera"}
PAPEL = Qt.ItemDataRole.UserRole


class CaixaGrupos(QDialog):
    def __init__(self, controle, pai=None) -> None:
        super().__init__(pai)
        self.controle = controle
        self.setObjectName("caixaGrupos")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(520, 480)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 10, 10, 10)
        coluna.setSpacing(8)
        self.botoes: dict[str, QToolButton] = {}
        coluna.addLayout(self._grade((
            ("novo", "Novo da seleção", "grupo_selecao", "Cria um grupo com os elementos escolhidos no modelador", controle.novo),
            ("incluir", "Incluir seleção", "grupo_incluir", "Põe os elementos escolhidos no modelador no grupo da lista", lambda: self._com(controle.incluir)),
            ("excluir", "Excluir seleção", "grupo_excluir", "Tira do grupo da lista os elementos escolhidos no modelador", lambda: self._com(controle.excluir)),
            ("vista", "Criar vista", "vista_desenho", "Cria uma vista para a prancha só com os elementos do grupo", lambda: self._com(self._criar_vista)))))
        self.com_conjunto = QCheckBox("A peça de aço leva o conjunto soldado inteiro")
        self.com_conjunto.setObjectName("gruposComConjunto")
        self.com_conjunto.setChecked(controle.com_conjunto)
        self.com_conjunto.toggled.connect(lambda v: setattr(controle, "com_conjunto", v))
        coluna.addWidget(self.com_conjunto)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaGrupos")
        self.lista.setRootIsDecorated(False)
        self.lista.setHeaderLabels(("Grupo", "Ligado", "Trava", "Elementos"))
        self.lista.setIconSize(QSize(18, 18))
        self.lista.setAlternatingRowColors(True)
        cabecalho = self.lista.header()
        cabecalho.setStretchLastSection(False)
        cabecalho.setSectionResizeMode(NOME, QHeaderView.ResizeMode.Stretch)
        for c in (OLHO, CADEADO, QUANTOS):
            cabecalho.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
            self.lista.headerItem().setTextAlignment(c, Qt.AlignmentFlag.AlignCenter)
            self.lista.headerItem().setToolTip(c, DICAS.get(c, ""))
        self.lista.itemClicked.connect(self._clicado)
        self.lista.itemDoubleClicked.connect(lambda item, c: controle.renomear(item.data(NOME, PAPEL)) if c == NOME else None)
        self.lista.itemSelectionChanged.connect(self._ligar_botoes)
        coluna.addWidget(self.lista, 1)
        self.vazio = QLabel("Nenhum grupo. Escolha elementos na planta, no 3D ou na vista de trabalho e use «Novo da seleção».")
        self.vazio.setWordWrap(True)
        pintar(self.vazio, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.vazio)
        coluna.addLayout(self._grade((
            ("selecionar", "Selecionar", "selecionar", "Escolhe no modelador os elementos do grupo", lambda: self._com(controle.selecionar)),
            ("isolar", "Isolar", "isolar", "Deixa só o grupo à vista", lambda: self._com(controle.isolar)),
            ("renomear", "Renomear", "renomear_grupo", "Troca o nome do grupo", lambda: self._com(controle.renomear)),
            ("apagar", "Apagar", "apagar", "Apaga o grupo; os elementos continuam no modelo", lambda: self._com(controle.apagar)),
            ("todos", "Reexibir tudo", "mostrar_tudo", "Reexibe todos os grupos e as peças ocultas ou isoladas", self._reexibir_tudo))))
        nota = QLabel("Vale para a planta de lançamento, o 3D e as vistas de trabalho. As pranchas saem completas.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        controle.mudou.connect(self.atualizar)
        controle.j.layers.mudou.connect(self._ligar_botoes)
        self._logo = QTimer(self, singleShot=True, interval=100)
        self._logo.timeout.connect(self.atualizar)

    def _grade(self, itens) -> QGridLayout:
        grade = QGridLayout()
        grade.setSpacing(4)
        for k, (nome, texto, desenho, dica, funcao) in enumerate(itens):
            b = QToolButton(text=texto, icon=icone(desenho), toolTip=dica)
            b.setObjectName(f"grupos_{nome}")
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(26, 26))
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _=False, f=funcao: f())
            self.botoes[nome] = b
            grade.addWidget(b, 0, k)
        return grade

    def escolhido(self) -> str:
        item = self.lista.currentItem()
        return item.data(NOME, PAPEL) if item is not None and item.isSelected() else ""

    def _com(self, funcao) -> None:
        if ident := self.escolhido():
            funcao(ident)

    def _criar_vista(self, ident: str) -> None:
        self.controle.j.vistas_desenho.nova_do_grupo(ident)

    def _reexibir_tudo(self) -> None:
        self.controle.j.layers.aplicar("reexibir_pecas")
        if any(not g.visivel for g in self.controle.grupos()):
            self.controle.mostrar_todos()

    def atualizar(self) -> None:
        e, escolhido = self.controle.edificio, self.escolhido()
        self.setEnabled(e is not None)
        if e is None:
            return
        self.setWindowTitle(f"Grupos: {e.nome}")
        self.lista.blockSignals(True)
        self.lista.clear()
        for g in self.controle.grupos():
            item = QTreeWidgetItem([g.nome, "", "", str(len(org.elementos_do_grupo(e, g)))])
            item.setData(NOME, PAPEL, g.id)
            item.setIcon(OLHO, icone("lampada_acesa" if g.visivel else "lampada_apagada"))
            item.setTextAlignment(QUANTOS, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item.setToolTip(OLHO, DICAS[OLHO])
            if g.por_regra:
                item.setToolTip(NOME, "Grupo por regra do organizador da vista 3D: acompanha o modelo sozinho e só se oculta lá")
            else:
                item.setIcon(CADEADO, icone("cadeado_fechado" if g.bloqueado else "cadeado_aberto"))
                item.setToolTip(CADEADO, DICAS[CADEADO])
            if not g.visivel:
                item.setForeground(NOME, QColor(CORES.texto_desabilitado))
            self.lista.addTopLevelItem(item)
            if g.id == escolhido:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        self.vazio.setVisible(not self.controle.grupos())
        self._ligar_botoes()

    def _ligar_botoes(self) -> None:
        g = self.controle.grupo(self.escolhido())
        tem = bool(self.controle.j._selecao_3d)  # noqa: SLF001
        manual = g is not None and not g.por_regra
        from estructo.modelo.pre_moldado import e_metalico
        layers = self.controle.j.layers.atual()
        ligados = {"novo": tem, "incluir": tem and manual, "excluir": tem and manual, "todos": any(not x.visivel for x in self.controle.grupos()) or
                   layers is not None and bool(layers.estado.pecas or layers.estado.so_pecas),
                   "vista": g is not None and e_metalico(self.controle.edificio)}
        for nome, b in self.botoes.items():
            b.setEnabled(bool(ligados.get(nome, g is not None)))

    def selecao_mudou(self) -> None:
        self._ligar_botoes()

    def _clicado(self, item, coluna: int) -> None:
        g = self.controle.grupo(item.data(NOME, PAPEL))
        if g is None:
            return
        if coluna == OLHO:
            self.controle.mostrar(g.id, not g.visivel)
        elif coluna == CADEADO:
            self.controle.bloquear(g.id, not g.bloqueado)

    def changeEvent(self, ev) -> None:  # noqa: N802
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._logo.start()
