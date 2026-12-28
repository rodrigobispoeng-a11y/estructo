"""MF.3: calculadora de análise estrutural 2D e 3D por elementos finitos (Ferramentas › Calculadora › Elementos finitos).

Pedido do Eng. Rodrigo (23/12/2026): uma janela isolada, no estilo do SAP2000, com as ferramentas de modelagem,
vinculações, discretização da malha, combinações e análise de esforços e tensões. As abas da faixa de ferramentas seguem
essa ordem de trabalho; a lateral mostra os dados da aba; no meio, o plano de desenho e, no modelo 3D, a vista livre ao
lado. O cálculo só roda no Calcular (F5), numa cópia do modelo e fora da linha da interface.

A janela não calcula: monta o `Modelo`, chama `analise.calcular` e converte as unidades na borda.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.mef import analise as an
from estructo.mef import csfm
from estructo.mef import malha as mm
from estructo.mef import malha_solidos as ms
from estructo.mef import modal as md
from estructo.mef import modelo as mo
from estructo.mef import solidos_lote as sl
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, SEM_RESULTADO, CabecalhoFerramenta, FaixaEstado, aplicar_estilo, botao_principal,
    campo_numero)
from estructo_ui.mef import armado as ar
from estructo_ui.mef import paineis as pn
from estructo_ui.mef import vibracao as vb
from estructo_ui.mef.vista import LIVRE, PLANO, VistaMEF
from estructo_ui.tema.qt import icone, icone_claro

MAX_DESFAZER = 80
LINHAS_TABELA = 2000
FILTRO = "Modelo de elementos finitos (*.emef)"
TITULOS_VTK = {"s1": "Tensão S11", "s2": "Tensão S22", "s12": "Tensão S12", "smax": "Principal máx.",
               "smin": "Principal mín.", "vm": "von Mises", "solo": "Pressão", "u": "Deslocamento",
               **{g: v[0] for g, v in an.GRANDEZAS_SOLIDO.items() if g in sl.TENSOES}}
MODELAGEM, VINCULOS, CARGAS, ARMADURAS, MALHA, COMBINACOES, RESULTADOS, VIBRACAO, ULTIMA = range(9)
TIPOS_SELECAO = ("ponto", "barra", "area", "solido")
ESTILO_FAIXA = """
QToolButton[papel="ferramenta"] { padding: 4px 6px; border: 1px solid transparent; border-radius: 6px; }
QToolButton[papel="ferramenta"]:hover { background: palette(midlight); }
QToolButton[papel="ferramenta"]:checked { background: palette(midlight); border: 1px solid #28604D; font-weight: 600; }
"""


class CalculadoraMEF(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Análise por elementos finitos 2D e 3D")
        self.resize(1560, 940)
        aplicar_estilo(self, so_folha=True)
        self.modelo = mo.Modelo()
        self.resultado: an.Resultado | None = None
        self.fechada = False                                  # as vistas não voltam depois de encerradas
        self.armado: csfm.ResultadoArmado | None = None       # último cálculo da carga última
        self._passo: csfm.EstadoArmado | None = None
        self.modal: md.ResultadoModal | None = None           # último cálculo dos modos de vibração
        self._cortado: tuple | None = None                    # (resultado, corte, resultado só com os elementos que ficam)
        self.resultado_a_vista = False
        self._leitura: dict | None = None                     # último nó lido no resultado
        self.selecao: set[tuple[str, int]] = set()
        self.arquivo: str | None = None
        self._desfazer: list[bytes] = []
        self._refazer: list[bytes] = []
        self._salvo = pickle.dumps(self.modelo)
        self._atualizando = True

        self.estado, self.estado_ultima, self.estado_modos = FaixaEstado(), FaixaEstado(), FaixaEstado()
        self.estado_ultima.hide()
        self.estado_modos.hide()
        self.vista_plano, self.vista_livre = VistaMEF(PLANO), VistaMEF(LIVRE)
        self.vistas = (self.vista_plano, self.vista_livre)
        for v in self.vistas:
            v.pontosDefinidos.connect(self._desenhado)
            v.selecaoPedida.connect(self._selecionar)
            v.cursorMudou.connect(lambda t: self.cursor_lb.setText(t))
            v.leituraPedida.connect(self._ler)
        self.div_vistas = QSplitter()
        for v in self.vistas:
            v.setMinimumWidth(260)
            self.div_vistas.addWidget(v)
        self.vista_livre.hide()

        self.pg_modelagem, self.pg_vinculos, self.pg_cargas = (pn.PaginaModelagem(self), pn.PaginaVinculos(self),
                                                               pn.PaginaCargas(self))
        self.pg_malha, self.pg_combinacoes, self.pg_resultados = (pn.PaginaMalha(self), pn.PaginaCombinacoes(self),
                                                                  pn.PaginaResultados(self))
        self.pg_armaduras, self.pg_ultima = ar.PaginaArmaduras(self), ar.PaginaUltima(self)
        self.pg_vibracao = vb.PaginaVibracao(self)
        self.paginas = (self.pg_modelagem, self.pg_vinculos, self.pg_cargas, self.pg_armaduras, self.pg_malha,
                        self.pg_combinacoes, self.pg_resultados, self.pg_vibracao, self.pg_ultima)
        self.pilha = QStackedWidget()
        for p in self.paginas:
            r = QScrollArea()
            r.setWidget(p)
            r.setWidgetResizable(True)
            r.setFrameShape(QScrollArea.Shape.NoFrame)
            r.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.pilha.addWidget(r)
        self.pilha.setMinimumWidth(360)

        self.abas_tabelas = QTabWidget()
        self.abas_tabelas.setMinimumHeight(180)
        self.abas_tabelas.hide()
        meio = QSplitter(Qt.Orientation.Vertical)
        meio.addWidget(self.div_vistas)
        meio.addWidget(self.abas_tabelas)
        meio.setStretchFactor(0, 1)
        meio.setSizes([640, 220])
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.setSpacing(6)
        cd.addWidget(self.estado)
        cd.addWidget(self.estado_ultima)
        cd.addWidget(self.estado_modos)
        cd.addWidget(meio, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(self.pilha)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([400, 1160])

        self.cursor_lb, self.contagem = QLabel(), QLabel()
        rodape = QFrame()
        rodape.setObjectName("rodapeFerramenta")
        lr = QHBoxLayout(rodape)
        lr.setContentsMargins(12, 3, 12, 3)
        lr.addWidget(self.cursor_lb, 1)
        lr.addWidget(self.contagem)

        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(10, 6, 10, 6)
        cc.addWidget(self._faixa())
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self._cabecalho())
        raiz.addWidget(corpo, 1)
        raiz.addWidget(rodape)
        for tecla, f in (("Delete", self.apagar), ("Escape", self.cancelar), ("Ctrl+Z", self.desfazer),
                         ("Ctrl+Y", self.refazer), ("Ctrl+S", self.salvar), ("Ctrl+A", self.selecionar_tudo)):
            a = QShortcut(QKeySequence(tecla), self)
            a.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            a.activated.connect(f)
        self._atualizando = False
        aplicar_estilo(self)
        self._modelo_mudou()

    # ------------------------------------------------------------------ montagem
    def _cabecalho(self) -> CabecalhoFerramenta:
        c = CabecalhoFerramenta("Elementos finitos 2D e 3D")
        self.titulo_lb = c.subtitulo
        c.subtitulo.setVisible(True)
        menu = QMenu(self)
        from estructo.mef.exemplos import EXEMPLOS
        from estructo.mef.exemplos_csfm import EXEMPLOS as ARMADOS
        for titulo, lista in (("Análise linear", EXEMPLOS), ("Concreto armado, com as armaduras", ARMADOS)):
            menu.addSection(titulo)
            for nome, f in lista:
                menu.addAction(nome, lambda f=f: self.abrir_modelo(f()))
        for texto, ic, dica, f in (("Novo", "novo", "Modelo vazio", self.novo), ("Abrir", "abrir", "Abre um modelo salvo", self.abrir),
                                   ("Salvar", "salvar", "Salva o modelo num arquivo (Ctrl+S)", self.salvar)):
            c.adicionar_acao(self._bt_topo(texto, ic, dica, f))
        self.bt_exemplos = self._bt_topo("Modelos prontos", "mef_exemplos", "Começa a partir de um modelo parecido", None)
        self.bt_exemplos.setMenu(menu)
        c.adicionar_acao(self.bt_exemplos)
        self.bt_pdf = self._bt_topo("Memorial PDF", "memorial", "Memorial do último cálculo em PDF (A4)", self.exportar_pdf)
        self.bt_pdf.setObjectName("botaoMemorialPdf")
        c.adicionar_acao(self.bt_pdf)
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.setToolTip("Gera a malha e resolve todos os casos e combinações (F5)")
        self.calcular_bt.clicked.connect(lambda *_: self.calcular())
        c.adicionar_acao(self.calcular_bt)
        return c

    @staticmethod
    def _bt_topo(texto, ic, dica, f) -> QPushButton:
        b = QPushButton(texto)
        b.setIcon(icone_claro(ic))
        b.setIconSize(QSize(20, 20))
        b.setMinimumHeight(40)
        b.setToolTip(dica)
        if f is not None:
            b.clicked.connect(lambda *_: f())
        return b

    def _bt(self, texto: str, ic: str, dica: str, f=None, marcavel: bool = False) -> QToolButton:
        b = QToolButton()
        b.setText(texto)
        b.setIcon(icone(ic))
        b.setIconSize(QSize(32, 32))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setProperty("papel", "ferramenta")
        b.setToolTip(dica)
        b.setCheckable(marcavel)
        b.setMinimumSize(78, 66)
        b.setAccessibleName(texto.replace("\n", " "))
        self._botoes[texto] = b
        if f is not None:
            b.clicked.connect(lambda *_: f())
        return b

    def _faixa(self) -> QTabWidget:
        self.faixa = QTabWidget()
        self.faixa.setStyleSheet(ESTILO_FAIXA)
        self.faixa.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.ferramentas: dict[str, list[QToolButton]] = {}
        self._botoes: dict[str, QToolButton] = {}             # pelo texto
        self._grupo = QButtonGroup(self)
        self._grupo.setExclusive(False)

        def fer(nome, texto, ic, dica):
            b = self._bt(texto, ic, dica, lambda: self.usar(nome), True)
            self.ferramentas.setdefault(nome, []).append(b)
            return b
        sel = lambda: fer("selecionar", "Selecionar", "selecionar", "Clique num elemento ou arraste uma janela (Esc)")   # noqa: E731
        ver = lambda: (self._bt("Enquadrar", "enquadrar", "Mostra o modelo inteiro", self.enquadrar),)          # noqa: E731
        gdl = {"engaste": mo.ENGASTE, "articulado": mo.ARTICULADO, "movel_v": (False, False, True) + (False,) * 3,
               "movel_h": (True,) + (False,) * 5, "livre": mo.LIVRE}
        self.diag_bts: dict[str, QToolButton] = {}
        grupos = (
            ("Modelagem", (
                (sel(), fer("ponto", "Ponto", "mef_ponto", "Um ponto solto, para apoio ou carga"),
                 fer("barra", "Barra", "mef_barra", "Barras em sequência; botão direito encerra. Shift trava na horizontal ou vertical")),
                (fer("area_ret", "Área\nretangular", "mef_area_ret", "Parede, laje ou chapa por dois cantos"),
                 fer("area", "Área\nlivre", "mef_area", "Contorno ponto a ponto; duplo clique ou botão direito fecha"),
                 fer("abertura_ret", "Abertura\nretangular", "mef_abertura_ret", "Furo por dois cantos"),
                 fer("abertura", "Abertura\nlivre", "mef_abertura", "Furo de contorno qualquer")),
                (self._bt("Extrudar", "mef_extrudar", "Transforma as áreas da seleção em sólidos, com a altura escolhida", self.extrudar),
                 self._bt("Replicar", "mef_replicar", "Copia a seleção com um passo em X, Y e Z", self.replicar),
                 self._bt("Apagar", "apagar", "Apaga a seleção (Delete)", self.apagar),
                 self._bt("Materiais\ne seções", "materiais", "Materiais, seções das barras e espessuras", self.editar_propriedades)),
                (self._bt("Desfazer", "desfazer", "Desfaz a última mudança (Ctrl+Z)", self.desfazer),
                 self._bt("Refazer", "refazer", "Refaz (Ctrl+Y)", self.refazer)), ver())),
            ("Vinculações", (
                (sel(),),
                (self._bt("Engaste", "mef_engaste", "Prende tudo nos pontos da seleção", lambda: self.vincular(gdl["engaste"])),
                 self._bt("Articulado", "mef_articulado", "Prende os deslocamentos e deixa o giro livre",
                          lambda: self.vincular(gdl["articulado"])),
                 self._bt("Móvel\nvertical", "mef_movel_v", "Prende só o deslocamento vertical", lambda: self.vincular(gdl["movel_v"])),
                 self._bt("Móvel\nhorizontal", "mef_movel_h", "Prende só o deslocamento em X", lambda: self.vincular(gdl["movel_h"])),
                 self._bt("Livre", "mef_livre", "Tira o apoio e as molas dos pontos", self.liberar)),
                (fer("vinculo_linha", "Apoio em\nlinha", "mef_vinculo_linha",
                     "Clique nas duas pontas: todos os nós da malha entre elas ficam presos nos graus marcados ao lado"),), ver())),
            ("Cargas", (
                (sel(),),
                (self._bt("Nos pontos", "carga_pontual", "Aplica a carga da lateral aos pontos da seleção",
                          lambda: self.pg_cargas._pontual()),
                 self._bt("Nas barras", "carga_distribuida", "Aplica a carga linear da lateral às barras da seleção",
                          lambda: self.pg_cargas._linear()),
                 fer("carga_linha", "Linear em\nlinha", "mef_carga_linear",
                     "Carga linear da lateral entre dois pontos clicados, numa borda ou linha de área"),
                 self._bt("De superfície", "mef_carga_area", "Aplica a carga da lateral às áreas da seleção",
                          lambda: self.pg_cargas._superficie())),
                (fer("agua_linha", "Água na\nlinha", "mef_agua_linha",
                     "Pressão hidrostática da lateral entre dois pontos clicados; empurra para a direita de quem vai do primeiro ao "
                     "segundo"),
                 self._bt("Água nas\náreas", "mef_agua", "Aplica a pressão hidrostática da lateral às áreas ou faces da seleção",
                          lambda: self.pg_cargas._agua())), ver())),
            ("Armaduras", (
                (fer("armadura", "Barra\nde aço", "mef_armadura", "Clique nas duas pontas; bitola, quantidade e repetições na lateral"),
                 self._bt("Armar\náreas", "mef_armar_area", "Barras nas duas direções nas áreas da seleção, ou em todas",
                          lambda: self.pg_armaduras.armar_areas())),
                (self._bt("Desfazer", "desfazer", "Desfaz a última mudança (Ctrl+Z)", self.desfazer),
                 self._bt("Refazer", "refazer", "Refaz (Ctrl+Y)", self.refazer)), ver())),
            ("Malha", ((self._bt("Gerar\nmalha", "mef_malha", "Mostra a malha com o tamanho da lateral", self.ver_malha),), ver())),
            ("Combinações", ((self._bt("Gerar pela\nNBR 8681", "combinacoes", "Combinações últimas e de serviço",
                                       self.gerar_combinacoes),),)),
            ("Análise", (
                (self._bt("Deformada", "deformada", "Só a estrutura deformada", lambda: self._modo("deformada")),
                 self._bt("Tensões", "mef_campo", "Campo de tensões em escala de cores", lambda: self._modo("tensoes")),
                 self._bt("Principais", "mef_principais", "Direções das tensões principais: tração em azul, compressão em vermelho",
                          lambda: self._modo("principais"))),
                tuple(self._diag(k, t, d) for k, t, d in (("N", "Normal", "Força normal nas barras"),
                                                          ("Vz", "Cortante", "Força cortante Vz nas barras"),
                                                          ("My", "Momento", "Momento fletor My, do lado tracionado"))),
                (self._bt("Reações", "reacoes", "Reações nos apoios", lambda: self.pg_resultados.reacoes.toggle()),
                 self._bt("Tabelas", "mef_tabela", "Reações, deslocamentos, esforços e tensões em tabelas", self.alternar_tabelas),
                 self._bt("Exportar\nCSV", "tabela_cargas", "Grava as tabelas em CSV", self.exportar_csv)), ver())),
            ("Vibração", (
                (self._bt("Calcular\nmodos", "mef_modos", "Frequências e formas dos modos de vibração (F5)", self.calcular_modos),
                 self._bt("Animar", "mef_animar", "Põe o modo escolhido em movimento", self.pg_vibracao.animar.toggle)),
                (self._bt("Tabelas", "mef_tabela", "Frequências, participação das massas e formas em tabelas", self.alternar_tabelas),
                 self._bt("Exportar\nCSV", "tabela_cargas", "Grava as tabelas em CSV", self.exportar_csv)), ver())),
            ("Carga última", (
                (self._bt("Calcular\ncarga última", "mef_ultima", "Aumenta a carga da combinação até o limite do concreto armado (F5)",
                          self.calcular_ultima),),
                tuple(self._bt(t, ic, d, lambda k=k: self._modo_ultima(k)) for k, t, ic, d in (
                    ("sc3", "Concreto", "mef_campo", "Compressão no concreto"),
                    ("aco", "Aço", "mef_armadura", "Tensão nas armaduras"),
                    ("uso", "Aproveita-\nmento", "mef_uso", "Compressão sobre a resistência do concreto no ponto"),
                    ("e1", "Fissuração", "mef_fissura", "Deformação de tração: onde a peça fissura"),
                    ("bielas", "Bielas", "mef_principais", "Direção da compressão no concreto"))),
                (self._bt("Tabelas", "mef_tabela", "Armaduras, concreto e passos de carga em tabelas", self.alternar_tabelas),
                 self._bt("Exportar\nCSV", "tabela_cargas", "Grava as tabelas em CSV", self.exportar_csv)), ver())),
        )
        for titulo, gs in grupos:
            pag = QWidget()
            linha = QHBoxLayout(pag)
            linha.setContentsMargins(6, 4, 6, 4)
            linha.setSpacing(4)
            for k, g in enumerate(gs):
                if k:
                    s = QFrame()
                    s.setFrameShape(QFrame.Shape.VLine)
                    s.setObjectName("separadorContexto")
                    linha.addWidget(s)
                for b in g:
                    linha.addWidget(b)
            linha.addStretch(1)
            if titulo not in ("Combinações",):
                self._camadas(linha, titulo)
            self.faixa.addTab(pag, titulo)
        self.faixa.currentChanged.connect(self._aba_mudou)
        return self.faixa

    def _diag(self, k: str, t: str, dica: str) -> QToolButton:
        b = self._bt(t, f"mef_diag_{k.lower()}", dica, lambda: self._modo(k))
        self.diag_bts[k] = b
        return b

    def _camadas(self, linha: QHBoxLayout, titulo: str) -> None:
        if titulo != "Modelagem":
            return
        self.numeros = {}
        col = QVBoxLayout()
        col.setSpacing(0)
        for k, t in (("pontos", "Números dos pontos"), ("barras", "Números das barras"), ("areas", "Números das áreas e dos sólidos")):
            c = QCheckBox(t)
            c.toggled.connect(lambda *_: self.redesenhar())
            self.numeros[k] = c
            col.addWidget(c)
        linha.addLayout(col)

    # ------------------------------------------------------------------ edição do modelo
    def editar(self, f, so_combinacoes: bool = False, so_massa: bool = False) -> None:
        """Aplica `f(modelo)` com desfazer. `so_combinacoes`: a mudança não pede novo cálculo, a não ser com o P-Δ; `so_massa`: só
        os modos de vibração pedem."""
        antes = pickle.dumps(self.modelo)
        f(self.modelo)
        if pickle.dumps(self.modelo) == antes or self.modelo == pickle.loads(antes):       # iguais com outros objetos também
            return
        self._desfazer.append(antes)
        del self._desfazer[:-MAX_DESFAZER]
        self._refazer.clear()
        self._modelo_mudou(so_combinacoes, so_massa)

    def _modelo_mudou(self, so_combinacoes: bool = False, so_massa: bool = False) -> None:
        m = self.modelo
        existe = {(t, x.id) for t in TIPOS_SELECAO for x in self._lista(t)}
        existe |= {("face", (s.id, f)) for s in m.solidos for f in ms.faces(m, s.id)}
        self.selecao &= existe
        if self.modal is not None and not so_combinacoes and self.estado_modos.estado == ATUALIZADO:
            self.estado_modos.definir(DESATUALIZADO, "o modelo mudou depois do último cálculo; clique em Calcular (F5)")
        if so_massa:
            pass
        elif so_combinacoes and not m.p_delta and self.resultado is not None and self.estado.estado == ATUALIZADO:
            self.resultado.modelo.combinacoes = pickle.loads(pickle.dumps(m.combinacoes))
        elif self.resultado is not None and self.estado.estado != DESATUALIZADO:
            self.estado.definir(DESATUALIZADO, "o modelo mudou depois do último cálculo; clique em Calcular (F5)")
        if self.armado is not None and not so_massa and self.estado_ultima.estado == ATUALIZADO:
            self._ultima_velha("o modelo mudou depois do último cálculo; clique em Calcular (F5)")
        self._atualizando = True
        for p in self.paginas:
            p.atualizar()
        for k in (ARMADURAS, ULTIMA):                             # o concreto armado é do modelo 2D no plano
            self.faixa.setTabVisible(k, m.tipo == mo.PLANO)
        for nome, visivel in (("agua_linha", m.tipo == mo.PLANO), ("Água nas\náreas", m.tipo != mo.PLANO),
                              ("Extrudar", m.tipo == mo.ESPACIAL)):
            for b in self.ferramentas.get(nome) or [self._botoes[nome]]:
                b.setVisible(visivel)
        self._atualizando = False
        e3d = m.tipo == mo.ESPACIAL
        if self.vista_livre.isHidden() == e3d:
            self.vista_livre.setVisible(e3d)
            self.div_vistas.setSizes([500, 600])
        self._plano_da_vista()
        areas = sum(not a.abertura for a in m.areas)
        solidos = f" · {len(m.solidos)} sólidos" if m.solidos else ""
        self.contagem.setText(f"{len(m.pontos)} pontos · {len(m.barras)} barras · {areas} áreas{solidos} · m, {pn.unidade('forca')}")
        self.titulo_lb.setText(m.nome + (f"  ·  {Path(self.arquivo).name}" if self.arquivo else ""))
        self.redesenhar()

    def _lista(self, tipo: str) -> list:
        m = self.modelo
        return {"ponto": m.pontos, "barra": m.barras, "area": m.areas, "solido": m.solidos}[tipo]

    def desfazer(self) -> None:
        self._trocar(self._desfazer, self._refazer)

    def refazer(self) -> None:
        self._trocar(self._refazer, self._desfazer)

    def _trocar(self, de: list, para: list) -> None:
        if de:
            para.append(pickle.dumps(self.modelo))
            self.modelo = pickle.loads(de.pop())
            self._modelo_mudou()

    def mudar_tipo(self, tipo: str) -> None:
        def f(m):
            m.tipo = tipo
        self.editar(f)
        self.vista_plano.vista_inicial()

    def mudar_plano(self) -> None:
        if not self._atualizando:
            self._plano_da_vista()

    def _plano_da_vista(self) -> None:
        m, pg = self.modelo, self.pg_modelagem
        eixo, cota = {mo.PLANO: (1, 0.0), mo.PLACA: (2, 0.0)}.get(m.tipo, (pg.plano.currentData(), pg.cota.value()))
        for v in self.vistas:
            v.passo = pg.passo.value()
            v.definir_plano(eixo, cota)

    def usar(self, ferramenta: str) -> None:
        for nome, bs in self.ferramentas.items():
            for b in bs:
                b.setChecked(nome == ferramenta)
        for v in self.vistas:
            v.definir_ferramenta(ferramenta)

    def cancelar(self) -> None:
        for v in self.vistas:
            v.pontos = []
        self.usar("selecionar")
        self._selecionar(set(), False)

    def digitar_coordenada(self, texto: str) -> bool:
        v = self.vista_livre if self.vista_livre.pontos and not self.vista_livre.isHidden() else self.vista_plano
        if v.ferramenta == "selecionar":
            self.avisar("Escolha primeiro uma ferramenta de desenho (Ponto, Barra, Área…).")
            return False
        rel = texto.strip().startswith("@")
        try:
            n = [un.ler_numero(t) for t in texto.strip().lstrip("@").split(";") if t.strip()]
        except ValueError:
            n = []
        p = np.zeros(3)
        p[v.eixo_plano] = 0.0 if rel else v.cota
        if len(n) == 3:
            p[:] = n
        elif len(n) == 2:
            p[list(v._uv())] = n
        else:
            self.avisar("Escreva a coordenada como X; Y; Z, ou só as duas do plano. Exemplo: 3,5; 0; 2.")
            return False
        if rel:
            base = v.pontos[-1] if v.pontos else np.where(np.arange(3) == v.eixo_plano, v.cota, 0.0)   # a origem do plano
            p = base + p
        v.digitar(p)
        return True

    def _desenhado(self, ferramenta: str, pontos) -> None:
        pg = self.pg_modelagem
        if ferramenta == "armadura":
            self.pg_armaduras.nova(*pontos)
            return
        if not ferramenta:
            self.usar("selecionar")
            return
        esp = pg.espessura.currentText()

        def f(m):
            if ferramenta == "ponto":
                m.ponto_em(pontos[0])
            elif ferramenta == "barra":
                m.nova_barra(*pontos, pg.secao.currentText())
            elif ferramenta.startswith(("area", "abertura")):
                try:
                    mm.eixos_da_area(np.array(pontos, float))
                except mo.ModeloInvalido as erro:
                    self.avisar(str(erro).capitalize())
                    return
                m.nova_area(pontos, esp, ferramenta.startswith("abertura"))
            elif ferramenta == "vinculo_linha":
                gl = self.pg_vinculos.graus()
                if not any(gl):
                    self.avisar("Marque na lateral ao menos um grau de liberdade preso.")
                    return
                a, b = (m.ponto_em(p) for p in pontos)
                m.vinculos_linha = [v for v in m.vinculos_linha if {v.a, v.b} != {a, b}] + [mo.VinculoLinha(a, b, gl)]
            elif ferramenta == "carga_linha":
                qa, qb = self.pg_cargas.valores_linha()
                if not any(qa) and not any(qb):
                    self.avisar("Escreva na lateral o valor da carga linear.")
                    return
                a, b = (m.ponto_em(p) for p in pontos)
                m.cargas_linha.append(mo.CargaLinha(self.pg_cargas.caso.currentText(), a, b, qa, qb))
            elif ferramenta == "agua_linha":
                a, b = (m.ponto_em(p) for p in pontos)
                caso = self.pg_cargas.caso.currentText()
                m.hidrostaticas = [h for h in m.hidrostaticas if not (h.caso == caso and h.a and {h.a, h.b} == {a, b})] \
                    + [self.pg_cargas.agua(a=a, b=b)]
        self.editar(f)

    def nos_pontos(self, f) -> None:
        ids = {i for t, i in self.selecao if t == "ponto"}
        if not ids:
            self.avisar("Selecione ao menos um ponto.")
            return
        self.editar(lambda m: [f(p) for p in m.pontos if p.id in ids])

    def vincular(self, gl) -> None:
        self.pg_vinculos.definir_graus(gl)
        faces, pontos = self.faces_da_selecao(), {i for t, i in self.selecao if t == "ponto"}
        if not faces and not pontos:
            self.avisar("Graus marcados para o apoio em linha. Para um apoio em pontos ou faces de sólido, selecione-os antes.")
            return

        def f(m):
            for p in m.pontos:
                if p.id in pontos:
                    p.vinculo = tuple(gl)
            self._nas_faces(m, faces, gl=tuple(gl[:3]))
        self.editar(f)

    def faces_da_selecao(self) -> set[tuple[int, int]]:
        return {i for t, i in self.selecao if t == "face"}

    @staticmethod
    def _nas_faces(m, faces, **muda) -> None:
        """Muda o apoio das faces de sólido; o que fica sem grau preso e sem mola sai."""
        ja = {(v.solido, v.face): v for v in m.vinculos_face}
        for f in sorted(faces):
            v = ja.setdefault(f, mo.VinculoFace(*f))
            for k, x in muda.items():
                setattr(v, k, x)
        m.vinculos_face = [v for v in ja.values() if any(v.gl) or v.mola > 0]

    def liberar(self) -> None:
        faces = self.faces_da_selecao()
        if faces:
            self.editar(lambda m: self._nas_faces(m, faces, gl=(False,) * 3, mola=0.0))
        if not faces or any(t == "ponto" for t, _ in self.selecao):
            def f(p):
                p.vinculo, p.molas = mo.LIVRE, (0.0,) * 6
            self.nos_pontos(f)

    def apagar(self) -> None:
        if self.faixa.currentIndex() == ARMADURAS and self.pg_armaduras.tabela.selectedIndexes():
            self.pg_armaduras.remover()                       # o que está realçado é a barra da tabela
            return
        if self.selecao and not self.resultado_a_vista:
            por = {t: [i for q, i in self.selecao if q == t] for t in TIPOS_SELECAO}
            # apagar uma barra, área ou sólido pela janela de seleção leva os pontos dele só se nada mais os usa
            usados = {p for b in self.modelo.barras if b.id not in por["barra"] for p in (b.i, b.j)} \
                | {p for a in self.modelo.areas if a.id not in por["area"] for p in a.pontos} \
                | {p for s in self.modelo.solidos if s.id not in por["solido"]
                   for c in (s.pontos, *s.furos, self.modelo.pontos_do_topo(s)) for p in c}
            so_pontos = not (por["barra"] or por["area"] or por["solido"])
            pontos = por["ponto"] if so_pontos else [p for p in por["ponto"] if p not in usados]
            self.editar(lambda m: m.apagar(pontos, por["barra"], por["area"], por["solido"]))

    def extrudar(self) -> None:
        if not any(t == "area" for t, _ in self.selecao):
            self.avisar("Selecione as áreas que viram sólidos.")
            return
        d = QDialog(self)
        d.setWindowTitle("Extrudar áreas em sólidos")
        f = QFormLayout(d)
        altura = campo_numero(-1e3, 1e3, 0.5, 3, "m")
        f.addRow("Altura", altura)
        f.addRow(pn.nota("Na normal da área: para cima na área horizontal; negativa vai para o outro lado. O material é o da "
                         "espessura, e as aberturas viram vazios. As cargas da área não passam para o sólido."))
        bs = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bs.accepted.connect(d.accept)
        bs.rejected.connect(d.reject)
        f.addRow(bs)
        if d.exec() == QDialog.DialogCode.Accepted:
            self.extrudar_selecao(altura.value())
        d.deleteLater()

    def extrudar_selecao(self, altura: float) -> None:
        areas = {i for t, i in self.selecao if t == "area"}
        novos: list = []
        antes, m = pickle.dumps(self.modelo), self.modelo
        tinha = any(c.area in areas for c in (*m.cargas_area, *m.hidrostaticas)) or any(a.mola for a in m.areas if a.id in areas)
        try:
            self.editar(lambda m: novos.extend(m.extrudar(areas, altura)))
        except mo.ModeloInvalido as erro:
            self.modelo = pickle.loads(antes)
            self.avisar(str(erro))
            return
        self._selecionar({("solido", s.id) for s in novos}, False)
        if tinha:
            self.avisar("As cargas, a pressão de água e o apoio elástico das áreas saíram com elas: aplique-os nas faces dos sólidos.")

    def replicar(self) -> None:
        if not any(t in ("barra", "area", "solido") for t, _ in self.selecao):
            self.avisar("Selecione as barras, áreas e sólidos que quer copiar.")
            return
        d = QDialog(self)
        d.setWindowTitle("Replicar a seleção")
        f = QFormLayout(d)
        passo = [campo_numero(-1e3, 1e3, v, 3, "m") for v in ((0, 0, 3.0) if self.modelo.tipo != mo.PLACA else (0, 3.0, 0))]
        vezes = QSpinBox()
        vezes.setRange(1, 200)
        cargas, apoios = QCheckBox("Copiar também as cargas"), QCheckBox("Copiar também os apoios")
        cargas.setChecked(True)
        for t, w in zip(("Passo em X", "Passo em Y", "Passo em Z"), passo):
            f.addRow(t, w)
        f.addRow("Cópias", vezes)
        f.addRow(cargas)
        f.addRow(apoios)
        bs = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bs.accepted.connect(d.accept)
        bs.rejected.connect(d.reject)
        f.addRow(bs)
        if d.exec() == QDialog.DialogCode.Accepted:
            self.copiar_selecao([w.value() for w in passo], vezes.value(), cargas.isChecked(), apoios.isChecked())
        d.deleteLater()

    def copiar_selecao(self, passo, vezes: int, cargas: bool = True, apoios: bool = False) -> None:
        barras, areas, solidos = ({i for t, i in self.selecao if t == q} for q in ("barra", "area", "solido"))
        self.editar(lambda m: m.replicar(barras, areas, passo, vezes, cargas, apoios, solidos))

    def editar_propriedades(self) -> None:
        d = pn.DialogoPropriedades(self.modelo, self)
        if d.exec() == QDialog.DialogCode.Accepted:
            self.aplicar_propriedades(*d.saida, d.trocas())
        d.deleteLater()                                       # senão fica preso à janela até o programa fechar

    def aplicar_propriedades(self, materiais, secoes, espessuras, trocas=({}, {}, {})) -> None:
        """`trocas`: nome antigo → novo das seções, das espessuras e dos materiais renomeados."""
        def f(m):
            for troca, donos, campo in zip(trocas, (m.barras, m.areas, m.solidos), ("secao", "espessura", "material")):
                for d in donos:
                    setattr(d, campo, troca.get(getattr(d, campo), getattr(d, campo)))
            m.materiais, m.secoes, m.espessuras = materiais, secoes, espessuras
        self.editar(f)

    def gerar_combinacoes(self) -> None:
        self.editar(lambda m: setattr(m, "combinacoes", mo.combinacoes_nbr8681(m.casos)), so_combinacoes=True)

    # ------------------------------------------------------------------ seleção
    def _selecionar(self, novos: set, somar: bool) -> None:
        self.selecao = (self.selecao ^ novos) if somar else set(novos)
        for v in self.vistas:
            if not self.resultado_a_vista:
                v.realcar(self.selecao)
        self.pg_modelagem.selecao_mudou()

    def selecionar_tudo(self) -> None:
        self._selecionar({(t, x.id) for t in TIPOS_SELECAO for x in self._lista(t)}, False)

    # ------------------------------------------------------------------ desenho
    def texto_valor(self, v: float, grandeza: str) -> str:
        g = {"N": "forca", "Vy": "forca", "Vz": "forca", "T": "momento", "My": "momento", "Mz": "momento"}.get(grandeza, grandeza)
        return numero_curto(un.em_apresentacao(v, g))

    def _aba_mudou(self, k: int) -> None:
        self.pilha.setCurrentIndex(k)
        self.estado.setVisible(k not in (ULTIMA, VIBRACAO))
        self.estado_ultima.setVisible(k == ULTIMA)
        self.estado_modos.setVisible(k == VIBRACAO)
        self.pg_vibracao.animar.setChecked(False)
        self._leitura = None
        for v in self.vistas:
            v.por_face = k in (VINCULOS, CARGAS)
        if k not in (VINCULOS, CARGAS):
            self.selecao = {x for x in self.selecao if x[0] != "face"}
        if not self._tem_resultado():
            self.abas_tabelas.hide()
        self.usar("selecionar")
        self.redesenhar()

    def camadas(self) -> set[str]:
        k = self.faixa.currentIndex()
        c = {f"numeros_{n}" for n, w in self.numeros.items() if w.isChecked()} | {"vinculos"}
        return c | ({"cargas"} if k == CARGAS else {"armaduras"} if k in (ARMADURAS, ULTIMA) else set())

    def redesenhar(self) -> None:
        """O que a aba pede: o modelo, ou o resultado na aba Análise."""
        if self._atualizando:
            return
        if self.faixa.currentIndex() == RESULTADOS and self.resultado is not None:
            self.redesenhar_resultado(forcar=True)
            return
        if self.faixa.currentIndex() == ULTIMA and self.armado is not None:
            self.redesenhar_ultima()
            return
        if self.faixa.currentIndex() == VIBRACAO and self.modal is not None:
            self.redesenhar_modo()
            return
        self.resultado_a_vista = False
        for v in self.vistas:
            if not v.isHidden():
                v.selecao = self.selecao
                v.mostrar_modelo(self.modelo, self.pg_cargas.caso.currentText(), self.camadas(), self.texto_valor)

    def redesenhar_resultado(self, forcar: bool = False) -> None:
        r = self.resultado
        if self._atualizando or r is None or not (forcar or self.faixa.currentIndex() == RESULTADOS):
            return
        self.resultado_a_vista = True
        op, inteiro = self.opcoes(), r
        r = self.com_corte(r)
        op["vinculos"] &= r is inteiro                        # sem os apoios soltos do pedaço que saiu
        for v in self.vistas:
            if not v.isHidden():
                v.mostrar_resultado(r, self.pg_resultados.nome.currentText(), op, self.texto_valor)
        self._ler(self._leitura)
        if not self.abas_tabelas.isHidden():
            self._encher_tabelas()

    def com_corte(self, r: an.Resultado) -> an.Resultado:
        """O resultado sem os sólidos do lado de cá do plano de corte da lateral."""
        corte = self.pg_resultados.corte()
        if r.solidos is None or corte is None:
            return r
        if self._cortado is None or self._cortado[0] is not r or self._cortado[1] != corte:
            eixo, fracao, inverter = corte
            x = r.malha.nos[r.malha.hexas, eixo].mean(axis=1)
            lo, hi = r.malha.nos[:, eixo].min(), r.malha.nos[:, eixo].max()
            fica = (x >= lo + fracao * (hi - lo)) != inverter
            self._cortado = r, corte, r.solidos.corte(r, fica) if fica.any() else r
        return self._cortado[2]

    def redesenhar_modo(self) -> None:
        r, pg = self.modal, self.pg_vibracao
        if self._atualizando or r is None or self.faixa.currentIndex() != VIBRACAO:
            return
        self.resultado_a_vista = True
        nome = pg.modo()
        op = {"campo": "u" if pg.cores.isChecked() else None, "face": None, "titulo": "Deslocamento\n(relativo)", "para_tela": 1.0,
              "faixa": (0.0, 1.0), "deformada": pg.amplitude(r, nome), "malha": pg.malha.isChecked(),
              "indeformada": pg.indeformada.isChecked(), "diagrama": None, "escala_diagrama": 1.0, "reacoes": False,
              "principais": False, "isolinhas": False, "extremos": False, "vinculos": True}
        for v in self.vistas:
            if not v.isHidden():
                v.mostrar_resultado(r, nome, op, self.texto_valor)
        if not self.abas_tabelas.isHidden() and not pg.animar.isChecked():
            self._encher_tabelas()

    def opcoes(self) -> dict:
        from estructo_ui.mef import cena
        pg, r = self.pg_resultados, self.resultado
        nome, g = pg.nome.currentText(), pg.grandeza.currentData()
        fator = cena.fator_deformada(r, nome) * pg.deformada.value() / 10.0
        pg.fator.setText("sem deformada na envoltória" if len(r.envoltoria(nome)) > 1 else
                         "posição original" if fator == 0 else f"{pn.numero(fator, 0)} vezes")
        para, u = pn.na_tela(g) if g else (1.0, "")
        titulo = f"{TITULOS_VTK.get(g, (g or '').upper())}\n({u})"
        faixa = None if pg.auto.isChecked() or pg.maximo.value() <= pg.minimo.value() else (pg.minimo.value(), pg.maximo.value())
        return {"campo": g, "face": pg.face.currentData(), "titulo": titulo, "para_tela": para, "faixa": faixa,
                "deformada": fator, "malha": pg.malha.isChecked(), "indeformada": pg.indeformada.isChecked(),
                "diagrama": pg.diagrama.currentData(), "escala_diagrama": 1.0, "reacoes": pg.reacoes.isChecked(),
                "principais": pg.principais.isChecked(), "isolinhas": pg.isolinhas.isChecked(),
                "vinculos": pg.vinculos.isChecked()}

    def realcar_armaduras(self, ids: set[int]) -> None:
        if not self.resultado_a_vista:
            self.vista_plano.realcar_armaduras(ids)

    def redesenhar_ultima(self) -> None:
        r = self.armado
        if self._atualizando or r is None or self.faixa.currentIndex() != ULTIMA:
            return
        from estructo_ui.mef import cena
        pg = self.pg_ultima
        k, g = min(pg.passo.value(), len(r.fatores) - 1), pg.grandeza.currentData()
        if self._passo is None or self._passo.r is not r or self._passo.k != k:
            self._passo = csfm.EstadoArmado(r, k)
        self.resultado_a_vista = True
        # a ampliação sai do último passo, para a deformada crescer com a carga
        amp = cena.fator_deformada(csfm.EstadoArmado(r, len(r.fatores) - 1), "") * pg.deformada.value() / 10.0
        pg.fator_lb.setText("posição original" if amp == 0 else f"{pn.numero(amp, 0)} vezes")
        d = 1000.0 * np.linalg.norm(r.u, axis=2).max(axis=1)
        pg.curva.definir(d, r.fatores, k)
        pg.passo_lb.setText(f"Passo {k + 1} de {len(r.fatores)}: <b>{pn.numero(r.fatores[k], 2)}</b> da combinação, "
                            f"{pn.numero(d[k], 2)} mm")
        _rotulo, u, titulo = csfm.GRANDEZAS[g]
        op = {"campo": None if g == "aco" else g, "face": None, "titulo": titulo + (f"\n({u})" if u else ""), "para_tela": 1.0,
              "faixa": (0.0, 100.0) if g == "uso" else None, "deformada": amp, "malha": pg.malha.isChecked(),
              "indeformada": amp > 0, "diagrama": None, "escala_diagrama": 1.0, "reacoes": False,
              "principais": pg.direcoes.isChecked(), "isolinhas": pg.isolinhas.isChecked(), "vinculos": pg.vinculos.isChecked(),
              "aco": "cores" if g == "aco" else "linhas" if pg.aco.isChecked() else None}
        self.vista_plano.mostrar_resultado(self._passo, r.combinacao, op, self.texto_valor)
        self._ler(self._leitura)
        if not self.abas_tabelas.isHidden():
            self._encher_tabelas()

    def _modo_ultima(self, qual: str) -> None:
        pg = self.pg_ultima
        self._atualizando = True
        pg.grandeza.setCurrentIndex(pg.grandeza.findData("sc3" if qual == "bielas" else qual))
        pg.direcoes.setChecked(qual == "bielas")
        pg.aco.setChecked(qual != "bielas")
        self._atualizando = False
        self.redesenhar()

    def combinacao_ultima_mudou(self) -> None:
        r = self.armado
        if r is not None and self.estado_ultima.estado == ATUALIZADO and self.pg_ultima.combinacao.currentText() != r.combinacao:
            self._ultima_velha(f"o resultado à vista é o da {r.combinacao}; clique em Calcular (F5)")

    def _largar_ultima(self) -> None:
        self.armado = self._passo = None
        self.pg_ultima.novo_resultado()

    def _ultima_velha(self, porque: str) -> None:
        self.estado_ultima.definir(DESATUALIZADO, porque)
        self.pg_ultima.resumir(False)

    def _modo(self, qual: str) -> None:
        """Os botões da aba Análise: cada um deixa a vista pronta para um tipo de leitura."""
        pg = self.pg_resultados
        self._atualizando = True
        pg.principais.setChecked(qual == "principais")
        if qual in ("deformada", "principais") or qual in self.diag_bts:
            pg.grandeza.setCurrentIndex(pg.grandeza.findData(None))
        elif pg.grandeza.currentData() is None:
            pg.grandeza.setCurrentIndex(0)
        pg.diagrama.setCurrentIndex(pg.diagrama.findData(qual if qual in self.diag_bts else None))
        pg.indeformada.setChecked(qual == "deformada")
        pg.malha.setChecked(qual not in ("principais", *self.diag_bts))
        pg.reacoes.setChecked(False)
        pg.deformada.setValue({"deformada": 10, "tensoes": pg.deformada.value()}.get(qual, 0))
        self._atualizando = False
        self.redesenhar()

    def enquadrar(self) -> None:
        for v in self.vistas:
            if not v.isHidden():
                v.enquadrar()

    def _ler(self, lt: dict | None) -> None:
        pg, r = self.pg_resultados, self.resultado
        self._leitura = lt
        if self.faixa.currentIndex() == VIBRACAO:
            return
        if self.faixa.currentIndex() == ULTIMA:
            self.vista_plano.marcar_leitura(lt)
            self.pg_ultima.leitura.setText("Clique no concreto para ler os valores no nó mais próximo." if lt is None or
                                           self._passo is None else ar.leitura(self._passo, lt))
            return
        for v in self.vistas:
            if not v.isHidden():
                v.marcar_leitura(lt)
        if lt is None or r is None:
            pg.leitura.setText("Clique numa área colorida para ler os valores no nó mais próximo.")
            return
        nome, face = pg.nome.currentText(), pg.face.currentData()
        x, y, z = (pn.numero(v, 3) for v in lt["xyz"])
        solido = r.solidos is not None
        linhas = [f"<b>{'Sólido' if solido else 'Área'} {lt['area']}</b>, nó em X = {x}, Y = {y}, Z = {z} m",
                  nome if solido else f"{nome}, face {face}", ""]
        for g in pg._grandezas():
            if g:
                k, u = pn.na_tela(g)
                linhas.append(f"{r.grandezas[g][0]}: <b>{pn.numero(float(r.campo(g, nome, face)[lt['no']]) * k, 3)}</b> {u}")
        pg.leitura.setText("<br>".join(linhas))

    # ------------------------------------------------------------------ cálculo
    def ver_malha(self) -> bool:
        try:
            an.conferir(self.modelo)
            g = mm.gerar(self.modelo)
        except mo.ModeloInvalido as erro:
            self.avisar(str(erro)[0].upper() + str(erro)[1:])
            return False
        from estructo_ui.mef import cena
        for v in self.vistas:
            if not v.isHidden():
                falso = type("M", (), {"malha": g})
                v._ator("malha", cena.arestas(falso, g.nos), (0.90, 0.92, 0.94), 1.0, 0.8, frente=True)
                v.pedir_desenho()
        texto = f"{len(g.nos)} nós, {pn.elementos(g)} e {len(g.trechos)} trechos de barra."
        if len(g.quads):
            texto += f" Pior ângulo interno: {pn.numero(_pior_angulo(g), 0)}°."
        self.pg_malha.resumo.setText(" ".join([texto, *g.avisos]))
        return True

    def _confirmar_campo(self) -> None:
        campo = QApplication.focusWidget()
        if campo is not None and self.isAncestorOf(campo):
            campo.clearFocus()                                # o campo ainda em edição entra no cálculo

    def calcular_ultima(self) -> bool:
        from estructo_ui.janelas import em_segundo_plano
        self._confirmar_campo()
        self.pg_malha._mudou()
        if self.faixa.currentIndex() != ULTIMA:
            self.faixa.setCurrentIndex(ULTIMA)
        copia, nome = pickle.loads(pickle.dumps(self.modelo)), self.pg_ultima.combinacao.currentText()
        try:
            r = em_segundo_plano.executar(
                lambda aviso: csfm.calcular(copia, nome, avanco=lambda f: aviso(0, 0, f"Aumentando a carga: {pn.numero(f, 2)} da "
                                                                                      "combinação")),
                "Aumentando a carga até o limite da peça…", self, titulo="Carga última", com_aviso=True)
        except mo.ModeloInvalido as erro:
            self.estado_ultima.definir(FALHA, str(erro))
            self._largar_ultima()
            self.redesenhar()
            return False
        self.armado, self._leitura = r, None
        self.estado_ultima.definir(ATUALIZADO, " ".join([
            f"Carga última = {pn.numero(r.fator, 2)} × {nome}; {len(r.quads)} elementos de concreto, "
            f"{len(r.plana.segmentos)} trechos de aço, {len(r.fatores)} passos de carga.", *r.avisos]), nao_atende=r.fator < 0.999)
        self.pg_ultima.novo_resultado()
        self.redesenhar()
        return True

    def quantos_modos_mudou(self, n: float) -> None:
        if self.modal is not None and self.estado_modos.estado == ATUALIZADO and int(n) != self._modos_pedidos:
            self.estado_modos.definir(DESATUALIZADO, "o número de modos mudou; clique em Calcular (F5)")

    def calcular_modos(self) -> bool:
        from estructo_ui.janelas import em_segundo_plano
        self._confirmar_campo()
        self.pg_malha._mudou()
        if self.faixa.currentIndex() != VIBRACAO:
            self.faixa.setCurrentIndex(VIBRACAO)
        self.pg_vibracao.animar.setChecked(False)
        copia, n = pickle.loads(pickle.dumps(self.modelo)), int(self.pg_vibracao.quantos.value())
        try:
            r = em_segundo_plano.executar(lambda: md.calcular(copia, n), "Procurando os modos de vibração…", self,
                                          titulo="Modos de vibração")
        except mo.ModeloInvalido as erro:
            self.estado_modos.definir(FALHA, str(erro))
            self.modal = None
            self.pg_vibracao.novo_resultado()
            self.redesenhar()
            return False
        self.modal, self._modos_pedidos = r, n
        soma = r.participacao.sum(axis=0)
        eixos = [k for k in range(3) if r.massa[k] > 0]
        self.estado_modos.definir(ATUALIZADO, " ".join([
            f"{len(r.casos)} modos; o primeiro tem {pn.numero(r.frequencias[0], 2)} Hz (T = {pn.numero(1 / r.frequencias[0], 3)} s). "
            f"Massa de {pn.numero(r.massa[eixos[0]], 2)} t; participam " + ", ".join(
                f"{pn.numero(100 * soma[k], 0)} % em {'XYZ'[k]}" for k in eixos) + ".", *r.avisos]))
        self.pg_vibracao.novo_resultado()
        self.redesenhar()
        return True

    def calcular(self) -> bool:
        """O Calcular (F5): a análise dos casos e combinações; nas abas da carga última e da vibração, o cálculo delas."""
        if self.faixa.currentIndex() == ULTIMA:
            return self.calcular_ultima()
        if self.faixa.currentIndex() == VIBRACAO:
            return self.calcular_modos()
        from estructo_ui.janelas import em_segundo_plano
        self._confirmar_campo()
        self.pg_malha._mudou()
        copia = pickle.loads(pickle.dumps(self.modelo))
        try:
            r = em_segundo_plano.executar(lambda: an.calcular(copia), "Resolvendo a estrutura…", self,
                                          titulo="Elementos finitos")
        except mo.ModeloInvalido as erro:
            self.estado.definir(FALHA, str(erro))
            return False
        self.resultado, self._leitura = r, None
        p_delta = []
        if r.amplificacao:
            pior = max(r.amplificacao, key=r.amplificacao.get)
            p_delta = [f"P-Δ nas combinações: os deslocamentos crescem até {pn.numero(r.amplificacao[pior], 2)} vezes ({pior})."]
        self.estado.definir(ATUALIZADO, " ".join([
            f"{len(r.malha.nos)} nós, {pn.elementos(r.malha)}, {len(r.malha.trechos)} trechos de barra, "
            f"{len(r.casos)} casos e {len(copia.combinacoes)} combinações.", *p_delta, *r.avisos]))
        self._atualizando = True
        self.pg_resultados.atualizar()
        self._atualizando = False
        if self.faixa.currentIndex() != RESULTADOS:
            self.faixa.setCurrentIndex(RESULTADOS)
        else:
            self.redesenhar()
        return True

    # ------------------------------------------------------------------ tabelas
    def tabelas(self, nome: str) -> list[tuple[str, tuple, list]]:
        """(título, cabeçalho, linhas) das tabelas de resultado do caso, combinação ou envoltória."""
        r = self.resultado
        m = r.modelo
        gl = [k for k in range(6) if mo.ATIVOS[m.tipo][k]]
        uf, um = pn.unidade("forca"), pn.unidade("momento")
        num = pn.numero
        saida = []
        if len(r.envoltoria(nome)) == 1:
            f, linhas = r.reacao(nome), []
            for n in r.apoiados:
                linhas.append([*(num(v, 2) for v in r.malha.nos[n]),
                               *(num(un.em_apresentacao(f[n, k], "forca" if k < 3 else "momento"), 3) for k in gl)])
            total = f[r.apoiados].sum(axis=0)
            linhas.append(["Soma" + (" (sem o apoio elástico)" if any(a.mola > 0 for a in (*m.areas, *m.vinculos_face)) else ""), "", "", *(num(un.em_apresentacao(total[k], "forca"), 3) if k < 3 else "" for k in gl)])
            saida.append(("Reações", ("X (m)", "Y (m)", "Z (m)", *(f"{'FM'[k // 3]}{'XYZ'[k % 3]} ({uf if k < 3 else um})"
                                                                  for k in gl)), linhas))
            u = r.deslocamentos(nome)
            saida.append(("Deslocamentos", ("Ponto", "X (m)", "Y (m)", "Z (m)",
                                            *(f"{mo.GL[k]} ({'mm' if k < 3 else 'mrad'})" for k in gl)),
                          [[str(p), *(num(v, 2) for v in r.malha.nos[n]), *(num(1000 * u[n, k], 3) for k in gl)]
                           for p, n in sorted(r.malha.no_do_ponto.items())]))
        if m.barras:
            _x, v = r.secoes(nome)
            dono = np.array([t.barra for t in r.malha.trechos])
            es = {mo.PLANO: ("N", "Vz", "My"), mo.PLACA: ("Vz", "T", "My")}.get(m.tipo, an.ESFORCOS_BARRA)
            linhas = []
            for b in m.barras:
                k = dono == b.id
                linha = [f"B{b.id}", b.secao]
                for e in es:
                    g = "momento" if e in ("T", "My", "Mz") else "forca"
                    linha += [num(un.em_apresentacao(float(v[e][0, k].min()), g), 3),
                              num(un.em_apresentacao(float(v[e][1, k].max()), g), 3)]
                linhas.append(linha)
            saida.append(("Esforços nas barras", ("Barra", "Seção", *(
                f"{e} {q} ({um if e in ('T', 'My', 'Mz') else uf})" for e in es for q in ("mín.", "máx."))), linhas))
        if len(r.quads):
            pg = self.pg_resultados
            gs = [g for g in pg._grandezas() if g and not g.startswith("u") and g != "vm"] + ["vm"]
            face = pg.face.currentData()
            letra, dono, elementos = ("S", r.malha.solido, r.solidos.hexas) if r.solidos else ("A", r.malha.area, r.quads)
            nos_de = [(a, np.unique(elementos[dono == a])) for a in np.unique(dono)]
            linhas = []
            for g in gs:
                k, u = pn.na_tela(g)
                c = r.campo(g, nome, face) * k
                for a, q in nos_de:
                    i, s = q[c[q].argmin()], q[c[q].argmax()]
                    linhas.append([f"{letra}{a}", r.grandezas[g][0], u, num(c[i], 3), _onde(r, i), num(c[s], 3), _onde(r, s)])
            saida.append(("Tensões nos sólidos" if r.solidos else "Tensões e esforços nas áreas",
                          ("Sólido" if r.solidos else "Área", "Grandeza", "Unidade", "Mínimo", "em (m)", "Máximo", "em (m)"),
                          linhas))
        if r.amplificacao:
            saida.append(("Segunda ordem (P-Δ)", ("Combinação", "Deslocamento ÷ primeira ordem"),
                          [[c, num(v, 3)] for c, v in r.amplificacao.items()]))
        return saida

    def _encher_tabelas(self) -> None:
        atual = self.abas_tabelas.currentIndex()
        self.abas_tabelas.setUpdatesEnabled(False)
        while self.abas_tabelas.count():
            w = self.abas_tabelas.widget(0)
            self.abas_tabelas.removeTab(0)
            w.deleteLater()
        for titulo, cab, linhas in self._tabelas_a_vista()[1]:
            t = QTableWidget(min(len(linhas), LINHAS_TABELA), len(cab))
            t.setHorizontalHeaderLabels(cab)
            t.verticalHeader().setVisible(False)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            for i, linha in enumerate(linhas[:LINHAS_TABELA]):
                for c, v in enumerate(linha):
                    it = QTableWidgetItem(v)
                    if v[:1].isdigit() or v[:1] in "-−":
                        it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    t.setItem(i, c, it)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            t.resizeColumnsToContents()
            for c in range(len(cab)):                         # a folga do estilo das células não entra na conta do Qt
                t.setColumnWidth(c, t.columnWidth(c) + 22)
            if len(linhas) > LINHAS_TABELA:
                k = self.abas_tabelas.addTab(t, f"{titulo} ({LINHAS_TABELA} de {len(linhas)})")
                self.abas_tabelas.setTabToolTip(k, "A tela mostra as primeiras linhas; «Exportar CSV» grava todas.")
            else:
                self.abas_tabelas.addTab(t, titulo)
        self.abas_tabelas.setCurrentIndex(max(0, atual))
        self.abas_tabelas.setUpdatesEnabled(True)

    def _tabelas_a_vista(self) -> tuple[str, list]:
        """(nome do que está à vista, tabelas) da aba atual."""
        if self.faixa.currentIndex() == ULTIMA:
            k = min(self.pg_ultima.passo.value(), len(self.armado.fatores) - 1)
            return f"{self.armado.combinacao} × {pn.numero(self.armado.fatores[k], 2)}", ar.tabelas(self.armado, k)
        if self.faixa.currentIndex() == VIBRACAO:
            return self.pg_vibracao.modo(), vb.tabelas(self.modal, self.pg_vibracao.modo())
        nome = self.pg_resultados.nome.currentText()
        return nome, self.tabelas(nome)

    def _tem_resultado(self, atual: bool = False) -> bool:
        """Há resultado na aba atual (`atual`: e é o do modelo como está)."""
        r, e = {ULTIMA: (self.armado, self.estado_ultima), VIBRACAO: (self.modal, self.estado_modos)}.get(
            self.faixa.currentIndex(), (self.resultado, self.estado))
        return r is not None and (not atual or e.estado == ATUALIZADO)

    def alternar_tabelas(self) -> None:
        if not self._tem_resultado():
            self.avisar("Clique em Calcular (F5) primeiro.")
            return
        ver = self.abas_tabelas.isHidden()
        self.abas_tabelas.setVisible(ver)
        if ver:
            self._encher_tabelas()

    # ------------------------------------------------------------------ arquivos
    def avisar(self, texto: str) -> None:
        self.cursor_lb.setText(f"⚠ {texto}")

    def abrir_modelo(self, m: mo.Modelo, arquivo: str | None = None) -> bool:
        if not self._pode_largar():
            return False
        self.modelo, self.arquivo, self.resultado, self._leitura = m, arquivo, None, None
        self.modal = self._cortado = None
        self.pg_vibracao.novo_resultado()
        self._largar_ultima()
        self._desfazer, self._refazer, self.selecao = [], [], set()
        self._salvo = pickle.dumps(m)
        for e in (self.estado, self.estado_ultima, self.estado_modos):
            e.definir(SEM_RESULTADO, "clique em Calcular (F5)")
        self.abas_tabelas.hide()
        if m.tipo == mo.ESPACIAL and m.pontos:
            self._atualizando = True
            self.pg_modelagem.cota.setValue(max(p.z for p in m.pontos))
            self._atualizando = False
        self.faixa.setCurrentIndex(MODELAGEM)
        self._modelo_mudou()
        for v in self.vistas:
            v.vista_inicial()
        return True

    def mudou_desde_salvo(self) -> bool:
        return pickle.dumps(self.modelo) != self._salvo

    def _pode_largar(self) -> bool:
        if not self.modelo.pontos or not self.mudou_desde_salvo() or not self.isVisible():
            return True
        r = QMessageBox.question(self, "Elementos finitos", "O modelo tem mudanças não salvas. Salvar antes?",
                                 QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                 | QMessageBox.StandardButton.Cancel)
        return r == QMessageBox.StandardButton.Discard or r == QMessageBox.StandardButton.Save and self.salvar()

    def novo(self) -> None:
        self.abrir_modelo(mo.Modelo())

    def abrir(self, caminho: str | None = None) -> bool:
        caminho = caminho or QFileDialog.getOpenFileName(self, "Abrir modelo", "", FILTRO)[0]
        if not caminho:
            return False
        try:
            m = mo.Modelo.de_texto(Path(caminho).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, mo.ModeloInvalido) as erro:
            QMessageBox.warning(self, "Elementos finitos", f"Não foi possível abrir: {erro}")
            return False
        return self.abrir_modelo(m, caminho)

    def salvar(self, caminho: str | None = None) -> bool:
        caminho = caminho or self.arquivo or QFileDialog.getSaveFileName(self, "Salvar modelo", f"{self.modelo.nome}.emef",
                                                                       FILTRO)[0]
        if not caminho:
            return False
        if not caminho.lower().endswith(".emef"):
            caminho += ".emef"
        nome = self.modelo.nome
        if self.arquivo != caminho:
            self.modelo.nome = Path(caminho).stem
        try:
            Path(caminho).write_text(self.modelo.para_texto(), encoding="utf-8")
        except OSError as erro:
            self.modelo.nome = nome
            QMessageBox.warning(self, "Elementos finitos", f"Não foi possível salvar: {erro}")
            return False
        self.arquivo, self._salvo = caminho, pickle.dumps(self.modelo)
        self.titulo_lb.setText(f"{self.modelo.nome}  ·  {Path(caminho).name}")
        return True

    def exportar_pdf(self, caminho: str | None = None) -> str | None:
        from estructo_ui.exportar_calculadora import SEM_RESULTADO as AVISO
        from estructo_ui.mef import memorial
        if not self._tem_resultado(atual=True):
            QMessageBox.warning(self, "Elementos finitos", AVISO)
            return None
        caminho = caminho or QFileDialog.getSaveFileName(self, "Exportar PDF", f"{self.modelo.nome}.pdf", "PDF (*.pdf)")[0]
        if not caminho:
            return None
        try:
            return {ULTIMA: memorial.gravar_ultima, VIBRACAO: memorial.gravar_modos}.get(self.faixa.currentIndex(), memorial.gravar)(
                self, caminho)
        except OSError as erro:
            QMessageBox.warning(self, "Elementos finitos", f"Não foi possível gravar o PDF: {erro}")
            return None

    def exportar_csv(self, caminho: str | None = None) -> str | None:
        if not self._tem_resultado(atual=True):
            self.avisar("Clique em Calcular (F5) primeiro: as tabelas são as do último cálculo.")
            return None
        caminho = caminho or QFileDialog.getSaveFileName(self, "Exportar tabelas", f"{self.modelo.nome}.csv", "CSV (*.csv)")[0]
        if not caminho:
            return None
        import csv
        nome, tabelas = self._tabelas_a_vista()
        try:
            with open(caminho, "w", newline="", encoding="utf-8-sig") as arq:
                w = csv.writer(arq, delimiter=";")
                for titulo, cab, linhas in tabelas:
                    w.writerows([[titulo, nome], cab, *linhas, []])
        except OSError as erro:
            QMessageBox.warning(self, "Elementos finitos", f"Não foi possível gravar: {erro}")
            return None
        return caminho

    def closeEvent(self, evento) -> None:                       # noqa: N802 (nome do Qt)
        if not self._pode_largar():
            evento.ignore()
            return
        self.fechada = True
        self.pg_vibracao.animar.setChecked(False)
        for v in self.vistas:
            v.encerrar()
        super().closeEvent(evento)


def numero_curto(v: float) -> str:
    a = abs(v)
    return pn.numero(v, 0 if a >= 1000 else 1 if a >= 100 else 2 if a >= 1 else 3)


def _pior_angulo(g: mm.MalhaGerada) -> float:
    p = g.nos[g.quads]
    v = np.roll(p, -1, axis=1) - p
    w = -np.roll(v, 1, axis=1)
    c = np.einsum("ijk,ijk->ij", v, w) / (np.linalg.norm(v, axis=2) * np.linalg.norm(w, axis=2))
    a = np.degrees(np.arccos(np.clip(c, -1, 1)))
    return float(a.min() if 90 - a.min() > a.max() - 90 else a.max())


def _onde(r: an.Resultado, i: int) -> str:
    return "; ".join(pn.numero(v, 2) for v in r.malha.nos[r.no[i]])
