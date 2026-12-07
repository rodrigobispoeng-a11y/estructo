"""T.1 (pedido do Eng. Rodrigo em 22/11/2026): Importar edifício do TQS.

O engenheiro escolhe a pasta do edifício do TQS; a janela lista as plantas achadas (`estructo.tqs.edificio_pasta`)
com o tipo, a cota, o pé-direito (até a planta de baixo, como no TQS; 26/11/2026) e as repetições deduzidas da listagem de cada planta (D-520), editáveis, e os avisos da
leitura. «Importar» monta o edifício novo no projeto (pavimentos, pilares, vigas, lajes, escadas e cargas). A pasta
do TQS só é lida, nunca gravada.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from estructo.modelo import TIPOS_PAVIMENTO
from estructo.tqs import edificio_pasta as ep

COLUNAS = ("Planta (pasta)", "Título no TQS", "Pisos", "Tipo", "Cota (m)", "Pé-direito (m)", "Repetições")


def _pes_direitos(plantas) -> list:
    """Pé-direito (até a planta de baixo) de cada planta lida, pela cota e pela altura (até a de cima) deduzidas da
    listagem; None onde falta dado (planta sem listagem)."""
    saida = []
    for k, p in enumerate(plantas):
        if p.repeticoes > 1 and p.altura is not None:
            saida.append(p.altura)
        elif k == 0:
            saida.append(0.0)
        else:
            b = plantas[k - 1]
            if None in (p.cota, b.cota, b.altura):
                saida.append(None)
            else:
                saida.append(round(p.cota - (b.cota + b.altura * (max(b.repeticoes, 1) - 1)), 9))
    return saida


class DialogoImportarTQS(QDialog):
    def __init__(self, fck: float = 30.0, pasta_inicial: str = "", pai=None) -> None:
        super().__init__(pai)
        self.setWindowTitle("Importar edifício do TQS")
        self.setObjectName("dialogoImportarTQS")
        self.setMinimumSize(820, 560)
        self.edificio: ep.EdificioPasta | None = None
        caixa = QVBoxLayout(self)
        explica = QLabel("Escolha a pasta do edifício no TQS (a que tem uma subpasta por planta). As cotas, os pés-direitos "
                         "(até a planta de baixo) e as repetições vêm da listagem de cada planta; confira e corrija na tabela antes de importar. "
                         "A pasta do TQS só é lida.")
        explica.setWordWrap(True)
        caixa.addWidget(explica)
        linha = QHBoxLayout()
        self.pasta = QLineEdit(pasta_inicial)
        self.pasta.setObjectName("importarTqsPasta")
        self.pasta.setPlaceholderText(r"C:\TQS\<edifício>")
        self.pasta.editingFinished.connect(lambda: self.carregar(self.pasta.text()))
        procurar = QPushButton("Procurar…")
        procurar.clicked.connect(self._procurar)
        linha.addWidget(self.pasta, 1)
        linha.addWidget(procurar)
        caixa.addLayout(linha)
        form = QFormLayout()
        self.nome = QLineEdit()
        self.nome.setObjectName("importarTqsNome")
        self.fck = QDoubleSpinBox()
        self.fck.setRange(10.0, 90.0)
        self.fck.setDecimals(0)
        self.fck.setSuffix(" MPa")
        self.fck.setValue(fck)
        form.addRow("Nome do edifício", self.nome)
        form.addRow("fck de vigas e lajes", self.fck)
        self.armaduras = QCheckBox("Importar a armadura das vigas dos desenhos do TQS (DWG da pasta VIGAS)")
        self.armaduras.setObjectName("importarTqsArmaduras")
        self.armaduras.setChecked(True)
        form.addRow("", self.armaduras)
        caixa.addLayout(form)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("importarTqsPlantas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.verticalHeader().setVisible(False)
        caixa.addWidget(self.tabela, 2)
        caixa.addWidget(QLabel("Avisos da leitura"))
        self.avisos = QPlainTextEdit()
        self.avisos.setObjectName("importarTqsAvisos")
        self.avisos.setReadOnly(True)
        caixa.addWidget(self.avisos, 1)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Importar")
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        caixa.addWidget(self.botoes)
        if pasta_inicial:
            self.carregar(pasta_inicial)

    def _procurar(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Pasta do edifício no TQS", self.pasta.text() or "C:/TQS")
        if pasta:
            self.pasta.setText(pasta)
            self.carregar(pasta)

    def carregar(self, pasta: str) -> bool:
        """Lê a pasta e preenche a tabela; erro de leitura fica nos avisos e o Importar fica bloqueado."""
        self.edificio = None
        self.tabela.setRowCount(0)
        if not pasta.strip():
            self._liberar()
            return False
        try:
            self.edificio = ep.ler_pasta(pasta.strip())
        except (OSError, ValueError) as erro:
            self.avisos.setPlainText(f"Não foi possível ler a pasta: {erro}")
            self._liberar()
            return False
        ed = self.edificio
        self.nome.setText(ed.nome)
        if ed.fck is not None and ed.fck.vigas_lajes is not None:
            self.fck.setValue(ed.fck.vigas_lajes)   # T.10o: o do edifício do TQS (CRITESC da raiz)
        self.tabela.setRowCount(len(ed.plantas))
        pes = _pes_direitos(ed.plantas)
        self._encadeando = True
        for k, p in enumerate(ed.plantas):
            for c, texto in enumerate((p.nome, p.titulo, ", ".join(str(s.numero) for s in p.pisos) or "—")):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tabela.setItem(k, c, item)
            tipo = QComboBox()
            tipo.addItems(TIPOS_PAVIMENTO)
            tipo.setCurrentText(p.tipo)
            self.tabela.setCellWidget(k, 3, tipo)
            for c, valor in ((4, p.cota), (5, pes[k])):
                campo = QDoubleSpinBox()
                campo.setRange(-1000.0, 10000.0)
                campo.setDecimals(3)
                campo.setSpecialValueText("—")
                campo.setValue(valor if valor is not None else campo.minimum())
                campo.valueChanged.connect(self._liberar)
                self.tabela.setCellWidget(k, c, campo)
            rep = QSpinBox()
            rep.setRange(1, 200)
            rep.setValue(p.repeticoes)
            rep.valueChanged.connect(self._encadear)
            self.tabela.setCellWidget(k, 6, rep)
            self.tabela.cellWidget(k, 5).valueChanged.connect(self._encadear)
        self._encadeando = False
        self.avisos.setPlainText("\n".join(ed.avisos) or "Nenhum aviso.")
        self._liberar()
        return True

    def _encadear(self, *_args) -> None:
        """Pé-direito ou repetições editados: as cotas de cima se refazem a partir da planta mais baixa (cota =
        última repetição da de baixo + pé-direito), como na janela Dados do edifício."""
        if getattr(self, "_encadeando", False):
            return
        n = self.tabela.rowCount()
        valores = [(self.tabela.cellWidget(k, 4), self.tabela.cellWidget(k, 5).value(),
                    self.tabela.cellWidget(k, 6).value()) for k in range(n)]
        self._encadeando = True
        try:
            for k in range(1, n):
                cota_b, pe_b, rep_b = valores[k - 1]
                cota, pe, _ = valores[k]
                if cota_b.value() == cota_b.minimum() or pe == self.tabela.cellWidget(k, 5).minimum() \
                        or pe_b == self.tabela.cellWidget(k - 1, 5).minimum():
                    break
                cota.setValue(cota_b.value() + pe_b * (rep_b - 1) + pe)
        finally:
            self._encadeando = False

    def _liberar(self, *_args) -> None:
        ok = self.edificio is not None and all(
            self.tabela.cellWidget(k, c).value() != self.tabela.cellWidget(k, c).minimum()
            for k in range(self.tabela.rowCount()) for c in (4, 5))
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)

    def resultado(self) -> tuple[ep.EdificioPasta, str, float]:
        """O edifício lido com o tipo, a cota, o pé-direito e as repetições da tabela, o nome e o fck. A leitura da pasta
        guarda a altura até a planta de cima: o pé-direito da tabela volta para ela (repetida: o próprio; as demais: até
        a cota da de cima; a mais alta: o pé-direito dela)."""
        ed = self.edificio
        n = len(ed.plantas)
        cotas = [self.tabela.cellWidget(k, 4).value() for k in range(n)]
        pes = [self.tabela.cellWidget(k, 5).value() for k in range(n)]
        reps = [self.tabela.cellWidget(k, 6).value() for k in range(n)]
        for k, p in enumerate(ed.plantas):
            p.tipo = self.tabela.cellWidget(k, 3).currentText()
            p.cota = cotas[k]
            p.repeticoes = reps[k]
            if reps[k] > 1 or k + 1 == n:
                p.altura = pes[k] if pes[k] > 0 else 3.0
            else:
                p.altura = cotas[k + 1] - cotas[k]
        ed.armaduras = self.armaduras.isChecked()
        return ed, self.nome.text().strip() or ed.nome, self.fck.value()
