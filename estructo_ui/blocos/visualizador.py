"""Q.8a: visualizador do bloco isolado (proposta, seção 7; ADR-0010, E). P.12d1: barra de contexto acima das vistas,
camadas num menu, faixa com o estado do resultado e a barra escolhida na tabela destacada no 3D e na planta.

Uma tela, sem cálculo próprio: escolhe a combinação, o método das reações (R1 Nokkentved ou R2 rígido de 6 GL, com ou
sem tração nas estacas) e a solução da treliça (elástica ou mínimo aço), e mostra o 3D, a planta, a tabela de reações com a envoltória e a
geotecnia (Q.4c), a tabela de barras com As (Q.5c/Q.5d) e os avisos do cálculo. Faixa permanente: resultado ainda não
comparado com o TQS (a paridade é o Q.5j e o gate G10B).

Q.8b2: aba "Comparação de métodos": reações por estaca pelos quatro métodos (R1 a R4, com a convergência de malha e a
diferença contra o R2, `comparacao.quadro`) e a armadura inferior principal pelo B3 e pelo B2 (CEB-70,
`comparacao.armadura_inferior`), lado a lado. Coluna de método que não se aplica fica com "—" e o motivo embaixo.

Q.8b4: aba "Edição da treliça": ligar, desligar e acrescentar barras (`blocos.edicao_trelica`), remover uma edição ou
voltar à treliça automática, com a barra escolhida na tabela preenchendo os extremos. Com `persistir_edicao`, a edição
vai ao modelo pelo comando de domínio (desfazer da janela principal) e a tela recalcula com a lista que o modelo guardou.

Q.2c2: os valores iniciais dos seletores e os parâmetros da treliça (β, d', tirantes, tg θ mínima), da ancoragem (φ do
tirante) e dos complementares (distribuição, pele) vêm dos critérios do bloco (`blocos.criterios.parametros`).
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import comparacao as cmp
from estructo.fundacoes.blocos import edicao_trelica as et
from estructo.fundacoes.blocos import complementares as cp
from estructo.fundacoes.blocos import envoltoria as ev
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos import vista as vb
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.criterios import ParametrosBlocos, parametros
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo_ui.blocos.planta_bloco import VISTAS as VISTAS_2D, PlantaBloco
from estructo_ui.blocos.vista3d_bloco import COR_NO, Vista3DBloco
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, BarraContexto, BotaoCamadas, FaixaAviso, FaixaEstado, cartao)

# rótulo → (blocos_metodo_reacoes, blocos_estacas_sem_tracao)
METODOS = (("R2 — rígido de 6 GL (Schiel)", ("Rígido 6 GL (R2)", False)), ("R1 — Nokkentved", ("Nokkentved (R1)", False)),
           ("R2 — estacas só à compressão (D-243)", ("Rígido 6 GL (R2)", True)),
           ("R3 — grelha sobre molas", ("Grelha sobre molas (R3)", False)),
           ("R3 — estacas só à compressão", ("Grelha sobre molas (R3)", True)),
           ("R4 — placa sobre molas", ("Placa sobre molas (R4)", False)),
           ("R4 — estacas só à compressão", ("Placa sobre molas (R4)", True)))
SOLUCOES = (("Elástica (energia mínima)", "elástica"), ("Mínimo aço (caminho de carga)", "mínimo aço"))
CAMADAS = (("bielas", "Bielas"), ("tirantes", "Tirantes, arranque e suspensão"), ("nodal", "Região nodal"),
           ("rotulos", "Forças nas barras"), ("setas", "Cargas e reações (3D)"),
           ("aproveitamento", "Aproveitamento das estacas (planta)"), ("tipo_nos", "Tipo dos nós (CCC, CCT, CTT)"),
           ("triedro", "Eixos x, y, z (3D)"), ("cotas", "Cotas (planta e cortes)"))
AVISO_TQS = "Resultado ainda não validado."
DETALHE_TQS = "Resultado ainda não validado contra o TQS: use para conferência."
# P.12d1: cabeçalhos curtos, com a explicação na dica. Item 11 da revisão de otimização (27/11/2026): força na
# unidade da tela (tf no perfil TQS), não mais «kN» fixo.
def colunas_reacoes() -> tuple[tuple[str, str], ...]:
    uf = un.unidade_de_apresentacao("forca")
    return (("Estaca", "Identificação da estaca"),
            (f"R comb. ({uf})", "Reação na combinação escolhida, com o peso próprio do bloco quando a combinação o "
                                "inclui"),
            (f"Máx. ({uf})", "Maior reação entre todas as combinações"),
            ("Comb. máx.", "Combinação da maior reação"),
            (f"Mín. ({uf})", "Menor reação entre todas as combinações"),
            ("Comb. mín.", "Combinação da menor reação"),
            ("Geotecnia (R/adm)", "Maior razão entre a reação característica e a capacidade admissível da "
                                  "estaca, com a combinação crítica e a situação"))
TEXTO_ATUALIZADO = "Resultado das entradas atuais. Combinação, método, camadas e abas não alteram as entradas."
TEXTO_DESATUALIZADO = ("As entradas mudaram depois deste cálculo: os valores mostrados são do resultado anterior. "
                       "Clique em Calcular.")


def _fmt(v: float, casas: int = 1) -> str:
    return un.formatar_numero(v, casas)          # item 11: o formatador único (vírgula decimal, ponto de milhar)


def _forca(v: float) -> str:
    """Força interna (kN) na unidade da tela."""
    return un.formatar_grandeza(v, "forca")


class VisualizadorBloco(QWidget):
    def __init__(self, bloco: Bloco, combinacoes: list[cg.Combinacao], parent: QWidget | None = None,
                 criterios: ParametrosBlocos | None = None, persistir_edicao=None) -> None:
        super().__init__(parent)
        self.criterios = parametros(elemento=bloco.id) if criterios is None else criterios
        self.setWindowTitle(f"Bloco {bloco.id} — visualizador")
        self.bloco = bloco
        self.combinacoes = list(combinacoes)
        self.envoltoria: ev.ResultadoEnvoltoria | None = None
        self.resultado: bt.ResultadoBT | None = None
        self.destaque: str | None = None          # nome da barra escolhida na tabela (BarraCena.nome)
        # Q.8b4: quem guarda a edição da treliça (o modelo, pelo comando de domínio); None = só nesta tela
        self.persistir_edicao = persistir_edicao
        self._desatualizado: str | None = None

        # P.12d1: sem a lateral fixa de 300 px; combinação e métodos numa barra compacta acima das vistas, camadas num
        # menu recolhível e o estado real do resultado numa faixa acima das abas
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoBloco")
        for c in self.combinacoes:
            self.combinacao.addItem(c.nome, c.nome)
        self.combinacao.setMinimumContentsLength(6)
        self.explicacao = QLabel()
        self.explicacao.setObjectName("textoSecundario")
        self.explicacao.setMinimumWidth(80)
        self.metodo = QComboBox()
        self.metodo.setObjectName("metodoReacoes")
        for rot, _ in METODOS:
            self.metodo.addItem(rot)
        escolha = (self.criterios.metodo_reacoes,
                   self.criterios.estacas_sem_tracao and not self.criterios.metodo_reacoes.startswith("Nokkentved"))
        self.metodo.setCurrentIndex(next((k for k, (_, m) in enumerate(METODOS) if m == escolha), 0))
        self.solucao = QComboBox()
        self.solucao.setObjectName("solucaoTrelica")
        for rot, s in SOLUCOES:
            self.solucao.addItem(rot, s)
        self.solucao.setCurrentIndex(max(0, self.solucao.findData(self.criterios.solucao_trelica)))
        self.botao_camadas = BotaoCamadas("Camadas")
        for k, rot in CAMADAS:
            self.botao_camadas.adicionar(k, rot).toggled.connect(self._camadas_mudaram)
        self.camadas: dict[str, QCheckBox] = dict(self.botao_camadas.caixas)
        self.transparente = self.botao_camadas.adicionar("transparente", "Bloco transparente")
        self.transparente.toggled.connect(self._camadas_mudaram)
        self.botao_camadas.separador()
        self.rotulos_todos = QComboBox()
        self.rotulos_todos.setObjectName("rotulosBarras")
        self.rotulos_todos.addItem("Rótulos: todos", True)
        self.rotulos_todos.addItem("Rótulos: só a barra selecionada", False)
        self.rotulos_todos.setToolTip("Com uma barra escolhida na tabela Bielas e tirantes, mostrar o rótulo só dela "
                                      "reduz a sobreposição dos números")
        self.rotulos_todos.currentIndexChanged.connect(self._camadas_mudaram)
        self.botao_camadas.adicionar_widget(self.rotulos_todos)
        barra = BarraContexto()
        barra.adicionar("Combinação:", self.combinacao)
        barra.adicionar("Reações:", self.metodo)
        barra.adicionar("Bielas e tirantes:", self.solucao, 1)
        barra.adicionar("Camadas:", self.botao_camadas)
        # Q.7: o bloco flexível pelo modelo sólido, numa janela própria (o cálculo leva alguns segundos)
        self.botao_solido = QPushButton("Sólido 3D e tensões…")
        self.botao_solido.setObjectName("botaoBlocoSolido")
        self.botao_solido.setToolTip("Bloco flexível pelo modelo sólido: campo de tensões, reações, cortes e "
                                     "dimensionamento da combinação escolhida")
        self.botao_solido.clicked.connect(self.abrir_solido)
        self.janela_solido = None
        barra.adicionar("", self.botao_solido)
        hexa = lambda rgb: "#" + "".join(f"{int(round(c * 255)):02X}" for c in rgb)
        legenda = QLabel(f"<span style='color:{hexa(vb.COMPRESSAO)}'>■</span> compressão (bielas tracejadas na "
                         f"planta) &nbsp; <span style='color:{hexa(vb.TRACAO)}'>■</span> tração &nbsp; "
                         "espessura ∝ |F| &nbsp;&nbsp; nós: "
                         + " ".join(f"<span style='color:{hexa(c)}'>●</span> {k}" for k, c in COR_NO.items())
                         + " (rótulo no pilar e nos que não atendem)")
        legenda.setObjectName("textoSecundario")
        self.faixa_tqs = FaixaAviso(AVISO_TQS)
        self.faixa_tqs.setToolTip(DETALHE_TQS)          # o identificador do roteiro fica na dica, fora do fluxo
        self.faixa_estado = FaixaEstado()

        self.vista3d = Vista3DBloco()
        self.planta = PlantaBloco()
        esquerda = QWidget()
        ce = QVBoxLayout(esquerda)
        ce.setContentsMargins(0, 0, 0, 0)
        ce.addWidget(self.explicacao)                    # a combinação por extenso, no alto da vista 3D
        ce.addWidget(self.vista3d, 1)
        ce.addWidget(legenda)
        topo = QSplitter(Qt.Orientation.Horizontal)
        topo.addWidget(cartao(esquerda))
        # Q.8b6: planta ou corte 2D (x–z, y–z) na mesma vista
        self.vista2d = QComboBox()
        self.vista2d.setObjectName("vista2dBloco")
        for chave, (rot, _, _) in VISTAS_2D.items():
            self.vista2d.addItem(rot.split(" (")[0], chave)
        self.vista2d.setToolTip("Planta ou corte vertical do bloco; no corte, todas as barras da treliça aparecem "
                                "projetadas no plano, com a largura e a altura do bloco cotadas")
        self.vista2d.currentIndexChanged.connect(self._vista2d_mudou)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        linha2d = QHBoxLayout()
        linha2d.addWidget(QLabel("Vista 2D:"))
        linha2d.addWidget(self.vista2d)
        # Q.8b8: rótulo das estacas com a reação da combinação escolhida ou com a envoltória (máx e mín)
        self.reacoes_2d = QComboBox()
        self.reacoes_2d.setObjectName("reacoes2dBloco")
        self.reacoes_2d.addItem("Reações da combinação", False)
        self.reacoes_2d.addItem("Envoltória (máx e mín)", True)
        self.reacoes_2d.setToolTip("Nas estacas da vista 2D: a reação da combinação escolhida ou a maior e a menor "
                                   "de todas as combinações, com a combinação de cada uma")
        self.reacoes_2d.currentIndexChanged.connect(self._reacoes_2d_mudou)
        linha2d.addSpacing(12)
        linha2d.addWidget(self.reacoes_2d)
        linha2d.addStretch(1)
        cd.addLayout(linha2d)
        cd.addWidget(self.planta, 1)
        topo.addWidget(cartao(direita))
        topo.setSizes([640, 420])

        self.abas = QTabWidget()
        self.tab_reacoes = QTableWidget(0, 7)
        for j, (rot, dica) in enumerate(colunas_reacoes()):
            item = QTableWidgetItem(rot)
            item.setToolTip(dica)
            self.tab_reacoes.setHorizontalHeaderItem(j, item)
        self.tab_barras = QTableWidget(0, 4)
        self.tab_barras.setHorizontalHeaderLabels(["Tipo", "Barra (nós)", f"Força ({un.unidade_de_apresentacao('forca')})",
                                                  "As (cm²)"])
        self.tab_barras.horizontalHeaderItem(2).setToolTip("Tração positiva")
        self.tab_barras.horizontalHeaderItem(3).setToolTip("Área de aço necessária do tirante (As = T/fyd)")
        self.tab_barras.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tab_barras.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tab_barras.itemSelectionChanged.connect(self._barra_escolhida)
        self.tab_nos = QTableWidget(0, 6)
        self.tab_nos.setHorizontalHeaderLabels(["Nó / barra", "Classe ou φ", "Solicitação", "Limite",
                                                "Taxa", "Situação"])
        for t in (self.tab_reacoes, self.tab_barras, self.tab_nos):
            t.verticalHeader().setVisible(False)
            t.verticalHeader().setDefaultSectionSize(32)
            t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            t.horizontalHeader().setStretchLastSection(True)
        self.lista_avisos = QListWidget()
        self.tab_cmp_reacoes = QTableWidget(0, 7)
        self.tab_cmp_reacoes.setHorizontalHeaderLabels(COLUNAS_CMP)
        self.tab_cmp_as = QTableWidget(0, 4)
        self.tab_cmp_as.setHorizontalHeaderLabels(["Método", "As em x (cm²)", "As em y (cm²)", "Observações"])
        for t in (self.tab_cmp_reacoes, self.tab_cmp_as):
            t.verticalHeader().setVisible(False)
            t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            t.horizontalHeader().setStretchLastSection(True)
        self.notas_cmp = QLabel()
        self.notas_cmp.setWordWrap(True)
        self.notas_cmp.setObjectName("textoSecundario")
        self.notas_cmp.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.aba_cmp = QWidget()
        cl = QHBoxLayout(self.aba_cmp)
        cl.setContentsMargins(4, 4, 4, 4)
        esq, dir_ = QVBoxLayout(), QVBoxLayout()
        esq.addWidget(QLabel("<b>Reações por estaca nesta combinação, com o peso próprio se houver "
                             f"({un.unidade_de_apresentacao('forca')})</b>"))
        esq.addWidget(self.tab_cmp_reacoes, 1)
        dir_.addWidget(QLabel("<b>Armadura inferior principal, só com as cargas dos pilares (cm²)</b>"))
        dir_.addWidget(self.tab_cmp_as, 1)
        # Q.5h3: o CSFM 2D leva alguns segundos (busca em As): só calcula quando pedido
        self.botao_csfm = QPushButton("Calcular CSFM 2D")
        self.botao_csfm.setObjectName("botaoCsfm2d")
        self.botao_csfm.setToolTip("Campos de tensão compatíveis (Kaufmann et al. 2020) na seção pelo eixo das 2 "
                                   "estacas: a As que leva a carga de cálculo e o λu com a As do B1 e do B3")
        self.botao_csfm.clicked.connect(self._calcular_csfm)
        self.botao_csfm.setEnabled(False)
        self._contexto_csfm = None
        # Q.5h5: o CSFM 3D do bloco inteiro leva minutos: só quando pedido, fora da linha da interface, com andamento
        self.botao_csfm_3d = QPushButton("Calcular CSFM 3D")
        self.botao_csfm_3d.setObjectName("botaoCsfm3d")
        self.botao_csfm_3d.setToolTip("Campos de tensão compatíveis em 3D (Kaufmann et al. 2020; hipótese da D-711) "
                                      "no bloco inteiro, todos os pilares com as cargas da combinação: a As que leva "
                                      "a carga de cálculo e o λu com a As do B1 e do B3. Leva alguns minutos.")
        self.botao_csfm_3d.clicked.connect(self._calcular_csfm_3d)
        self.botao_csfm_3d.setEnabled(False)
        botoes_csfm = QHBoxLayout()
        botoes_csfm.addWidget(self.botao_csfm)
        botoes_csfm.addWidget(self.botao_csfm_3d)
        botoes_csfm.addStretch(1)
        dir_.addLayout(botoes_csfm)
        dir_.addWidget(self.notas_cmp)
        cl.addLayout(esq, 3)
        cl.addLayout(dir_, 2)
        self.abas.addTab(self.tab_reacoes, "Reações")
        # Q.8b7: «Por quê?» da barra escolhida (na tabela, por duplo clique ou por clique no 3D)
        self.botao_por_que = QPushButton("Por quê?")
        self.botao_por_que.setObjectName("botaoPorQueBarra")
        self.botao_por_que.setToolTip("Explica a linha escolhida na aba à vista: a barra (tabela Bielas e tirantes ou "
                                      "clique na barra no 3D), o nó (Nós e ancoragem: classe, limite, tensão) ou a "
                                      "reação da estaca (Reações: método, parcelas e equilíbrio)")
        self.botao_por_que.setEnabled(False)
        self.botao_por_que.clicked.connect(self.por_que)
        self.tab_barras.itemDoubleClicked.connect(self._duplo_clique_barra)
        # Q.8b10: o mesmo botão explica o nó (aba Nós e ancoragem) e a reação (aba Reações) da linha escolhida
        for t in (self.tab_reacoes, self.tab_nos):
            t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            t.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            t.itemSelectionChanged.connect(self._atualizar_por_que)
            t.itemDoubleClicked.connect(self._duplo_clique_barra)
        self.abas.currentChanged.connect(self._atualizar_por_que)
        self.abas.addTab(self.tab_barras, "Bielas e tirantes")
        self.abas.setCornerWidget(self.botao_por_que, Qt.Corner.TopRightCorner)   # sempre à vista, sobre as abas
        self.abas.addTab(self.tab_nos, "Nós e ancoragem")
        self.abas.addTab(self.aba_cmp, "Comparação de métodos")
        self.aba_edicao = self._montar_aba_edicao()
        self.abas.addTab(self.aba_edicao, "Edição da treliça")
        self.abas.addTab(self.lista_avisos, "Avisos")
        baixo = QWidget()
        cb = QVBoxLayout(baixo)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.setSpacing(4)
        cb.addWidget(self.faixa_estado)
        cb.addWidget(self.abas, 1)

        centro = QSplitter(Qt.Orientation.Vertical)
        centro.addWidget(topo)
        centro.addWidget(baixo)
        centro.setSizes([540, 300])
        centro.setHandleWidth(8)
        topo.setHandleWidth(8)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(8)
        coluna.addWidget(self.faixa_tqs)
        coluna.addWidget(barra)
        coluna.addWidget(centro, 1)

        self.vista3d.barraClicada.connect(self.escolher_barra)
        self.dialogo_por_que = None
        self.combinacao.currentIndexChanged.connect(self.atualizar)
        self.metodo.currentIndexChanged.connect(self._metodo_mudou)
        self.solucao.currentIndexChanged.connect(self.atualizar)
        self._metodo_mudou()

    def _reacoes_2d_mudou(self, _indice: int) -> None:
        self.planta.mostrar_envoltoria(bool(self.reacoes_2d.currentData()))

    def _vista2d_mudou(self, _indice: int) -> None:
        self.planta.mudar_vista(self.vista2d.currentData())

    def abrir_solido(self) -> None:
        """Q.7: janela do bloco flexível (sólido 3D) com a combinação escolhida."""
        from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
        c = self.combinacoes[self.combinacao.currentIndex()]
        self.janela_solido = JanelaBlocoFlexivel(self.bloco, c.carregamento)
        self.janela_solido.setWindowTitle(f"Bloco {self.bloco.id} — sólido 3D — {c.nome}")
        self.janela_solido.resize(1400, 900)
        self.janela_solido.show()
        self.janela_solido.calcular()

    # ------------------------------------------------------------------ cálculo (só chama o domínio)
    def criterios_atuais(self) -> ParametrosBlocos:
        """Critérios do bloco com o método de reações escolhido no seletor."""
        metodo, sem_tracao = METODOS[self.metodo.currentIndex()][1]
        return replace(self.criterios, metodo_reacoes=metodo, estacas_sem_tracao=sem_tracao)

    def _metodo_mudou(self) -> None:
        crit = self.criterios_atuais()
        try:
            self.envoltoria = ev.calcular(self.bloco, self.combinacoes, metodo=crit.reacoes(), criterios=crit)
        except (ForaDoDominio, ValueError, RuntimeError) as erro:    # a tela não cai nem mostra outro método
            self.envoltoria = None
            self.lista_avisos.clear()
            self.lista_avisos.addItem(nas_unidades_da_tela(f"Reações: {erro}"))
            self.abas.setCurrentWidget(self.lista_avisos)
            self.vista3d.mostrar(None)
            self.planta.mostrar(None)
            self.tab_reacoes.setRowCount(0)
            self.tab_barras.setRowCount(0)
            self.tab_nos.setRowCount(0)
            self.abas.setTabText(self.abas.indexOf(self.lista_avisos), "Avisos (1)")
            self.faixa_estado.definir(FALHA, f"Reações não calculadas com este método: {erro}")
            self.tab_cmp_reacoes.setRowCount(0)
            self.tab_cmp_as.setRowCount(0)
            self.notas_cmp.setText("")
            self.botao_csfm.setEnabled(False)
            self.botao_csfm_3d.setEnabled(False)
            self._contexto_csfm = None
            self.resultado = self.destaque = None        # o «Por quê?» não explica a barra do método anterior
            self._atualizar_por_que()
            return
        self.atualizar()

    # ------------------------------------------------------------------ Q.8b4: edição da treliça
    def _montar_aba_edicao(self) -> QWidget:
        aba = QWidget()
        lay = QVBoxLayout(aba)
        lay.setContentsMargins(4, 4, 4, 4)
        nota = QLabel("Ligue, desligue ou acrescente barras da treliça. A edição fica guardada no bloco e vale em todas "
                      "as combinações; o extremo pode ser uma estaca, um pilar (todos os nós dele no topo) ou um nó. "
                      "Escolher uma barra na aba Bielas e tirantes preenche os extremos.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        lay.addWidget(nota)
        linha = QHBoxLayout()
        self.ed_acao = QComboBox()
        self.ed_acao.setObjectName("edicaoAcao")
        for a in et.ACOES:
            self.ed_acao.addItem(a.capitalize(), a)
        self.ed_tipo = QComboBox()
        self.ed_tipo.setObjectName("edicaoTipo")
        self.ed_tipo.addItem("qualquer tipo", "")
        for t in et.TIPOS:
            self.ed_tipo.addItem(vb.ROTULO_TIPO.get(t, t), t)
        self.ed_de, self.ed_para = QComboBox(), QComboBox()
        for nome, cb in (("edicaoDe", self.ed_de), ("edicaoPara", self.ed_para)):
            cb.setObjectName(nome)
            cb.setEditable(True)
            cb.setMinimumContentsLength(8)
        self.ed_aplicar = QPushButton("Aplicar")
        self.ed_aplicar.setObjectName("edicaoAplicar")
        self.ed_aplicar.setToolTip("Acrescenta a operação no fim da lista e recalcula a treliça")
        self.ed_aplicar.clicked.connect(self.aplicar_edicao)
        for rot, w in (("Ação:", self.ed_acao), ("Tipo:", self.ed_tipo), ("De:", self.ed_de),
                       ("Para:", self.ed_para)):
            linha.addWidget(QLabel(rot))
            linha.addWidget(w, 1 if w in (self.ed_de, self.ed_para) else 0)
        linha.addWidget(self.ed_aplicar)
        lay.addLayout(linha)
        self.ed_lista = QListWidget()
        self.ed_lista.setObjectName("edicaoLista")
        lay.addWidget(self.ed_lista, 1)
        botoes = QHBoxLayout()
        self.ed_desligar = QPushButton("Desligar a barra escolhida")
        self.ed_desligar.setObjectName("edicaoDesligarEscolhida")
        self.ed_desligar.setToolTip("Desliga a barra escolhida na aba Bielas e tirantes (só desse tipo)")
        self.ed_desligar.clicked.connect(self.desligar_escolhida)
        self.ed_remover = QPushButton("Remover a edição")
        self.ed_remover.setObjectName("edicaoRemover")
        self.ed_remover.clicked.connect(self.remover_edicao)
        self.ed_limpar = QPushButton("Voltar à treliça automática")
        self.ed_limpar.setObjectName("edicaoLimpar")
        self.ed_limpar.clicked.connect(self.limpar_edicao)
        for b in (self.ed_desligar, self.ed_remover, self.ed_limpar):
            botoes.addWidget(b)
        botoes.addStretch(1)
        lay.addLayout(botoes)
        self.ed_erro = QLabel()
        self.ed_erro.setObjectName("textoErro")
        self.ed_erro.setWordWrap(True)
        lay.addWidget(self.ed_erro)
        self._preencher_edicao()
        return aba

    def _refs_disponiveis(self) -> list[str]:
        """Pilares, estacas e os nós da treliça desta combinação, nessa ordem, sem repetir."""
        refs = [p.id for p in self.bloco.pilares] + [e.id for e in self.bloco.estacas]
        if self.resultado is not None:
            refs += [n.id for n in self.resultado.modelo.nos]
        return list(dict.fromkeys(refs))

    def _preencher_edicao(self) -> None:
        refs = self._refs_disponiveis()
        for cb in (self.ed_de, self.ed_para):
            texto = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItems(refs)
            cb.setCurrentText(texto)
            cb.blockSignals(False)
        self.ed_lista.clear()
        for k, e in enumerate(self.bloco.edicao_trelica):
            self.ed_lista.addItem(f"{k + 1}. {e.descricao()}")
        n = len(self.bloco.edicao_trelica)
        self.ed_remover.setEnabled(n > 0)
        self.ed_limpar.setEnabled(n > 0)
        self.ed_desligar.setEnabled(self._barra_destacada() is not None)
        self.abas.setTabText(self.abas.indexOf(self.aba_edicao) if hasattr(self, "aba_edicao") else -1,
                             f"Edição da treliça ({n})" if n else "Edição da treliça")

    def _barra_destacada(self):
        """(de, para, tipo) dos nós da barra escolhida na tabela, ou None."""
        if self.destaque is None or self.resultado is None:
            return None
        m = self.resultado.modelo
        for r in self.resultado.barras:
            nome = f"{vb.ROTULO_TIPO.get(r.barra.tipo, r.barra.tipo)} {m.nos[r.barra.i].id}–{m.nos[r.barra.j].id}"
            if nome == self.destaque:
                return m.nos[r.barra.i].id, m.nos[r.barra.j].id, r.barra.tipo
        return None

    def _editar(self, pedido: str, dado, nova: tuple) -> bool:
        """Guarda (no modelo, se houver quem guarde) e recalcula; recusa fica na linha de erro, sem mudar nada."""
        self.ed_erro.setText("")
        if self.persistir_edicao is not None:
            try:
                guardada = self.persistir_edicao(pedido, dado)
            except ValueError as erro:
                self.ed_erro.setText(f"⚠ {erro}")
                return False
            if guardada is None:
                self.ed_erro.setText("⚠ A edição não foi aceita pelo modelo (veja a barra de estado).")
                return False
            nova = tuple(guardada)
        self.bloco = replace(self.bloco, edicao_trelica=nova)
        self.atualizar()
        self._preencher_edicao()
        return True

    def aplicar_edicao(self) -> bool:
        try:
            e = et.EdicaoBarra(self.ed_acao.currentData(), self.ed_de.currentText().strip(),
                               self.ed_para.currentText().strip(), self.ed_tipo.currentData())
        except ValueError as erro:
            self.ed_erro.setText(f"⚠ {erro}")
            return False
        refs = set(self._refs_disponiveis())
        donos = [p.id for p in self.bloco.pilares] + [x.id for x in self.bloco.estacas]
        fora = [r for r in (e.de, e.para) if r not in refs and not any(
            (r[2:] if r[:2] in ("S.", "A.") else r).startswith(d + ".") for d in donos)]
        if fora:
            self.ed_erro.setText(f"⚠ {', '.join(fora)} não é estaca, pilar nem nó da treliça deste bloco")
            return False
        return self._editar("acrescentar", e, tuple(self.bloco.edicao_trelica) + (e,))

    def desligar_escolhida(self) -> bool:
        b = self._barra_destacada()
        if b is None:
            self.ed_erro.setText("⚠ Escolha uma barra na aba Bielas e tirantes.")
            return False
        e = et.EdicaoBarra("desligar", *b)
        return self._editar("acrescentar", e, tuple(self.bloco.edicao_trelica) + (e,))

    def remover_edicao(self) -> bool:
        k = self.ed_lista.currentRow()
        if k < 0:
            k = len(self.bloco.edicao_trelica) - 1           # sem escolha: a última
        if k < 0:
            return False
        lista = list(self.bloco.edicao_trelica)
        lista.pop(k)
        return self._editar("remover", k, tuple(lista))

    def limpar_edicao(self) -> bool:
        if not self.bloco.edicao_trelica:
            return False
        return self._editar("limpar", None, ())

    def combinacao_atual(self) -> cg.Combinacao:
        return self.combinacoes[self.combinacao.currentIndex()]

    def atualizar(self) -> None:
        if self.envoltoria is None:
            return
        c = self.combinacao_atual()
        self.explicacao.setText(cg.explicar(c))
        self.explicacao.setToolTip(cg.explicar(c))      # a barra pode cortar o texto em telas estreitas
        crit = self.criterios_atuais()
        metodo = crit.reacoes()
        avisos = []
        reac = self.envoltoria.por_combinacao[c.nome]
        so_pilares = replace(c.carregamento, com_peso_proprio=False)
        self.resultado = None
        self.verificacao = None
        self.complementares = None
        self.reacoes_bt = None
        try:
            r_bt = self.reacoes_bt = metodo(self.bloco, so_pilares)
            self.resultado = bt.resolver(bt.montar(self.bloco, so_pilares, r_bt, **crit.trelica(self.bloco)),
                                         self.bloco, self.solucao.currentData())
            avisos += list(self.resultado.avisos)
            try:
                self.verificacao = vn.verificar(self.resultado, self.bloco, **crit.ancoragem())
                avisos += list(self.verificacao.avisos)
            except (ValueError, ForaDoDominio) as erro:          # a tela não cai: o motivo vai aos avisos
                avisos.append(f"Nós e ancoragem: {erro}")
            try:
                self.complementares = cp.calcular(self.resultado, self.bloco, carga=so_pilares, **crit.complementares())
                avisos += list(self.complementares.avisos)
            except (ValueError, ForaDoDominio) as erro:
                avisos.append(f"Armaduras complementares: {erro}")
        except (ForaDoDominio, ValueError, RuntimeError) as erro:
            avisos.append(f"Bielas e tirantes: {erro}")
        avisos += [a for a in self.envoltoria.avisos if a.startswith(c.nome + ":")]
        if c.finalidade != cg.ELU:
            avisos.insert(0, "Bielas e tirantes dimensionam com as combinações ELU; esta é de serviço.")
        cena = vb.montar(self.bloco, c.carregamento, self.resultado, reac, c.nome)
        self.vista3d.cena = cena
        # Q.8b5: classe e taxa de cada nó, da verificação dos nós (22.3.2), na esfera do nó no 3D
        self.vista3d.classes_nos = ({n.id: (n.classe, n.taxa) for n in self.verificacao.nos}
                                    if self.verificacao is not None else {})
        self.planta.sufixo_reacao = " (c/ PP)" if c.carregamento.com_peso_proprio else ""
        self.planta.mostrar(cena, {r.id: r.normal for r in reac.estacas},
                            {e.id: (e.taxa, e.comb_critica) for e in self.envoltoria.estacas})
        self.planta.envoltoria = {e.id: (e.r_max, e.comb_max, e.r_min, e.comb_min) for e in self.envoltoria.estacas}
        self._preencher_reacoes(reac)
        self._preencher_barras()
        self._camadas_mudaram()                 # redesenha o 3D com as camadas e a barra escolhida
        self._preencher_nos()
        self._preencher_comparacao(c, crit, so_pilares)
        self.lista_avisos.clear()
        self.lista_avisos.addItems([nas_unidades_da_tela(a) for a in avisos] or ["Sem avisos."])
        self.abas.setTabText(self.abas.indexOf(self.lista_avisos), f"Avisos ({len(avisos)})")
        self._preencher_edicao()
        self._mostrar_estado()

    # ------------------------------------------------------------------ contexto de apresentação (P.12d1)
    def escolher_combinacao(self, nome: str) -> None:
        """Mostra a combinação `nome` nas vistas."""
        k = self.combinacao.findData(nome)
        if k >= 0:
            self.combinacao.setCurrentIndex(k)

    def contexto(self) -> dict:
        """Escolhas de apresentação (combinação, métodos, camadas, aba, barra) para levar ao visualizador recalculado."""
        return {"combinacao": self.combinacao.currentData(), "metodo": self.metodo.currentIndex(),
                "solucao": self.solucao.currentIndex(), "aba": self.abas.currentIndex(),
                "camadas": {k: cb.isChecked() for k, cb in self.camadas.items()},
                "transparente": self.transparente.isChecked(), "rotulos": self.rotulos_todos.currentIndex(),
                "destaque": self.destaque, "vista2d": self.vista2d.currentData(),
                "reacoes2d": self.reacoes_2d.currentIndex()}

    def aplicar_contexto(self, ctx: dict) -> None:
        """Repõe as escolhas de `contexto()`; o que não existe mais (combinação, barra) fica no padrão."""
        for k, marcada in ctx.get("camadas", {}).items():
            if k in self.camadas:
                self.camadas[k].setChecked(marcada)
        self.transparente.setChecked(ctx.get("transparente", True))
        self.rotulos_todos.setCurrentIndex(ctx.get("rotulos", 0))
        self.solucao.setCurrentIndex(ctx.get("solucao", self.solucao.currentIndex()))
        self.metodo.setCurrentIndex(ctx.get("metodo", self.metodo.currentIndex()))
        k = self.combinacao.findData(ctx.get("combinacao"))
        if k >= 0:
            self.combinacao.setCurrentIndex(k)
        self.destaque = ctx.get("destaque")
        self._preencher_barras()
        self._camadas_mudaram()
        self.abas.setCurrentIndex(ctx.get("aba", 0))
        self.vista2d.setCurrentIndex(max(0, self.vista2d.findData(ctx.get("vista2d", "planta"))))
        self.reacoes_2d.setCurrentIndex(ctx.get("reacoes2d", 0))

    # ------------------------------------------------------------------ estado do resultado (P.12d1)
    def estado(self) -> str:
        return self.faixa_estado.estado

    def marcar_desatualizado(self, texto: str = TEXTO_DESATUALIZADO) -> None:
        """As entradas de quem abriu o visualizador mudaram: o que está na tela passa a ser o resultado anterior."""
        self._desatualizado = texto
        if self.envoltoria is not None:
            self.faixa_estado.definir(DESATUALIZADO, texto)

    def marcar_falha(self, texto: str) -> None:
        """As entradas novas não puderam ser calculadas: o que está na tela é o resultado anterior, e diz por quê."""
        self._desatualizado = texto
        self.faixa_estado.definir(FALHA, f"{texto} Os valores mostrados são do resultado anterior.")

    def _mostrar_estado(self) -> None:
        if self._desatualizado:
            self.faixa_estado.definir(DESATUALIZADO, self._desatualizado)
        else:
            self.faixa_estado.definir(ATUALIZADO, TEXTO_ATUALIZADO)

    def _barra_escolhida(self) -> None:
        """Linha da tabela Bielas e tirantes → destaque da mesma barra no 3D e na planta (BarraCena.nome)."""
        linhas = self.tab_barras.selectionModel().selectedRows() if self.tab_barras.selectionModel() else []
        self.destaque = None
        if linhas:
            k = linhas[0].row()
            tipo, nome = self.tab_barras.item(k, 0), self.tab_barras.item(k, 1)
            if tipo is not None and nome is not None:
                self.destaque = f"{tipo.text()} {nome.text()}"
        b = self._barra_destacada()
        if b is not None:                          # Q.8b4: os extremos da barra escolhida vão para a edição
            self.ed_de.setCurrentText(b[0])
            self.ed_para.setCurrentText(b[1])
            self.ed_tipo.setCurrentIndex(max(0, self.ed_tipo.findData(b[2])))
        self.ed_desligar.setEnabled(b is not None)
        self._atualizar_por_que()
        self._camadas_mudaram()

    def escolher_barra(self, nome: str) -> bool:
        """Q.8b7: escolhe na tabela a barra clicada no 3D (BarraCena.nome = «Tipo nós»); a tabela fica à vista."""
        t = self.tab_barras
        for k in range(t.rowCount()):
            tipo, nos_ = t.item(k, 0), t.item(k, 1)
            if tipo is not None and nos_ is not None and f"{tipo.text()} {nos_.text()}" == nome:
                self.abas.setCurrentWidget(self.tab_barras)
                t.selectRow(k)
                t.scrollToItem(tipo)
                return True
        return False

    def _linha_escolhida(self, t) -> int | None:
        linhas = t.selectionModel().selectedRows() if t.selectionModel() else []
        if linhas:
            return linhas[0].row()
        return t.currentRow() if t.currentRow() >= 0 and t.selectedItems() else None

    def alvo_por_que(self) -> tuple[str, str] | None:
        """Q.8b10: o que o «Por quê?» explica, pela aba à vista: ("reacao", estaca), ("no", id) ou ("barra", nome)."""
        aba = self.abas.currentWidget()
        if aba is self.tab_reacoes:
            k = self._linha_escolhida(self.tab_reacoes)
            if k is not None and self.tab_reacoes.item(k, 0) is not None:
                return "reacao", self.tab_reacoes.item(k, 0).text()
        elif aba is self.tab_nos:
            k = self._linha_escolhida(self.tab_nos)
            item = self.tab_nos.item(k, 0) if k is not None else None
            if item is not None and item.text().startswith("Nó "):
                return "no", item.text()[3:]
        if self.destaque is not None:
            return "barra", self.destaque
        return None

    def _atualizar_por_que(self, *_args) -> None:
        self.botao_por_que.setEnabled(self.alvo_por_que() is not None)

    def arvore_por_que(self):
        """Árvore do «Por quê?» do que está escolhido (barra, nó ou reação); None sem escolha ou sem resultado."""
        alvo = self.alvo_por_que()
        if alvo is None or self.resultado is None:
            return None
        from estructo.fundacoes.blocos import por_que as pq
        tipo, chave = alvo
        comb = self.explicacao.text()
        if tipo == "reacao":
            reac = self.envoltoria.por_combinacao[self.combinacao_atual().nome]
            return pq.explicar_reacao(reac, self.bloco, chave, combinacao=comb)
        if tipo == "no":
            return pq.explicar_no(self.resultado, self.bloco, chave, self.verificacao, combinacao=comb)
        return pq.explicar(self.resultado, self.bloco, chave, combinacao=comb,
                           metodo_reacoes=self.metodo.currentText(), verif=self.verificacao)

    def _duplo_clique_barra(self, _item) -> None:
        self.por_que()

    def por_que(self) -> None:
        arvore = self.arvore_por_que()
        if arvore is None:
            return
        from estructo_ui.blocos.por_que_dialogo import DialogoPorQue
        self.dialogo_por_que = DialogoPorQue(arvore, self)
        self.dialogo_por_que.show()

    def _camadas_mudaram(self) -> None:
        ligadas = {k for k, cb in self.camadas.items() if cb.isChecked()}
        n = len(ligadas) + self.transparente.isChecked()
        total = len(self.camadas) + 1
        self.botao_camadas.setText("Todas" if n == total else ("Nenhuma" if n == 0 else f"{n} de {total}"))
        self.vista3d.camadas = ligadas
        self.vista3d.transparencia = 0.82 if self.transparente.isChecked() else 0.0
        self.planta.camadas = ligadas
        todos = bool(self.rotulos_todos.currentData()) or self.destaque is None
        for vista in (self.vista3d, self.planta):
            vista.destaque = self.destaque
            vista.rotulos_so_destaque = not todos
        self.vista3d.redesenhar()
        self.planta.update()

    def _preencher_reacoes(self, reac) -> None:
        t = self.tab_reacoes
        t.setRowCount(len(self.bloco.estacas))
        for k, est in enumerate(self.bloco.estacas):
            env = self.envoltoria.estaca(est.id)
            geo = "-" if env.taxa is None else f"{_fmt(env.taxa, 3)} em {env.comb_critica} — {env.situacao}"
            valores = [est.id, _forca(reac.reacao(est.id).normal), _forca(env.r_max), env.comb_max, _forca(env.r_min),
                       env.comb_min, geo]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if j in (1, 2, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(k, j, item)

    def _preencher_nos(self) -> None:
        t = self.tab_nos
        linhas = _linhas_nos(self.verificacao) if self.verificacao is not None else []
        t.setRowCount(len(linhas))
        for k, linha in enumerate(linhas):
            for j, v in enumerate(linha):
                item = QTableWidgetItem(v)
                if j in (2, 3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(k, j, item)

    def _preencher_comparacao(self, c: cg.Combinacao, crit: ParametrosBlocos, so_pilares) -> None:
        """Reações com o peso próprio da combinação (como a aba de reações); armaduras na base da treliça: só as cargas
        dos pilares e as reações do método escolhido, nos dois métodos (o B2 compara só o modelo de flexão)."""
        sem_tracao = frozenset(e.id for e in self.bloco.estacas) if crit.estacas_sem_tracao else frozenset()
        self.quadro = cmp.quadro(self.bloco, c.carregamento, sem_tracao)
        self.armaduras = cmp.armadura_inferior(self.bloco, so_pilares, self.resultado, reacoes=self.reacoes_bt,
                                               d_linha=crit.d_linha(self.bloco))
        try:                                                 # Q.5j1: B1 (Blévot) com a seção do pilar do critério
            b1 = cmp.armadura_blevot(self.bloco, so_pilares, self.reacoes_bt, crit.d_linha(self.bloco),
                                     crit.secao_pilar_b1)
        except (cmp.rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            b1 = cmp.ArmaduraMetodo("B1 — Blévot (IBRACON)", None, None, str(erro))
        try:                                                 # Q.5j2: Fusco A e B (2 estacas, paridade com o TQS)
            fa, fb = cmp.armadura_fusco(self.bloco, so_pilares, self.reacoes_bt, crit.secao_pilar_b1,
                                        crit.taxa_pilar_fusco, d_linha=crit.d_linha(self.bloco))
        except (cmp.rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            fa, fb = (cmp.ArmaduraMetodo(n, None, None, str(erro)) for n in ("Fusco A", "Fusco B"))
        self.armaduras = (*self.armaduras, b1, fa, fb)
        self._contexto_csfm = (so_pilares, crit.d_linha(self.bloco))
        self.botao_csfm.setEnabled(len(self.bloco.estacas) == 2)
        self.botao_csfm_3d.setEnabled(len(self.bloco.estacas) >= 2
                                      and all(abs(e.inclinacao) < 1e-9 for e in self.bloco.estacas))
        linhas = linhas_quadro(self.quadro)
        t = self.tab_cmp_reacoes
        t.setRowCount(len(linhas))
        for k, linha in enumerate(linhas):
            for j, v in enumerate(linha):
                item = QTableWidgetItem(v)
                if j > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(k, j, item)
        self._preencher_tabela_armaduras()
        notas = [f"{nome}: {m}" for nome, m in self.quadro.motivos.items()] + list(self.quadro.avisos)
        if self.reacoes_bt is None:
            notas.insert(0, "As reações do método escolhido falharam: o B2 usa o R2 interno do CEB-70 (base diferente).")
        if c.finalidade != cg.ELU:
            notas.insert(0, "Combinação de serviço: as armaduras dimensionam com as combinações ELU.")
        notas.append(f"Método das reações escolhido: {METODOS[self.metodo.currentIndex()][0]}. O quadro só compara: "
                     "a reação e a armadura de projeto continuam as do critério.")
        self.notas_cmp.setText("\n".join(notas))

    def _preencher_tabela_armaduras(self) -> None:
        t = self.tab_cmp_as
        t.setRowCount(len(self.armaduras))
        for k, a in enumerate(self.armaduras):
            obs = a.motivo or "; ".join(a.notas)
            valores = (a.metodo, "—" if a.as_x is None else _fmt(a.as_x, 2), "—" if a.as_y is None else _fmt(a.as_y, 2),
                       obs)
            for j, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if j in (1, 2):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == 3:
                    item.setToolTip(obs)
                t.setItem(k, j, item)

    def _calcular_csfm(self) -> None:
        """Q.5h3: acrescenta (ou troca) a linha do CSFM 2D no quadro de armaduras."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        if self._contexto_csfm is None:
            return
        so_pilares, dl = self._contexto_csfm
        refs = tuple(a for a in self.armaduras if a.metodo.startswith(("B1", "B3")))
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            linha = cmp.armadura_csfm(self.bloco, so_pilares, self.reacoes_bt, dl, referencias=refs)
        except (cmp.rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            linha = cmp.ArmaduraMetodo(cmp.NOME_CSFM, None, None, str(erro))
        finally:
            QApplication.restoreOverrideCursor()
        self.armaduras = tuple(a for a in self.armaduras if a.metodo != cmp.NOME_CSFM) + (linha,)
        self._preencher_tabela_armaduras()

    def _calcular_csfm_3d(self) -> None:
        """Q.5h5: acrescenta (ou troca) a linha do CSFM 3D no quadro de armaduras; o cálculo roda em outra linha, com a
        janela de andamento mostrando cada carga última."""
        from estructo_ui.janelas.em_segundo_plano import executar
        if self._contexto_csfm is None:
            return
        so_pilares, dl = self._contexto_csfm
        refs = tuple(a for a in self.armaduras if a.metodo.startswith(("B1", "B3")))
        bloco = self.bloco
        try:
            linha = executar(lambda aviso: cmp.armadura_csfm_3d(bloco, so_pilares, dl, referencias=refs, aviso=aviso),
                             "CSFM 3D: montando o modelo…", self, "CSFM 3D do bloco", com_aviso=True)
        except (cmp.rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            linha = cmp.ArmaduraMetodo(cmp.NOME_CSFM_3D, None, None, str(erro))
        self.armaduras = tuple(a for a in self.armaduras if a.metodo != cmp.NOME_CSFM_3D) + (linha,)
        self._preencher_tabela_armaduras()

    def _preencher_barras(self) -> None:
        t = self.tab_barras
        linhas = vb.resumo_barras(self.resultado) if self.resultado is not None else []
        t.blockSignals(True)
        t.clearSelection()
        t.setRowCount(len(linhas))
        for k, (tipo, nome, f, As) in enumerate(linhas):
            for j, v in enumerate((tipo, nome, _forca(f), _fmt(As, 2) if As > 0 else "-")):
                item = QTableWidgetItem(v)
                if j >= 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(k, j, item)
        # a mesma barra continua escolhida ao trocar a combinação ou o método, se ainda existir
        nomes = [f"{tipo} {nome}" for tipo, nome, _, _ in linhas]
        if self.destaque in nomes:
            t.selectRow(nomes.index(self.destaque))
        else:
            self.destaque = None
        t.blockSignals(False)
        self._atualizar_por_que()


COLUNAS_CMP = ["Estaca", "R1 Nokkentved", "R2 rígido", "R3 grelha (h/8)", "R3 extrapolada", "R4 placa (h/8)",
               "R4 extrapolada"]


def linhas_quadro(q: cmp.Quadro) -> list[tuple[str, ...]]:
    """Linhas da tabela de comparação das reações: uma por estaca, depois a convergência de malha e a diferença
    contra o R2 (só formatação do `comparacao.Quadro`)."""
    def col(nome, k):
        v = q.colunas.get(nome)
        return "—" if v is None else _forca(v[k])

    def ext(nome, k):
        c = q.convergencia.get(nome)
        return "—" if c is None else _forca(c.extrapolada[k])

    linhas = [(e, col("R1", k), col("R2", k), col("R3", k), ext("R3", k), col("R4", k), ext("R4", k))
              for k, e in enumerate(q.estacas)]

    def conv(nome):
        c = q.convergencia.get(nome)
        if c is None:
            return "—"
        return f"{_fmt(100 * c.variacao, 2)} % " + ("(convergiu)" if c.convergiu else "(não convergiu)")

    def dif(nome):
        return "—" if nome not in q.diferencas else f"{_fmt(100 * q.diferencas[nome], 1)} %"

    linhas.append(("Convergência h/4 → h/8", "", "", conv("R3"), "", conv("R4"), ""))
    linhas.append(("Diferença máx. contra o R2", "", "", dif("R3"), "", dif("R4"), ""))
    return linhas


def _situacao(atende: bool) -> str:
    return "OK" if atende else "NÃO ATENDE"


def _linhas_nos(v: vn.ResultadoNos) -> list[tuple[str, ...]]:
    linhas = []
    for n in v.nos:
        if n.sigma is None:
            continue
        linhas.append((f"Nó {n.id}", n.classe, f"σ = {_fmt(n.sigma / 1000, 2)} MPa", f"{_fmt(n.limite / 1000, 2)} MPa",
                       _fmt(n.taxa, 3), _situacao(n.atende)))
    for c in v.ancoragens:
        linhas.append((f"{c.barra} em {c.no}", f"φ {c.phi_mm:.0f}", f"ℓb,nec = {_fmt(c.lb_nec, 3)} m",
                       f"disp. {_fmt(c.lb_disp, 3)} m", _fmt(c.taxa, 3), _situacao(c.atende)))
    return linhas


def exemplo() -> VisualizadorBloco:
    """Bloco de 4 estacas com G, Q e vento em duas direções (dados de exemplo, não de projeto), para captura e uso à
    mão."""
    from estructo.fundacoes.blocos.contrato import Esforcos, Estaca, PilarNoBloco, retangulo
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4, adm_compressao=900.0, adm_tracao=150.0)
                for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    b = Bloco("B1", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.6, 0.4)),), embutimento=0.05)
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1100, My=30)}),
             cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=400, My=10)}),
             cg.CasoCarga("Vento 0°", cg.VENTO, {"P1": Esforcos(Vx=25, My=90)}, direcao=0),
             cg.CasoCarga("Vento 90°", cg.VENTO, {"P1": Esforcos(Vy=25, Mx=-90)}, direcao=90)]
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA))
    v = VisualizadorBloco(b, combs)
    k = next(i for i, c in enumerate(combs) if c.nome == "ELU5")     # vento 0° principal
    v.combinacao.setCurrentIndex(k)
    return v
