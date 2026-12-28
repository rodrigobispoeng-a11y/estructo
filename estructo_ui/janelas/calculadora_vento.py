"""VN.1: calculadora de vento em edificações (Ferramentas › Calculadora › Aço e unidades, `calculadora.vento`), só no edifício metálico.

Pedido do Eng. Rodrigo de 26/12/2026: uma ferramenta como o Notus. À esquerda, a edificação, o vento e as aberturas; à direita, a figura do caso
escolhido, as pressões, as forças e as sucções locais. A tela não calcula: monta a entrada de `estructo.cargas.calculadora_vento`."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aco import parafuso_telha as pt
from estructo.aplicacoes import vento_do_edificio as ve
from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_outras_formas as vo
from estructo.cargas import vento_redondas as vr
from estructo.cargas import vento_reticulados as vt
from estructo.modelo.vento import DESCRICAO_CATEGORIA, DESCRICAO_CLASSE
from estructo.normas import municipios as mu
from estructo.normas.isopletas import MapaInvalido, ler_mapa
from estructo_ui import tema
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas.croqui_vento import CroquiVento
from estructo_ui.mapa_isopletas import MapaIsopletasWidget

RELEVOS = ((cv.PLANO, "Plano ou pouco acidentado"), (cv.TALUDE, "Talude"), (cv.MORRO, "Morro"), (cv.VALE, "Vale protegido"))
GRUPOS_S3 = ((3, "Grupo 3: residência, comércio, indústria"), (1, "Grupo 1: hospital, segurança, inflamáveis"), (2, "Grupo 2: aglomeração de pessoas"),
             (4, "Grupo 4: depósito sem ocupação"), (5, "Grupo 5: temporária ou em construção"))
ABERTURAS = ((cv.QUATRO, "Quatro faces igualmente permeáveis"), (cv.OPOSTAS_LATERAIS, "Só as duas laterais permeáveis"),
             (cv.OPOSTAS_FRENTE, "Só a frente e os fundos permeáveis"), (cv.DOMINANTE, "Abertura dominante numa face"),
             (cv.AREAS, "Pelas áreas das aberturas"), (cv.ESTANQUE, "Estanque, com janelas fixas"), (cv.DIGITADO, "Digitar o cpi"))
COLUNAS_CASO = ("Superfície", "Ce", "cpi", "Ce − cpi", "Pressão", "Por pórtico", "Por terça")
FILTRO_ARQUIVO = "Calculadora de vento (*.vento.json)"
COLUNAS_TODOS = ("Caso", "q", *COLUNAS_CASO)


def _tabela(colunas, nome: str, esticar: int = 0) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(30)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(esticar, QHeaderView.ResizeMode.Stretch)
    return t


def _preencher(t: QTableWidget, linhas) -> None:
    t.setRowCount(len(linhas))
    for i, linha in enumerate(linhas):
        for j, texto in enumerate(linha):
            t.setItem(i, j, QTableWidgetItem(texto))


def _caixa(opcoes) -> QComboBox:
    c = QComboBox()
    c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(20)
    for chave, texto in opcoes:
        c.addItem(texto, chave)
        c.setItemData(c.count() - 1, texto, Qt.ItemDataRole.ToolTipRole)
    return c


def _sinal(v: float) -> str:
    return "0,00" if abs(v) < 0.005 else f"{v:+.2f}".replace(".", ",").replace("-", "−")


def _valor(v: float, casas: int) -> str:
    return un.formatar_numero(v, casas).replace("-", "−")


class DialogoMapa(QDialog):
    """O mapa de isopletas: o município ou um clique no local da obra sugere o V0."""

    def __init__(self, mapa, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Velocidade básica do vento")
        self.resize(620, 680)
        self.v0: float | None = None
        self.mapa = MapaIsopletasWidget(mapa)
        self.mapa.pontoEscolhido.connect(self._clicou)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Município da obra")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self._buscar)
        self.busca.returnPressed.connect(self._primeiro)
        self.achados = QListWidget()
        self.achados.setMaximumHeight(130)
        self.achados.hide()
        self.achados.itemClicked.connect(self._escolher)
        self.achados.itemActivated.connect(self._escolher)
        self.texto = QLabel("Digite o município ou clique no local da obra.")
        self.texto.setWordWrap(True)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok = botoes.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText("Usar esta velocidade")
        self.ok.setEnabled(False)
        self.ok.setAutoDefault(False)                            # Enter na busca escolhe o município, não fecha
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        col.addWidget(self.busca)
        col.addWidget(self.achados)
        col.addWidget(self.mapa, 1)
        col.addWidget(self.texto)
        col.addWidget(botoes)

    def _buscar(self, texto: str) -> None:
        self.achados.clear()
        for m in mu.procurar(texto):
            item = QListWidgetItem(str(m))
            item.setData(Qt.ItemDataRole.UserRole, m)
            self.achados.addItem(item)
        self.achados.setVisible(self.achados.count() > 0)

    def _primeiro(self) -> None:
        if self.achados.count():
            self._escolher(self.achados.item(0))

    def _escolher(self, item) -> None:
        m = item.data(Qt.ItemDataRole.UserRole)
        ponto, sugestao = mu.sugerir(self.mapa.mapa, m)
        self.busca.blockSignals(True)
        self.busca.setText(str(m))
        self.busca.blockSignals(False)
        self.achados.hide()
        self.mapa.ponto = ponto
        self.mapa.update()
        self._mostrar(sugestao, f"{m.nome}. ")

    def _clicou(self, x: float, y: float) -> None:
        self.busca.clear()
        self._mostrar(self.mapa.mapa.sugerir((x, y)))

    def _mostrar(self, s, onde: str = "") -> None:
        self.v0 = None if s is None else s.v0
        self.ok.setEnabled(s is not None)
        self.texto.setText(f"{onde}Ponto fora do mapa: escolha um local dentro do contorno." if s is None else
                           f"{onde}Isopletas vizinhas: {s.menor:.0f} e {s.maior:.0f} m/s. Adotada a maior, {s.v0:.0f} m/s.")


class DialogoLevar(QDialog):
    """VN.6: o que muda no vento do edifício, antes de gravar."""

    def __init__(self, nome: str, mudancas, avisos, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Levar o vento para {nome}")
        self.setMinimumWidth(560)
        self.tabela = _tabela(("Dado", "No edifício", "Da calculadora"), "tabelaLevarVento")
        _preencher(self.tabela, [(m.campo, m.antes, m.depois) for m in mudancas])
        self.tabela.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tabela.setFixedHeight(self.tabela.horizontalHeader().sizeHint().height() + 8 + sum(self.tabela.rowHeight(k) for k in range(len(mudancas))))
        texto = QLabel("\n".join(("O edifício recalcula as pressões com a geometria dele, das terças e paredes aos pórticos.", *avisos)))
        texto.setWordWrap(True)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Levar ao edifício")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        for botao in botoes.buttons():
            botao.setIcon(QIcon())
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        for w in (self.tabela, texto, botoes):
            col.addWidget(w)


class CalculadoraVento(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True, edificio=None, levar=None) -> None:
        """`edificio`: função que devolve o edifício metálico aberto; `levar(vento) -> bool`: grava nele os dados de vento (VN.6)."""
        super().__init__(parent)
        self.setWindowTitle("Calculadora de vento")
        self.resize(1500, 940)
        aplicar_estilo(self, so_folha=True)
        self.resultado: cv.ResultadoVento | None = None
        self._edificio, self._levar, self._leu = edificio, levar, False     # `_leu`: só leva depois de uma leitura boa
        self.u_forca = un.unidade_de_apresentacao("forca")
        self._forca_na_tela = un.de_interna(1.0, "forca", self.u_forca)
        self.u_momento = un.unidade_de_apresentacao("momento")
        self.u_pressao = un.unidade_de_apresentacao("pressao")
        self.u_linear = un.unidade_de_apresentacao("forca_por_comprimento")
        d = cv.DadosVento()

        self.nome = QLineEdit(d.nome)
        self.tipo = _caixa(cv.TIPOS.items())
        self.tipo.setObjectName("tipoEdificacaoVento")
        self.comprimento = campo_numero(0.5, 1000.0, d.comprimento, 2, "m")
        self.comprimento.setToolTip("Ao longo da cumeeira, da parede da frente à dos fundos")
        self.largura = campo_numero(0.05, 300.0, d.largura, 2, "m")
        self.tramos = QSpinBox()
        self.tramos.setRange(2, 30)
        self.tramos.setValue(d.tramos)
        self.altura = campo_numero(0.5, 300.0, d.altura, 2, "m")
        self.inclinacao = campo_numero(0.0, 60.0, d.inclinacao, 1, "°")
        self.flecha = campo_numero(0.0, 150.0, d.flecha, 2, "m")
        self.platibanda = campo_numero(0.0, 20.0, d.platibanda, 2, "m")
        self.platibanda.setToolTip("Altura acima do beiral, nas quatro fachadas; a altura h da norma vai até o topo dela")
        self.inclinacao_pct = QLabel()
        self.inclinacao_pct.setObjectName("textoSecundario")
        self.entre_porticos = campo_numero(0.5, 50.0, d.entre_porticos, 2, "m")
        self.entre_porticos.setToolTip("Leva a pressão à carga por metro de um pórtico interno")
        self.entre_tercas = campo_numero(0.1, 20.0, d.entre_tercas, 2, "m")
        self.entre_tercas.setToolTip("Medido ao longo da água; leva a pressão do telhado à carga por metro de terça, na normal da água")
        self.obstrucao = QCheckBox("Com obstrução sob a cobertura ou junto dela")
        self.obstrucao.setToolTip("Parede, estoque ou veículo: soma os casos de edificação fechada com cpi de +0,8 e −0,3 (NBR 6123:2023, 7.2.1). "
                                   "No Eurocode, a sucção é a da cobertura toda obstruída")
        self.aba = campo_numero(0.0, 10.0, d.aba, 2, "m")
        self.aba.setToolTip("Altura da platibanda ou testeira nas quatro bordas (NBR 6123:2023, 7.2.5)")
        self.altura_edificio = campo_numero(0.5, 300.0, d.altura_edificio, 2, "m")
        self.altura_edificio.setToolTip("Altura do edifício que segura a marquise; a pressão do vento é a do topo dele")
        self.queda = QCheckBox("Água cai para o edifício")
        self.norma = _caixa(cv.vne.NORMAS.items())
        self.norma.setToolTip("Coeficientes da cobertura; os de outra norma entram no lugar dos da NBR 6123. No Eurocode, a pressão do vento também é a dele")
        self.afastamento = campo_numero(0.0, 100.0, d.afastamento, 2, "m")
        self.placas = QCheckBox("Placas ou paredes nas duas pontas")

        self.deitado = QCheckBox("Eixo horizontal")
        self.deitado.setToolTip("Tanque ou tubulação deitados, com o vento perpendicular ao eixo")
        self.extremos = _caixa(cv.EXTREMOS.items())
        self.cobertura = _caixa(cv.COBERTURAS.items())
        self.superficie = _caixa(vr.SUPERFICIES.items())
        self.superficie.setToolTip("Muda as pressões (Tabela 13) e o arrasto (Tabela 14); chapa corrugada e nervuras são saliências")
        self.secao = _caixa((k, s.nome) for k, s in vr.SECOES.items())
        self.secao.setCurrentIndex(self.secao.findData(d.secao))
        self.secao.setToolTip("ℓ1 é a dimensão que recebe o vento e ℓ2 a que fica ao longo dele; no triângulo, ℓ1 vai até o vértice sem arredondar")
        self.trechos = QSpinBox()
        self.trechos.setRange(1, 100)
        self.trechos.setValue(d.trechos)
        self.trechos.setToolTip("Divide a altura em partes iguais, cada uma com a pressão do vento do topo dela")
        self.perfil = _caixa(vt.SECOES.items())
        self.perfil.setToolTip("c é a altura da seção que recebe o vento a 0°; d, o diâmetro. Valem para barras de comprimento qualquer (NBR 6123:2023, 8.1 e 8.2)")
        self.barra = campo_numero(1.0, 5000.0, 1000 * d.barra, 1, "mm")
        self.angulo_corda = campo_numero(0.0, 90.0, d.angulo_corda, 0, "°")
        self.angulo_corda.setToolTip("Entre o vento e a corda do fio ou cabo; 90° é o vento perpendicular")
        self.barras = _caixa(vt.BARRAS.items())
        self.parte_circular = campo_numero(0.0, 100.0, 100 * d.parte_circular, 0, "%")
        self.parte_circular.setToolTip("Da área frontal das barras, quanto é de barras circulares")
        dica = "Área das barras vistas de frente ÷ área do contorno. {}"
        self.indice, self.indice_topo = campo_numero(0.01, 1.0, d.indice, 3), campo_numero(0.01, 1.0, d.indice_topo, 3)
        self.indice.setToolTip(dica.format("Na torre, de uma face só, na base"))
        self.indice_topo.setToolTip(dica.format("De uma face, no topo; entre a base e o topo, linear"))
        self.planos = QSpinBox()
        self.planos.setRange(1, 50)
        self.planos.setValue(d.planos)
        self.planos.setToolTip("Reticulados iguais e paralelos, um atrás do outro (NBR 6123:2023, 8.4)")
        self.entre_planos = campo_numero(0.05, 200.0, d.entre_planos, 2, "m")
        self.secao_torre = _caixa(vt.SECOES_DA_TORRE.items())
        self.secao_torre.setToolTip("Torre retangular: use a treliça plana com dois planos, uma direção de cada vez (NBR 6123:2023, 8.5)")
        self.largura_topo = campo_numero(0.05, 100.0, d.largura_topo, 2, "m")

        self.v0 = campo_numero(20.0, 60.0, d.v0, 1, "m/s")
        self.mapa_bt = QPushButton("Escolher pelo município ou no mapa…")
        self.mapa_bt.setToolTip("Escolher a velocidade no mapa de isopletas da NBR 6123")
        self.mapa_bt.clicked.connect(self.abrir_mapa)
        self.categoria = _caixa((k, f"{k}: {t}") for k, t in DESCRICAO_CATEGORIA.items())
        self.categoria.setCurrentIndex(self.categoria.findData(d.categoria))
        self.classe = _caixa(((cv.AUTOMATICA, "Pela dimensão da fachada"), *((k, f"{k}: {t}") for k, t in DESCRICAO_CLASSE.items())))
        self.grupo_s3 = _caixa((*GRUPOS_S3, (0, "Digitar o S3")))
        self.s3 = campo_numero(0.5, 2.0, d.s3, 2)
        self.s3_por_vida = QCheckBox("S3 pela vida útil e probabilidade")
        self.s3_por_vida.setToolTip("Anexo B da NBR 6123:2023; nunca fica abaixo do S3 do grupo")
        self.vida_util = campo_numero(1.0, 1000.0, d.vida_util, 0, "anos")
        self.probabilidade = campo_numero(1.0, 99.0, 100 * d.probabilidade, 0, "%")
        self.probabilidade.setToolTip("De a velocidade básica ser passada pelo menos uma vez na vida útil")
        self.reduz_vedacao = QCheckBox("0,92·S3 nas telhas e fixações")
        self.reduz_vedacao.setToolTip("Redução que a norma permite, só para o projeto das vedações (NBR 6123:2023, Tabela 4)")
        self.relevo = _caixa(RELEVOS)
        self.encosta = campo_numero(3.0, 80.0, d.encosta_graus, 1, "°")
        self.desnivel = campo_numero(1.0, 1000.0, d.desnivel, 1, "m")
        self.distancia_topo = campo_numero(-5000.0, 5000.0, d.distancia_topo, 1, "m")
        self.distancia_topo.setToolTip("Em planta, a partir da crista: negativa na encosta, positiva além dela")

        self.aberturas = _caixa(ABERTURAS)
        self.aberturas.setObjectName("aberturasVento")
        self.face = _caixa((f, f) for f in cv.FACES)
        self.posicao = campo_numero(0.0, 1000.0, d.posicao_abertura, 2, "m")
        self.posicao.setToolTip("Do começo da face ao meio da abertura: nas laterais, a partir da frente; na frente e nos fundos, a partir da esquerda")
        self.proporcao = campo_numero(0.0, 100.0, d.proporcao, 2)
        self.proporcao.setToolTip("Área da abertura dominante dividida pela área das outras aberturas em sucção")
        self.areas = {f: campo_numero(0.0, 1e5, 1.0, 2, "m²") for f in (*cv.FACES, cv.TELHADO, cv.FACES_DA_SERRA)}
        self.cpi_max, self.cpi_min = campo_numero(-1.0, 1.0, d.cpi_max, 2), campo_numero(-1.0, 1.0, d.cpi_min, 2)
        self.ct = _caixa((v, t.capitalize()) for t, v in vo.SUPERFICIES.items())
        self.ct.setCurrentIndex(self.ct.findData(d.ct))
        self.ct.setToolTip("Nervuras transversais ao vento, para a força de atrito (NBR 6123, 6.1.5)")

        self.telha = _caixa((("", "Não calcular os parafusos"), *((t, t) for t in cv.TELHAS)))
        self.telha.setObjectName("telhaVento")
        self.telha.setCurrentIndex(self.telha.findData(d.telha))
        self.parafusos = QSpinBox()
        self.parafusos.setRange(2, 20)
        self.parafusos.setValue(d.parafusos)
        self.parafusos.setToolTip("De cada telha em cada terça ou longarina; no máximo um por onda baixa")
        self.entre_longarinas = campo_numero(0.1, 20.0, d.entre_longarinas, 2, "m")
        self.vaos_telha = QSpinBox()
        self.vaos_telha.setRange(1, 20)
        self.vaos_telha.setValue(d.vaos_telha)
        self.vaos_telha.setToolTip("Vãos seguidos que uma telha cobre sem emenda; com dois, o apoio do meio é o mais carregado")
        self.balanco_telha = campo_numero(0.0, 5.0, d.balanco_telha, 2, "m")
        self.balanco_telha.setToolTip("Quanto a telha do telhado passa da última terça, no beiral")
        self.mesa_apoio = campo_numero(0.3, 50.0, 1000 * d.mesa_apoio, 2, "mm")
        self.mesa_apoio.setToolTip("Espessura da mesa da terça ou da longarina em que o parafuso se prende")
        self.fu_apoio = campo_numero(200.0, 700.0, d.fu_apoio, 0, "MPa")
        self.fu_apoio.setToolTip("Resistência à ruptura do aço da terça ou da longarina")
        self.tracao_parafuso = campo_numero(0.0, 200.0 * self._forca_na_tela, d.tracao_parafuso * self._forca_na_tela, 3, self.u_forca)
        self.tracao_parafuso.setToolTip("Valor nominal do catálogo do parafuso; zero quando não se sabe, e o resultado diz o que falta")
        self.ensaio_telha = campo_numero(0.0, 200.0 * self._forca_na_tela, d.ensaio_telha * self._forca_na_tela, 3, self.u_forca)
        self.ensaio_telha.setToolTip("Valor nominal do ensaio do fabricante; a norma só dá a conta da chapa simples de aço")
        self.gama_vento = campo_numero(1.0, 2.0, d.gama_vento, 2)
        self.gama_vento.setToolTip("Multiplica a sucção na força do parafuso")

        self.secoes = {
            "Edificação": secao_formulario("Edificação", "⌂", (
                ("Nome", self.nome), ("Tipo", self.tipo), ("Norma", self.norma), (None, self.deitado), ("Seção", self.secao), ("Seção da barra", self.perfil),
                ("Seção da torre", self.secao_torre), ("Barras", self.barras), ("Parte circular", self.parte_circular), ("Diâmetro das barras", self.barra),
                ("Comprimento", self.comprimento),
                ("Extremos", self.extremos), ("Vão", self.largura), ("Largura no topo", self.largura_topo), ("Tramos", self.tramos),
                ("Altura até o beiral", self.altura), ("Trechos de altura", self.trechos), ("Área exposta, ϕ", self.indice),
                ("ϕ no topo", self.indice_topo), ("Planos paralelos", self.planos), ("Entre planos", self.entre_planos), ("Ângulo do cabo", self.angulo_corda), ("Cobertura", self.cobertura),
                ("Acabamento", self.superficie), ("Inclinação", self.inclinacao), ("Flecha", self.flecha), ("Platibanda", self.platibanda),
                (None, self.inclinacao_pct),
                ("Entre pórticos", self.entre_porticos), ("Entre terças", self.entre_tercas), ("Aba nas bordas", self.aba),
                ("Altura do edifício", self.altura_edificio), (None, self.queda), (None, self.obstrucao), ("Superfície", self.ct), ("Afastamento do solo", self.afastamento), (None, self.placas))),
            "Vento": secao_formulario("Vento", "≋", (
                ("V0", self.v0), (None, self.mapa_bt), ("Terreno", self.categoria), ("Classe", self.classe), ("Uso, S3", self.grupo_s3), ("S3", self.s3),
                (None, self.s3_por_vida), ("Vida útil", self.vida_util), ("Probabilidade", self.probabilidade),
                (None, self.reduz_vedacao), ("Relevo, S1", self.relevo), ("Encosta", self.encosta), ("Desnível", self.desnivel),
                ("Distância da crista", self.distancia_topo))),
            "Aberturas": secao_formulario("Pressão interna", "▯", (
                ("Aberturas", self.aberturas), ("Face", self.face), ("Posição", self.posicao), ("Proporção", self.proporcao),
                *((f, c) for f, c in self.areas.items()), ("cpi maior", self.cpi_max), ("cpi menor", self.cpi_min))),
            "Telha": secao_formulario("Telha e parafusos", "⊤", (
                ("Telha", self.telha), ("Parafusos por telha", self.parafusos), ("Vãos por telha", self.vaos_telha), ("Balanço no beiral", self.balanco_telha),
                ("Entre longarinas", self.entre_longarinas), ("Mesa do apoio", self.mesa_apoio), ("fu do apoio", self.fu_apoio),
                ("Tração do parafuso", self.tracao_parafuso), ("Telha no parafuso", self.ensaio_telha), ("Fator do vento", self.gama_vento)))}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        self.lido = QLabel()                                       # o que veio do edifício aberto, ou o que foi para ele
        self.lido.setObjectName("textoSecundario")
        self.lido.setWordWrap(True)
        self.lido.setVisible(edificio is not None)
        col.addWidget(self.lido)
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(430)

        self.estado = FaixaEstado()
        self.caso, self.cpi = QComboBox(), QComboBox()
        self.caso.setObjectName("casoVentoNaTela")
        self.caso.setMinimumWidth(260)
        self.cpi.setMinimumWidth(110)
        self.velocidade = QLabel()
        self.velocidade.setObjectName("textoSecundario")
        self.velocidade.setWordWrap(True)
        barra = QHBoxLayout()
        barra.addWidget(self.caso)
        barra.addWidget(self.cpi)
        barra.addWidget(self.velocidade, 1)
        self.croqui = CroquiVento()
        self.tabela = _tabela(COLUNAS_CASO, "tabelaPressoesVento")
        self.todos = _tabela(COLUNAS_TODOS, "tabelaTodosVento", 2)
        self.abas = QTabWidget()
        self.abas.addTab(self.tabela, "Caso escolhido")
        self.abas.addTab(self.todos, "Todos os casos")
        self.forcas = _tabela(("Caso", "Força", "Valor", "Conta"), "tabelaForcasVento", 3)
        self.abas.addTab(self.forcas, "Forças")
        self.locais = _tabela(("Onde", "Faixa", "Ce ou cpe", "cpi", "Pressão", "No parafuso", "Aproveitamento", "Bastam"), "tabelaLocaisVento")
        self.locais.horizontalHeaderItem(5).setToolTip("Força de cálculo no parafuso mais carregado; vazio quando a pressão aperta a telha no apoio")
        self.locais.horizontalHeaderItem(7).setToolTip("Parafusos por telha que bastam, a partir dos de agora")
        self.sobre_parafusos = QLabel()
        self.sobre_parafusos.setWordWrap(True)
        self.sobre_parafusos.setContentsMargins(10, 0, 10, 2)
        self.aba_telhas = QWidget()
        lt = QVBoxLayout(self.aba_telhas)
        lt.setContentsMargins(0, 6, 0, 0)
        lt.addWidget(self.sobre_parafusos)
        lt.addWidget(self.locais, 1)
        self.abas.addTab(self.aba_telhas, "Telhas e fixações")
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(84)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addLayout(barra)
        ld.addWidget(cartao(self.croqui), 3)
        ld.addWidget(self.abas, 2)
        ld.addWidget(self.avisos)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([440, 1060])

        cabecalho = CabecalhoFerramenta("Calculadora de vento")
        for texto, dica, funcao in (("Abrir…", "Abrir um cálculo gravado", self.abrir), ("Salvar…", "Gravar os dados deste cálculo num arquivo", self.salvar)):
            botao = QPushButton(texto)
            botao.setToolTip(dica)
            botao.clicked.connect(lambda _marcado=False, funcao=funcao: funcao())
            cabecalho.adicionar_acao(botao)
        if edificio is not None:                                   # VN.6
            for texto, dica, funcao in (("Ler do edifício", "Traz o telhado, os pórticos e o vento do edifício aberto", self.ler_do_edificio),
                                        ("Levar ao edifício…", "Grava V0, S1, terreno, S3, classe e pressão interna no edifício aberto", self.levar_ao_edificio)):
                botao = QPushButton(texto)
                botao.setToolTip(dica)
                botao.clicked.connect(lambda _marcado=False, funcao=funcao: funcao())
                cabecalho.adicionar_acao(botao)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de vento", nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado, não vinculado ao modelo · NBR 6123:2023, salvo outra norma escolhida" if edificio is None else
                               "Só entra no edifício com «Levar ao edifício» · NBR 6123:2023, salvo outra norma escolhida",
                               f"m · {self.u_forca} · {self.u_pressao}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        for w in entrada.findChildren(QDoubleSpinBox) + entrada.findChildren(QSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.caso.currentIndexChanged.connect(self._mostrar_caso)
        self.cpi.currentIndexChanged.connect(self._mostrar_cpi)
        self._entrada_mudou()
        if edificio is not None:
            self.ler_do_edificio(calcular=False)
        if calcular_ao_abrir:
            self.calcular()

    # --- entrada -----------------------------------------------------------------------------------------------------
    def ler_do_edificio(self, calcular: bool = True) -> bool:
        e = self._edificio()
        if e is None:
            self.lido.setText("⚠ Não há edifício metálico aberto.")
            return False
        dados, telhado, avisos = ve.dados_do_edificio(e)
        tela = self.dados()                                                # o edifício não informa a telha: fica a da tela
        dados = replace(dados, **{nome: getattr(tela, nome) for nome in cv.DA_TELHA})
        try:
            self.definir_dados(dados)
        except ValueError as erro:
            self._leu = False
            self.lido.setText(f"⚠ O edifício {e.nome} não foi lido: {erro}. Os valores abaixo não são os dele.")
            return False
        self._leu = True
        self.lido.setText("\n".join([f"{e.nome}: {telhado or 'só os dados de vento'}.", *avisos]))
        if calcular:
            self.calcular()
        return True

    def levar_ao_edificio(self) -> bool:
        e = self._edificio()
        if e is None:
            self.lido.setText("⚠ Não há edifício metálico aberto.")
            return False
        if not self._leu:
            self.lido.setText(f"⚠ Nada foi levado: o edifício {e.nome} não foi lido. Corrija o valor em Dados do edifício e use «Ler do edifício».")
            return False
        if not self.calcular():
            return False
        try:
            novo, mudancas, avisos = ve.vento_novo(e.vento, self.resultado)
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}.")
            return False
        if not mudancas:
            self.lido.setText(f"{e.nome} já está com estes dados de vento.")
            return False
        if DialogoLevar(e.nome, mudancas, avisos, self).exec() != QDialog.DialogCode.Accepted:
            return False
        if not self._levar(novo):
            self.lido.setText(f"⚠ {e.nome} não mudou: o projeto não aceita edição agora.")
            return False
        self.lido.setText(f"{e.nome} recebeu os dados de vento. Processe de novo para atualizar os esforços.")
        return True

    def _por_s3(self, s3: float) -> None:
        grupo = next((g for g, s in cv.S3_GRUPOS.items() if abs(s - s3) < 1e-6), 0)
        self.grupo_s3.setCurrentIndex(self.grupo_s3.findData(grupo))
        self.s3.setValue(s3)

    # --- arquivo -----------------------------------------------------------------------------------------------------
    def salvar(self, caminho: str | None = None) -> str | None:
        if caminho is None:
            caminho, _filtro = QFileDialog.getSaveFileName(self, "Salvar o cálculo de vento", f"{self.dados().nome}.vento.json", FILTRO_ARQUIVO)
            if not caminho:
                return None
        if not caminho.endswith(".json"):
            caminho += ".vento.json"
        try:
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write(cv.para_texto(self.dados()))
        except OSError as erro:
            self.erro.setText(f"⚠ Não foi possível gravar o arquivo: {erro.strerror}.")
            return None
        self.erro.setText("")
        return caminho

    def abrir(self, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _filtro = QFileDialog.getOpenFileName(self, "Abrir um cálculo de vento", "", FILTRO_ARQUIVO)
            if not caminho:
                return False
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                self.definir_dados(cv.de_texto(arquivo.read()))
        except (OSError, ValueError) as erro:
            texto = erro.strerror if isinstance(erro, OSError) else str(erro)
            self.erro.setText(f"⚠ Não foi possível abrir: {texto}.")
            return False
        self.calcular()
        return True

    def _campos(self) -> dict[str, QWidget]:
        """O campo da tela de cada dado; ficam de fora o nome, o S3 do grupo, as áreas e os de outra unidade."""
        return {"tipo": self.tipo, "norma": self.norma, "comprimento": self.comprimento, "largura": self.largura, "altura": self.altura, "inclinacao": self.inclinacao,
                "flecha": self.flecha, "platibanda": self.platibanda, "tramos": self.tramos, "entre_porticos": self.entre_porticos,
                "entre_tercas": self.entre_tercas, "obstrucao": self.obstrucao, "aba": self.aba, "altura_edificio": self.altura_edificio,
                "queda_para_o_edificio": self.queda, "afastamento": self.afastamento, "placas_nas_pontas": self.placas, "v0": self.v0,
                "relevo": self.relevo, "encosta_graus": self.encosta, "desnivel": self.desnivel, "distancia_topo": self.distancia_topo,
                "categoria": self.categoria, "classe": self.classe, "s3_por_vida": self.s3_por_vida, "vida_util": self.vida_util,
                "reduz_vedacao": self.reduz_vedacao, "aberturas": self.aberturas, "face_dominante": self.face, "posicao_abertura": self.posicao,
                "proporcao": self.proporcao, "cpi_max": self.cpi_max, "cpi_min": self.cpi_min, "ct": self.ct,
                "eixo_horizontal": self.deitado, "extremos": self.extremos, "cobertura": self.cobertura, "superficie": self.superficie,
                "secao": self.secao, "trechos": self.trechos, "perfil": self.perfil, "angulo_corda": self.angulo_corda, "barras": self.barras,
                "indice": self.indice, "indice_topo": self.indice_topo, "planos": self.planos, "entre_planos": self.entre_planos,
                "secao_torre": self.secao_torre, "largura_topo": self.largura_topo, "telha": self.telha, "parafusos": self.parafusos,
                "entre_longarinas": self.entre_longarinas, "vaos_telha": self.vaos_telha, "balanco_telha": self.balanco_telha,
                "fu_apoio": self.fu_apoio, "gama_vento": self.gama_vento}

    def _em_outra_unidade(self) -> dict[str, tuple[QDoubleSpinBox, float]]:
        """Dado → (campo, quantas unidades da tela valem uma do dado)."""
        return {"probabilidade": (self.probabilidade, 100.0), "parte_circular": (self.parte_circular, 100.0), "barra": (self.barra, 1000.0),
                "mesa_apoio": (self.mesa_apoio, 1000.0), "tracao_parafuso": (self.tracao_parafuso, self._forca_na_tela), "ensaio_telha": (self.ensaio_telha, self._forca_na_tela)}

    def definir_dados(self, d: cv.DadosVento) -> None:
        campos = self._campos()
        com_faixa = [(n, w, getattr(d, n)) for n, w in campos.items() if isinstance(w, QDoubleSpinBox | QSpinBox)]
        com_faixa += [("s3", self.s3, d.s3), *((n, w, k * getattr(d, n)) for n, (w, k) in self._em_outra_unidade().items()), *((f, w, d.areas[f]) for f, w in self.areas.items())]
        ruins = [n for n, w in campos.items() if isinstance(w, QComboBox) and w.findData(getattr(d, n)) < 0]
        ruins += [n for n, w, valor in com_faixa if not w.minimum() - 1e-6 <= valor <= w.maximum() + 1e-6]
        if ruins:                                               # antes de mudar a tela
            raise ValueError(f"valor fora da faixa em {', '.join(ruins)}")
        for nome, w in campos.items():
            valor = getattr(d, nome)
            if isinstance(w, QComboBox):
                w.setCurrentIndex(w.findData(valor))
            elif isinstance(w, QCheckBox):
                w.setChecked(valor)
            else:
                w.setValue(valor)
        self.nome.setText(d.nome)
        self._por_s3(d.s3)
        for nome, (w, k) in self._em_outra_unidade().items():
            w.setValue(k * getattr(d, nome))
        for face, w in self.areas.items():
            w.setValue(d.areas[face])

    def abrir_mapa(self) -> None:
        try:
            dialogo = DialogoMapa(ler_mapa(), self)
        except (OSError, MapaInvalido) as erro:
            self.erro.setText(f"⚠ Mapa de isopletas indisponível: {erro}")
            return
        if dialogo.exec() == QDialog.DialogCode.Accepted and dialogo.v0:
            self.v0.setValue(dialogo.v0)

    def _campo_visivel(self, campo: QWidget, visivel: bool) -> None:
        form = campo.parentWidget().layout()
        for lay in [form] + [form.itemAt(i).layout() for i in range(form.count())]:
            if lay is not None and hasattr(lay, "setRowVisible") and lay.indexOf(campo) >= 0:
                lay.setRowVisible(campo, visivel)
                return

    def _entrada_mudou(self, *_args) -> None:
        tipo, muro = self.tipo.currentData(), self.tipo.currentData() == cv.MURO
        fechada, isolada = tipo in cv.FECHADAS, tipo in cv.ISOLADAS
        cilindro, corpo, cupula = tipo == cv.CILINDRO, tipo == cv.CORPO, tipo == cv.CUPULA
        redonda = cilindro or corpo or cupula
        barra, reticulado, torre = tipo == cv.BARRA, tipo == cv.RETICULADO, tipo == cv.TORRE
        aberta, fio = tipo in cv.ABERTAS, barra and self.perfil.currentData() in vt.FIOS
        com_tubos = (reticulado or torre) and self.barras.currentData() != vt.PLANAS
        sem_telhado = redonda or aberta or muro
        deitado, em_pe = (cilindro or corpo) and self.deitado.isChecked(), (cilindro or corpo) and not self.deitado.isChecked()
        com_cobertura = cilindro and em_pe and self.cobertura.currentData() != cv.TOPO_ABERTO
        self.aberturas.setItemText(self.aberturas.findData(cv.QUATRO), "Permeabilidade igual no contorno" if redonda else dict(ABERTURAS)[cv.QUATRO])
        for k in range(self.aberturas.count()):                                      # as de parede plana não servem ao cilindro
            self.aberturas.model().item(k).setEnabled(not redonda or self.aberturas.itemData(k) in cv.ABERTURAS_REDONDAS)
        if redonda and self.aberturas.currentData() not in cv.ABERTURAS_REDONDAS:
            self.aberturas.setCurrentIndex(self.aberturas.findData(cv.QUATRO))                                # chama este método de novo
            return
        normas = cv.NORMAS_DO_TIPO.get(tipo, (cv.vne.NBR,))
        for k in range(self.norma.count()):
            self.norma.view().setRowHidden(k, self.norma.itemData(k) not in normas)
            self.norma.model().item(k).setEnabled(self.norma.itemData(k) in normas)
        if self.norma.currentData() not in normas:
            self.norma.setCurrentIndex(self.norma.findData(cv.vne.NBR))                                       # chama este método de novo
            return
        relevo = self.relevo.currentData() in (cv.TALUDE, cv.MORRO)
        telha = self.telha.currentData()
        ab = self.aberturas.currentData()
        for campo, visivel in ((self.largura, not muro and not barra and not reticulado), (self.tramos, tipo in cv.MULTIPLOS), (self.inclinacao, not sem_telhado and tipo != cv.ARCO),
                               (self.flecha, tipo == cv.ARCO or cupula or com_cobertura), (self.platibanda, tipo in cv.COM_PLATIBANDA), (self.inclinacao_pct, not muro),
                               (self.comprimento, not redonda and not torre or deitado), (self.altura, not cupula and not deitado and not barra), (self.deitado, cilindro or corpo or barra),
                               (self.secao, corpo), (self.extremos, deitado or barra and not fio), (self.cobertura, cilindro and em_pe), (self.superficie, cilindro),
                               (self.trechos, em_pe or torre), (self.perfil, barra), (self.barra, barra or com_tubos), (self.angulo_corda, fio), (self.barras, reticulado or torre),
                               (self.parte_circular, com_tubos and self.barras.currentData() == vt.MISTAS), (self.indice, reticulado or torre), (self.indice_topo, torre),
                               (self.planos, reticulado), (self.entre_planos, reticulado and self.planos.value() > 1), (self.secao_torre, torre), (self.largura_topo, torre),
                               (self.entre_porticos, not sem_telhado), (self.entre_tercas, not sem_telhado), (self.aba, isolada),
                               (self.altura_edificio, tipo == cv.MARQUISE), (self.queda, tipo == cv.MARQUISE), (self.norma, len(normas) > 1), (self.classe, self.norma.currentData() == cv.vne.NBR), (self.obstrucao, isolada and tipo != cv.MARQUISE),
                               (self.vida_util, self.s3_por_vida.isChecked()), (self.probabilidade, self.s3_por_vida.isChecked()), (self.ct, fechada), (self.afastamento, muro or cilindro or corpo or aberta), (self.placas, muro),
                               (self.reduz_vedacao, not muro and not corpo and not aberta), (self.encosta, relevo), (self.desnivel, relevo), (self.distancia_topo, relevo),
                               *((c, bool(telha)) for c in (self.parafusos, self.vaos_telha, self.balanco_telha, self.mesa_apoio, self.fu_apoio, self.tracao_parafuso, self.gama_vento)),
                               (self.entre_longarinas, bool(telha) and fechada), (self.ensaio_telha, bool(telha) and cv.TELHAS[telha][0].linha == pt.pr.TERMICA),
                               (self.face, ab == cv.DOMINANTE), (self.posicao, ab == cv.DOMINANTE), (self.proporcao, ab == cv.DOMINANTE),
                               (self.cpi_max, ab == cv.DIGITADO), (self.cpi_min, ab == cv.DIGITADO), *((c, ab == cv.AREAS and (f != cv.FACES_DA_SERRA or tipo in (cv.SERRA_60, cv.SERRA_VERTICAL))) for f, c in self.areas.items())):
            self._campo_visivel(campo, visivel)
        self.secoes["Aberturas"].setVisible(fechada or cupula or deitado and cilindro or com_cobertura)
        self.secoes["Telha"].setVisible(fechada or isolada)
        self._rotular(self.flecha, "Altura da cobertura" if cilindro else "Flecha")
        self._rotular(self.afastamento, "Altura do vão livre" if redonda else "Altura da base" if aberta else "Afastamento do solo")
        self._rotular(self.barra, "Dimensão c" if barra and self.perfil.currentData() in vt.PERFIS else "Diâmetro" if barra else "Diâmetro das barras")
        self._rotular(self.indice, "ϕ na base" if torre else "Área exposta, ϕ")
        self._rotular(self.largura, "Largura na base" if torre else "Diâmetro" if cilindro or cupula else "Dimensão ℓ1" if corpo else "Vão de cada tramo" if tipo in cv.MULTIPLOS else "Balanço" if tipo == cv.MARQUISE else "Profundidade" if isolada else "Vão")
        self._rotular(self.altura, "Altura" if muro or corpo or aberta else "Altura da parede" if cilindro else "Altura livre" if isolada else "Altura até o beiral")
        grupo = self.grupo_s3.currentData()
        self.s3.setEnabled(grupo == 0)
        if grupo:
            self.s3.blockSignals(True)
            self.s3.setValue(cv.S3_GRUPOS[grupo])
            self.s3.blockSignals(False)
        d = self.dados()
        curva = d.flecha > 0 and (d.tipo in (cv.ARCO, cv.CUPULA) or com_cobertura and d.cobertura == cv.TOPO_CUPULA)
        forma = (f"raio de {un.formatar_numero(vo.raio_do_arco(d.largura, d.flecha), 2)} m" if curva else
                 f"{un.formatar_numero(200 * d.flecha / d.largura, 1)} %" if com_cobertura else "" if redonda or aberta or d.tipo == cv.ARCO else
                 f"{un.formatar_numero(100 * d.tg, 1)} %")
        self.inclinacao_pct.setText(f"{forma}{' · ' if forma else ''}topo a {un.formatar_numero(d.altura_total, 2)} m do terreno")
        self.croqui.definir(d)
        marcar_desatualizado(self.estado)

    def _rotular(self, campo: QWidget, texto: str) -> None:
        for lay in campo.parentWidget().findChildren(QLabel):
            if lay.buddy() is campo:
                lay.setText(texto)

    def dados(self) -> cv.DadosVento:
        valores = {nome: w.currentData() if isinstance(w, QComboBox) else w.isChecked() if isinstance(w, QCheckBox) else w.value()
                   for nome, w in self._campos().items()}
        return cv.DadosVento(nome=self.nome.text().strip() or "Vento", s3=self.s3.value(), **{n: w.value() / k for n, (w, k) in self._em_outra_unidade().items()},
                             areas={f: c.value() for f, c in self.areas.items()}, **valores)

    # --- resultado ---------------------------------------------------------------------------------------------------
    def calcular(self) -> bool:
        try:
            r = cv.calcular(self.dados())
        except ValueError as erro:
            texto = str(erro)
            self.erro.setText(f"⚠ {texto[:1].upper()}{texto[1:]}.")
            self.estado.definir(FALHA, texto)
            self.resultado = None
            self.caso.clear()
            for t in (self.tabela, self.todos, self.forcas, self.locais):
                t.setRowCount(0)
            self.velocidade.clear()
            self.sobre_parafusos.clear()
            self.avisos.clear()
            self.croqui.definir(self.dados())
            return False
        self.erro.setText("")
        self.resultado = r
        antes = self.caso.currentText()
        self.caso.blockSignals(True)
        self.caso.clear()
        for i in r.incidencias:
            self.caso.addItem(i.nome)
        escolhido = self.caso.findText(antes)
        if escolhido < 0:                                       # o vento no vão costuma mandar no pórtico
            escolhido = max(self.caso.findText("Vento a 90°"), 0)
        self.caso.setCurrentIndex(escolhido)
        self.caso.blockSignals(False)
        isolada = not self._tem_cpi()
        for t, k in ((self.tabela, 1), (self.todos, 3)):
            for j in (k + 1, k + 2):
                t.setColumnHidden(j, isolada)
            t.setHorizontalHeaderItem(k, QTableWidgetItem("Coeficiente" if isolada else "cpe" if r.dados.tipo in cv.REDONDAS else "Ce"))
            t.setHorizontalHeaderItem(k + 2, QTableWidgetItem("cpe − cpi" if r.dados.tipo in cv.REDONDAS else "Ce − cpi"))
            for j in (k + 4, k + 5):
                t.setColumnHidden(j, r.dados.tipo not in (*cv.FECHADAS, *cv.ISOLADAS))
        _preencher(self.todos, [(i.nome, self._pressao(i.velocidade.q), *linha) for i in r.incidencias for cpi in i.cpis for linha in self._linhas(i, cpi)])
        _preencher(self.forcas, [(i.nome, f.nome, self._forca(f), f.conta) for i in r.incidencias for f in i.forcas])
        self._mostrar_telhas()
        self.abas.setTabVisible(self.abas.indexOf(self.aba_telhas), bool(r.locais))
        com_pressoes = any(i.zonas for i in r.incidencias)
        for t in (self.tabela, self.todos):
            self.abas.setTabVisible(self.abas.indexOf(t), com_pressoes)
        if not com_pressoes:
            self.abas.setCurrentWidget(self.forcas)
        self.avisos.clear()
        for a in r.avisos or ("Sem avisos.",):
            self.avisos.addItem(a)
        self.estado.definir(ATUALIZADO, f"{cv.TIPOS[r.dados.tipo]} · {cv.vne.NORMAS[r.dados.norma_usada] + ' · ' if len(cv.NORMAS_DO_TIPO.get(r.dados.tipo, ())) > 1 else ''}{len(r.incidencias)} {'caso' if len(r.incidencias) == 1 else 'casos'} de vento")
        self._mostrar_caso()
        return True

    def _mostrar_telhas(self) -> None:
        r = self.resultado
        contas = [cv.no_parafuso(r.dados, l) for l in r.locais]
        com = cv.com_parafusos(r.dados)
        sem_ensaio = com and cv.telha_de(r.dados).produto.linha == pt.pr.TERMICA and not r.dados.ensaio_telha          # não se sabe quantos bastam
        linhas = []
        for l, x in zip(r.locais, contas):
            puxa = x is not None and x.forca > 0.0
            linhas.append((l.nome, l.faixa, _sinal(l.cpe), _sinal(l.cpi), self._pressao(l.pressao), self._no_parafuso(x.forca) if puxa else "",
                           f"{un.formatar_numero(100 * x.aproveitamento, 0)} %" if puxa else "", "" if not puxa or sem_ensaio else str(x.bastam) if x.bastam else "Não bastam"))
        _preencher(self.locais, linhas)
        for k in (5, 6, 7):
            self.locais.setColumnHidden(k, not com)
        for i, x in enumerate(contas):
            if x is not None and x.aproveitamento > 1.0 + 1e-9:
                for k in (5, 6, 7):
                    self.locais.item(i, k).setForeground(QColor(tema.tokens()["vermelho"]))
        self.sobre_parafusos.setVisible(com)
        piores = [(x, l) for x, l in zip(contas, r.locais) if x is not None]
        self.sobre_parafusos.setText(self._texto_dos_parafusos(*max(piores, key=lambda p: p[0].aproveitamento), [x.bastam for x, _l in piores]) if com and piores else "")

    def _no_parafuso(self, forca: float) -> str:
        return f"{_valor(un.de_interna(forca, 'forca', self.u_forca), 3)} {self.u_forca}"

    def _texto_dos_parafusos(self, pior: pt.NoParafuso, onde: cv.Local, bastam) -> str:
        d = self.resultado.dados
        resistencias, falta = pt.resistencias_da(cv.telha_de(d))
        manda = resistencias[0]
        passa = pior.aproveitamento <= 1.0 + 1e-9
        titulo = "Incompleta" if passa and falta else "Atende" if passa else "Não atende"
        frase = f"{titulo}: {un.formatar_numero(100 * pior.aproveitamento, 0)} % em «{onde.nome}»"
        if not passa:
            frase += f"; {pt.conselho(None if None in bastam else max(bastam), manda.nome)}"
        linhas = [f"{frase}.", f"{'Das resistências conhecidas, a menor é de' if falta else 'Cada parafuso resiste a'} {self._no_parafuso(manda.rd)} de cálculo: {manda.nome[:1].lower()}{manda.nome[1:]} "
                  f"({'ensaio' if manda.item == 'ensaio' else f'NBR 14762:2010, {manda.item}'}). Vento vezes {un.formatar_numero(d.gama_vento, 2)}, sem descontar o peso da telha."]
        ondas = cv.telha_de(d).ondas
        if d.parafusos > ondas:
            linhas.append(f"A telha tem {ondas} ondas baixas: a conta é com {ondas} parafusos, um em cada uma.")
        if falta:
            linhas.append(f"Falta {', e '.join(falta)}.")
        return "\n".join(linhas)

    def _tem_cpi(self) -> bool:
        return self.resultado is not None and self.resultado.dados.tipo in (*cv.FECHADAS, *cv.REDONDAS)

    def _casas(self) -> int:
        return 3 if self.u_forca == "tf" else 2

    def _pressao(self, v: float) -> str:
        return f"{_valor(un.de_interna(v, 'pressao', self.u_pressao), self._casas())} {self.u_pressao}"

    def _forca(self, f: cv.Forca) -> str:
        a_mais = 1 if self.resultado.dados.tipo == cv.BARRA else 0                    # as forças de uma barra são pequenas
        grandeza, unidade, casas = (("momento", self.u_momento, 2) if f.momento else
                                    ("forca_por_comprimento", self.u_linear, self._casas()) if f.por_metro else ("forca", self.u_forca, 2))
        return f"{_valor(un.de_interna(f.valor, grandeza, unidade), casas + a_mais)} {unidade}"

    def _linhas(self, i: cv.Incidencia, cpi: float) -> list[tuple[str, ...]]:
        d = self.resultado.dados

        def linear(v: float) -> str:
            return f"{_valor(un.de_interna(v, 'forca_por_comprimento', self.u_linear), self._casas())} {self.u_linear}"
        saida = []
        for z in i.zonas:
            for ce, onde in ((z.ce, ""),) if z.ce_fim is None else ((z.ce, " (borda alta)"), (z.ce_fim, " (borda baixa)")):
                p = (ce - cpi) * i.velocidade.q
                saida.append((z.nome + onde, _sinal(ce), _sinal(cpi), _sinal(ce - cpi), self._pressao(p), linear(p * d.entre_porticos),
                              linear((p if z.ce_terca is None else (z.ce_terca - cpi) * i.velocidade.q) * d.entre_tercas) if z.face == cv.TELHADO else ""))
        return saida

    def _incidencia(self) -> cv.Incidencia | None:
        k = self.caso.currentIndex()
        return self.resultado.incidencias[k] if self.resultado is not None and 0 <= k < len(self.resultado.incidencias) else None

    def _mostrar_caso(self, *_args) -> None:
        i = self._incidencia()
        if i is None:
            return
        self.cpi.blockSignals(True)
        self.cpi.clear()
        for c in i.cpis:
            self.cpi.addItem(f"cpi {_sinal(c)}", c)
        self.cpi.blockSignals(False)
        self.cpi.setVisible(self._tem_cpi())
        self.cpi.setEnabled(len(i.cpis) > 1)
        v, n = i.velocidade, un.formatar_numero
        texto = (f"S1 {n(v.s1, 2)} · S2 {n(v.s2, 3)} (classe {v.classe}, z = {n(v.z, 2)} m) · S3 {n(v.s3, 2)} · Vk {n(v.vk, 1)} m/s · "
                 f"q {self._pressao(v.q)}")
        if v.classe == cv.DO_EUROCODE:
            texto = f"S1 {n(v.s1, 2)} · S3 {n(v.s3, 2)} · z = {n(v.z, 2)} m · pressão de pico do Eurocode {self._pressao(v.q)}, a de uma rajada de {n(v.vk, 1)} m/s"
        self.velocidade.setText(texto + (f"\ncpi: {i.origem_cpi}" if self._tem_cpi() else ""))
        self._mostrar_cpi()

    def _mostrar_cpi(self, *_args) -> None:
        i = self._incidencia()
        if i is None:
            return
        cpi = self.cpi.currentData() or 0.0
        _preencher(self.tabela, self._linhas(i, cpi))
        self.croqui.definir(self.resultado.dados, i, cpi)
