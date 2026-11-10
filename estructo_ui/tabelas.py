"""Painel Tabelas (J.10): pilares, vigas e lajes da planta de trabalho, ligados ao modelo.

Só leitura: a edição continua pelo painel Propriedades (comandos de domínio, PLANEJAMENTO 10.1). As linhas vêm de
`estructo.tabelas_elementos` e são refeitas a cada diferença do modelo; com o painel recolhido, a tabela só marca que
ficou atrasada e se refaz ao aparecer (como a vista 3D escondida, J.7). Clicar numa linha seleciona o elemento em
todas as vistas; a seleção feita em outro lugar marca as linhas.
"""
from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QItemSelection, QItemSelectionModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView, QTabWidget

from estructo import tabelas_elementos as te
from estructo import unidades as un

# coluna → (grandeza da apresentação, casas padrão); sem grandeza: texto ou inteiro como está
_GRANDEZAS = {"x": ("coordenada", 1), "y": ("coordenada", 1), "b": ("dimensao_secao", 1),
              "h": ("dimensao_secao", 1), "dfs": ("dimensao_secao", 1), "rebaixo": ("dimensao_secao", 1),
              "comprimento": ("comprimento", 2)}
ROTULOS = {"pilares": "Pilares", "vigas": "Vigas", "lajes": "Lajes"}


def titulo_da_coluna(chave: str, titulo: str) -> str:
    if chave in _GRANDEZAS:
        return f"{titulo} ({un.unidade_de_apresentacao(_GRANDEZAS[chave][0])})"
    if chave == "area":
        return f"{titulo} (m²)"
    return titulo


def texto_do_valor(chave: str, valor) -> str:
    """Valor interno (m, m²) como a tela mostra: unidade e casas da apresentação ativa do projeto."""
    if chave in _GRANDEZAS:
        grandeza, casas = _GRANDEZAS[chave]
        unidade = un.unidade_de_apresentacao(grandeza)
        return un.formatar_numero(un.de_interna(valor, grandeza, unidade), un.casas_de_apresentacao(grandeza, casas))
    if chave == "area":
        return un.formatar_numero(valor, 2)
    if chave == "excecoes":
        return str(valor) if valor else ""
    return str(valor)


class ModeloTabela(QAbstractTableModel):
    def __init__(self, tabela: str, parent=None) -> None:
        super().__init__(parent)
        self.tabela = tabela
        self.colunas = te.COLUNAS[tabela]
        self.linhas: list[te.Linha] = []

    def rowCount(self, parent=QModelIndex()) -> int:   # noqa: N802 (Qt)
        return 0 if parent.isValid() else len(self.linhas)

    def columnCount(self, parent=QModelIndex()) -> int:   # noqa: N802 (Qt)
        return 0 if parent.isValid() else len(self.colunas)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        chave = self.colunas[index.column()][0]
        valor = self.linhas[index.row()].valores[index.column()]
        if role == Qt.ItemDataRole.DisplayRole:
            return texto_do_valor(chave, valor)
        if role == Qt.ItemDataRole.TextAlignmentRole and not isinstance(valor, str):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ToolTipRole and chave == "excecoes" and valor:
            return f"{valor} ocorrência(s) desta planta com valor próprio (painel Propriedades, \"Editar em\")"
        if role == Qt.ItemDataRole.UserRole:
            return self.linhas[index.row()].elemento_id
        return None

    def headerData(self, secao, orientacao, role=Qt.ItemDataRole.DisplayRole):   # noqa: N802 (Qt)
        if role == Qt.ItemDataRole.DisplayRole and orientacao == Qt.Orientation.Horizontal:
            return titulo_da_coluna(*self.colunas[secao])
        return None

    def trocar(self, linhas: list[te.Linha]) -> None:
        self.beginResetModel()
        self.linhas = linhas
        self.endResetModel()


class PainelTabelas(QTabWidget):
    """Abas Pilares, Vigas e Lajes. `selecionados` emite os IDs escolhidos nas linhas."""
    selecionados = Signal(frozenset)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("painelTabelasAbas")
        self.setDocumentMode(True)
        self.modelos: dict[str, ModeloTabela] = {}
        self.vistas: dict[str, QTableView] = {}
        self.edificio = None
        self.pavimento_id = ""
        self.atrasada = False
        self._selecao: frozenset = frozenset()
        self._sincronizando = False
        for tabela in te.TABELAS:
            modelo = ModeloTabela(tabela, self)
            vista = QTableView()
            vista.setObjectName(f"tabela_{tabela}")
            vista.setModel(modelo)
            vista.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            vista.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            vista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            vista.setAlternatingRowColors(True)
            vista.verticalHeader().setVisible(False)
            vista.verticalHeader().setDefaultSectionSize(22)
            vista.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            vista.horizontalHeader().setStretchLastSection(False)
            vista.selectionModel().selectionChanged.connect(lambda *_a, t=tabela: self._ao_escolher(t))
            self.modelos[tabela] = modelo
            self.vistas[tabela] = vista
            self.addTab(vista, ROTULOS[tabela])

    # --- dados -----------------------------------------------------------------------------------------------
    def definir(self, edificio, pavimento_id: str, visivel: bool = True) -> None:
        """Planta mostrada. Com o painel recolhido, só marca a tabela como atrasada."""
        self.edificio, self.pavimento_id = edificio, pavimento_id or ""
        if not visivel:
            self.atrasada = True
            return
        self.atualizar()

    def atualizar(self) -> None:
        self.atrasada = False
        for tabela, modelo in self.modelos.items():
            modelo.trocar(te.linhas(self.edificio, self.pavimento_id, tabela))
        self._marcar(self._selecao)
        self._atualizar_rotulos()

    def _atualizar_rotulos(self) -> None:
        for i, tabela in enumerate(te.TABELAS):
            self.setTabText(i, f"{ROTULOS[tabela]} ({len(self.modelos[tabela].linhas)})")

    # --- seleção ---------------------------------------------------------------------------------------------
    def _ao_escolher(self, tabela: str) -> None:
        if self._sincronizando:
            return
        vista = self.vistas[tabela]
        ids = frozenset(vista.model().data(i, Qt.ItemDataRole.UserRole) for i in vista.selectionModel().selectedRows())
        self.selecionados.emit(ids)

    def selecionar(self, ids) -> None:
        """Marca as linhas dos elementos selecionados em outra vista (sem emitir `selecionados`)."""
        self._selecao = frozenset(ids)
        if not self.atrasada:
            self._marcar(self._selecao)

    def _marcar(self, ids: frozenset) -> None:
        self._sincronizando = True
        try:
            for tabela, vista in self.vistas.items():
                modelo = self.modelos[tabela]
                selecao = QItemSelection()
                primeira = None
                for r, linha in enumerate(modelo.linhas):
                    if linha.elemento_id in ids:
                        selecao.select(modelo.index(r, 0), modelo.index(r, modelo.columnCount() - 1))
                        primeira = primeira if primeira is not None else r
                vista.selectionModel().select(selecao, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                if primeira is not None:
                    vista.scrollTo(modelo.index(primeira, 0), QAbstractItemView.ScrollHint.PositionAtCenter)
        finally:
            self._sincronizando = False

    def ids_mostrados(self, tabela: str) -> list[str]:
        return [ln.elemento_id for ln in self.modelos[tabela].linhas]

    def textos(self, tabela: str) -> list[list[str]]:
        """Texto de cada célula como a tela mostra (conferência do ensaio do aceite)."""
        modelo = self.modelos[tabela]
        return [[modelo.data(modelo.index(r, c)) for c in range(modelo.columnCount())] for r in range(modelo.rowCount())]
