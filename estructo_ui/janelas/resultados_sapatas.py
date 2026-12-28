"""Fatia de sapatas (19/11/2026): resultados do dimensionamento das sapatas (Dimensionamento › Fundações ›
Resultados).

Uma linha por sapata: pilares, dimensões, a maior carga característica, a pressão máxima no solo contra a admissível,
as malhas inferiores e a situação de cada verificação (solo, flexão, cortante, punção). Valores na unidade de
apresentação do projeto (tf no perfil TQS). Embaixo, as verificações do motor do SapataCalc da sapata selecionada.
Só mostra: o cálculo é `estructo.fundacoes.sapatas.processamento` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QListWidget, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo import unidades as un
from estructo.fundacoes.sapatas import processamento as ps


def colunas() -> tuple[str, ...]:
    uf, up = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("pressao")
    c = list(ps.COLUNAS)
    c[3], c[4] = f"Nk máx ({uf})", f"σ máx / σadm ({up})"
    return tuple(c)


def linhas(edificio, proc) -> list[tuple[str, ...]]:
    """As linhas da tabela (sem Qt, para o teste), com a força e a pressão na unidade de apresentação."""
    uf, up = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("pressao")
    saida = []
    for ln in ps.linhas(edificio, proc):
        nk = "" if ln[3] is None else un.formatar_numero(un.de_interna(float(ln[3]), "forca", uf), 2)
        tensao = ln[4]
        if tensao:
            partes = [p.strip() for p in tensao.split("/")]
            conv = [p if p == "—" else un.formatar_numero(un.de_interna(float(p), "pressao", up), 1) for p in partes]
            tensao = " / ".join(conv)
        saida.append((*ln[:3], nk, tensao, *ln[5:]))
    return saida


def verificacoes(proc, sapata_id: str) -> list[str]:
    """As verificações do motor do SapataCalc da sapata (combinação, item, estado), sem o texto de memória."""
    s = proc.sapatas.get(sapata_id)
    r = s.resultado if s is not None else None
    if r is None or r.motor is None:
        return [nas_unidades_da_tela(s.erro)] if s is not None and s.erro else []
    return [nas_unidades_da_tela(f"{c} • {item}: {estado}") for c, item, estado, _a, _d, _f in r.motor["verificacoes"]]


class JanelaResultadosSapatas(QDialog):
    def __init__(self, proc, edificio, parent=None):
        super().__init__(parent)
        self.proc = proc
        self.setObjectName("resultadosSapatas")
        self.setWindowTitle(f"Resultados das sapatas • {edificio.nome}")
        col = QVBoxLayout(self)
        col.addWidget(QLabel(f"<b>{edificio.nome}</b>: ações do pórtico espacial na fundação; sapatas pelo motor do "
                             "SapataCalc (NBR 6118:2023 e NBR 6122:2022). Selecione uma sapata para ver as verificações."))
        dados = linhas(edificio, proc)
        cols = colunas()
        self._ids = [s.sapata_id for s in proc.ordenadas()]
        self.tabela = QTableWidget(len(dados), len(cols))
        self.tabela.setObjectName("tabelaResultadosSapatas")
        self.tabela.setHorizontalHeaderLabels(cols)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if j in (3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        col.addWidget(self.tabela, 1)
        col.addWidget(QLabel("Verificações da sapata selecionada"))
        self.lista = QListWidget()
        self.lista.setObjectName("verificacoesSapata")
        col.addWidget(self.lista, 1)
        col.addWidget(QLabel("Avisos do cálculo"))
        self.avisos = QListWidget()
        for a in proc.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        for s in proc.ordenadas():
            for a in ((s.armadura or {}).get("avisos") or []):
                self.avisos.addItem(nas_unidades_da_tela(f"{s.nome}: {a}"))
        col.addWidget(self.avisos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)
        self.tabela.currentCellChanged.connect(lambda r, *_: self._mostrar(r))
        if dados:
            self.tabela.selectRow(0)
            self._mostrar(0)
        self.resize(1250, 620)

    def _mostrar(self, linha: int) -> None:
        self.lista.clear()
        if 0 <= linha < len(self._ids):
            for t in verificacoes(self.proc, self._ids[linha]):
                self.lista.addItem(t)
