"""Fatia 1 (17/11/2026): resultados do dimensionamento das vigas do pavimento (Dimensionamento › Vigas › Resultados).

Uma linha por seção de cálculo de cada viga (V.5): Md, As calculada e adotada, VSd e os estribos, e a flecha de cada
vão pela grelha (D-287) com o limite. Valores na unidade de apresentação do projeto. Só mostra: o cálculo é
`estructo.vigas.processamento` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QListWidget, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo import unidades as un

COLUNAS = ("Viga", "Seção", "Md", "As calc. (cm²)", "As adot. (cm²)", "VSd", "Estribos", "Flecha / limite (cm)",
           "Situação")


def _f(v: float, casas: int = 2) -> str:
    return un.formatar_numero(v, casas)


def linhas(proc, nomes_pav: dict | None = None) -> list[tuple[str, ...]]:
    """As linhas da tabela (sem Qt, para o teste)."""
    um, uf = un.unidade_de_apresentacao("momento"), un.unidade_de_apresentacao("forca")
    saida = []
    for vp in sorted(proc.vigas.values(), key=lambda v: v.nome):
        if not vp.ok:
            saida.append((vp.nome, "—", "", "", "", "", "", "", f"Não dimensionada: {vp.erro}"))
            continue
        r = vp.dimensionamento
        fl = {f.indice: f for f in vp.flechas}
        for sf in sorted(r.flexao, key=lambda s: s.s):
            rf = sf.resultado
            tr = next((t for t in r.cortante if sf.rotulo == f"Vão {t.vao}"), None)
            vsd = f"{_f(un.de_interna(tr.vsd, 'forca', uf))} {uf}" if tr else ""
            est = tr.estribos.texto() if tr else ""
            flecha = ""
            if tr and tr.vao in fl:
                f = fl[tr.vao]
                flecha = f"{_f(f.a_verif * 100)} / {_f(f.lim * 100)}"
            ok = rf.ok and (tr is None or tr.cortante.ok) and (not flecha or fl[tr.vao].ok)
            saida.append((vp.nome, sf.rotulo, f"{_f(un.de_interna(sf.md, 'momento', um))} {um}", _f(rf.as_calc),
                          _f(rf.as_adotada), vsd, est, flecha, "OK" if ok else "Verificar"))
    return saida


class JanelaResultadosVigas(QDialog):
    def __init__(self, proc, nome_pavimento: str, parent=None):
        super().__init__(parent)
        self.setObjectName("resultadosVigas")
        self.setWindowTitle(f"Resultados das vigas • {nome_pavimento}")
        col = QVBoxLayout(self)
        col.addWidget(QLabel(f"<b>{nome_pavimento}</b>: esforços da grelha do pavimento, dimensionamento pela "
                             "NBR 6118:2023 (motor do VigaCalc/FNSvigas). Sem 2ª ordem e sem estabilidade global."))
        dados = linhas(proc)
        self.tabela = QTableWidget(len(dados), len(COLUNAS))
        self.tabela.setObjectName("tabelaResultadosVigas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if 1 < j < 8:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        col.addWidget(self.tabela, 1)
        col.addWidget(QLabel("Avisos do cálculo"))
        self.avisos = QListWidget()
        for vp in proc.vigas.values():
            for a in vp.avisos:
                self.avisos.addItem(f"{vp.nome}: {a}")
        col.addWidget(self.avisos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)
        self.resize(1200, 520)
