"""U.12f1: calculadora de seção à flexão composta oblíqua (aba Calculadora, botão `calculadora.secao_obliqua`).

Pedido do Eng. Rodrigo de 13/11/2026 (telas da seção oblíqua do TQS como referência de conteúdo): materiais, seção
retangular, circular, em L, em U ou vazada (U.10b2c) com as barras por número ou por tabela de coordenadas, desenho da seção com as barras
numeradas e, à direita, o visualizador do pilar (U.12: superfície 3D, curvas Mx-My e N-M, seção no ELU) com a
solicitação dada. Campos aplicam na hora (sem "Aplicar"); o visualizador é refeito um instante depois da última
mudança. Sem cálculo aqui: a seção sai de `estructo.pilares.secao_avulsa` e o ELU do núcleo de seção.
"""
from __future__ import annotations

import html
import math

import shiboken6

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as u
from estructo.pilares import secao_avulsa as sa
from estructo_ui.entrada import CampoNumerico
from estructo_ui.ferramenta_isolada import (
    botao_calcular, marcar_desatualizado,
    ATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, Rodape, SecaoRecolhivel, ajustar_tabelas,
    aplicar_estilo, cartao)
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.janelas.cenas_calculadoras import secao_avulsa
from estructo_ui.janelas.esquema_3d import ComEsquema3D, QuadroEsquema

CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
BITOLAS_L = (10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)
BITOLAS_T = (5.0, 6.3, 8.0, 10.0, 12.5)
FORMAS = (("retangular", "Retangular"), ("circular", "Circular"), ("L", "Em L"), ("U", "Em U"), ("vazada", "Vazada"))
ATRASO_MS = 350


def _n(v: float, casas: int = 2) -> str:
    if not math.isfinite(v):
        return "∞"
    if round(v, casas) == 0:
        v = 0.0
    return f"{v:.{casas}f}".replace(".", ",")


def _combo(nome, opcoes, atual, rotulos=None) -> QComboBox:
    c = QComboBox()
    c.setObjectName(nome)
    for i, o in enumerate(opcoes):
        c.addItem(rotulos[i] if rotulos else f"{o:g}".replace(".", ","), o)
    c.setCurrentIndex(list(opcoes).index(atual))
    return c


