"""P.12b1: calculadora de sapata isolada (Ferramentas › Calculadora › Sapata, botão `calculadora.sapata`).

À esquerda, a sapata e o pilar (B, L, h1, h0, pilar bx × by centrado, materiais e solo); à direita, a mesma janela de
cálculo da sapata lançada (`sapatas.calculo_modelo.JanelaSapataDoModelo`: esforços por caso, resumo das verificações
e avisos), sobre o edifício provisório de `fundacoes.sapatas.isolada.modelo`. «Aplicar» refaz a sapata e mantém os
esforços já digitados. «Abrir no editor de armaduras» leva a sapata e a malha inferior do último cálculo ao editor da
sapata (P.6i3d5c), sem gravar nada no projeto. A tela não calcula: monta a entrada e converte unidades na borda.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.sapatas import isolada as si
from estructo_ui.sapatas.calculo_modelo import JanelaSapataDoModelo


def _numero(minimo, maximo, valor, casas=2, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


class CalculadoraSapata(QWidget):
    """`gama_c`, `gama_reaterro` (kN/m³) e `coeficientes` como na sapata do modelo (critérios do projeto aberto ou os
    padrões). `esforcos`: {caso: Esforcos em kN} do pilar, para os testes."""

    def __init__(self, gama_c: float = 25.0, gama_reaterro: float = 18.0, coeficientes=None,
                 esforcos: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora — sapata isolada")
        self.resize(1700, 900)
        self.gama_c, self.gama_reaterro, self.coeficientes = gama_c, gama_reaterro, coeficientes
        self.calculo: JanelaSapataDoModelo | None = None
        self.modelo = None
        self._editor = None
        self.u_pressao = un.unidade_de_apresentacao("pressao")
        d = si.DadosSapataIsolada()

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        g_geo = QGroupBox("Sapata e pilar")
        f = QFormLayout(g_geo)
        self.nome = QLineEdit(d.nome)
        self.B = _numero(0.3, 20.0, d.B, 2, "m")
        self.L = _numero(0.3, 20.0, d.L, 2, "m")
        self.h1 = _numero(0.15, 5.0, d.h1, 2, "m")
        self.h0 = _numero(0.10, 5.0, d.h0, 2, "m")
        self.bx = _numero(0.10, 5.0, d.bx, 2, "m")
        self.by = _numero(0.10, 5.0, d.by, 2, "m")
        f.addRow("Nome", self.nome)
        f.addRow("B (ao longo de x)", self.B)
        f.addRow("L (ao longo de y)", self.L)
        f.addRow("h1 (total)", self.h1)
        f.addRow("h0 (borda; = h1 reta)", self.h0)
        f.addRow("Pilar bx", self.bx)
        f.addRow("Pilar by", self.by)
        g_mat = QGroupBox("Materiais")
        f2 = QFormLayout(g_mat)
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.fyk = _numero(250.0, 600.0, d.fyk, 0, "MPa")
        self.cobrimento = _numero(0.02, 0.10, d.cobrimento, 3, "m")
        f2.addRow("fck", self.fck)
        f2.addRow("fyk", self.fyk)
        f2.addRow("Cobrimento", self.cobrimento)
        g_solo = QGroupBox("Solo")
        f3 = QFormLayout(g_solo)
        self.com_sigma = QCheckBox("Verificar a pressão no solo")
        self.sigma = _numero(1.0, 1e5, un.de_interna(200.0, "pressao", self.u_pressao), 2, self.u_pressao)
        self.com_df = QCheckBox("Considerar o reaterro")
        self.df = _numero(0.15, 20.0, 1.50, 2, "m")
        for caixa, campo in ((self.com_sigma, self.sigma), (self.com_df, self.df)):
            campo.setEnabled(False)
            caixa.toggled.connect(campo.setEnabled)
        f3.addRow(self.com_sigma)
        f3.addRow("σadm", self.sigma)
        f3.addRow(self.com_df)
        f3.addRow("Df (terreno ao fundo da base)", self.df)
        nota = QLabel("Sem σadm, a pressão no solo fica sem verificar; sem Df, o reaterro fica desconhecido e a "
                      "pressão também (nunca é tomado como zero). Nada aqui entra no projeto.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.aplicar_bt = QPushButton("Aplicar")
        self.aplicar_bt.clicked.connect(self.aplicar)
        self.editor_bt = QPushButton("Abrir no editor de armaduras")
        self.editor_bt.clicked.connect(self.abrir_editor)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        for w in (g_geo, g_mat, g_solo, nota, self.aplicar_bt, self.editor_bt, self.erro):
            col.addWidget(w)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFixedWidth(340)

        self.lado = QVBoxLayout()
        lay = QHBoxLayout(self)
        lay.addWidget(rolagem)
        lay.addLayout(self.lado, 1)
        self.aplicar(esforcos)

    def dados(self) -> si.DadosSapataIsolada:
        sigma = (un.para_interna(self.sigma.value(), "pressao", self.u_pressao) if self.com_sigma.isChecked()
                 else None)
        return si.DadosSapataIsolada(
            self.nome.text().strip() or "S1", self.B.value(), self.L.value(), self.h1.value(), self.h0.value(),
            self.bx.value(), self.by.value(), self.fck.value(), self.fyk.value(), self.cobrimento.value(), sigma,
            self.df.value() if self.com_df.isChecked() else None)

    def _esforcos_atuais(self) -> dict | None:
        """{(pilar, caso): Esforcos} da janela de cálculo atual, para manter o que foi digitado ao refazer a sapata."""
        if self.calculo is None:
            return None
        try:
            casos = self.calculo.casos()
        except ValueError:
            return None
        return {(pid, c.nome): e for c in casos for pid, e in c.esforcos.items()}

    def aplicar(self, esforcos: dict | None = None) -> bool:
        if esforcos is not None:
            esforcos = {(si.PILAR, caso): e for caso, e in esforcos.items()}
        else:
            esforcos = self._esforcos_atuais()
        try:
            modelo = si.modelo(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return False
        self.erro.setText("")
        self.modelo = modelo
        if self.calculo is not None:
            self.lado.removeWidget(self.calculo)
            self.calculo.hide()
            self.calculo.setParent(None)
            self.calculo.deleteLater()
        ed, pav_id, sapata = modelo
        self.calculo = JanelaSapataDoModelo(ed, pav_id, sapata, self.gama_c, self.gama_reaterro, esforcos,
                                            parent=self, coeficientes=self.coeficientes,
                                            onde_editar="no grupo Solo, à esquerda")
        self.lado.addWidget(self.calculo)
        return True

    @property
    def resultado(self):
        return self.calculo.resultado if self.calculo is not None else None

    def abrir_editor(self):
        """A sapata no editor de armaduras (P.6a), com a malha inferior do último cálculo quando ele existe e é desta
        sapata. Devolve a janela (ou None)."""
        from estructo.aplicacoes import do_modelo as dm
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.janelas.sapata import JanelaSapata, dados_iniciais
        if self.modelo is None and not self.aplicar():
            return None
        ed, pav_id, sapata = self.modelo
        r = self.resultado
        armadura = None
        if r is not None and r.erro is None:
            armadura = {eixo: arr for eixo, (arr, _c) in r.armadura.items() if arr is not None} or None
        try:
            doc = sd.novo(dm.dados_da_sapata(ed, pav_id, sapata, dados_iniciais(), armadura=armadura))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            self.erro.setText(f"⚠ {erro}")
            return None
        janela = JanelaSapata(doc, parent=self)
        estado = "malha inferior do cálculo" if armadura else "armadura de partida, não dimensionada"
        janela.setWindowTitle(f"Sapata {sapata.nome} (calculadora) — {estado}")
        janela.show()
        self._editor = janela
        return janela
