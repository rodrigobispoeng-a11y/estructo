"""P.12e1: calculadora de consolo com almofada de elastômero (Calculadora › Concreto armado › Ligações › Consolo, botão
`calculadora.consolo`; NBR 9062:2017).

À esquerda, a figura viva (3D cotado ou o corte com as armaduras) e os dados: reações, consolo, materiais, almofada e
critérios. À direita, as armaduras, as verificações do consolo e as da almofada na mesma janela (pedido do Eng. Rodrigo,
13/12/2026) e os avisos. A tela não calcula: monta a entrada de `concreto.consolo` e converte unidades.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                               QWidget)

from estructo import unidades as un
from estructo.concreto import consolo as cs
from estructo.concreto import pino_consolo as pn
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador,
                                            FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal, campo_numero, cartao,
                                            secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiConsolo
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.tema.qt import icone_claro
from estructo_ui.textos_tela import nas_unidades_da_tela

VISTA_3D = (0.9, -1.0, 0.55)             # «Ferros em 3D» abre de frente para a ponta, um pouco de cima


def _tabela(nome: str) -> QTableWidget:
    t = QTableWidget(0, 4)
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Limite", "Situação"))
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    return t


class CalculadoraConsolo(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de consolo")
        self.resize(1400, 880)
        self.resultado: cs.ResultadoConsolo | None = None
        self.janela_3d = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = cs.DadosConsolo()
        p = d.almofada

        def forca(valor: float, dica: str) -> QDoubleSpinBox:
            c = campo_numero(0.0, 1e4, un.de_interna(valor, "forca", self.u_forca), 3, self.u_forca)
            c.setToolTip(dica)
            return c

        def cm(valor: float, minimo: float, maximo: float) -> QDoubleSpinBox:
            return campo_numero(minimo, maximo, 100 * valor, 1, "cm")
        self.nome = QLineEdit(d.nome)
        self.fg = forca(d.fg, "Reação vertical permanente da viga, característica")
        self.fq = forca(d.fq, "Reação vertical variável, característica")
        self.hg = forca(d.hg, "Reação horizontal permanente (retração, fluência, protensão), característica")
        self.hq = forca(d.hq, "Reação horizontal variável (temperatura, vento, frenagem), característica")
        self.b = cm(d.b, 10, 300)
        self.comprimento = cm(d.comprimento, 10, 300)
        self.h_ponta = cm(d.h_ponta, 5, 300)
        self.h_misula = cm(d.h_misula, 0, 300)
        self.h_misula.setToolTip("O que a mísula acrescenta à altura da ponta até a face do pilar; 0 = altura constante")
        self.a = cm(d.a, 1, 300)
        self.a.setToolTip("Da face do pilar ao eixo da carga (o centro da almofada)")
        self.pilar = cm(d.pilar, 10, 500)
        self.pilar.setToolTip("Lado do pilar na direção do consolo: figura, detalhe e ancoragem do tirante")
        self.cobrimento = cm(d.cobrimento, 1.5, 10)
        self.cobrimento.setToolTip("Da face de cima à barra do tirante")
        self.fck = campo_numero(20, 90, d.fck, 0, "MPa")
        self.concretagem = QComboBox()
        for nome, mu in cs.MU.items():
            self.concretagem.addItem(f"{nome} (μ = {cs.texto(mu)})", nome)
        self.concretagem.setToolTip("Junta entre o consolo e o pilar: entra no tirante do consolo muito curto")
        self.direta = CampoSegmentado((("Direta", True), ("Indireta", False)), d.direta)
        self.direta.setToolTip("Carga em cima do consolo (direta) ou pendurada nele (indireta: biela com 85 %)")

        self.usar_almofada = QCheckBox("Verificar a almofada")
        self.usar_almofada.setChecked(True)
        self.fretada = CampoSegmentado((("Simples", False), ("Fretada", True)), p.fretada)
        self.fretada.setToolTip("Fretada: camadas de elastômero coladas entre chapas de aço, para reações maiores")
        self.camadas = campo_numero(1, 10, 3, 0)
        self.camadas.setToolTip("Camadas de elastômero entre as chapas; as chapas são uma a mais")
        self.chapa = campo_numero(1, 10, 1000 * p.chapa, 1, "mm")
        self.cob_v = campo_numero(2.5, 20, 1000 * p.cob_v, 1, "mm")
        self.cob_v.setToolTip("Elastômero acima e abaixo das chapas de fora")
        self.cob_l = campo_numero(4, 30, 1000 * p.cob_l, 1, "mm")
        self.cob_l.setToolTip("Elastômero além da borda das chapas")
        self.pa, self.pb = cm(p.a, 5, 100), cm(p.b, 5, 100)
        self.pa.setToolTip("Lado da almofada na direção do consolo, a que gira com a viga")
        self.ph = campo_numero(5, 50, 1000 * p.h, 0, "mm")
        self.ph.setToolTip("Simples: a espessura da almofada. Fretada: a de cada camada de elastômero")
        self.dureza = QComboBox()
        for dureza, g in cs.G_POR_DUREZA.items():
            self.dureza.addItem(f"{dureza} (G = {cs.texto(g)} MPa)", dureza)
        self.dureza.setCurrentIndex(self.dureza.findData(p.dureza))
        self.ug, self.uq = (campo_numero(0, 50, 1000 * v, 2, "mm") for v in (p.ug, p.uq))
        self.tg, self.tq = (campo_numero(0, 50, 1000 * v, 2, "‰ rad") for v in (p.theta_g, p.theta_q))
        self.sigma_adm = campo_numero(0, 20, p.sigma_adm, 1, "MPa")
        self.sigma_adm.setSpecialValueText("Automática")
        self.sigma_adm.setToolTip("Automática: 7 MPa na simples; 8 a 15 MPa na fretada, pelo lado a. Confira o catálogo do "
                                  "fabricante")

        q = pn.DadosPino()
        self.usar_pino = QCheckBox("Pino do consolo na viga")
        self.usar_pino.setToolTip("Barra em L no meio da largura, engastada no consolo e grauteada na bainha da viga")
        self.pino_phi = campo_numero(10, 40, q.phi, 1, "mm")
        self.pino_x = cm(q.x, 1, 300)
        self.pino_x.setToolTip("Da face do pilar ao eixo do pino. A menos de 4 diâmetros da ponta ele não conta; até 6, conta em parte")
        self.pino_altura = cm(q.altura, 1, 200)
        self.pino_altura.setToolTip("Quanto o pino sobe acima do topo do consolo")

        self.gama_f = campo_numero(1, 2, d.gama_f, 2)
        self.gama_n = campo_numero(1, 2, d.gama_n, 2)
        self.gama_n.setToolTip("Coeficiente de ajustamento da ligação (NBR 9062)")
        self.hk_min = campo_numero(0, 1, d.hk_min, 3, "Fk")
        self.hk_min.setToolTip("Menor força horizontal considerada, como fração da vertical")
        self.phi_costura = QComboBox()
        for phi in cs.BITOLAS_COSTURA:
            self.phi_costura.addItem(f"ø{cs.texto(phi)}", phi)
        self.phi_costura.setCurrentIndex(self.phi_costura.findData(d.phi_costura_min))
        self.s_costura = cm(d.s_costura, 5, 30)

        self.secoes = {
            "Reações": secao_formulario("Reações da viga (características)", "↧", (
                ("Nome", self.nome), ("Vertical permanente", self.fg), ("Vertical variável", self.fq),
                ("Horizontal permanente", self.hg), ("Horizontal variável", self.hq))),
            "Consolo": secao_formulario("Consolo", "◣", (
                ("Largura b", self.b), ("Comprimento", self.comprimento), ("Altura na ponta", self.h_ponta),
                ("Altura da mísula", self.h_misula), ("Distância a da carga", self.a), ("Lado do pilar", self.pilar),
                ("Cobrimento do tirante", self.cobrimento), ("fck", self.fck), ("Concretagem", self.concretagem),
                ("Carga", self.direta))),
            "Almofada": secao_formulario("Almofada de elastômero", "▬", (
                (None, self.usar_almofada), ("Tipo", self.fretada), ("Lado a (no consolo)", self.pa),
                ("Lado b (na largura)", self.pb),
                ("Espessura (da camada)", self.ph), ("Camadas de elastômero", self.camadas), ("Chapa de aço", self.chapa),
                ("Cobrimento vertical", self.cob_v), ("Cobrimento lateral", self.cob_l),
                ("Dureza Shore A", self.dureza), ("Desloc. permanente", self.ug),
                ("Desloc. variável", self.uq), ("Rotação permanente", self.tg), ("Rotação variável", self.tq),
                ("Tensão admissível", self.sigma_adm))),
            "Pino": secao_formulario("Pino", "┴", (
                (None, self.usar_pino), ("Diâmetro", self.pino_phi), ("Distância à face", self.pino_x),
                ("Altura acima do consolo", self.pino_altura))),
            "Critérios": secao_formulario("Critérios", "⚙", (
                ("γf", self.gama_f), ("γn", self.gama_n), ("Hk mínima", self.hk_min),
                ("Costura: menor bitola", self.phi_costura), ("Costura: maior espaçamento", self.s_costura)),
                aberta=False)}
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
        self.croqui = CroquiConsolo()
        quadro = QuadroEsquema(self.croqui, lambda: cenas.consolo(self.croqui), "Corte")
        quadro.setMinimumHeight(350)
        col.addWidget(cartao(quadro, "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(430)

        self.ind_tirante = CartaoIndicador("Tirante", "⫽⫽")
        self.ind_costura = CartaoIndicador("Costura (laços horizontais)", "☰")
        self.ind_estribos = CartaoIndicador("Estribos verticais", "⊓")
        indicadores = QHBoxLayout()
        indicadores.setSpacing(10)
        for c in (self.ind_tirante, self.ind_costura, self.ind_estribos):
            indicadores.addWidget(c, 1)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.tabela = _tabela("tabelaConsolo")
        self.tabela_almofada = _tabela("tabelaAlmofada")
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.abas = QTabWidget()
        self.abas.addTab(self.tabela, "Consolo")
        self.abas.addTab(self.tabela_almofada, "Almofada")
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addLayout(indicadores)
        ld.addWidget(self.resumo)
        ld.addWidget(self.abas, 3)
        ld.addWidget(QLabel("Avisos"))
        ld.addWidget(self.avisos, 1)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([450, 950])

        cabecalho = CabecalhoFerramenta("Calculadora de consolo")
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("botaoFerros3d")
        self.botao_3d.setIcon(icone_claro("vista3d"))
        self.botao_3d.setToolTip("Abre as armaduras do último cálculo no visualizador 3D, com o concreto translúcido, a almofada "
                                 "e os avisos de colisão")
        self.botao_3d.setProperty("papel", "secundario")
        self.botao_3d.setMinimumHeight(40)
        self.botao_3d.setIconSize(QSize(20, 20))
        self.botao_3d.clicked.connect(lambda *_: self.abrir_3d())
        cabecalho.adicionar_acao(self.botao_3d)
        self.mef_bt = QPushButton("Ver tensões")
        self.mef_bt.setIcon(icone_claro("mef_campo"))
        self.mef_bt.setIconSize(QSize(20, 20))
        self.mef_bt.setMinimumHeight(40)
        self.mef_bt.setToolTip("Abre o consolo, com esta armadura e estas cargas, na calculadora de elementos finitos: "
                               "tensões no concreto e no aço e a carga última")
        self.mef_bt.clicked.connect(lambda *_: self.ver_tensoes())
        cabecalho.adicionar_acao(self.mef_bt)
        cabecalho.adicionar_acao(self.calcular_bt)
        self.exportador = Exportador(self, "Calculadora de consolo",
                                     documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · consolo curto ou muito curto e almofada de "
                               "elastômero (NBR 9062:2017)", f"cm · mm · {self.u_forca}"))
        cc.addWidget(divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.concretagem, self.dureza, self.phi_costura):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.direta.escolhaAlterada.connect(self._entrada_mudou)
        self.usar_almofada.toggled.connect(self._ao_mudar_almofada)
        self.fretada.currentIndexChanged.connect(self._ao_mudar_almofada)
        self.usar_pino.toggled.connect(self._ao_mudar_almofada)
        self._ligar_campos_da_almofada()
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        else:
            self.croqui.definir(self.dados())
        aplicar_estilo(self)

    def _ligar_campos_da_almofada(self) -> None:
        usar = self.usar_almofada.isChecked()
        for w in (self.fretada, self.pa, self.pb, self.ph, self.dureza, self.ug, self.uq, self.tg, self.tq, self.sigma_adm):
            w.setEnabled(usar)
        for w in (self.camadas, self.chapa, self.cob_v, self.cob_l):
            w.setEnabled(usar and bool(self.fretada.valor()))
        for w in (self.pino_phi, self.pino_x, self.pino_altura):
            w.setEnabled(self.usar_pino.isChecked())

    def _ao_mudar_almofada(self, *_args) -> None:
        self._ligar_campos_da_almofada()
        self._entrada_mudou()

    def _entrada_mudou(self, *_args) -> None:
        self.croqui.definir(self.dados())
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> cs.DadosConsolo:
        fg, fq, hg, hq = (un.para_interna(w.value(), "forca", self.u_forca) for w in (self.fg, self.fq, self.hg, self.hq))
        almofada = cs.DadosAlmofada(
            self.pa.value() / 100, self.pb.value() / 100, self.ph.value() / 1000, self.dureza.currentData(),
            self.ug.value() / 1000, self.uq.value() / 1000, self.tg.value() / 1000, self.tq.value() / 1000,
            self.sigma_adm.value(), int(self.camadas.value()) if self.fretada.valor() else 0, self.chapa.value() / 1000,
            self.cob_v.value() / 1000, self.cob_l.value() / 1000) if self.usar_almofada.isChecked() else None
        pino = pn.DadosPino(self.pino_phi.value(), self.pino_x.value() / 100, self.pino_altura.value() / 100,
                            *((almofada.altura, (almofada.a, almofada.b)) if almofada else ())) if self.usar_pino.isChecked() else None
        return cs.DadosConsolo(
            self.nome.text().strip() or "CS1", self.b.value() / 100, self.comprimento.value() / 100,
            self.h_ponta.value() / 100, self.h_misula.value() / 100, self.a.value() / 100, self.pilar.value() / 100,
            self.cobrimento.value() / 100, self.fck.value(), fg, fq, hg, hq, self.hk_min.value(), self.gama_f.value(),
            self.gama_n.value(), self.concretagem.currentData(), bool(self.direta.valor()), self.phi_costura.currentData(),
            self.s_costura.value() / 100, almofada, pino)

    def _forca(self, v: float) -> str:
        return f"{un.formatar_numero(un.de_interna(v, 'forca', self.u_forca), 2)} {self.u_forca}"

    def _preencher(self, tabela: QTableWidget, verificacoes) -> None:
        tabela.setRowCount(len(verificacoes))
        for i, v in enumerate(verificacoes):
            def valor(x: float, unidade: str = v.unidade) -> str:
                return self._forca(x) if unidade == "kN" else f"{un.formatar_numero(x, 2)} {unidade}"
            colunas = (v.nome, valor(v.solicitante), ("≥ " if v.minimo else "≤ ") + valor(v.limite),
                       "Atende" if v.ok else "Não atende")
            for j, texto in enumerate(colunas):
                tabela.setItem(i, j, QTableWidgetItem(texto))

    def calcular(self) -> bool:
        d = self.dados()
        try:
            r = cs.calcular(d)
        except ValueError as erro:
            self.resultado = None
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            for c in (self.ind_tirante, self.ind_costura, self.ind_estribos):
                c.definir("—")
            for t in (self.tabela, self.tabela_almofada):
                t.setRowCount(0)
            self.resumo.setText("")
            self.avisos.clear()
            self.croqui.definir(d)
            return False
        self.erro.setText("")
        self.resultado = r
        n = un.formatar_numero
        self.ind_tirante.definir(f"{r.n} ø{cs.texto(r.phi)}", f"calculado {n(r.as_tir, 2)} cm² · adotado {n(r.as_ef, 2)} cm²")
        self.ind_costura.definir(f"{r.camadas_cost} ø{cs.texto(r.phi_cost)} c/{n(100 * r.s_cost, 0)}",
                                 f"2 ramos · calculado {n(r.as_cost, 2)} cm² · adotado {n(r.as_cost_ef, 2)} cm²")
        self.ind_estribos.definir(f"{r.n_transv} ø{cs.texto(r.phi_transv)} c/{n(100 * r.s_transv, 0)}",
                                  f"2 ramos · mínimo {n(r.as_transv, 2)} cm² · adotado {n(r.as_transv_ef, 2)} cm²")
        self.resumo.setText(
            f"{d.nome}: consolo {r.tipo}, a/d = {n(d.a / r.d, 2)}, d = {n(100 * r.d, 1)} cm. Vd = {self._forca(r.vd)}, "
            f"Hd = {self._forca(r.hd)}. Tirante: {n(r.as_v, 2)} cm² da vertical + {n(r.as_h, 2)} cm² da horizontal; mínimo "
            f"{n(r.as_min, 2)} cm²."
            + (f" Pino ø{cs.texto(d.pino.phi)}: resiste a {self._forca(r.pino.rd)} na horizontal"
               + ("." if r.pino.resiste else ", menos que Hd, mas o atrito da almofada basta." if r.pino.ok else ", menos que Hd: não basta.") if r.pino is not None else ""))
        self._preencher(self.tabela, r.verificacoes)
        self._preencher(self.tabela_almofada, r.almofada.verificacoes if r.almofada is not None else ())
        self.abas.setTabEnabled(1, r.almofada is not None)
        self.abas.setTabText(1, "Almofada" if r.almofada is None or r.almofada.ok else "Almofada (não atende)")
        self.croqui.definir(d, r)
        self.avisos.clear()
        self.avisos.addItems([nas_unidades_da_tela(a) for a in r.avisos] or ["Sem avisos."])
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende",
                            nao_atende=not r.ok)
        return True

    def ver_tensoes(self):
        """O consolo como está na tela, no MEF: calcula o que faltar e abre na carga última. Devolve a janela."""
        if self.estado.estado != ATUALIZADO and not self.calcular():
            return None
        from estructo.mef import consolo as mc
        from estructo_ui.mef.janela import ULTIMA, CalculadoraMEF
        j = getattr(self, "_mef", None)
        if j is None or j.fechada:
            j = self._mef = CalculadoraMEF()
        if not j.abrir_modelo(mc.modelo(self.resultado)):
            return None
        j.show()
        j.raise_()
        j.activateWindow()
        j.calcular()
        j.pg_ultima.escolher(mc.ULTIMA)                      # a da janela já aberta pode ser outra
        j.faixa.setCurrentIndex(ULTIMA)
        j.calcular_ultima()
        j.avisar("O pilar é suposto: um trecho acima e outro abaixo, com aço de folga. Ajuste-o na aba Armaduras se quiser.")
        return j

    def documentos_do_detalhe(self) -> list:
        """A elevação, os cortes, as formas das barras e a tabela de ferros."""
        from estructo.aplicacoes import consolo_desenho
        return [consolo_desenho.documento(self.resultado)] if self.resultado is not None else []

    def abrir_3d(self):
        """As armaduras do último cálculo em «Ferros em 3D» (P.12e1d), a mesma janela das vigas e dos pilares."""
        if self.resultado is None or self.estado.estado != ATUALIZADO:
            self.erro.setText("⚠ Clique em Calcular antes de abrir os ferros em 3D.")
            return None
        from estructo.colisao import consolo_3d, realista
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if self.janela_3d is not None:
            self.janela_3d.close()
        r = self.resultado
        barras, hospedeiros, contatos = consolo_3d.barras_consolo(r)
        barras = realista.da_peca(barras, hospedeiros, contatos)
        j = JanelaArmaduras3D(barras, hospedeiros, titulo=r.dados.nome, parent=self, contatos=contatos,
                              pecas=consolo_3d.almofada(r))
        j.motivo_sem_aceitar = "As barras vêm do cálculo: corrija nos dados da calculadora"
        j.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        j.destroyed.connect(lambda *_, j=j: self._fechou_3d(j))
        self.janela_3d = j
        j.show()
        j.vista.orientar(VISTA_3D)
        j.raise_()
        j.activateWindow()
        return j

    def _fechou_3d(self, j) -> None:
        if self.janela_3d is j:
            self.janela_3d = None
