"""P.12e3: conversor de unidades (Ferramentas › Calculadora › Unidades, botão `calculadora.unidades`). As grandezas ficam
em botões à esquerda; o valor digitado sai na hora em todas as unidades da grandeza. Sem Calcular: não há resultado que
possa ficar velho. As contas são de `estructo.conversor`."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import conversor as cv
from estructo import unidades as un
from estructo_ui.ferramenta_isolada import CabecalhoFerramenta, aplicar_estilo, cartao
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class ConversorUnidades(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        aplicar_estilo(self, so_folha=True)
        self.setWindowTitle("Conversor de unidades")
        self.resize(820, 680)
        self._guardado = {c.nome: (cv.escrever(c.exemplo), c.padrao) for c in cv.CATEGORIAS}    # o que ficou em cada grandeza

        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        lista = QWidget()
        ll = QVBoxLayout(lista)
        ll.setContentsMargins(0, 0, 0, 0)
        for i, c in enumerate(cv.CATEGORIAS):
            b = QPushButton(c.nome)
            b.setCheckable(True)
            b.setMinimumHeight(40)
            pintar(b, lambda: f"QPushButton:checked {{ background: {CORES.petroleo}; color: white; font-weight: 600; }}")
            self.grupo.addButton(b, i)
            ll.addWidget(b)
        ll.addStretch(1)
        self.grupo.idClicked.connect(self.mostrar)

        self.valor = QLineEdit()
        self.valor.setObjectName("valorConversor")
        self.valor.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.valor.setMinimumHeight(40)
        self.unidade = QComboBox()
        self.unidade.setMinimumHeight(40)
        self.unidade.setMinimumWidth(130)
        entrada = QHBoxLayout()
        entrada.addWidget(self.valor, 1)
        entrada.addWidget(self.unidade)
        self.erro = QLabel()
        self.erro.setObjectName("textoErro")
        self.erro.setWordWrap(True)
        self.tabela = QTableWidget(0, 2)
        self.tabela.setObjectName("tabelaConversor")
        self.tabela.setHorizontalHeaderLabels(("Valor", "Unidade"))
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.verticalHeader().setDefaultSectionSize(36)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.setColumnWidth(1, 130)
        self.tabela.cellDoubleClicked.connect(lambda i, _j: self.copiar(i))
        self.dica = QLabel("Duplo clique numa linha copia o valor. tf e kgf com g = 9,80665 m/s².")
        self.dica.setObjectName("textoSecundario")
        self.dica.setWordWrap(True)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addLayout(entrada)
        ld.addWidget(self.erro)
        ld.addWidget(self.tabela, 1)
        ld.addWidget(self.dica)

        corpo = QWidget()
        lc = QHBoxLayout(corpo)
        lc.setContentsMargins(12, 10, 12, 12)
        lc.setSpacing(10)
        lc.addWidget(cartao(lista, "Grandeza"))
        lc.addWidget(cartao(direita, "Valor"), 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(CabecalhoFerramenta("Conversor de unidades"))
        raiz.addWidget(corpo, 1)

        self.categoria = cv.CATEGORIAS[0]
        self.valor.textChanged.connect(self._converter)
        self.unidade.currentIndexChanged.connect(self._converter)
        self.mostrar(0)

    def mostrar(self, indice: int) -> None:
        """Troca a grandeza e traz de volta o valor e a unidade que estavam nela."""
        self.categoria = cv.CATEGORIAS[indice]
        self.grupo.button(indice).setChecked(True)
        texto, unidade = self._guardado[self.categoria.nome]
        for w in (self.valor, self.unidade):
            w.blockSignals(True)
        self.unidade.clear()
        self.unidade.addItems(list(self.categoria.fatores))
        self.unidade.setCurrentText(unidade)
        self.valor.setText(texto)
        for w in (self.valor, self.unidade):
            w.blockSignals(False)
        self._converter()
        self.valor.setFocus()
        self.valor.selectAll()

    def _converter(self, *_args) -> None:
        self._guardado[self.categoria.nome] = (self.valor.text(), self.unidade.currentText())
        try:
            valores = cv.converter(un.ler_numero(self.valor.text()), self.categoria.nome, self.unidade.currentText())
        except ValueError as erro:
            self.erro.setText("Digite um valor." if not self.valor.text().strip() else f"⚠ {erro}")
            self.tabela.setRowCount(0)
            return
        self.erro.setText("")
        self.tabela.setRowCount(len(valores))
        for i, (u, v) in enumerate(valores.items()):
            item = QTableWidgetItem(cv.escrever(v))
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            nome = QTableWidgetItem(u)
            if u == self.unidade.currentText():
                for celula in (item, nome):
                    fonte = celula.font()
                    fonte.setBold(True)
                    celula.setFont(fonte)
            self.tabela.setItem(i, 0, item)
            self.tabela.setItem(i, 1, nome)

    def copiar(self, linha: int) -> None:
        QGuiApplication.clipboard().setText(self.tabela.item(linha, 0).text())
        self.dica.setText(f"Copiado: {self.tabela.item(linha, 0).text()} {self.tabela.item(linha, 1).text()}")
