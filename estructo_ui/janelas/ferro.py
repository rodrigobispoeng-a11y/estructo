"""Janela do ferro (P.3d3): as opções com que as ferramentas do ferro criam (bitola, aço, marca, quantidade, ganchos,
espaçamento da faixa, pino) e a edição das propriedades de um ferro já desenhado pelo comando `editar_ferro`."""
from __future__ import annotations

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QSpinBox,
                               QVBoxLayout)

from estructo.desenho.ferros import BITOLAS, texto_bitola

GANCHOS = (("Nenhum", None), ("90°", 90), ("135°", 135), ("180°", 180))
LOCAL_BR = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)


class JanelaFerro(QDialog):
    """`valores` iniciais: bitola, aco, marca (None = automática), quantidade, gancho_inicio, gancho_fim, lado, gancho
    (estribo e grampo), espacamento (m), pino (mm, None = mínimo). Em `edicao`, só os campos que um ferro desenhado
    pode trocar (os ganchos já estão no eixo)."""

    def __init__(self, valores: dict, edicao: bool = False, parent=None, ganchos_no_eixo: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("janelaFerro")
        self.setWindowTitle("Editar ferro" if edicao else "Opções do ferro")
        self.edicao = edicao
        form = QFormLayout()
        self.aco = QComboBox()
        self.aco.setObjectName("acoFerro")
        for a in BITOLAS:
            self.aco.addItem(f"CA-{a[:2]}", a)
        self.aco.setCurrentIndex(max(self.aco.findData(valores.get("aco", "50A")), 0))
        self.bitola = QComboBox()
        self.bitola.setObjectName("bitolaFerro")
        self.aco.currentIndexChanged.connect(lambda _k: self._bitolas(self.bitola.currentData()))
        self._bitolas(valores.get("bitola", 10.0))
        self.marca = QSpinBox()
        self.marca.setObjectName("marcaFerro")
        self.marca.setRange(0 if not edicao else 1, 999)
        if not edicao:
            self.marca.setSpecialValueText("automática")
        self.marca.setValue(valores.get("marca") or 0)
        self.quantidade = QSpinBox()
        self.quantidade.setObjectName("quantidadeFerro")
        self.quantidade.setRange(1, 9999)
        self.quantidade.setValue(valores.get("quantidade", 1))
        self.espacamento = QDoubleSpinBox()
        self.espacamento.setObjectName("espacamentoFerro")
        self.espacamento.setLocale(LOCAL_BR)
        self.espacamento.setRange(1.0, 100.0)
        self.espacamento.setDecimals(1)
        self.espacamento.setSuffix(" cm")
        self.espacamento.setValue(round((valores.get("espacamento") or 0.15) * 100, 1))
        self.pino = QDoubleSpinBox()
        self.pino.setObjectName("pinoFerro")
        self.pino.setLocale(LOCAL_BR)
        self.pino.setRange(0.0, 1000.0)
        self.pino.setDecimals(1)
        self.pino.setSuffix(" mm")
        self.pino.setSpecialValueText("mínimo da norma")
        self.pino.setValue(valores.get("pino") or 0.0)
        form.addRow("Aço", self.aco)
        form.addRow("Bitola", self.bitola)
        form.addRow("Marca (N)", self.marca)
        form.addRow("Quantidade (sem faixa)", self.quantidade)
        form.addRow("Espaçamento da faixa", self.espacamento)
        form.addRow("Pino de dobra", self.pino)
        self.ganchos = {}
        if not edicao:
            for chave, rotulo in (("gancho_inicio", "Gancho no início"), ("gancho_fim", "Gancho no fim"),
                                  ("gancho", "Gancho do estribo e do grampo")):
                c = QComboBox()
                c.setObjectName(f"{chave}Ferro")
                for texto, v in GANCHOS if chave != "gancho" else GANCHOS[1:]:
                    c.addItem(texto, v)
                c.setCurrentIndex(max(c.findData(valores.get(chave, 135 if chave == "gancho" else None)), 0))
                form.addRow(rotulo, c)
                self.ganchos[chave] = c
            self.lado = QComboBox()
            self.lado.setObjectName("ladoFerro")
            self.lado.addItem("À esquerda do sentido", 1)
            self.lado.addItem("À direita do sentido", -1)
            self.lado.setCurrentIndex(max(self.lado.findData(valores.get("lado", 1)), 0))
            form.addRow("Lado dos ganchos", self.lado)
            # a caixa «Traspasse» da faixa do editor do TQS (28/11/2026): o do «Quebrar ferro»; 0 = automático (40φ)
            self.traspasse = QDoubleSpinBox()
            self.traspasse.setObjectName("traspasseFerro")
            self.traspasse.setLocale(LOCAL_BR)
            self.traspasse.setRange(0.0, 500.0)
            self.traspasse.setDecimals(0)
            self.traspasse.setSuffix(" cm")
            self.traspasse.setSpecialValueText("automático (40φ)")
            self.traspasse.setValue(float(valores.get("traspasse_cm") or 0.0))
            form.addRow("Traspasse do Quebrar", self.traspasse)
        if edicao and ganchos_no_eixo:          # os ganchos dependem deles: desenhar de novo para trocar (P.3d3)
            for w in (self.aco, self.bitola, self.pino):
                w.setEnabled(False)
                w.setToolTip("Os ganchos foram desenhados para esta bitola; para trocar, apague e desenhe de novo")
        coluna = QVBoxLayout(self)
        coluna.addLayout(form)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def _bitolas(self, atual) -> None:
        self.bitola.clear()
        for b in BITOLAS[self.aco.currentData()]:
            self.bitola.addItem(f"ø {texto_bitola(b)}", b)
        k = next((i for i in range(self.bitola.count()) if atual is not None
                  and abs(self.bitola.itemData(i) - atual) < 1e-6), -1)
        self.bitola.setCurrentIndex(k if k >= 0 else min(2, self.bitola.count() - 1))

    def valores(self) -> dict:
        v = {"aco": self.aco.currentData(), "bitola": self.bitola.currentData(),
             "marca": self.marca.value() or None, "quantidade": self.quantidade.value(),
             "espacamento": round(self.espacamento.value() / 100.0, 4), "pino": self.pino.value() or None}
        if not self.edicao:
            v.update({k: c.currentData() for k, c in self.ganchos.items()})
            v["lado"] = self.lado.currentData()
            v["traspasse_cm"] = self.traspasse.value() or None
        return v
