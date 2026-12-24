"""P.12b3: calculadora de muro de arrimo isolado (Ferramentas › Calculadora › Muro de arrimo, botão `calculadora.muro`).

À esquerda, a seção em L, os materiais, o aterro e o solo de fundação (`fundacoes.muros.calculadora.DadosMuroIsolado`);
à direita, a mesma janela de cálculo do muro lançado (`janelas.calculo_muro.JanelaCalculoMuro`: arranjo, tabela das
verificações por etapa, hipóteses e avisos MUR), sobre o edifício provisório da calculadora. «Abrir no editor de
armaduras» leva o arranjo calculado ao editor do muro (P.6c5), sem gravar nada no projeto. A tela não calcula: monta a
entrada e converte unidades na borda (pressões na unidade do projeto; ângulos em graus na tela, rad no domínio).

P.12b9: a seção «Fundação» escolhe a base direta ou as estacas em binário (tipo do FundaCalc, Ø, espaçamento, L e as
capacidades admissíveis por estaca, informadas ou pela sondagem com o FundaCalc). Com estacas, σadm não entra.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.muros import calculadora as cm
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.muros import estabilidade as es
from estructo.modelo.muros import ALTURA_BLOCO_ESTACAS
from estructo.modelo.empuxo import METODOS_EMPUXO
from estructo.modelo.muros import SITUACOES_ETAPA, TIPOLOGIAS_MURO
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal,
    campo_numero, secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.calculo_muro import JanelaCalculoMuro
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.janelas.secao_esquematica_muro import SecaoEsquematicaMuro
from estructo_ui.janelas.sondagem_isolada import TabelaSondagem

FUNDACOES = ("Direta (base sobre o solo)", "Estacas em binário")

NOTA = ("Os dados do cálculo são os da lateral, à esquerda. Mude-os lá e clique em Calcular (F5). O tooltip de cada "
        "linha traz a memória do motor (kN, m, kPa) e a fonte. Nada aqui entra no projeto.")


_numero = campo_numero


def _opcional(caixa: QCheckBox, campo: QWidget, marcado: bool) -> None:
    caixa.setChecked(marcado)
    campo.setEnabled(marcado)
    caixa.toggled.connect(campo.setEnabled)


class CalculadoraMuro(QWidget):
    """`criterios`: os critérios do projeto aberto (FS mínimos, e/B, γsat, CAA…) ou () para os padrões."""

    def __init__(self, criterios=(), parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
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
        self.drenagem = QCheckBox("Drenagem eficaz (padrão do escritório)")
        self.drenagem.setChecked(True)
        self.sigma = pressao(d.tensao_admissivel)
        self.phi_base = _numero(0.0, 50.0, math.degrees(d.atrito_base), 1, "°")
        self.phi_base.setToolTip("φ' do solo de fundação; o atrito na base é tg(2/3·φ'), Das cap. 8, como o MuroCalc")
        self.solo_frente = _numero(0.0, 15.0, 0.0, 2, "m")
        self.passivo = QCheckBox("Empuxo passivo à frente no deslizamento (reduzido por 2,0)")

        # P.12b9: fundação direta ou estacas em binário (motor do MuroCalc; capacidade pela sondagem com o FundaCalc)
        self.u_forca = un.unidade_de_apresentacao("forca")
        e = cm.EstacasIsoladas()
        self.fundacao = QComboBox()
        self.fundacao.setObjectName("fundacaoMuro")
        self.fundacao.addItems(FUNDACOES)
        self.tipo_estaca = QComboBox()
        for chave in cm.TIPOS_ESTACA:
            self.tipo_estaca.addItem(pm.NOME_TIPO[chave], chave)
        self.diametro_estaca = _numero(0.10, 1.5, e.diametro, 2, "m")
        self.s_estaca = _numero(0.30, 10.0, e.espacamento, 2, "m")
        self.s_estaca.setToolTip("Espaçamento das estacas ao longo do muro (as duas linhas iguais)")
        self.L_estaca = _numero(1.0, 60.0, e.comprimento, 2, "m")
        self.capacidade_estaca = QComboBox()
        self.capacidade_estaca.addItems(cm.CAPACIDADES)
        forca = lambda v: _numero(0.0, 1e5, un.de_interna(v, "forca", self.u_forca), 2, self.u_forca)  # noqa: E731
        self.com_compressao = QCheckBox("Compressão admissível por estaca")
        self.compressao = forca(300.0)
        _opcional(self.com_compressao, self.compressao, True)
        self.com_horizontal = QCheckBox("Horizontal admissível por estaca")
        self.horizontal = forca(30.0)
        _opcional(self.com_horizontal, self.horizontal, False)
        self.arrasamento = _numero(0.0, 60.0, e.arrasamento, 2, "m")
        self.arrasamento.setToolTip("Profundidade, na sondagem, do fundo da base (o topo da estaca)")
        self.com_na_sond = QCheckBox("Nível d'água na sondagem")
        self.na_sond = _numero(0.0, 80.0, 2.0, 2, "m")
        _opcional(self.com_na_sond, self.na_sond, False)
        self.sondagem = TabelaSondagem(e.camadas, e.spt)
        self.sondagem.mudou.connect(self._entrada_mudou)
        self.capacidade_txt = self._nota("")
        self.capacidade_txt.setObjectName("capacidadeEstacaMuro")
        self.sondagem_painel = QWidget()
        sp = QVBoxLayout(self.sondagem_painel)
        sp.setContentsMargins(0, 0, 0, 0)
        sp.addWidget(secao_formulario("Sondagem (FundaCalc)", "≋", (
            ("Arrasamento (fundo da base)", self.arrasamento), (None, self.com_na_sond),
            ("Profundidade do NA", self.na_sond), (None, self.sondagem))))
        self.estacas_painel = QWidget()
        ep = QVBoxLayout(self.estacas_painel)
        ep.setContentsMargins(0, 0, 0, 0)
        ep.addWidget(secao_formulario("Estacas", "⦿", (
            ("Tipo", self.tipo_estaca), ("Ø", self.diametro_estaca), ("Espaçamento s", self.s_estaca),
            ("Comprimento L", self.L_estaca), ("Capacidade", self.capacidade_estaca), (None, self.com_compressao),
            ("Compressão", self.compressao), (None, self.com_horizontal), ("Horizontal", self.horizontal),
            (None, self.capacidade_txt))))
        ep.addWidget(self.sondagem_painel)
        self.fundacao.currentIndexChanged.connect(self._fundacao_mudou)
        self.capacidade_estaca.currentIndexChanged.connect(self._fundacao_mudou)

        # P.12b7: etapas construtivas e camadas do aterro (célula vazia = herda / o critério)
        self.etapas = self._tabela("tabelaEtapasMuro", (
            "Etapa", "Aterro (m)", "q", "NA (m)", "Situação"))
        self.etapas.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.etapas.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.etapas.setColumnWidth(4, 135)
        self.camadas = self._tabela("tabelaCamadasMuro", (
            "e (m)", "γ", "φ' (°)", "c'", "γsat", "Nome"))

        secao = secao_formulario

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
                (None, self.passivo))),
            "Fundação": secao("Fundação", "⦿", (
                ("Tipo de fundação", self.fundacao), (None, self.estacas_painel),
                (None, self._nota("Estacas: duas linhas a 0,10 m + Ø/2 das bordas da base, bloco sobre o binário "
                                  "(motor do MuroCalc); σadm não entra. Pela sondagem, a compressão admissível é a "
                                  "do FundaCalc (calculadora de estaca), com o topo da estaca no fundo da base; a "
                                  "tração, a menor entre 70 % da compressão e a do FundaCalc. Ao ligar as estacas, h "
                                  "menor que 40 cm passa a 40 cm (o bloco inicial do MuroCalc).")))),
            "Etapas construtivas": secao("Etapas construtivas", "⇡", (
                (None, self.etapas), (None, self._botoes("etapa", self._linha_etapa, self.etapas)),
                (None, self._nota(f"Aterro acima do topo da base; q em {self.u_pressao}; NA medido do fundo da base. "
                                  "Sem etapas: uma etapa só, a obra pronta. Célula vazia herda da etapa anterior (a "
                                  "primeira, do muro); situação Permanente ou Transitória (NBR 8681). O muro isolado "
                                  "é sempre em balanço, como no MuroCalc.")))),
            "Camadas do aterro": secao("Camadas do aterro", "☰", (
                (None, self.camadas), (None, self._botoes("camada", self._linha_camada, self.camadas)),
                (None, self._nota(f"e: espessura; γ e γsat em {self.u_peso}; c' em {self.u_pressao}. De cima para "
                                  "baixo, a partir da superfície da obra pronta; a soma é a altura desse "
                                  "aterro e a última desce até o fundo da base. Sem camadas: o aterro homogêneo "
                                  "acima. γsat vazio = o dos critérios.")))),
        }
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

        # JA.14 (20/12/2026, notebook): a janela é montada de fora para dentro. Montada de dentro para fora, cada nível
        # (entrada → rolagem → lateral → divisor → corpo → janela) pendurava a árvore inteira já cheia no de cima, e
        # o Qt refazia fonte, paleta e estilo de todos os filhos a cada vez (~70 % do construtor no notebook)
        cabecalho = CabecalhoFerramenta("Calculadora de muro de arrimo")
        cabecalho.adicionar_acao(self.editor_bt)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de muro de arrimo", documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        corpo = QWidget()
        raiz.addWidget(corpo, 1)
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · motor do MuroCalc (estabilidade e "
                               "dimensionamento por metro de muro)", f"m · {self.u_pressao}"))
        self.divisor = QSplitter()
        cc.addWidget(self.divisor, 1)
        lateral = QWidget()
        direita = QWidget()
        self.divisor.addWidget(lateral)
        self.divisor.addWidget(direita)
        self.lado = QVBoxLayout(direita)
        self.lado.setContentsMargins(0, 0, 0, 0)
        self.lado.addWidget(self.estado)
        # P.12b9a (pedido do Eng. Rodrigo, RV-845): a seção esquemática cotada fica fixa em cima da lateral e se
        # redesenha a cada dado; a cota do campo em edição fica destacada
        lc = QVBoxLayout(lateral)
        lc.setContentsMargins(0, 0, 0, 0)
        lc.setSpacing(8)
        self.esquema = SecaoEsquematicaMuro()
        # abre na seção: a cota do campo em edição se destaca nela
        lc.addWidget(QuadroEsquema(self.esquema, lambda: cenas.muro(self.esquema.esquema), "Seção", abrir_3d=False))
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(420)
        lc.addWidget(rolagem, 1)
        entrada = QWidget()
        rolagem.setWidget(entrada)
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([520, 1080])
        self.divisor.setHandleWidth(10)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        for w in entrada.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textEdited.connect(self._entrada_mudou)
        self._campos_do_esquema = {
            self.H: "altura", self.h: "altura_base", self.B: "largura_base", self.a: "ponta",
            self.t_topo: "espessura_topo", self.t_base: "espessura_base", self.q: "q", self.na: "na",
            self.com_na: "na", self.beta: "superficie", self.solo_frente: "frente", self.diametro_estaca: "estacas",
            self.s_estaca: "estacas", self.L_estaca: "estacas", self.tipo_estaca: "estacas"}
        from PySide6.QtWidgets import QApplication
        QApplication.instance().focusChanged.connect(self._foco_mudou)
        self._fundacao_mudou()
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        self.atualizar_esquema()
        aplicar_estilo(self)

    # ------------------------------------------------------------------------------- tabelas de etapas e camadas
    def _tabela(self, nome, cabecalho) -> QTableWidget:
        t = QTableWidget(0, len(cabecalho))
        t.setObjectName(nome)
        t.setHorizontalHeaderLabels(cabecalho)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.verticalHeader().setVisible(False)
        t.setMinimumHeight(120)
        t.itemChanged.connect(self._entrada_mudou)
        return t

    def _botoes(self, rotulo, mais, tabela) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        b_mais, b_menos = QPushButton(f"+ {rotulo}"), QPushButton(f"− {rotulo}")
        b_mais.clicked.connect(mais)

        def tirar():
            if tabela.rowCount():
                tabela.removeRow(tabela.rowCount() - 1)
                self._entrada_mudou()
        b_menos.clicked.connect(tirar)
        lay.addWidget(b_mais)
        lay.addWidget(b_menos)
        lay.addStretch(1)
        return w

    @staticmethod
    def _nota(texto) -> QLabel:
        n = QLabel(texto)
        n.setWordWrap(True)
        n.setObjectName("textoSecundario")
        return n

    def _linha(self, tabela, valores, situacao=None) -> int:
        i = tabela.rowCount()
        tabela.blockSignals(True)
        tabela.insertRow(i)
        for j, v in enumerate(valores):
            tabela.setItem(i, j, QTableWidgetItem(v))
        if situacao is not None:
            combo = QComboBox()
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            combo.addItem("(herda)", None)
            for sit in SITUACOES_ETAPA:
                combo.addItem(sit, sit)
            combo.setCurrentIndex(max(0, combo.findData(situacao)))
            combo.currentIndexChanged.connect(self._entrada_mudou)
            tabela.setCellWidget(i, len(valores), combo)
        tabela.blockSignals(False)
        self._entrada_mudou()
        return i

    def _linha_etapa(self, *_a, nome=None, aterro=None, q=None, na=None, situacao=None) -> int:
        n = self.etapas.rowCount() + 1
        txt = lambda v, casas=2: "" if v is None else un.formatar_numero(v, casas)      # noqa: E731
        qq = None if q is None else un.de_interna(q, "pressao", self.u_pressao)
        return self._linha(self.etapas, (nome or f"Etapa {n}", txt(aterro), txt(qq, 3), txt(na)),
                           situacao=situacao or "")

    def _linha_camada(self, *_a, espessura=1.0, gama=18.0, phi=30.0, coesao=0.0, gama_sat=None, nome="") -> int:
        f = un.formatar_numero
        g = lambda v: "" if v is None else f(un.de_interna(v, "peso_especifico", self.u_peso), 4)   # noqa: E731
        return self._linha(self.camadas, (f(espessura, 2), g(gama), f(phi, 1),
                                          f(un.de_interna(coesao, "pressao", self.u_pressao), 3), g(gama_sat), nome))

    @staticmethod
    def _celula(tabela, i, j) -> str:
        item = tabela.item(i, j)
        return item.text().strip() if item is not None else ""

    def _ler(self, tabela, i, j, rotulo, obrigatorio=False):
        t = self._celula(tabela, i, j)
        if not t:
            if obrigatorio:
                raise ValueError(f"{rotulo}, linha {i + 1}: informe o valor")
            return None
        try:
            return un.ler_numero(t)
        except ValueError as erro:
            raise ValueError(f"{rotulo}, linha {i + 1}: {erro}") from erro

    def _etapas(self) -> list[cm.EtapaIsolada]:
        saida = []
        for i in range(self.etapas.rowCount()):
            q = self._ler(self.etapas, i, 2, "etapa")
            combo = self.etapas.cellWidget(i, 4)
            saida.append(cm.EtapaIsolada(
                self._celula(self.etapas, i, 0) or f"Etapa {i + 1}", self._ler(self.etapas, i, 1, "etapa"),
                None if q is None else un.para_interna(q, "pressao", self.u_pressao),
                self._ler(self.etapas, i, 3, "etapa"), combo.currentData() if combo is not None else None))
        return saida

    def _camadas(self) -> list:
        saida = []
        for i in range(self.camadas.rowCount()):
            ler = lambda j, obrig=True: self._ler(self.camadas, i, j, "camada", obrig)      # noqa: E731
            gs = ler(4, False)
            saida.append(cm.CamadaAterro(
                ler(0), un.para_interna(ler(1), "peso_especifico", self.u_peso), math.radians(ler(2)),
                un.para_interna(ler(3, False) or 0.0, "pressao", self.u_pressao),
                None if gs is None else un.para_interna(gs, "peso_especifico", self.u_peso),
                self._celula(self.camadas, i, 5)))
        return saida

    @property
    def com_estacas(self) -> bool:
        return self.fundacao.currentIndex() == 1

    def _fundacao_mudou(self, *_args) -> None:
        estacas, sond = self.com_estacas, self.capacidade_estaca.currentText() == cm.CAPACIDADE_SONDAGEM
        self.estacas_painel.setEnabled(estacas)
        self.estacas_painel.setVisible(estacas)
        self.sondagem_painel.setVisible(sond)
        self.com_compressao.setEnabled(not sond)                 # pela sondagem a compressão é a do FundaCalc
        self.compressao.setEnabled(not sond and self.com_compressao.isChecked())
        self.sigma.setEnabled(not estacas)
        if estacas and self.h.value() < ALTURA_BLOCO_ESTACAS - 1e-9:
            self.h.setValue(ALTURA_BLOCO_ESTACAS)          # o bloco do MuroCalc começa com 40 cm (D-148 do app)

    def _estacas(self) -> cm.EstacasIsoladas | None:
        if not self.com_estacas:
            return None
        f = lambda w: un.para_interna(w.value(), "forca", self.u_forca)      # noqa: E731
        camadas, spt = self.sondagem.dados()
        return cm.EstacasIsoladas(
            tipo=self.tipo_estaca.currentData(), diametro=self.diametro_estaca.value(),
            espacamento=self.s_estaca.value(), comprimento=self.L_estaca.value(),
            capacidade=self.capacidade_estaca.currentText(),
            compressao=f(self.compressao) if self.com_compressao.isChecked() else None,
            horizontal=f(self.horizontal) if self.com_horizontal.isChecked() else None,
            arrasamento=self.arrasamento.value(), nivel_agua=self.na_sond.value() if self.com_na_sond.isChecked()
            else None, camadas=camadas, spt=spt)

    def _texto_capacidade(self, fc) -> str:
        if fc is None:
            return ""
        t = lambda v: f"{un.formatar_numero(un.de_interna(v, 'forca', self.u_forca), 2)} {self.u_forca}"  # noqa: E731
        return (f"FundaCalc: Padm = {t(fc.padm_final)} por estaca ({fc.governante}), ponta a "
                f"{un.formatar_numero(fc.estaca.ponta, 2)} m na sondagem; tração admissível {t(fc.tracao.padm)} "
                f"({fc.tracao.criterio}). Detalhes na calculadora de estaca.")

    def _foco_mudou(self, _antes, agora) -> None:
        try:
            w, chave = agora, None
            while w is not None and chave is None:          # o editor de texto do QDoubleSpinBox é filho dele
                chave = self._campos_do_esquema.get(w)
                w = w.parentWidget()
            self.esquema.destacar(chave)
        except RuntimeError:                                 # a janela já foi destruída e o sinal é da aplicação
            pass

    def atualizar_esquema(self) -> None:
        """Redesenha a seção esquemática com os dados da lateral, sem validar (o erro aparece no Calcular)."""
        from estructo.fundacoes.muros.esquema import esquema
        try:
            d = self.dados()
            self.esquema.definir(esquema(d, self.u_pressao, self.q.value()))
        except (ValueError, ZeroDivisionError) as erro:
            self.esquema.definir(None, f"Seção indisponível: {erro}")

    def _entrada_mudou(self, *_args) -> None:
        if hasattr(self, "esquema"):
            self.atualizar_esquema()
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
            passivo=self.passivo.isChecked(), etapas=self._etapas(), camadas=self._camadas(),
            estacas=self._estacas())

    def calcular(self) -> bool:
        """Refaz o muro provisório com os dados da lateral e calcula (o mesmo motor do muro lançado)."""
        from estructo.modelo import Projeto
        try:
            d = self.dados()
            fc = cm.capacidade(d)
            ed, pav_id, muro = cm.modelo(d, fc)
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self.capacidade_txt.setText("")
            return False
        self.erro.setText("")
        self.capacidade_txt.setText(self._texto_capacidade(fc))
        if fc is not None:                     # o campo desabilitado mostra a Padm usada, não o valor informado antigo
            self.compressao.blockSignals(True)
            self.compressao.setValue(un.de_interna(fc.padm_final, "forca", self.u_forca))
            self.compressao.blockSignals(False)
        self.modelo = (ed, pav_id, muro)
        if self.calculo is not None:
            self.calculo.hide()
            self.calculo.setParent(None)
            self.calculo.deleteLater()
        projeto = Projeto(edificios=[ed], criterios=list(self.criterios))
        self.calculo = JanelaCalculoMuro(projeto, ed, pav_id, muro, parent=self, nota=NOTA,
                                         calculo=lambda p, e, m: cm.resultado(p, e, m, fc))
        self.calculo.recalcular_bt.hide()                  # o Calcular do cabeçalho refaz o muro e calcula
        self.lado.addWidget(self.calculo, 1)
        r = self.calculo.resultado
        if r.erro is not None:
            self.estado.definir(FALHA, r.erro)
        elif r.estado == es.ATENDE:
            self.estado.definir(ATUALIZADO, "todas as verificações atendem")
        else:
            self.estado.definir(ATUALIZADO, f"calculado: {r.estado.lower()} (linhas em vermelho na tabela)",
                                nao_atende=True)
        return r.erro is None

    @property
    def resultado(self):
        return self.calculo.resultado if self.calculo is not None else None

    def documentos_do_detalhe(self) -> list:
        """P.12d6: o detalhe do muro com o arranjo do último cálculo (os mesmos documentos do muro lançado, um por
        trecho), sem abrir o editor."""
        from estructo.aplicacoes import do_modelo as dmo
        from estructo.aplicacoes import muro_desenho as md
        from estructo_ui.exportar_calculadora import ErroExportacao
        if self.modelo is None or self.resultado is None:
            raise ErroExportacao("Sem resultado: clique em Calcular (F5).")
        ed, pav_id, muro = self.modelo
        try:
            return md.documentos(dmo.dados_do_muro(muro, self.resultado, ed, pav_id))
        except ValueError as erro:
            raise ErroExportacao(f"O detalhe do muro não sai: {erro}") from erro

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
