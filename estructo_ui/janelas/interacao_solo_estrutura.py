"""SE.7: janela «Interação solo-estrutura» (Análise › Modelos › Fundação e solo).

O fluxo é o do programa de referência: os critérios (sondagens, voltas das reações e fatores das molas), as fundações com a sondagem de cada uma e
as camadas do solo (aba «Fundações e solo», `elementos_interacao`, SE.7b), o processamento do modelo conjunto
e os resultados de cada bloco sobre estacas, tubulão e sapata em malha (cargas, capacidade ou tensão na base, recalque, molas do solo, esforços com
envoltória, armadura e diagramas em elevação) e a bacia de recalques do edifício inteiro, com sapatas, tubulões e radier. A
fundação só entra no pórtico do edifício quando o engenheiro a agrega. Forças na unidade do projeto (tf no perfil TQS). O cálculo é
`estructo.fundacoes.interacao.modelo_conjunto`, fora da linha da interface. Não é modal.
"""
from __future__ import annotations

import copy

import numpy as np
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from estructo import criterios as cr
from estructo import unidades as un
from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import capacidade
from estructo.fundacoes.interacao import elementos as elm
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import sapatas_do_conjunto as sac
from estructo.fundacoes.interacao import tensoes as te
from estructo.fundacoes.interacao import tubuloes_do_conjunto as tuc
from estructo_ui.janelas.bacia_recalques import PainelBacia
from estructo_ui.janelas.elementos_interacao import PainelElementos
from estructo_ui.janelas.figura_fuste import DIAGRAMAS, FiguraFuste
from estructo_ui.janelas import esforcos_fundacao as ef
from estructo_ui.janelas.mapa_sapata import MapaSapata
from estructo_ui.janelas.vigas_rigidez import FiguraViga
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

BASE_PORTICO = mc.BASE_DO_PORTICO
SONDAGENS, VOLTAS = "portico_molas_sondagens", "portico_molas_iteracoes"
OPCOES_SONDAGENS = tuple(elm.NOMES.values())
MODELOS = ((mbl.MINIMO, "Molas mínimas"), (mbl.MAXIMO, "Molas máximas"), (mbl.PORTICO, "Pórtico"))
LADOS = (("vertical", "Vertical (CRV)"), ("horizontal", "Horizontal (CRH)"))
FATORES = tuple(f"portico_molas_{lado}_{m}" for lado, _r in LADOS for m, _n in MODELOS)
CHAVES = (SONDAGENS, VOLTAS, *FATORES)
ENVOLTORIAS = (("Envoltória de ELU", (cb.ELU,)), ("Envoltória de serviço (característica)", (cb.CARACTERISTICA,)))
NOME_MODELO = {mbl.MINIMO: "mínimas", mbl.MAXIMO: "máximas"}
ROTULO_ESFORCO = {"n": "Normal", "vx": "Cortante em X", "vy": "Cortante em Y", "mx": "Momento no plano X", "my": "Momento no plano Y",
                  "ux": "Deslocamento em X", "uy": "Deslocamento em Y", "recalque": "Recalque"}
DIAGRAMA_DO_CAMPO = {c: d for d in DIAGRAMAS for c in d.campos}
DADO = Qt.ItemDataRole.UserRole


def _n(v: float, casas: int) -> str:
    texto = un.formatar_numero(v, casas)
    return texto.lstrip("-") if not any(c in "123456789" for c in texto) else texto


def _forca(v: float, casas: int = 1) -> str:
    return _n(un.em_apresentacao(v, "forca"), casas)


def _pressao(v: float) -> str:
    return _n(un.em_apresentacao(v, "pressao"), 2)


def _e_tubulao(e) -> bool:
    return isinstance(e, tuc.ElementoTubulao)


def _e_sapata(e) -> bool:
    return isinstance(e, sac.ElementoSapata)


def criterios_com(projeto, edificio, valores: dict[str, float]) -> list:
    """Os critérios do projeto com os `valores` no edifício. O que já vale sem a sobrescrita do edifício fica sem ela."""
    from estructo.modelo import Criterio
    novos = [c for c in projeto.criterios if not (c.chave in valores and c.escopo == "edifício" and c.alvo == edificio.id)]
    for chave, valor in valores.items():
        if float(cr.valor_efetivo(chave, novos, edificio.norma, edificio=edificio.id).valor) != float(valor):
            novos.append(Criterio(chave, float(valor), "edifício", edificio.id))
    return copy.deepcopy(novos)