class DesenhoSecao(ComEsquema3D, QWidget):
    """Contorno da seção com as barras numeradas (na ordem da tabela) e a cota da largura; fundo do tema."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("desenhoSecaoObliqua")
        self.setMinimumSize(260, 240)
        self.secao = None

    def definir(self, secao) -> None:
        self.secao = secao
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802 (Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_janela))
        s = self.secao
        if s is None:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Seção inválida")
            return
        pts = [tuple(v) for c in s.contornos for v in c]
        xmin, xmax = min(x for x, _ in pts), max(x for x, _ in pts)
        ymin, ymax = min(y for _, y in pts), max(y for _, y in pts)
        margem = 28.0
        esc = min((self.width() - 2 * margem) / (xmax - xmin), (self.height() - 2 * margem - 18) / (ymax - ymin))
        cx, cy = self.width() / 2.0, (self.height() - 18) / 2.0

        def tela(x, y):
            return QPointF(cx + x * esc, cy - y * esc)

        p.setPen(QPen(QColor(CORES.texto), 1.4))
        p.setBrush(QColor(CORES.fundo_campo))
        for c in s.contornos:
            p.drawPolygon([tela(float(x), float(y)) for x, y in c])
        p.setBrush(QColor(CORES.fundo_janela))                    # furos da seção vazada (U.10b2c)
        for c in s.furos:
            p.drawPolygon([tela(float(x), float(y)) for x, y in c])
        p.setBrush(QColor(CORES.petroleo))
        for k, b in enumerate(s.barras, start=1):
            r = max(2.5, b.bitola_mm / 2000.0 * esc)
            q = tela(b.x, b.y)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(q, r, r)
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(QRectF(q.x() + r, q.y() - r - 12, 24, 12), Qt.AlignmentFlag.AlignLeft, str(k))
        y_cota = cy + (ymax - ymin) / 2.0 * esc + 14
        a, b_ = tela(xmin, 0).x(), tela(xmax, 0).x()
        p.setPen(QPen(QColor(CORES.texto), 1.0))
        p.drawLine(QPointF(a, y_cota), QPointF(b_, y_cota))
        for x in (a, b_):
            p.drawLine(QPointF(x, y_cota - 4), QPointF(x, y_cota + 4))
        p.drawText(QRectF(a, y_cota + 2, b_ - a, 16), Qt.AlignmentFlag.AlignCenter,
                   f"{_n((xmax - xmin) * 100, 0)} cm")


class JanelaSecaoObliqua(QDialog):
    def __init__(self, pai: QWidget | None = None, perfil: str | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSecaoObliqua")
        self.setWindowTitle("Seção submetida à flexão composta oblíqua")
        aplicar_estilo(self, so_folha=True)     # JA.27: a folha antes dos filhos (no fim, repolia a árvore inteira)
        self.secao = None
        self.erro: str | None = None
        self.visualizador = None
        self._perfil = perfil
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.atualizar_interacao)

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda *_: self._entrada_mudou())
            return c

        d0 = sa.DadosSecaoAvulsa()
        self.fck = _combo("fck", CLASSES, 30)
        self.gama_c = campo("gamaC", "adimensional", d0.gama_c, minimo=1.0, maximo=3.0)
        self.fyk = campo("fyk", "resistencia", d0.fyk, minimo=250.0, maximo=600.0)
        self.gama_s = campo("gamaS", "adimensional", d0.gama_s, minimo=1.0, maximo=2.0)
        self.forma = _combo("forma", tuple(k for k, _ in FORMAS), "retangular", rotulos=[t for _, t in FORMAS])
        self.b = campo("b", "dimensao_secao", d0.b, minimo=0.10, maximo=3.0)
        self.h = campo("h", "dimensao_secao", d0.h, minimo=0.10, maximo=5.0)
        self.diametro = campo("diametro", "dimensao_secao", d0.diametro, minimo=0.15, maximo=3.0)
        self.esp_x = campo("espX", "dimensao_secao", d0.esp_x, minimo=0.10, maximo=2.0)
        self.esp_y = campo("espY", "dimensao_secao", d0.esp_y, minimo=0.10, maximo=2.0)
        self.espacamento = QSpinBox()
        self.espacamento.setObjectName("espacamento")
        self.espacamento.setRange(0, 400)
        self.espacamento.setSingleStep(25)
        self.espacamento.setSpecialValueText("mín(2·bmín; 400)")
        self.espacamento.setSuffix(" mm")
        self.espacamento.valueChanged.connect(lambda *_: self._entrada_mudou())
        self.cobrimento = campo("cobrimento", "dimensao_secao", d0.cobrimento, minimo=0.015, maximo=0.10)
        self.bitola = _combo("bitola", BITOLAS_L, d0.bitola_mm)
        self.estribo = _combo("estribo", BITOLAS_T, d0.estribo_mm)
        self.nx, self.ny, self.nb = QSpinBox(), QSpinBox(), QSpinBox()
        for w, nome, (mi, ma, v) in ((self.nx, "nx", (2, 20, d0.nx)), (self.ny, "ny", (2, 30, d0.ny)),
                                     (self.nb, "nb", (6, 60, d0.n_barras))):
            w.setObjectName(nome)
            w.setRange(mi, ma)
            w.setValue(v)
            w.valueChanged.connect(lambda *_: self._entrada_mudou())
        self.usar_tabela = QCheckBox("Barras pela tabela de coordenadas")
        self.usar_tabela.setObjectName("usarTabela")
        self.tabela = QTableWidget(0, 3)
        self.tabela.setObjectName("tabelaBarras")
        self.tabela.setHorizontalHeaderLabels(["x (cm)", "y (cm)", "φ (mm)"])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.setMinimumHeight(140)
        self.copiar = QPushButton("Copiar as barras por número para a tabela")
        self.copiar.setObjectName("copiarParaTabela")
        self.copiar.clicked.connect(self.copiar_para_tabela)
        self.mais = QPushButton("+ barra")
        self.menos = QPushButton("− barra")
        self.mais.clicked.connect(lambda: self._linha_tabela(0.0, 0.0, float(self.bitola.currentData())))
        self.menos.clicked.connect(self._tirar_linha)
        self.nsd = campo("nsd", "forca", 1000.0)
        self.msdx = campo("msdx", "momento", 50.0)
        self.msdy = campo("msdy", "momento", 0.0)
        for c in (self.fck, self.forma, self.bitola, self.estribo):
            c.currentIndexChanged.connect(lambda *_: self._entrada_mudou())
        self.usar_tabela.toggled.connect(lambda *_: self._entrada_mudou())
        self.tabela.itemChanged.connect(lambda *_: self._entrada_mudou())

        # P.12d4: padrão visual das ferramentas isoladas (cabeçalho, seções recolhíveis, abas grandes, estado)
        # JA.27 (20/12/2026, notebook: 1ª abertura ~0,8–1,0 s, 0,37 s só no `setWidget` da rolagem): a janela é montada
        # de fora para dentro (janela → corpo → divisor → rolagem → formulário) antes de encher, como no JA.14. De
        # dentro para fora, cada nível pendurava a árvore já cheia no de cima e o Qt refazia fonte, paleta e estilo
        # de todos os filhos a cada vez
        cabecalho = CabecalhoFerramenta("Seção à flexão composta oblíqua")
        self.calcular_bt = botao_calcular(self.recalcular)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Seção à flexão composta oblíqua",
                                     documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        unidades = " · ".join(u.unidade_de_apresentacao(g, perfil) for g in ("dimensao_secao", "forca", "momento"))
        self.faixa_estado = FaixaEstado()
        rodape = Rodape()
        rodape.adicionar(self.faixa_estado, 1)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(0)
        caixa.addWidget(cabecalho)
        corpo = QWidget()
        caixa.addWidget(corpo, 1)
        caixa.addWidget(rodape)
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Seção avulsa · não lê o modelo nem o pórtico", unidades))
        divisor = QSplitter()
        cc.addWidget(divisor, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setMinimumWidth(420)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # 06/12/2026 (Eng. Rodrigo): abrir ou recolher uma seção não muda a largura dos quadros (a barra de rolagem
        # que aparecia e sumia comia 10 px da coluna)
        rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasSecaoObliqua")
        divisor.addWidget(rolagem)
        divisor.addWidget(self.abas)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([460, 1040])
        divisor.setHandleWidth(10)
        form = QWidget()
        rolagem.setWidget(form)
        coluna = QVBoxLayout(form)
        coluna.setContentsMargins(0, 0, 6, 0)
        coluna.setSpacing(10)

        def forma_(linhas):
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                f.addRow(rot, w)
            return f

        g_mat = SecaoRecolhivel("Materiais (concreto e aço)", simbolo="▦")
        g_mat.layout_conteudo.addLayout(forma_((("fck (MPa)", self.fck), ("γc", self.gama_c), ("fyk", self.fyk),
                                                ("γs", self.gama_s))))
        g_sec = SecaoRecolhivel("Seção transversal e armaduras", simbolo="⬡")
        self.form_secao = forma_((("Seção", self.forma), ("b (em x)", self.b), ("h (em y)", self.h),
                                  ("Diâmetro", self.diametro), ("Espessura em x (pernas em y)", self.esp_x),
                                  ("Espessura em y (pernas em x)", self.esp_y), ("Cobrimento", self.cobrimento),
                                  ("Ø longitudinal (mm)", self.bitola), ("Ø estribo (mm)", self.estribo),
                                  ("Barras por face em x", self.nx), ("Barras por face em y", self.ny),
                                  ("Número de barras", self.nb), ("Eixos de barras a até", self.espacamento)))
        botoes = QHBoxLayout()
        botoes.addWidget(self.mais)
        botoes.addWidget(self.menos)
        self.form_secao.addRow(self.usar_tabela)
        self.form_secao.addRow(self.tabela)
        self.form_secao.addRow(botoes)
        self._linha_botoes = botoes
        self.form_secao.addRow(self.copiar)
        g_sec.layout_conteudo.addLayout(self.form_secao)
        g_sol = SecaoRecolhivel("Solicitação de cálculo (ELU)", simbolo="⤓")
        g_sol.layout_conteudo.addLayout(forma_((("Nsd (+ compressão)", self.nsd), ("Msd,x", self.msdx),
                                                ("Msd,y", self.msdy))))
        self.desenho = DesenhoSecao()
        self.saida = QLabel()
        self.saida.setObjectName("resumoSecaoObliqua")
        self.saida.setWordWrap(True)
        self.saida.setTextFormat(Qt.TextFormat.RichText)
        nota = QLabel("Esforços de cálculo já majorados; a 2ª ordem é do usuário. My > 0 comprime o lado +x e Mx > 0 "
                      "o lado −y. Coordenadas da tabela a partir do centroide (o centro na retangular, na circular e "
                      "na vazada).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        g_sol.layout_conteudo.addWidget(nota)
        caixa_secao = QWidget()
        cs_ = QVBoxLayout(caixa_secao)
        cs_.setContentsMargins(0, 0, 0, 0)
        # P.12f2: abre na seção, que numera as barras da tabela; o 3D cotado fica no outro botão
        cs_.addWidget(QuadroEsquema(self.desenho, lambda: secao_avulsa(self.desenho.secao), "Seção", abrir_3d=False))
        cs_.addWidget(self.saida)
        for w in (g_mat, g_sec, g_sol, cartao(caixa_secao, "Seção e resultado")):
            coluna.addWidget(w)
        coluna.addStretch(1)
        self.direita = QWidget()
        self._caixa_direita = QVBoxLayout(self.direita)
        self._caixa_direita.setContentsMargins(0, 0, 0, 0)
        self.abas.addTab(self.direita, "∧  ELU — Curva resistente e 3D")
        # JA.29 (20/12/2026): as abas N, M, 1/r (pyqtgraph) e ELS nascem vazias e são montadas na 1ª vez que aparecem
        # (no notebook, ~0,25 s da 1ª abertura iam nelas); `diagrama` e `servico` ficam None até lá, como antes
        self.diagrama = None
        self.servico = None
        self._paineis_adiados: dict[int, object] = {}
        for indice, (montar, titulo) in enumerate(((self._painel_nm1r, "⌒  ELU — Diagrama N, M, 1/r"),
                                                   (self._painel_servico, "▤  ELS — Tensões nas armaduras")), start=1):
            pagina = QWidget()
            caixa_pagina = QVBoxLayout(pagina)
            caixa_pagina.setContentsMargins(0, 0, 0, 0)
            self.abas.addTab(pagina, titulo)
            self._paineis_adiados[indice] = (montar, caixa_pagina)
        self.abas.currentChanged.connect(self._montar_aba)      # antes das contas das abas, que leem os widgets
        self.abas.currentChanged.connect(lambda _i: self.atualizar_servico())
        self.abas.currentChanged.connect(lambda _i: self.atualizar_nm1r())
        self.resize(1500, 900)
        ajustar_tabelas(self)
        self.recalcular()                        # o visualizador vem pelo temporizador (a superfície leva um tempo)

    def _montar_aba(self, indice: int) -> None:
        """JA.29: monta o painel da aba na 1ª vez que ela aparece."""
        adiado = self._paineis_adiados.pop(indice, None)
        if adiado is None:
            return
        montar, caixa = adiado
        painel = montar(self._perfil)
        caixa.addWidget(painel)
        ajustar_tabelas(painel)

    # --- U.12f2: diagrama N, M, 1/r --------------------------------------------------------------------------------
    def _painel_nm1r(self, perfil) -> QWidget:
        import pyqtgraph as pg

        from estructo_ui.pilares import curvas  # noqa: F401 (tema do pyqtgraph)
        w = QWidget()
        col = QVBoxLayout(w)
        linha = QHBoxLayout()
        self.direcao_nm1r = _combo("direcaoNM1R", ("x", "y"), "x",
                                   rotulos=["Diagrama em x: Mx × (1/r)x", "Diagrama em y: My × (1/r)y"])
        self.gama_f3 = CampoNumerico("adimensional", 1.1, unidade=u.unidade_de_apresentacao("adimensional", perfil),
                                     minimo=1.0, maximo=1.5)
        self.gama_f3.setObjectName("gamaF3")
        self.direcao_nm1r.currentIndexChanged.connect(lambda _i: self.atualizar_nm1r())
        self.gama_f3.valorAlterado.connect(lambda _v: self.atualizar_nm1r())
        linha.addWidget(self.direcao_nm1r)
        linha.addWidget(QLabel("γf3"))
        linha.addWidget(self.gama_f3)
        linha.addStretch(1)
        col.addLayout(linha)
        self.grafico_nm1r = pg.PlotWidget()
        self.grafico_nm1r.setObjectName("graficoNM1R")
        self.grafico_nm1r.showGrid(x=True, y=True, alpha=0.18)
        self.grafico_nm1r.setMenuEnabled(False)
        self.grafico_nm1r.getPlotItem().hideButtons()
        self.grafico_nm1r.addLegend(offset=(-10, -40))     # embaixo à direita: os valores ficam livres
        col.addWidget(self.grafico_nm1r, 1)
        self.texto_nm1r = QLabel()
        self.texto_nm1r.setObjectName("textoNM1R")
        self.texto_nm1r.setWordWrap(True)
        self.texto_nm1r.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(self.texto_nm1r)
        nota = QLabel("15.3.1 (Figura 15.1): curva com 0,85·fcd e N = Nsd (ELU), curva com 1,10·fcd e N = Nsd/γf3 "
                      "(2ª ordem; hipótese da D-223) e a reta secante até o ponto B, em MRd/γf3: "
                      "(EI)sec = (MRd/γf3)/(1/r)B e κ = (EI)sec/(Ac·h²·fcd).")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        col.addWidget(nota)
        return w

    def atualizar_nm1r(self) -> None:
        """Refaz o diagrama N, M, 1/r (só com a aba à vista; a conta leva um instante)."""
        if not hasattr(self, "abas") or self.abas.currentIndex() != 1:
            return
        self._montar_aba(1)
        import pyqtgraph as pg
        g = self.grafico_nm1r
        g.clear()
        self.diagrama = None
        sol, gf3 = self.solicitacao(), self.gama_f3.valor()
        if self.secao is None or sol is None or gf3 is None:
            self.texto_nm1r.setText(f"<span style='color:{CORES.vermelho}'>Seção ou Nsd inválido.</span>")
            return
        direcao = self.direcao_nm1r.currentData()
        try:
            d = sa.diagrama_nm1r(self.secao, sol[0], direcao, gf3)
        except ValueError as e:
            self.texto_nm1r.setText(f"<span style='color:{CORES.vermelho}'>{html.escape(str(e))}</span>")
            return
        self.diagrama = d
        um, uf = u.unidade_de_apresentacao("momento", self._perfil), u.unidade_de_apresentacao("forca", self._perfil)
        km = u.grandeza("momento").fator(um)
        rot_m = "Mx" if direcao == "x" else "My"
        g.setLabel("bottom", f"(1/r){direcao} (1/m)")
        g.setLabel("left", f"{rot_m} ({um})")
        r = d.rigidez
        # TQS-like (pedido de 13/11/2026 22h02): valores exatos dos pontos no gráfico, nos eixos e nas pontas
        curva_2a = list(d.curva_2a)
        if r is not None:                          # 2ª ordem até o ponto B (MRd/γf3), como na Figura 15.1
            curva_2a = [p for p in curva_2a if p[0] < r.curvatura_b] + [(r.curvatura_b, r.ponto_b.momento)]
        for curva, cor, nome in ((d.curva_elu, CORES.petroleo, "0,85·fcd (ELU), N = Nsd"),
                                 (curva_2a, CORES.marinho, "1,10·fcd (2ª ordem), N = Nsd/γf3")):
            if curva:
                k, m = zip(*curva)
                g.plot(list(k), [v / km for v in m], pen=pg.mkPen(cor, width=2.4), name=nome)
        partes = [f"Nsd = {_n(d.n / u.grandeza('forca').fator(uf))} {uf}; MRd = {_n(d.m_rd / km)} {um}"]
        self.rotulos_nm1r = []

        def rotulo(texto, x, y, cor, ancora):
            t = pg.TextItem(texto, color=cor, anchor=ancora)
            t.setPos(x, y)
            g.addItem(t)
            self.rotulos_nm1r.append(texto)

        def guia(x, y, cor):                         # tracejado do ponto aos dois eixos, com os valores
            g.plot([0.0, x, x], [y, y, 0.0], pen=pg.mkPen(cor, width=1, style=Qt.PenStyle.DashLine))
            rotulo(_n(y), 0.0, y, cor, (1.05, 0.5))
            rotulo(_n(x, 6), x, 0.0, cor, (0.5, -0.15))

        k_max, m_max = 0.0, d.m_rd / km
        if d.curva_elu:
            k_u, m_u = d.curva_elu[-1][0], d.curva_elu[-1][1] / km
            guia(k_u, m_u, CORES.petroleo)
            rotulo("0,85fcd", k_u, m_u, CORES.petroleo, (0.0, 1.0))
            k_max, m_max = max(k_max, k_u), max(m_max, m_u)
        msd = self.solicitacao()
        msd = abs(msd[1] if direcao == "x" else msd[2]) / km if msd is not None else 0.0
        if r is not None:
            kb, mb = r.curvatura_b, r.ponto_b.momento / km
            guia(kb, mb, CORES.marinho)
            rotulo("1,10fcd", kb, mb, CORES.marinho, (0.0, 1.0))
            g.plot([kb], [mb], pen=None, symbol="o", symbolBrush=CORES.ambar, symbolSize=9)
            ei = r.ei_sec / u.grandeza("forca").fator(uf)
            ei_un = f"{uf}·m²"
            k_sec = max(k_max, kb, msd * kb / mb if msd > 0 else 0.0)
            k_sec = min(k_sec, 1.08 * max(m_max, mb, msd) * kb / mb)    # a secante não sai do quadro
            g.plot([0.0, k_sec], [0.0, mb * k_sec / kb], pen=pg.mkPen(CORES.texto, width=1.4), name="secante")
            rotulo(f"(EI)sec = {_n(ei, 1)} {ei_un}", 0.55 * kb, 0.55 * mb, CORES.texto, (-0.05, 0.0))
            if msd > 0.0:                            # Msd da solicitação na secante: (1/r) = Msd/(EI)sec
                guia(msd * kb / mb, msd, CORES.texto)
                rotulo("Msd", msd * kb / mb, msd, CORES.texto, (1.1, 1.0))
            k_max, m_max = max(k_max, k_sec), max(m_max, mb, msd)
            partes.append(f"MRd/γf3 = {_n(mb)} {um} em (1/r)B = {_n(kb, 6)} 1/m; (EI)sec = "
                          f"{_n(ei, 1)} {ei_un}; κ = {_n(r.kappa, 2)}")
        else:
            partes.append(f"Sem rigidez secante: {html.escape(d.porque)}")
        if k_max > 0.0 and m_max > 0.0:              # folga à esquerda e embaixo para os valores dos eixos
            g.setXRange(-0.14 * k_max, 1.10 * k_max, padding=0.0)
            g.setYRange(-0.10 * m_max, 1.12 * m_max, padding=0.0)
        else:
            g.autoRange(padding=0.06)
        self.texto_nm1r.setText("<br>".join(partes))

    # --- U.12f3: tensões em serviço (estádio II) ------------------------------------------------------------------
    def _painel_servico(self, perfil) -> QWidget:
        from estructo_ui.pilares.secao_tensoes import SecaoTensoes
        w = QWidget()
        col = QVBoxLayout(w)
        linha = QHBoxLayout()

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda _v: self.atualizar_servico())
            return c

        self.n_serv = campo("nServ", "forca", 700.0)
        self.mx_serv = campo("mxServ", "momento", 35.0)
        self.my_serv = campo("myServ", "momento", 0.0)
        for rot, c in (("N serviço", self.n_serv), ("Mx", self.mx_serv), ("My", self.my_serv)):
            linha.addWidget(QLabel(rot))
            linha.addWidget(c)
        linha.addStretch(1)
        col.addLayout(linha)
        meio = QSplitter()
        self.grafico_servico = SecaoTensoes()
        self.grafico_servico.info.setVisible(False)
        self.tabela_servico = QTableWidget(0, 5)
        self.tabela_servico.setObjectName("tabelaServico")
        self.tabela_servico.setHorizontalHeaderLabels(["Barra", "x (cm)", "y (cm)", "φ (mm)", "σs (MPa)"])
        self.tabela_servico.verticalHeader().setVisible(False)
        self.tabela_servico.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_servico.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        meio.addWidget(self.grafico_servico)
        meio.addWidget(self.tabela_servico)
        meio.setSizes([600, 380])
        col.addWidget(meio, 1)
        self.texto_servico = QLabel()
        self.texto_servico.setObjectName("textoServico")
        self.texto_servico.setWordWrap(True)
        self.texto_servico.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(self.texto_servico)
        nota = QLabel("Estádio II (17.3.3.2): concreto linear na compressão com Ec = Es/αe e sem tração, aço linear. "
                      "Esforços de serviço (combinação frequente para a fissuração, 11.8.3); a tensão da barra é a σsi "
                      "da 17.3.3.2. Mx > 0 comprime o lado −y, como na solicitação de cálculo.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        col.addWidget(nota)
        return w

    def atualizar_servico(self) -> None:
        """Refaz as tensões em serviço (só com a aba à vista)."""
        if not hasattr(self, "abas") or self.abas.currentIndex() != 2:
            return
        self._montar_aba(2)
        from dataclasses import replace

        from estructo.pilares import vista as vp
        self.servico = None
        self.tabela_servico.setRowCount(0)
        v = (self.n_serv.valor(), self.mx_serv.valor(), self.my_serv.valor())
        if self.secao is None or any(x is None for x in v):
            self.grafico_servico.mostrar(None)
            self.texto_servico.setText(f"<span style='color:{CORES.vermelho}'>Seção ou esforços inválidos.</span>")
            return
        n, mx, my = v
        r = sa.tensoes_servico(self.secao, n, -mx, my)          # Mx da tela → núcleo; αe = Es/Ecs (D-291)
        if not r.convergiu:
            self.grafico_servico.mostrar(None)
            self.texto_servico.setText(f"<span style='color:{CORES.vermelho}'>Sem equilíbrio no estádio II para "
                                       "esses esforços.</span>")
            return
        self.servico = r
        cena = replace(vp.cena_secao(r.secao, r.plano), linha_eps_c2=())
        self.grafico_servico.mostrar(cena, "Tensões no estádio II")
        for k, (b, sig) in enumerate(zip(r.secao.barras, r.sigma_barras), start=1):
            self.tabela_servico.insertRow(k - 1)
            for j, t in enumerate((str(k), _n(b.x * 100), _n(b.y * 100), f"{b.bitola_mm:g}".replace(".", ","),
                                   _n(sig, 1))):
                item = QTableWidgetItem(t)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela_servico.setItem(k - 1, j, item)
        trac = [x for x in r.sigma_barras if x < 0.0]
        partes = [(f"αe = Es/Ecs = {_n(r.alfa_e)}; "
                   f"σc,máx = {_n(r.sigma_c_max)} MPa; σs: de {_n(min(r.sigma_barras), 1)} a "
                   f"{_n(max(r.sigma_barras), 1)} MPa (− tração)")]
        partes.append(f"Maior tração: {_n(-min(trac), 1)} MPa" if trac else "Seção toda comprimida")
        if r.escoou:
            partes.append(f"<b style='color:{CORES.vermelho}'>Alguma barra chegou a fyd: os esforços não são de "
                          "serviço ou a seção não atende.</b>")
        self.texto_servico.setText("<br>".join(partes))

    # --- tabela ----------------------------------------------------------------------------------------------------
    def _linha_tabela(self, x: float, y: float, phi: float, recalcular: bool = True) -> None:
        self.tabela.blockSignals(True)
        k = self.tabela.rowCount()
        self.tabela.insertRow(k)
        for j, v in enumerate((_n(x * 100, 2), _n(y * 100, 2), f"{phi:g}".replace(".", ","))):
            self.tabela.setItem(k, j, QTableWidgetItem(v))
        self.tabela.blockSignals(False)
        if recalcular:
            self._entrada_mudou()

    def _tirar_linha(self) -> None:
        if self.tabela.rowCount():
            self.tabela.removeRow(self.tabela.rowCount() - 1)
            self._entrada_mudou()

    def copiar_para_tabela(self) -> None:
        """As barras geradas por número viram linhas da tabela (para editar uma a uma)."""
        d = self.dados(tabela=False)
        try:
            s = sa.montar_secao(d) if d is not None else None
        except ValueError:
            s = None
        if s is None:
            return
        self.tabela.blockSignals(True)
        self.tabela.setRowCount(0)
        self.tabela.blockSignals(False)
        for b in s.barras:
            self._linha_tabela(b.x, b.y, b.bitola_mm, recalcular=False)
        if self.usar_tabela.isChecked():
            self._entrada_mudou()
        else:
            self.usar_tabela.setChecked(True)            # o toggled marca desatualizado

    def _ler_tabela(self):
        linhas = []
        for k in range(self.tabela.rowCount()):
            try:
                x, y, phi = (float(self.tabela.item(k, j).text().replace(",", ".")) for j in range(3))
            except (AttributeError, ValueError):
                raise ValueError(f"linha {k + 1} da tabela incompleta") from None
            linhas.append((x / 100.0, y / 100.0, phi))
        if not linhas:
            raise ValueError("tabela de coordenadas vazia")
        return tuple(linhas)

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def dados(self, tabela: bool | None = None) -> sa.DadosSecaoAvulsa | None:
        """Os dados do formulário em m, mm e MPa, ou None se algum campo está inválido (ValueError da tabela sobe)."""
        campos = (self.gama_c, self.fyk, self.gama_s, self.b, self.h, self.diametro, self.cobrimento, self.esp_x,
                  self.esp_y)
        if any(c.valor() is None for c in campos):
            return None
        usar = self.usar_tabela.isChecked() if tabela is None else tabela
        return sa.DadosSecaoAvulsa(
            forma=self.forma.currentData(), b=self.b.valor(), h=self.h.valor(), diametro=self.diametro.valor(),
            cobrimento=self.cobrimento.valor(), estribo_mm=float(self.estribo.currentData()),
            bitola_mm=float(self.bitola.currentData()), nx=self.nx.value(), ny=self.ny.value(),
            n_barras=self.nb.value(), tabela=self._ler_tabela() if usar else None,
            fck=float(self.fck.currentData()), gama_c=self.gama_c.valor(), fyk=self.fyk.valor(),
            gama_s=self.gama_s.valor(), esp_x=self.esp_x.valor(), esp_y=self.esp_y.valor(),
            espacamento_mm=float(self.espacamento.value()))

    def documentos_do_detalhe(self) -> list:
        """P.12d6b: a seção com as barras dadas e o estribo indicativo (`calculadoras_detalhe.documento_secao_obliqua`)."""
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        d = self.dados()
        return [cdet.documento_secao_obliqua(self.secao, d)] if self.secao is not None and d is not None else []

    def solicitacao(self) -> tuple[float, float, float] | None:
        """(N, Mx, My) no sistema do núcleo de seção (Mx = ∫σ·y dA, +Mx comprime o lado +y). A tela usa a convenção
        do contrato dos pilares (Mx > 0 comprime o lado −y), como a calculadora de pilar: o Mx troca de sinal."""
        v = (self.nsd.valor(), self.msdx.valor(), self.msdy.valor())
        return None if any(x is None for x in v) else (v[0], -v[1], v[2])

    def _visibilidade(self) -> None:
        forma = self.forma.currentData()
        circ, poli, ret = forma == "circular", forma in sa.POLIGONAIS, forma == "retangular"
        tab = self.usar_tabela.isChecked()
        for w, ver in ((self.b, not circ), (self.h, not circ), (self.diametro, circ), (self.nx, ret and not tab),
                       (self.ny, ret and not tab), (self.nb, circ and not tab), (self.esp_x, poli),
                       (self.esp_y, poli), (self.espacamento, poli and not tab), (self.tabela, tab),
                       (self._linha_botoes, tab)):     # JA.8g: os botões + e − são uma linha (layout), não widgets
            self.form_secao.setRowVisible(w, ver)

    def preencher_secao(self, b: float, h: float, fck: float | None = None) -> None:
        """Atalho do editor de armaduras de vigas (pedido do Eng. Rodrigo, 13/12/2026): a seção retangular da viga
        (m) e o fck dela; barras e esforços ficam para o usuário."""
        self.forma.setCurrentIndex(max(0, self.forma.findData("retangular")))
        self.b.definir_valor(b)
        self.h.definir_valor(h)
        if fck is not None and self.fck.findData(int(round(fck))) >= 0:
            self.fck.setCurrentIndex(self.fck.findData(int(round(fck))))
        self._entrada_mudou()

    def _entrada_mudou(self) -> None:
        """06/12/2026 (Eng. Rodrigo): sem cálculo em tempo real; só a visibilidade dos campos acompanha a escolha e o
        resultado fica como desatualizado até o Calcular."""
        if not hasattr(self, "saida"):
            return
        self._visibilidade()
        marcar_desatualizado(self.faixa_estado)
        # 07/12/2026 (Eng. Rodrigo): o desenho da seção (contorno e barras dadas) acompanha os campos na hora; a
        # superfície e a memória esperam o Calcular. `self.secao` continua a do último cálculo.
        try:
            d = self.dados()
            self.desenho.definir(sa.montar_secao(d) if d is not None else None)
        except ValueError:
            self.desenho.definir(None)

    def recalcular(self) -> None:
        if not hasattr(self, "saida"):
            return
        self._visibilidade()
        try:
            d = self.dados()
            self.secao, self.erro = (sa.montar_secao(d), None) if d is not None else (None, "Corrija os campos.")
        except ValueError as e:
            self.secao, self.erro = None, str(e)
        self.desenho.definir(self.secao)
        self.saida.setText(self._html())
        if self.secao is None:
            self.faixa_estado.definir(FALHA, f"Sem resultado: {(self.erro or '').rstrip('.')}. Nenhum valor anterior "
                                             "é mostrado.")
        else:
            self.faixa_estado.definir(ATUALIZADO, "Resultado das entradas atuais; a superfície 3D vem logo "
                                                  "em seguida.")
        self._timer.start(ATRASO_MS)

    def atualizar_interacao(self) -> None:
        """Refaz o visualizador do pilar (U.12) e o diagrama N, M, 1/r com a seção e a solicitação atuais."""
        self._timer.stop()
        self.atualizar_nm1r()
        self.atualizar_servico()
        from estructo_ui.pilares.visualizador import VisualizadorInteracao
        if self.visualizador is not None:
            self._caixa_direita.removeWidget(self.visualizador)
            self.visualizador.deleteLater()
            self.visualizador = None
        sol = self.solicitacao()
        if self.secao is None or sol is None:
            return
        n, mx, my = sol
        uf = u.unidade_de_apresentacao("forca", self._perfil)
        visualizador = VisualizadorInteracao(self.secao, [("Solicitação", n, mx, my, mx, my)],
                                             titulo="Seção oblíqua", unidade=uf if uf in ("tf", "kN") else "tf")
        # 13/12/2026 (queda): o visualizador calcula a cena em `em_segundo_plano.executar`, com laço de eventos
        # próprio; se o programa fechou nesse meio tempo, a janela e o layout já foram apagados.
        if not shiboken6.isValid(self._caixa_direita):
            visualizador.deleteLater()
            return
        self.visualizador = visualizador
        self._caixa_direita.addWidget(self.visualizador)

    # --- apresentação ----------------------------------------------------------------------------------------------
    def _html(self) -> str:
        if self.secao is None:
            return f"<p style='color:{CORES.vermelho}'><b>Seção inválida.</b> {html.escape(self.erro or '')}</p>"
        uf = u.unidade_de_apresentacao("forca", self._perfil)
        kf = u.grandeza("forca").fator(uf)
        r = sa.resumo(self.secao, self.solicitacao())
        partes = [f"Ac = {_n(r.area_concreto * 1e4, 1)} cm²; As = {_n(r.area_aco * 1e4)} cm² "
                  f"({len(self.secao.barras)} barras; ρ = {_n(100 * r.taxa)} %)<br>"
                  f"N resistente (17.2.2): de {_n(r.n_min / kf)} a {_n(r.n_max / kf)} {uf}"]
        if r.aproveitamento is not None:
            ok = r.aproveitamento <= 1.0 + 1e-9
            cor = CORES.verde_ok if ok else CORES.vermelho
            partes.append(f"<br><b style='color:{cor}'>{'Atende' if ok else 'NÃO atende'}</b>: "
                          f"|M|/|MRd| com N constante = {_n(r.aproveitamento, 3)}")
        return "".join(partes)
