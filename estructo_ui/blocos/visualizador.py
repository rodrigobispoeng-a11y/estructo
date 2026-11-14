"""Q.8a: visualizador do bloco isolado (proposta, seção 7; ADR-0010, E). P.12d1: barra de contexto acima das vistas,
camadas num menu, faixa com o estado do resultado e a barra escolhida na tabela destacada no 3D e na planta.

Uma tela, sem cálculo próprio: escolhe a combinação, o método das reações (R1 Nokkentved ou R2 rígido de 6 GL, com ou
sem tração nas estacas) e a solução da treliça (elástica ou mínimo aço), e mostra o 3D, a planta, a tabela de reações com a envoltória e a
geotecnia (Q.4c), a tabela de barras com As (Q.5c/Q.5d) e os avisos do cálculo. Faixa permanente: resultado ainda não
comparado com o TQS (a paridade é o Q.5j e o gate G10B).

Q.2c2: os valores iniciais dos seletores e os parâmetros da treliça (β, d', tirantes, tg θ mínima), da ancoragem (φ do
tirante) e dos complementares (distribuição, pele) vêm dos critérios do bloco (`blocos.criterios.parametros`).
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHeaderView, QLabel, QListWidget, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import complementares as cp
from estructo.fundacoes.blocos import envoltoria as ev
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos import vista as vb
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.criterios import ParametrosBlocos, parametros
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo_ui.blocos.planta_bloco import PlantaBloco
from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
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
           ("rotulos", "Forças nas barras"), ("setas", "Cargas e reações (3D)"))
AVISO_TQS = "Resultado ainda não comparado com o TQS."
DETALHE_TQS = "A comparação com o TQS é o item Q.5j do roteiro e faz parte do gate G10B; até lá, nenhuma paridade."
# P.12d1: cabeçalhos curtos, com a explicação na dica
COLUNAS_REACOES = (("Estaca", "Identificação da estaca"),
                   ("R comb. (kN)", "Reação na combinação escolhida, com o peso próprio do bloco quando a combinação o "
                                    "inclui"),
                   ("Máx. (kN)", "Maior reação entre todas as combinações"),
                   ("Comb. máx.", "Combinação da maior reação"),
                   ("Mín. (kN)", "Menor reação entre todas as combinações"),
                   ("Comb. mín.", "Combinação da menor reação"),
                   ("Geotecnia (R/adm)", "Maior razão entre a reação característica e a capacidade admissível da "
                                         "estaca, com a combinação crítica e a situação"))
TEXTO_ATUALIZADO = "Resultado das entradas atuais. Combinação, método, camadas e abas não alteram as entradas."
TEXTO_DESATUALIZADO = ("As entradas mudaram depois deste cálculo: os valores mostrados são do resultado anterior. "
                       "Clique em Calcular.")


def _fmt(v: float, casas: int = 1) -> str:
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


class VisualizadorBloco(QWidget):
    def __init__(self, bloco: Bloco, combinacoes: list[cg.Combinacao], parent: QWidget | None = None,
                 criterios: ParametrosBlocos | None = None) -> None:
        super().__init__(parent)
        self.criterios = parametros(elemento=bloco.id) if criterios is None else criterios
        self.setWindowTitle(f"Bloco {bloco.id} — visualizador")
        self.bloco = bloco
        self.combinacoes = list(combinacoes)
        self.envoltoria: ev.ResultadoEnvoltoria | None = None
        self.resultado: bt.ResultadoBT | None = None
        self.destaque: str | None = None          # nome da barra escolhida na tabela (BarraCena.nome)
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
        hexa = lambda rgb: "#" + "".join(f"{int(round(c * 255)):02X}" for c in rgb)
        legenda = QLabel(f"<span style='color:{hexa(vb.COMPRESSAO)}'>■</span> compressão (bielas tracejadas na "
                         f"planta) &nbsp; <span style='color:{hexa(vb.TRACAO)}'>■</span> tração &nbsp; "
                         "espessura ∝ |F|")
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
        topo.addWidget(cartao(self.planta))
        topo.setSizes([640, 420])

        self.abas = QTabWidget()
        self.tab_reacoes = QTableWidget(0, 7)
        for j, (rot, dica) in enumerate(COLUNAS_REACOES):
            item = QTableWidgetItem(rot)
            item.setToolTip(dica)
            self.tab_reacoes.setHorizontalHeaderItem(j, item)
        self.tab_barras = QTableWidget(0, 4)
        self.tab_barras.setHorizontalHeaderLabels(["Tipo", "Barra (nós)", "Força (kN)", "As (cm²)"])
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
        self.abas.addTab(self.tab_reacoes, "Reações")
        self.abas.addTab(self.tab_barras, "Bielas e tirantes")
        self.abas.addTab(self.tab_nos, "Nós e ancoragem")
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

        self.combinacao.currentIndexChanged.connect(self.atualizar)
        self.metodo.currentIndexChanged.connect(self._metodo_mudou)
        self.solucao.currentIndexChanged.connect(self.atualizar)
        self._metodo_mudou()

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
            self.lista_avisos.addItem(f"Reações: {erro}")
            self.abas.setCurrentWidget(self.lista_avisos)
            self.vista3d.mostrar(None)
            self.planta.mostrar(None)
            self.tab_reacoes.setRowCount(0)
            self.tab_barras.setRowCount(0)
            self.tab_nos.setRowCount(0)
            self.abas.setTabText(self.abas.indexOf(self.lista_avisos), "Avisos (1)")
            self.faixa_estado.definir(FALHA, f"Reações não calculadas com este método: {erro}")
            return
        self.atualizar()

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
        try:
            r_bt = metodo(self.bloco, so_pilares)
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
        self.planta.sufixo_reacao = " (c/ PP)" if c.carregamento.com_peso_proprio else ""
        self.planta.mostrar(cena, {r.id: r.normal for r in reac.estacas})
        self._preencher_reacoes(reac)
        self._preencher_barras()
        self._camadas_mudaram()                 # redesenha o 3D com as camadas e a barra escolhida
        self._preencher_nos()
        self.lista_avisos.clear()
        self.lista_avisos.addItems(avisos or ["Sem avisos."])
        self.abas.setTabText(self.abas.indexOf(self.lista_avisos), f"Avisos ({len(avisos)})")
        self._mostrar_estado()

    # ------------------------------------------------------------------ contexto de apresentação (P.12d1)
    def contexto(self) -> dict:
        """Escolhas de apresentação (combinação, métodos, camadas, aba, barra) para levar ao visualizador recalculado."""
        return {"combinacao": self.combinacao.currentData(), "metodo": self.metodo.currentIndex(),
                "solucao": self.solucao.currentIndex(), "aba": self.abas.currentIndex(),
                "camadas": {k: cb.isChecked() for k, cb in self.camadas.items()},
                "transparente": self.transparente.isChecked(), "rotulos": self.rotulos_todos.currentIndex(),
                "destaque": self.destaque}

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
        self._camadas_mudaram()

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
            valores = [est.id, _fmt(reac.reacao(est.id).normal), _fmt(env.r_max), env.comb_max, _fmt(env.r_min),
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

    def _preencher_barras(self) -> None:
        t = self.tab_barras
        linhas = vb.resumo_barras(self.resultado) if self.resultado is not None else []
        t.blockSignals(True)
        t.clearSelection()
        t.setRowCount(len(linhas))
        for k, (tipo, nome, f, As) in enumerate(linhas):
            for j, v in enumerate((tipo, nome, _fmt(f), _fmt(As, 2) if As > 0 else "-")):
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
