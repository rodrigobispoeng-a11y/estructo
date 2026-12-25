"""MET.5: calculadora de perfil metálico (Calculadora › Aço › Perfil metálico, `calculadora.perfil_metalico`).

À esquerda o perfil, a barra, as ações e os critérios; à direita a seção e a barra com os diagramas, o aproveitamento de
cada verificação, a conta aberta, as reações e as propriedades. «Achar o mais leve» testa a família do catálogo. O
cálculo é do núcleo `aco.barra_carregada` (NBR 8800:2024); a tela só monta a entrada e converte unidades.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aco import barra_carregada as bc
from estructo.aco.materiais import ACOS
from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf
from estructo_ui import tema
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    CartaoIndicador,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_perfil_metalico import (
    ENVOLTORIA,
    PLANO_ALMA,
    PLANO_MESAS,
    CroquiBarra,
    CroquiPerfil,
    cor_do_aproveitamento,
)
from estructo_ui.janelas.esquema_3d import QuadroEsquema

AUTOMATICO = "automático"
ACO_DA_FAMILIA = {pf.U_LAMINADO: "ASTM A36", bc.DUPLA_CANTONEIRA: "ASTM A36",
                  pf.TUBO_RETANGULAR: "NBR 8261 C quadrado e retangular", pf.TUBO_CIRCULAR: "NBR 8261 C circular"}
ACAO_LINHAS = (("permanente", "Permanente G"), ("variavel", "Variável Q"), ("vento", "Vento V"))
APROVEITAMENTO = Qt.ItemDataRole.UserRole + 1


def _pct(v: float) -> str:
    return "> 999 %" if v > 9.99 else f"{100 * v:.0f} %"


class BarraAproveitamento(QStyledItemDelegate):
    """Célula com a barra colorida do aproveitamento e a porcentagem por cima (cor nunca sozinha)."""

    def paint(self, p: QPainter, opcao, indice) -> None:
        v = indice.data(APROVEITAMENTO)
        if v is None:
            super().paint(p, opcao, indice)
            return
        t = tema.tokens()
        r = QRectF(opcao.rect).adjusted(8, 8, -8, -8)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t["borda"]))
        p.drawRoundedRect(QRectF(r.left(), r.top(), r.width() - 58, r.height()), 3, 3)
        p.setBrush(QColor(t[cor_do_aproveitamento(v)]))
        p.drawRoundedRect(QRectF(r.left(), r.top(), max(min(v, 1.0) * (r.width() - 58), 3), r.height()), 3, 3)
        p.setPen(QColor(t["texto"]))
        p.drawText(QRectF(r.right() - 56, opcao.rect.top(), 56, opcao.rect.height()), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   indice.data())
        p.restore()


def _tabela(nome: str, colunas: tuple[str, ...], larga: int = 0) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(32)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(larga, QHeaderView.ResizeMode.Stretch)
    return t


def _preencher(t: QTableWidget, linhas) -> None:
    t.setRowCount(len(linhas))
    for i, linha in enumerate(linhas):
        for j, texto in enumerate(linha):
            t.setItem(i, j, QTableWidgetItem(texto))


class CalculadoraPerfilMetalico(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de perfil metálico")
        self.resize(1550, 980)
        aplicar_estilo(self, so_folha=True)
        self.resultado: bc.ResultadoBarra | None = None
        self.u_f, self.u_m, self.u_q = (un.unidade_de_apresentacao(g) for g in ("forca", "momento", "forca_por_comprimento"))
        d = bc.DadosBarra()

        entrada = self._montar_entrada(d)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(500)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(self._montar_resultados())
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([505, 1045])

        cabecalho = CabecalhoFerramenta("Calculadora de perfil metálico")
        self.leve_bt = QPushButton("Achar o mais leve")
        self.leve_bt.setObjectName("botaoMaisLeve")
        self.leve_bt.setMinimumHeight(40)
        self.leve_bt.setToolTip("Testa a família escolhida, do perfil mais leve ao mais pesado, e fica com o primeiro que atende")
        self.leve_bt.clicked.connect(lambda *_: self.achar_mais_leve())
        cabecalho.adicionar_acao(self.leve_bt)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de perfil metálico", nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · perfis laminados, soldados e tubos (NBR 8800:2024)",
                               f"m · mm · {self.u_f} · {self.u_m}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        self._ligar(entrada)
        self._entrada_mudou()
        if calcular_ao_abrir:
            self.calcular()

    # --- montagem ----------------------------------------------------------------------------------------------------
    def _montar_entrada(self, d: bc.DadosBarra) -> QWidget:
        self.nome = QLineEdit(d.nome)
        self.familia = QComboBox()
        self.familia.addItems(bc.FAMILIAS)
        self.perfil = QComboBox()
        self.perfil.setMaxVisibleItems(18)
        self._listar_perfis(d.perfil)
        self.aco = QComboBox()
        for a in ACOS:
            self.aco.addItem(f"{a.nome} (fy {a.fy:g})", a.nome)
        self.aco.setCurrentIndex(self.aco.findData(d.aco))
        self.busca = CampoSegmentado((("A família", False), ("I e H", True)), False)
        self.busca.setToolTip("Onde «Achar o mais leve» procura: na família escolhida ou em todos os I e H laminados e soldados")
        self.altura_max = campo_numero(0.0, 2000.0, 0.0, 0, "mm")
        self.altura_max.setSpecialValueText("sem limite")
        self.altura_max.setToolTip("Maior altura que «Achar o mais leve» pode escolher")

        self.afastamento = campo_numero(0.0, 50.0, d.afastamento * 1000, 1, "mm")
        self.afastamento.setToolTip("Espessura da chapa de ligação entre as duas cantoneiras")
        self.ligacoes = QSpinBox()
        self.ligacoes.setRange(-1, bc.LIGACOES_MAXIMAS)
        self.ligacoes.setValue(-1)
        self.ligacoes.setSpecialValueText(AUTOMATICO)
        self.ligacoes.setToolTip("Chapas que ligam as duas cantoneiras entre as pontas, igualmente espaçadas. Automático: o menor número que atende "
                                 "à norma")
        self.aperto_normal = QCheckBox("Ligações com parafusos sem protensão")
        self.aperto_normal.setToolTip("Aperto normal: a flambagem no plano das mesas perde mais rigidez do que com solda ou protensão")
        self.so_dupla = (self.afastamento, self.ligacoes, self.aperto_normal)

        self.esquema = QComboBox()
        self.esquema.addItems(bc.ESQUEMAS)
        self.vao = campo_numero(0.1, 60.0, d.vao, 2, "m")
        self.travamentos = QSpinBox()
        self.travamentos.setRange(0, 30)
        self.travamentos.setValue(d.travamentos)
        self.travamentos.setToolTip("Travamentos laterais intermediários, igualmente espaçados: vigas secundárias, linhas de corrente, "
                                    "contraventamentos")
        self.mesa_contida = QCheckBox("Laje ou telha segura a mesa de cima")
        self.mesa_contida.setToolTip("O momento que comprime a mesa de cima não sofre flambagem lateral; o contrário (sucção) continua com o "
                                     "comprimento entre travamentos")
        self.inclinacao = campo_numero(-90.0, 90.0, d.inclinacao, 1, "°")
        self.inclinacao.setToolTip("Entre a alma e a vertical: a terça de telhado inclinado, com a gravidade nos dois planos")

        self.acoes = QTableWidget(len(ACAO_LINHAS), 4)
        self.acoes.setObjectName("tabelaAcoes")
        self.acoes.setHorizontalHeaderLabels((f"q\n({self.u_q})", f"q lateral\n({self.u_q})", f"P\n({self.u_f})", f"N\n({self.u_f})"))
        self.acoes.setVerticalHeaderLabels([r for _, r in ACAO_LINHAS])
        self.acoes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.acoes.verticalHeader().setDefaultSectionSize(34)
        self.acoes.setFixedHeight(3 * 34 + 52)
        self.acoes.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.acoes.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._escrever_acoes(d)
        self.posicao_p = campo_numero(0.0, 60.0, d.posicao_p, 2, "m")
        self.posicao_p.setToolTip("Da carga concentrada, a partir do apoio esquerdo")
        nota = QLabel("Valores característicos. Para baixo e compressão são positivos; sucção de vento e tração, negativos.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")

        self.uso = QComboBox()
        for nome, lim in bc.USOS:
            self.uso.addItem(f"{nome} (L/{lim:.0f})", lim)
        self.servico = QComboBox()
        self.servico.addItems(bc.SERVICO)
        self.contraflecha = campo_numero(0.0, 500.0, 0.0, 0, "mm")
        self.ocupacao = QComboBox()
        for nome, psi in bc.PSI:
            self.ocupacao.addItem(nome, psi)
        self.gama_pp, self.gama_g, self.gama_q, self.gama_v = (campo_numero(1.0, 2.0, v, 2) for v in (d.gama_pp, d.gama_g, d.gama_q, d.gama_v))
        self.gama_pp.setToolTip("1,25: peso próprio de estrutura metálica (Tabela 1)")
        self.gama_g.setToolTip("1,50: elementos construtivos em geral; 1,40: industrializados com adições no local; 1,35: moldados no local "
                               "ou permanentes agrupadas (Tabela 1)")
        self.peso_proprio = QCheckBox("Somar o peso próprio do perfil")
        self.peso_proprio.setChecked(True)
        self.kx, self.ky = (campo_numero(0.0, 5.0, 0.0, 2) for _ in range(2))
        for w, eixo in ((self.kx, "no plano da alma"), (self.ky, "entre travamentos")):
            w.setSpecialValueText(AUTOMATICO)
            w.setToolTip(f"Coeficiente de flambagem {eixo}. Automático: 1,00 biapoiada, 0,80 engastada e apoiada, 0,65 biengastada e 2,10 balanço")
        self.area_liquida = campo_numero(10.0, 100.0, 100.0, 0, "%")
        self.area_liquida.setToolTip("Área líquida efetiva da ligação sobre a área bruta (Ct·An/Ag), para a ruptura na tração")

        self.secoes = {
            "Perfil": secao_formulario("Perfil", "I", (
                ("Nome da barra", self.nome), ("Família", self.familia), ("Perfil", self.perfil), ("Aço", self.aco),
                ("Afastamento entre elas", self.afastamento), ("Ligações intermediárias", self.ligacoes), (None, self.aperto_normal),
                ("Procurar o mais leve em", self.busca), ("Altura máxima", self.altura_max))),
            "Barra": secao_formulario("Barra", "↔", (
                ("Apoios", self.esquema), ("Vão ou comprimento", self.vao), ("Travamentos laterais", self.travamentos),
                (None, self.mesa_contida), ("Inclinação da seção", self.inclinacao))),
            "Ações": secao_formulario("Ações", "↧", (
                (None, self.acoes), ("Posição de P", self.posicao_p), (None, self.peso_proprio), (None, nota))),
            "Serviço": secao_formulario("Flecha", "⌣", (
                ("Limite", self.uso), ("Combinação", self.servico), ("Contraflecha", self.contraflecha))),
            "Critérios": secao_formulario("Critérios", "⚙", (
                ("Ação variável (ψ)", self.ocupacao), ("γ peso próprio", self.gama_pp), ("γ permanente", self.gama_g),
                ("γ variável", self.gama_q), ("γ vento", self.gama_v), ("Kx", self.kx), ("Ky", self.ky),
                ("Área líquida efetiva", self.area_liquida)), aberta=False)}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for s in self.secoes.values():
            col.addWidget(s)
        col.addWidget(self.erro)
        col.addStretch(1)
        return entrada

    def _montar_resultados(self) -> QWidget:
        self.estado = FaixaEstado()
        self.ind_uso = CartaoIndicador("Aproveitamento", "◔")
        self.ind_flecha = CartaoIndicador("Flecha", "⌣")
        self.ind_peso = CartaoIndicador("Peso", "⚖")
        indicadores = QHBoxLayout()
        indicadores.setSpacing(10)
        for c in (self.ind_uso, self.ind_flecha, self.ind_peso):
            indicadores.addWidget(c, 1)

        self.croqui = CroquiPerfil()
        self.quadro = QuadroEsquema(self.croqui, lambda: cenas.perfil_metalico(self.croqui), "Seção", abrir_3d=False)
        self.barra = CroquiBarra()
        self.plano = CampoSegmentado((("Plano da alma", PLANO_ALMA), ("Plano das mesas", PLANO_MESAS)), PLANO_ALMA)
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoDiagrama")
        self.combinacao.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.plano.escolhaAlterada.connect(lambda *_: self.barra.ver(plano=self.plano.valor()))
        self.combinacao.currentIndexChanged.connect(lambda *_: self.barra.ver(combinacao=self.combinacao.currentData() or ENVOLTORIA))
        topo = QHBoxLayout()
        topo.setSpacing(8)
        topo.addWidget(self.plano)
        topo.addWidget(self.combinacao)
        topo.addStretch(1)
        caixa_barra = QWidget()
        cb = QVBoxLayout(caixa_barra)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.addLayout(topo)
        cb.addWidget(self.barra, 1)
        figuras = QHBoxLayout()
        figuras.setSpacing(10)
        figuras.addWidget(cartao(self.quadro), 2)
        figuras.addWidget(cartao(caixa_barra), 3)

        self.verificacoes = _tabela("tabelaVerificacoesPerfil", ("Verificação", "Solicitante", "Resistente", "Aproveitamento", "Estado-limite",
                                                                 "Combinação"), 4)
        self.verificacoes.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.verificacoes.setColumnWidth(3, 190)
        self.verificacoes.setItemDelegateForColumn(3, BarraAproveitamento(self.verificacoes))
        self.verificacoes.setToolTip("Duplo clique numa linha abre a conta dela")
        self.verificacoes.cellDoubleClicked.connect(lambda i, _c: self.abrir_conta(i))
        self.conta = _tabela("tabelaContaPerfil", ("Verificação", "Grandeza", "Valor", "NBR 8800"))
        self.reacoes = _tabela("tabelaReacoesPerfil", ("Ação (característica)", "Apoio esquerdo", "Apoio direito", "Momento à esquerda",
                                                       "Momento à direita"))
        self.propriedades = _tabela("tabelaPropriedadesPerfil", ("Propriedade", "Valor", "Propriedade ", "Valor "))
        self.propriedades.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.abas = QTabWidget()
        for w, nome in ((self.verificacoes, "Verificações"), (self.conta, "Conta aberta"), (self.reacoes, "Reações"),
                        (self.propriedades, "Propriedades da seção")):
            self.abas.addTab(w, nome)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(62)

        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addLayout(indicadores)
        ld.addLayout(figuras, 4)
        ld.addWidget(self.abas, 4)
        ld.addWidget(self.avisos)
        return direita

    def _mostrar_campos_da_familia(self) -> None:
        form = self.secoes["Perfil"].layout_conteudo.itemAt(0).layout()
        for w in self.so_dupla:
            form.setRowVisible(w, self.familia.currentText() == bc.DUPLA_CANTONEIRA)

    def _ligar(self, entrada: QWidget) -> None:
        for w in (*entrada.findChildren(QDoubleSpinBox), self.travamentos, self.ligacoes):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.perfil, self.aco, self.esquema, self.uso, self.servico, self.ocupacao):
            w.currentIndexChanged.connect(self._entrada_mudou)
        for w in (self.mesa_contida, self.peso_proprio, self.aperto_normal):
            w.toggled.connect(self._entrada_mudou)
        self.familia.currentIndexChanged.connect(self._familia_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.acoes.itemChanged.connect(self._entrada_mudou)

    # --- entrada -----------------------------------------------------------------------------------------------------
    def _listar_perfis(self, escolhido: str = "") -> None:
        self.perfil.blockSignals(True)
        self.perfil.clear()
        self.perfil.addItems([p.nome for p in bc.perfis_da_familia(self.familia.currentText())])
        self.perfil.setCurrentIndex(max(self.perfil.findText(escolhido), 0))
        self.perfil.blockSignals(False)

    def _familia_mudou(self, *_args) -> None:
        self._listar_perfis()
        aco = ACO_DA_FAMILIA.get(self.familia.currentText(), "ASTM A572 Gr. 50")
        self.aco.setCurrentIndex(self.aco.findData(aco))
        self._entrada_mudou()

    def escolher_perfil(self, nome: str) -> None:
        familia = bc.perfil(nome).familia
        if familia != self.familia.currentText():
            self.familia.blockSignals(True)
            self.familia.setCurrentText(familia)
            self.familia.blockSignals(False)
        self._listar_perfis(nome)
        self._entrada_mudou()

    def _escrever_acoes(self, d: bc.DadosBarra) -> None:
        for i, (campo, _) in enumerate(ACAO_LINHAS):
            c = getattr(d, campo)
            valores = (("forca_por_comprimento", self.u_q, c.q), ("forca_por_comprimento", self.u_q, c.qx), ("forca", self.u_f, c.p),
                       ("forca", self.u_f, c.n))
            for j, (g, u, v) in enumerate(valores):
                item = QTableWidgetItem(un.formatar_numero(un.de_interna(v, g, u), 2))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.acoes.setItem(i, j, item)

    def _carga(self, linha: int) -> bc.Carga:
        valores = []
        for j, (g, u) in enumerate((("forca_por_comprimento", self.u_q),) * 2 + (("forca", self.u_f),) * 2):
            item = self.acoes.item(linha, j)
            texto = item.text().strip() if item is not None else ""
            try:
                valores.append(un.para_interna(un.ler_numero(texto) if texto else 0.0, g, u))
            except ValueError:
                raise ValueError(f"{ACAO_LINHAS[linha][1]}: «{texto}» não é um número") from None
        return bc.Carga(*valores)

    def dados(self) -> bc.DadosBarra:
        g, q, v = (self._carga(i) for i in range(3))
        return bc.DadosBarra(
            nome=self.nome.text().strip() or "B1", perfil=self.perfil.currentText(), aco=self.aco.currentData(),
            esquema=self.esquema.currentText(), vao=self.vao.value(), inclinacao=self.inclinacao.value(),
            travamentos=self.travamentos.value(), mesa_contida=self.mesa_contida.isChecked(), posicao_p=self.posicao_p.value(),
            permanente=g, variavel=q, vento=v, peso_proprio=self.peso_proprio.isChecked(), gama_pp=self.gama_pp.value(),
            gama_g=self.gama_g.value(), gama_q=self.gama_q.value(), gama_v=self.gama_v.value(), psi=self.ocupacao.currentData(),
            servico=self.servico.currentText(), limite_flecha=self.uso.currentData(), contraflecha=self.contraflecha.value() / 1000,
            area_liquida=self.area_liquida.value() / 100, kx=self.kx.value() or None, ky=self.ky.value() or None,
            afastamento=self.afastamento.value() / 1000, ligacoes=None if self.ligacoes.value() < 0 else self.ligacoes.value(),
            aperto_normal=self.aperto_normal.isChecked())

    def _entrada_mudou(self, *_args) -> None:
        self._mostrar_campos_da_familia()
        marcar_desatualizado(self.estado)
        try:
            d = self.dados()
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return
        self.erro.setText("")
        self.croqui.definir(d)
        self.barra.definir(d)
        self._propriedades(bc.secao_da_barra(d.perfil, d.afastamento))

    # --- cálculo -----------------------------------------------------------------------------------------------------
    def calcular(self) -> bool:
        try:
            r = bc.calcular(self.dados())
        except ValueError as erro:
            return self._falhou(str(erro))
        self._mostrar(r)
        return True

    def achar_mais_leve(self) -> bool:
        """O primeiro perfil que atende, do mais leve ao mais pesado, com a altura limitada se o campo pede."""
        familias = (bc.FAMILIAS[:4] if self.busca.valor() else (self.familia.currentText(),))
        limite = self.altura_max.value() / 1000 or None
        try:
            r = bc.mais_leve(self.dados(), familias, limite)
        except ValueError as erro:
            return self._falhou(str(erro))
        if r is None:
            onde = "os perfis I e H" if self.busca.valor() else f"a família {self.familia.currentText()}"
            alto = f" até {self.altura_max.value():.0f} mm de altura" if limite else ""
            self.calcular()
            self.erro.setText(f"⚠ Nenhum perfil atende entre {onde}{alto}. O perfil escolhido ficou como estava.")
            return False
        self.escolher_perfil(r.secao.nome)
        self._mostrar(r)
        return True

    def _falhou(self, motivo: str) -> bool:
        self.erro.setText(f"⚠ {motivo}")
        self.estado.definir(FALHA, motivo)
        self.resultado = None
        for c in (self.ind_uso, self.ind_flecha, self.ind_peso):
            c.definir("—")
        for t in (self.verificacoes, self.conta, self.reacoes):
            t.setRowCount(0)
        self.avisos.clear()
        return False

    def _valor(self, v: float, unidade: str) -> str:
        n = un.formatar_numero
        if not math.isfinite(v):
            return "—"
        v = 0.0 if abs(v) < 1e-6 else v                                         # sem «-0,00»
        if unidade == "kN":
            return f"{n(un.de_interna(v, 'forca', self.u_f), 2)} {self.u_f}"
        if unidade == "kN·m":
            return f"{n(un.de_interna(v, 'momento', self.u_m), 2)} {self.u_m}"
        casas = 3 if abs(v) < 10 else 1
        return f"{n(v, 1 if unidade == 'mm' else casas)} {unidade}".strip()

    def _mostrar(self, r: bc.ResultadoBarra) -> None:
        self.erro.setText("")
        self.resultado = r
        n = un.formatar_numero
        self.croqui.definir(r.dados, r)
        self.barra.definir(r.dados, r)
        atual = self.combinacao.currentData()
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        self.combinacao.addItem("Envoltória das combinações", ENVOLTORIA)
        for c, _ in r.ultimas:
            self.combinacao.addItem(c, c)
        for c, _ in r.servico:
            if self.combinacao.findData(c) < 0:
                self.combinacao.addItem(f"{c} (serviço)", c)
        self.combinacao.setCurrentIndex(max(self.combinacao.findData(atual), 0))
        self.combinacao.blockSignals(False)
        self.barra.ver(combinacao=self.combinacao.currentData())

        cr = r.critica
        self.ind_uso.definir(_pct(cr.aproveitamento), cr.nome, tema.tokens()[cor_do_aproveitamento(cr.aproveitamento)])
        fl = next((v for v in r.verificacoes if v.nome == "Flecha"), None)
        self.ind_flecha.definir(self._valor(fl.solicitante, "mm") if fl else "—", f"{fl.modo}" if fl else "")
        self.ind_peso.definir(f"{n(bc.massa(r.secao), 1)} kg/m", f"{r.secao.nome} · {n(r.peso, 0)} kg na barra")

        self.verificacoes.setRowCount(len(r.verificacoes))
        for i, v in enumerate(r.verificacoes):
            textos = (v.nome, self._valor(v.solicitante, v.unidade), self._valor(v.resistente, v.unidade),
                      _pct(v.aproveitamento) + ("" if v.ok else " ✕"), v.modo, v.combinacao)
            for j, texto in enumerate(textos):
                self.verificacoes.setItem(i, j, QTableWidgetItem(texto))
            self.verificacoes.item(i, 3).setData(APROVEITAMENTO, v.aproveitamento)
        self._conta(r)
        _preencher(self.reacoes, [(nome, *(self._valor(v, "kN") for v in f[:2]), *(self._valor(v, "kN·m") for v in f[2:]))
                                  for nome, f in r.reacoes])
        self._propriedades(r.secao)
        self.avisos.clear()
        for a in r.avisos or ("Sem avisos.",):
            self.avisos.addItem(a)
        situacao = f"{r.secao.nome} atende" if r.ok else f"{r.secao.nome} não atende: {cr.nome.lower()} em {_pct(cr.aproveitamento)}"
        self.estado.definir(ATUALIZADO, situacao, nao_atende=not r.ok)

    def _conta(self, r: bc.ResultadoBarra) -> None:
        linhas = []
        self._primeira_linha: list[int] = []
        for v in r.verificacoes:
            self._primeira_linha.append(len(linhas))
            onde = "" if v.x is None else f" (x = {un.formatar_numero(v.x, 2)} m)"
            linhas.append((v.nome + onde, "Solicitante", self._valor(v.solicitante, v.unidade), v.item))
            linhas += [("", q.simbolo, self._valor(q.valor, q.unidade), q.item) for q in v.passos]
            linhas.append(("", "Resistente", self._valor(v.resistente, v.unidade), v.modo))
            linhas.append(("", "Aproveitamento", _pct(v.aproveitamento), v.combinacao))
        _preencher(self.conta, linhas)
        for i in self._primeira_linha:
            fonte = self.conta.font()
            fonte.setBold(True)
            self.conta.item(i, 0).setFont(fonte)

    def abrir_conta(self, linha: int) -> None:
        self.abas.setCurrentWidget(self.conta)
        i = self._primeira_linha[linha]
        self.conta.selectRow(i)
        self.conta.scrollToItem(self.conta.item(i, 0), QTableWidget.ScrollHint.PositionAtTop)

    def _propriedades(self, s: SecaoAco) -> None:
        n = un.formatar_numero
        pares = [("Área", f"{n(s.area * 1e4, 1)} cm²"), ("Massa", f"{n(bc.massa(s), 1)} kg/m"),
                 ("Ix", f"{n(s.ix * 1e8, 0)} cm⁴"), ("Iy", f"{n(s.iy * 1e8, 0)} cm⁴"),
                 ("Wx", f"{n(s.wx * 1e6, 1)} cm³"), ("Wy", f"{n(s.wy * 1e6, 1)} cm³"),
                 ("Zx", f"{n(s.zx * 1e6, 1)} cm³"), ("Zy", f"{n(s.zy * 1e6, 1)} cm³"),
                 ("rx", f"{n(s.rx * 100, 2)} cm"), ("ry", f"{n(s.ry * 100, 2)} cm"),
                 ("J (torção)", f"{n(s.j * 1e8, 2)} cm⁴"), ("Cw (empenamento)", f"{n(s.cw * 1e12, 0)} cm⁶")]
        _preencher(self.propriedades, [(*pares[i], *pares[i + 1]) for i in range(0, len(pares), 2)])