class JanelaInteracao(QDialog):
    def __init__(self, projeto, edificio, pai: QWidget | None = None, *, configurar=None, calcular=None, ir_para=None, no_portico=None,
                 executar=None, editar=None, editar_furo=None):
        """`configurar(critérios)`: aplica a lista nova no projeto. `calcular()`: o `ModeloConjunto`. `ir_para(bloco)`: mostra na planta.
        `no_portico()`: abre o pórtico com a fundação no visualizador de esforços. `executar(diferença)`: o comando de domínio no projeto.
        `editar(fundação)` e `editar_furo(id)`: as janelas do elemento e do boletim; True quando algo mudou."""
        self.no_portico = no_portico
        super().__init__(pai)
        self.projeto, self.edificio, self.configurar, self.calcular, self.ir_para = projeto, edificio, configurar, calcular, ir_para
        self.modelo = None
        self.setObjectName("janelaInteracao")
        self.setWindowTitle(f"Interação solo-estrutura — {edificio.nome}")
        self.setModal(False)
        self.resize(1520, 860)
        coluna = QVBoxLayout(self)
        corpo = QHBoxLayout()
        corpo.addWidget(self._painel_criterios())
        self.paginas = QTabWidget()
        self.paginas.setObjectName("paginasInteracao")
        self.resultados = self._painel_resultados()
        self.elementos = PainelElementos(projeto, edificio, self._tabela, self._preencher,
                                         criterio=lambda: tuple(elm.NOMES)[max(self.sondagens.currentIndex(), 0)])
        self.paginas.addTab(self.elementos, "Fundações e solo")
        self.paginas.addTab(self.resultados, "Resultados")
        corpo.addWidget(self.paginas, 1)
        coluna.addLayout(corpo, 1)
        rodape = QHBoxLayout()
        self.nota = QLabel()
        self.nota.setObjectName("notaInteracao")
        self.nota.setWordWrap(True)
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        rodape.addWidget(self.nota, 1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._lidos: dict[str, float] = {}                         # os critérios como estavam na última leitura do projeto
        self._base_anterior = float(mbl.NAO)                       # a da base dos blocos antes de agregar
        self._chave, self._vencido, self._revisao = None, False, projeto.revisao
        self._ler_criterios()
        self._mostrar()
        for nome, funcao in (("executar", executar), ("editar", editar), ("editar_furo", editar_furo)):
            if funcao is not None:
                setattr(self.elementos, nome, lambda dado, funcao=funcao: self._alterar(funcao, dado))
        self.elementos.atualizar()
        self.sondagens.currentIndexChanged.connect(lambda *_: self.elementos.atualizar())
        relogio = QTimer(self)                                     # a janela não é modal: o modelo pode mudar com ela aberta
        relogio.timeout.connect(self.conferir_modelo)
        relogio.start(700)

    # --- montagem -------------------------------------------------------------------------------------------------
    def _painel_criterios(self) -> QWidget:
        painel = QWidget()
        painel.setFixedWidth(330)
        col = QVBoxLayout(painel)
        col.setContentsMargins(0, 0, 0, 0)
        botoes = QHBoxLayout()
        self.botao_processar = self._botao("processarInteracao", "processar_global", "Processar\no conjunto",
                                           "Aplica os critérios e resolve o edifício com as estacas, os tubulões, as sapatas e as molas do solo")
        self.botao_processar.clicked.connect(self.processar)
        self.botao_agregar = self._botao("agregarInteracao", "interacao_solo", "Agregar\nao pórtico",
                                         "Ligado: o pórtico do edifício passa a usar estas fundações, com as molas do solo, em "
                                         "todos os cálculos. Desligado: a base volta à de antes.")
        self.botao_agregar.setCheckable(True)
        self.botao_agregar.clicked.connect(self._agregar)
        botoes.addWidget(self.botao_processar)
        self.botao_relatorio = self._botao("relatorioInteracao", "relatorios", "Relatório\nem PDF",
                                           "Critérios, cargas, armadura, diagramas e a listagem das molas e dos esforços de cada estaca")
        self.botao_relatorio.clicked.connect(self.pedir_relatorio)
        botoes.addWidget(self.botao_agregar)
        botoes.addWidget(self.botao_relatorio)
        col.addLayout(botoes)
        self.botao_portico = self._botao("porticoInteracao", "somente_fundacao", "Ver no pórtico espacial",
                                         "Abre o pórtico com as fundações e as molas do solo: diagramas, deslocamentos e reações do solo")
        self.botao_portico.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.botao_portico.setMinimumSize(312, 48)
        self.botao_portico.clicked.connect(lambda: self.no_portico())
        self.botao_portico.setVisible(self.no_portico is not None)
        col.addWidget(self.botao_portico)
        self.estado = QLabel()
        self.estado.setObjectName("estadoInteracao")
        self.estado.setWordWrap(True)
        col.addWidget(self.estado)

        solo = QGroupBox("Molas do solo")
        g = QVBoxLayout(solo)
        g.addWidget(QLabel("Sondagens de cada fundação"))
        self.sondagens = QComboBox()
        self.sondagens.setObjectName("sondagensInteracao")
        self.sondagens.addItems(OPCOES_SONDAGENS)
        g.addWidget(self.sondagens)
        linha = QHBoxLayout()
        rotulo = QLabel("Voltas com as reações do pórtico")
        self.voltas = QSpinBox()
        self.voltas.setObjectName("voltasInteracao")
        self.voltas.setRange(0, 10)
        self.voltas.setToolTip("Quantas vezes as molas são refeitas com a carga de cada estaca. Com 0, valem as da carga admissível do solo.")
        linha.addWidget(rotulo, 1)
        linha.addWidget(self.voltas)
        g.addLayout(linha)
        col.addWidget(solo)

        caixa = QGroupBox("Fatores sobre as molas")
        g = QGridLayout(caixa)
        self.fatores: dict[str, QDoubleSpinBox] = {}
        for c, (_lado, nome) in enumerate(LADOS):
            g.addWidget(QLabel(nome.replace(" (", "\n(")), 0, c + 1, Qt.AlignmentFlag.AlignHCenter)
        for ln, (m, nome) in enumerate(MODELOS):
            g.addWidget(QLabel(nome), ln + 1, 0)
            for c, (lado, _r) in enumerate(LADOS):
                campo = QDoubleSpinBox()
                campo.setObjectName(f"fator_{lado}_{m}")
                campo.setRange(0.1, 10.0)
                campo.setSingleStep(0.1)
                campo.setDecimals(2)
                self.fatores[f"portico_molas_{lado}_{m}"] = campo
                g.addWidget(campo, ln + 1, c + 1)
        texto = QLabel("As molas mínimas e máximas dão a envoltória da fundação; as do pórtico entram no edifício quando a fundação é agregada.")
        texto.setWordWrap(True)
        pintar(texto, lambda: f"color:{CORES.texto_secundario};")
        g.addWidget(texto, len(MODELOS) + 1, 0, 1, 3)
        col.addWidget(caixa)
        self.titulo_avisos = QLabel("Avisos")
        self.titulo_avisos.setStyleSheet("font-weight:600;")
        col.addWidget(self.titulo_avisos)
        self.avisos = QLabel()
        self.avisos.setObjectName("avisosInteracao")
        self.avisos.setWordWrap(True)
        self.avisos.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.avisos.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(self.avisos)
        col.addWidget(rolagem, 1)
        self.sondagens.currentIndexChanged.connect(self._mudou)
        self.voltas.valueChanged.connect(self._mudou)
        for campo in self.fatores.values():
            campo.valueChanged.connect(self._mudou)
        return painel

    @staticmethod
    def _botao(nome: str, desenho: str, texto: str, dica: str) -> QToolButton:
        b = QToolButton()
        b.setObjectName(nome)
        b.setIcon(icone(desenho))
        b.setIconSize(QSize(36, 36))
        b.setText(texto)
        b.setToolTip(dica)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setMinimumSize(100, 88)
        return b

    @staticmethod
    def _tabela(nome: str) -> QTableWidget:
        t = QTableWidget(0, 0)
        t.setObjectName(nome)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setAlternatingRowColors(True)
        t.setWordWrap(False)
        return t

    def _painel_resultados(self) -> QWidget:
        divisor = QSplitter(Qt.Orientation.Vertical)
        cima = QSplitter(Qt.Orientation.Horizontal)
        self.tabela_blocos, self.tabela_estacas = self._tabela("blocosInteracao"), self._tabela("estacasInteracao")
        self.titulo_estacas = QLabel("Estacas")
        self.tabela_tubuloes = self._tabela("tubuloesInteracao")
        self.fundacoes = QTabWidget()
        self.fundacoes.setObjectName("fundacoesInteracao")
        self.fundacoes.addTab(self.tabela_blocos, "Blocos sobre estacas")
        self.fundacoes.addTab(self.tabela_tubuloes, "Tubulões")
        self.tabela_sapatas = self._tabela("sapatasInteracao")
        self.fundacoes.addTab(self.tabela_sapatas, "Sapatas")
        for i in (1, 2):
            self.fundacoes.setTabVisible(i, False)
        cima.addWidget(self.fundacoes)
        self.titulo_estacas.setStyleSheet("font-weight:600;")
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(0, 6, 0, 0)
        c.addWidget(self.titulo_estacas)
        c.addWidget(self.tabela_estacas, 1)
        cima.addWidget(w)
        cima.setSizes([700, 450])
        divisor.addWidget(cima)

        baixo = QWidget()
        col = QVBoxLayout(baixo)
        col.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        self.combinacao, self.molas, self.plano = QComboBox(), QComboBox(), QComboBox()
        self.combinacao.setObjectName("combinacaoInteracao")
        self.molas.setObjectName("molasInteracao")
        self.plano.setObjectName("planoInteracao")
        self.plano.addItems(["X", "Y"])
        for rotulo, campo in (("Resultado", self.combinacao), ("Molas", self.molas), ("Plano da flexão", self.plano)):
            campo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            linha.addWidget(QLabel(rotulo))
            linha.addWidget(campo)
            linha.addSpacing(12)
        self.sem_etapa = QLabel()                                  # PRE.10d: a fundação sem resultado na etapa escolhida
        self.sem_etapa.setObjectName("semEtapaInteracao")
        self.sem_etapa.setWordWrap(True)
        self.sem_etapa.hide()
        pintar(self.sem_etapa, lambda: f"font-weight:600; color:{CORES.ambar};")
        linha.addStretch(1)
        col.addLayout(linha)
        col.addWidget(self.sem_etapa)
        self.abas = QTabWidget()
        self.figura, self.mapa, self.pilha = FiguraFuste(), MapaSapata(), QStackedWidget()
        self.pilha.addWidget(self.figura)
        self.pilha.addWidget(self.mapa)
        self.tabela_extremos, self.tabela_molas = self._tabela("extremosInteracao"), self._tabela("crvCrhInteracao")
        self.abas.addTab(self.pilha, "Diagramas em elevação")
        self.abas.addTab(self.tabela_extremos, "Maiores esforços e deslocamentos")
        self.abas.addTab(self.tabela_molas, "Molas do solo (CRV e CRH)")
        aba = QWidget()
        coluna = QVBoxLayout(aba)
        self.texto_armadura, self.tabela_armadura = QLabel(), self._tabela("armaduraInteracao")
        self.texto_armadura.setObjectName("textoArmadura")
        self.texto_armadura.setWordWrap(True)
        self.texto_armadura.setStyleSheet("font-weight:600;")
        coluna.addWidget(self.texto_armadura)
        coluna.addWidget(self.tabela_armadura, 1)
        self.aba_armadura = aba
        self.abas.addTab(aba, "Armadura do fuste")
        self.aba_vigas, self.tabela_vigas, self.figura_viga = QWidget(), self._tabela("vigasRigidezInteracao"), FiguraViga()      # SE.3f2
        coluna = QVBoxLayout(self.aba_vigas)
        coluna.addWidget(self.tabela_vigas, 2)
        coluna.addWidget(self.figura_viga, 3)
        self.tabela_vigas.currentCellChanged.connect(lambda *_a: self.figura_viga.mostrar(self._escolhido(self.tabela_vigas)))
        self.abas.addTab(self.aba_vigas, "Vigas de rigidez")
        self.abas.setTabVisible(self.abas.indexOf(self.aba_vigas), False)
        self.aba_tensoes = QWidget()
        coluna = QVBoxLayout(self.aba_tensoes)
        self.texto_tensoes, self.tabela_tensoes = QLabel(), self._tabela("tensoesInteracao")
        self.texto_tensoes.setObjectName("textoTensoes")
        self.texto_tensoes.setWordWrap(True)
        coluna.addWidget(self.texto_tensoes)
        coluna.addWidget(self.tabela_tensoes, 1)
        self.abas.addTab(self.aba_tensoes, "Tensões")
        self.bacia = PainelBacia(self._tabela, self._preencher)
        self.abas.addTab(self.bacia, "Bacia de recalques")
        self.abas.currentChanged.connect(self._da_aba)
        col.addWidget(self.abas, 1)
        divisor.addWidget(baixo)
        divisor.setSizes([230, 580])
        self.fundacoes.currentChanged.connect(self._trocou_bloco)
        for tabela in (self.tabela_blocos, self.tabela_tubuloes, self.tabela_sapatas):
            tabela.itemSelectionChanged.connect(self._trocou_bloco)
            tabela.itemDoubleClicked.connect(self._na_planta)
        self.tabela_estacas.itemSelectionChanged.connect(self._detalhe)
        self.tabela_estacas.itemSelectionChanged.connect(self._da_aba)
        for campo in (self.combinacao, self.molas):
            campo.currentIndexChanged.connect(self._da_aba)
        for campo in (self.combinacao, self.molas, self.plano):
            campo.currentIndexChanged.connect(self._detalhe)
        return divisor

    @staticmethod
    def _preencher(tabela: QTableWidget, colunas, linhas, esquerda=(0,)) -> None:
        """`linhas`: [(textos, dado, cor da última coluna ou None, dica)]."""
        tabela.blockSignals(True)
        tabela.clear()
        tabela.setColumnCount(len(colunas))
        tabela.setHorizontalHeaderLabels(colunas)
        tabela.setRowCount(len(linhas))
        for i, (textos, dado, cor, dica) in enumerate(linhas):
            for c, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                item.setTextAlignment((Qt.AlignmentFlag.AlignLeft if c in esquerda else Qt.AlignmentFlag.AlignRight)
                                      | Qt.AlignmentFlag.AlignVCenter)
                item.setToolTip(dica)
                if c == 0:
                    item.setData(DADO, dado)
                if cor and c == len(textos) - 1:
                    item.setForeground(QColor(cor))
                tabela.setItem(i, c, item)
        tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        tabela.horizontalHeader().setStretchLastSection(len(colunas) - 1 in esquerda)
        if linhas and linhas[0][1] is not None:                   # as tabelas só de leitura não têm dado na linha
            tabela.selectRow(0)
        tabela.blockSignals(False)

    # --- critérios e processamento --------------------------------------------------------------------------------
    def _valor(self, chave: str) -> float:
        return float(cr.valor_efetivo(chave, self.projeto.criterios, self.edificio.norma, edificio=self.edificio.id).valor)

    def _ler_criterios(self) -> None:
        campos = (self.sondagens, self.voltas, *self.fatores.values())
        for campo in campos:
            campo.blockSignals(True)
        mudados = self.valores()                                  # o que o engenheiro já mexeu e ainda não processou fica
        self._lidos = {k: self._valor(k) for k in CHAVES}
        tela = {**self._lidos, **mudados}
        self.sondagens.setCurrentIndex(round(tela[SONDAGENS]))
        self.voltas.setValue(round(tela[VOLTAS]))
        for chave, campo in self.fatores.items():
            campo.setValue(tela[chave])
        for campo in campos:
            campo.blockSignals(False)
        self.botao_agregar.setEnabled(mc.muda_o_portico(self.edificio))         # o radier não muda o pórtico
        self.botao_agregar.setChecked(round(self._valor(BASE_PORTICO)) == mbl.DISCRETIZADA)

    def valores(self) -> dict[str, float]:
        """Os critérios mexidos na tela desde a última leitura do projeto."""
        if not self._lidos:
            return {}
        tela = {SONDAGENS: float(self.sondagens.currentIndex()), VOLTAS: float(self.voltas.value()),
                **{k: round(c.value(), 2) for k, c in self.fatores.items()}}
        return {k: v for k, v in tela.items() if v != self._lidos[k]}

    def conferir_modelo(self) -> None:
        """Relê os critérios e marca o resultado como vencido quando o projeto muda fora da janela."""
        if self.projeto.revisao == self._revisao:
            return
        self._revisao = self.projeto.revisao
        self._ler_criterios()
        self._vencido = self.modelo is not None and (self._chave is None or mc.chave(self.projeto, self.edificio) != self._chave)
        self._mudou()
        self._rodape()
        self.elementos.atualizar()

    def _alterar(self, funcao, dado) -> bool:
        """Uma alteração pedida na aba «Fundações e solo»; o resultado de antes fica vencido na hora."""
        ok = bool(funcao(dado))
        revisao = self._revisao
        self.conferir_modelo()
        if self._revisao == revisao:                              # recusada ou cancelada: os campos voltam ao que está no modelo
            self.elementos.atualizar()
        return ok

    def _mudou(self, *_a) -> None:
        self._estado("" if self.modelo is None else "Critérios alterados: clique em Processar o conjunto." if self.valores() else
                     "O modelo mudou depois do processamento: clique em Processar o conjunto." if self._vencido else "")

    def _estado(self, texto: str = "", cor: str = "") -> None:
        if not texto and self.modelo is not None:
            m = self.modelo
            todos = (*m.elementos, *m.tubuloes, *m.sapatas_no_solo)
            n, fora, total = sum(e.situacao != mc.ATENDE for e in todos), len(m.fora), len(todos)
            tipos = [t for t, tem in ((("O bloco", "blocos", "à carga admissível"), m.elementos), (("O tubulão", "tubulões", "à tensão admissível"), m.tubuloes),
                                      (("A sapata", "sapatas", "à tensão admissível"), m.sapatas_no_solo)) if tem]
            um, varios, limite = tipos[0] if len(tipos) == 1 else ("", "fundações", "ao solo")
            artigo = "As" if varios in ("sapatas", "fundações") else "Os"
            if not total and not fora and not mc.muda_o_portico(self.edificio) and m.rasas:
                texto, cor = "Edifício sem fundação que mude o pórtico: só a bacia de recalques.", "verde_ok"
            elif not total:
                texto, cor = "Nenhuma fundação ficou com as molas do solo: veja os avisos.", "ambar"
            elif n:
                texto, cor = (f"{n} de {total} {varios} não " + ("atende." if n == 1 else "atendem.")) if total > 1 else f"{um or 'A fundação'} não atende.", "vermelho"
            else:
                texto, cor = (f"{artigo} {total} {varios} atendem {limite} e ao recalque." if total > 1 else f"{um} atende {limite} e ao recalque."), "verde_ok"
                if fora or self.modelo.avisos:
                    cor = "ambar"
                    texto += " Falta conferir: " + " e ".join(
                        ([f"{fora} " + ("fundação fora" if fora == 1 else "fundações fora") + " do cálculo"] if fora else [])
                        + (["os avisos do pórtico"] if self.modelo.avisos else [])) + "."
            da_bacia, atende = self._da_bacia()
            texto += da_bacia
            if not atende:
                cor = "vermelho"
            elif self.modelo.rasas.fora and cor == "verde_ok":
                cor = "ambar"
        elif not texto:
            texto = "Confira os critérios e clique em Processar o conjunto."
        self.botao_relatorio.setEnabled(self.modelo is not None and bool(self.modelo.elementos or self.modelo.rasas) and not self.valores() and not self._vencido)
        self.botao_portico.setEnabled(self.modelo is not None and bool(self.modelo.elementos or self.modelo.tubuloes or self.modelo.sapatas_no_solo) and not self.valores() and not self._vencido)
        self.estado.setText(texto)
        # a função não guarda a janela: um ciclo rótulo-janela faria a coleta de lixo destruir a janela fora de ordem
        pintar(self.estado, lambda nome=cor or "ambar": f"font-weight:600; color:{getattr(CORES, nome)};")

    def _da_bacia(self) -> tuple[str, bool]:
        """(o que a bacia do edifício inteiro diz contra os limites, se atende)."""
        if not self.modelo.elementos and not self.modelo.rasas:
            return "", True
        try:
            b = ba.dos_pilares(self.modelo)
        except ValueError as erro:
            return f" Sem a bacia de recalques: {erro}", True
        pilares, pares = sum(not p.ok for p in b.pilares), sum(not d.ok for d in b.distorcoes)
        faltas = ([f"{pilares} " + ("pilar passa" if pilares == 1 else "pilares passam") + " do recalque limite"] if pilares else []) + (
            [f"{pares} " + ("par de vizinhos passa" if pares == 1 else "pares de vizinhos passam") + " da distorção ou da diferença limite"] if pares else [])
        if faltas:
            return f" Na bacia de recalques, {' e '.join(faltas)}.", False
        return (" Os recalques e as distorções entre vizinhos atendem." if b.distorcoes else " O recalque atende."), True

    def processar(self) -> None:
        novos = self.valores()
        if novos and self.configurar is not None:
            self.configurar(criterios_com(self.projeto, self.edificio, novos))
        self._lidos = {}
        self._ler_criterios()
        self._vencido, self._revisao = False, self.projeto.revisao
        try:
            self._chave = mc.chave(self.projeto, self.edificio)
            modelo = self.calcular()
        except Exception as erro:                                 # falta de dado ou pórtico que não resolve: a mensagem fica na janela
            self.modelo = None
            self._mostrar()
            self._estado(f"Não foi possível processar: {erro}", "vermelho")
            return
        self.modelo = modelo
        self._mostrar()
        self.paginas.setCurrentWidget(self.resultados)

    def _agregar(self, ligado: bool) -> None:
        if ligado:
            self._base_anterior = self._valor(BASE_PORTICO)
        if self.configurar is not None:
            self.configurar(criterios_com(self.projeto, self.edificio, {BASE_PORTICO: float(mbl.DISCRETIZADA) if ligado else
                                                                       self._base_anterior}))
        self.botao_agregar.setChecked(round(self._valor(BASE_PORTICO)) == mbl.DISCRETIZADA)
        self._rodape()

    # --- resultados -----------------------------------------------------------------------------------------------
    def _rodape(self) -> None:
        agregado = self.botao_agregar.isChecked()
        partes = ["Fundações agregadas ao pórtico: processe o edifício (F5) para levar o efeito às armaduras." if agregado else
                  "Fundações fora do pórtico do edifício: a base dos pilares segue os critérios."]
        if self.modelo is not None:
            tipos = [n for n, tem in (("do bloco", self.modelo.elementos), ("do tubulão", self.modelo.tubuloes), ("da sapata", self.modelo.sapatas_no_solo)) if tem]
            if tipos:
                pesos = " e o ".join((", o ".join(tipos[:-1]), tipos[-1])) if len(tipos) > 1 else tipos[0]
                partes.append(f"Os esforços incluem o peso {pesos}; não incluem " + ("o peso das estacas nem " if self.modelo.elementos else "") + "a majoração da 2ª ordem global.")
            if self.modelo.sapatas:
                partes.append(f"No pórtico, {self.modelo.sapatas} " + ("sapata fica" if self.modelo.sapatas == 1 else "sapatas ficam")
                              + " com a base dos critérios.")
        self.nota.setText(" ".join(partes))

    def _mostrar(self) -> None:
        m, f = self.modelo, un.unidade_de_apresentacao("forca")
        for campo in (self.combinacao, self.molas):
            campo.blockSignals(True)
            campo.clear()
        linhas, tubuloes, sapatas, avisos, por_aviso = [], [], [], [], {}
        if m is not None:
            for e in m.elementos:
                linhas.append(((e.nome, ", ".join(e.pilares),
                                f"{len(e.estacas)} ø{_n(100 * e.diametro, 0)} × {_n(e.comprimento, 1)} m", e.sondagem,
                                _forca(e.pior.nk_max), _forca(e.capacidade.admissivel), _n(e.aproveitamento, 2), _n(1000 * e.recalque, 1),
                                e.situacao), e, CORES.verde_ok if e.situacao == mc.ATENDE else CORES.vermelho,
                               f"Pavimento {e.pavimento}. {e.tipo}. Admissível do solo {_forca(e.capacidade.solo)} {f} ({e.capacidade.metodo}), do concreto "
                               f"{_forca(e.capacidade.concreto)} {f}. Molas calculadas com {_forca(e.carga)} {f} por "
                               "estaca, a carga " + ("da reação do pórtico" if e.da_reacao else "admissível do solo") + ". Dois cliques mostram o bloco na planta."))
                for a in e.avisos:
                    por_aviso.setdefault(a, []).append(e.nome)
            for e in m.tubuloes:
                tubuloes.append(self._linha_do_tubulao(e))
                for a in (*(f"{x.texto} ({x.referencia})" for x in e.faltas), *e.avisos):
                    por_aviso.setdefault(a, []).append(e.nome)
            nomes = {b.id: b.nome for pav in self.edificio.pavimentos for b in getattr(pav, "blocos", ()) or ()}
            for e in m.sapatas_no_solo:
                sapatas.append(self._linha_da_sapata(e))
                for a in e.avisos:
                    por_aviso.setdefault(a, []).append(e.nome)
            das_sapatas = {s.id: s.nome for pav in self.edificio.pavimentos for s in getattr(pav, "sapatas", ()) or ()}
            dos_tubuloes = {t.id: t.nome for pav in self.edificio.pavimentos for t in getattr(pav, "tubuloes", ()) or ()}
            for ident, texto in m.fora:
                if ident in das_sapatas:
                    sapatas.append(((das_sapatas[ident], *["—"] * 7, "Base dos critérios"), "", CORES.ambar, texto))
                elif ident in dos_tubuloes:
                    tubuloes.append(((dos_tubuloes[ident], *["—"] * 7, "Base dos critérios"), "", CORES.ambar, texto))
                else:
                    linhas.append(((nomes.get(ident, "—"), *["—"] * 7, "Base dos critérios"), "", CORES.ambar, texto))
                avisos.append(texto)
            avisos += [f"Pórtico: {a}" for a in m.avisos]
            for nome, t in ba.avisos_das_bases(m):
                if nome not in por_aviso.setdefault(t, []):
                    por_aviso[t].append(nome)
            avisos += [f"{nome}: fora da bacia de recalques, {motivo}" for _i, nome, motivo in m.rasas.fora] + list(m.rasas.avisos)
            avisos += [f"{texto}." for _i, texto in ba.radiers_sem_interacao(m)]
            avisos += [f"{', '.join(nomes_)}: {a}" for a, nomes_ in por_aviso.items()]
            self.combinacao.addItems([n for n, _f in ENVOLTORIAS])
            for c in m.combinacoes:
                self.combinacao.addItem(f"{c.nome} ({c.finalidade})", c.nome)
            for combinacoes in m.combinacoes_das_etapas():               # PRE.10d: as etapas de montagem do pré-moldado
                self.combinacao.insertSeparator(self.combinacao.count())
                for nome, finalidade in combinacoes:
                    self.combinacao.addItem(f"{nome} ({finalidade})", nome)
            if len(m.modelos) > 1:
                self.molas.addItem("Mínimas e máximas", None)
            for k in m.modelos:
                self.molas.addItem(NOME_MODELO[k].capitalize() if len(m.modelos) > 1 else "Um modelo só", k)
        for campo in (self.combinacao, self.molas):
            campo.blockSignals(False)
        self._preencher(self.tabela_blocos, ("Bloco", "Pilares", "Estacas", "Sondagens", f"Nk máx.\n({f})",
                                             f"Admissível\n({f})", "Nk/Adm.", "Recalque\n(mm)", "Situação"), linhas, (0, 1, 2, 3, 8))
        u = un.unidade_de_apresentacao("pressao")
        self._preencher(self.tabela_tubuloes, ("Tubulão", "Pilares", "Fuste / base (cm)\n× comprimento", f"σ máx.\n({u})", f"σ adm.\n({u})", "σ/σadm", "Base\ncomprimida", "Recalque\n(mm)", "Situação"),
                        tubuloes, (0, 1, 2, 8))
        self._preencher(self.tabela_sapatas, ("Sapata", "Pilares", "Dimensões\n(cm)", f"σ máx.\n({u})", f"σ adm.\n({u})", "σ/σadm", "Base\ncomprimida", "Recalque\n(mm)", "Situação"),
                        sapatas, (0, 1, 2, 8))
        self.fundacoes.blockSignals(True)
        cheias = [i for i, lista in enumerate((linhas, tubuloes, sapatas)) if lista] or [0]
        for i in range(3):
            self.fundacoes.setTabVisible(i, i in cheias)
        if self.fundacoes.currentIndex() not in cheias:
            self.fundacoes.setCurrentIndex(cheias[0])
        self.fundacoes.blockSignals(False)
        self.avisos.setText("\n\n".join(f"{a[0].upper()}{a[1:]}" for a in avisos))
        self.titulo_avisos.setVisible(bool(avisos))
        if m is not None and m.rasas and not m.elementos and not m.tubuloes and not m.sapatas_no_solo:
            self.abas.setCurrentWidget(self.bacia)
        self._estado()
        self._rodape()
        self._trocou_bloco()

    def _escolhido(self, tabela: QTableWidget):
        i = tabela.currentRow()
        dado = tabela.item(i, 0).data(DADO) if i >= 0 and tabela.item(i, 0) is not None else None
        return None if dado == "" else dado

    def _fundacao(self):
        """O bloco, o tubulão ou a sapata da aba à vista."""
        return self._escolhido((self.tabela_blocos, self.tabela_tubuloes, self.tabela_sapatas)[max(self.fundacoes.currentIndex(), 0)])

    @staticmethod
    def _linha_da_sapata(e) -> tuple:
        pior, f, u, b = e.pior, un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("pressao"), e.base
        t = pior.tensao
        altura = _n(100 * e.altura, 0) if abs(e.altura - e.altura_borda) < 1e-9 else f"{_n(100 * e.altura_borda, 0)}/{_n(100 * e.altura, 0)}"
        return ((e.nome, ", ".join(e.pilares), f"{_n(100 * b.bx, 0)} × {_n(100 * b.by, 0)} × {altura}", _pressao(t) if t is not None else "—",
                 _pressao(pior.verificacao.admissivel), _n(pior.aproveitamento, 2) if t is not None else "—", f"{_n(100 * e.comprimida, 0)} %", _n(1000 * e.recalque, 1),
                 e.situacao), e, CORES.verde_ok if e.situacao == mc.ATENDE else CORES.vermelho,
                f"Pavimento {e.pavimento}. Sapata {'rígida' if e.rigida else 'flexível'}, em malha de {e.divisoes[0]} × {e.divisoes[1]} divisões. Solo: {e.sondagem}. "
                f"Peso da sapata {_forca(e.peso)} {f}" + (f", do reaterro {_forca(e.reaterro)} {f}" if e.reaterro else "") + f". Tensão admissível {_pressao(e.solo.tensao)} {u} "
                f"por {e.solo.regra}, 15 % maior com o vento como ação principal. CRV {_n(un.em_apresentacao(e.solo.kv, 'forca'), 0)} {f}/m³. Dois cliques mostram a "
                "sapata na planta.")

    def _casos_da_sapata(self, e) -> None:
        f, mom, u = (un.unidade_de_apresentacao(k) for k in ("forca", "momento", "pressao"))
        varios, linhas = len(self.modelo.modelos) > 1, []
        for c in e.casos:
            t = c.verificacao.tensoes
            linhas.append(((c.combinacao, *([NOME_MODELO[c.modelo].capitalize()] if varios else []), _forca(c.n), *(_n(un.em_apresentacao(m, "momento"), 2) for m in (c.mx, c.my)),
                            _pressao(c.tensao) if t else "—", _pressao(c.minima), _pressao(c.verificacao.admissivel), f"{_n(100 * t.comprimida, 0)} %" if t else "0 %",
                            _n(1000 * c.verificacao.recalque, 1), "Atende" if c.atende else "Não atende"), 0, CORES.verde_ok if c.atende else CORES.vermelho,
                           ("A base não se equilibra: tração ou resultante fora dela." if not t else
                            f"Molas tracionadas em {_n(100 * c.tracionada, 0)} % da área: σ máx. e a base comprimida são as do solo que só comprime." if c.tracionada else "")))
        self.titulo_estacas.setText(f"Sapata {e.nome} nas combinações características")
        self._preencher(self.tabela_estacas, ("Combinação", *(["Molas"] if varios else []), f"N no fundo\n({f})", f"Mx no fundo\n({mom})", f"My no fundo\n({mom})", f"σ máx.\n({u})",
                                              f"σ mín.\n({u})", f"σ adm.\n({u})", "Base\ncomprimida", "Recalque\n(mm)", "Situação"), linhas)

    def _abas_da_fundacao(self, e) -> None:
        """A sapata não tem fuste: no lugar dos diagramas em elevação, a tensão em planta e, com vigas de rigidez, os esforços delas."""
        sapata, vigas = _e_sapata(e), self.abas.indexOf(self.aba_vigas)
        com_vigas = sapata and bool(e.vigas)
        if not com_vigas and self.abas.currentIndex() == vigas:
            self.abas.setCurrentIndex(0)
        self.abas.setTabVisible(vigas, com_vigas)
        self.pilha.setCurrentWidget(self.mapa if sapata else self.figura)
        self.abas.setTabText(0, "Tensões em planta" if sapata else "Diagramas em elevação")
        if sapata and self.abas.currentIndex() in (1, self.abas.indexOf(self.aba_armadura)):
            self.abas.setCurrentIndex(0)
        for i in (1, self.abas.indexOf(self.aba_armadura)):
            self.abas.setTabVisible(i, not sapata)
        self.plano.setEnabled(not sapata)

    def _sapata_em_planta(self, e) -> None:
        nome, m, u = self.combinacao.currentData(), self.modelo, un.unidade_de_apresentacao("forca_por_comprimento")
        m, na_etapa = m.na_etapa(e.id, nome) if nome else (m, nome)      # na combinação de uma etapa, a malha e as molas dela
        minimas, maximas = sac.envoltoria_dos_nos(m, e.id, na_etapa, self.molas.currentData())
        casos = [m.malha_da_sapata(e.id, k) for k in m.modelos]
        self.mapa.mostrar(e, m.dados_da_sapata(e.id), casos[0], maximas, f"Sapata {e.nome}: " + (
            f"tensão no solo na {nome}" if nome else "maior tensão no solo em cada ponto, envoltória de serviço (característica)"))
        nomes = [f" {NOME_MODELO[k]}" if len(casos) > 1 else "" for k in m.modelos]
        nos, linhas = casos[0].nos[casos[0].pilares:], []

        def k(v: float) -> str:
            return _n(un.em_apresentacao(v, "forca_por_comprimento"), 0)
        molas = [c.molas() for c in casos]
        um = np.allclose(minimas, maximas)
        for i, (x, y, _z) in enumerate(nos):
            linhas.append(((str(i + 1), _n(100 * x, 0), _n(100 * y, 0), _n(casos[0].areas[i], 3), *(k(a[i, 2]) for a in molas), *(k(a[i, 0]) for a in molas),
                            *([_pressao(maximas[i])] if um else [_pressao(minimas[i]), _pressao(maximas[i])])), None, None, ""))
        t = un.unidade_de_apresentacao("pressao")
        self._preencher(self.tabela_molas, ("Nó", "X (cm)", "Y (cm)", "Área (m²)", *(f"CRV{n} ({u})" for n in nomes), *(f"CRH{n} ({u})" for n in nomes),
                                            *([f"σ ({t})"] if um else [f"σ mín. ({t})", f"σ máx. ({t})"])), linhas, ())

    def _vigas_da_sapata(self, e) -> None:
        f, mom = un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("momento")
        linhas = []
        for v in e.vigas:
            def momento(x, com=v.tem_esforco):
                return _n(un.em_apresentacao(x.valor, "momento"), 2) if com else "—", _n(x.armadura, 2) if com and np.isfinite(x.armadura) else "—"
            linhas.append(((v.nome, f"{_n(100 * v.b, 0)} × {_n(100 * v.h, 0)}", *momento(v.inferior), *momento(v.superior), _forca(v.v) if v.tem_esforco else "—",
                            _n(v.asw, 2) if v.tem_esforco else "—", v.situacao), v, CORES.vermelho if v.faltas else CORES.verde_ok if v.tem_esforco else None,
                           "A sapata está como rígida: não se deforma e a viga não tem esforço." if not v.tem_esforco else
                           f"Md+ na {v.inferior.combinacao or '—'}, a {_n(v.inferior.s, 2)} m; Vd na {v.combinacao_v}. d = {_n(100 * v.d, 1)} cm; VRd2 = {_forca(v.vrd2)} {f}."
                           + (f" Armadura comprimida: {_n(v.inferior.comprimida, 2)} cm²." if v.inferior.comprimida > 0.0 else "")))
        self._preencher(self.tabela_vigas, ("Viga", "Seção\n(cm)", f"Md inferior\n({mom})", "As inferior\n(cm²)", f"Md superior\n({mom})", "As superior\n(cm²)",
                                            f"Vd\n({f})", "Asw\n(cm²/m)", "Situação"), linhas)
        self.figura_viga.mostrar(self._escolhido(self.tabela_vigas))

    def _tensoes_da_sapata(self, e) -> None:
        c, u = e.pior, un.unidade_de_apresentacao("pressao")
        self.texto_tensoes.setText(
            f"<b>Sapata {e.nome}</b>, {'rígida' if e.rigida else 'flexível'}, com o fundo na cota {_n(e.base.cota, 2)} m. "
            + (f"Tensão no solo de até {_pressao(c.tensao)} {u} na {c.combinacao}, a que governa" if c.tensao is not None else
               f"Na {c.combinacao} a base não se equilibra: tração ou resultante fora dela")
            + f". Admissível: {_pressao(e.solo.tensao)} {u}, por {e.solo.regra}. O peso da sapata e o do reaterro entram na tensão.")
        self._preencher(self.tabela_tensoes, ("Memória do CRV e da tensão admissível",), [((m,), None, None, "") for m in e.solo.memoria], (0,))

    @staticmethod
    def _linha_do_tubulao(e) -> tuple:
        g, pior, f, u = e.geometria, e.pior, un.unidade_de_apresentacao("forca"), un.unidade_de_apresentacao("pressao")
        t = pior.verificacao.tensoes
        return ((e.nome, ", ".join(e.pilares), f"ø{_n(100 * g.fuste, 0)} / ø{_n(100 * g.base, 0)} × {_n(g.comprimento, 1)} m",
                 _pressao(t.maxima) if t else "—", _pressao(pior.verificacao.admissivel), _n(pior.aproveitamento, 2) if t else "—",
                 f"{_n(100 * e.comprimida, 0)} %", _n(1000 * e.recalque, 1), e.situacao), e, CORES.verde_ok if e.situacao == mc.ATENDE else CORES.vermelho,
                f"Pavimento {e.pavimento}. Solo: {e.sondagem}. N no fundo até {_forca(e.nk_max)} {f}, com o peso próprio de {_forca(e.peso)} {f}. Tensão admissível {_pressao(e.solo.tensao)} {u} "
                f"por {e.solo.regra}, 15 % maior com o vento como ação principal. CRV {_n(un.em_apresentacao(e.solo.kv, 'forca'), 0)} {f}/m³. Dois cliques mostram o "
                "tubulão na planta." + (f" {e.sem_armadura}" if e.sem_armadura else ""))

    def _bases_do_tubulao(self, e) -> None:
        f, mom, u = (un.unidade_de_apresentacao(k) for k in ("forca", "momento", "pressao"))
        varios, linhas = len(self.modelo.modelos) > 1, []
        for c in e.casos:
            t = c.verificacao.tensoes
            linhas.append(((c.combinacao, *([NOME_MODELO[c.modelo].capitalize()] if varios else []), _forca(c.n), _n(un.em_apresentacao(c.m, "momento"), 2),
                            *((_pressao(t.maxima), _pressao(t.minima)) if t else ("—", "—")), _pressao(c.verificacao.admissivel),
                            f"{_n(100 * t.comprimida, 0)} %" if t else "0 %", _n(1000 * c.verificacao.recalque, 1),
                            "Atende" if c.verificacao.atende else "Não atende"), 0, CORES.verde_ok if c.verificacao.atende else CORES.vermelho,
                           "" if t else "A base não se equilibra: tração ou resultante fora dela."))
        self.titulo_estacas.setText(f"Base do tubulão {e.nome} nas combinações características")
        self._preencher(self.tabela_estacas, ("Combinação", *(["Molas"] if varios else []), f"N no fundo\n({f})", f"M no fundo\n({mom})", f"σ máx.\n({u})",
                                              f"σ mín.\n({u})", f"σ adm.\n({u})", "Base\ncomprimida", "Recalque\n(mm)", "Situação"), linhas)

    def _trocou_bloco(self, *_a) -> None:
        e, f = self._fundacao(), un.unidade_de_apresentacao("forca")
        self._abas_da_fundacao(e)
        if _e_tubulao(e) or _e_sapata(e):
            (self._bases_do_tubulao if _e_tubulao(e) else self._casos_da_sapata)(e)
            if _e_sapata(e):
                self._vigas_da_sapata(e)
            self._detalhe()
            self._da_aba()
            return
        linhas = []
        for i, s in enumerate(e.estacas if e is not None else ()):
            razao = max(capacidade.verificar_estaca(e.capacidade, q).carga for q in (s.nk_max, s.nk_min))
            linhas.append(((s.nome, _n(100 * s.x, 0), _n(100 * s.y, 0), _forca(s.nk_max), _forca(s.nk_min), _n(razao, 2),
                            _n(1000 * s.recalque, 1)), i, CORES.vermelho if s.recalque > capacidade.RECALQUE_LIMITE else None,
                           ("Recalque acima de 20 mm. " if s.recalque > capacidade.RECALQUE_LIMITE else "")
                           + ("Carga acima da admissível. " if razao > 1.0 + 1e-9 else "") +
                           f"Maior carga na {s.combinacao}"))
        self.titulo_estacas.setText(f"Estacas do bloco {e.nome}" if e is not None else "Estacas")
        self._preencher(self.tabela_estacas, ("Estaca", "X\n(cm)", "Y\n(cm)", f"Nk máx.\n({f})", f"Nk mín.\n({f})", "Nk/Adm.",
                                              "Recalque\n(mm)"), linhas)
        self._detalhe()
        self._da_aba()

    def _da_aba(self, *_a) -> None:
        """A armadura, as tensões e a bacia só se calculam com a aba à vista."""
        aba = self.abas.currentWidget()
        if aba is self.aba_armadura:
            self._armadura()
        elif aba is self.aba_tensoes:
            self._tensoes()
        elif aba is self.bacia:
            self.bacia.mostrar(self.modelo, self.combinacao.currentData(), self.molas.currentData())

    def _tensoes(self) -> None:
        e, i = self._fundacao(), self._escolhido(self.tabela_estacas)
        if e is None or i is None:
            self.texto_tensoes.setText("")
            self._preencher(self.tabela_tensoes, (), [])
            return
        if _e_tubulao(e) or _e_sapata(e):
            (self._tensoes_do_tubulao if _e_tubulao(e) else self._tensoes_da_sapata)(e)
            return
        nome = self.combinacao.currentData()
        if nome and self.modelo.na_etapa(e.id, nome) is None:
            self.texto_tensoes.setText(self.sem_etapa.text())
            self._preencher(self.tabela_tensoes, (), [])
            return
        t, u = te.da_estaca(self.modelo, e.id, i, nome, self.molas.currentData()), un.unidade_de_apresentacao("pressao")

        def p(v: float) -> str:
            return _n(un.em_apresentacao(v, "pressao"), 2)

        def mpa(v: float) -> str:
            return _n(v / 1000.0, 1)
        varios = len(self.modelo.modelos) > 1
        self.texto_tensoes.setText(
            f"<b>Estaca {e.estacas[i].nome} do bloco {e.nome}</b>, " + (f"na {nome}" if nome else "na envoltória de serviço (característica)")
            + f". Concreto: de {mpa(t.concreto_min.valor)} a {mpa(t.concreto_max.valor)} MPa na seção sem fissura (compressão positiva), o maior a "
            f"{_n(t.concreto_max.z, 2)} m da cabeça. O atrito acima da ruptura num trecho mostra que as molas são lineares: a segurança da estaca é a "
            "da carga admissível.")
        linhas = []
        for x in t.trechos:
            prof = x.ate + e.boca - e.cota
            solo = next((c.solo for c in e.camadas if prof <= c.base + 1e-9), e.camadas[-1].solo)
            linhas.append(((f"Atrito de {_n(e.cota - x.de, 2)} a {_n(e.cota - x.ate, 2)}", str(solo), p(x.atrito), p(x.ruptura), f"{_n(100 * x.mobilizado, 0)} %",
                            x.combinacao, *([NOME_MODELO[x.modelo].capitalize()] if varios else [])), None, None, ""))
        linhas.append(((f"Ponta em {_n(e.cota - t.ponta.z, 2)}", linhas[-1][0][1], p(t.ponta.valor), p(t.ponta_ruptura), f"{_n(100 * t.ponta_mobilizada, 0)} %",
                        *((t.ponta.combinacao, *([NOME_MODELO[t.ponta.modelo].capitalize()] if varios else [])) if t.ponta.valor > 0.0 else
                          ("—", *(["—"] if varios else [])))), None, None, ""))
        self._preencher(self.tabela_tensoes, ("Trecho (cotas em m)", "Solo", f"Tensão ({u})", f"Na ruptura ({u})", "Mobilizado", "Combinação",
                                              *(["Molas"] if varios else [])), linhas, (0, 1, 5, 6))

    def _tensoes_do_tubulao(self, e) -> None:
        c, u = e.pior, un.unidade_de_apresentacao("pressao")
        t = c.verificacao.tensoes
        self.texto_tensoes.setText(
            f"<b>Base do tubulão {e.nome}</b>, ø{_n(100 * e.geometria.base, 0)} cm na cota {_n(e.base.cota, 2)} m. "
            + (f"Tensão no solo de {_pressao(t.minima)} a {_pressao(t.maxima)} {u} na {c.combinacao}, a que governa" if t else
               f"Na {c.combinacao} a base não se equilibra: tração ou resultante fora dela")
            + f". Admissível: {_pressao(e.solo.tensao)} {u}, por {e.solo.regra}. O atrito do fuste não conta.")
        self._preencher(self.tabela_tensoes, ("Memória do CRV e da tensão admissível",), [((m,), None, None, "") for m in e.solo.memoria], (0,))

    def _armadura(self) -> None:
        e, i = self._fundacao(), self._escolhido(self.tabela_estacas)
        if e is None or i is None or _e_sapata(e):
            self.texto_armadura.setText("")
            self._preencher(self.tabela_armadura, (), [])
            return
        tubulao = _e_tubulao(e)
        if tubulao and e.id in self.modelo.sem_armadura:
            self.texto_armadura.setText(f"Fuste do tubulão {e.nome}: {self.modelo.sem_armadura[e.id]}")
            self._preencher(self.tabela_armadura, (), [])
            return
        a = self.modelo.armadura(e.id, i)
        r = a.resultado
        quem = f"Fuste do tubulão {e.nome}" if tubulao else f"Estaca {e.estacas[i].nome} do bloco {e.nome}"
        self.texto_armadura.setText(f"{quem}: {a.texto}. Aproveitamento {_n(r.uso_flexao, 2)} na flexão e "
                                    f"{_n(r.uso_cisalhamento, 2)} no cisalhamento, em todas as combinações de ELU (z: profundidade da boca do furo)." if a.adotada else
                                    f"{quem}: nenhum arranjo de barras atende. Aumente o diâmetro" + (" do fuste." if tubulao else " ou o número de estacas."))
        self._preencher(self.tabela_armadura, ("Verificação", "Calculado", "Limite", "Referência", "Situação"),
                        [((v.item, v.calculado, v.limite, v.referencia, "Atende" if v.ok else "Não atende"), None,
                          CORES.verde_ok if v.ok else CORES.vermelho, "") for v in a.verificacoes], (0, 1, 2, 3, 4))

    def pedir_relatorio(self) -> None:
        nome = QFileDialog.getSaveFileName(self, "Gravar relatório", "interacao-solo-estrutura.pdf", "PDF (*.pdf)")[0]
        if nome:
            self.gravar_relatorio(nome)

    def gravar_relatorio(self, caminho: str) -> int:
        """Grava o PDF e devolve o número de folhas; 0 quando não deu, com o motivo na janela."""
        from estructo.desenho import relatorio_interacao
        try:
            folhas = relatorio_interacao.gerar_pdf(self.projeto, self.edificio, self.modelo, caminho)
        except OSError as erro:                                   # pasta sem permissão ou PDF aberto no leitor
            self._estado(f"Não foi possível gravar o relatório: {erro}", "vermelho")
            return 0
        self.nota.setText(f"Relatório gravado em {caminho}, com {folhas} folhas.")
        return folhas

    def _finalidades(self):
        i = self.combinacao.currentIndex()
        return ENVOLTORIAS[i][1] if 0 <= i < len(ENVOLTORIAS) else None

    def _detalhe(self, *_a) -> None:
        e, i, nome = self._fundacao(), self._escolhido(self.tabela_estacas), self.combinacao.currentData()
        fora = e is not None and bool(nome) and self.modelo.na_etapa(e.id, nome) is None
        self.sem_etapa.setText(f"{e.nome} sem resultado em {nome}: {self.modelo.por_que_sem_a_etapa(e.id, nome)}" if fora else "")
        self.sem_etapa.setVisible(fora)
        if e is None or i is None or fora or self.combinacao.currentIndex() < 0:
            self.figura.limpar(self.sem_etapa.text())
            self.mapa.limpar()
            for t in (self.tabela_extremos, self.tabela_molas):
                self._preencher(t, (), [])
            return
        if _e_sapata(e):
            self._sapata_em_planta(e)
            return
        m, modelo, finalidades = self.modelo, self.molas.currentData(), self._finalidades()
        if finalidades is None:
            valores = m.envoltoria_da_combinacao(e.id, i, nome, modelo)
            extremos = m.extremos_da_combinacao(e.id, i, nome, modelo)
        else:
            valores, extremos = m.envoltoria(e.id, i, finalidades, modelo), m.extremos(e.id, i, finalidades, modelo)
        self.figura.mostrar(e, [no.z for no in m.fuste(e.id, i).nos], valores, self.plano.currentIndex())
        varios = len(m.modelos) > 1
        linhas = []
        for x in extremos:
            d = DIAGRAMA_DO_CAMPO[x.esforco]
            nome = ROTULO_ESFORCO[x.esforco] + ((" (compressão)" if x.valor >= 0.0 else " (tração)") if x.esforco == "n" else "")
            linhas.append(((nome, f"{_n(d.valor(x.valor), d.casas)} {d.unidade}", _n(x.z, 2), _n(e.cota - x.z, 2), x.combinacao,
                            *([NOME_MODELO[x.modelo].capitalize()] if varios else [])), None, None, ""))
        self._preencher(self.tabela_extremos, ("Esforço ou deslocamento", "Maior valor", "Abaixo da cabeça (m)", "Cota (m)", "Combinação",
                                               *(["Molas"] if varios else [])), linhas, (0, 4, 5))
        self._preencher_molas(e, i, m.na_etapa(e.id, self.combinacao.currentData())[0] if finalidades is None else m)

    def _preencher_molas(self, e, i: int, m) -> None:
        """`m`: o modelo da combinação escolhida; na etapa de montagem, as molas são as da carga dela."""
        u = un.unidade_de_apresentacao("forca_por_comprimento")
        fustes = [m.fuste(e.id, i, k) for k in m.modelos]
        nomes = [f" {NOME_MODELO[k]}" if len(m.modelos) > 1 else "" for k in m.modelos]

        def k(v: float) -> str:
            return _n(un.em_apresentacao(v, "forca_por_comprimento"), 0)
        linhas = []
        for nos in zip(*(f.nos for f in fustes)):
            z = nos[0].z
            prof = z + e.boca - e.cota
            solo = next((c.solo for c in e.camadas if prof <= c.base + 1e-9), e.camadas[-1].solo)
            linhas.append(((_n(z, 2), _n(e.cota - z, 2), str(solo), *(k(no.kz) for no in nos), *(k(no.kh) for no in nos)), None, None, ""))
        self._preencher(self.tabela_molas, ("Abaixo da cabeça (m)", "Cota (m)", "Solo", *(f"CRV{n} ({u})" for n in nomes),
                                            *(f"CRH{n} ({u})" for n in nomes)), linhas, (2,))

    def _na_planta(self, *_a) -> None:
        e = self._fundacao()
        if e is not None and self.ir_para is not None:
            self.ir_para(e)


def abrir(principal, edificio, calcular=None) -> JanelaInteracao:
    """A janela do edifício, ligada aos critérios do projeto; `calcular()` troca o cálculo (testes)."""
    from estructo_ui.janelas import em_segundo_plano
    from estructo.modelo.comandos import alterar
    from estructo.modelo.comandos_modelador import definir_estacas_radier
    from estructo_ui.janelas.criterios import SubstituirCriterios
    from estructo_ui.janelas.sondagem import JanelaDadosSondagem
    projeto = principal.projeto

    def processar():
        if principal.projeto is not projeto:
            raise ValueError("esta janela é de outro projeto, que não está mais aberto.")

        def conta():
            modelo = mc.guardado_da_interacao(projeto, edificio)
            if modelo is None:
                modelo = mc.calcular(projeto, edificio, sapatas=True)
            if (modelo.elementos or modelo.rasas) and any(c.finalidade == cb.CARACTERISTICA for c in modelo.combinacoes):
                ba.dos_pilares(modelo)                            # os avisos e o estado da janela já saem prontos
            return modelo
        return em_segundo_plano.executar(conta, "Resolvendo o edifício com as fundações…", principal, "Interação solo-estrutura")

    def resolver():
        modelo = (calcular or processar)()
        if principal.projeto is projeto and hasattr(principal, "registrar_recalques"):
            principal.registrar_recalques(edificio, modelo)
        return modelo

    def configurar(criterios):
        if principal.projeto is projeto:
            principal._configurar(SubstituirCriterios(projeto, criterios, projeto.norma))

    def no_portico():
        if principal.projeto is projeto:
            principal.abrir_visualizador_esforcos(ef.PREFIXO + mbl.MINIMO, "N")

    def executar(diferenca) -> bool:
        return principal.projeto is projeto and principal._executar_dominio(diferenca)

    def editar(fundacao) -> bool:
        if principal.projeto is not projeto:
            return False
        if fundacao.tipo == elm.ESTACA_RADIER:
            laje = next(lj for pav in edificio.pavimentos for lj in pav.lajes if lj.id == fundacao.dono)
            estacas = principal.comandos_modelador.pedir_estacas(edificio, laje)
            return estacas is not None and executar(definir_estacas_radier(edificio, laje.id, estacas))
        abrir_editor = {elm.BLOCO: principal.editar_bloco, elm.SAPATA: principal.editar_sapata, elm.TUBULAO: principal.editar_tubulao}
        return bool(abrir_editor[fundacao.tipo](fundacao.id))

    def editar_furo(ident: str) -> bool:
        pav, furo = next((pav, s) for pav in edificio.pavimentos for s in pav.sondagens if s.id == ident)
        dialogo = JanelaDadosSondagem(furo, principal, cota_planta=float(pav.cota))
        return bool(principal.executar_janela_esquema(dialogo)) and dialogo.alterado() and executar(alterar(edificio, ident, **dialogo.campos()))

    planta = {b.id: pav.id for pav in edificio.pavimentos for lista in ("blocos", "tubuloes", "sapatas") for b in getattr(pav, lista, ()) or ()}
    ir = getattr(principal, "ir_para_aviso", None)
    janela = JanelaInteracao(projeto, edificio, principal, configurar=configurar, calcular=resolver,
                             ir_para=(lambda e: ir(planta[e.id], e.id)) if ir else None, no_portico=no_portico,
                             executar=executar, editar=editar, editar_furo=editar_furo)
    janela.show()
    return janela
