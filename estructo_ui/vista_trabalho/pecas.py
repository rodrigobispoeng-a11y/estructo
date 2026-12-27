"""Painel das chapas e dos parafusos na vista de trabalho (MET.25): os valores da próxima peça. Não toca no modelo."""
from __future__ import annotations

import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget

from estructo.aco.fabricacao import CHAPAS_COMERCIAIS, PARAFUSOS
from estructo.aplicacoes import lancar_pecas as lp
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.vista_trabalho import quadro as qd

ACOS = ("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588")
CLASSES = ("ASTM A325", "ASTM A490", "ASTM A307")
COMO = {qd.CHAPA: "Marque dois cantos opostos, ou o primeiro e @largura;altura em metros. Captura cantos e faces das peças.",
        qd.CONTORNO: "Marque os vértices. Clique de novo no primeiro, ou Enter, fecha a chapa.",
        qd.PARAFUSOS: "Marque o centro do grupo. Os parafusos atravessam as peças que estiverem ali."}
TITULOS = {qd.CHAPA: "Chapa", qd.CONTORNO: "Chapa por contorno", qd.PARAFUSOS: "Parafusos"}
AJUDA_ONDE = "Onde a peça fica: no plano da vista ou na face da peça de aço que está ali, do lado de quem olha ou do lado de trás"


def espessuras() -> list[tuple[str, float]]:
    return [(f"{formatar_numero(t, 2 if round(t, 1) != t else 1 if t % 1 else 0)} mm", t) for t in CHAPAS_COMERCIAIS]


class PainelPecas(QFrame):
    mudou = Signal()
    fechar = Signal()

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMinimumWidth(300)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo, self.como = QLabel(), QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        topo.addWidget(fechar)
        chapa, parafusos = lp.ValoresDaChapa(), lp.ValoresDosParafusos()

        def onde() -> CampoEscolha:
            return CampoEscolha([(o, o) for o in lp.ONDE], lp.NO_PLANO)
        self.chapa = {"espessura": CampoEscolha(espessuras(), chapa.espessura), "aco": CampoEscolha([(a, a) for a in ACOS], chapa.aco),
                      "onde": onde(), "soldar": QCheckBox("Soldar na peça em que encosta", checked=True)}
        self.parafusos = {"diametro": CampoEscolha([(d, d) for d in PARAFUSOS], parafusos.diametro),
                          "classe": CampoEscolha([(c, c) for c in CLASSES], parafusos.classe),
                          "arranjo": CampoEscolha([(a, a) for a in lp.ARRANJOS], parafusos.arranjo), "linhas": QSpinBox(minimum=1, maximum=20, value=parafusos.linhas), "colunas": QSpinBox(minimum=1, maximum=20, value=parafusos.colunas),
                          "passo_v": CampoNumerico("comprimento", parafusos.passo_v, unidade="mm", minimo=0.02, maximo=1.0, casas=0),
                          "passo_h": CampoNumerico("comprimento", parafusos.passo_h, unidade="mm", minimo=0.02, maximo=1.0, casas=0),
                          "quantidade": QSpinBox(minimum=2, maximum=60, value=parafusos.quantidade),
                          "circulo": CampoNumerico("comprimento", parafusos.circulo, unidade="mm", minimo=0.02, maximo=5.0, casas=0),
                          "inicio": CampoNumerico("angulo", math.radians(parafusos.inicio), casas=1), "onde": onde()}
        self.parafusos["circulo"].setToolTip("Diâmetro do círculo que passa pelo centro dos parafusos")
        self.parafusos["inicio"].setToolTip("Do primeiro parafuso, a partir da horizontal da vista")
        self.formas = {}
        for chave, campos, textos in (("chapa", self.chapa, ("Espessura", "Aço", "Posição", "")),
                                      ("parafusos", self.parafusos, ("Diâmetro", "Classe", "Arranjo", "Linhas", "Colunas", "Entre linhas", "Entre colunas", "Quantidade",
                                                                       "Círculo", "Ângulo do primeiro", "Posição"))):
            caixa = QWidget()
            forma = QFormLayout(caixa)
            forma.setContentsMargins(0, 6, 0, 0)
            for texto, campo in zip(textos, campos.values()):
                forma.addRow(texto, campo) if texto else forma.addRow(campo)
                for sinal in ("escolhaAlterada", "valorAlterado", "valueChanged", "toggled"):
                    if hasattr(campo, sinal):
                        getattr(campo, sinal).connect(lambda *_: self.mudou.emit())
                        break
            campos["onde"].setToolTip(AJUDA_ONDE)
            self.formas[chave] = caixa
        self.parafusos["arranjo"].escolhaAlterada.connect(lambda *_: self._mostrar_arranjo())
        self._mostrar_arranjo()
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        for caixa in self.formas.values():
            coluna.addWidget(caixa)
        coluna.addStretch(1)

    def _mostrar_arranjo(self) -> None:
        circular = self.parafusos["arranjo"].valor() == lp.CIRCULAR
        for chave in ("linhas", "colunas", "passo_v", "passo_h", "quantidade", "circulo", "inicio"):
            self.formas["parafusos"].layout().setRowVisible(self.parafusos[chave], circular == (chave in ("quantidade", "circulo", "inicio")))

    def abrir(self, ferramenta: str) -> None:
        self.titulo.setText(TITULOS[ferramenta])
        self.como.setText(COMO[ferramenta])
        self.formas["chapa"].setVisible(ferramenta != qd.PARAFUSOS)
        self.formas["parafusos"].setVisible(ferramenta == qd.PARAFUSOS)

    def da_chapa(self) -> lp.ValoresDaChapa:
        return lp.ValoresDaChapa(self.chapa["espessura"].valor(), self.chapa["aco"].valor(), self.chapa["onde"].valor(), self.chapa["soldar"].isChecked())

    def dos_parafusos(self) -> lp.ValoresDosParafusos:
        p = self.parafusos
        return lp.ValoresDosParafusos(p["diametro"].valor(), p["classe"].valor(), p["linhas"].value(), p["colunas"].value(),
                                      p["passo_v"].valor(), p["passo_h"].valor(), p["onde"].valor(), p["arranjo"].valor(), p["quantidade"].value(),
                                      p["circulo"].valor(), math.degrees(p["inicio"].valor()))

    def valido(self) -> bool:
        return all(self.parafusos[c].valido() for c in (("circulo", "inicio") if self.parafusos["arranjo"].valor() == lp.CIRCULAR else ("passo_v", "passo_h")))
