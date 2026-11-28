"""P.12b3: calculadora de muro de arrimo isolado (Ferramentas › Calculadora › Muro de arrimo, botão `calculadora.muro`).

À esquerda, a seção em L, os materiais, o aterro e o solo de fundação (`fundacoes.muros.calculadora.DadosMuroIsolado`);
à direita, a mesma janela de cálculo do muro lançado (`janelas.calculo_muro.JanelaCalculoMuro`: arranjo, tabela das
verificações por etapa, hipóteses e avisos MUR), sobre o edifício provisório da calculadora. «Abrir no editor de
armaduras» leva o arranjo calculado ao editor do muro (P.6c5), sem gravar nada no projeto. A tela não calcula: monta a
entrada e converte unidades na borda (pressões na unidade do projeto; ângulos em graus na tela, rad no domínio).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSplitter,
    QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.muros import calculadora as cm
from estructo.fundacoes.muros import estabilidade as es
from estructo.modelo.empuxo import METODOS_EMPUXO
from estructo.modelo.muros import TIPOLOGIAS_MURO
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, SecaoRecolhivel, aplicar_estilo,
    botao_principal)
from estructo_ui.janelas.calculo_muro import JanelaCalculoMuro

NOTA = ("Os dados do cálculo são os da lateral, à esquerda. Mude-os lá e clique em Calcular (F5). O tooltip de cada "
        "linha traz a memória do motor (kN, m, kPa) e a fonte. Nada aqui entra no projeto.")


def _numero(minimo, maximo, valor, casas=2, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))     # vírgula decimal, como na família
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


def _opcional(caixa: QCheckBox, campo: QWidget, marcado: bool) -> None:
    caixa.setChecked(marcado)
    campo.setEnabled(marcado)
    caixa.toggled.connect(campo.setEnabled)


class CalculadoraMuro(QWidget):
    """`criterios`: os critérios do projeto aberto (FS mínimos, e/B, γsat, CAA…) ou () para os padrões."""

    def __init__(self, criterios=(), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de muro de arrimo")
        self.resize(1600, 950)
        self.criterios = list(criterios)
        self.calculo: JanelaCalculoMuro | None = None
        self.modelo = None
        self._editor = None
        self.u_pressao = un.unidade_de_apresentacao("pressao")
        self.u_peso = un.unidade_de_apresentacao("peso_especifico")
        d = cm.DadosMuroIsolado(tensao_admissivel=200.0)

        def pressao(valor, maximo=1e5):
            return _numero(0.0, maximo, un.de_interna(valor, "pressao", self.u_pressao), 3, self.u_pressao)

        def peso(valor):
            return _numero(0.1, 40.0, un.de_interna(valor, "peso_especifico", self.u_peso), 4, self.u_peso)

        self.nome = QLineEdit(d.nome)
        self.tipologia = QComboBox()
        self.tipologia.addItems(TIPOLOGIAS_MURO)
        self.tipologia.setToolTip("L-INT: talão sob o aterro; L-EXT: muro na divisa, sem talão do lado do aterro")
        self.H = _numero(0.5, 15.0, d.altura, 2, "m")
        self.t_topo = _numero(0.10, 2.0, d.espessura_topo, 3, "m")
        self.t_base = _numero(0.10, 2.0, d.espessura_base, 3, "m")
        self.h = _numero(0.15, 3.0, d.altura_base, 3, "m")
        self.B = _numero(0.3, 15.0, d.largura_base, 2, "m")
        self.a = _numero(0.0, 15.0, d.ponta, 2, "m")
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.com_cobrimento = QCheckBox("Cobrimento próprio (senão, o da CAA)")
        self.cobrimento = _numero(0.02, 0.10, 0.04, 3, "m")
        _opcional(self.com_cobrimento, self.cobrimento, False)
        self.metodo = QComboBox()
        self.metodo.addItems(METODOS_EMPUXO)
        self.gama = peso(d.gama)
        self.com_gama_sat = QCheckBox("γsat próprio (senão, o dos critérios)")
        self.gama_sat = peso(20.0)
        _opcional(self.com_gama_sat, self.gama_sat, False)
        self.phi = _numero(0.0, 50.0, math.degrees(d.phi), 1, "°")
        self.coesao = pressao(d.coesao, 1e3)
        self.delta = _numero(0.0, 45.0, math.degrees(d.delta), 1, "°")
        self.delta.setToolTip("Atrito muro-solo; só entra no Coulomb")
        self.q = pressao(d.sobrecarga, 1e3)
        self.beta = _numero(0.0, 45.0, 0.0, 1, "°")
        self.com_na = QCheckBox("Nível d'água")
        self.na = _numero(0.0, 15.0, 1.0, 2, "m")
        _opcional(self.com_na, self.na, False)
        self.drenagem = QCheckBox("Drenagem eficaz (padrão do escritório, D-279)")
        self.drenagem.setChecked(True)
        self.sigma = pressao(d.tensao_admissivel)
        self.phi_base = _numero(0.0, 50.0, math.degrees(d.atrito_base), 1, "°")
        self.phi_base.setToolTip("φ' do solo de fundação; o atrito na base é tg(2/3·φ'), Das cap. 8, como o MuroCalc")
        self.solo_frente = _numero(0.0, 15.0, 0.0, 2, "m")
        self.passivo = QCheckBox("Empuxo passivo à frente no deslizamento (reduzido por 2,0)")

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
            "Seção do muro": secao("Seção do muro", "⬡", (
                ("Nome", self.nome), ("Tipologia", self.tipologia), ("H (fundo da base ao topo)", self.H),
                ("t no topo", self.t_topo), ("t na base", self.t_base), ("h (altura da base)", self.h),
                ("B (largura da base)", self.B), ("a (ponta)", self.a))),
            "Materiais": secao("Materiais", "▦", (("fck", self.fck), (None, self.com_cobrimento),
                                                 ("Cobrimento", self.cobrimento))),
            "Aterro e empuxo": secao("Aterro e empuxo", "≋", (
                ("Método", self.metodo), ("γ", self.gama), (None, self.com_gama_sat), ("γsat", self.gama_sat),
                ("φ'", self.phi), ("c'", self.coesao), ("δ (Coulomb)", self.delta), ("Sobrecarga q", self.q),
                ("β do terrapleno", self.beta), (None, self.com_na), ("NA acima do fundo da base", self.na),
                (None, self.drenagem))),
            "Solo de fundação": secao("Solo de fundação", "▤", (
                ("σadm", self.sigma), ("φ' da base", self.phi_base), ("Solo à frente (do fundo)", self.solo_frente),
                (None, self.passivo)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.editor_bt = QPushButton("Abrir no editor de armaduras")
        self.editor_bt.setToolTip("Leva a seção e o arranjo calculado ao editor de detalhamento do muro")
        self.editor_bt.clicked.connect(self.abrir_editor)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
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
        self.lado.addWidget(self.estado)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([520, 1080])
        self.divisor.setHandleWidth(10)

        cabecalho = CabecalhoFerramenta("Calculadora de muro de arrimo")
        cabecalho.adicionar_acao(self.editor_bt)
        cabecalho.adicionar_acao(self.calcular_bt)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · motor do MuroCalc (estabilidade e "
                               "dimensionamento por metro de muro)", f"m · {self.u_pressao}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        for w in entrada.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textEdited.connect(self._entrada_mudou)
        self.calcular()
        aplicar_estilo(self)

    def _entrada_mudou(self, *_args) -> None:
        if self.calculo is not None and self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def _peso_interno(self, campo: QDoubleSpinBox) -> float:
        return un.para_interna(campo.value(), "peso_especifico", self.u_peso)

    def dados(self) -> cm.DadosMuroIsolado:
        p = lambda w: un.para_interna(w.value(), "pressao", self.u_pressao)      # noqa: E731
        return cm.DadosMuroIsolado(
            nome=self.nome.text().strip() or "M1", tipologia=self.tipologia.currentText(), altura=self.H.value(),
            espessura_topo=self.t_topo.value(), espessura_base=self.t_base.value(), altura_base=self.h.value(),
            largura_base=self.B.value(), ponta=self.a.value(), fck=self.fck.value(),
            cobrimento=self.cobrimento.value() if self.com_cobrimento.isChecked() else None,
            metodo=self.metodo.currentText(), gama=self._peso_interno(self.gama),
            gama_sat=self._peso_interno(self.gama_sat) if self.com_gama_sat.isChecked() else None,
            phi=math.radians(self.phi.value()), coesao=p(self.coesao), delta=math.radians(self.delta.value()),
            sobrecarga=p(self.q), inclinacao_aterro=math.radians(self.beta.value()),
            na_acima_do_fundo=self.na.value() if self.com_na.isChecked() else None,
            drenagem_eficaz=self.drenagem.isChecked(), tensao_admissivel=p(self.sigma),
            atrito_base=math.radians(self.phi_base.value()), solo_frente=self.solo_frente.value(),
            passivo=self.passivo.isChecked())

    def calcular(self) -> bool:
        """Refaz o muro provisório com os dados da lateral e calcula (o mesmo motor do muro lançado)."""
        from estructo.modelo import Projeto
        try:
            ed, pav_id, muro = cm.modelo(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            return False
        self.erro.setText("")
        self.modelo = (ed, pav_id, muro)
        if self.calculo is not None:
            self.calculo.hide()
            self.calculo.setParent(None)
            self.calculo.deleteLater()
        projeto = Projeto(edificios=[ed], criterios=list(self.criterios))
        self.calculo = JanelaCalculoMuro(projeto, ed, pav_id, muro, parent=self, nota=NOTA)
        self.calculo.recalcular_bt.hide()                  # o Calcular do cabeçalho refaz o muro e calcula
        self.lado.addWidget(self.calculo, 1)
        r = self.calculo.resultado
        if r.erro is not None:
            self.estado.definir(FALHA, r.erro)
        elif r.estado == es.ATENDE:
            self.estado.definir(ATUALIZADO, "todas as verificações atendem")
        else:
            self.estado.definir(ATUALIZADO, f"calculado: {r.estado.lower()} (linhas em vermelho na tabela)")
        return r.erro is None

    @property
    def resultado(self):
        return self.calculo.resultado if self.calculo is not None else None

    def abrir_editor(self):
        """O muro no editor de armaduras (P.6c5) com o arranjo do último cálculo. Devolve a janela (ou None)."""
        from estructo.aplicacoes import do_modelo as dmo
        from estructo.aplicacoes import muro_desenho as md
        from estructo.fundacoes.muros.central import situacao_do_muro
        from estructo_ui.janelas.muro import JanelaMuro
        if self.modelo is None or self.estado.estado != ATUALIZADO:
            if not self.calcular():
                return None
        ed, pav_id, muro = self.modelo
        r = self.resultado
        try:
            dados = dmo.dados_do_muro(muro, r, ed, pav_id)
            doc = md.novo(dados)
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return None
        janela = JanelaMuro(doc, dados, parent=self, situacao=situacao_do_muro(muro, r))
        janela.setWindowTitle(f"Muro {muro.nome} (calculadora) — arranjo do cálculo")
        janela.show()
        self._editor = janela
        return janela
