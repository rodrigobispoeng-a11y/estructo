"""P.12b4: calculadora de punção isolada (Ferramentas › Calculadora › Punção, botão `calculadora.puncao`).

À esquerda, o pilar (retangular, circular, em L, em U ou em T, P.12b8, com o croqui da seção e da borda livre; posição
no seletor do CalcPunc), a laje, a armadura de punção e os
carregamentos característicos (`puncao.calculadora.DadosPuncaoIsolada`); à direita, em abas, o resumo das verificações
(C, C′, C″, armadura e colapso progressivo), a memória de cálculo do próprio CalcPunc (`relatorio_texto.relatorio`) e o
detalhe, o mesmo desenho do detalhe de punção do modelo (`aplicacoes.puncao_desenho.documento`). A tela não calcula:
monta a entrada e converte unidades na borda (forças e momentos na unidade do projeto).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
    QWidget)

from estructo import unidades as un
from estructo.puncao import calculadora as cp
from estructo.puncao.calcpunc import parametros as pm
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.esquema_3d import ComEsquema3D, QuadroEsquema
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal,
    campo_numero, secao_formulario)

ESCALA = 15                                     # a escala padrão do detalhe de punção do modelo (P.6d2)
# P.12b8: formas do pilar na calculadora (as do lançamento, `modelo.elementos.FORMAS_DO_LANCAMENTO`)
FORMAS = ("Retangular", "Circular", "Em L", "Em U", "Em T")
NOME_LADO = {"N": "Para cima (+y)", "S": "Para baixo (−y)", "L": "Para a direita (+x)", "O": "Para a esquerda (−x)"}


class CroquiSecao(ComEsquema3D, QWidget):
    """P.12b8: croqui da seção do pilar como entra no CalcPunc (origem no centroide, x para a direita, y para cima),
    com a borda livre da posição escolhida tracejada, para conferir a boca do U, a mesa do T e a reentrância do L
    antes de calcular. Só desenha o que `puncao.calculadora.contorno_da_secao` devolve."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("croquiSecaoPuncao")
        self.setMinimumHeight(170)
        self.pontos: list[tuple[float, float]] = []
        self.livres: frozenset[str] = frozenset()
        self.furos: list[tuple[float, float, float, float]] = []
        self.aviso = ""

    def definir(self, pontos, livres, aviso: str = "", furos=()) -> None:
        self.pontos, self.livres, self.aviso, self.furos = list(pontos), frozenset(livres), aviso, list(furos)
        self.update()

    def paintEvent(self, _ev) -> None:                     # noqa: N802 (Qt)
        from estructo_ui import tema
        t = tema.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(t["fundo_campo"]))
        p.setPen(QPen(QColor(t["borda"]), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if not self.pontos:
            p.setPen(QColor(t["texto_secundario"]))
            p.drawText(self.rect().adjusted(8, 8, -8, -8), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.aviso or "Seção indisponível")
            return
        xs, ys = [q[0] for q in self.pontos], [q[1] for q in self.pontos]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        for fx, fy, fa, fb in self.furos:                      # aberturas dentro do enquadramento
            xs += [fx - fa / 2, fx + fa / 2]
            ys += [fy - fb / 2, fy + fb / 2]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        margem = 34.0
        esc = min((self.width() - 2 * margem) / max(x1 - x0, 1e-9), (self.height() - 2 * margem) / max(y1 - y0, 1e-9))
        cx, cy = self.width() / 2.0 - esc * (x0 + x1) / 2.0, self.height() / 2.0 + esc * (y0 + y1) / 2.0
        tela = lambda x, y: QPointF(cx + esc * x, cy - esc * y)          # noqa: E731
        from estructo.puncao.calcpunc import parametros as pm
        folga = 12.0
        caixa = QRectF(tela(x0, y1), tela(x1, y0)).adjusted(-folga, -folga, folga, folga)
        borda = QPen(QColor(t["vermelho"]), 2, Qt.PenStyle.DashLine)
        p.setPen(borda)
        for lado, (a, b) in {pm.ESQUERDA: (caixa.topLeft(), caixa.bottomLeft()),
                             pm.DIREITA: (caixa.topRight(), caixa.bottomRight()),
                             pm.SUPERIOR: (caixa.topLeft(), caixa.topRight()),
                             pm.INFERIOR: (caixa.bottomLeft(), caixa.bottomRight())}.items():
            if lado in self.livres:
                p.drawLine(a, b)
        p.setPen(QPen(QColor(t["texto"]), 1.5))
        p.setBrush(QBrush(QColor(t["hachura_corte"])))
        p.drawPolygon(QPolygonF([tela(x, y) for x, y in self.pontos]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(t["texto_secundario"]), 1, Qt.PenStyle.DashLine))
        for fx, fy, fa, fb in self.furos:
            p.drawRect(QRectF(tela(fx - fa / 2, fy + fb / 2), tela(fx + fa / 2, fy - fb / 2)))
        o = tela(0.0, 0.0)
        p.setPen(QPen(QColor(t["petroleo"]), 1.5))
        p.drawLine(o, o + QPointF(26.0, 0.0))
        p.drawLine(o, o - QPointF(0.0, 26.0))
        p.drawText(o + QPointF(29.0, 4.0), "x")
        p.drawText(o - QPointF(3.0, 30.0), "y")
        p.drawEllipse(o, 3.0, 3.0)
        if self.livres:
            p.setPen(QColor(t["vermelho"]))
            p.drawText(QRectF(4, 2, self.width() - 8, 16), Qt.AlignmentFlag.AlignRight, "--- borda livre")


_numero = campo_numero


def _mpa(v: float) -> str:
    return f"{un.formatar_numero(v, 3)} MPa"


def linhas_resumo(pp) -> list[tuple[str, str, str, str]]:
    """(verificação, solicitante, resistente, situação) do resultado do CalcPunc."""
    r = pp.resultado
    ok = lambda b: "Atende" if b else "Não atende"           # noqa: E731
    saida = [("Contorno C (face do pilar): τSd ≤ τRd2", _mpa(r.c.tau_sd), _mpa(r.c.tau_rd), ok(r.c.ok)),
             (f"Contorno C′ (2d): τSd ≤ {r.c1.nome_rd or 'τRd1'}", _mpa(r.c1.tau_sd), _mpa(r.c1.tau_rd),
              ok(r.c1.ok) if not r.precisa_armadura else "Pede armadura de punção")]
    a = r.armadura
    if r.precisa_armadura and a is not None:
        nome = pm.NOME_ARMADURA.get(a.tipo, a.tipo)
        saida.append((f"Armadura em C′: τSd ≤ τRd3 ({nome} Ø {un.formatar_numero(a.phi, 1)}, {a.n} por contorno, "
                      f"Asw = {un.formatar_numero(a.asw, 2)} cm²)", _mpa(r.c1.tau_sd), _mpa(a.tau_rd3), ok(a.ok)))
        for c in a.contornos[-1:]:
            saida.append((f"Contorno C″ além da última linha ({a.n_linhas} linhas, so = "
                          f"{un.formatar_numero(a.so, 1)} cm, sr = {un.formatar_numero(a.sr, 1)} cm)",
                          _mpa(c.tau_sd), _mpa(c.tau_rd), ok(c.ok)))
    col = r.colapso
    if col is not None:
        estado = ("Dispensado" if col.dispensada else ok(col.ok) if col.verificado else
                  "A verificar (informe a armadura positiva)")
        saida.append(("Colapso progressivo (19.5.4): As,ccp", f"{un.formatar_numero(col.as_nec, 2)} cm² necessários",
                      "—" if col.as_det is None else f"{un.formatar_numero(col.as_det, 2)} cm²", estado))
    return saida


class CalculadoraPuncao(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de punção")
        self.resize(1600, 950)
        self.resultado = None
        self.documento = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_momento = un.unidade_de_apresentacao("momento")
        d = cp.DadosPuncaoIsolada()

        self.nome = QLineEdit(d.nome)
        self.forma = QComboBox()
        self.forma.setObjectName("formaPilarPuncao")
        self.forma.addItems(FORMAS)
        self.forma.setToolTip("Circular só interno (CalcPunc); L, U e T pelo polígono circunscrito (19.5.2.6)")
        self.b = _numero(0.10, 5.0, d.b, 3, "m")
        self.h = _numero(0.10, 5.0, d.h, 3, "m")
        self.diametro = _numero(0.10, 5.0, 0.40, 3, "m")
        self.tx = _numero(0.05, 5.0, 0.20, 3, "m")
        self.tx.setToolTip("Aba vertical do L, medida em x")
        self.ty = _numero(0.05, 5.0, 0.20, 3, "m")
        self.ty.setToolTip("Aba horizontal do L, medida em y")
        self.orientacao = QComboBox()
        self.orientacao.addItems(("NE", "NO", "SO", "SE"))
        self.orientacao.setToolTip("Quadrante da reentrância do L")
        self.esp_alma = _numero(0.05, 5.0, d.esp_alma, 3, "m")
        self.esp_abas = _numero(0.05, 5.0, d.esp_abas, 3, "m")
        self.lado = QComboBox()
        for chave in cp.LADOS:
            self.lado.addItem(NOME_LADO[chave], chave)
        self.croqui = CroquiSecao()
        self.quadro = QuadroEsquema(self.croqui, lambda: cenas.puncao(self.croqui, self.h_laje.value()), "Seção")
        self.furos = QTableWidget(0, 4)
        self.furos.setObjectName("tabelaFurosPuncao")
        self.furos.setHorizontalHeaderLabels(("xc (m)", "yc (m)", "Largura x (m)", "Altura y (m)"))
        self.furos.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.furos.verticalHeader().setVisible(False)
        self.furos.setMinimumHeight(110)
        mais_f, menos_f = QPushButton("+ abertura"), QPushButton("− abertura")
        mais_f.clicked.connect(self._linha_furo)
        menos_f.clicked.connect(self._tirar_furo)
        botoes_f = QWidget()
        lf = QHBoxLayout(botoes_f)
        lf.setContentsMargins(0, 0, 0, 0)
        lf.addWidget(mais_f)
        lf.addWidget(menos_f)
        lf.addStretch(1)
        nota_furos = QLabel("Centro da abertura em relação ao centroide do pilar (sistema do CalcPunc).")
        nota_furos.setWordWrap(True)
        nota_furos.setObjectName("textoSecundario")
        self.posicao = QComboBox()
        for chave in cp.POSICOES:
            self.posicao.addItem(pm.NOME_POSICAO[chave], chave)
        self.h_laje = _numero(0.08, 1.0, d.h_laje, 3, "m")
        self.cobrimento = _numero(0.01, 0.10, d.cobrimento, 3, "m")
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.rho_x = _numero(0.01, 5.0, d.rho_x, 3, "%")
        self.rho_y = _numero(0.01, 5.0, d.rho_y, 3, "%")
        self.phi_flexao = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.phi_flexao.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.phi_flexao.setCurrentIndex(pm.BITOLAS_MM.index(d.phi_flexao))
        self.d_informado = QCheckBox("Informar dx e dy (senão, pela regra do CalcPunc)")
        self.dx = _numero(0.02, 1.0, 0.16, 3, "m")
        self.dy = _numero(0.02, 1.0, 0.15, 3, "m")
        for w in (self.dx, self.dy):
            w.setEnabled(False)
            self.d_informado.toggled.connect(w.setEnabled)
        self.com_positiva = QCheckBox("Armadura positiva (colapso progressivo, 19.5.4)")
        self.pos_phi = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.pos_phi.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.pos_phi.setCurrentIndex(pm.BITOLAS_MM.index(10.0))
        self.pos_s = _numero(0.05, 0.50, 0.15, 3, "m")
        for w in (self.pos_phi, self.pos_s):
            w.setEnabled(False)
            self.com_positiva.toggled.connect(w.setEnabled)
        self.armadura = QComboBox()
        self.armadura.addItems(cp.ARMADURAS)
        self.phi = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.phi.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.phi.setCurrentIndex(pm.BITOLAS_MM.index(d.phi))
        self.fyk = _numero(250.0, 600.0, d.fyk, 0, "MPa")
        self.gama_f = _numero(1.0, 2.0, d.gama_f, 2)
        self.gama_f.setToolTip("γf das ações (NBR 8681); 1,0 quando os esforços já são de cálculo")
        self.cargas = QTableWidget(0, 4)
        self.cargas.setObjectName("tabelaCargasPuncao")
        self.cargas.setHorizontalHeaderLabels(
            ("Nome", f"F ({self.u_forca})", f"F·ex ({self.u_momento})", f"F·ey ({self.u_momento})"))
        self.cargas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.cargas.verticalHeader().setVisible(False)
        self.cargas.setMinimumHeight(150)
        for c in d.carregamentos:
            self._linha_carga(c)
        mais, menos = QPushButton("+ carregamento"), QPushButton("− carregamento")
        mais.clicked.connect(lambda: self._linha_carga(cp.CarregamentoPuncao(f"C{self.cargas.rowCount() + 1}")))
        menos.clicked.connect(self._tirar_carga)
        botoes = QWidget()
        lb = QHBoxLayout(botoes)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(mais)
        lb.addWidget(menos)
        lb.addStretch(1)

        secao = secao_formulario

        nota_cargas = QLabel("Esforços CARACTERÍSTICOS no pilar, como no CalcPunc (γf acima). F·ex desloca a reação "
                             "ao longo de x; F·ey, ao longo de y. Na borda e no canto, positivo para dentro da laje.")
        nota_cargas.setWordWrap(True)
        nota_cargas.setObjectName("textoSecundario")
        self.secoes = {
            "Pilar": secao("Pilar", "⬡", (("Nome", self.nome), ("Forma", self.forma), ("b (ao longo de x)", self.b),
                                          ("h (ao longo de y)", self.h), ("Diâmetro", self.diametro),
                                          ("Aba tx", self.tx), ("Aba ty", self.ty),
                                          ("Reentrância", self.orientacao), ("Espessura da alma", self.esp_alma),
                                          ("Espessura das abas", self.esp_abas), ("Boca do U", self.lado),
                                          ("Posição", self.posicao), (None, self.quadro))),
            "Laje": secao("Laje", "▭", (("Espessura h", self.h_laje), ("Cobrimento", self.cobrimento),
                                        ("fck", self.fck), ("ρx (flexão)", self.rho_x), ("ρy (flexão)", self.rho_y),
                                        ("Ø do negativo", self.phi_flexao), (None, self.d_informado),
                                        ("dx", self.dx), ("dy", self.dy), (None, self.com_positiva),
                                        ("Ø positiva (x e y)", self.pos_phi), ("Espaçamento", self.pos_s))),
            "Aberturas na laje": secao("Aberturas na laje", "▢", ((None, self.furos), (None, botoes_f),
                                                                  (None, nota_furos))),
            "Armadura de punção": secao("Armadura de punção", "▦", (("Tipo", self.armadura), ("Bitola", self.phi),
                                                                    ("fyk", self.fyk))),
            "Esforços": secao("Esforços", "↧", (("γf", self.gama_f), (None, self.cargas), (None, botoes),
                                                (None, nota_cargas)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        # JA.14 (20/12/2026, notebook): a janela é montada de fora para dentro (janela → corpo → divisor → rolagem →
        # entrada) antes de encher. De dentro para fora, cada nível pendurava a árvore inteira já cheia no de cima e o
        # Qt refazia fonte, paleta e estilo de todos os filhos a cada vez
        cabecalho = CabecalhoFerramenta("Calculadora de punção")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de punção", documentos=lambda: [self.documento] if self.documento is not None else []).no_cabecalho(cabecalho)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        corpo = QWidget()
        raiz.addWidget(corpo, 1)
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · motor do PunçãoCalc (NBR 6118, 19.5), o "
                               "mesmo da punção do modelo", f"m · {self.u_forca} · {self.u_momento}"))
        self.divisor = QSplitter()
        cc.addWidget(self.divisor, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(440)
        direita = QWidget()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([520, 1080])
        self.divisor.setHandleWidth(10)
        entrada = QWidget()
        rolagem.setWidget(entrada)
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("tabelaResumoPuncao")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Resistente", "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.mensagens = QListWidget()
        self.mensagens.setWordWrap(True)
        resumo = QWidget()
        rc = QVBoxLayout(resumo)
        self.cabecalho_resumo = QLabel()
        self.cabecalho_resumo.setWordWrap(True)
        rc.addWidget(self.cabecalho_resumo)
        rc.addWidget(self.tabela, 3)
        rc.addWidget(QLabel("Erros, alertas e notas do CalcPunc"))
        rc.addWidget(self.mensagens, 1)
        self.memoria = QPlainTextEdit()
        self.memoria.setReadOnly(True)
        self.memoria.setFont(QFont("Consolas", 10))
        self.vista = None
        self.aba_desenho = QWidget()
        self._lugar_desenho = QVBoxLayout(self.aba_desenho)
        self._lugar_desenho.setContentsMargins(0, 0, 0, 0)
        self.abas = QTabWidget()
        self.abas.addTab(resumo, "Resumo")
        self.abas.addTab(self.memoria, "Memória")
        self.abas.addTab(self.aba_desenho, "Detalhe")

        ld.addWidget(self.abas, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        for w in entrada.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.cargas.itemChanged.connect(self._entrada_mudou)
        self.furos.itemChanged.connect(self._entrada_mudou)
        self.furos.itemChanged.connect(self._atualizar_croqui)
        self.nome.textEdited.connect(self._entrada_mudou)
        self.forma.currentIndexChanged.connect(self._forma)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._atualizar_croqui)
        for w in (self.forma, self.orientacao, self.lado, self.posicao):
            w.currentIndexChanged.connect(self._atualizar_croqui)
        self._forma()
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        aplicar_estilo(self)

    # ------------------------------------------------------------------------------------------------- entrada
    def _linha_furo(self) -> None:
        i = self.furos.rowCount()
        self.furos.insertRow(i)
        for j, v in enumerate((0.60, 0.0, 0.20, 0.20)):
            self.furos.setItem(i, j, QTableWidgetItem(un.formatar_numero(v, 2)))
        self._entrada_mudou()
        self._atualizar_croqui()

    def _tirar_furo(self) -> None:
        if self.furos.rowCount():
            self.furos.removeRow(self.furos.rowCount() - 1)
            self._entrada_mudou()
            self._atualizar_croqui()

    def _aberturas(self) -> list[tuple[float, float, float, float]]:
        saida = []
        for i in range(self.furos.rowCount()):
            try:
                saida.append(tuple(un.ler_numero((self.furos.item(i, j).text() if self.furos.item(i, j) else "")
                                                 .strip()) for j in range(4)))
            except ValueError as erro:
                raise ValueError(f"abertura da linha {i + 1}: {erro}") from erro
        return saida

    def _forma(self, *_args) -> None:
        """Mostra só os campos da forma escolhida (P.12b8); circular fica interno, como no CalcPunc."""
        forma = self.forma.currentText()
        circular = forma == "Circular"
        form = self.secoes["Pilar"].findChild(QFormLayout)
        visiveis = {self.b: not circular, self.h: not circular, self.diametro: circular,
                    self.tx: forma == "Em L", self.ty: forma == "Em L", self.orientacao: forma == "Em L",
                    self.esp_alma: forma in ("Em U", "Em T"), self.esp_abas: forma in ("Em U", "Em T"),
                    self.lado: forma in ("Em U", "Em T")}
        for w, ver in visiveis.items():
            form.setRowVisible(w, ver)
        rotulo_abas = form.labelForField(self.esp_abas)
        rotulo_lado = form.labelForField(self.lado)
        if rotulo_abas is not None:
            rotulo_abas.setText("Espessura da mesa" if forma == "Em T" else "Espessura das abas")
        if rotulo_lado is not None:
            rotulo_lado.setText("Mesa do T" if forma == "Em T" else "Boca do U")
        self.esp_abas.setToolTip("Mesa do T" if forma == "Em T" else "As duas abas do U, iguais")
        if circular:
            self.posicao.setCurrentIndex(0)
        self.posicao.setEnabled(not circular)
        self._atualizar_croqui()

    def _atualizar_croqui(self, *_args) -> None:
        if not hasattr(self, "croqui"):
            return
        try:
            d = self.dados(com_tabelas=False)
            try:
                furos = self._aberturas()
            except ValueError:
                furos = []
            self.croqui.definir(cp.contorno_da_secao(d), pm.POSICOES[d.posicao], furos=furos)
        except ValueError as erro:
            self.croqui.definir([], frozenset(), f"⚠ {erro}")

    def _linha_carga(self, c: cp.CarregamentoPuncao) -> None:
        i = self.cargas.rowCount()
        self.cargas.insertRow(i)
        valores = (c.nome, un.de_interna(c.f, "forca", self.u_forca),
                   un.de_interna(c.m_dir_x, "momento", self.u_momento),
                   un.de_interna(c.m_dir_y, "momento", self.u_momento))
        for j, v in enumerate(valores):
            texto = v if j == 0 else un.formatar_numero(v, 2)
            self.cargas.setItem(i, j, QTableWidgetItem(texto))

    def _tirar_carga(self) -> None:
        if self.cargas.rowCount() > 1:
            self.cargas.removeRow(self.cargas.rowCount() - 1)
            self._entrada_mudou()

    def _entrada_mudou(self, *_args) -> None:
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def _carregamentos(self) -> list[cp.CarregamentoPuncao]:
        saida = []
        for i in range(self.cargas.rowCount()):
            texto = [(self.cargas.item(i, j).text() if self.cargas.item(i, j) else "").strip() for j in range(4)]
            try:
                f, mx, my = (un.ler_numero(t or "0") for t in texto[1:])
            except ValueError as erro:
                raise ValueError(f"carregamento da linha {i + 1}: {erro}") from erro
            saida.append(cp.CarregamentoPuncao(texto[0] or f"C{i + 1}", un.para_interna(f, "forca", self.u_forca),
                                               un.para_interna(mx, "momento", self.u_momento),
                                               un.para_interna(my, "momento", self.u_momento)))
        return saida

    def dados(self, com_tabelas: bool = True) -> cp.DadosPuncaoIsolada:
        """Os dados digitados; `com_tabelas=False` deixa de fora aberturas e carregamentos (croqui da seção)."""
        forma = self.forma.currentText()
        circ, em_l = forma == "Circular", forma == "Em L"
        u_t = forma[-1] if forma in ("Em U", "Em T") else None
        return cp.DadosPuncaoIsolada(
            nome=self.nome.text().strip() or "P1", b=self.b.value(), h=self.h.value(),
            diametro=self.diametro.value() if circ else None, posicao=self.posicao.currentData(),
            tx=self.tx.value() if em_l else None,
            ty=self.ty.value() if em_l else None, orientacao=self.orientacao.currentText(),
            forma=u_t, esp_alma=self.esp_alma.value(), esp_abas=self.esp_abas.value(), lado=self.lado.currentData(),
            furos=self._aberturas() if com_tabelas else [],
            h_laje=self.h_laje.value(), cobrimento=self.cobrimento.value(), fck=self.fck.value(),
            rho_x=self.rho_x.value(), rho_y=self.rho_y.value(), phi_flexao=self.phi_flexao.currentData(),
            dx=self.dx.value() if self.d_informado.isChecked() else None,
            dy=self.dy.value() if self.d_informado.isChecked() else None,
            pos_phi=self.pos_phi.currentData() if self.com_positiva.isChecked() else None,
            pos_s=self.pos_s.value() if self.com_positiva.isChecked() else None,
            armadura=self.armadura.currentText(), phi=self.phi.currentData(), gama_f=self.gama_f.value(),
            fyk=self.fyk.value(),
            carregamentos=self._carregamentos() if com_tabelas else [cp.CarregamentoPuncao()])

    # ------------------------------------------------------------------------------------------------- cálculo
    def calcular(self) -> bool:
        from estructo.puncao.calcpunc import relatorio_texto as rt
        try:
            pp = cp.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self._limpar_resultado(str(erro))
            return False
        self.erro.setText("")
        self.resultado = pp
        r = pp.resultado
        dx, dy = pp.entrada.laje.dx, pp.entrada.laje.d_y
        self.cabecalho_resumo.setText(
            f"{pp.nome}: {pm.NOME_POSICAO[pp.posicao].lower()}; laje h = {un.formatar_numero(pp.entrada.laje.h, 1)} cm, "
            f"dx = {un.formatar_numero(dx, 2)} cm, dy = {un.formatar_numero(dy, 2)} cm, d = "
            f"{un.formatar_numero(r.d, 2)} cm; ρ = {un.formatar_numero(100 * r.rho, 3)} %; τRd1 = {_mpa(r.tau_rd1)}, "
            f"τRd2 = {_mpa(r.tau_rd2)}.")
        linhas = linhas_resumo(pp)
        self.tabela.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = tema.tokens()["vermelho"]
        for i, linha in enumerate(linhas):
            for j, texto in enumerate(linha):
                item = QTableWidgetItem(texto)
                if j == 3 and texto == "Não atende":
                    from PySide6.QtGui import QColor
                    item.setForeground(QColor(ruim))
                self.tabela.setItem(i, j, item)
        self.mensagens.clear()
        for prefixo, lista in (("Erro", r.erros), ("Alerta", r.alertas), ("Nota", r.notas)):
            for m in lista:
                self.mensagens.addItem(f"{prefixo}: {m}")
        if self.mensagens.count() == 0:
            self.mensagens.addItem("Sem erros nem alertas.")
        try:
            self.memoria.setPlainText(rt.relatorio(r))
        except (ValueError, KeyError, ZeroDivisionError, StopIteration) as erro:
            self.memoria.setPlainText(f"Memória indisponível: {erro}")
        self._desenhar(pp)
        texto = ("punção atendida" if pp.ok else
                 "não atende: " + ("; ".join(pp.erros) or "τSd > τRd em algum contorno"))
        self.estado.definir(ATUALIZADO, texto, nao_atende=not pp.ok)
        return True

    def _limpar_resultado(self, motivo: str) -> None:
        """P.12b8: sem cálculo válido, a direita não mostra o resultado anterior como se fosse destes dados."""
        self.resultado = None
        self.cabecalho_resumo.setText("Sem resultado para os dados atuais.")
        self.tabela.setRowCount(0)
        self.mensagens.clear()
        self.mensagens.addItem(f"Erro: {motivo}")
        self.memoria.setPlainText("")
        if self.vista is not None:
            self.vista.setParent(None)
            self.vista.deleteLater()
        self.documento = None
        self.vista = QLabel("Detalhe indisponível: corrija os dados e clique em Calcular (F5).")
        self.vista.setWordWrap(True)
        self._lugar_desenho.addWidget(self.vista)

    def _desenhar(self, pp) -> None:
        from estructo.aplicacoes import puncao_desenho as pd
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        if self.vista is not None:
            self.vista.setParent(None)
            self.vista.deleteLater()
            self.vista = None
        try:
            self.documento = pd.documento(pp, ESCALA)
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            self.documento = None
            aviso = QLabel(f"Detalhe indisponível: {erro}")
            aviso.setWordWrap(True)
            self.vista = aviso
            self._lugar_desenho.addWidget(aviso)
            return
        self.vista = VistaDocumento(self.documento)
        self._lugar_desenho.addWidget(self.vista)
        self.vista.enquadrar()
