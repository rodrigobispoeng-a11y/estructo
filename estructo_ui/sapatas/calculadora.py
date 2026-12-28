"""P.12b1: calculadora de sapata isolada (Ferramentas › Calculadora › Sapata, botão `calculadora.sapata`).

À esquerda, a sapata e o pilar (B, L, h1, h0, pilar bx × by centrado, materiais e solo); à direita, a mesma janela de
cálculo da sapata lançada (`sapatas.calculo_modelo.JanelaSapataDoModelo`: esforços por caso, resumo das verificações
e avisos), sobre o edifício provisório de `fundacoes.sapatas.isolada.modelo`. «Aplicar» refaz a sapata e mantém os
esforços já digitados. «Abrir no editor de armaduras» leva a sapata e a malha inferior do último cálculo ao editor da
sapata (P.6i3d5c), sem gravar nada no projeto. A tela não calcula: monta a entrada e converte unidades na borda.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSplitter, QVBoxLayout,
    QWidget)

from estructo import unidades as un
from estructo.fundacoes.sapatas import isolada as si
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import ATUALIZADO as _ATUALIZADO
from estructo_ui.ferramenta_isolada import (
    DESATUALIZADO, CabecalhoFerramenta, FaixaInfo, SecaoRecolhivel, aplicar_estilo, botao_principal, cartao)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiSapata
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.sapatas.calculo_modelo import JanelaSapataDoModelo
from estructo_ui.ferramenta_isolada import campo_numero as _numero


class CalculadoraSapata(QWidget):
    """`gama_c`, `gama_reaterro` (kN/m³) e `coeficientes` como na sapata do modelo (critérios do projeto aberto ou os
    padrões). `esforcos`: {caso: Esforcos em kN} do pilar, para os testes."""

    def __init__(self, gama_c: float = 25.0, gama_reaterro: float = 18.0, coeficientes=None,
                 esforcos: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de sapata")
        self.resize(1600, 950)
        self.gama_c, self.gama_reaterro, self.coeficientes = gama_c, gama_reaterro, coeficientes
        self.calculo: JanelaSapataDoModelo | None = None
        self.modelo = None
        self._editor = None
        self.u_pressao = un.unidade_de_apresentacao("pressao")
        d = si.DadosSapataIsolada()

        # P.12d4: padrão visual das ferramentas isoladas (cabeçalho com Calcular, lateral em seções, resultado à direita)
        self.nome = QLineEdit(d.nome)
        self.B = _numero(0.3, 20.0, d.B, 2, "m")
        self.L = _numero(0.3, 20.0, d.L, 2, "m")
        self.h1 = _numero(0.15, 5.0, d.h1, 2, "m")
        self.h0 = _numero(0.10, 5.0, d.h0, 2, "m")
        self.bx = _numero(0.10, 5.0, d.bx, 2, "m")
        self.by = _numero(0.10, 5.0, d.by, 2, "m")
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.fyk = _numero(250.0, 600.0, d.fyk, 0, "MPa")
        self.cobrimento = _numero(0.02, 0.10, d.cobrimento, 3, "m")
        self.com_sigma = QCheckBox("Verificar a pressão no solo")
        self.sigma = _numero(1.0, 1e5, un.de_interna(200.0, "pressao", self.u_pressao), 2, self.u_pressao)
        self.com_df = QCheckBox("Considerar o reaterro")
        self.df = _numero(0.15, 20.0, 1.50, 2, "m")
        for caixa, campo in ((self.com_sigma, self.sigma), (self.com_df, self.df)):
            campo.setEnabled(False)
            caixa.toggled.connect(campo.setEnabled)

        def secao(titulo, simbolo, linhas, aberta=True):
            sec = SecaoRecolhivel(titulo, aberta, simbolo=simbolo)
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                if rot is None:
                    f.addRow(w)
                else:
                    f.addRow(rot, w)
            sec.layout_conteudo.addLayout(f)
            return sec

        self.secoes = {
            "Sapata e pilar": secao("Sapata e pilar", "⬡", (
                ("Nome", self.nome), ("B (ao longo de x)", self.B), ("L (ao longo de y)", self.L),
                ("h1 (total)", self.h1), ("h0 (borda; = h1 reta)", self.h0), ("Pilar bx", self.bx),
                ("Pilar by", self.by))),
            "Materiais": secao("Materiais", "▦", (("fck", self.fck), ("fyk", self.fyk),
                                                 ("Cobrimento", self.cobrimento))),
            "Solo": secao("Solo", "≋", ((None, self.com_sigma), ("σadm", self.sigma), (None, self.com_df),
                                        ("Df (terreno ao fundo da base)", self.df)))}
        nota = QLabel("Sem σadm, a pressão no solo fica sem verificar; sem Df, o reaterro fica desconhecido e a "
                      "pressão também (nunca é tomado como zero). Nada aqui entra no projeto.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes["Solo"].layout_conteudo.addWidget(nota)
        self.aplicar_bt = QPushButton("Aplicar")          # refaz só a sapata (o Calcular do cabeçalho aplica e calcula)
        self.aplicar_bt.clicked.connect(self.aplicar)
        self.aplicar_bt.hide()
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.editor_bt = QPushButton("Abrir no editor de armaduras")
        self.editor_bt.setToolTip("Leva a sapata e a malha inferior calculada ao editor de desenho e detalhamento")
        self.editor_bt.clicked.connect(self.abrir_editor)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        # AB.3 (06/12/2026): planta e corte da sapata no alto, vivos com os campos
        self.croqui = CroquiSapata()
        col.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.sapata(self.croqui), "Planta e corte"), "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        self._lugar_esforcos = QVBoxLayout()
        self._lugar_esforcos.setContentsMargins(0, 0, 0, 0)
        col.addLayout(self._lugar_esforcos)
        col.addWidget(self.erro)
        col.addWidget(self.aplicar_bt)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(420)

        direita = QWidget()
        self.lado = QVBoxLayout(direita)
        self.lado.setContentsMargins(0, 0, 0, 0)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([560, 1040])
        self.divisor.setHandleWidth(10)

        cabecalho = CabecalhoFerramenta("Calculadora de sapata")
        cabecalho.adicionar_acao(self.editor_bt)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(
            self, "Calculadora de sapata", documentos=self.documentos_do_detalhe,
            em_dia=lambda: self.calculo is not None and self.calculo.faixa_estado.estado == _ATUALIZADO,
            situacao=lambda: self.calculo.faixa_estado.texto.text() if self.calculo is not None else "",
            nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        unidades = " · ".join(un.unidade_de_apresentacao(g) for g in ("forca", "momento", "pressao"))
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · a armadura inferior sai do cálculo",
                               unidades))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in (self.B, self.L, self.h1, self.h0, self.bx, self.by, self.fck, self.fyk, self.cobrimento, self.sigma,
                  self.df):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.com_sigma, self.com_df):
            w.toggled.connect(self._entrada_mudou)
        self.nome.textEdited.connect(self._entrada_mudou)
        self.aplicar(esforcos)
        self._atualizar_croqui()
        aplicar_estilo(self)

    def _atualizar_croqui(self) -> None:
        sapata = self.modelo[2] if self.modelo is not None else None
        self.croqui.definir(self.dados(), float(getattr(sapata, "folga", 0.0) or 0.0))

    def _entrada_mudou(self, *_args) -> None:
        self._atualizar_croqui()
        if self.calculo is not None:
            self.calculo.marcar_desatualizado()

    def calcular(self) -> bool:
        """Calcular do cabeçalho: refaz a sapata com os dados da lateral (mantendo os esforços) e calcula."""
        if not self.aplicar():
            return False
        return self.calculo.resultado is not None or self.calculo.calcular()     # refeita com esforços, já calculou

    def dados(self) -> si.DadosSapataIsolada:
        sigma = (un.para_interna(self.sigma.value(), "pressao", self.u_pressao) if self.com_sigma.isChecked()
                 else None)
        return si.DadosSapataIsolada(
            self.nome.text().strip() or "S1", self.B.value(), self.L.value(), self.h1.value(), self.h0.value(),
            self.bx.value(), self.by.value(), self.fck.value(), self.fyk.value(), self.cobrimento.value(), sigma,
            self.df.value() if self.com_df.isChecked() else None)

    def _esforcos_atuais(self) -> dict | None:
        """{(pilar, caso): Esforcos} da janela de cálculo atual, para manter o que foi digitado ao refazer a sapata.
        ValueError com a célula ilegível: refazer sem ela apagaria a tabela inteira."""
        if self.calculo is None:
            return None
        return {(pid, c.nome): e for c in self.calculo.casos() for pid, e in c.esforcos.items()}

    def aplicar(self, esforcos: dict | None = None) -> bool:
        try:
            if esforcos is not None:
                esforcos = {(si.PILAR, caso): e for caso, e in esforcos.items()}
            else:
                esforcos = self._esforcos_atuais()
            modelo = si.modelo(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return False
        self.erro.setText("")
        self.modelo = modelo
        if self.calculo is not None:
            antigo = self.calculo
            for w in (antigo.secao_esforcos, antigo.painel_resultado, antigo):
                w.hide()
                w.setParent(None)
                w.deleteLater()
        ed, pav_id, sapata = modelo
        self.calculo = JanelaSapataDoModelo(ed, pav_id, sapata, self.gama_c, self.gama_reaterro, esforcos,
                                            parent=self, coeficientes=self.coeficientes,
                                            onde_editar="no grupo Solo, à esquerda", embutida=True)
        self.calculo.hide()
        self._lugar_esforcos.addWidget(self.calculo.secao_esforcos)
        self._lugar_esforcos.addWidget(self.calculo.erro)
        self.lado.addWidget(self.calculo.painel_resultado)
        return True

    @property
    def resultado(self):
        return self.calculo.resultado if self.calculo is not None else None

    def documentos_do_detalhe(self) -> list:
        """P.12d6: o detalhe da sapata com a armadura do último cálculo (o mesmo documento que o editor abre)."""
        from estructo.aplicacoes import do_modelo as dm
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.exportar_calculadora import ErroExportacao
        from estructo_ui.janelas.sapata import dados_iniciais
        r = self.resultado
        if self.modelo is None or r is None or r.erro is not None:
            raise ErroExportacao("Sem resultado: clique em Calcular (F5).")
        ed, pav_id, sapata = self.modelo
        armadura = (r.motor["envoltoria"] if r.motor is not None else
                    {eixo: arr for eixo, (arr, _c) in r.armadura.items() if arr is not None} or None)
        try:
            return [sd.novo(dm.dados_da_sapata(ed, pav_id, sapata, dados_iniciais(), armadura=armadura))]
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            raise ErroExportacao(f"O detalhe da sapata não sai: {erro}") from erro

    def abrir_editor(self):
        """A sapata no editor de armaduras (P.6a), com a malha inferior do último cálculo quando ele existe e é desta
        sapata. Devolve a janela (ou None)."""
        from estructo.aplicacoes import do_modelo as dm
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.janelas.sapata import JanelaSapata, dados_iniciais
        if self.modelo is None and not self.aplicar():
            return None
        if self.calculo.faixa_estado.estado == DESATUALIZADO:
            self.erro.setText("⚠ As entradas mudaram depois do cálculo: clique em Calcular (F5) antes de abrir no editor.")
            return None
        ed, pav_id, sapata = self.modelo
        r = self.resultado
        armadura = None
        if r is not None and r.erro is None:
            armadura = (r.motor["envoltoria"] if r.motor is not None else      # Q.9g4: associada
                        {eixo: arr for eixo, (arr, _c) in r.armadura.items() if arr is not None} or None)
        try:
            doc = sd.novo(dm.dados_da_sapata(ed, pav_id, sapata, dados_iniciais(), armadura=armadura))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            self.erro.setText(f"⚠ {erro}")
            return None
        janela = JanelaSapata(doc, parent=self)
        estado = ("armaduras do SapataCalc" if armadura and "malhas" in armadura else
                  "malha inferior do cálculo" if armadura else "armadura de partida, não dimensionada")
        janela.setWindowTitle(f"Sapata {sapata.nome} (calculadora) — {estado}")
        janela.definir_origem_armadura(
            "Malha inferior calculada na calculadora de sapata — editar aqui muda só o desenho." if armadura
            else "Armadura de partida, não dimensionada — calcule na calculadora de sapata.")
        janela.show()
        self._editor = janela
        return janela
