"""U.12e: janela da calculadora de pilar isolado (aba Calculadora, botão `calculadora.pilar`; P.12).

Um lance retangular com uma combinação de ELU: o formulário fica à esquerda e o resultado à direita, refeito a cada
campo válido, sem botão "Aplicar" (padrão da família e da calculadora de viga). O botão "Interação N-Mx-My" abre o
visualizador do pilar (U.12) com a seção escolhida e as seções verificadas. Sem cálculo aqui: tudo vem de
`estructo.pilares.calculadora`. Forças e momentos na unidade de apresentação do perfil (tf e tf·m no perfil TQS); o
núcleo recebe kN e kN·m. As opções do pilar vêm da Central de critérios do projeto aberto (U.10e) ou dos padrões.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as u
from estructo.pilares import calculadora as calc
from estructo.pilares.arranjos import SemArranjo
from estructo.pilares.obliqua import (
    METODO_CURVATURA,
    METODO_KAPPA_DIRETO,
    METODO_KAPPA_ITERATIVO,
    METODO_NM1R,
)
from estructo_ui.entrada import CampoNumerico
from estructo_ui.ferramenta_isolada import (
    botao_calcular, marcar_desatualizado,
    ATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo, Rodape, SecaoRecolhivel, aplicar_estilo)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.pilares.desenho_secao import DesenhoSecao
from estructo_ui.tema import CORES
from estructo_ui.exportar_calculadora import Exportador

FORMAS_PILAR = (("retangular", "Retangular"), ("L", "Em L"), ("U", "Em U"), ("vazada", "Vazada"),
               ("circular", "Circular"))                                              # U.10b2e, U.10b2m
CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
ESTRIBOS = (None, 5.0, 6.3, 8.0, 10.0, 12.5)       # None: o de menor consumo entre as bitolas dos critérios (U.10c2)
METODOS = ((METODO_CURVATURA, "Curvatura aproximada (15.8.3.3.2)"),
           (METODO_KAPPA_ITERATIVO, "Rigidez κ aproximada, iterativa (15.8.3.3.3)"),
           (METODO_KAPPA_DIRETO, "Rigidez κ aproximada, direta (15.8.3.3.3)"),
           (METODO_NM1R, "Diagrama N-M-1/r (15.8.3.3.4)"))

# P.12d2: colunas da aba Seções verificadas (unidades do perfil), com a explicação na dica
COLUNAS_SECOES = (("Seção", "Estação do lance; a envoltória mínima e as intermediárias do método geral entram pela pior"),
                  ("Nd ({uf})", "Força normal de cálculo, compressão positiva"),
                  ("Mx ({um})", "Momento total em x na convenção da entrada"),
                  ("My ({um})", "Momento total em y na convenção da entrada"),
                  ("Aproveitamento", "|M|/|MR| com N constante; atende até 1,000"),
                  ("Situação", "Resultado da verificação desta seção"),
                  ("Origem dos esforços", "1ª ordem, Md,tot da 2ª ordem local ou momento mínimo, como o cálculo "
                                          "informa"))

NOMES_SECAO = {"topo": "topo", "base": "base", "intermediaria": "intermediária",
               "max_1a_ordem": "máximo de 1ª ordem", "envoltoria_minima": "envoltória mínima"}


def _n(v: float, casas: int = 2) -> str:
    if round(v, casas) == 0:
        v = 0.0                                     # sem "-0,00"
    return f"{v:.{casas}f}".replace(".", ",")


_Cartao = CartaoIndicador      # P.12d4: o indicador passou a ser comum às ferramentas isoladas


class PainelResumo(QWidget):
    """P.12d2: aba Resumo, no arranjo da proposta: situação das verificações executadas; armadura, As e
    aproveitamento em destaque; seção que governa com a barra do aproveitamento (limite 1,000, sem faixa inventada);
    a seção com o arranjo real e as cotas; as seções verificadas; estribos; alternativas recusadas recolhidas."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("resumoPilar")
        self.faixa = QFrame()
        self.faixa.setObjectName("faixaSituacao")
        lf = QHBoxLayout(self.faixa)
        lf.setContentsMargins(12, 8, 12, 8)
        self.texto_situacao = QLabel()
        self.texto_situacao.setObjectName("textoSituacao")
        self.texto_situacao.setWordWrap(True)
        lf.addWidget(self.texto_situacao, 1)
        self.situacao = self.texto_situacao               # compatibilidade com quem lê a situação
        self.armadura = _Cartao("Armadura", "⫽⫽")
        self.area = _Cartao("As", "Aₛ")
        self.aproveitamento = _Cartao("Aproveitamento", "▮▮")
        kpis = QHBoxLayout()
        kpis.setSpacing(10)
        for c in (self.armadura, self.area, self.aproveitamento):
            kpis.addWidget(c, 1)
        self.governante = _Cartao("Seção que governa a verificação")
        self.barra = QProgressBar()
        self.barra.setObjectName("barraAproveitamento")
        self.barra.setRange(0, 1000)
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(14)
        self.texto_barra = QLabel()
        self.texto_barra.setObjectName("textoBarra")
        gov = QFrame()
        gov.setObjectName("cartaoFerramenta")
        gov.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lg = QHBoxLayout(gov)
        lg.setContentsMargins(0, 0, 14, 0)
        self.governante.setObjectName("semBorda")
        lg.addWidget(self.governante, 2)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setObjectName("separadorContexto")
        lg.addWidget(sep)
        cb = QVBoxLayout()
        cb.addWidget(self.texto_barra)
        cb.addWidget(self.barra)
        lg.addLayout(cb, 3)
        self.desenho = DesenhoSecao()
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaResumoSecoes")
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.verticalHeader().setDefaultSectionSize(32)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.estribo = _Cartao("Estribos do lance", "▢")
        self.estribo.setObjectName("cartaoEstribo")
        self.avisos = QLabel()
        self.avisos.setWordWrap(True)
        self.avisos.setTextFormat(Qt.TextFormat.RichText)
        direita = QVBoxLayout()
        direita.addWidget(self.tabela, 1)
        direita.addWidget(self.estribo)
        direita.addWidget(self.avisos)
        meio = QHBoxLayout()
        meio.setSpacing(14)
        meio.addWidget(QuadroEsquema(self.desenho, lambda: cenas.pilar(self.desenho.secao, self.desenho.comprimento),
                                     "Seção", abrir_3d=False), 2)      # abre na seção, que mostra as barras do resultado
        meio.addLayout(direita, 3)
        self.recusadas = SecaoRecolhivel("Alternativas recusadas", aberta=False)
        self.lista_recusadas = QListWidget()
        self.lista_recusadas.setMaximumHeight(140)
        self.recusadas.layout_conteudo.addWidget(self.lista_recusadas)
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 12, 12, 12)
        col.setSpacing(10)
        col.addWidget(self.faixa)
        col.addLayout(kpis)
        col.addWidget(gov)
        col.addLayout(meio, 1)
        col.addWidget(self.recusadas)

    def _situacao(self, texto: str, tipo: str) -> None:
        self.texto_situacao.setText(texto)
        self.faixa.setProperty("aviso", tipo)
        cor = CORES.verde_ok if tipo == "ok" else CORES.vermelho
        self.texto_situacao.setStyleSheet(f"color:{cor}; font-weight:700; font-size:12pt;")
        self.faixa.style().unpolish(self.faixa)
        self.faixa.style().polish(self.faixa)

    def mostrar(self, r, erro, rotulo, unidades, linhas=()) -> None:
        if r is None:
            for c in (self.armadura, self.area, self.governante, self.aproveitamento, self.estribo):
                c.definir("—")
            self._situacao(f"✕ Sem resultado: {erro or ''}", "erro")
            self.barra.setValue(0)
            self.texto_barra.setText("Aproveitamento: —")
            self.tabela.setRowCount(0)
            self.avisos.setText("")
            self.lista_recusadas.clear()
            self.recusadas.definir_titulo("Alternativas recusadas")
            self.desenho.mostrar(None)
            return
        uf, um, kf, km = unidades
        e = r.escolha
        g = e.resultado.governante()
        mx, my = calc.momentos_globais(g.secao)
        self._situacao("✓ Atende às verificações executadas" if r.ok else "✕ NÃO atende às verificações executadas",
                       "ok" if r.ok else "erro")
        desc = e.arranjo.descricao()
        principal, _, resto = desc.partition(" (")
        self.armadura.definir(principal, f"({resto}" if resto else "")
        self.area.definir(f"{_n(e.arranjo.area * 1e4)} cm²", f"ρ = {_n(100 * r.taxa)} %")
        ok_g = g.aproveitamento <= 1.0 + 1e-9
        self.aproveitamento.definir(_n(g.aproveitamento, 3), "limite 1,000", None if ok_g else CORES.vermelho)
        self.governante.definir(rotulo(g).capitalize(), f"Nd = {_n(g.secao.n / kf)} {uf}; Mx = {_n(mx / km)} e "
                                                        f"My = {_n(my / km)} {um}")
        self.texto_barra.setText(f"Aproveitamento: <b>{_n(g.aproveitamento, 3)}</b> de 1,000")
        self.barra.setValue(min(1000, round(g.aproveitamento * 1000)))
        self.barra.setProperty("estado", "ok" if ok_g else "erro")
        self.barra.style().unpolish(self.barra)
        self.barra.style().polish(self.barra)
        cab = ["Seção", f"Nd ({uf})", f"Mx ({um})", f"My ({um})", "Aprov."]
        self.tabela.setHorizontalHeaderLabels(cab)
        self.tabela.horizontalHeaderItem(4).setToolTip("Aproveitamento |M|/|MR| com N constante (limite 1,000)")
        self.tabela.setRowCount(len(linhas))
        for k, (nome, valores, gov_) in enumerate(linhas):
            for j, v in enumerate((nome.capitalize(),) + tuple(valores)):
                item = QTableWidgetItem(v)
                if j:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if gov_:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                    item.setBackground(QColor(CORES.selecao_lista))
                self.tabela.setItem(k, j, item)
        tr = r.transversal
        self.estribo.definir(tr.texto(), ("governa " + tr.governa if tr.governa else "") +
                             ("" if tr.ok else " — NÃO atende (bielas ou sem bitola)"),
                             None if tr.ok else CORES.vermelho)
        avisos = [f"<span style='color:{CORES.vermelho}'>✕ <b>Pendente:</b> {html.escape(p)}</span>"
                  for p in r.pendencias]
        for nome, c in (("Vx", r.cortante_x), ("Vy", r.cortante_y)):
            if not c.ok_biela:
                avisos.append(f"<span style='color:{CORES.vermelho}'>✕ {nome}: biela esmagada</span>")
        self.avisos.setText("<br>".join(avisos))
        self.avisos.setVisible(bool(avisos))
        self.lista_recusadas.clear()
        self.lista_recusadas.addItems([f"{a.descricao()}: {m}" for a, m in e.recusados])
        self.recusadas.definir_titulo(f"Alternativas de armadura descartadas ({len(e.recusados)})")
        self.desenho.mostrar(e.secao)


