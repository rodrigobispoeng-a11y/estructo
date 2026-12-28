"""IU.LM1: a caixa de layers do modelador, no jeito do AutoCAD: a lâmpada, o floco e o cadeado de cada layer numa clicada, e os comandos
nos layers escolhidos na lista. Fica aberta ao lado do modelador; o que muda vale na hora na planta, no 3D e nas vistas de trabalho."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QSizePolicy,
                               QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from estructo.modelo import layers_modelo as lm
from estructo_ui.comandos import normalizar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

NOME, LAMPADA, FLOCO, CADEADO, QUANTOS = range(5)
COLUNAS = ("Layer", "Ligado", "Gelo", "Trava", "Elementos")
# coluna → (conjunto do estado, desenho quando está nele, desenho normal, pôr, tirar, dica)
INTERRUPTORES = {
    LAMPADA: ("ocultos", "lampada_apagada", "lampada_acesa", "ocultar", "reexibir", "Lâmpada: clique para ocultar ou reexibir"),
    FLOCO: ("congelados", "congelar", "descongelar", "congelar", "descongelar",
            "Gelo: o congelado some, sai do enquadrar da planta e só volta ao descongelar"),
    CADEADO: ("bloqueados", "cadeado_fechado", "cadeado_aberto", "bloquear", "desbloquear",
              "Trava: o bloqueado aparece esmaecido na planta e não se escolhe nem se altera"),
}
ACOES = (("ocultar", "Ocultar", "lampada_apagada", "Apaga os layers escolhidos na lista"),
         ("reexibir", "Reexibir", "lampada_acesa", "Acende os layers escolhidos na lista"),
         ("isolar", "Isolar", "isolar", "Deixa só os layers escolhidos à vista"),
         ("congelar", "Congelar", "congelar", INTERRUPTORES[FLOCO][-1]),
         ("descongelar", "Descongelar", "descongelar", "Descongela os layers escolhidos na lista"),
         ("bloquear", "Bloquear", "cadeado_fechado", INTERRUPTORES[CADEADO][-1]),
         ("desbloquear", "Desbloquear", "cadeado_aberto", "Desbloqueia os layers escolhidos na lista"))
PAPEL = Qt.ItemDataRole.UserRole
PAPEL_ICONE = Qt.ItemDataRole.UserRole + 1       # o nome do ícone que já está na célula


def _amostra(cor: str) -> QIcon:
    p = QPixmap(14, 14)
    p.fill(QColor(cor))
    desenho = QIcon(p)
    desenho.addPixmap(p, QIcon.Mode.Selected)            # a linha escolhida não tinge a cor
    return desenho


class CaixaLayers(QDialog):
    def __init__(self, controle, pai=None) -> None:
        super().__init__(pai)
        self.controle = controle
        self.setObjectName("caixaLayers")
        self.setWindowTitle("Layers do modelo")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)             # por cima da principal, sem botão na barra do Windows
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(520, 700)
        self._logo = QTimer(self)
        self._logo.setSingleShot(True)
        self._logo.timeout.connect(self.atualizar)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 10, 10, 10)
        coluna.setSpacing(8)
        topo = QHBoxLayout()
        self.busca = QLineEdit(placeholderText="Procurar layer", clearButtonEnabled=True)
        self.busca.setObjectName("buscaLayers")
        self.busca.textChanged.connect(self._filtrar)
        self.so_existentes = QCheckBox("Só os que o edifício tem")
        self.so_existentes.setChecked(True)
        self.so_existentes.toggled.connect(self._filtrar)
        topo.addWidget(self.busca, 1)
        topo.addWidget(self.so_existentes)
        coluna.addLayout(topo)
        self.botoes: dict[str, QToolButton] = {}
        grade = QGridLayout()
        grade.setSpacing(4)
        for k, (acao, texto, desenho, dica) in enumerate(ACOES):
            grade.addWidget(self._botao(acao, texto, desenho, dica, lambda a=acao: self.agir(a)), 0, k)
        coluna.addLayout(grade)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaLayers")
        self.lista.setColumnCount(len(COLUNAS))
        self.lista.setHeaderLabels(COLUNAS)
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lista.setIconSize(QSize(18, 18))
        self.lista.setUniformRowHeights(True)
        self.lista.setAlternatingRowColors(True)
        cabecalho = self.lista.header()
        cabecalho.setStretchLastSection(False)
        cabecalho.setSectionResizeMode(NOME, QHeaderView.ResizeMode.Stretch)
        for c in (LAMPADA, FLOCO, CADEADO, QUANTOS):
            cabecalho.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
            self.lista.headerItem().setTextAlignment(c, Qt.AlignmentFlag.AlignCenter)
            if c in INTERRUPTORES:
                self.lista.headerItem().setToolTip(c, INTERRUPTORES[c][-1])
        self.lista.itemClicked.connect(self._clicado)
        self.lista.itemSelectionChanged.connect(self._ligar_botoes)
        coluna.addWidget(self.lista, 1)
        self._montar_lista()
        pe = QHBoxLayout()
        pe.setSpacing(4)
        for nome, texto, desenho, dica, funcao in (
                ("todos", "Reexibir todos", "mostrar_tudo", "Acende todos os layers e traz de volta as peças ocultas; os congelados continuam congelados",
                 lambda: self.controle.aplicar("reexibir")),
                ("descongelar_todos", "Descongelar todos", "descongelar", "Descongela todos os layers", lambda: self.controle.aplicar("descongelar")),
                ("anterior", "Estado anterior", "desfazer", "Volta os layers a como estavam antes da última mudança",
                 lambda: self.controle.aplicar("anterior")),
                ("da_selecao", "Achar o da seleção", "selecionar", "Marca na lista os layers dos elementos escolhidos no modelador",
                 self.marcar_da_selecao)):
            pe.addWidget(self._botao(nome, texto, desenho, dica, funcao))
        coluna.addLayout(pe)
        nota = QLabel("Vale para a planta de lançamento, o 3D e as vistas de trabalho; nos dois últimos o aço sai na cor do layer. As pranchas, o Ctrl+P e o DXF saem sempre completos.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        controle.mudou.connect(self.atualizar)

    def _botao(self, nome: str, texto: str, desenho: str, dica: str, funcao) -> QToolButton:
        botao = QToolButton(text=texto, icon=icone(desenho), toolTip=dica)
        botao.setObjectName(f"layers_{nome}")
        botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        botao.setIconSize(QSize(26, 26))
        botao.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        botao.clicked.connect(lambda *_: funcao())
        self.botoes[nome] = botao
        return botao

    # --- a lista ------------------------------------------------------------------------------------------------------
    def _montar_lista(self) -> None:
        self.itens: dict[str, QTreeWidgetItem] = {}
        self.grupos: dict[str, QTreeWidgetItem] = {}
        negrito = QFont(self.lista.font())
        negrito.setBold(True)
        for grupo in lm.GRUPOS:
            pai = QTreeWidgetItem([grupo])
            pai.setFont(NOME, negrito)
            self.lista.addTopLevelItem(pai)
            pai.setExpanded(True)
            self.grupos[grupo] = pai
            for x in (x for x in lm.LAYERS if x.grupo == grupo):
                item = QTreeWidgetItem([x.nome])
                item.setIcon(NOME, _amostra(x.cor))
                item.setData(NOME, PAPEL, x.chave)
                pai.addChild(item)
                self.itens[x.chave] = item
        for item in (*self.itens.values(), *self.grupos.values()):
            item.setTextAlignment(QUANTOS, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            for c, (*_resto, dica) in INTERRUPTORES.items():
                item.setToolTip(c, dica)

    def _do_grupo(self, item) -> list[str]:
        """O layer do item ou, no título do grupo, os layers dele que estão na lista."""
        chave = item.data(NOME, PAPEL)
        if chave:
            return [chave]
        filhos = [item.child(k) for k in range(item.childCount())]
        return [f.data(NOME, PAPEL) for f in filhos if not f.isHidden()]

    def escolhidos(self) -> list[str]:
        return list(dict.fromkeys(c for item in self.lista.selectedItems() for c in self._do_grupo(item)))

    def atualizar_logo(self) -> None:
        """Depois do comando que mudou o modelo (vários seguidos contam uma vez)."""
        self._logo.start(200)

    def atualizar(self) -> None:
        layers = self.controle.atual()
        self.setEnabled(layers is not None)
        if layers is None:
            return
        self.setWindowTitle(f"Layers do modelo: {layers.edificio.nome}")
        self._quantos = lm.contagem(layers.edificio, layers.mapa)
        self._existem = lm.existem(layers.edificio, self._quantos)
        estado = layers.estado
        for chave, item in self.itens.items():
            for c, (conjunto, posto, normal, *_r) in INTERRUPTORES.items():
                self._por_icone(item, c, posto if chave in getattr(estado, conjunto) else normal)
            item.setText(QUANTOS, "" if chave in lm.SEM_CONTAGEM else str(self._quantos.get(chave, 0)))
            item.setForeground(NOME, QColor(CORES.texto if layers.ligado(chave) else CORES.texto_desabilitado))
        self._filtrar()

    @staticmethod
    def _por_icone(item, coluna: int, nome: str) -> None:
        """MT.2e: só o que mudou; os 165 ícones da lista trocados a cada clique custavam 14 ms."""
        if item.data(coluna, PAPEL_ICONE) != nome:
            item.setData(coluna, PAPEL_ICONE, nome)
            item.setIcon(coluna, icone(nome))

    def _filtrar(self, *_args) -> None:
        procurado = normalizar(self.busca.text().strip())
        layers = self.controle.atual()
        if layers is None:
            return
        estado = layers.estado
        for grupo, pai in self.grupos.items():
            for x in (x for x in lm.LAYERS if x.grupo == grupo):
                # o layer mexido fica na lista mesmo vazio: senão não haveria onde reexibi-lo
                fica = not self.so_existentes.isChecked() or x.chave in self._existem or x.chave in estado.congelados | estado.bloqueados
                self.itens[x.chave].setHidden(not fica or procurado not in normalizar(f"{x.nome} {grupo}"))
            visiveis = self._do_grupo(pai)
            pai.setHidden(not visiveis)
            for c, (conjunto, posto, normal, *_r) in INTERRUPTORES.items():
                self._por_icone(pai, c, posto if visiveis and set(visiveis) <= getattr(estado, conjunto) else normal)
        self._ligar_botoes()

    def _ligar_botoes(self) -> None:
        layers = self.controle.atual()
        escolhidos = set(self.escolhidos())
        estado = layers.estado if layers is not None else lm.EstadoLayers()
        ligados = {"ocultar": escolhidos - estado.ocultos, "reexibir": escolhidos & estado.ocultos, "isolar": escolhidos,
                   "congelar": escolhidos - estado.congelados, "descongelar": escolhidos & estado.congelados,
                   "bloquear": escolhidos - estado.bloqueados, "desbloquear": escolhidos & estado.bloqueados,
                   "todos": estado.ocultos or estado.pecas or estado.so_pecas, "descongelar_todos": estado.congelados, "anterior": estado.anteriores, "da_selecao": True}
        for nome, vale in ligados.items():
            self.botoes[nome].setEnabled(bool(vale))

    # --- ações --------------------------------------------------------------------------------------------------------
    def _clicado(self, item, coluna: int) -> None:
        """Clique na lâmpada, no floco ou no cadeado: troca o do layer; no título do grupo, o de todos os que estão na lista."""
        if coluna not in INTERRUPTORES or self.controle.atual() is None:
            return
        conjunto, _posto, _normal, por, tirar, _dica = INTERRUPTORES[coluna]
        chaves = self._do_grupo(item)
        postos = set(chaves) <= getattr(self.controle.atual().estado, conjunto)
        self.controle.aplicar(tirar if postos else por, chaves)

    def agir(self, acao: str) -> bool:
        chaves = self.escolhidos()
        return bool(chaves) and self.controle.aplicar(acao, chaves)

    def marcar_da_selecao(self) -> list[str]:
        chaves = self.controle.da_selecao()
        if not chaves:
            self.controle.j.statusBar().showMessage("Layers: escolha antes um elemento na planta ou no 3D", 5000)
            return []
        self.busca.clear()
        self.lista.clearSelection()
        for c in chaves:
            self.itens[c].setSelected(True)
        self.lista.scrollToItem(self.itens[chaves[0]])
        return chaves

    def changeEvent(self, ev) -> None:  # noqa: N802
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.atualizar_logo()
