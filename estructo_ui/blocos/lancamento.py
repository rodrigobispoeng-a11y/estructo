"""Q.2b2/Q.2b4: lançar o bloco sobre estacas na planta, sob um ou vários pilares (Modelagem › Fundação).

Fluxo pedido pelo Eng. Rodrigo (13/11/2026): o botão abre esta janela com as dimensões do bloco (número de estacas e
arranjo do catálogo `fundacoes.blocos.arranjos`, diâmetro, espaçamento entre eixos, folga de borda e altura, automática
pela D-211 ou informada); "Aplicar" fecha a janela e a barra de comando pede o pilar ou os pilares (caixa de seleção ou
Shift soma); Enter ou o botão direito confirmam e o bloco é inserido. O bloco é montado pelo domínio
(`modelo.blocos.bloco_sob_pilares`) e entra no modelo pelo comando `criar`, com desfazer. A tela não calcula.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import arranjos as ar


def _campo(minimo: float, maximo: float, valor: float, sufixo: str, passo: float = 0.05) -> QDoubleSpinBox:
    campo = QDoubleSpinBox()
    campo.setRange(minimo, maximo)
    campo.setDecimals(2)
    campo.setSingleStep(passo)
    campo.setValue(valor)
    campo.setSuffix(sufixo)
    return campo


class DialogoBloco(QDialog):
    """Dimensões do bloco antes de escolher os pilares. `criterios`: os `ParametrosBlocos` efetivos do projeto, que
    dão o espaçamento e a folga iniciais; `anteriores`: os `valores()` do último lançamento (a janela os repete)."""

    def __init__(self, criterios=None, anteriores: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from estructo.fundacoes.blocos.criterios import parametros
        crit = parametros() if criterios is None else criterios
        v = dict(anteriores or {})
        self.setWindowTitle("Bloco sobre estacas")
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(f"{n} estaca{'s' if n > 1 else ''}", n)
        self.n.setCurrentIndex(max(self.n.findData(v.get("n", 4)), 0))
        self.arranjo = QComboBox()
        self.n.currentIndexChanged.connect(self._arranjos)
        self._arranjos()
        self.arranjo.setCurrentIndex(max(self.arranjo.findText(v.get("arranjo", "")), 0))
        self.diametro = _campo(0.15, 3.0, v.get("diametro", 0.40), " m")
        self.espacamento = _campo(1.0, 10.0, v.get("espacamento", crit.espacamento_min_d), " × D", 0.1)
        self.espacamento.setToolTip("Distância entre eixos de estacas vizinhas, em diâmetros (critério de Blocos)")
        self.folga = _campo(0.0, 2.0, v.get("folga", crit.folga_borda), " m")
        self.folga.setToolTip("Da face da estaca à face do bloco (critério de Blocos)")
        self.altura_auto = QCheckBox("Altura automática (bloco rígido, D-211)")
        self.altura_auto.setChecked(v.get("altura") is None)
        self.altura = _campo(0.30, 5.0, v.get("altura") or 0.80, " m")
        self.altura.setEnabled(not self.altura_auto.isChecked())
        self.altura_auto.toggled.connect(lambda auto: self.altura.setEnabled(not auto))
        form.addRow("Estacas", self.n)
        form.addRow("Arranjo", self.arranjo)
        form.addRow("Diâmetro", self.diametro)
        form.addRow("Espaçamento", self.espacamento)
        form.addRow("Folga de borda", self.folga)
        form.addRow(self.altura_auto)
        form.addRow("Altura", self.altura)
        col.addLayout(form)
        nota = QLabel("Ao aplicar, selecione na planta o pilar ou os pilares do bloco (caixa ou Shift soma) e tecle "
                      "Enter ou o botão direito. Origem no centro dos pilares.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def _arranjos(self) -> None:
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)

    def valores(self) -> dict:
        """As escolhas da janela (serializáveis: o arranjo vai pelo nome), guardadas para o próximo lançamento."""
        return {"n": self.n.currentData(), "arranjo": self.arranjo.currentText(), "diametro": self.diametro.value(),
                "espacamento": self.espacamento.value(), "folga": self.folga.value(),
                "altura": None if self.altura_auto.isChecked() else self.altura.value()}


def montar_bloco(valores: dict, edificio, pavimento_id: str, ids_pilares, nome: str, criterios=None):
    """Bloco do domínio com as escolhas da janela sob os pilares escolhidos na planta (ValueError com o motivo se não
    der)."""
    from estructo.modelo.blocos import bloco_sob_pilares
    arranjo = next((a for a in ar.CATALOGO[valores["n"]] if a.nome == valores["arranjo"]), ar.CATALOGO[valores["n"]][0])
    return bloco_sob_pilares(edificio, pavimento_id, list(ids_pilares), arranjo, valores["diametro"], nome=nome,
                             altura=valores["altura"], fator=valores["espacamento"], folga=valores["folga"],
                             criterios=criterios)
