"""BP.4: a janela de um parafuso, eletrodo ou chumbador do escritório, com o que as verificações de ligação pedem dele. As regras são de
`estructo.aco.meios_proprios`; aqui só a tela."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import biblioteca as bb
from estructo.aco import meios_proprios as mp
from estructo.unidades import ler_numero
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

_LOCAL = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
_CAMPOS = {mp.PARAFUSO: ("fyb", "fub", "d_max", "protensao"), mp.ELETRODO: ("fub",), mp.BARRA_GANCHO: ("fyb", "fub", "d_max", "nervurada"),
           mp.HASTE_QUIMICA: ("fyb", "fub", "d_max", "tau_ucr", "tau_cr", "gama_inst"), mp.PARABOLT: ("gama_inst", "tabela")}


def _texto(v: float) -> str:
    """Com as casas que o número tem e sem ponto de milhar, que a leitura não aceita."""
    return f"{v:.6f}".rstrip("0").rstrip(".").replace(".", ",")


class TabelaEmColunas(QTableWidget):
    """Uma coluna por diâmetro ou espessura, como nos catálogos, e uma linha por (chave, rótulo, unidade) de `campos`. Ctrl+V cola do Excel a
    partir da célula atual."""

    def __init__(self, campos, medidas, nome: str) -> None:
        super().__init__(len(campos), 0)
        self.linhas = tuple(campos)
        self.setObjectName(nome)
        self.setVerticalHeaderLabels([f"{r} ({u})" if u else r for _c, r, u in self.linhas])
        self.horizontalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(26)
        self.setAlternatingRowColors(True)
        for linha in medidas:
            self.acrescentar(linha)

    def acrescentar(self, valores=()) -> None:
        self.blockSignals(True)
        c = self.columnCount()
        self.insertColumn(c)
        for r in range(self.rowCount()):
            item = QTableWidgetItem(_texto(valores[r]) if valores else "")
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.setItem(r, c, item)
        self.setColumnWidth(c, 74)
        self.blockSignals(False)
        self.itemChanged.emit(self.item(0, c))

    def tirar(self) -> None:
        if self.columnCount():
            self.removeColumn(self.currentColumn() if self.currentColumn() >= 0 else self.columnCount() - 1)
            self.itemChanged.emit(QTableWidgetItem())

    def medidas(self) -> tuple[tuple[float, ...], ...]:
        """`ValueError` com a célula que não é número; a vazia vale zero, que a conferência acusa."""
        saida = []
        for c in range(self.columnCount()):
            linha = []
            for r, (_chave, rotulo, _u) in enumerate(self.linhas):
                texto = self.item(r, c).text().strip() if self.item(r, c) else ""
                try:
                    linha.append(float(ler_numero(texto)) if texto else 0.0)
                except ValueError:
                    raise ValueError(f"«{texto}» em «{rotulo}» não é um número") from None
            saida.append(tuple(linha))
        return tuple(saida)

    def colar(self, texto: str) -> None:
        r0, c0 = max(self.currentRow(), 0), max(self.currentColumn(), 0)
        linhas = [x.split("\t") for x in texto.rstrip("\r\n").splitlines()]
        while self.columnCount() < c0 + max(map(len, linhas), default=0):
            self.acrescentar()
        self.blockSignals(True)
        for r, valores in enumerate(linhas[:self.rowCount() - r0]):
            for c, v in enumerate(valores):
                self.item(r0 + r, c0 + c).setText(v.strip())
        self.blockSignals(False)
        self.itemChanged.emit(self.item(0, 0))

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        if evento.modifiers() == Qt.KeyboardModifier.ControlModifier and evento.key() == Qt.Key.Key_V and QApplication.clipboard().text():
            self.colar(QApplication.clipboard().text())
            return
        super().keyPressEvent(evento)


class JanelaMeio(QDialog):
    def __init__(self, m: mp.Meio, titulo: str, conferir, em_uso: bool = False, tipos: tuple[str, ...] = (), pai: QWidget | None = None) -> None:
        """`conferir(meio)`: o motivo de não poder guardar, ou vazio. `tipos`: os que se podem escolher; só o dele, nada a escolher."""
        super().__init__(pai)
        self.setObjectName("janelaMeio")
        self.setWindowTitle(titulo)
        self._conferir = conferir
        coluna = QVBoxLayout(self)
        self.form = form = QFormLayout()
        form.setVerticalSpacing(8)
        coluna.addLayout(form)
        self.nome = QLineEdit(m.nome)
        self.nome.setObjectName("meioNome")
        self.nome.setMaxLength(bb.NOME_MAXIMO)
        self.nome.setMinimumWidth(260)
        form.addRow("Nome", self.nome)
        self.tipo = QComboBox()
        self.tipo.setObjectName("meioTipo")
        self.tipo.addItems(list(tipos) if m.tipo in tipos else [m.tipo])
        self.tipo.setCurrentText(m.tipo)
        form.addRow("Tipo", self.tipo)
        form.setRowVisible(self.tipo, self.tipo.count() > 1)
        self.campos: dict[str, QWidget] = {}
        for chave, unidade, casas, valor, dica in (
                ("fyb", " MPa", 1, m.fyb, ""), ("fub", " MPa", 1, m.fub, ""),
                ("d_max", " mm", 1, m.d_max, "O maior diâmetro em que o fabricante garante essas resistências. Zero: sem limite"),
                ("tau_ucr", " MPa", 1, m.tau[0], "τRk da avaliação técnica do produto. Se ele muda com o diâmetro, use o menor ou crie um item por diâmetro. Zero: digita-se em cada ligação"),
                ("tau_cr", " MPa", 1, m.tau[1], "τRk da avaliação técnica do produto. Se ele muda com o diâmetro, use o menor ou crie um item por diâmetro. Zero: digita-se em cada ligação"),
                ("gama_inst", "", 1, m.gama_inst, "γinst da avaliação técnica: 1,0; 1,2 ou 1,4. Zero: digita-se em cada ligação")):
            c = self.campos[chave] = QDoubleSpinBox()
            c.setObjectName(f"meio_{chave}")
            c.setLocale(_LOCAL)
            c.setRange(0, 5000)
            c.setDecimals(casas)
            c.setSuffix(unidade)
            c.setValue(valor)
            c.setToolTip(dica)
            if dica:
                c.setSpecialValueText("sem limite" if chave == "d_max" else "em cada ligação")
            c.valueChanged.connect(self._mudou)
            form.addRow(QLabel(), c)
        self.protensao = self.campos["protensao"] = QComboBox()
        self.protensao.setObjectName("meioProtensao")
        for chave, texto in mp.PROTENSOES.items():
            self.protensao.addItem(texto, chave)
        self.protensao.setCurrentIndex(max(self.protensao.findData(m.protensao), 0))
        self.protensao.setToolTip("Na ligação por atrito, a protensão da Tabela 19 da NBR 8800, 6.8.4.1. Pede fub igual ou maior que o da classe")
        self.protensao.currentIndexChanged.connect(self._mudou)
        form.addRow("Aperto por atrito", self.protensao)
        self.nervurada = self.campos["nervurada"] = QCheckBox("Barra nervurada")
        self.nervurada.setObjectName("meioNervurada")
        self.nervurada.setChecked(m.nervurada)
        self.nervurada.setToolTip("Marcada, a aderência ao longo do trecho reto é a da barra nervurada; desmarcada, a da barra lisa")
        self.nervurada.toggled.connect(self._mudou)
        form.addRow("", self.nervurada)
        self.tabela = TabelaEmColunas(mp.COLUNAS, m.medidas, "tabelaParabolt")
        self.tabela.itemChanged.connect(self._mudou)
        self.caixa_da_tabela = self.campos["tabela"] = QWidget()
        caixa = QVBoxLayout(self.caixa_da_tabela)
        caixa.setContentsMargins(0, 0, 0, 0)
        nota = QLabel("Valores da avaliação técnica do produto no concreto C20/25, uma coluna por diâmetro. Ctrl+V cola do Excel.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        caixa.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        mais, menos = QPushButton("Acrescentar diâmetro"), QPushButton("Tirar diâmetro")
        mais.clicked.connect(lambda: self.tabela.acrescentar())
        menos.clicked.connect(lambda: self.tabela.tirar())
        botoes.addWidget(mais)
        botoes.addWidget(menos)
        botoes.addStretch(1)
        caixa.addLayout(botoes)
        coluna.addWidget(self.caixa_da_tabela, 1)
        self.uso = QLabel("O item está em uso no projeto aberto: os valores novos entram com outro nome.")
        self.uso.setVisible(em_uso)
        self.motivo, self.limites = QLabel(), QLabel()
        self.motivo.setObjectName("meioMotivo")
        self.limites.setObjectName("meioLimites")
        pintar(self.uso, lambda: f"color:{CORES.texto_secundario};")
        pintar(self.motivo, lambda: f"color:{CORES.vermelho};")
        pintar(self.limites, lambda: f"color:{CORES.ambar};")
        for r in (self.uso, self.limites, self.motivo):
            r.setWordWrap(True)
            coluna.addWidget(r)
        coluna.addStretch(0)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.salvar = QPushButton("Salvar")
        self.salvar.setObjectName("meioSalvar")
        self.salvar.setDefault(True)
        self.salvar.setProperty("papel", "principal")
        self.salvar.clicked.connect(self.accept)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.salvar)
        coluna.addLayout(rodape)
        self.nome.textChanged.connect(self._mudou)
        self.tipo.currentTextChanged.connect(self._trocar_tipo)
        self._trocar_tipo()

    def _trocar_tipo(self) -> None:
        tipo = self.tipo.currentText()
        rotulos = {"fyb": "Escoamento, fy" if tipo in mp.CHUMBADORES else "Escoamento, fyb",
                   "fub": "Metal da solda, fw" if tipo == mp.ELETRODO else "Ruptura, fu" if tipo in mp.CHUMBADORES else "Ruptura, fub",
                   "d_max": "Maior diâmetro", "tau_ucr": "Aderência sem fissura, τRk", "tau_cr": "Aderência fissurado, τRk", "gama_inst": "Instalação, γinst"}
        for chave, campo in self.campos.items():
            if chave == "tabela":
                campo.setVisible(chave in _CAMPOS[tipo])
                continue
            self.form.setRowVisible(campo, chave in _CAMPOS[tipo])
            if chave in rotulos:
                self.form.labelForField(campo).setText(rotulos[chave])
        if tipo == mp.PARABOLT and not self.tabela.columnCount():
            self.tabela.acrescentar()
        self.resize(*((900, 680) if tipo == mp.PARABOLT else (460, 300)))
        self._mudou()

    def meio(self) -> mp.Meio:
        """`ValueError` com a célula da tabela que não é número."""
        tipo = self.tipo.currentText()
        valem = _CAMPOS[tipo]
        v = {c: round(self.campos[c].value(), 1) if c in valem else 0.0 for c in ("fyb", "fub", "d_max", "tau_ucr", "tau_cr", "gama_inst")}
        return mp.Meio(self.nome.text().strip(), tipo, v["fyb"], v["fub"], v["d_max"], self.protensao.currentData() if "protensao" in valem else "",
                       "nervurada" in valem and self.nervurada.isChecked(), (v["tau_ucr"], v["tau_cr"]), v["gama_inst"],
                       self.tabela.medidas() if "tabela" in valem else ())

    def _mudou(self, *_args) -> None:
        try:
            m = self.meio()
            motivo = self._conferir(m)
        except ValueError as erro:
            m, motivo = None, str(erro)
        self.motivo.setText(motivo[:1].upper() + motivo[1:])
        self.limites.setText("" if motivo else mp.avisos(m))
        self.salvar.setEnabled(not motivo)
