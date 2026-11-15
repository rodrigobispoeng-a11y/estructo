"""Janelas pequenas dos comandos do modelador (thread «Interface e funções», 15/11/2026): seções do pilar por planta e
cota de topo ou base das fundações. Os valores voltam em unidades internas (m)."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel, QTableWidget,
                               QVBoxLayout)

from estructo import unidades as un
from estructo_ui.entrada import CampoNumerico


class JanelaSecoesPorPlanta(QDialog):
    """Tabela das seções do pilar: uma linha por lance (planta), b e h editáveis na unidade de seção."""

    def __init__(self, nome: str, linhas: list[tuple[str, str, float, float]], pai=None) -> None:
        """`linhas`: (id da planta, nome da planta, b, h) em m."""
        super().__init__(pai)
        self.setObjectName("janelaSecoesPorPlanta")
        self.setWindowTitle(f"Seções por planta: {nome}")
        self.ids = [l[0] for l in linhas]
        coluna = QVBoxLayout(self)
        unidade = un.unidade_de_apresentacao("dimensao_secao")
        self.tabela = QTableWidget(len(linhas), 3)
        self.tabela.setHorizontalHeaderLabels(["Planta", f"b ({unidade})", f"h ({unidade})"])
        self.tabela.verticalHeader().setVisible(False)
        self.campos: list[tuple[CampoNumerico, CampoNumerico]] = []
        for k, (_i, planta, b, h) in enumerate(linhas):
            self.tabela.setCellWidget(k, 0, QLabel(planta))
            cb, ch = CampoNumerico("dimensao_secao", b, casas=1), CampoNumerico("dimensao_secao", h, casas=1)
            self.tabela.setCellWidget(k, 1, cb)
            self.tabela.setCellWidget(k, 2, ch)
            self.campos.append((cb, ch))
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(420, 120 + 34 * len(linhas))

    def secoes(self) -> dict[str, tuple[float, float]]:
        return {i: (cb.valor(), ch.valor()) for i, (cb, ch) in zip(self.ids, self.campos)
                if isinstance(cb.valor(), float) and isinstance(ch.valor(), float)}


class JanelaCotaFundacao(QDialog):
    """Fixar cota de topo ou base: a referência e a cota absoluta (m, em relação ao +0,00)."""

    def __init__(self, cota: float = 0.0, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCotaFundacao")
        self.setWindowTitle("Fixar cota de topo ou base")
        forma = QFormLayout(self)
        self.referencia = QComboBox()
        self.referencia.addItem("Topo da fundação", "topo")
        self.referencia.addItem("Base (fundo) da fundação", "base")
        forma.addRow("Cota de", self.referencia)
        self.cota = CampoNumerico("comprimento", cota, unidade="m", casas=3)
        forma.addRow("Cota (em relação ao +0,00)", self.cota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def pedido(self) -> tuple[str, float] | None:
        v = self.cota.valor()
        return (self.referencia.currentData(), v) if isinstance(v, float) else None
