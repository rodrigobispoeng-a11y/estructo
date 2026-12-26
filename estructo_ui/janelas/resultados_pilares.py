"""Fatia de pilares (19/11/2026): resultados do dimensionamento dos pilares (Dimensionamento › Pilares › Resultados).

Uma linha por lance: seção, Nd e os momentos de cálculo máximos das seções verificadas (com o mínimo da 11.3.3.4.3 e
a 2ª ordem local), a armadura escolhida, a taxa, o estribo do lance, o aproveitamento e a situação. Valores na unidade
de apresentação do projeto (tf no perfil TQS). Só mostra: o cálculo é `estructo.pilares.processamento` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QListWidget, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo import unidades as un
from estructo.pilares import processamento as pp


def _f(v: float, casas: int = 2) -> str:
    return un.formatar_numero(v, casas)


def colunas() -> tuple[str, ...]:
    uf, um = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("momento")
    c = list(pp.COLUNAS)
    c[3], c[4], c[5] = f"Nd máx ({uf})", f"Mxd máx ({um})", f"Myd máx ({um})"
    return tuple(c)


def linhas(proc) -> list[tuple[str, ...]]:
    """As linhas da tabela (sem Qt, para o teste), com as forças e os momentos na unidade de apresentação."""
    uf, um = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("momento")
    saida = []
    for ln in pp.linhas(proc):
        nd, mx, my = ln[3:6]
        conv = ("", "", "") if nd is None else (_f(un.de_interna(nd, "forca", uf)), _f(un.de_interna(mx, "momento", um)),
                                                _f(un.de_interna(my, "momento", um)))
        saida.append((*ln[:3], *conv, *ln[6:]))
    return saida


class JanelaResultadosPilares(QDialog):
    def __init__(self, proc, nome_edificio: str, parent=None):
        super().__init__(parent)
        self.setObjectName("resultadosPilares")
        self.setWindowTitle(f"Resultados dos pilares • {nome_edificio}")
        col = QVBoxLayout(self)
        col.addWidget(QLabel(f"<b>{nome_edificio}</b>: esforços do pórtico espacial, dimensionamento pela NBR 6118:2023 "
                             "(1ª ordem, mínimo da 11.3.3.4.3 e 2ª ordem local). Sem estabilidade global nesta fase."))
        dados = linhas(proc)
        cols = colunas()
        self.tabela = QTableWidget(len(dados), len(cols))
        self.tabela.setObjectName("tabelaResultadosPilares")
        self.tabela.setHorizontalHeaderLabels(cols)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if 2 < j < 11 and j not in (6, 9):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        col.addWidget(self.tabela, 1)
        col.addWidget(QLabel("Avisos do cálculo"))
        self.avisos = QListWidget()
        for a in proc.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        for p in proc.ordenados():
            for a in p.avisos:
                self.avisos.addItem(nas_unidades_da_tela(f"{p.nome}: {a}"))
        col.addWidget(self.avisos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)
        self.resize(1250, 480)
