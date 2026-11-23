"""Janela «Dados de armadura de flexão» do ferro de laje (pedido do Eng. Rodrigo, 22/11/2026, a do TQS): dobras de cada
ponta (a 1ª e a dupla), trecho reto, quantidade × grupos, bitola, espaçamento, ferro em nervura, dobra de suspensão,
cotas da faixa e da ponta, comprimento variável, fator de alternância e texto adicional. O domínio é
`estructo.lajes.ferro_laje`; o resultado vai pelo comando `editar_ferro` (um desfazer)."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from estructo.lajes import ferro_laje as fl

BITOLAS = (4.2, 5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0)


def _cm(valor: float, nome: str) -> QDoubleSpinBox:
    c = QDoubleSpinBox()
    c.setObjectName(nome)
    c.setDecimals(1)
    c.setRange(0.0, 5000.0)
    c.setSuffix(" cm")
    c.setValue(valor)
    c.setKeyboardTracking(False)
    return c


class DialogoFerroLaje(QDialog):
    def __init__(self, dados: fl.DadosFerroLaje, faixa=None, marca: int = 0, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("dadosArmaduraFlexao")
        self.setWindowTitle(f"Dados de armadura de flexão{f' — N{marca}' if marca else ''}")
        self.faixa = faixa
        self._base = dados
        d = dados
        col = QVBoxLayout(self)
        forma = QGridLayout()
        self.dobra2_e, self.dobra2_d = _cm(d.dobra2_e_cm, "dobra2Esquerda"), _cm(d.dobra2_d_cm, "dobra2Direita")
        self.dobra_e, self.dobra_d = _cm(d.dobra_e_cm, "dobraEsquerda"), _cm(d.dobra_d_cm, "dobraDireita")
        self.reto = _cm(d.reto_cm, "trechoReto")
        self.reto.setMinimum(1.0)
        forma.addWidget(self.dobra2_e, 0, 1)
        forma.addWidget(self.dobra2_d, 0, 3)
        forma.addWidget(self.dobra_e, 1, 0)
        barra = QWidget()
        lb = QHBoxLayout(barra)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(QLabel("Reto"))
        lb.addWidget(self.reto)
        barra.setStyleSheet("background:#BDBDBD; border-left:3px solid #1E3FD8; border-right:3px solid #1E3FD8;")
        forma.addWidget(barra, 1, 1, 1, 3)
        forma.addWidget(self.dobra_d, 1, 4)
        col.addLayout(forma)

        linha = QHBoxLayout()
        self.quantidade = QSpinBox()
        self.quantidade.setObjectName("quantidadeFerro")
        self.quantidade.setRange(1, 9999)
        self.quantidade.setValue(int(d.quantidade))
        self.grupos = QSpinBox()
        self.grupos.setObjectName("gruposFerro")
        self.grupos.setRange(1, 99)
        self.grupos.setValue(int(d.grupos))
        self.bitola = QComboBox()
        self.bitola.setObjectName("bitolaFerro")
        for b in sorted(set(BITOLAS) | {float(d.bitola)}):
            self.bitola.addItem(f"{b:g}", b)
        self.bitola.setCurrentIndex(self.bitola.findData(float(d.bitola)))
        self.espacamento = QDoubleSpinBox()
        self.espacamento.setObjectName("espacamentoFerro")
        self.espacamento.setDecimals(1)
        self.espacamento.setRange(0.0 if faixa is None else 1.0, 200.0)
        self.espacamento.setSuffix(" cm")
        self.espacamento.setValue(d.espacamento_cm)
        self.espacamento.setEnabled(faixa is not None)
        for w in (self.quantidade, QLabel("X"), self.grupos, QLabel("Bitola"), self.bitola, QLabel("mm"),
                  QLabel("C/"), self.espacamento):
            linha.addWidget(w)
        linha.addStretch(1)
        col.addLayout(linha)

        meio = QGridLayout()
        self.opcoes = {}
        for k, (chave, rotulo, valor) in enumerate((
                ("nervura", "Ferro em nervura", d.nervura), ("dobra_suspensao", "Dobra de suspensão", d.dobra_suspensao),
                ("cotar_faixa", "Cotar faixa de distribuição", d.cotar_faixa),
                ("cotar_ponta", "Cotar ponta do ferro", d.cotar_ponta),
                ("comprimento_variavel", "Comprimento variável", d.comprimento_variavel))):
            nao, sim = QRadioButton("Não"), QRadioButton("Sim")
            sim.setObjectName(f"{chave}Sim")
            grupo = QButtonGroup(self)
            grupo.addButton(nao)
            grupo.addButton(sim)
            (sim if valor else nao).setChecked(True)
            meio.addWidget(QLabel(rotulo), k, 0)
            meio.addWidget(nao, k, 1)
            meio.addWidget(sim, k, 2)
            self.opcoes[chave] = sim
        self.total = QLineEdit()
        self.total.setObjectName("comprimentoTotal")
        self.total.setReadOnly(True)
        self.alternancia = QDoubleSpinBox()
        self.alternancia.setObjectName("fatorAlternancia")
        self.alternancia.setDecimals(2)
        self.alternancia.setRange(0.0, 1.0)
        self.alternancia.setValue(d.alternancia)
        self.texto = QLineEdit(d.texto_adicional)
        self.texto.setObjectName("textoAdicional")
        for k, (rot, w) in enumerate((("Comprimento total", self.total), ("Fator de alternância", self.alternancia),
                                      ("Texto adicional", self.texto))):
            meio.addWidget(QLabel(rot), k, 3)
            meio.addWidget(w, k, 4)
        col.addLayout(meio)

        baixo = QHBoxLayout()
        self.descricao = QPlainTextEdit()
        self.descricao.setObjectName("descricaoFerro")
        self.descricao.setReadOnly(True)
        self.descricao.setMaximumHeight(70)
        baixo.addWidget(self.descricao, 1)
        botoes = QGridLayout()
        self.recalc_qtd = QPushButton("Recalcular quantidade")
        self.recalc_qtd.setObjectName("recalcularQuantidade")
        self.recalc_s = QPushButton("Recalcular espaçamento")
        self.recalc_s.setObjectName("recalcularEspacamento")
        for b in (self.recalc_qtd, self.recalc_s):
            b.setEnabled(faixa is not None)
        self.recalc_qtd.clicked.connect(self.recalcular_quantidade)
        self.recalc_s.clicked.connect(self.recalcular_espacamento)
        ok, cancelar = QPushButton("OK"), QPushButton("Cancelar")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        cancelar.clicked.connect(self.reject)
        botoes.addWidget(self.recalc_qtd, 0, 0, 1, 2)
        botoes.addWidget(self.recalc_s, 1, 0, 1, 2)
        botoes.addWidget(ok, 2, 0)
        botoes.addWidget(cancelar, 2, 1)
        baixo.addLayout(botoes)
        col.addLayout(baixo)
        self.aviso = QLabel("")
        self.aviso.setObjectName("textoSecundario")
        col.addWidget(self.aviso)
        for c in (self.dobra_e, self.dobra_d, self.dobra2_e, self.dobra2_d, self.reto):
            c.valueChanged.connect(self._atualizar)
        self._atualizar()

    def valores(self) -> fl.DadosFerroLaje:
        return replace(self._base, reto_cm=self.reto.value(), dobra_e_cm=self.dobra_e.value(),
                       dobra_d_cm=self.dobra_d.value(), dobra2_e_cm=self.dobra2_e.value(),
                       dobra2_d_cm=self.dobra2_d.value(), quantidade=self.quantidade.value(),
                       grupos=self.grupos.value(), bitola=float(self.bitola.currentData()),
                       espacamento_cm=self.espacamento.value(),
                       **{k: b.isChecked() for k, b in self.opcoes.items()},
                       alternancia=self.alternancia.value(), texto_adicional=self.texto.text())

    def _atualizar(self) -> None:
        v = self.valores()
        self.total.setText(f"{v.comprimento_total_cm:.1f}".replace(".", ",") + " cm")
        self.descricao.setPlainText(v.descricao())

    def recalcular_quantidade(self) -> None:
        if self.faixa is not None:
            self.quantidade.setValue(fl.quantidade_na_faixa(self.faixa, self.espacamento.value() / 100))

    def recalcular_espacamento(self) -> None:
        if self.faixa is not None:
            self.espacamento.setValue(fl.espacamento_na_faixa(self.faixa, self.quantidade.value()) * 100)
