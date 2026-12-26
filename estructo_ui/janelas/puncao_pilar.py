"""P.6d3: janela «Punção no pilar», aberta pelo clique no pilar no editor de armaduras de lajes (D-159, opção A: a punção
é um módulo do editor de lajes). Só mostra o resultado do motor do CalcPunc (`puncao.do_modelo`): o cálculo e o texto
das linhas estão no domínio (`do_modelo.resumo`); aqui só a conversão da força para a unidade da tela."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel, QVBoxLayout

from estructo import unidades as un
from estructo.puncao import do_modelo as dm


def _forca():
    u = un.unidade_de_apresentacao("forca")
    return (lambda v: un.de_interna(v, "forca", u)), u


class DialogoPuncaoPilar(QDialog):
    def __init__(self, pp: dm.PuncaoPilar, parent=None):
        super().__init__(parent)
        self.setObjectName("puncaoPilar")
        self.setWindowTitle(f"Punção no pilar {pp.nome}")
        self.puncao = pp
        conv, u = _forca()
        self.linhas = dm.resumo(pp, conv, u)
        lay = QVBoxLayout(self)
        g = QGroupBox("Verificação (NBR 6118:2023, 19.5; motor do CalcPunc)")
        f = QFormLayout(g)
        for rotulo, valor in self.linhas:
            lb = QLabel(valor)
            lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if rotulo == "Situação":
                lb.setProperty("situacao", "ok" if pp.ok else "erro")
            f.addRow(rotulo, lb)
        lay.addWidget(g)
        if pp.avisos or pp.erros:
            a = QGroupBox("Avisos")
            al = QVBoxLayout(a)
            for t in [*pp.erros, *pp.avisos]:
                lb = QLabel(t)
                lb.setWordWrap(True)
                al.addWidget(lb)
            lay.addWidget(a)
        bt = QDialogButtonBox()
        bt.addButton("Fechar", QDialogButtonBox.ButtonRole.RejectRole)
        bt.rejected.connect(self.reject)
        lay.addWidget(bt)
        self.resize(560, self.sizeHint().height())
