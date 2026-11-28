"""Aba «Armadura longitudinal» do editor de blocos, como a do TQS V26 (EAGUBLOCARM; Eng. Rodrigo, 28/11/2026).

Campos na faixa, sem janela: o corte A-A inferior e o superior, cada um com Quantidade, Bitola (lista e seletor ▲▼),
Espaçamento, Raio, As,calc e As,efet. Trocar a bitola recalcula na hora quantidade e espaçamento para As,efet ≥ As,calc
(`fundacoes.blocos.painel_longitudinal`, D-720) e o pedido vai ao modelo (`BlocoEstacas.armadura_editor`): o detalhe
se refaz inteiro, renumerado, como o TQS regera o desenho.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QToolButton,
                               QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import painel_longitudinal as pl
from estructo.fundacoes.blocos.armacao import Parametros


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}"


class _Grupo(QWidget):
    """Um corte (inferior ou superior): os seis campos em duas colunas e o título embaixo, como no TQS."""
    mudou = Signal(object)                      # o `CampoLongitudinal` novo

    def __init__(self, campo: pl.CampoLongitudinal, bitolas, parent=None) -> None:
        super().__init__(parent)
        self.campo, self.bitolas = campo, tuple(sorted(bitolas))
        self.setObjectName(f"grupoLongitudinal_{campo.chave}")
        grade = QGridLayout()
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setHorizontalSpacing(6)
        grade.setVerticalSpacing(2)
        self.quantidade = QSpinBox()
        self.quantidade.setRange(pl.BARRAS_MIN, 200)
        self.quantidade.setObjectName("quantidade")
        self.bitola = QComboBox()
        self.bitola.setObjectName("bitola")
        for b in self.bitolas:
            self.bitola.addItem(f"{b:g}", b)
        self.subir, self.descer = QToolButton(), QToolButton()
        self.subir.setText("▲")
        self.descer.setText("▼")
        self.subir.setObjectName("bitolaAcima")
        self.descer.setObjectName("bitolaAbaixo")
        self.subir.setToolTip("Bitola seguinte: quantidade e espaçamento se refazem para As,efet ≥ As,calc")
        self.descer.setToolTip("Bitola anterior: quantidade e espaçamento se refazem para As,efet ≥ As,calc")
        setas = QVBoxLayout()
        setas.setContentsMargins(0, 0, 0, 0)
        setas.setSpacing(0)
        for s in (self.subir, self.descer):
            s.setFixedSize(18, 11)
            setas.addWidget(s)
        linha_bitola = QHBoxLayout()
        linha_bitola.setContentsMargins(0, 0, 0, 0)
        linha_bitola.setSpacing(2)
        linha_bitola.addWidget(self.bitola, 1)
        linha_bitola.addLayout(setas)
        self.espacamento = QSpinBox()
        self.espacamento.setRange(1, 100)
        self.espacamento.setObjectName("espacamento")
        self.raio, self.as_calc, self.as_efet = QLineEdit(), QLineEdit(), QLineEdit()
        for nome, w in (("raio", self.raio), ("as_calc", self.as_calc), ("as_efet", self.as_efet)):
            w.setReadOnly(True)
            w.setObjectName(nome)
            w.setFixedWidth(70)
        for w in (self.quantidade, self.bitola, self.espacamento):
            w.setFixedWidth(70)
        rotulos = (("Quantidade", self.quantidade), ("Bitola (mm)", linha_bitola), ("Espaç. (cm)", self.espacamento))
        for i, (r, w) in enumerate(rotulos):
            grade.addWidget(QLabel(r), i, 0)
            (grade.addLayout if not isinstance(w, QWidget) else grade.addWidget)(w, i, 1)
        for i, (r, w) in enumerate((("Raio (cm)", self.raio), ("As,calc (cm²)", self.as_calc),
                                    ("As,efet (cm²)", self.as_efet))):
            grade.addWidget(QLabel(r), i, 2)
            grade.addWidget(w, i, 3)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(4, 2, 4, 0)
        coluna.setSpacing(2)
        coluna.addLayout(grade)
        titulo = QLabel(campo.titulo)
        titulo.setObjectName("tituloGrupoRibbon")
        titulo.setEnabled(False)
        titulo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        coluna.addWidget(titulo)
        self.mostrar(campo)
        self.bitola.activated.connect(lambda _i: self._bitola(self.bitola.currentData()))
        self.subir.clicked.connect(lambda: self._bitola(pl.bitola_vizinha(self.bitolas, self.campo.bitola, +1)))
        self.descer.clicked.connect(lambda: self._bitola(pl.bitola_vizinha(self.bitolas, self.campo.bitola, -1)))
        self.quantidade.editingFinished.connect(
            lambda: self._novo(pl.trocar_quantidade(self.campo, self.quantidade.value()))
            if self.quantidade.value() != self.campo.quantidade else None)
        self.espacamento.editingFinished.connect(
            lambda: self._novo(pl.trocar_espacamento(self.campo, self.espacamento.value()))
            if self.espacamento.value() != self.campo.espacamento_cm else None)

    def mostrar(self, c: pl.CampoLongitudinal) -> None:
        self.campo = c
        for w in (self.quantidade, self.bitola, self.espacamento):
            w.blockSignals(True)
        self.quantidade.setValue(c.quantidade)
        i = min(range(len(self.bitolas)), key=lambda k: abs(self.bitolas[k] - c.bitola))
        self.bitola.setCurrentIndex(i)
        self.espacamento.setValue(max(c.espacamento_cm, 1))
        for w in (self.quantidade, self.bitola, self.espacamento):
            w.blockSignals(False)
        self.raio.setText(_br(c.raio_cm, 1))
        self.as_calc.setText(_br(c.as_calc))
        self.as_efet.setText(_br(c.as_efet))
        # As,efet < As,calc: o campo fica em vermelho e a dica diz quanto falta (o engenheiro pode querer assim)
        self.as_efet.setProperty("insuficiente", not c.atende)
        self.as_efet.setStyleSheet("" if c.atende else "color: #d32f2f; font-weight: bold;")
        self.as_efet.setToolTip("" if c.atende else f"As,efet menor que As,calc ({_br(c.as_calc)} cm²)")

    def _bitola(self, phi) -> None:
        if phi is None or abs(float(phi) - self.campo.bitola) < 1e-9:
            return
        self._novo(pl.trocar_bitola(self.campo, float(phi)))

    def _novo(self, c: pl.CampoLongitudinal) -> None:
        self.mostrar(c)
        self.mudou.emit(c)


class PainelLongitudinalBloco(QWidget):
    """A aba inteira: os grupos inferior e superior, lado a lado. `pedido` emite {chave: campos impostos}."""
    pedido = Signal(dict)

    def __init__(self, campos: list[pl.CampoLongitudinal], bitolas=None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("painelLongitudinalBloco")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 4, 4, 2)
        linha.setSpacing(4)
        self.grupos: dict[str, _Grupo] = {}
        for k, c in enumerate(campos):
            if k:
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.VLine)
                sep.setObjectName("separadorGrupoRibbon")
                linha.addWidget(sep)
            g = _Grupo(c, bitolas or Parametros().bitolas, self)
            g.mudou.connect(self._mudou)
            self.grupos[c.chave] = g
            linha.addWidget(g)
        linha.addStretch(1)

    def _mudou(self, _campo) -> None:
        self.pedido.emit({k: g.campo.para_impor() for k, g in self.grupos.items()})
