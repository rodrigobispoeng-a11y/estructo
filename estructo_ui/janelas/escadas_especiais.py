"""K.9d2: escadas especiais em cascas (Ferramentas › Calculadora › Escada especial, botão `calculadora.escada_especial`).

À esquerda, os dados da escada (helicoidal, em L, em U, em balanço ou com viga central); à direita, a vista analítica em
3D (`vista3d.cascas`) e as tabelas de extremos, esforços nas seções, viga e reações. O motor é o `escadas_especiais`
(ADR-0012, hipóteses na D-2723 e na D-2724): a tela monta a entrada, converte unidades e pinta. Ainda sem armaduras
(K.9d3).
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.analitico import visualizador_esforcos as ve
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import vista as vi
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    DESATUALIZADO,
    FALHA,
    BarraContexto,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_principal,
    campo_numero,
    secao_formulario,
)
from estructo_ui.vista3d.cascas import CORES_EIXOS, VistaCascas

TIPOS_NA_TELA = {"Helicoidal": "Helicoidal", "Em L": "Em L com patamar", "Em U": "Em U com patamar",
                 "Balanço": "Degraus em balanço", "Viga central": "Viga central"}
# dados com que cada tipo abre: (largura, espessura, degraus)
PADRAO = {"Helicoidal": (1.20, 0.18, 18), "Em L": (1.20, 0.15, 9), "Em U": (1.20, 0.15, 9),
          "Balanço": (1.20, 0.12, 16), "Viga central": (1.20, 0.12, 16)}
CASAS = {"deslocamento": 3, "forca": 2, "momento": 2}


class JanelaEscadasEspeciais(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("janelaEscadasEspeciais")
        self.setWindowTitle("Escadas especiais")
        self.resize(1480, 900)
        self.u_area = un.unidade_de_apresentacao("pressao")
        self.u_mom = un.unidade_de_apresentacao("momento")
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_desl = "cm"
        self.malha: an.Malha | None = None
        self.casos: dict | None = None
        self.combinado: an.ResultadoCaso | None = None
        self._montando = True

        entrada = self._entrada()
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(385)

        self.estado = FaixaEstado()
        self.vista = VistaCascas(fundo_escuro=True)
        self.vista.setMinimumHeight(320)
        self.leitura = QLabel()
        self.leitura.setObjectName("leituraEscada")
        self.leitura.setWordWrap(True)
        alto = QWidget()
        ca = QVBoxLayout(alto)
        ca.setContentsMargins(0, 0, 0, 0)
        ca.setSpacing(4)
        ca.addWidget(self.estado)
        ca.addWidget(self._barra_do_resultado())
        ca.addWidget(self._barra_da_vista())
        ca.addWidget(self.vista, 1)
        ca.addWidget(self.leitura)
        self.abas = QTabWidget()
        self.tabelas = {k: self._tabela(k) for k in ("Extremos por metro", "Seções dos lances", "Viga", "Reações")}
        for nome, t in self.tabelas.items():
            self.abas.addTab(t, nome)
        direita = QSplitter(Qt.Orientation.Vertical)
        direita.addWidget(alto)
        direita.addWidget(self.abas)
        direita.setStretchFactor(0, 1)
        direita.setSizes([650, 190])
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([385, 1095])

        cabecalho = CabecalhoFerramenta("Escadas especiais")
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        cabecalho.adicionar_acao(self.calcular_bt)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Análise elástica linear em elementos finitos de casca, com a seção bruta · sem armaduras, "
                               "fissuração e fluência nesta versão · não vinculada ao modelo",
                               f"m · {self.u_forca} · {self.u_mom}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        self._montando = False
        self._tipo_mudou()
        if calcular_ao_abrir:
            self.calcular()
        aplicar_estilo(self)

    # --- montagem ---------------------------------------------------------------------------------------------------
    def _entrada(self) -> QWidget:
        d = an.EscadaEspecial("Helicoidal", 1.20, 0.18, 0.28, 0.17, 18)
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoEscadaEspecial")
        for chave, rotulo in TIPOS_NA_TELA.items():
            self.tipo.addItem(rotulo, chave)

        def inteiro(v):
            s = QSpinBox()
            s.setRange(1, 60)
            s.setValue(v)
            return s

        def apoio():
            c = QComboBox()
            c.addItems(an.APOIOS)
            return c

        def carga(v):
            return campo_numero(0.0, 1e3, un.de_interna(v, "pressao", self.u_area), 3, self.u_area)
        self.largura = campo_numero(0.40, 5.0, d.largura, 2, "m")
        self.espessura = campo_numero(0.06, 0.60, d.espessura, 3, "m")
        self.piso = campo_numero(0.15, 0.60, d.piso, 3, "m")
        self.espelho = campo_numero(0.10, 0.25, d.espelho, 3, "m")
        self.degraus, self.degraus_2 = inteiro(d.degraus), inteiro(9)
        self.raio = campo_numero(0.30, 30.0, 2.0, 2, "m")
        self.raio.setToolTip("Raio do eixo da escada em planta, no meio da largura")
        self.patamar = campo_numero(0.30, 6.0, 1.20, 2, "m")
        self.vao_central = campo_numero(0.0, 6.0, 0.20, 2, "m")
        self.viga_b = campo_numero(0.10, 2.0, 0.20, 2, "m")
        self.viga_h = campo_numero(0.10, 2.0, 0.40, 2, "m")
        self.viga_h.setToolTip("Altura perpendicular ao eixo inclinado da viga")
        self.revestimento, self.acidental = carga(d.revestimento), carga(d.acidental)
        self.fck = campo_numero(20.0, 90.0, d.fck, 0, "MPa")
        self.apoio_pe, self.apoio_topo = apoio(), apoio()
        self.patamar_apoiado = QCheckBox("Apoio vertical na borda de fora do patamar")
        self.nota_apoio = QLabel()
        self.nota_apoio.setWordWrap(True)
        self.nota_apoio.setObjectName("textoSecundario")
        self.nota_apoio.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.nota_apoio.setMinimumHeight(5 * self.nota_apoio.fontMetrics().lineSpacing())   # o texto muda com o tipo
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setObjectName("textoSecundario")
        self.secoes = {
            "Escada": secao_formulario("Escada", "⟋", (
                ("Tipo", self.tipo), ("Largura", self.largura), ("Espessura", self.espessura), ("Raio do eixo", self.raio),
                ("Piso p", self.piso), ("Espelho e", self.espelho), ("Degraus", self.degraus),
                ("Degraus do 2º lance", self.degraus_2), ("Comprimento do patamar", self.patamar),
                ("Vão entre os lances", self.vao_central), ("Largura da viga", self.viga_b), ("Altura da viga", self.viga_h),
                (None, self.resumo))),
            "Apoios": secao_formulario("Apoios", "⊓", (("Pé", self.apoio_pe), ("Topo", self.apoio_topo),
                                                       (None, self.patamar_apoiado), (None, self.nota_apoio))),
            "Cargas": secao_formulario("Cargas", "↧", (("Revestimento", self.revestimento), ("Acidental", self.acidental))),
            "Materiais": secao_formulario("Materiais", "▦", (("fck", self.fck),))}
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
        self.tipo.currentIndexChanged.connect(self._tipo_mudou)
        for w in (*entrada.findChildren(QDoubleSpinBox), *entrada.findChildren(QSpinBox)):
            w.valueChanged.connect(self._entrada_mudou)
        for c in (self.apoio_pe, self.apoio_topo):
            c.currentIndexChanged.connect(self._entrada_mudou)
        self.patamar_apoiado.toggled.connect(self._entrada_mudou)
        return entrada

    def _barra_do_resultado(self) -> BarraContexto:
        b = BarraContexto()
        self.combinacao = QComboBox()
        for chave, (rotulo, _f) in vi.COMBINACOES.items():
            if chave != vi.SO_VIGA_CENTRAL:
                self.combinacao.addItem(rotulo, chave)
        self.grandeza = QComboBox()
        for chave, g in vi.GRANDEZAS.items():
            self.grandeza.addItem(f"{g.nome} · {g.rotulo}", chave)
        self.escala_cor = QComboBox()
        for chave, (rotulo, _p) in ve.ESCALAS.items():
            self.escala_cor.addItem(rotulo, chave)
        # do azul no mínimo ao vermelho no máximo: a do TQS conta cada sinal à parte e, com um lado quase nulo, gasta as
        # cores nele (D-2724)
        self.escala_cor.setCurrentIndex(self.escala_cor.findData("arco_iris"))
        self.modo_cor = QComboBox()
        self.modo_cor.addItem(f"Faixas ({ve.N_FAIXAS})", True)
        self.modo_cor.addItem("Contínuas", False)
        b.adicionar("Combinação", self.combinacao)
        b.adicionar("Resultado", self.grandeza)
        b.adicionar("Cores", self.modo_cor)
        b.adicionar("Escala", self.escala_cor)
        b.fim()
        self.combinacao.currentIndexChanged.connect(self._combinacao_mudou)
        for c in (self.grandeza, self.escala_cor, self.modo_cor):
            c.currentIndexChanged.connect(self._vista_mudou)
        return b

    def _barra_da_vista(self) -> BarraContexto:
        b = BarraContexto()

        def caixa(rotulo, ligada, dica):
            c = QCheckBox(rotulo)
            c.setChecked(ligada)
            c.setToolTip(dica)
            c.toggled.connect(self._vista_mudou)
            return c
        self.deformada = caixa("Deformada", False, "Mostra a escada deslocada, sobre o contorno da posição original")
        self.ampliacao = QSlider(Qt.Orientation.Horizontal)
        self.ampliacao.setRange(0, 300)
        self.ampliacao.setValue(100)
        self.ampliacao.setFixedWidth(120)
        self.ampliacao.setEnabled(False)
        self.ampliacao.setToolTip("Quantas vezes os deslocamentos aparecem aumentados")
        self.ampliacao.valueChanged.connect(self._vista_mudou)
        self.fator = QLabel("—")
        self.fator.setMinimumWidth(62)
        self.mostrar_malha = caixa("Malha", True, "Contorno dos elementos finitos")
        self.eixos = caixa("Eixos locais", False, "1 na subida (vermelho), 2 para a esquerda de quem sobe (verde) e a "
                                                  "normal (azul)")
        self.no_cursor = caixa("Valor no cursor", True, "O valor do elemento sob o ponteiro")
        self.extremos = caixa("Máx. e mín.", True, "Marca o elemento de maior e o de menor valor")
        self.suavizar = caixa("Suavizar", True, "Cores pela média nos nós de cada trecho; os valores escritos são os dos "
                                                "elementos")
        self.limpar = QPushButton("Limpar marcas")
        self.limpar.setToolTip("Clique num elemento para marcar o valor dele; este botão tira todas as marcas")
        self.limpar.clicked.connect(lambda *_: self.vista.limpar_marcas())
        b.adicionar("", self.deformada)
        b.linha.addWidget(self.ampliacao)
        b.linha.addWidget(self.fator)
        for c in (self.mostrar_malha, self.eixos, self.no_cursor, self.extremos, self.suavizar, self.limpar):
            b.adicionar("", c)
        b.fim()
        return b

    @staticmethod
    def _tabela(nome: str) -> QTableWidget:
        t = QTableWidget()
        t.setObjectName(f"tabela{nome.split()[0]}")
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.verticalHeader().setVisible(False)
        return t

    # --- entrada ----------------------------------------------------------------------------------------------------
    def escolher_tipo(self, tipo: str) -> None:
        self.tipo.setCurrentIndex(self.tipo.findData(tipo))

    def _tipo_mudou(self, *_a) -> None:
        tipo = self.tipo.currentData()
        self._montando = True
        largura, espessura, degraus = PADRAO[tipo]
        self.largura.setValue(largura)
        self.espessura.setValue(espessura)
        self.degraus.setValue(degraus)
        self._montando = False
        com_patamar, com_viga, heli = tipo in ("Em L", "Em U"), tipo in an.COM_VIGA, tipo == "Helicoidal"
        f: QFormLayout = self.secoes["Escada"].layout_conteudo.itemAt(0).layout()
        for w, visivel in ((self.raio, heli), (self.degraus_2, com_patamar), (self.patamar, tipo == "Em U"),
                           (self.vao_central, tipo == "Em U"), (self.viga_b, com_viga), (self.viga_h, com_viga)):
            f.setRowVisible(w, visivel)
        i = self.combinacao.findData(vi.SO_VIGA_CENTRAL)
        if tipo != "Viga central" and i >= 0:
            if self.combinacao.currentIndex() == i:         # senão o Qt passaria para a ELS, sem o 1,4
                self.combinacao.setCurrentIndex(self.combinacao.findData("elu"))
            self.combinacao.removeItem(i)
        elif tipo == "Viga central" and i < 0:
            self.combinacao.insertItem(1, vi.COMBINACOES[vi.SO_VIGA_CENTRAL][0], vi.SO_VIGA_CENTRAL)
        f.labelForField(self.degraus).setText("Degraus do 1º lance" if com_patamar else "Degraus")
        f.labelForField(self.espessura).setText("Espessura do degrau" if com_viga else "Espessura da laje")
        f.labelForField(self.piso).setText("Piso p no eixo" if heli else "Piso p")
        self.patamar_apoiado.setVisible(com_patamar)
        for c in (self.apoio_pe, self.apoio_topo):
            c.setEnabled(not heli)
        self.nota_apoio.setText("A helicoidal sem apoio no meio só se sustenta engastada no pé e no topo." if heli else
                                "«Apoiado» deixa girar e trava as três translações: os apoios têm de resistir ao empuxo "
                                "horizontal das reações." + (" Na viga, a torção também fica travada." if com_viga else ""))
        self._entrada_mudou(enquadrar=True)

    def dados(self) -> an.EscadaEspecial:
        tipo = self.tipo.currentData()
        heli, com_viga = tipo == "Helicoidal", tipo in an.COM_VIGA

        def p(w):
            return un.para_interna(w.value(), "pressao", self.u_area)
        return an.EscadaEspecial(
            tipo, self.largura.value(), self.espessura.value(), self.piso.value(), self.espelho.value(),
            self.degraus.value(), degraus_2=self.degraus_2.value() if tipo in ("Em L", "Em U") else 0,
            patamar=self.patamar.value() if tipo == "Em U" else 0.0,
            vao_central=self.vao_central.value() if tipo == "Em U" else 0.0, raio=self.raio.value() if heli else 0.0,
            viga_b=self.viga_b.value() if com_viga else 0.0, viga_h=self.viga_h.value() if com_viga else 0.0,
            revestimento=p(self.revestimento), acidental=p(self.acidental), fck=self.fck.value(),
            apoio_pe="Engastado" if heli else self.apoio_pe.currentText(),
            apoio_topo="Engastado" if heli else self.apoio_topo.currentText(),
            patamar_apoiado=tipo in ("Em L", "Em U") and self.patamar_apoiado.isChecked())

    def _entrada_mudou(self, *_a, enquadrar: bool = False) -> None:
        """A geometria acompanha os campos em cinza; os resultados saem da tela até o Calcular."""
        if self._montando:
            return
        self.casos = self.combinado = None
        self._limpar_tabelas()
        self.leitura.setText("")
        self.fator.setText("—")
        try:
            e = self.dados()
            self.malha = an.gerar_malha(e, an.tamanho_da_malha(e))
        except ValueError as erro:
            self._falhou(erro)
            return
        self.erro.setText("")
        self._resumir(e)
        self.vista.mostrar(e, self.malha, None, enquadrar=enquadrar)
        self.estado.definir(DESATUALIZADO, "os dados mudaram; clique em Calcular (F5)")

    def _falhou(self, erro) -> None:
        self.erro.setText(f"⚠ {erro}")
        self.estado.definir(FALHA, str(erro))
        self.malha = None
        self.vista.mostrar(None, None)

    def _resumir(self, e: an.EscadaEspecial) -> None:
        n = un.formatar_numero
        partes = [f"Inclinação {n(math.degrees(math.atan2(e.espelho, e.piso)), 1)}°",
                  f"desnível {n((e.degraus + e.degraus_2) * e.espelho, 2)} m"]
        if e.tipo == "Helicoidal":
            partes.append(f"giro {n(math.degrees(e.degraus * e.piso / e.raio), 0)}°")
        partes.append(f"malha de {n(100 * an.tamanho_da_malha(e), 0)} cm")
        self.resumo.setText(", ".join(partes) + ".")

    # --- cálculo e resultado ----------------------------------------------------------------------------------------
    def calcular(self) -> bool:
        try:
            e = self.dados()
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self.malha, self.casos = an.analisar(e, tamanho=an.tamanho_da_malha(e))
            finally:
                QApplication.restoreOverrideCursor()
        except ValueError as erro:
            self.casos = self.combinado = None
            self._limpar_tabelas()
            self._falhou(erro)
            return False
        self.erro.setText("")
        self._resumir(e)
        self.vista.escada, self.vista.malha, self.vista.resultado = e, self.malha, None
        self.vista.opcoes.marcados = []
        self._combinacao_mudou()
        self.estado.definir(ATUALIZADO, "esforços e deslocamentos calculados; armaduras não dimensionadas")
        return True

    def _combinacao_mudou(self, *_a) -> None:
        if self.casos is None:
            return
        self.combinado = an.combinar(self.casos, vi.COMBINACOES[self.combinacao.currentData()][1])
        self._preencher_tabelas()
        self._vista_mudou()

    def _unidade(self, tipo: str, por_metro: bool = True) -> tuple[str, float]:
        """(unidade na tela, divisor do valor interno)."""
        if tipo == "deslocamento":
            return self.u_desl, un.para_interna(1.0, "comprimento", self.u_desl)
        u = self.u_forca if tipo == "forca" else self.u_mom
        return u + ("/m" if por_metro else ""), un.para_interna(1.0, tipo, u)

    def _vista_mudou(self, *_a) -> None:
        self.ampliacao.setEnabled(self.deformada.isChecked())
        self.vista.valor_no_cursor = self.no_cursor.isChecked()
        if self.combinado is None or self._montando:
            return
        m, r, o = self.malha, self.combinado, self.vista.opcoes
        o.grandeza, o.escala_cor = self.grandeza.currentData(), self.escala_cor.currentData()
        o.faixas, o.suavizar, o.malha = self.modo_cor.currentData(), self.suavizar.isChecked(), self.mostrar_malha.isChecked()
        o.eixos, o.extremos, o.deformada = self.eixos.isChecked(), self.extremos.isChecked(), self.deformada.isChecked()
        o.ampliacao = vi.ampliacao_automatica(m, r) * self.ampliacao.value() / 100.0
        self.fator.setText(f"× {un.formatar_numero(o.ampliacao, 0)}" if o.deformada else "—")
        g = vi.GRANDEZAS[o.grandeza]
        self.vista.definir_unidade(*self._unidade(g.tipo), CASAS[g.tipo])
        self.vista.mostrar(self.vista.escada, m, r)
        lo, hi = vi.limites(m, r, o.grandeza)
        rotulo = "nos nós" if g.tipo == "deslocamento" else "nos elementos"
        texto = (f"<b>{g.nome}</b> · {g.rotulo}, {rotulo}: mín. {self.vista.texto_do_valor(lo)}, máx. "
                 f"{self.vista.texto_do_valor(hi)}. {g.sinal.replace('<', '&lt;').replace('>', '&gt;')}.")
        if g.tipo == "deslocamento":
            texto += " Seção bruta, sem fissuração nem fluência."
            if self.combinacao.currentData().startswith("elu"):
                texto += " Para deslocamentos, use a combinação ELS."
        else:
            if m.viga:
                texto += " Valores no centro dos elementos: na raiz do degrau o esforço é maior, veja a tabela."
            else:
                texto += (" Valores no centro dos elementos: os picos nos cantos e nos engastes crescem com a malha mais fina. "
                          "O total de cada seção está em «Seções dos lances».")
        if self.combinacao.currentData() != "g" and g.tipo != "deslocamento":
            texto += (" Confira também a acidental de um lado, que torce a viga." if self.combinacao.findData("elu1") >= 0
                      and self.combinacao.currentData() != "elu1" else
                      " Acidental em toda a escada; só em parte dela pode dar mais momento e mais torção." if not m.viga else "")
        if o.eixos:
            nomes = ("1 na subida", "2 para a esquerda de quem sobe", "n para cima")
            texto += " Eixos: " + ", ".join(
                f"<span style='color:{QColor.fromRgbF(*c).name()}'>━</span> {n}" for c, n in zip(CORES_EIXOS, nomes)) + "."
        self.leitura.setText(texto)

    def _limpar_tabelas(self) -> None:
        for t in self.tabelas.values():
            t.setRowCount(0)

    def _preencher(self, nome: str, cabecalho, linhas) -> None:
        t = self.tabelas[nome]
        t.setColumnCount(len(cabecalho))
        t.setHorizontalHeaderLabels(cabecalho)
        t.setRowCount(len(linhas))
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for i, linha in enumerate(linhas):
            for j, v in enumerate(linha):
                item = QTableWidgetItem(v)
                if j:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                t.setItem(i, j, item)

    def _preencher_tabelas(self) -> None:
        m, r = self.malha, self.combinado

        def f(v, tipo, por_metro=False):
            v = round(v / self._unidade(tipo, por_metro)[1], 2)
            return un.formatar_numero(v + 0.0, 2)

        def com_unidade(nome, tipo, por_metro=False):
            return f"{nome} ({self._unidade(tipo, por_metro)[0]})"
        ext: dict[str, list[str]] = {}
        for trecho, c, lo, hi in vi.extremos(m, r):
            tipo = vi.GRANDEZAS[c].tipo
            ext.setdefault(trecho, []).append(f"{f(lo, tipo, True)} / {f(hi, tipo, True)}")
        if m.viga:
            # na face da viga; e a carga concentrada na ponta, nas combinações com acidental
            fatores = vi.COMBINACOES[self.combinacao.currentData()][1]
            fq = max(v for k, v in fatores.items() if k != "G")
            linhas_raiz = {"Raiz do degrau": an.esforcos_na_raiz(m, r)}
            if fq:
                linhas_raiz[f"Raiz, {un.formatar_numero(un.de_interna(vi.CARGA_NO_DEGRAU, 'forca', self.u_forca), 2)} "
                            f"{self.u_forca} na ponta"] = vi.raiz_com_carga_na_ponta(self.vista.escada, m, self.casos,
                                                                                    fatores["G"], fq)
            for nome, (m22, q2) in linhas_raiz.items():
                ext[nome] = ["—", f(m22, "momento", True), *["—"] * 5, f(q2, "forca", True)]
        esforcos = [g for g in vi.GRANDEZAS.values() if g.tipo != "deslocamento"]
        self._preencher("Extremos por metro", ["Mín. / máx.", *(com_unidade(g.nome, g.tipo, True) for g in esforcos)],
                        [[k, *v] for k, v in ext.items()])
        lugares = ("no pé", "no meio", "no topo", "maior módulo")
        self._preencher("Seções dos lances", ["Seção", *(com_unidade(n, t) for n, t in vi.ESFORCOS_SECAO.values())],
                        [[f"{lance}, {lugar}", *(f(v[c][k], t) for c, (_n, t) in vi.ESFORCOS_SECAO.items())]
                         for lance, v in vi.esforcos_dos_lances(m, r) for k, lugar in enumerate(lugares)])
        viga = vi.esforcos_da_viga(m, r)
        linhas = []
        if viga:
            meio = len(viga) // 2
            no_meio = {c: (viga[meio - 1][c] + viga[meio][c]) / 2 for c in vi.ESFORCOS_VIGA}
            for lugar, s in (("No pé", viga[0]), ("No meio", no_meio), ("No topo", viga[-1]),
                             ("Maior módulo", {c: max((x[c] for x in viga), key=abs) for c in vi.ESFORCOS_VIGA})):
                linhas.append([lugar, *(f(s[c], t) for c, (_n, t) in vi.ESFORCOS_VIGA.items())])
        self._preencher("Viga", ["Seção", *(com_unidade(n, t) for n, t in vi.ESFORCOS_VIGA.values())], linhas)
        self._preencher("Reações", ["Apoio", *(com_unidade(n, "forca") for n in ("Rx", "Ry", "Rz")),
                                    *(com_unidade(n, "momento") for n in ("Mx", "My", "Mz"))],
                        [[vi.NOMES_APOIOS[k], *(f(v, "forca") for v in F), *(f(v, "momento") for v in M)]
                         for k, (F, M) in r.reacoes.items()])
        self.tabelas["Reações"].setToolTip("Força e momento que o apoio faz na escada, nos eixos globais: x na subida do "
                                           "primeiro lance, y para a esquerda e z para cima; o "
                                           "momento é no centro da borda apoiada")
        sinais = ("Ações da parte de cima da escada sobre a de baixo: N > 0 traciona, V > 0 para cima, V lateral > 0 para a "
                  "esquerda de quem sobe, M > 0 traciona a face de baixo, M lateral > 0 no plano da laje, em torno da normal, "
                  "e T > 0 em torno do sentido da subida")
        self.tabelas["Seções dos lances"].setToolTip(sinais)
        self.tabelas["Viga"].setToolTip(sinais.replace("no plano da laje, em torno da normal", "em torno da normal à viga"))
        self.tabelas["Extremos por metro"].setToolTip(
            "Valores no centro dos elementos. Raiz do degrau: na face da viga, média no piso. A carga concentrada fica na "
            "ponta de um degrau, que resiste sozinho, sem somar com a acidental distribuída. Na raiz, "
            "Q2 em módulo e sem o coeficiente adicional das lajes em balanço (γn), que entra no dimensionamento" if m.viga else
            "Valores no centro dos elementos, em cada trecho")
        com_viga = bool(m.viga)
        self.abas.setTabVisible(self.abas.indexOf(self.tabelas["Viga"]), com_viga)
        self.abas.setTabVisible(self.abas.indexOf(self.tabelas["Seções dos lances"]), not com_viga)

    def closeEvent(self, evento) -> None:
        self.vista.fechar()
        super().closeEvent(evento)