def _combo(nome: str, opcoes, atual, rotulos=None) -> QComboBox:
    c = QComboBox()
    c.setObjectName(nome)
    for i, o in enumerate(opcoes):
        c.addItem(rotulos[i] if rotulos else f"{o:g}".replace(".", ","), o)
    c.setCurrentIndex(list(opcoes).index(atual))
    return c


def _opcoes_do_pai(pai):
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios

    projeto = getattr(pai, "projeto", None)
    try:
        return opcoes_dos_criterios(projeto.criterios if projeto is not None else ())
    except ValueError:
        return OpcoesPilar()


class JanelaCalculadoraPilar(QDialog):
    def __init__(self, pai: QWidget | None = None, perfil: str | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCalculadoraPilar")
        self.setWindowTitle("Calculadora de pilar de concreto armado")
        self.resize(1280, 800)
        self.resultado: calc.ResultadoPilar | None = None
        self.erro: str | None = None
        self.opcoes = _opcoes_do_pai(pai)
        self._interacao = None
        self.painel_verificacao = None                 # R.15: o resultado do pilar do modelo que abriu a calculadora
        self._entre_travamentos = False                # D-2280, do lance do modelo

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda *_: self._entrada_mudou())
            return c

        d0 = calc.DadosPilar()
        self.forma = _combo("formaPilar", tuple(k for k, _ in FORMAS_PILAR), "retangular",
                            rotulos=[t for _, t in FORMAS_PILAR])
        self.esp_x = campo("espX", "dimensao_secao", d0.esp_x, minimo=0.10, maximo=2.0)
        self.esp_y = campo("espY", "dimensao_secao", d0.esp_y, minimo=0.10, maximo=2.0)
        # U.10b2m: aba da direita da U (U.10b2k); 0 = igual à da esquerda
        self.esp_x2 = campo("espX2", "dimensao_secao", d0.esp_x2, minimo=0.0, maximo=2.0)
        self.h2 = campo("h2", "dimensao_secao", d0.h2, minimo=0.0, maximo=5.0)
        self.b = campo("b", "dimensao_secao", d0.b, minimo=0.12, maximo=3.0)
        self.h = campo("h", "dimensao_secao", d0.h, minimo=0.12, maximo=5.0)
        self.cobrimento = campo("cobrimento", "dimensao_secao", d0.cobrimento, minimo=0.015, maximo=0.10)
        self.comprimento = campo("comprimento", "comprimento", d0.comprimento, minimo=0.5, maximo=30.0)
        self.le_x = campo("leX", "comprimento", d0.le_x, minimo=0.5, maximo=60.0)
        self.le_y = campo("leY", "comprimento", d0.le_y, minimo=0.5, maximo=60.0)
        self.fck = _combo("fck", CLASSES, 30)
        self.estribo = _combo("estribo", ESTRIBOS, 5.0,
                              rotulos=["automático"] + [f"{e:g}".replace(".", ",") for e in ESTRIBOS[1:]])
        self.metodo = _combo("metodo", tuple(m for m, _ in METODOS), METODO_CURVATURA,
                             rotulos=[t for _, t in METODOS])
        self.n = campo("n", "forca", d0.n)
        self.mx_topo = campo("mxTopo", "momento", 0.0)
        self.my_topo = campo("myTopo", "momento", 0.0)
        self.mx_base = campo("mxBase", "momento", 0.0)
        self.my_base = campo("myBase", "momento", 0.0)
        self.vx = campo("vx", "forca", 0.0)
        self.vy = campo("vy", "forca", 0.0)
        self.t = campo("t", "momento", 0.0)
        for c in (self.fck, self.estribo, self.metodo, self.forma):
            c.currentIndexChanged.connect(lambda *_: self._entrada_mudou())

        # P.12d2 (proposta de 14/11/2026): entrada em seções recolhíveis numa lateral redimensionável; resultado em
        # abas (Resumo, Seções verificadas, Memória, Interação) com a faixa do estado real acima
        form = QWidget()
        coluna = QVBoxLayout(form)
        coluna.setContentsMargins(0, 0, 6, 0)
        coluna.setSpacing(10)
        self._form_de: dict = {}
        self.secoes: dict[str, SecaoRecolhivel] = {}

        simbolos = {"Geometria e materiais": "⬡", "Lance e estabilidade": "↕", "Esforços de cálculo": "⤓",
                    "Cortantes e torção": "⟲"}

        def secao(titulo, linhas, extra=None):
            sec = SecaoRecolhivel(titulo, simbolo=simbolos.get(titulo, ""))
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                f.addRow(rot, w)
                self._form_de[w] = f
            sec.layout_conteudo.addLayout(f)
            if extra is not None:
                sec.layout_conteudo.addWidget(extra)
            coluna.addWidget(sec)
            self.secoes[titulo] = sec
            return sec

        secao("Geometria e materiais", (("Forma", self.forma), ("b (em x)", self.b), ("h (em y)", self.h),
                                        ("Espessura em x (pernas em y)", self.esp_x),
                                        ("Espessura em y (pernas em x)", self.esp_y),
                                        ("Espessura da aba direita (0 = igual)", self.esp_x2),
                                        ("Altura da aba direita (0 = h)", self.h2), ("Cobrimento", self.cobrimento),
                                        ("fck (MPa)", self.fck), ("Ø estribo (mm)", self.estribo)))
        secao("Lance e estabilidade", (("Comprimento", self.comprimento), ("ℓe para Mx", self.le_x),
                                       ("ℓe para My", self.le_y), ("Método", self.metodo)))
        # Mx e My de topo e base numa matriz (linhas: topo e base; colunas: Mx e My)
        matriz = QWidget()
        g = QGridLayout(matriz)
        g.setContentsMargins(0, 4, 0, 0)
        um = u.unidade_de_apresentacao("momento", perfil)
        for j, rot in enumerate((f"Mx ({um})", f"My ({um})")):
            r = QLabel(f"<b>{rot}</b>")
            r.setAlignment(Qt.AlignmentFlag.AlignCenter)
            g.addWidget(r, 0, j + 1)
        for i, (rot, mx, my) in enumerate((("Topo", self.mx_topo, self.my_topo),
                                            ("Base", self.mx_base, self.my_base))):
            g.addWidget(QLabel(rot), i + 1, 0)
            g.addWidget(mx, i + 1, 1)
            g.addWidget(my, i + 1, 2)
        nota = QLabel("Esforços de cálculo de 1ª ordem, já majorados e com a 2ª ordem global se houver. N > 0 "
                      "comprime; My > 0 comprime o lado +x e Mx > 0 o lado −y. A 2ª ordem local e o momento "
                      "mínimo saem do cálculo.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        sec = secao("Esforços de cálculo", (("Nd (+ compressão)", self.n),))
        sec.layout_conteudo.addWidget(matriz)
        sec.layout_conteudo.addWidget(nota)
        secao("Cortantes e torção", (("Vx", self.vx), ("Vy", self.vy), ("T (torção)", self.t))).definir_aberta(False)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form)
        rolagem.setMinimumWidth(360)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # 06/12/2026 (Eng. Rodrigo): abrir ou recolher uma seção não muda a largura dos quadros (a barra de rolagem
        # que aparecia e sumia comia 10 px da coluna)
        rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

        self.saida = QTextBrowser()                       # Memória (texto completo, com as referências)
        self.saida.setObjectName("resultadoCalculadoraPilar")
        self.botao_interacao = QPushButton("Interação N-Mx-My")
        self.botao_interacao.setObjectName("abrirInteracao")
        self.botao_interacao.setToolTip("Abre a aba da interação com a seção escolhida")
        self.botao_interacao.clicked.connect(self.abrir_interacao)
        cabecalho = self._cabecalho = CabecalhoFerramenta("Pilar isolado")
        self.calcular_bt = botao_calcular(self.recalcular)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Pilar isolado", documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        cabecalho.adicionar_acao(self.botao_interacao)
        unidades = " · ".join(u.unidade_de_apresentacao(g, perfil) for g in ("dimensao_secao", "forca", "momento"))
        self.faixa_info = FaixaInfo("Cálculo isolado · não vinculado ao modelo nem ao pórtico", unidades)
        self.faixa_estado = FaixaEstado()
        self.rodape = Rodape()
        self.rodape.adicionar(self.faixa_estado, 1)

        self.resumo = PainelResumo()
        self.tabela_secoes = QTableWidget(0, len(COLUNAS_SECOES))
        self.tabela_secoes.setObjectName("tabelaSecoesVerificadas")
        self.tabela_secoes.verticalHeader().setVisible(False)
        self.tabela_secoes.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_secoes.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela_secoes.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela_secoes.setAlternatingRowColors(True)
        self.tabela_secoes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela_secoes.horizontalHeader().setStretchLastSection(True)
        self.tabela_secoes.itemSelectionChanged.connect(self._secao_escolhida)
        self.nota_secoes = QLabel()
        self.nota_secoes.setWordWrap(True)
        self.nota_secoes.setObjectName("textoSecundario")
        aba_secoes = QWidget()
        cs = QVBoxLayout(aba_secoes)
        cs.addWidget(self.tabela_secoes, 1)
        cs.addWidget(self.nota_secoes)
        self.aba_interacao = QWidget()
        self._lay_interacao = QVBoxLayout(self.aba_interacao)
        self._lay_interacao.setContentsMargins(0, 0, 0, 0)
        self._sem_interacao = QLabel()
        self._sem_interacao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sem_interacao.setWordWrap(True)
        self._lay_interacao.addWidget(self._sem_interacao)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasCalculadoraPilar")
        self.abas.addTab(self.resumo, "Resumo")
        self.abas.addTab(aba_secoes, "Seções verificadas")
        self.abas.addTab(self.saida, "Memória")
        self.abas.addTab(self.aba_interacao, "Interação N-Mx-My")
        self.abas.currentChanged.connect(self._aba_mudou)
        icones = ("☰", "▦", "▤", "∧")
        for k, ic in enumerate(icones):
            self.abas.setTabText(k, f"{ic}  {self.abas.tabText(k)}")
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.addWidget(self.abas, 1)
        divisor = self._divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([420, 1100])
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(0)
        caixa.addWidget(cabecalho)
        corpo = QWidget()
        lc = QVBoxLayout(corpo)
        lc.setContentsMargins(12, 10, 12, 10)
        lc.setSpacing(10)
        lc.addWidget(self.faixa_info)
        self._corpo = lc
        lc.addWidget(divisor, 1)
        divisor.setHandleWidth(10)
        caixa.addWidget(corpo, 1)
        caixa.addWidget(self.rodape)
        aplicar_estilo(self)
        self._indice_secao = None                          # índice em verificadas da linha escolhida
        self._mostradas: list = []
        self.recalcular()

    def _entrada_mudou(self) -> None:
        """06/12/2026 (Eng. Rodrigo): sem cálculo em tempo real; só a visibilidade dos campos acompanha a forma e o
        resultado fica como desatualizado até o Calcular."""
        if not hasattr(self, "saida"):
            return
        self._visibilidade()
        marcar_desatualizado(self.faixa_estado)
        self._desenhar_geometria()

    def _desenhar_geometria(self) -> None:
        """07/12/2026 (Eng. Rodrigo): a seção acompanha os campos de geometria na hora, sem calcular; as barras saem
        do desenho até o Calcular (a seção de concreto é a mesma que o Calcular monta, `calc.lance_e_esforcos`)."""
        d = self.dados()
        self.resumo.desenho.comprimento = d.comprimento if d is not None else None
        secao = None
        if d is not None:
            try:
                secao = calc.lance_e_esforcos(d)[0].secao
            except ValueError:
                secao = None
        self.resumo.desenho.mostrar(secao, "Armadura: clique em Calcular (F5)" if secao is not None else "")

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def dados(self) -> calc.DadosPilar | None:
        """Os dados do formulário em m, kN e kN·m, ou None se algum campo está inválido."""
        campos = (self.b, self.h, self.cobrimento, self.comprimento, self.le_x, self.le_y, self.n, self.mx_topo,
                  self.my_topo, self.mx_base, self.my_base, self.vx, self.vy, self.t)
        forma = self.forma.currentData()
        circular = forma == "circular"
        if circular:                                      # U.10b2m: h = b (diâmetro); o campo h fica escondido
            campos = tuple(c for c in campos if c is not self.h)
        if forma in ("L", "U", "vazada"):
            campos += (self.esp_x, self.esp_y)
        if forma == "U":
            campos += (self.esp_x2, self.h2)
        if any(c.valor() is None for c in campos):
            return None
        u_ = forma == "U"
        return calc.DadosPilar(
            forma=forma, esp_x=self.esp_x.valor() or 0.0, esp_y=self.esp_y.valor() or 0.0,
            esp_x2=(self.esp_x2.valor() or 0.0) if u_ else 0.0, h2=(self.h2.valor() or 0.0) if u_ else 0.0,
            b=self.b.valor(), h=self.b.valor() if circular else self.h.valor(), comprimento=self.comprimento.valor(), le_x=self.le_x.valor(),
            le_y=self.le_y.valor(), fck=float(self.fck.currentData()), cobrimento=self.cobrimento.valor(),
            estribo_mm=self.estribo.currentData(), metodo=self.metodo.currentData(), n=self.n.valor(),
            mx_topo=self.mx_topo.valor(), my_topo=self.my_topo.valor(), mx_base=self.mx_base.valor(),
            my_base=self.my_base.valor(), vx=self.vx.valor(), vy=self.vy.valor(), t=self.t.valor(),
            opcoes=self.opcoes, le_entre_travamentos=self._entre_travamentos)

    def documentos_do_detalhe(self) -> list:
        """P.12d6b: o detalhe do lance pelo desenho dos pilares do modelo (`calculadoras_detalhe.documento_pilar`)."""
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        d = self.dados()
        return [cdet.documento_pilar(d, self.resultado)] if self.resultado is not None and d is not None else []

    def _visibilidade(self) -> None:
        """U.10b2e/f: L, U e vazada mostram as espessuras e saem com o método geral; cortante e torção pelas almas e
        pelos retângulos (U.10b2f). U.10b2m: a U mostra a aba da direita; a circular só o diâmetro (no campo b)."""
        forma = self.forma.currentData()
        poli = forma in ("L", "U", "vazada")
        for w, ver in ((self.esp_x, poli), (self.esp_y, poli), (self.metodo, forma == "retangular"),
                       (self.esp_x2, forma == "U"), (self.h2, forma == "U"), (self.h, forma != "circular")):
            self._form_de[w].setRowVisible(w, ver)
        self._form_de[self.b].labelForField(self.b).setText("Diâmetro" if forma == "circular" else "b (em x)")

    def recalcular(self) -> None:
        if not hasattr(self, "saida"):
            return
        self._visibilidade()
        d = self.dados()
        self.resumo.desenho.comprimento = d.comprimento if d is not None else None
        if d is None:
            self.resultado, self.erro = None, "Corrija os campos marcados."
        else:
            try:
                self.resultado, self.erro = calc.calcular(d), None
            except (SemArranjo, ValueError) as e:
                self.resultado, self.erro = None, str(e)
        self._mostrar_resultado("Resultado das entradas atuais; \"Atende\" vale só para as verificações executadas."
                                if self.painel_verificacao is None else
                                "Resultado só da combinação dos campos; o do edifício volta ao escolher o lance na tabela.")

    def mostrar_elemento(self, verificacao, dados_do_lance, modelo_mudou: bool = False) -> None:
        """R.15: abre com o pilar do modelo: os lances no alto e, embaixo, a entrada e o `ResultadoPilar` do processamento do
        lance escolhido (todas as combinações dele). `dados_do_lance(LanceProcessado)` → (`DadosPilar`, combinação)."""
        from estructo_ui.janelas.painel_verificacao import PainelVerificacao, por_painel
        por_painel(self, self._corpo, PainelVerificacao(verificacao, " ", modelo_mudou), self.faixa_info, self._divisor,
                   self._cabecalho)
        self.painel_verificacao.escolhida.connect(
            lambda i: self._carregar_lance(verificacao.linhas[i].dados, dados_do_lance))
        self.painel_verificacao.escolher(verificacao.governa)

    def _carregar_lance(self, la, dados_do_lance) -> None:
        try:
            d, combinacao = dados_do_lance(la)
        except (ValueError, KeyError) as e:                # o lance sem esforços, ou que já não está no modelo
            self.resultado, self.erro = None, la.erro or str(e)
            self._mostrar_resultado("")
            return
        combos = [(self.forma, d.forma), (self.fck, d.fck), (self.estribo, d.estribo_mm), (self.metodo, d.metodo)]
        for combo, v in combos:
            i = next((k for k in range(combo.count()) if combo.itemData(k) == v), -1)
            if i < 0:                                      # valor do projeto fora da lista da calculadora
                combo.addItem(f"{v:g}".replace(".", ",") if isinstance(v, float) else str(v), v)
                i = combo.count() - 1
            combo.setCurrentIndex(i)
        for nome in ("esp_x", "esp_y", "esp_x2", "h2", "b", "h", "cobrimento", "comprimento", "le_x", "le_y", "n",
                     "mx_topo", "my_topo", "mx_base", "my_base", "vx", "vy", "t"):
            getattr(self, nome).definir_valor(getattr(d, nome))
        self.opcoes, self._entre_travamentos = d.opcoes, d.le_entre_travamentos
        self.painel_verificacao.dica.setText(
            f"Clique num lance para vê-lo na calculadora. Os campos trazem só a combinação que governa ({combinacao}): "
            "calcular de novo verifica o que está neles e não altera o modelo.")
        self.resultado, self.erro = (la.resultado, None) if la.erro is None else (None, la.erro)
        self._visibilidade()
        self.resumo.desenho.comprimento = d.comprimento
        self._mostrar_resultado("Resultado do último processamento do edifício, com todas as combinações do lance.")

    def _mostrar_resultado(self, estado: str) -> None:
        """`self.resultado` (ou `self.erro`) nas abas e na faixa de estado."""
        self.botao_interacao.setEnabled(self.resultado is not None)
        self._mostradas = self._secoes_mostradas() if self.resultado is not None else []
        self._indice_secao = None
        self.saida.setHtml(self._html())
        self._preencher_secoes()
        self.resumo.mostrar(self.resultado, self.erro, self._rotulo, self._unidades(), self._linhas_resumo())
        if self.resultado is None:
            self.faixa_estado.definir(FALHA, f"Sem resultado: {(self.erro or '').rstrip('.')}. Nenhum valor anterior é "
                                      "mostrado.")
        else:
            self.faixa_estado.definir(ATUALIZADO, estado)
        self._descartar_interacao()
        if self.abas.currentWidget() is self.aba_interacao:
            self._montar_interacao()

    def _descartar_interacao(self) -> None:
        """A interação mostra só a revisão atual: qualquer recálculo descarta a anterior (refeita ao abrir a aba)."""
        if self._interacao is not None:
            self._lay_interacao.removeWidget(self._interacao)
            self._interacao.deleteLater()
            self._interacao = None
        self._sem_interacao.setText(
            "Abra esta aba para montar a interação do resultado atual." if self.resultado is not None else
            f"Sem interação: não há resultado ({self.erro})")
        self._sem_interacao.show()

    def _montar_interacao(self) -> None:
        if self.resultado is None or self._interacao is not None:
            return
        from estructo_ui.pilares.visualizador import VisualizadorInteracao

        uf = u.unidade_de_apresentacao("forca")
        self._interacao = VisualizadorInteracao(self.resultado.escolha.secao, list(self.resultado.solicitacoes),
                                                titulo="Calculadora de pilar", unidade=uf if uf in ("tf", "kN")
                                                else "tf")
        self._sem_interacao.hide()
        # 06/12/2026 (Eng. Rodrigo): abrir a interação não alarga a janela; o gráfico rola se a janela for estreita
        rolagem = QScrollArea()
        rolagem.setObjectName("rolagemInteracao")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setWidget(self._interacao)
        self._lay_interacao.addWidget(rolagem)
        self._sincronizar_interacao()

    def _aba_mudou(self, _k: int) -> None:
        if self.abas.currentWidget() is self.aba_interacao:
            self._montar_interacao()

    def abrir_interacao(self) -> None:
        """Interação N-Mx-My (U.12) com a seção do arranjo escolhido e as seções verificadas, na própria janela."""
        if self.resultado is None:
            return
        self.abas.setCurrentWidget(self.aba_interacao)
        self._montar_interacao()

    # --- seções verificadas e seleção comum --------------------------------------------------------------------
    def _unidades(self):
        um, uf = u.unidade_de_apresentacao("momento"), u.unidade_de_apresentacao("forca")
        return uf, um, u.grandeza("forca").fator(uf), u.grandeza("momento").fator(um)

    def _secoes_mostradas(self) -> list:
        """(índice em verificadas, verificação) das linhas da tabela: a envoltória mínima e as intermediárias do
        método geral entram só pela pior (todas vão para a interação)."""
        e = self.resultado.escolha
        todas = list(enumerate(e.resultado.verificadas))
        envoltoria = [(i, v) for i, v in todas if v.secao.estacao == "envoltoria_minima"]
        inter = [(i, v) for i, v in todas if v.secao.estacao == "intermediaria"]
        self._n_envoltoria, self._n_inter = len(envoltoria), len(inter)
        muitas = len(inter) > 2
        mostradas = [(i, v) for i, v in todas if v.secao.estacao != "envoltoria_minima"
                     and not (muitas and v.secao.estacao == "intermediaria")]
        if muitas:
            mostradas.insert(min(2, len(mostradas)), max(inter, key=lambda t: t[1].aproveitamento))
        if envoltoria:
            mostradas.append(max(envoltoria, key=lambda t: t[1].aproveitamento))
        return mostradas

    def _rotulo(self, v) -> str:
        r = self.resultado
        nome = NOMES_SECAO.get(v.secao.estacao, v.secao.estacao)
        if v.secao.estacao == "envoltoria_minima":
            return f"{nome} (pior de {self._n_envoltoria})"
        if self._n_inter > 2 and v.secao.estacao == "intermediaria":
            return f"{nome} (pior de {self._n_inter} nós, método geral)"
        if r.dimensoes.gama_n > 1.0:                 # D-300: as duas leituras do γn
            return nome + (" — γn na entrada" if "entrada × γn" in v.secao.porque else " — γn no final")
        return nome

    def _preencher_secoes(self) -> None:
        t = self.tabela_secoes
        t.blockSignals(True)
        t.clearSelection()
        uf, um, kf, km = self._unidades()
        cab = [c.format(uf=uf, um=um) for c, _ in COLUNAS_SECOES]
        t.setHorizontalHeaderLabels(cab)
        for j, (_, dica) in enumerate(COLUNAS_SECOES):
            t.horizontalHeaderItem(j).setToolTip(dica)
        t.setRowCount(len(self._mostradas))
        governante = self.resultado.escolha.resultado.governante() if self.resultado is not None else None
        for k, (_, v) in enumerate(self._mostradas):
            mx, my = calc.momentos_globais(v.secao)
            gov = governante is not None and v is governante
            ok = v.aproveitamento <= 1.0 + 1e-9
            valores = [("◆ " if gov else "") + self._rotulo(v), _n(v.secao.n / kf), _n(mx / km), _n(my / km),
                       _n(v.aproveitamento, 3), ("✓ OK" if ok else "✕ NÃO ATENDE") + (" — governa" if gov else ""),
                       v.secao.porque]
            for j, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                if 1 <= j <= 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if gov:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                if j == 5:
                    item.setForeground(QColor(CORES.verde_ok if ok else CORES.vermelho))
                t.setItem(k, j, item)
        t.blockSignals(False)
        r = self.resultado
        if r is None:
            self.nota_secoes.setText("Sem resultado.")
            return
        sem_asl = " Aproveitamento sem a Asl de torção (17.7.1.2)." if r.torcao_no_arranjo else ""
        self.nota_secoes.setText(
            "◆ seção que governa. Origem: 1ª ordem nas extremidades, Md,tot (2ª ordem local, 15.8) na intermediária e "
            "momento mínimo (11.3.3.4.3) na envoltória; aproveitamento com N constante." + sem_asl +
            " Escolher uma linha leva a mesma seção à interação.")

    def _linhas_resumo(self) -> list:
        """(rótulo, (Nd, Mx, My, aproveitamento) como texto, governa?) das linhas da tabela do Resumo."""
        if self.resultado is None:
            return []
        uf, um, kf, km = self._unidades()
        gov = self.resultado.escolha.resultado.governante()
        saida = []
        for _, v in self._mostradas:
            mx, my = calc.momentos_globais(v.secao)
            saida.append((self._rotulo(v), (_n(v.secao.n / kf), _n(mx / km), _n(my / km), _n(v.aproveitamento, 3)),
                          v is gov))
        return saida

    def secao_escolhida(self) -> int | None:
        """Índice (em `verificadas` e nas combinações da interação) da seção escolhida na tabela, ou None."""
        return self._indice_secao

    def _secao_escolhida(self) -> None:
        linhas = self.tabela_secoes.selectionModel().selectedRows()
        self._indice_secao = self._mostradas[linhas[0].row()][0] if linhas else None
        self._sincronizar_interacao()

    def _sincronizar_interacao(self) -> None:
        if self._interacao is None:
            return
        k = self._indice_secao
        if k is None and self.resultado is not None:     # sem escolha: a seção que governa
            gov = self.resultado.escolha.resultado.governante()
            k = next((i for i, v in enumerate(self.resultado.escolha.resultado.verificadas) if v is gov), 0)
        if k is not None and k < self._interacao.combinacao.count():
            self._interacao.combinacao.setCurrentIndex(k)

    # --- apresentação ----------------------------------------------------------------------------------------------
    def _html(self) -> str:
        if self.resultado is None:
            return f"<p style='color:{CORES.vermelho}'><b>Sem resultado.</b> {html.escape(self.erro or '')}</p>"
        r = self.resultado
        um, uf = u.unidade_de_apresentacao("momento"), u.unidade_de_apresentacao("forca")
        km, kf = u.grandeza("momento").fator(um), u.grandeza("forca").fator(uf)
        e = r.escolha
        cor = CORES.verde_ok if r.ok else CORES.vermelho
        g = e.resultado.governante()
        partes = [f"<h3 style='color:{cor}'>{'Atende' if r.ok else 'NÃO atende'} "
                  "<span style='font-weight:normal'>(verificações executadas abaixo)</span></h3>",
                  self._html_dados(),
                  "<h4>1. Dimensões</h4>",
                  (f"<p>Dimensões (13.2.3): {html.escape(r.dimensoes.porque)}"
                   f"{' — envoltória do γn nos esforços finais e na entrada da 2ª ordem (conservador, D-300)' if r.dimensoes.gama_n > 1.0 else ''}</p>"),
                  ("<h4>2. Armadura longitudinal (17.3.5.3, 18.4.2; arranjo de menor peso)</h4>"
                   f"<p><b>{html.escape(e.arranjo.descricao())}</b> — As = {_n(e.arranjo.area * 1e4)} cm² "
                  f"(ρ = {_n(100 * r.taxa)} %)<br>"
                  f"Seção que governa: {html.escape(NOMES_SECAO.get(g.secao.estacao, g.secao.estacao))} — Nd = {_n(g.secao.n / kf)} {uf}, "
                  f"Md,tot (Mx; My) = ({_n(calc.momentos_globais(g.secao)[0] / km)}; "
                  f"{_n(calc.momentos_globais(g.secao)[1] / km)}) {um}, aproveitamento "
                  f"{_n(g.aproveitamento, 3)}</p>")]
        mostradas = [v for _, v in self._mostradas]
        rotulo = self._rotulo

        linhas = "".join(f"<tr><td>{html.escape(rotulo(v))}</td><td>{_n(v.secao.n / kf)}</td>"
                         f"<td>{_n(calc.momentos_globais(v.secao)[0] / km)}</td>"
                         f"<td>{_n(calc.momentos_globais(v.secao)[1] / km)}</td>"
                         f"<td>{_n(v.aproveitamento, 3)}</td></tr>" for v in mostradas)
        sem_asl = " — aproveitamento sem a Asl de torção (17.7.1.2)" if r.torcao_no_arranjo else ""
        partes.append("<h4>3. Estabilidade: seções verificadas (2ª ordem local, 15.8; momento mínimo, 11.3.3.4.3)"
                      f"{sem_asl}</h4>"
                      f"<table cellspacing=0 cellpadding=3 border=1><tr><th>Seção</th><th>Nd ({uf})</th>"
                      f"<th>Mx ({um})</th><th>My ({um})</th><th>Aproveitamento</th></tr>{linhas}</table>")
        tr = r.transversal
        cor_t = CORES.verde_ok if tr.ok else CORES.vermelho
        partes.append("<h4>4. Estribos (18.4.3), cortante (17.4.2.2, modelo I) e torção (17.5)</h4>"
                      f"<p><b style='color:{cor_t}'>Estribo do lance: {html.escape(tr.texto())}</b>"
                      f"{' — governa ' + html.escape(tr.governa) if tr.governa else ''}"
                      f"{'' if tr.ok else ' (NÃO atende: bielas ou sem bitola)'}<br>"
                      f"{html.escape(r.estribo.porque)}</p>")
        if self.forma.currentData() == "circular":
            partes.append("<p>Circular: seção como polígono inscrito de 48 lados, n barras iguais no círculo (mínimo 6, "
                          "18.4.2.2), 2ª ordem pelo método geral; cortante e torção no quadrado inscrito D/√2 "
                          "(hipótese conservadora, D-305).</p>")
        elif self.forma.currentData() != "retangular":
            partes.append("<p>L, U ou vazada: cortante pelas almas paralelas a cada direção (bw = soma delas), torção "
                          "pelos retângulos (17.5.1.4.2) ou pela parede real (17.5.1.4.3); mínimo da 17.4.1.1.1 "
                          "sempre; 2ª ordem pelo método geral (D-301, D-302 e D-303).</p>")
        for c in tr.combinacoes:
            for i, t in enumerate(c.torcoes):
                partes.append(f"<p><b>T</b> no {'retângulo ' + str(i + 1) if len(c.torcoes) > 1 else 'contorno'} = "
                              f"{_n(t.tsd / km)} {um}: TRd2 = {_n(t.trd2 / km)} {um}; A90/s = {_n(t.a90_s * 1e4)} "
                              f"cm²/m por ramo; Asl = {_n(t.asl_total * 1e4)} cm² (descontada das barras da parte na verificação do arranjo, 17.7.1.2)</p>")
            if c.torcoes:
                partes.append(f"<p>VSd/VRd2 + máx(TSd,i/TRd2,i) = {_n(c.interacao_x, 3)} (x), "
                              f"{_n(c.interacao_y, 3)} (y)</p>")
            elif c.torcao is not None:
                t = c.torcao
                partes.append(f"<p><b>T</b> = {_n(t.tsd / km)} {um}: TRd2 = {_n(t.trd2 / km)} {um}; "
                              f"A90/s = {_n(t.a90_s * 1e4)} cm²/m por ramo; Asl = {_n(t.asl_total * 1e4)} cm² "
                              "(descontada das barras na verificação do arranjo, 17.7.1.2); "
                              f"VSd/VRd2 + TSd/TRd2 = {_n(c.interacao_x, 3)} (x), {_n(c.interacao_y, 3)} (y)"
                              "</p>")
        for phi, motivo in tr.recusadas:
            partes.append(f"<p>φ{_n(phi, 1)} recusado: {html.escape(motivo)}</p>")
        for p in r.pendencias:
            partes.append(f"<p style='color:{CORES.vermelho}'><b>Pendente:</b> {html.escape(p)}</p>")
        for nome, c in (("Vx", r.cortante_x), ("Vy", r.cortante_y)):
            ok = "" if c.ok_biela else f" <b style='color:{CORES.vermelho}'>biela esmagada</b>"
            partes.append(f"<p><b>{nome}</b> = {_n(c.vsd / kf)} {uf}: VRd2 = {_n(c.vrd2 / kf)} {uf}, "
                          f"Vc = {_n(c.vc / kf)} {uf}; Asw/s = {_n(c.asw_s * 1e4)} cm²/m"
                          f"{' (dispensada a mínima)' if c.dispensa_minimo else ''}; s,máx = {c.s_max:.0f} mm"
                          f"{ok}</p>")
        if e.recusados:                                    # P.12d2: todas as alternativas, no fim da memória
            itens = "".join(f"<li>{html.escape(a.descricao())}: {html.escape(m)}</li>" for a, m in e.recusados)
            partes.append(f"<h4>5. Alternativas recusadas ({len(e.recusados)}, das mais leves à escolhida)</h4>"
                          f"<ul>{itens}</ul>")
        return "".join(partes)

    def _html_dados(self) -> str:
        """Dados de entrada como chegaram ao cálculo (unidades da tela)."""
        d = self.dados()
        if d is None:
            return ""
        uf, um, kf, km = self._unidades()
        forma = dict(FORMAS_PILAR).get(d.forma, d.forma)
        esp = (f", espessuras {_n(d.esp_x * 100, 0)} e {_n(d.esp_y * 100, 0)} cm" if d.forma != "retangular" else "")
        metodo = dict(METODOS).get(d.metodo, d.metodo) if d.forma == "retangular" else "método geral"
        return ("<h4>Dados</h4>"
                f"<p>{html.escape(forma)} {_n(d.b * 100, 0)} × {_n(d.h * 100, 0)} cm{esp}; C{d.fck:g}; cobrimento "
                f"{_n(d.cobrimento * 100, 1)} cm. Lance de {_n(d.comprimento)} m, ℓe = {_n(d.le_x)} m (Mx) e "
                f"{_n(d.le_y)} m (My); {html.escape(metodo)}.<br>"
                f"Nd = {_n(d.n / kf)} {uf}; Mx topo/base = {_n(d.mx_topo / km)}/{_n(d.mx_base / km)} {um}; "
                f"My topo/base = {_n(d.my_topo / km)}/{_n(d.my_base / km)} {um}; Vx = {_n(d.vx / kf)} {uf}, "
                f"Vy = {_n(d.vy / kf)} {uf}, T = {_n(d.t / km)} {um}.</p>")
