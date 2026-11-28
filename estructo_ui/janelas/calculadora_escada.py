"""P.12c-escada: calculadora de escada lisa isolada (Ferramentas › Calculadora › Escada, botão `calculadora.escada`).

À esquerda, o lance (vão em projeção, largura, h, espelho e piso), as cargas e os materiais; à direita, a geometria
(α, hm), as cargas, Md e Vd, a armadura principal e a de distribuição e a cortante sem estribos, pelo motor da escada
lisa (`aplicacoes.escada_lisa_calculo`, hipóteses do D-891). A tela não calcula: monta a entrada e converte unidades.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QScrollArea, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.aplicacoes import escada_lisa_calculo as ec
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, SecaoRecolhivel, aplicar_estilo,
    botao_principal)


def _numero(minimo, maximo, valor, casas=2, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


class CalculadoraEscada(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de escada lisa")
        self.resize(1400, 860)
        self.resultado = None
        self.u_area = un.unidade_de_apresentacao("pressao")
        self.u_mom = un.unidade_de_apresentacao("momento")
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = ec.DadosEscadaLisa()

        def carga(v):
            return _numero(0.0, 1e3, un.de_interna(v, "pressao", self.u_area), 3, self.u_area)

        self.nome = QLineEdit(d.nome)
        self.vao = _numero(0.5, 12.0, d.vao, 2, "m")
        self.largura = _numero(0.5, 5.0, d.largura, 2, "m")
        self.h = _numero(0.06, 0.40, d.h, 3, "m")
        self.espelho = _numero(0.10, 0.25, d.espelho, 3, "m")
        self.piso = _numero(0.15, 0.40, d.piso, 3, "m")
        self.revestimento = carga(d.revestimento)
        self.acidental = carga(d.acidental)
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.cobrimento = _numero(0.015, 0.06, d.cobrimento, 3, "m")
        self.patamar = _numero(0.0, 6.0, d.patamar, 2, "m")
        self.lado_patamar = QComboBox()
        self.lado_patamar.addItem("No topo (chegada)", "topo")
        self.lado_patamar.addItem("No pé (saída)", "pé")
        self.psi2 = _numero(0.0, 1.0, d.psi2, 2)
        self.psi2.setToolTip("Tabela 11.2: 0,3 residencial; 0,4 comercial e público")
        self.t0 = _numero(0.5, 60.0, d.t0, 1, "meses")
        self.t0.setToolTip("Idade da aplicação da carga de longa duração (17.3.2.1.2)")

        def secao(titulo, simbolo, linhas):
            sec = SecaoRecolhivel(titulo, True, simbolo=simbolo)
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

        nota = QLabel("Lance reto biapoiado nas pontas (com o patamar, se houver), vão em projeção entre os eixos dos "
                      "apoios, sem continuidade; h medido na perpendicular à rampa; peso próprio pela espessura média "
                      "h/cos α + e/2 (D-891). Acidental padrão de escadas com acesso público (NBR 6120).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Lance": secao("Lance", "⟋", (("Nome", self.nome), ("Vão em projeção", self.vao),
                                         ("Largura", self.largura), ("Espessura h", self.h),
                                         ("Espelho e", self.espelho), ("Piso p", self.piso), (None, nota))),
            "Patamar": secao("Patamar", "▬", (("Comprimento (0 = sem)", self.patamar), ("Posição", self.lado_patamar))),
            "Cargas": secao("Cargas", "↧", (("Revestimento", self.revestimento), ("Acidental", self.acidental),
                                            ("ψ2 (quase permanente)", self.psi2), ("t0 da flecha", self.t0))),
            "Materiais": secao("Materiais", "▦", (("fck", self.fck), ("Cobrimento", self.cobrimento)))}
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
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaEscadaLisa")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Resistente / mínimo", "Adotado",
                                               "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(self.resumo)
        ld.addWidget(self.tabela, 2)
        ld.addWidget(QLabel("Avisos"))
        ld.addWidget(self.avisos, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([440, 960])

        cabecalho = CabecalhoFerramenta("Calculadora de escada lisa")
        cabecalho.adicionar_acao(self.calcular_bt)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · lance armado como laje em uma direção "
                               "(NBR 6118:2023)", f"m · {self.u_area}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        self.lado_patamar.currentIndexChanged.connect(self._entrada_mudou)
        self.patamar.valueChanged.connect(lambda v: self.lado_patamar.setEnabled(v > 0))
        self.lado_patamar.setEnabled(d.patamar > 0)
        self.calcular()
        aplicar_estilo(self)

    def _entrada_mudou(self, *_args) -> None:
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> ec.DadosEscadaLisa:
        p = lambda w: un.para_interna(w.value(), "pressao", self.u_area)      # noqa: E731
        return ec.DadosEscadaLisa(self.nome.text().strip() or "E1", self.vao.value(), self.largura.value(),
                                  self.h.value(), self.espelho.value(), self.piso.value(), p(self.revestimento),
                                  p(self.acidental), self.fck.value(), self.cobrimento.value(),
                                  patamar=self.patamar.value(), lado_patamar=self.lado_patamar.currentData(),
                                  psi2=self.psi2.value(), t0=self.t0.value())

    def calcular(self) -> bool:
        try:
            r = ec.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            return False
        self.erro.setText("")
        self.resultado = r
        n = un.formatar_numero
        area = lambda v: f"{n(un.de_interna(v, 'pressao', self.u_area), 3)} {self.u_area}"     # noqa: E731
        self.resumo.setText(
            f"<b>{r.dados.nome}</b>: α = {n(math.degrees(r.alfa), 1)}°, hm = {n(100 * r.hm, 1)} cm; peso próprio "
            f"{area(r.peso_proprio)}, carga total {area(r.carga)} (em projeção)"
            + (f"; patamar {n(r.dados.patamar, 2)} m no {r.dados.lado_patamar} com {area(r.carga_patamar)}, "
               f"vão total {n(r.dados.vao_total, 2)} m" if r.dados.patamar > 0 else "")
            + f"; Md máximo a {n(r.x_md, 2)} m do pé; maior reação característica "
            f"{n(un.de_interna(r.reacao, 'forca', self.u_forca), 3)} {self.u_forca}/m.")
        md = un.de_interna(r.md, "momento", self.u_mom)
        vd = un.de_interna(r.vd, "forca", self.u_forca)
        v1 = un.de_interna(r.vrd1, "forca", self.u_forca)

        def arm(c):
            return f"Ø {n(c.bitola, 1)} c/ {n(100 * c.espacamento, 1)} ({n(c.as_efetiva, 2)} cm²/m)"

        linhas = (
            ("Flexão: principal (longitudinal)",
             f"Md = {n(md, 3)} {self.u_mom}/m → As = {n(r.principal.as_calc, 2)} cm²/m",
             f"As,mín = {n(r.principal.as_min, 2)} cm²/m", arm(r.principal),
             r.principal.ok and not r.principal.avisos),
            ("Distribuição (transversal)", "—", f"As,mín = {n(r.distribuicao.as_min, 2)} cm²/m",
             arm(r.distribuicao), r.distribuicao.ok),
            ("Cortante sem estribos (19.4.1)", f"Vd = {n(vd, 3)} {self.u_forca}/m",
             f"VRd1 = {n(v1, 3)} {self.u_forca}/m", "—", r.cortante_ok),
            ("Flecha (17.3.2.1)", f"at = {n(r.flecha.at, 2)} cm" + (" (fissurada)" if r.flecha.fissurada else ""),
             f"ℓ/{r.dados.limite_flecha} = {n(r.flecha.lim, 2)} cm", f"ai = {n(r.flecha.ai, 2)} cm; "
             f"αf = {n(r.flecha.alpha_f, 2)}", r.flecha_ok))
        self.tabela.setRowCount(len(linhas))
        for i, (*valores, ok) in enumerate(linhas):
            for j, v in enumerate((*valores, "Atende" if ok else "Não atende")):
                item = QTableWidgetItem(v)
                if j == 2 and i < 2:
                    item.setToolTip((r.principal, r.distribuicao)[i].regra_min)
                self.tabela.setItem(i, j, item)
        self.avisos.clear()
        for a in r.avisos:
            self.avisos.addItem(a)
        if self.avisos.count() == 0:
            self.avisos.addItem("Sem avisos.")
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende")
        return True
