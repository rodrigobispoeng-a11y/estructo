"""FR.8: calculadora de chumbamento de barras em concreto existente (Calculadora › Concreto armado › Chumbamento, botão
`calculadora.chumbamento`; procedimento França 9406, D-1243).

À esquerda, a figura viva (corte da viga chegando no elemento existente e a seção na face) e os dados: a reação Vk, a viga, o
concreto existente, a barra e o furo, e os parâmetros do procedimento. À direita, a nota da limpeza do furo em destaque,
as verificações (aderência no furo, barras, capacidade, largura, altura e embutimento) e os avisos, pelo núcleo
`concreto.chumbamento`. A tela não calcula: monta a entrada e converte unidades.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.concreto import chumbamento as ch
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    DESATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaAviso,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_principal,
    campo_numero,
    cartao,
    secao_formulario,
)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiChumbamento
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.exportar_calculadora import Exportador

_numero = campo_numero


def _bitola(v: float) -> str:
    return f"ø{v:g}".replace(".", ",")


class CalculadoraChumbamento(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de chumbamento")
        self.resize(1400, 860)
        self.resultado = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = ch.DadosChumbamento()

        self.nome = QLineEdit(d.nome)
        self.vk = _numero(0.0, 1e4, un.de_interna(d.vk, "forca", self.u_forca), 3, self.u_forca)
        self.vk.setToolTip("Reação característica da viga no elemento existente (cortante no apoio, sem γf)")
        self.gama_f = _numero(1.0, 2.0, d.gama_f, 2)
        self.gama_f.setToolTip("Coeficiente de ponderação das ações (11.7.1): 1,4 nas combinações normais")
        self.bw = _numero(0.10, 2.0, d.bw, 2, "m")
        self.h = _numero(0.15, 3.0, d.h, 2, "m")
        self.cobrimento = _numero(0.015, 0.06, d.cobrimento, 3, "m")
        self.phi_estribo = _numero(5.0, 12.5, d.phi_estribo, 1, "mm")
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.fck.setToolTip("fck do concreto existente, onde se faz o furo (a resina adere a ele)")
        self.aderencia = CampoSegmentado((("Boa", True), ("Má", False)), d.boa_aderencia)
        self.aderencia.setToolTip("Situação de aderência do furo no concreto existente (9.3.1): η2 = 1,0 (boa) ou 0,7 (má). "
                                  "Hipótese da D-1243: boa, como no procedimento")
        self.bitola = QComboBox()
        for b in ch.BITOLAS:
            self.bitola.addItem(_bitola(b), b)
        self.bitola.setCurrentIndex(self.bitola.findData(d.phi))
        self.aco = CampoSegmentado((("CA-50", "CA-50"), ("CA-60", "CA-60")), d.aco)
        self.aco.setToolTip("CA-60 (entalhado, η1 = 1,4) só até ø10 (NBR 7480)")
        self.hef = _numero(50.0, 1000.0, 1000 * d.hef, 0, "mm")
        self.hef.setToolTip("Embutimento da barra no furo (profundidade colada)")
        self.furo = _numero(0.0, 50.0, d.phi_furo, 1, "mm")
        self.furo.setSpecialValueText("φ + 2 mm")
        self.furo.setToolTip("Diâmetro do furo (coroa diamantada). «φ + 2 mm» = o menor furo dos catálogos de resina, "
                             "a favor da segurança; informe o do fabricante escolhido")
        self.fator = _numero(0.10, 2.0, d.fator, 2)
        self.fator.setToolTip("k de As,nec = k·γf·Vk/σs,d (procedimento França 9406; hipótese da D-1243)")
        self.afastamento = _numero(2.0, 30.0, d.afastamento_phi, 1, "φ")
        self.afastamento.setToolTip("Afastamento mínimo entre barras, eixo a eixo, em diâmetros (procedimento: 10φ)")
        self.minimo = QSpinBox()
        self.minimo.setRange(1, 20)
        self.minimo.setValue(d.barras_minimas)
        self.minimo.setToolTip("Mínimo de barras chumbadas (2: uma de cada lado da viga)")

        secao = secao_formulario
        nota = QLabel("Ancoragem por aderência da NBR 6118 (9.3.2.1, 9.4.2.4 e 9.4.2.5) na superfície do furo, com o "
                      "concreto existente; a barra não passa de fyd. Barras em duas colunas, uma de cada lado da viga.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Ação": secao("Ação", "↧", (("Nome", self.nome), ("Reação Vk", self.vk), ("γf", self.gama_f))),
            "Viga": secao("Viga", "▭", (("Largura bw", self.bw), ("Altura h", self.h), ("Cobrimento", self.cobrimento),
                                        ("Estribo", self.phi_estribo))),
            "Existente": secao("Concreto existente", "▥", (("fck", self.fck), ("Aderência", self.aderencia))),
            "Barras": secao("Barras chumbadas", "⊸", (("Bitola", self.bitola), ("Aço", self.aco),
                                                     ("Embutimento hef", self.hef), ("Furo", self.furo),
                                                     (None, nota))),
            "Procedimento": secao("Procedimento", "≡", (("Fator k", self.fator),
                                                        ("Afastamento mínimo", self.afastamento),
                                                        ("Mínimo de barras", self.minimo)), aberta=False)}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        self.croqui = CroquiChumbamento()
        col.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.chumbamento(self.croqui), "Corte e seção"),
                             "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(400)

        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setTextFormat(Qt.TextFormat.RichText)
        # nota em destaque do procedimento: sem limpeza a resina solta antes de o aço escoar, sem aviso
        titulo, resto = ch.NOTA_LIMPEZA.split(": ", 1)
        self.nota_limpeza = FaixaAviso(f"<b>{titulo.upper()}:</b> {resto}")
        self.nota_limpeza.texto.setTextFormat(Qt.TextFormat.RichText)
        self.nota_limpeza.setObjectName("notaLimpezaFuro")
        self.nota_limpeza.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        pintar(self.nota_limpeza, lambda: f"QFrame#notaLimpezaFuro {{ background: {CORES.ambar_fundo}; "
                                          f"border: 1px solid {CORES.ambar}; border-radius: 6px; }} "
                                          "QFrame#notaLimpezaFuro QLabel { background: transparent; }")
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaChumbamento")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Resistente / mínimo", "Adotado",
                                               "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.setWordWrap(True)
        self.tabela.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.tabela.horizontalHeader().sectionResized.connect(lambda *_: self.tabela.resizeRowsToContents())
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(self.nota_limpeza)
        ld.addWidget(self.resumo)
        ld.addWidget(self.tabela, 2)
        ld.addWidget(QLabel("Avisos"))
        ld.addWidget(self.avisos, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([420, 980])

        cabecalho = CabecalhoFerramenta("Calculadora de chumbamento")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de chumbamento",
                                     documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · barras coladas com resina, ancoragem por "
                               "aderência (NBR 6118:2023)", f"m · mm · {self.u_forca}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        self.minimo.valueChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.bitola.currentIndexChanged.connect(self._entrada_mudou)
        for campo in (self.aderencia, self.aco):
            campo.escolhaAlterada.connect(self._entrada_mudou)
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        aplicar_estilo(self)

    def _entrada_mudou(self, *_args) -> None:
        try:
            self.croqui.definir(self.dados())
        except (ValueError, TypeError):
            self.croqui.definir(None)
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> ch.DadosChumbamento:
        return ch.DadosChumbamento(
            self.nome.text().strip() or "V1", un.para_interna(self.vk.value(), "forca", self.u_forca),
            self.bw.value(), self.h.value(), self.fck.value(), self.bitola.currentData(), self.hef.value() / 1000.0,
            self.furo.value(), self.aco.valor(), bool(self.aderencia.valor()), self.gama_f.value(), self.fator.value(),
            self.cobrimento.value(), self.phi_estribo.value(), self.afastamento.value(), self.minimo.value())

    def calcular(self) -> bool:
        try:
            r = ch.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self.croqui.definir(None)
            self.resultado = None                       # a tela não mostra o resultado de outros dados
            self.resumo.setText("")
            self.tabela.setRowCount(0)
            self.avisos.clear()
            return False
        self.erro.setText("")
        self.resultado = r
        d = r.dados
        n = un.formatar_numero
        f = lambda v: f"{n(un.de_interna(v, 'forca', self.u_forca), 2)} {self.u_forca}"
        self.resumo.setText(
            f"<b>{d.nome}</b>: {r.descricao} {d.aco} chumbadas com hef = {n(1000 * d.hef, 0)} mm em furo "
            f"ø{n(d.furo, 1)} mm; concreto existente C{n(d.fck, 0)} com fbd = {n(r.fbd, 3)} MPa; cada barra transmite "
            f"{f(r.forca_barra)} pela aderência no furo.")
        linhas = (
            ("Aderência no furo (9.3.2.1): F = fbd·hef·π·φfuro",
             f"σs = F/A = {n(r.sigma_aderencia, 1)} MPa",
             f"fyd = {n(r.fyd, 1)} MPa",
             "σs,d = fyd (a barra escoa antes)" if r.escoa else f"σs,d = {n(r.sigma_sd, 1)} MPa", True),
            ("Barras: As,nec = k·γf·Vk/σs,d", f"Vd = γf·Vk = {f(r.vd)}",
             f"As,nec = {n(r.as_nec, 2)} cm²", f"{r.descricao} ({n(r.as_ef, 2)} cm²)", r.barras_ok),
            ("Capacidade do chumbamento", f"Vk = {f(d.vk)}", f"Vk,máx = {f(r.capacidade)}", "—", r.capacidade_ok),
            (f"Largura da viga (afastamento {n(d.afastamento_phi, 0)}φ)", f"bw = {n(100 * d.bw, 1)} cm",
             f"bw,mín = {n(100 * r.bw_min, 1)} cm",
             f"{r.colunas} coluna{'s' if r.colunas > 1 else ''}, s = {n(100 * r.afastamento, 1)} cm", r.cabe_largura),
            ("Altura da viga", f"h = {n(100 * d.h, 1)} cm", f"h,mín = {n(100 * r.h_min, 1)} cm",
             f"{r.linhas} linha{'s' if r.linhas > 1 else ''}", r.cabe_altura),
            ("Embutimento (9.4.2.5)", f"hef = {n(1000 * d.hef, 0)} mm",
             f"ℓb,mín = {n(1000 * r.lb_min, 0)} mm", f"ℓb = {n(1000 * r.lb, 0)} mm", r.embutimento_ok))
        self.tabela.setRowCount(len(linhas))
        for i, (*valores, ok) in enumerate(linhas):
            for j, v in enumerate((*valores, "Atende" if ok else "Não atende")):
                self.tabela.setItem(i, j, QTableWidgetItem(v))
        self.tabela.item(5, 2).setToolTip("ℓb,mín = máx(0,3·ℓb; 10φ; 100 mm), com ℓb = (φ/4)·(fyd/fbd) ≥ 25φ (9.4.2.4)")
        self.tabela.resizeRowsToContents()
        self.croqui.definir(d, r)
        self.avisos.clear()
        for a in r.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        if self.avisos.count() == 0:
            self.avisos.addItem("Sem avisos.")
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende",
                            nao_atende=not r.ok)
        return True

    def documentos_do_detalhe(self) -> list:
        """P.12d6b: a seção da viga com as barras chumbadas e a elevação da ligação (hef e ℓb)."""
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        return [cdet.documento_chumbamento(self.resultado)] if self.resultado is not None else []
