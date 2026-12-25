"""MET.5: calculadora de perfil metálico (Calculadora › Aço › Perfil metálico, `calculadora.perfil_metalico`).

À esquerda o perfil, a barra, as ações e os critérios; à direita a seção e a barra com os diagramas, o aproveitamento de
cada verificação, a conta aberta, as reações e as propriedades. «Achar o mais leve» testa a família do catálogo. O
cálculo é do núcleo `aco.barra_carregada` (NBR 8800:2024 e, nos formados a frio, NBR 14762:2010); a tela só monta a entrada e converte unidades.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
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
from estructo.aco import dobrados as do
from estructo.aco import parafusos_transpasse as pt
from estructo.aco import perfis_dobrados as pd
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
ESCORA_MAXIMA = 80.0                       # mm: maior altura oferecida para a escora da cumeeira
ACO_DA_FAMILIA = {**dict.fromkeys((pf.U_LAMINADO, bc.DUPLA_CANTONEIRA), "ASTM A36"),
                  pf.TUBO_RETANGULAR: "NBR 8261 C quadrado e retangular", pf.TUBO_CIRCULAR: "NBR 8261 C circular",
                  **dict.fromkeys((pf.U_DOBRADO, pf.UE_DOBRADO, bc.CAIXAO_U, bc.CAIXAO_UE, bc.SOB_MEDIDA), "NBR 6650 CF-30")}
ACAO_LINHAS = (("permanente", "Permanente G"), ("variavel", "Variável Q"), ("vento", "Vento V"))
COLUNAS_REACOES = ("Ação (característica)", "Apoio esquerdo", "Apoio direito", "Momento à esquerda", "Momento à direita")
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
        self._mef = None                                       # a janela de elementos finitos desta barra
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
        self.mef_bt = QPushButton("Elementos finitos")
        self.mef_bt.setObjectName("botaoPerfilMEF")
        self.mef_bt.setMinimumHeight(40)
        self.mef_bt.setToolTip("Verifica esta barra em cascas: tensões, modos de flambagem, carga de colapso e a solda entre a alma e as mesas")
        self.mef_bt.clicked.connect(lambda *_: self.abrir_elementos_finitos())
        cabecalho.adicionar_acao(self.mef_bt)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de perfil metálico", nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · laminados, soldados e tubos (NBR 8800:2024) · dobrados (NBR 14762:2010)",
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
        self.familia.addItems((*bc.FAMILIAS, bc.SOB_MEDIDA))
        self.perfil = QComboBox()
        self.perfil.setMaxVisibleItems(18)
        self.campo_perfil = self._campo_do_perfil()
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
        self.solda = CampoSegmentado((("Intermitente", False), ("Contínua", True)), False)
        self.solda.setToolTip("Entre os dois perfis do caixão, nas duas juntas. Intermitente: a flambagem local é a de cada perfil isolado. Contínua: a do tubo")
        self.espacamento_solda = campo_numero(0.0, 3000.0, 0.0, 0, "mm")
        self.espacamento_solda.setSpecialValueText("o maior que atende")
        self.espacamento_solda.setToolTip("De eixo a eixo dos cordões intermitentes. O maior que atende sai nos avisos")
        self.so_caixao = (self.solda, self.espacamento_solda)
        self.por_uma_aba = QCheckBox("Comprimida, ligada só pela aba vertical")
        self.por_uma_aba.setToolTip("Soma o momento da força na face da aba ligada, sem contar com o engastamento que a ligação dá nas pontas")

        self.esquema = QComboBox()
        self.esquema.addItems(bc.ESQUEMAS)
        self.vao = campo_numero(0.1, 60.0, d.vao, 2, "m")
        self.travamentos = QSpinBox()
        self.travamentos.setRange(0, 30)
        self.travamentos.setValue(d.travamentos)
        self.travamentos.setToolTip("Travamentos laterais intermediários em cada vão, igualmente espaçados: vigas secundárias, linhas de corrente, "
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

        self.succao_na_telha = QCheckBox("Sucção com telha parafusada (Anexo F)")
        self.succao_na_telha.setToolTip("Dobrados Ue e Ze, biapoiados ou contínuos com transpasse: a telha presa na mesa de cima segura parte da flambagem na sucção. Vale a "
                                        "maior entre ela e a flambagem lateral entre travamentos")
        self.apoio = campo_numero(0.0, 500.0, 0.0, 0, "mm")
        self.apoio.setSpecialValueText("presa pela alma")
        self.apoio.setToolTip("Dobrados: comprimento em que a mesa assenta no apoio, para o esmagamento da alma. Suporte preso na alma: zero")
        self.apoio_p = campo_numero(0.0, 500.0, 0.0, 0, "mm")
        self.apoio_p.setSpecialValueText("ligada na alma")
        self.apoio_p.setToolTip("Dobrados: comprimento em que a carga P assenta sobre a mesa, para o esmagamento da alma sob ela")
        self.corrente_tercas = QSpinBox()
        self.corrente_tercas.setRange(0, 60)
        self.corrente_tercas.setSpecialValueText("não verificar")
        self.corrente_tercas.setToolTip("Quantas terças a linha de corrente reta mais carregada segura numa água: as que ficam abaixo dela, sem a da cumeeira e a vizinha")
        self.corrente_diametro = QComboBox()
        for texto, mm in (("Ø 3/8\"", 9.5), ("Ø 1/2\"", 12.7), ("Ø 5/8\"", 15.9), ("Ø 3/4\"", 19.05)):
            self.corrente_diametro.addItem(texto, mm / 1000)
        self.corrente_diametro.setCurrentIndex(1)
        self.corrente_diametro.setToolTip("Barra redonda rosqueada de aço ASTM A36")

        self.espacamento_tercas = campo_numero(0.0, 5.0, 0.0, 2, "m")
        self.espacamento_tercas.setSpecialValueText("não verificar")
        self.espacamento_tercas.setToolTip("Medido na água do telhado. Com ele se verifica a corrente inclinada, que leva a força das linhas ao pórtico "
                                           "no último painel, junto à cumeeira")
        self.escora = QComboBox()
        self.escora.addItem("não verificar", "")
        for familia in (pf.CANTONEIRA, pf.TUBO_CIRCULAR):
            for p in sorted(bc.perfis_da_familia(familia), key=lambda p: p.massa):
                if p.h <= ESCORA_MAXIMA:
                    self.escora.addItem(p.nome, p.nome)
        self.escora.setMaxVisibleItems(18)
        self.escora.setToolTip("Entre as duas últimas terças, na linha de corrente: cantoneira ligada por uma aba ou tubo por fora da barra")

        self.carga_cumeeira = campo_numero(10.0, 100.0, 100.0, 0, "%")
        self.carga_cumeeira.setToolTip("Da carga das outras terças que cai na da cumeeira: perto de 50 % quando ela só recebe meio espaçamento de telha. A "
                                       "corrente inclinada a comprime, e ela é verificada com o mesmo perfil")

        self.numero_vaos = QSpinBox()
        self.numero_vaos.setRange(2, 20)
        self.numero_vaos.setValue(d.numero_vaos)
        self.vao_extremo = campo_numero(0.0, 60.0, 0.0, 2, "m")
        self.vao_extremo.setSpecialValueText("igual aos internos")
        self.espessura_extremo = campo_numero(0.0, 8.0, 0.0, 2, "mm")
        self.espessura_extremo.setSpecialValueText("a mesma")
        self.espessura_extremo.setToolTip("Os vãos extremos costumam mandar: um perfil mais grosso neles, com as mesmas medidas externas, "
                                          "deixa os internos mais leves")
        dica = "Do eixo do apoio até a ponta do perfil. Mínimo de 1,5 vez a altura; zero nos três campos: perfil corrido, sem emenda"
        self.transpasses = [campo_numero(0.0, 5000.0, 600.0, 0, "mm") for _ in range(3)]
        for w in self.transpasses:
            w.setToolTip(dica)
        self.rigidez_transpasse = campo_numero(25.0, 100.0, 100.0, 0, "%")
        self.rigidez_transpasse.setToolTip("Da soma das inércias dos dois perfis. 100 %: transpasse bem parafusado; 50 %: como um perfil só, para furo "
                                           "com folga, que alivia o apoio e carrega o vão")
        self.inflexao_trava = QCheckBox("Ponto de inflexão trava a mesa de baixo")
        self.inflexao_trava.setToolTip("Junto do apoio, conta a flambagem lateral só do fim do transpasse até onde o momento muda de sinal. Desligado, "
                                       "conta até o travamento seguinte, a favor da segurança")

        self.alternar = QCheckBox("Alternar a carga variável entre os vãos")
        self.alternar.setChecked(d.alternar)
        self.alternar.setToolTip("Além de todos os vãos carregados: só os ímpares, só os pares e os dois vizinhos de cada apoio. O vento fica em todos")

        self.parafuso_diametro = QComboBox()
        self.parafuso_diametro.addItem("não verificar", 0.0)
        for nome, diametro in pt.DIAMETROS:
            self.parafuso_diametro.addItem(f"Ø {nome}", diametro)
        self.parafuso_diametro.setCurrentIndex(self.parafuso_diametro.findData(0.0127))
        self.parafuso_diametro.setToolTip("Parafusos na alma, nas pontas do transpasse e nos suportes")
        self.parafuso_classe = QComboBox()
        self.parafuso_classe.addItems(pt.CLASSES)
        self.parafusos_ponta, self.parafusos_suporte = QSpinBox(), QSpinBox()
        for w, quantos, dica in ((self.parafusos_ponta, d.parafusos_ponta, "Em cada ponta do transpasse, numa linha vertical"),
                                 (self.parafusos_suporte, d.parafusos_suporte, "Entre a terça e a chapa do suporte, numa linha vertical. Com a mesa apoiada, "
                                                                               "só levam a sucção")):
            w.setRange(1, 6)
            w.setValue(quantos)
            w.setToolTip(dica)
        self.parafuso_entre = campo_numero(0.0, 400.0, 0.0, 0, "mm")
        self.parafuso_entre.setSpecialValueText(AUTOMATICO)
        self.parafuso_entre.setToolTip("Entre centros, na vertical. Automático: 80 mm ou o que couber na alma")
        self.parafuso_borda = campo_numero(10.0, 300.0, d.parafuso_borda * 1000, 0, "mm")
        self.parafuso_borda.setToolTip("Do centro do furo à ponta do perfil")
        self.dos_parafusos = (self.parafuso_classe, self.parafusos_ponta, self.parafusos_suporte, self.parafuso_entre, self.parafuso_borda)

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
                ("Nome da barra", self.nome), ("Família", self.familia), ("Perfil", self.campo_perfil), ("Aço", self.aco),
                ("Afastamento entre elas", self.afastamento), ("Ligações intermediárias", self.ligacoes), (None, self.aperto_normal),
                ("Solda entre os dois", self.solda), ("Espaçamento da solda", self.espacamento_solda), (None, self.por_uma_aba),
                ("Procurar o mais leve em", self.busca), ("Altura máxima", self.altura_max))),
            "Barra": secao_formulario("Barra", "↔", (
                ("Apoios", self.esquema), ("Vão ou comprimento", self.vao), ("Travamentos laterais", self.travamentos),
                (None, self.mesa_contida), ("Inclinação da seção", self.inclinacao))),
            "Continuidade": secao_formulario("Continuidade", "⌒", (
                ("Número de vãos", self.numero_vaos), ("Vãos extremos", self.vao_extremo), ("Espessura nos extremos", self.espessura_extremo),
                ("Transpasse no 1º apoio, lado extremo", self.transpasses[0]), ("Transpasse no 1º apoio, lado interno", self.transpasses[1]),
                ("Transpasse nos demais, cada lado", self.transpasses[2]), ("Rigidez no transpasse", self.rigidez_transpasse),
                (None, self.alternar), (None, self.inflexao_trava))),
            "Parafusos": secao_formulario("Parafusos do transpasse", "◉", (
                ("Diâmetro", self.parafuso_diametro), ("Classe", self.parafuso_classe), ("Em cada ponta", self.parafusos_ponta),
                ("Em cada suporte", self.parafusos_suporte), ("Entre centros", self.parafuso_entre), ("Até a ponta do perfil", self.parafuso_borda))),
            "Terça": secao_formulario("Terça", "⌂", (
                (None, self.succao_na_telha), ("Mesa apoiada em", self.apoio), ("Carga P sobre", self.apoio_p),
                ("Terças por corrente", self.corrente_tercas),
                ("Linha de corrente", self.corrente_diametro), ("Espaçamento das terças", self.espacamento_tercas),
                ("Escora da cumeeira", self.escora), ("Carga da terça da cumeeira", self.carga_cumeeira)), aberta=False),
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
        self.conta = _tabela("tabelaContaPerfil", ("Verificação", "Grandeza", "Valor", "Item da norma"))
        self.reacoes = _tabela("tabelaReacoesPerfil", COLUNAS_REACOES)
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
        for w in (self.corrente_diametro, self.espacamento_tercas, self.escora):
            w.setEnabled(self.corrente_tercas.value() > 0)
        self.carga_cumeeira.setEnabled(self.corrente_tercas.value() > 0 and self.espacamento_tercas.value() > 0
                                       and 1 <= self.travamentos.value() <= 2 and self.esquema.currentText() != bc.BALANCO)
        for w in self.dos_parafusos:
            w.setEnabled(self.parafuso_diametro.currentData() > 0)
        com_transpasse = any(w.value() for w in self.transpasses if w.isEnabled())
        self.parafusos_ponta.setEnabled(self.parafusos_ponta.isEnabled() and com_transpasse)
        form = self.secoes["Perfil"].layout_conteudo.itemAt(0).layout()
        for w in self.so_dupla:
            form.setRowVisible(w, self.familia.currentText() == bc.DUPLA_CANTONEIRA)
        forma = self.forma_do_perfil()
        for w in self.so_caixao:
            form.setRowVisible(w, forma in do.CAIXAS)
        self.espacamento_solda.setEnabled(not self.solda.valor())
        form.setRowVisible(self.por_uma_aba, forma == pd.L)
        for nome in ("Continuidade", "Parafusos"):
            self.secoes[nome].setVisible(self.esquema.currentText() == bc.CONTINUA)
        campos = (*self.transpasses, self.vao_extremo, self.espessura_extremo)
        for w, minimo in zip(campos, (2, 3, 4, 3, 3), strict=True):             # com 2 vãos há um apoio interno; com 3, dois iguais
            w.setEnabled(self.numero_vaos.value() >= minimo)

    def _ligar(self, entrada: QWidget) -> None:
        for w in (*entrada.findChildren(QDoubleSpinBox), self.travamentos, self.corrente_tercas, self.ligacoes, self.numero_vaos,
                  self.parafusos_ponta, self.parafusos_suporte):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.perfil, self.aco, self.esquema, self.uso, self.servico, self.ocupacao, self.forma, self.corrente_diametro, self.escora,
                  self.parafuso_diametro, self.parafuso_classe):
            w.currentIndexChanged.connect(self._entrada_mudou)
        for w in (self.mesa_contida, self.peso_proprio, self.succao_na_telha, self.aperto_normal, self.inflexao_trava, self.alternar, self.por_uma_aba):
            w.toggled.connect(self._entrada_mudou)
        self.familia.currentIndexChanged.connect(self._familia_mudou)
        self.busca.escolhaAlterada.connect(self._entrada_mudou)
        self.solda.escolhaAlterada.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.acoes.itemChanged.connect(self._entrada_mudou)

    # --- entrada -----------------------------------------------------------------------------------------------------
    def _campo_do_perfil(self) -> QWidget:
        """A lista do catálogo ou, no dobrado sob medida, a forma e as quatro medidas."""
        self.forma = QComboBox()
        for texto, f in (("Z enrijecido (Ze)", pd.ZE), ("U enrijecido (Ue)", pd.UE), ("Cartola", pd.CARTOLA), ("Z simples", pd.Z),
                         ("U simples", pd.U), ("Cantoneira (L)", pd.L), ("Caixão de dois Ue", pd.CAIXA_UE), ("Caixão de dois U", pd.CAIXA_U)):
            self.forma.addItem(texto, f)
        self.medidas = [campo_numero(a, b, v, c) for a, b, v, c in ((20, 600, 200, 0), (20, 300, 65, 0), (5, 100, 20, 0), (0.8, 8, 2, 2))]
        for w, dica in zip(self.medidas, ("Altura; na cantoneira, a aba vertical", "Largura da mesa; no caixão, a de um perfil; na cantoneira, a aba horizontal", "Enrijecedor de borda; na cartola, a aba", "Espessura"), strict=True):
            w.setToolTip(f"{dica} (mm, medida externa)" if w is not self.medidas[3] else "Espessura (mm)")
        self.sob_medida = QWidget()
        cs = QVBoxLayout(self.sob_medida)
        grade = QGridLayout()
        for c in (cs, grade):
            c.setContentsMargins(0, 0, 0, 0)
            c.setSpacing(6)
        for i, (w, rotulo) in enumerate(zip(self.medidas, ("h", "b", "D", "t"), strict=True)):
            grade.addWidget(QLabel(rotulo), i // 2, 2 * (i % 2))
            grade.addWidget(w, i // 2, 2 * (i % 2) + 1)
        grade.setColumnStretch(1, 1)
        grade.setColumnStretch(3, 1)
        cs.addWidget(self.forma)
        cs.addLayout(grade)
        caixa = QWidget()
        cx = QVBoxLayout(caixa)
        cx.setContentsMargins(0, 0, 0, 0)
        cx.addWidget(self.perfil)
        cx.addWidget(self.sob_medida)
        self.sob_medida.hide()
        return caixa

    def forma_do_perfil(self) -> str:
        """Dos dobrados que têm campos próprios; vazio nos outros."""
        familia = self.familia.currentText()
        return self.forma.currentData() if familia == bc.SOB_MEDIDA else {bc.CAIXAO_U: pd.CAIXA_U, bc.CAIXAO_UE: pd.CAIXA_UE}.get(familia, "")

    def nome_do_perfil(self) -> str:
        if self.familia.currentText() != bc.SOB_MEDIDA:
            return self.perfil.currentText()
        return do.designacao(self.forma.currentData(), *(w.value() for w in self.medidas))

    def _definir_sob_medida(self, nome: str) -> None:
        s = do.pela_designacao(nome)
        for w, v in zip((self.forma, *self.medidas), (None, s.h, s.b_perfil, s.enrijecedor, s.tw), strict=True):
            w.blockSignals(True)
            if v is None:
                w.setCurrentIndex(w.findData(s.forma))
            elif v:
                w.setValue(1000 * v)
            w.blockSignals(False)

    def _listar_perfis(self, escolhido: str = "") -> None:
        sob_medida = self.familia.currentText() == bc.SOB_MEDIDA
        self.perfil.setVisible(not sob_medida)
        self.sob_medida.setVisible(sob_medida)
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
        no_catalogo = nome in bc.catalogo()
        familia = bc.perfil(nome).familia if no_catalogo else bc.SOB_MEDIDA
        if not no_catalogo:
            self._definir_sob_medida(nome)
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
            nome=self.nome.text().strip() or "B1", perfil=self.nome_do_perfil(), aco=self.aco.currentData(),
            esquema=self.esquema.currentText(), vao=self.vao.value(), inclinacao=self.inclinacao.value(),
            travamentos=self.travamentos.value(), mesa_contida=self.mesa_contida.isChecked(), posicao_p=self.posicao_p.value(),
            permanente=g, variavel=q, vento=v, peso_proprio=self.peso_proprio.isChecked(), gama_pp=self.gama_pp.value(),
            gama_g=self.gama_g.value(), gama_q=self.gama_q.value(), gama_v=self.gama_v.value(), psi=self.ocupacao.currentData(),
            servico=self.servico.currentText(), limite_flecha=self.uso.currentData(), contraflecha=self.contraflecha.value() / 1000,
            area_liquida=self.area_liquida.value() / 100, kx=self.kx.value() or None, ky=self.ky.value() or None,
            succao_na_telha=self.succao_na_telha.isChecked(), apoio=self.apoio.value() / 1000, apoio_p=self.apoio_p.value() / 1000,
            corrente_tercas=self.corrente_tercas.value(), corrente_diametro=self.corrente_diametro.currentData(),
            espacamento_tercas=self.espacamento_tercas.value(), escora=self.escora.currentData(),
            afastamento=self.afastamento.value() / 1000, ligacoes=None if self.ligacoes.value() < 0 else self.ligacoes.value(),
            aperto_normal=self.aperto_normal.isChecked(), solda_continua=self.solda.valor(),
            espacamento_solda=0.0 if self.solda.valor() else self.espacamento_solda.value() / 1000,
            por_uma_aba=self.por_uma_aba.isChecked(), numero_vaos=self.numero_vaos.value(), vao_extremo=self.vao_extremo.value() or None,
            espessura_extremo=self.espessura_extremo.value() / 1000 or None,
            transpasses=tuple(w.value() / 1000 if w.isEnabled() else 0.0 for w in self.transpasses),
            rigidez_transpasse=self.rigidez_transpasse.value() / 100, inflexao_trava=self.inflexao_trava.isChecked(), alternar=self.alternar.isChecked(),
            parafuso_diametro=self.parafuso_diametro.currentData(), parafuso_classe=self.parafuso_classe.currentText(),
            parafusos_ponta=self.parafusos_ponta.value(), parafusos_suporte=self.parafusos_suporte.value(),
            parafuso_entre=self.parafuso_entre.value() / 1000, parafuso_borda=self.parafuso_borda.value() / 1000,
            carga_cumeeira=self.carga_cumeeira.value() / 100)

    def _entrada_mudou(self, *_args) -> None:
        self._mostrar_campos_da_familia()
        marcar_desatualizado(self.estado)
        try:
            d = self.dados()
            s = bc.secao_da_barra(d.perfil, d.afastamento, d.solda_continua)
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return
        self.erro.setText("")
        self.medidas[2].setEnabled(self.forma.currentData() not in do.SEM_BORDA)
        for w in (self.succao_na_telha, self.apoio, self.apoio_p):               # só a NBR 14762 usa
            w.setEnabled(do.e_dobrada(s))
        self.leve_bt.setEnabled(self.familia.currentText() != bc.SOB_MEDIDA or self.busca.valor())
        self.croqui.definir(d)
        self.barra.definir(d)
        self._propriedades(s)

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

    def abrir_elementos_finitos(self):
        """MET.24: a barra da tela numa janela própria, em cascas. Cada abertura leva os dados de agora."""
        from estructo.aco import perfil_malha
        from estructo_ui.janelas.perfil_elementos_finitos import JanelaPerfilMEF
        try:
            d = self.dados()
            d.validar()
            if d.esquema == bc.CONTINUA:
                raise ValueError("a terça contínua com transpasse ainda não é verificada por elementos finitos")
            perfil_malha.contorno(bc.secao_da_barra(d.perfil, d.afastamento, d.solda_continua))
        except ValueError as erro:
            self.erro.setText(f"⚠ {str(erro)[:1].upper()}{str(erro)[1:]}")
            return None
        if self._mef is not None:
            self._mef.close()
        self._mef = JanelaPerfilMEF(d)
        self._mef.show()
        return self._mef

    def closeEvent(self, evento) -> None:                       # noqa: N802 (nome do Qt)
        if self._mef is not None:
            self._mef.close()
        super().closeEvent(evento)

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
        if isinstance(v, int) and not unidade:                                  # contagem
            return str(v)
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
        self.ind_peso.definir(f"{n(bc.massa(r.secao), 1)} kg/m", f"{r.secao.nome} · {n(r.peso, 0)} kg {'na linha' if r.dados.esquema == bc.CONTINUA else 'na barra'}")

        self.verificacoes.setRowCount(len(r.verificacoes))
        for i, v in enumerate(r.verificacoes):
            textos = (v.nome, self._valor(v.solicitante, v.unidade), self._valor(v.resistente, v.unidade),
                      _pct(v.aproveitamento) + ("" if v.ok else " ✕"), v.modo, v.combinacao)
            for j, texto in enumerate(textos):
                self.verificacoes.setItem(i, j, QTableWidgetItem(texto))
            self.verificacoes.item(i, 3).setData(APROVEITAMENTO, v.aproveitamento)
        self._conta(r)
        forcas = len(r.reacoes[0][1]) if r.dados.esquema == bc.CONTINUA else 2
        colunas = (COLUNAS_REACOES[0], *(f"Apoio {i + 1}" for i in range(forcas))) if r.dados.esquema == bc.CONTINUA else COLUNAS_REACOES
        self.reacoes.setColumnCount(len(colunas))
        self.reacoes.setHorizontalHeaderLabels(colunas)
        _preencher(self.reacoes, [(nome, *(self._valor(v, "kN") for v in f[:forcas]), *(self._valor(v, "kN·m") for v in f[forcas:]))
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
        if do.e_dobrada(s):                                                     # a NBR 14762 não usa módulo plástico
            pares[6:8] = [("Centro de torção (x0; y0)", f"{n(s.x0 * 100, 2)}; {n(s.y0 * 100, 2)} cm"), ("r0", f"{n(s.r0 * 100, 2)} cm")]
        _preencher(self.propriedades, [(*pares[i], *pares[i + 1]) for i in range(0, len(pares), 2)])
