"""P.12e2: calculadora de furo em viga (Calculadora › Vigas › Furo em viga, `calculadora.furo_viga`).

À esquerda os dados: a viga, o furo, as distâncias e os esforços de cálculo no trecho do furo. À direita a figura
viva, a situação, as verificações da 13.2.5.1 e do modelo de dois banzos e as peças do reforço, pelo núcleo
`vigas.calculadora_furo` (o mesmo motor das vigas do edifício). A tela não calcula: monta a entrada e converte unidades.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.vigas import calculadora_furo as cf
from estructo.vigas import parametros as pm
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas.croqui_furo_viga import CroquiFuroViga
from estructo_ui.textos_tela import nas_unidades_da_tela

FCK = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)


MARGEM_CELULA = 14            # px de cada lado do texto na célula das tabelas


def _bitola(v: float) -> str:
    return f"ø{v:g}".replace(".", ",")


def _tabela(colunas: tuple[str, ...]) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    t.setWordWrap(True)
    t.setTextElideMode(Qt.TextElideMode.ElideNone)
    t.horizontalHeader().sectionResized.connect(lambda i, _antes, agora: i == 0 and _ajustar_alturas(t, agora))
    return t


def _ajustar_alturas(t: QTableWidget, coluna: int | None = None) -> None:
    """Altura de cada linha pelo texto quebrado da 1ª coluna, com a margem da célula do tema (que a conta do Qt não
    vê e, na largura justa, corta a última palavra)."""
    largura = max(40, (coluna or t.columnWidth(0)) - 2 * MARGEM_CELULA)
    for i in range(t.rowCount()):
        item = t.item(i, 0)
        if item is not None:
            altura = t.fontMetrics().boundingRect(0, 0, largura, 1000, Qt.TextFlag.TextWordWrap, item.text()).height()
            t.setRowHeight(i, max(32, altura + 14))


def _preencher(t: QTableWidget, linhas) -> None:
    t.setRowCount(len(linhas))
    for i, linha in enumerate(linhas):
        for j, texto in enumerate(linha):
            t.setItem(i, j, QTableWidgetItem(texto))
    _ajustar_alturas(t)


class CalculadoraFuroViga(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True, criterios: dict | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de furo em viga")
        self.resize(1400, 900)
        aplicar_estilo(self, so_folha=True)
        self.resultado = None
        self.criterios = criterios
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_momento = un.unidade_de_apresentacao("momento")
        d = cf.DadosFuro()

        self.nome = QLineEdit(d.nome)
        self.bw = campo_numero(8.0, 300.0, d.bw * 100, 1, "cm")
        self.h = campo_numero(15.0, 500.0, d.h * 100, 1, "cm")
        self.fck = QComboBox()
        for v in FCK:
            self.fck.addItem(f"C{v}", float(v))
        self.fck.setCurrentIndex(self.fck.findData(d.fck))
        self.cobrimento = campo_numero(1.0, 10.0, d.cobrimento * 100, 1, "cm")
        self.phi_long, self.phi_estribo = QComboBox(), QComboBox()
        for b in pm.BITOLAS_MM:
            if b >= 8.0:
                self.phi_long.addItem(_bitola(b), b)
            if b <= 12.5:
                self.phi_estribo.addItem(_bitola(b), b)
        self.phi_long.setCurrentIndex(self.phi_long.findData(d.phi_long))
        self.phi_estribo.setCurrentIndex(self.phi_estribo.findData(d.phi_estribo))
        self.phi_long.setToolTip("Bitola das barras longitudinais da viga: o furo não pode cortar as duas camadas delas")
        self.forma = CampoSegmentado((("Retangular", False), ("Circular", True)), d.circular)
        self.largura = campo_numero(1.0, 500.0, d.largura * 100, 1, "cm")
        self.largura.setToolTip("Comprimento do furo ao longo da viga; no furo circular, o diâmetro")
        self.altura = campo_numero(1.0, 300.0, d.altura * 100, 1, "cm")
        self.topo = campo_numero(0.0, 400.0, d.topo * 100, 1, "cm")
        self.topo.setToolTip("Distância do topo da viga ao topo do furo")
        self.dist_apoio = campo_numero(0.0, 5000.0, d.dist_apoio * 100, 1, "cm")
        self.dist_apoio.setToolTip("Da borda do furo à face do apoio mais próximo (a dispensa pede 2h)")
        self.tem_vizinho = QCheckBox("Há outro furo no mesmo vão")
        self.dist_furo = campo_numero(0.0, 5000.0, 100.0, 1, "cm")
        self.dist_furo.setToolTip("Entre as faces dos dois furos (a dispensa pede 2h)")
        self.dist_furo.setEnabled(False)
        self.md_max = campo_numero(0.0, 1e5, un.de_interna(d.md_max, "momento", self.u_momento), 3, self.u_momento)
        self.md_max.setToolTip("Maior momento de cálculo que traciona embaixo no trecho do furo (0 se não há)")
        self.md_min = campo_numero(-1e5, 0.0, un.de_interna(d.md_min, "momento", self.u_momento), 3, self.u_momento)
        self.md_min.setToolTip("Maior momento de cálculo que traciona em cima no trecho do furo, com sinal negativo (0 se "
                               "não há)")
        self.vd = campo_numero(0.0, 1e5, un.de_interna(d.vd, "forca", self.u_forca), 3, self.u_forca)
        self.vd.setToolTip("Maior cortante de cálculo no trecho do furo")

        nota = QLabel("Esforços de cálculo (já com γf) no trecho entre as bordas do furo. Aço CA-50.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Viga": secao_formulario("Viga", "▭", (("Largura bw", self.bw), ("Altura h", self.h), ("Concreto", self.fck),
                                                  ("Cobrimento", self.cobrimento), ("Longitudinal", self.phi_long),
                                                  ("Estribo", self.phi_estribo))),
            "Furo": secao_formulario("Furo", "⊘", (("Nome", self.nome), ("Forma", self.forma),
                                                  ("Largura ou diâmetro", self.largura), ("Altura", self.altura),
                                                  ("Topo da viga ao furo", self.topo))),
            "Posição": secao_formulario("Posição no vão", "↔", (("Até a face do apoio", self.dist_apoio),
                                                               (None, self.tem_vizinho),
                                                               ("Até o outro furo", self.dist_furo))),
            "Esforços": secao_formulario("Esforços no furo", "↧", (("Md positivo", self.md_max),
                                                                  ("Md negativo", self.md_min), ("Vd", self.vd),
                                                                  (None, nota)))}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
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
        rolagem.setMinimumWidth(390)

        self.estado = FaixaEstado()
        self.croqui = CroquiFuroViga()
        self.verificacoes = _tabela(("Verificação", "Valor", "Situação"))
        self.verificacoes.setObjectName("tabelaVerificacoesFuro")
        self.pecas = _tabela(("Reforço", "Peças", "Comprimento"))
        self.pecas.setObjectName("tabelaReforcoFuro")
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(110)
        tabelas = QHBoxLayout()
        tabelas.addWidget(cartao(self.verificacoes, "Verificações"), 3)
        tabelas.addWidget(cartao(self.pecas, "Reforço do furo"), 2)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(cartao(self.croqui), 3)
        ld.addLayout(tabelas, 3)
        ld.addWidget(self.avisos)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([410, 990])

        cabecalho = CabecalhoFerramenta("Calculadora de furo em viga")
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de furo em viga", documentos=self.documentos_do_detalhe,
                                     nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · furo que atravessa a largura da viga "
                               "(NBR 6118, 13.2.5.1), com o mesmo cálculo das vigas do edifício",
                               f"cm · {self.u_forca} · {self.u_momento}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.fck, self.phi_long, self.phi_estribo):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.forma.escolhaAlterada.connect(self._entrada_mudou)
        self.tem_vizinho.toggled.connect(self._entrada_mudou)
        self._entrada_mudou()
        if calcular_ao_abrir:
            self.calcular()

    def _entrada_mudou(self, *_args) -> None:
        self.altura.setEnabled(not self.forma.valor())
        self.dist_furo.setEnabled(self.tem_vizinho.isChecked())
        self.croqui.definir(self.dados())
        marcar_desatualizado(self.estado)

    def preencher_secao(self, bw: float, h: float, fck: float | None = None, cobrimento: float | None = None) -> None:
        """A seção da viga (m, MPa) que o editor de armaduras manda; o resto fica como está e o furo vai ao meio da altura."""
        self.bw.setValue(bw * 100)
        self.h.setValue(h * 100)
        if fck is not None:
            if self.fck.findData(float(fck)) < 0:             # classe fora da lista: entra, para não calcular com outra
                self.fck.addItem(f"C{fck:g}", float(fck))
            self.fck.setCurrentIndex(self.fck.findData(float(fck)))
        if cobrimento is not None:
            self.cobrimento.setValue(cobrimento * 100)
        hf = self.dados().altura_efetiva * 100
        if hf < h * 100:
            self.topo.setValue((h * 100 - hf) / 2)
        self.calcular()

    def dados(self) -> cf.DadosFuro:
        return cf.DadosFuro(
            nome=self.nome.text().strip() or "F1", bw=self.bw.value() / 100, h=self.h.value() / 100,
            fck=self.fck.currentData(), cobrimento=self.cobrimento.value() / 100, phi_long=self.phi_long.currentData(),
            phi_estribo=self.phi_estribo.currentData(), circular=bool(self.forma.valor()),
            largura=self.largura.value() / 100, altura=self.altura.value() / 100, topo=self.topo.value() / 100,
            dist_apoio=self.dist_apoio.value() / 100,
            dist_furo=self.dist_furo.value() / 100 if self.tem_vizinho.isChecked() else None,
            md_max=un.para_interna(self.md_max.value(), "momento", self.u_momento),
            md_min=un.para_interna(self.md_min.value(), "momento", self.u_momento),
            vd=un.para_interna(self.vd.value(), "forca", self.u_forca))

    def calcular(self) -> bool:
        try:
            r = cf.calcular(self.dados(), self.criterios)
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self.resultado = None
            self.croqui.definir(self.dados())
            for t in (self.verificacoes, self.pecas):
                t.setRowCount(0)
            self.avisos.clear()
            return False
        self.erro.setText("")
        self.resultado = r
        _preencher(self.verificacoes, self._linhas_verificacoes(r))
        if r.reforco is None:
            _preencher(self.pecas, [("Sem reforço: mova ou reduza o furo", "—", "—")])
        else:
            _preencher(self.pecas, [(*cf.descricao_peca(p), f"C = {p.comprimento} cm") for p in r.reforco.pecas])
        self.croqui.definir(r.dados, r)
        self.avisos.clear()
        for a in r.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        if not r.avisos:
            self.avisos.addItem("Sem avisos.")
        self.estado.definir(ATUALIZADO, r.situacao, nao_atende=not r.ok)
        return True

    def _linhas_verificacoes(self, r: cf.ResultadoFuro) -> list[tuple[str, str, str]]:
        n = un.formatar_numero

        def f(v: float) -> str:
            return f"{n(un.de_interna(v, 'forca', self.u_forca), 2)} {self.u_forca}"

        def sit(ok: bool) -> str:
            return "Atende" if ok else "Não atende"
        v = r.verificacao
        (face, valor, ok), *dispensa = v.condicoes()
        linhas = [(face, valor, sit(ok))]
        # as condições a) a d) só dispensam a verificação: não cumprir uma leva ao modelo de dois banzos
        linhas += [(f"Dispensa {c}" if c[1:2] == ")" else c, val, "Cumpre" if k else "Não dispensa")
                   for c, val, k in dispensa]
        for res, sufixo in ((r, ""), (r.oposto, " (outro sinal de Md)")):
            a = res.armadura if res is not None else None
            if a is None:
                continue
            linhas += [
                (f"Banzo comprimido: σ ≤ αc·ηc·fcd{sufixo}", f"{n(a.sigma_comprimido, 1)} ≤ {n(a.sigma_lim, 1)} MPa",
                 sit(a.sigma_comprimido <= a.sigma_lim + 1e-9)),
                (f"Cortante do banzo de cima ≤ VRd2{sufixo}", f"{f(a.v_sup)} ≤ {f(a.vrd2_sup)}",
                 sit(a.v_sup <= a.vrd2_sup + 1e-9)),
                (f"Cortante do banzo de baixo ≤ VRd2{sufixo}", f"{f(a.v_inf)} ≤ {f(a.vrd2_inf)}",
                 sit(a.v_inf <= a.vrd2_inf + 1e-9)),
                (f"Banzo tracionado: As junto ao furo{sufixo}", f"{n(a.as_long, 2)} cm² (N = {f(a.n)})",
                 sit(not a.avisos)),
                (f"Suspensão de cada lado: Asw = Vd/fywd{sufixo}", f"{n(a.asw_suspensao, 2)} cm²", "—")]
        return linhas

    def documentos_do_detalhe(self) -> list:
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        return [cdet.documento_furo_viga(self.resultado)] if self.resultado is not None else []
