"""Janela principal do Estructo: shell do Conceito A (B.2).

Barra superior azul-marinho, etapas (Projeto … BIM) na faixa logo abaixo, ribbon, painel
Edifícios (árvore) e Itens da pasta (produtos da pasta, como no TQS) à esquerda; no centro, a aba
Início com a vista principal e uma aba por editor aberto (ADR-0003 rev. 2);
Propriedades à direita, Ocorrências/Processamento/Comandos embaixo e barra de estado.
Desde 07/11/2026 (ADR-0003 rev. 1) a vista principal mostra o item escolhido na árvore e o clique
nela abre o modelador ou o editor gráfico.
Enquanto não há cálculo, nada aqui mostra resultado de engenharia: as vistas estão vazias e
identificadas como "em construção".
"""
from __future__ import annotations

import copy
import math
import re
import sqlite3
from datetime import date
from pathlib import Path

from PySide6.QtCore import QModelIndex, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence, QPainter, QShortcut, QStandardItem, QStandardItemModel, QUndoStack
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox, QComboBox, QCompleter, QDockWidget, QFrame, QHBoxLayout, QHeaderView, QLabel, QSizePolicy, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QDialog, QFileDialog, QInputDialog, QMessageBox,
    QStackedWidget, QTabBar, QTabWidget, QToolBar, QToolButton, QTreeView, QVBoxLayout, QWidget,
)

import shiboken6

import estructo
from estructo import funcionalidades as fn
from estructo import versao as versao_programa
from estructo.modelo import ERRO, Projeto, validar
from estructo.modelo import arquivo as arquivo_projeto
from estructo.modelo import arquivo_provisorio
from estructo.modelo.emissao import da_planta
from estructo.planta import elemento_da_dimensao as pl_elemento_da_dimensao
from estructo.planta import marca_nivel_do_id as pl_marca_nivel_do_id
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.barra_opcoes import INSERCAO_PILAR, OPCOES_DO_COMANDO, REFERENCIAS_VIGA, BarraOpcoes
from estructo_ui.busca import Resultado, buscar
from estructo_ui.comandos import ATALHOS_DAS_VISTAS, RegistroComandos
from estructo_ui.desfazer import AlterarValor, Avisar, ComandoDominio, TrocarEstado
from estructo_ui.teclas_globais import vigiar_verificacao
from estructo_ui.janelas import elementos as jel
from estructo_ui import volumetria as vol_ui
from estructo_ui.inspector import Inspector
from estructo_ui.navegador import (
    ANOTACOES, COMPATIBILIZACAO, EDITOR_ARMADURAS, EDITOR_FOLHAS, LISTA_EMISSAO, PASTAS_DE_REVISAO, PASTAS_DO_EDIFICIO, PASTAS_DO_PAVIMENTO, Alvo, EditorEmConstrucao, PainelItens,
    VistaPrincipal, alvo_do_item, disciplina_do_alvo, etapa_da_pasta, produtos_da_pasta,
)
from estructo.modelo import biblioteca
from estructo.modelo.comandos import ComandoRecusado, Historico, criar
from estructo.modelo.comandos import so_anotacao as so_anotacao_dif
from estructo import planta as pl
from estructo.modelo import elementos as el
from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca, SubstituirPorBiblioteca
from estructo_ui import preferencias as pref
from estructo_ui.janelas.camadas import JanelaCamadas
from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
from estructo_ui.janelas.criterios import JanelaCriterios, SubstituirCriterios
from estructo_ui.janelas.durabilidade import JanelaDurabilidade, SubstituirDurabilidade
from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades, SubstituirFuncionalidades
from estructo_ui.janelas.edificio import AdicionarEdificio, JanelaEdificio, SubstituirEdificio
from estructo_ui.janelas.materiais import JanelaMateriais, SubstituirMateriais
from estructo_ui.janelas.secoes import JanelaSecoes, SubstituirSecoes
from estructo_ui.janelas.projeto import DESCRICAO_PROJETO, AssistenteNovoProjeto, atributos_do_projeto
from estructo_ui.ribbon import ABAS, COMANDO_MODIFICAR, CONTEXTO_DO_COMANDO, ETAPAS, Ribbon, etapa

# capturas (pedido de 11/11/2026; J.19, pedido de 19h22: os modos do AutoCAD): ícone de cada modo, os que têm botão na
# barra de estado (os demais ficam na lista e na caixa de configuração) e os ligados de fábrica
from estructo_ui.capturas_comuns import (  # noqa: E402,F401 — os mesmos modos no editor de armaduras
    CAPTURAS_NA_BARRA, CAPTURAS_PADRAO, ICONES_CAPTURA, NOMES_CAPTURA,
)
LINHAS_DICA = 1                     # dica da barra de comando numa linha (21/11/2026; antes 3, pedido de 11/11)
# J.3g: formas temporárias da aba Desenho (comando da planta → nome na barra de estado)
FORMAS_DESENHO = {"polilinha": ("Polilinha", "clique os vértices; clicar no primeiro fecha (Esc encerra)"),
                  "retangulo": ("Retângulo", "clique dois cantos opostos (ou digite @dx;dy)"),
                  "poligono": ("Polígono", "clique o centro e um vértice"),
                  "circulo": ("Círculo", "clique o centro e um ponto da circunferência (ou digite o raio)"),
                  "arco": ("Arco", "clique o início, um ponto do arco e o fim"),
                  "elipse": ("Elipse", "clique o centro, a ponta do primeiro eixo e o outro semi-eixo (clique ou digite)")}
# J.3h: texto e símbolos gravados da aba Desenho (comando da planta → nome e dica na barra de estado)
ANOTACOES_DESENHO = {"texto": ("Texto", "clique o ponto de inserção (canto de baixo à esquerda)"),
                     "detalhes_tipicos": ("Detalhe típico", "clique o ponto de inserção (canto de baixo à esquerda do detalhe)"),
                     "nivel": ("Nível em planta", "clique o ponto do símbolo"),
                     "nivel_vista": ("Nível em vista", "clique o ponto do nível (ponta do triângulo)"),
                     "inclinacao": ("Inclinação", "clique o início e o fim da seta (a ponta indica a descida)"),
                     "nota": ("Nota", "clique o canto de baixo à esquerda da caixa"),
                     "eixo": ("Eixo inclinado", "clique o início e o fim do eixo (o nome segue o último); o grip das "
                              "pontas é livre"),
                     # pedido de 11/11/2026 09h04: o grip dos eixos horizontal e vertical anda só na direção do eixo
                     "eixo_horizontal": ("Eixo horizontal", "clique o início e o fim do eixo: o fim fica na mesma altura "
                                         "(o nome segue o último)"),
                     "eixo_vertical": ("Eixo vertical", "clique o início e o fim do eixo: o fim fica no mesmo "
                                       "alinhamento (o nome segue o último)"),
                     "nivel_laje": ("Nível da laje", "clique dentro da laje onde vai a marca de nível"),
                     "furo_viga": ("Furo em viga", "clique na viga, no centro do furo"),
                     # fatia 1 da frente de cargas (22/11/2026, D-461)
                     "carga_pontual": ("Carga pontual", "clique no ponto da carga (pilar, viga ou laje); a janela pede "
                                       "FX, FY, FZ, MX e MY"),
                     "impacto_pilar": ("Impacto em pilar", "clique no pilar do estacionamento; a janela pede a proteção, a "
                                       "distância à via e a direção do tráfego (NBR 6120, Tabela 14)"),
                     "parede_laje": ("Parede sobre laje", "clique os vértices da parede sobre a laje e Enter; a janela pede "
                                     "o tipo e a altura (ou o valor)"),
                     "carga_viga": ("Carga em trecho de viga", "clique no início e no fim do trecho, sobre a viga; a "
                                    "janela pede a parede ou o valor"),
                     "carga_regiao": ("Carga em região da laje", "clique os vértices da região dentro da laje e Enter; "
                                      "a janela pede o valor por área (D-468)"),
                     "adicional_laje": ("Adicional em laje", "clique dentro da laje; a janela pede o valor por área, "
                                        "que vale na laje inteira (D-468)"),
                     "reservatorio": ("Reservatório", "clique no centro da caixa d'água; a janela pede o modelo "
                                      "(lista Fortlev) ou as dimensões (D-470)"),
                     "cobertura": ("Carga de cobertura", "clique em dois cantos opostos do retângulo da cobertura; a "
                                   "janela pede o tipo de telhado (D-464)"),
                     "dividir_viga": ("Dividir viga", "clique na viga, no ponto do corte"),
                     "viga_viga": ("Viga × viga", "clique perto da ponta da viga 1 e depois perto da viga 2: as pontas "
                                   "vão até o cruzamento dos eixos"),
                     "ajustar_face": ("Ajustar face", "clique perto da face da viga que vai andar e, depois, perto da "
                                      "face do pilar ou da viga de referência"),
                     "titulo_planta": ("Título da planta", "clique o ponto do título (a escala vai embaixo)"),
                     "nuvem": ("Nuvem de revisão", "clique dois cantos opostos da nuvem"),
                     "hachura": ("Hachura por contorno", "clique os vértices e Enter, C ou o primeiro vértice "
                                 "fecham (dois cantos e Enter: retângulo); abre o modo fôrmas (Ctrl+P)"),
                     "hachura_retangulo": ("Hachura retangular", "clique o primeiro canto; o canto oposto acompanha o "
                                           "cursor até o segundo clique; abre o modo fôrmas (Ctrl+P)"),
                     "chamada": ("Texto com chamada", "clique a ponta da chamada e depois onde vai o texto"),
                     "tag": ("Tag", "clique a ponta da chamada e depois o centro da tag"),
                     # cotas (pedidos de 11/11/2026 00h28 a 00h32)
                     "cota_linear": ("Cota linear", "clique os dois pontos e depois a posição da linha de cota (acima "
                                     "ou abaixo dá cota horizontal; ao lado, vertical)"),
                     "cota_alinhada": ("Cota alinhada", "clique os dois pontos e depois a posição da linha de cota, "
                                       "paralela aos pontos"),
                     "cota_continua": ("Cota contínua", "clique os dois pontos e a posição da primeira cota; cada "
                                       "clique seguinte cota do último ponto até ele na mesma linha; Enter conclui"),
                     "cota_angular": ("Cota angular", "clique o vértice, um ponto de cada lado e a posição do arco"),
                     "cota_arco": ("Comprimento de arco", "clique o início, um ponto no meio e o fim do arco, e "
                                   "depois a posição da cota"),
                     "cota_raio": ("Cota de raio", "clique o centro e um ponto da circunferência"),
                     "cota_diametro": ("Cota de diâmetro", "clique o centro e um ponto da circunferência")}
ANOTACOES_DESENHO.update(vol_ui.DICAS)          # N.2: sólidos de volumetria


class MarcaNivelLaje:
    """Marca de nível escolhida na planta (10/11/2026): não é elemento do modelo, é desenho da laje."""

    def __init__(self, laje, indice: int) -> None:
        self.laje, self.indice = laje, indice
        self.nome = f"Nível de {laje.nome}"


class JustapostasLaje:
    """P.14e: grupo de vigotas justapostas escolhido na planta (vive dentro da laje, não na árvore)."""

    def __init__(self, laje, indice: int) -> None:
        self.laje, self.indice = laje, indice
        self.nome = f"{laje.nome}-VJ{indice + 1}"


class CargaInternaPlanta:
    """23/11/2026: carga que mora numa lista da laje ou da viga (adicional, região, parede, carga na viga), escolhida
    na planta pelo ID derivado (`cargas_internas.id_da_carga`)."""

    def __init__(self, ident: str, dono, lista: str, indices, cargas) -> None:
        from estructo.modelo import cargas_internas as ci
        self.id, self.dono, self.lista, self.indices, self.cargas = ident, dono, lista, tuple(indices), list(cargas)
        self.nome = ci.nome_da_carga(dono, lista, self.cargas[0]) if self.cargas else dono.nome


class CubetaLaje:
    """P.14: cubeta (ou bloco de enchimento) escolhida na planta: é um vazio da laje, não elemento da árvore."""

    def __init__(self, laje, indice: int) -> None:
        self.laje, self.indice = laje, indice
        self.nome = f"{laje.nome}-C{indice + 1}"


def _edificio_do_local(local: str) -> str:
    return (local or "").split(" › ")[0]


def _mesmo_editor(aberto, alvo) -> bool:
    """Pedido de 10/11/2026 00h18: um só modelador por edifício; abrir outro pavimento troca a planta nele."""
    if aberto.modelador and alvo.modelador:
        return _edificio_do_local(aberto.local) == _edificio_do_local(alvo.local)
    return aberto.chave == alvo.chave

AVISO_LAJE_PRESA = "As lajes de contorno por vigas ficaram no lugar: o contorno vem das vigas"   # pedido de 10/11/2026 00h00
ALTURA_REVISAO_MM = 5.0          # número da revisão no meio da nuvem: maior que os textos comuns (2,5 mm)
PREFIXO_DESENHO = {"Texto": "T", "Nível": "N", "Inclinação": "I", "Nota": "NT", "Título": "TP", "Nuvem": "R",
                   "Chamada": "TC", "Tag": "TG", "Hachura": "HC", "Detalhe": "DT", **{t: "CT" for t in ("Cota linear", "Cota alinhada", "Cota angular",
                                                                      "Cota de arco", "Cota de raio",
                                                                      "Cota de diâmetro")}}
# P.16a: «Dados da fundação» e «Alterar fundação» abrem a janela do lançamento destes, preenchida
FUNDACOES_EDITAVEIS = ("BlocoEstacas", "Sapata", "VigaAlavanca")
# PLA-50: comandos que o botão direito ou o Enter repetem (os de lançamento e edição na planta)
REPETIVEIS = frozenset({*OPCOES_DO_COMANDO, "lajes.bordo", "lajes.escada", "geotecnia.muro_arrimo", "geotecnia.cortina_estacas", "geotecnia.sondagem", "modelagem.abertura", "lajes.furo_capa", "vigas.apoios", "editar.mover", "editar.copiar",
                        "editar.espelhar", "editar.rodar", "editar.escalar", "editar.estender", "desenho.linha", *(f"desenho.{c}" for c in FORMAS_DESENHO),
                        *(f"desenho.{c}" for c in ANOTACOES_DESENHO)})
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, icone_claro

TITULO = "ESTRUCTO"
SEM_PROJETO = "Sem projeto"
ETAPA_INICIAL = 2  # Modelo, como no Conceito A
VERSAO_LAYOUT = 6  # aumentar quando a disposição padrão dos painéis mudar
NOS_PROJETO = (
    ("Edifícios", "edificio"), ("Critérios", "criterios"), ("Materiais", "materiais"), ("Seções", "viga"),
    ("Vistas", "planta"), ("Ações", "cargas"), ("Modelo analítico", "eixos"),
    ("Resultados", "resultados"), ("Pranchas", "pranchas"),
)


# Tipos do filtro de seleção da aba Modelo (D.2J, MOD-03)
TIPOS_SELECIONAVEIS = ("Pilares", "Vigas", "Lajes", "Fundações", "Cargas", "Cotas e textos")
# tipos do modelo de cada grupo do filtro (pedido de 11/11/2026 19h16: o filtro vale também na caixa de seleção)
# Pedido de 11/11/2026 19h49: botões de acesso rápido do grupo Elementos ("Só pilares" etc.)
FILTROS_RAPIDOS = {"editar.filtro_pilares": "Pilares", "editar.filtro_vigas": "Vigas", "editar.filtro_lajes": "Lajes",
                   "editar.filtro_fundacoes": "Fundações", "editar.filtro_cargas": "Cargas"}   # Só cargas: 20h52
TIPOS_DO_FILTRO = {"Pilares": ("Pilar",), "Vigas": ("Viga",), "Lajes": ("Laje",),
                   "Fundações": ("Sapata", "Bloco", "Estaca", "Fundação", "VigaAlavanca"), "Cargas": ("Carga",),
                   "Cotas e textos": ("DesenhoPlanta",)}


def configuracoes_do_usuario() -> QSettings:
    """Configurações por usuário do Windows (registro HKCU\\Software\\EstructoCalc\\Estructo)."""
    return QSettings("EstructoCalc", "Estructo")


class RotuloEncurtavel(QLabel):
    """Rótulo que cede a largura e encurta com "…" no fim; o texto inteiro fica em text() e na dica. Usado no
    ambiente da barra azul, para o título da obra nunca ser cortado (pedido de 08/11/2026)."""

    def __init__(self, texto: str = "") -> None:
        super().__init__(texto)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def setText(self, texto: str) -> None:  # noqa: N802 (nome do Qt)
        super().setText(texto)
        self.setToolTip(texto)

    def minimumSizeHint(self):  # noqa: N802
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        texto = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.contentsRect().width())
        p.drawText(self.contentsRect(), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), texto)
        p.end()


class BarraTopo(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("barraTitulo")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(10, 4, 10, 4)
        # ≡ Arquivo (ACESSO-FERRAMENTAS 3.2): o menu é montado pela janela, a partir do registro
        self.arquivo = QToolButton()
        self.arquivo.setObjectName("botaoArquivo")
        self.arquivo.setText("Arquivo")
        self.arquivo.setIcon(icone_claro("menu"))
        self.arquivo.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.arquivo.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.arquivo.setAutoRaise(True)
        linha.addWidget(self.arquivo)
        logo = QLabel()
        logo.setPixmap(icone_claro("pavimentos").pixmap(22, 22))
        linha.addWidget(logo)
        self.titulo = QLabel(f"{TITULO} | {SEM_PROJETO}")
        self.titulo.setObjectName("tituloObra")
        self.titulo.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)   # o nome da obra não encolhe
        linha.addWidget(self.titulo)
        # versão do programa (14/11/2026): clique abre Arquivo › Sobre; depois de uma atualização mostra "novidades"
        self.versao = QToolButton()
        self.versao.setObjectName("botaoVersao")
        self.versao.setAutoRaise(True)
        linha.addWidget(self.versao)
        separador = QLabel("|")
        separador.setObjectName("ambiente")
        linha.addWidget(separador)
        self.ambiente = RotuloEncurtavel("")
        self.ambiente.setObjectName("ambiente")
        linha.addWidget(self.ambiente, 1)
        rotulo_pavimento = QLabel("Pavimento")
        linha.addWidget(rotulo_pavimento)
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("seletorPavimento")
        self.pavimento.setMinimumWidth(150)
        self.pavimento.setToolTip("Pavimento de trabalho (vale em todas as etapas)")
        linha.addWidget(self.pavimento)
        linha.addSpacing(12)
        self.botoes: dict[str, QToolButton] = {}
        for id_, nome_icone, dica in (("projeto.salvar", "salvar", "Salvar (Ctrl+S)"),
                                      ("editar.desfazer", "desfazer", "Desfazer (Ctrl+Z)"),
                                      ("editar.refazer", "refazer", "Refazer (Ctrl+Y)")):
            botao = QToolButton()
            botao.setObjectName(f"topo_{id_}")
            botao.setIcon(icone_claro(nome_icone))
            botao.setIconSize(QSize(18, 18))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            linha.addWidget(botao)
            self.botoes[id_] = botao
        self.pesquisa = QLineEdit()
        self.pesquisa.setObjectName("pesquisaComandos")
        self.pesquisa.setPlaceholderText("Buscar comando, critério, pavimento… (Ctrl+F)")
        self.pesquisa.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.pesquisa.setFixedWidth(220)
        linha.addWidget(self.pesquisa)
        self.processar = QToolButton()
        self.processar.setObjectName("topo_processar")
        self.processar.setText("Processar")
        self.processar.setIcon(icone_claro("resultados"))
        self.processar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.processar.setAutoRaise(True)
        linha.addWidget(self.processar)
        self.botoes["analise.processar"] = self.processar


# PLA-43 (09/11/2026): selecionar um elemento (planta, 3D ou árvore) deixa ativa a aba do tipo no ribbon
ABA_DO_TIPO = {"pilar": "Pilares", "viga": "Vigas", "laje": "Lajes"}


def _carga_da_barra(valor: float) -> list:
    """K.4c (D-60): a carga digitada na barra de opções ao lançar a viga ou a laje entra como permanente (hipótese
    conservadora: a permanente não é reduzida por ψ nas combinações); a variável se lança na janela de cargas."""
    return [el.CargaAplicada("Permanente", float(valor), "carga da barra de opções")] if valor and valor > 0 else []



class _RotuloUmaLinha(QLabel):
    """Texto numa linha só, cortado com reticências na largura disponível; o texto inteiro fica na dica do mouse."""

    def __init__(self, texto: str = "") -> None:
        super().__init__()
        self._texto = ""
        self.setMinimumWidth(40)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(texto)

    def setText(self, texto: str) -> None:  # noqa: N802 (nome do Qt)
        self._texto = texto or ""
        self.setToolTip(self._texto)
        self._cortar()

    def text(self) -> str:
        return self._texto

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        self._cortar()

    def _cortar(self) -> None:
        linha = " ".join(self._texto.split())
        super().setText(self.fontMetrics().elidedText(linha, Qt.TextElideMode.ElideRight, max(self.width(), 40)))


class JanelaPrincipal(QMainWindow):
    def __init__(self, configuracoes: QSettings | None = None) -> None:
        super().__init__()
        self.configuracoes = configuracoes or configuracoes_do_usuario()
        self.janela_andamento = None       # janela de andamento do processamento global (22/11/2026)
        self.setObjectName("janelaPrincipal")
        self.setWindowTitle(f"{TITULO} {estructo.__version__}")
        self.resize(1366, 768)
        self.setDockOptions(QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowTabbedDocks
                            | QMainWindow.DockOption.AllowNestedDocks)

        # Barra superior + ribbon ficam acima dos painéis
        self._contexto_antes_do_comando: tuple | None = None   # D.2R: (contexto de seleção,) com comando ativo
        self._ultimo_comando: str | None = None                  # PLA-50: botão direito ou Enter repete
        self._antes_da_area_maxima = None                       # D.2R: estado guardado pelo F11
        self.barra_topo = BarraTopo()
        self.ribbon = Ribbon()
        topo = QWidget()
        coluna_topo = QVBoxLayout(topo)
        coluna_topo.setContentsMargins(0, 0, 0, 0)
        coluna_topo.setSpacing(0)
        coluna_topo.addWidget(self.barra_topo)
        self._coluna_topo = coluna_topo   # a barra de etapas entra logo abaixo da barra superior
        coluna_topo.addWidget(self.ribbon)
        self.barra_opcoes = BarraOpcoes()
        # 21/11/2026 (pedido do Eng. Rodrigo, como o Revit): uma só linha de contexto logo abaixo da ribbon, na
        # largura toda, e as guias abaixo dela. Leva a barra da planta do editor atual (modelo de vista, pavimento,
        # Selecionar/Medir/Corte, coordenadas) e, com um comando ativo, as opções dele (barra de opções)
        self.linha_contexto = QFrame()
        self.linha_contexto.setObjectName("linhaContexto")
        linha = QHBoxLayout(self.linha_contexto)
        linha.setContentsMargins(4, 0, 4, 0)
        linha.setSpacing(0)
        self.rotulo_contexto = QLabel()
        self.rotulo_contexto.setObjectName("rotuloContexto")
        linha.addWidget(self.rotulo_contexto)
        self._linha_barras = QHBoxLayout()
        self._linha_barras.setSpacing(0)
        linha.addLayout(self._linha_barras)
        linha.addWidget(self.barra_opcoes)
        linha.addStretch(1)
        self._barras_contexto: list = []        # (barra, janela do editor de onde ela veio)
        coluna_topo.addWidget(self.linha_contexto)
        self.setMenuWidget(topo)
        self.ribbon.currentChanged.connect(self._ao_trocar_aba)
        self.registro = RegistroComandos(self.configuracoes, self)
        self.registro.iniciado.connect(self.mostrar_dica)        # 11/11/2026: nome e dica na barra de comando
        # cota paramétrica (11/11/2026): ligada por padrão; a escolha fica nas configurações do usuário
        valor = self.configuracoes.value("cotas/parametrica", True)
        self.cota_parametrica = valor if isinstance(valor, bool) else str(valor).lower() not in ("false", "0")
        botao_par = self.ribbon.botoes.get("desenho.cota_parametrica")
        if botao_par is not None:
            botao_par.setCheckable(True)
            botao_par.setChecked(self.cota_parametrica)
        self.preferencias = pref.ler(self.configuracoes)
        from estructo_ui.tema.qt import registrar_fontes
        # pedido de 11/11/2026 21h22: as GOST que vão com o programa e as TrueType da pasta de fontes do usuário
        registrar_fontes(getattr(self.preferencias, "pasta_fontes_shx", ""))
        self.temporizador_recuperacao = QTimer(self)
        self.temporizador_recuperacao.setObjectName("temporizadorRecuperacao")
        self.temporizador_recuperacao.timeout.connect(self.salvar_recuperacao)
        self.temporizador_salvamento = QTimer(self)          # J.23: salvamento automático incremental
        self.temporizador_salvamento.setObjectName("temporizadorSalvamento")
        self.temporizador_salvamento.timeout.connect(self.salvar_automatico)
        # Ctrl+Z/Ctrl+Y só no contexto do modelador (pedido de 09/11/2026, MOD-21): a pilha do
        # modelo guarda as ações sobre os elementos. Seções, materiais, critérios, dados do
        # edifício e as demais janelas de configuração aplicam pela pilha de configurações, que
        # não tem desfazer na interface e só serve para marcar o projeto como alterado.
        # J.22 (pedido de 11/11/2026 22h31): uma pilha do modelo por pavimento, no grupo; `pilha_desfazer` é a do
        # pavimento de trabalho, e Desfazer/Refazer só andam nela (D-85)
        from PySide6.QtGui import QUndoGroup
        self.grupo_desfazer = QUndoGroup(self)
        self._pilhas_modelo: dict = {}
        self.pilha_configuracoes = QUndoStack(self)
        self._ocorrencias_no_painel: dict[str, int] = {}   # J.9: ocorrência escolhida no painel, por planta
        self.pilha_configuracoes.setUndoLimit(50)   # só marca alterado/limpo; não guarda além disso
        self._alteracoes_fora_das_pilhas = False
        self.ribbon.comandoAcionado.connect(self.registro.executar)
        for id_, botao in self.barra_topo.botoes.items():
            botao.clicked.connect(lambda _=False, i=id_: self.registro.executar(i))

        # Centro: aba Início (vista do item escolhido) + uma aba por editor aberto (ADR-0003 rev. 2)
        from estructo.estilo3d import EstiloVisualizacao as _Estilo
        from estructo_ui.vista3d.widget import Vista3D as _Vista3D
        _Vista3D.estilo_projeto = _Estilo()          # outra janela ou projeto anterior não passa o estilo
        self.vista_principal = VistaPrincipal()
        self.vista_principal.abrirEditor.connect(self.abrir_editor)
        self.vista_principal.miniatura_de = self._miniatura_do_detalhe     # P.7i
        self.vista_principal.previa_de = self._previa_do_detalhe          # 14/11/2026: o detalhe em quase toda a área
        # I.4: seleção cruzada árvore ↔ vistas 3D (lajes e aberturas ainda não estão na árvore: ficam à parte)
        self._selecao_3d: frozenset[str] = frozenset()
        self._fora_da_arvore: frozenset[str] = frozenset()
        self._do_3d = False
        self.vista_principal.elementoClicado.connect(self._ao_clicar_elemento)
        self.vista_principal.abrirEmJanela.connect(self.abrir_vista3d_em_janela)
        self.vista_principal.pedirEstilos.connect(self.editar_estilos_3d)
        self.vista_principal.comandoModelo.connect(self.comando_da_barra_3d)
        self.janelas_3d: list = []           # I.6: vistas 3D em janela própria (VIS-05)
        self.janelas_grelha: list = []       # fatia da viga: visualizadores de grelha abertos
        self.processamentos_vigas: dict = {}  # fatia da viga: processamento da grelha por pavimento
        self.processamentos_pilares: dict = {}  # fatia de pilares: processamento do pórtico por edifício
        self.processamentos_sapatas: dict = {}  # fatia de sapatas: processamento do pórtico por edifício
        self.processamentos_blocos: dict = {}   # fatia de blocos: processamento do pórtico por edifício
        self.vista_principal.definir_fundo_escuro(self.preferencias.vista_escura)
        self.abas_centrais = QTabWidget()
        self.abas_centrais.setObjectName("vistas")
        self.abas_centrais.setTabsClosable(True)
        self.abas_centrais.setMovable(True)
        # Início: sem projeto, os edifícios recentes (07/11/2026); com projeto, a vista principal
        from PySide6.QtWidgets import QStackedWidget
        from estructo_ui import recentes as rec
        self.pagina_recentes = rec.PaginaRecentes()
        self.pagina_recentes.recenteAberto.connect(self.abrir_recente)
        self.pagina_recentes.novoProjeto.connect(lambda: self.registro.executar("projeto.novo"))
        self.pagina_recentes.abrirProjeto.connect(lambda: self.registro.executar("projeto.abrir"))
        self.inicio = QStackedWidget()
        self.inicio.setObjectName("inicio")
        self.inicio.addWidget(self.pagina_recentes)
        self.inicio.addWidget(self.vista_principal)
        self.abas_centrais.addTab(self.inicio, icone("edificio"), "Início")
        self.abas_centrais.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)   # Início não fecha
        self.abas_centrais.tabCloseRequested.connect(self.fechar_editor)
        self.setCentralWidget(self.abas_centrais)

        # Painéis
        # árvore de edifícios ou, recolhida, uma faixa fina com Expandir e Fechar (padrão no modelador, 09/11/2026)
        self.pilha_projeto = QStackedWidget()
        self.pilha_projeto.addWidget(self._conteudo_projeto())
        self.pilha_projeto.addWidget(self._faixa_recolhida())
        self.painel_projeto = self._dock("Edifícios", "painelProjeto", self.pilha_projeto,
                                         Qt.DockWidgetArea.LeftDockWidgetArea)
        self.painel_itens = self._dock("Itens da pasta", "painelItensPasta", self._conteudo_itens_da_pasta(),
                                       Qt.DockWidgetArea.LeftDockWidgetArea)
        self.splitDockWidget(self.painel_projeto, self.painel_itens, Qt.Orientation.Horizontal)
        self.painel_propriedades = self._dock("Propriedades", "painelPropriedades", self._conteudo_propriedades(),
                                              Qt.DockWidgetArea.RightDockWidgetArea)
        self.lista_ocorrencias = QListWidget()
        self.lista_ocorrencias.itemDoubleClicked.connect(lambda item: self.ir_para_ocorrencia(item))
        self.lista_processamento = QListWidget()
        self.lista_comandos = QListWidget()
        self.lista_processamento.addItem("Nenhum processamento executado.")
        self.painel_ocorrencias = self._dock("Ocorrências", "painelOcorrencias", self.lista_ocorrencias,
                                             Qt.DockWidgetArea.BottomDockWidgetArea)
        self.painel_processamento = self._dock("Processamento", "painelProcessamento", self.lista_processamento,
                                               Qt.DockWidgetArea.BottomDockWidgetArea)
        self.painel_comandos = self._dock("Comandos", "painelComandos", self.lista_comandos,
                                          Qt.DockWidgetArea.BottomDockWidgetArea)
        self.tabifyDockWidget(self.painel_ocorrencias, self.painel_processamento)
        self.tabifyDockWidget(self.painel_processamento, self.painel_comandos)
        # J.10: tabelas de elementos da planta de trabalho, junto dos outros painéis de baixo (PLANEJAMENTO 5.3)
        from estructo_ui.tabelas import PainelTabelas
        self.tabelas = PainelTabelas()
        self.tabelas.selecionados.connect(self._selecionar_das_tabelas)
        self.painel_tabelas = self._dock("Tabelas", "painelTabelas", self.tabelas,
                                         Qt.DockWidgetArea.BottomDockWidgetArea)
        self.tabifyDockWidget(self.painel_comandos, self.painel_tabelas)
        self.painel_tabelas.visibilityChanged.connect(self._ao_mostrar_tabelas)
        # P.13b: Central de avisos e erros, junto dos outros painéis de baixo
        from estructo import avisos as av
        from estructo_ui.central_avisos import PainelCentral
        self.central = av.Central()
        self.central_edificio_id: str | None = None
        self.central_avisos = PainelCentral()
        self.central_avisos.irPara.connect(self.ir_para_aviso)
        self.painel_central = self._dock("Central de avisos", "painelCentralAvisos", self.central_avisos,
                                         Qt.DockWidgetArea.BottomDockWidgetArea)
        self.tabifyDockWidget(self.painel_tabelas, self.painel_central)
        self.painel_ocorrencias.raise_()
        self.resizeDocks([self.painel_projeto, self.painel_itens, self.painel_propriedades], [240, 200, 250], Qt.Orientation.Horizontal)
        self.resizeDocks([self.painel_ocorrencias], [130], Qt.Orientation.Vertical)
        # D.2R (área de trabalho, referência Revit/TQS): os painéis de baixo começam recolhidos; o botão de
        # ocorrências na barra de estado os abre, e a consistência/processamento os abre quando há erro.
        for dock in self.paineis_inferiores():
            dock.hide()

        self._montar_barra_de_estado()
        self.abas_centrais.currentChanged.connect(lambda *_: self._aplicar_perfil_de_area())
        self.abas_centrais.currentChanged.connect(lambda *_: self._atualizar_linha_contexto())

        self.menu_paineis = QMenu("Painéis", self)
        for dock in self.paineis():
            self.menu_paineis.addAction(dock.toggleViewAction())
        self._ligar_comandos()
        self._montar_barra_de_etapas()
        self.trocar_etapa(ETAPA_INICIAL)
        self._atualizar_seletor_pavimento()
        self.barra_topo.pavimento.currentIndexChanged.connect(self._ao_trocar_pavimento)
        self.arvore.selectionModel().selectionChanged.connect(lambda *_: self._ao_selecionar())
        self.inspector.aplicado.connect(self._aplicar_propriedades)
        self.inspector.barra.aplicar.connect(self._devolver_propriedades)     # 18h43: o OK devolve à lateral
        self.inspector.barra.cancelar.connect(self._devolver_propriedades)
        self.inspector.acaoCampo.connect(self._acao_campo)
        self.pilha_configuracoes.indexChanged.connect(self._apos_alteracao)
        self.pilha_configuracoes.indexChanged.connect(lambda *_: self._referencial_nas_plantas())   # J.19c
        self.pilha_configuracoes.indexChanged.connect(self._recarregar_3d)
        self.pilha_configuracoes.cleanChanged.connect(self._ao_mudar_limpo)

        # Layout padrão guardado antes de aplicar o do usuário (B.3)
        self._geometria_padrao = self.saveGeometry()
        self._estado_padrao = self.saveState(VERSAO_LAYOUT)
        self.restaurar_layout_do_usuario()
        self.ribbon.minimizar(self.configuracoes.value("interface/ribbon_minimizado", False, type=bool))
        self.ribbon.tabBarDoubleClicked.connect(
            lambda _i: self.configuracoes.setValue("interface/ribbon_minimizado", self.ribbon.minimizado))
        self._aplicar_perfil_de_area()
        self._configurar_recuperacao()
        self._avisar_recuperacao()
        self._avisar_atualizacao()

    # --- construção -------------------------------------------------------------------
    def _dock(self, titulo: str, nome: str, conteudo: QWidget, area) -> QDockWidget:
        dock = QDockWidget(titulo, self)
        dock.setObjectName(nome)
        conteudo.setProperty("class", "painel")
        dock.setWidget(conteudo)
        self.addDockWidget(area, dock)
        return dock

    LARGURA_FAIXA = 28

    def _faixa_recolhida(self) -> QWidget:
        """Faixa vertical fina do painel Edifícios recolhido: Expandir e Fechar."""
        faixa = QWidget()
        faixa.setObjectName("faixaPainelProjeto")
        coluna = QVBoxLayout(faixa)
        coluna.setContentsMargins(2, 4, 2, 4)
        coluna.setSpacing(2)
        for nome, icone_nome, dica, acao in (
                ("painelProjetoExpandir", "maximizar", "Expandir o painel Edifícios", self.expandir_painel_projeto),
                ("painelProjetoFechar", "fechar", "Fechar o painel Edifícios", self._fechar_painel_projeto)):
            botao = QToolButton()
            botao.setObjectName(nome)
            botao.setIcon(icone(icone_nome))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            botao.clicked.connect(acao)
            coluna.addWidget(botao)
        coluna.addStretch(1)
        return faixa

    def _fechar_painel_projeto(self) -> None:
        """Fecha pela faixa; ao reabrir (menu Exibir), o painel volta inteiro, não a faixa (revisor B1)."""
        self.expandir_painel_projeto()
        self.painel_projeto.hide()

    @property
    def painel_projeto_recolhido(self) -> bool:
        return self.pilha_projeto.currentIndex() == 1

    def recolher_painel_projeto(self) -> None:
        """Painel Edifícios vira a faixa fina (mais área útil no modelador)."""
        self.pilha_projeto.setCurrentIndex(1)
        self.painel_projeto.setTitleBarWidget(QWidget())       # sem a barra de título
        self.painel_projeto.setMinimumWidth(self.LARGURA_FAIXA)
        self.painel_projeto.setMaximumWidth(self.LARGURA_FAIXA)

    def expandir_painel_projeto(self) -> None:
        self.pilha_projeto.setCurrentIndex(0)
        self.painel_projeto.setTitleBarWidget(None)
        self.painel_projeto.setMinimumWidth(0)
        self.painel_projeto.setMaximumWidth(16777215)
        self.painel_projeto.show()
        self.resizeDocks([self.painel_projeto], [240], Qt.Orientation.Horizontal)

    def _conteudo_projeto(self) -> QWidget:
        caixa = QWidget()
        coluna = QVBoxLayout(caixa)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(16, 16))
        self.barra_projeto = barra
        for nome, dica in (("novo", "Novo projeto"), ("abrir", "Abrir projeto"), ("salvar", "Salvar")):
            acao = barra.addAction(icone(nome), dica)
            acao.triggered.connect(lambda _=False, n=nome: self.registro.executar(f"projeto.{n}"))
        recolher = barra.addAction(icone("minimizar"), "Recolher o painel")
        recolher.setObjectName("painelProjetoRecolher")
        recolher.triggered.connect(lambda: self.recolher_painel_projeto())
        coluna.addWidget(barra)
        self.modelo_arvore = QStandardItemModel()
        self.projeto: Projeto | None = None
        self.historico = None          # Historico dos comandos de domínio (H.2), um por projeto
        self.caminho_projeto = None
        raiz = QStandardItem(icone("edificio"), SEM_PROJETO)
        self.item_projeto = raiz
        self.nos: dict[str, QStandardItem] = {}
        for nome, nome_icone in NOS_PROJETO:
            no = QStandardItem(icone(nome_icone), nome)
            self.nos[nome] = no
            raiz.appendRow(no)
        self.nos["Edifícios"].setData(("edificios",))
        self._rotulos: dict[str, str] = {}
        self.modelo_arvore.appendRow(raiz)
        self.arvore = QTreeView()
        self.arvore.setObjectName("arvoreProjeto")
        self.arvore.setHeaderHidden(True)
        self.arvore.setModel(self.modelo_arvore)
        self.arvore.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.arvore.expandAll()
        # nomes inteiros (sem "Compatibilizaç…"): a coluna cresce com o texto e a árvore rola na horizontal
        self.arvore.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.arvore.setIndentation(12)
        self.arvore.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.arvore.header().setStretchLastSection(False)
        self.arvore.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        self.arvore.doubleClicked.connect(self._ao_clicar_duas_vezes)
        self.arvore.clicked.connect(self._ao_clicar_na_arvore)
        self.arvore.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)    # pedido de 21/11/2026
        self.arvore.customContextMenuRequested.connect(self._menu_da_arvore)
        coluna.addWidget(self.arvore, 1)
        caixa.setMinimumWidth(236)   # "Elementos especiais" inteiro no 3º nível (pedido de 08/11/2026)
        return caixa

    def _conteudo_itens_da_pasta(self) -> QWidget:
        """Coluna ao lado da árvore com os produtos da pasta escolhida (Gerenciador do TQS)."""
        self.itens = PainelItens()
        self.itens.miniatura_de = self._miniatura_do_detalhe              # P.7i: o desenho do detalhe
        self.itens.itemEscolhido.connect(self.vista_principal.mostrar)
        self.itens.itemAberto.connect(self.abrir_editor)
        self.itens.verificarPedido.connect(lambda alvo: self.verificar_detalhe(alvo.ref))
        self.itens.refazerPedido.connect(lambda alvo: self.refazer_detalhe_pelo_calculo(alvo.ref))   # P.15b
        self.itens.tipoEstriboPedido.connect(lambda alvo: self.escolher_tipo_estribo(alvo.ref))      # D-413
        self.itens.memorialPedido.connect(lambda alvos: self.memorial_detalhado([a.ref for a in alvos]))
        self.itens.pastaEscolhida.connect(self.selecionar_na_arvore)
        return self.itens

    def _conteudo_propriedades(self) -> QWidget:
        self.inspector = Inspector()
        self.inspector.setMinimumWidth(260)
        return self.inspector

    def _mostrar_estado_navegacao(self, mensagem: str = "") -> None:
        self.estado_navegacao.setVisible(self._navegacao_visivel and not mensagem)
        # 21/11/2026 (Eng. Rodrigo): no editor sai o «Dados do projeto…» (o ⚠ da direita já avisa); sobra espaço à dica
        self.estado_modelo.setVisible(self._navegacao_visivel and not mensagem)

    def _montar_barra_de_estado(self) -> None:
        barra = self.statusBar()
        self.estado_modelo = QWidget()
        linha = QHBoxLayout(self.estado_modelo)
        linha.setContentsMargins(4, 0, 4, 0)
        self.simbolo_estado = QLabel()
        self.simbolo_estado.setPixmap(icone("info").pixmap(16, 16))
        linha.addWidget(self.simbolo_estado)
        self.texto_estado = QLabel("Nenhum projeto aberto")
        self.texto_estado.setObjectName("textoEstado")
        linha.addWidget(self.texto_estado)
        barra.addWidget(self.estado_modelo)
        # Início (gerenciador): edifício, pavimento e item atual; editor: comando, XYZ e capturas
        self.estado_navegacao = QLabel("")
        self.estado_navegacao.setObjectName("estadoNavegacao")
        barra.addWidget(self.estado_navegacao, 1)
        # P.15a: com a mensagem temporária na barra, o texto da navegação some (antes ele voltava por cima dela)
        self._navegacao_visivel = True
        barra.messageChanged.connect(self._mostrar_estado_navegacao)
        # barra de comando (pedido de 11/11/2026): a linha de comando e, ao lado, o nome do comando chamado (botão,
        # atalho ou digitado) com a dica de como ele funciona. 21/11/2026 (pedido do Eng. Rodrigo): numa linha só, dentro
        # da barra de estado, à esquerda das coordenadas, unidades e capturas (embaixo, no máximo duas linhas: a do
        # rodapé da vista e esta). A dica vem numa linha; o texto inteiro fica na dica do mouse
        self.barra_comando = QWidget()
        self.barra_comando.setObjectName("barraComando")
        linha_cmd = QHBoxLayout(self.barra_comando)
        linha_cmd.setContentsMargins(2, 0, 6, 0)
        linha_cmd.setSpacing(8)
        self.linha_comando = QLineEdit()
        self.linha_comando.setObjectName("linhaComando")
        self.linha_comando.setPlaceholderText("Comando: digite (M, CO, P, V, LA…)")
        self.linha_comando.setMinimumWidth(200)
        self.linha_comando.setMaximumWidth(240)
        self.linha_comando.returnPressed.connect(self.executar_linha)        # J.2d: M+Enter, CO, P, V…
        # Pedido de 11/11/2026: lista suspensa com os comandos que começam pelo digitado; o acelerador vem primeiro
        self.modelo_sugestoes = QStandardItemModel(self)
        self.completador_comando = QCompleter(self.modelo_sugestoes, self)
        self.completador_comando.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completador_comando.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completador_comando.setMaxVisibleItems(10)
        self.completador_comando.setWidget(self.linha_comando)
        self.completador_comando.popup().setMinimumWidth(460)
        self.completador_comando.activated[QModelIndex].connect(self._executar_sugestao)
        self.linha_comando.textChanged.connect(self._atualizar_sugestoes)
        linha_cmd.addWidget(self.linha_comando)
        self.nome_comando = QLabel("")
        self.nome_comando.setObjectName("nomeComando")
        self.nome_comando.setStyleSheet("font-weight:600;")
        linha_cmd.addWidget(self.nome_comando)
        self.dica_comando = _RotuloUmaLinha("Digite um comando ou use um botão: a dica de como ele funciona aparece aqui.")
        self.dica_comando.setObjectName("dicaComando")
        self.dica_comando.setStyleSheet(f"color:{CORES.texto_secundario};")
        linha_cmd.addWidget(self.dica_comando, 1)
        barra.addPermanentWidget(self.barra_comando, 1)
        self.coordenadas = QLabel("X = —   Y = —   Z = —")
        self.coordenadas.setObjectName("coordenadas")
        barra.addPermanentWidget(self.coordenadas)
        # J.19c: a barra de estado mostra a coordenada interna ou a compartilhada (a da arquitetura)
        self.botao_compartilhada = QToolButton()
        self.botao_compartilhada.setObjectName("botaoCoordenadaCompartilhada")
        self.botao_compartilhada.setText("Compartilhada")
        self.botao_compartilhada.setCheckable(True)
        self.botao_compartilhada.setAutoRaise(True)
        self.botao_compartilhada.setToolTip("Mostrar (e ler no #x;y) a coordenada no sistema compartilhado, o da "
                                            "arquitetura; desligado: a coordenada do modelo")
        self.botao_compartilhada.toggled.connect(lambda *_: self._referencial_nas_plantas())
        barra.addPermanentWidget(self.botao_compartilhada)
        self.unidades = QLabel("Unidades: tf · m · cm")
        self.unidades.setObjectName("unidades")
        barra.addPermanentWidget(self.unidades)
        self.rotulo_filtro = QLabel("")      # aparece só com o filtro de seleção ativo (D.2J)
        self.rotulo_filtro.setObjectName("filtroSelecao")
        self.rotulo_filtro.setStyleSheet(f"color:{CORES.ambar}; font-weight:600;")
        self.rotulo_filtro.setVisible(False)
        barra.addPermanentWidget(self.rotulo_filtro)
        rotulo_capturas = QLabel("Capturas:")
        barra.addPermanentWidget(rotulo_capturas)
        # D.2R: ocorrências recolhidas num botão com a contagem (como o ícone de avisos do Revit)
        self.botao_ocorrencias = QToolButton()
        self.botao_ocorrencias.setObjectName("botaoOcorrencias")
        self.botao_ocorrencias.setIcon(icone("aviso"))
        self.botao_ocorrencias.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.botao_ocorrencias.setAutoRaise(True)
        self.botao_ocorrencias.clicked.connect(lambda: self.alternar_ocorrencias())
        modelo = self.lista_ocorrencias.model()
        for sinal in (modelo.rowsInserted, modelo.rowsRemoved, modelo.modelReset):
            sinal.connect(lambda *_: self._atualizar_botao_ocorrencias())
        self._atualizar_botao_ocorrencias()
        # pedido de 11/11/2026: botões pequenos com ícone (ícones próprios) no lugar das caixas de marcar; a lista
        # suspensa ao lado tem os mesmos modos com ícone e nome; a grade das plantas também ganhou botão
        # J.19: cada modo é uma ação marcável (o estado é um só para o botão, a lista e a caixa de configuração)
        self.capturas: dict[str, QAction] = {}
        self.botoes_captura: dict[str, QToolButton] = {}
        ligadas = self._capturas_gravadas()
        for nome in ICONES_CAPTURA:
            acao = QAction(icone(ICONES_CAPTURA[nome]), NOMES_CAPTURA[nome], self)
            acao.setCheckable(True)
            acao.setChecked(nome in ligadas)
            acao.setToolTip(f"{NOMES_CAPTURA[nome]} (captura)")
            self.capturas[nome] = acao
            if nome in CAPTURAS_NA_BARRA:
                caixa = self._botao_de_estado(ICONES_CAPTURA[nome], f"{NOMES_CAPTURA[nome]} (captura)")
                caixa.setDefaultAction(acao)
                caixa.setObjectName(f"captura_{ICONES_CAPTURA[nome]}")
                barra.addPermanentWidget(caixa)
                self.botoes_captura[nome] = caixa
        self.botao_lista_capturas = QToolButton()
        self.botao_lista_capturas.setObjectName("listaCapturas")
        self.botao_lista_capturas.setArrowType(Qt.ArrowType.UpArrow)
        self.botao_lista_capturas.setAutoRaise(True)
        self.botao_lista_capturas.setToolTip("Modos de captura")
        self.botao_lista_capturas.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        barra.addPermanentWidget(self.botao_lista_capturas)
        self.botao_grade = self._botao_de_estado("grade", "Grade da planta")
        self.botao_grade.setObjectName("botaoGrade")
        self.botao_grade.setChecked(True)
        self.botao_grade.toggled.connect(self._grade_nas_plantas)
        barra.addPermanentWidget(self.botao_grade)
        # M.2b (ADR-0008, 3): sessão de IA por MCP, desligada por padrão; indicação na barra de estado
        from estructo_ui.mcp_sessao import BotaoIA, SessaoIA
        self.sessao_ia = SessaoIA(self)
        self.sessao_ia.trocar_nivel(self.preferencias.ia_mcp_nivel)   # M.2b2: Arquivo › Opções › IA (MCP)
        self.dock_ia = None
        self.botao_ia = BotaoIA(self.sessao_ia, self.abrir_propostas_ia)
        barra.addPermanentWidget(self.botao_ia)
        barra.addPermanentWidget(self.botao_ocorrencias)   # no canto direito, como os avisos do Revit
        self._estado_de_editor = [self.barra_comando, self.coordenadas, rotulo_capturas, self.botao_lista_capturas,
                                  self.botao_grade, *self.botoes_captura.values()]
        self._montar_filtro_selecao()
        self.menu_capturas = QMenu("Modos de captura", self)
        self.menu_capturas.setObjectName("menuCapturas")
        for nome, acao in self.capturas.items():    # o menu e os botões da barra de estado são as mesmas ações
            self.menu_capturas.addAction(acao)
            acao.toggled.connect(lambda _c: self._capturas_mudaram())
        self.menu_capturas.addSeparator()
        self.menu_capturas.addAction("Configurar capturas…", self.configurar_capturas).setObjectName(
            "configurarCapturas")
        self.botao_lista_capturas.setMenu(self.menu_capturas)

    @staticmethod
    def _botao_de_estado(nome_icone: str, dica: str) -> QToolButton:
        b = QToolButton()
        b.setIcon(icone(nome_icone))
        b.setIconSize(QSize(16, 16))
        b.setCheckable(True)
        b.setAutoRaise(True)
        b.setToolTip(dica)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        return b

    def _grade_nas_plantas(self, ligada: bool) -> None:
        for planta in self._plantas():
            planta.botao_grade.setChecked(ligada)

    # --- layout (B.3) --------------------------------------------------------------------
    def paineis_inferiores(self) -> list[QDockWidget]:
        return [self.painel_ocorrencias, self.painel_processamento, self.painel_comandos, self.painel_tabelas,
                self.painel_central]

    def alternar_ocorrencias(self) -> None:
        """Botão de ocorrências da barra de estado (D.2R): abre ou recolhe os painéis de baixo."""
        visivel = self.painel_ocorrencias.isVisible()
        for dock in self.paineis_inferiores():
            dock.setVisible(not visivel)
        if not visivel:
            self.painel_ocorrencias.raise_()

    def _atualizar_botao_ocorrencias(self) -> None:
        try:
            n = self.lista_ocorrencias.count()
        except RuntimeError:   # janela sendo destruída
            return
        self.botao_ocorrencias.setText(f" {n}")
        self.botao_ocorrencias.setToolTip(f"Ocorrências: {n} (clique para abrir ou recolher o painel)")

    def minimizar_ribbon(self, sim: bool | None = None) -> None:
        """Ctrl+F1 ou duplo clique numa aba (D.2R): o ribbon fica só com a linha de abas."""
        self.ribbon.minimizar(not self.ribbon.minimizado if sim is None else sim)
        self.configuracoes.setValue("interface/ribbon_minimizado", self.ribbon.minimizado)

    def area_maxima(self) -> None:
        """F11 (D.2R): esconde painéis e recolhe o ribbon; de novo, volta como estava."""
        guardado = self._antes_da_area_maxima
        if guardado is None:
            self._antes_da_area_maxima = ([d for d in self.paineis() if d.isVisible()], self.ribbon.minimizado)
            for dock in self.paineis():
                dock.hide()
            self.ribbon.minimizar(True)
            self.statusBar().showMessage("Área de trabalho máxima: F11 volta os painéis", 4000)
        else:
            visiveis, minimizado = guardado
            for dock in visiveis:
                dock.show()
            self.ribbon.minimizar(minimizado)
            self._antes_da_area_maxima = None

    def paineis(self) -> list[QDockWidget]:
        return [self.painel_projeto, self.painel_itens, self.painel_propriedades, self.painel_ocorrencias,
                self.painel_processamento, self.painel_comandos, self.painel_tabelas, self.painel_central]

    def salvar_layout_do_usuario(self) -> None:
        self.configuracoes.setValue("janela/geometria", self.saveGeometry())
        self.configuracoes.setValue("janela/estado", self.saveState(VERSAO_LAYOUT))
        self.configuracoes.setValue("janela/versao_layout", VERSAO_LAYOUT)
        self.configuracoes.sync()

    def restaurar_layout_do_usuario(self) -> bool:
        if self.configuracoes.value("janela/versao_layout", 0, type=int) != VERSAO_LAYOUT:
            return False  # layout salvo de outra versão: fica o padrão
        geometria = self.configuracoes.value("janela/geometria")
        estado = self.configuracoes.value("janela/estado")
        if geometria is not None:
            self.restoreGeometry(geometria)
        return bool(estado is not None and self.restoreState(estado, VERSAO_LAYOUT))

    def restaurar_layout_padrao(self) -> None:
        self.restoreState(self._estado_padrao, VERSAO_LAYOUT)
        self._antes_da_area_maxima = None   # D.2R: o padrão encerra o modo F11
        for dock in self.paineis():
            dock.setFloating(False)
            dock.setVisible(dock not in self.paineis_inferiores())   # D.2R: os de baixo recolhidos
        self.painel_ocorrencias.raise_()
        self._aplicar_perfil_de_area()
        self.statusBar().showMessage("Layout padrão restaurado", 4000)

    def abrir_propostas_ia(self) -> None:
        """M.2b: painel Propostas da IA (nível da sessão, aceitar e recusar), à direita."""
        from estructo_ui.mcp_sessao import PainelPropostasIA
        if self.dock_ia is None:
            self.painel_ia = PainelPropostasIA(self.sessao_ia)
            self.dock_ia = self._dock("Propostas da IA", "dockPropostasIA", self.painel_ia,
                                      Qt.DockWidgetArea.RightDockWidgetArea)
            self.dock_ia.visibilityChanged.connect(self.painel_ia.ao_mostrar)
        self.dock_ia.show()
        self.dock_ia.raise_()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if not self.pode_descartar_alteracoes():
            evento.ignore()
            return
        self.sessao_ia.desligar()        # M.2b: o servidor MCP para com a janela e o arquivo de conexão some
        if self._antes_da_area_maxima is not None:
            self.area_maxima()   # D.2R: sai do F11 antes de gravar o layout, senão os painéis somem na volta
        self._devolver_propriedades()   # J.16: o painel flutuante volta à lateral antes de gravar o layout
        self.salvar_layout_do_usuario()
        for i in range(1, self.abas_centrais.count()):        # I.3: Finalize das janelas VTK
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.fechar_vistas3d()
        if shiboken6.isValid(self.vista_principal):
            self.vista_principal.fechar()
        for janela in list(self.janelas_3d):
            janela.close()
        super().closeEvent(evento)

    # --- aba Ver no estilo do Revit (D.2M) --------------------------------------------------
    def trocar_tema(self, nome: str | None = None) -> None:
        """VIS-02: claro ↔ escuro. A escolha fica nas preferências e vale na próxima abertura."""
        from PySide6.QtWidgets import QApplication
        from estructo_ui.tema import tema_atual
        from estructo_ui.tema.qt import aplicar_tema
        nome = nome if isinstance(nome, str) else ("claro" if tema_atual() == "escuro" else "escuro")
        aplicar_tema(QApplication.instance(), nome)
        self.configuracoes.setValue("interface/tema", nome)
        self.vista_principal.definir_fundo_escuro(self.vista_principal.fundo_escuro)
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.definir_arranjo(aba.arranjo)
        self.statusBar().showMessage(f"Tema {nome}", 3000)

    def arranjo_modelador(self) -> str:
        from estructo.vistas import ARRANJO_PADRAO, ARRANJOS_MODELADOR
        valor = str(self.configuracoes.value("interface/arranjo", ARRANJO_PADRAO))
        return valor if valor in ARRANJOS_MODELADOR else ARRANJO_PADRAO

    def definir_arranjo(self, arranjo: str) -> None:
        """VIS-03/MOD-05: janelas do modelador (só planta, planta e 3D, planta e elevação)."""
        self.configuracoes.setValue("interface/arranjo", arranjo)
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao) and aba.alvo.modelador:
                aba.definir_arranjo(arranjo)
                for vista in list(aba.vistas3d.values()) + list(aba.plantas.values()):
                    vista.selecionar(self._selecao_3d)
        self.statusBar().showMessage(f"Vistas lado a lado: {arranjo}", 3000)

    @property
    def plotagem_ligada(self) -> bool:
        return getattr(self, "estado_plotagem", "modelador") == "formas"

    def definir_estado_plotagem(self, estado: str) -> None:
        """J.14b: o estado do esquema de plotagem (modelador, verificação ou fôrmas) em todas as plantas do editor
        aberto e nas que abrirem depois."""
        self.estado_plotagem = estado
        for planta in self._todas_as_plantas():
            planta.definir_estado_plotagem(estado)
        if estado == "formas":
            self._arranjar_titulos_na_fundacao()
        from estructo.desenho.esquema_plotagem import NOMES_ESTADOS
        self.statusBar().showMessage(f"Esquema de plotagem: {NOMES_ESTADOS[estado]}", 4000)

    def _arranjar_titulos_na_fundacao(self) -> None:
        """Ctrl+P (pedido de 21/11/2026 23h37): nas plantas com sapata ou bloco, o título do pilar que nasce na fundação
        vai para logo abaixo do rótulo dela (`VistaPlanta.arranjo_na_fundacao`) e fica gravado no modelo
        (`deslocamento_titulo_nascimento`, um comando só, que se desfaz); o que já foi arranjado ou movido fica."""
        from estructo.modelo import comandos as cm
        for planta in self._todas_as_plantas():
            ed = getattr(planta, "edificio", None)
            if ed is None or not hasattr(planta, "arranjo_na_fundacao"):
                continue
            pav = next((p for p in ed.pavimentos if p.id == planta.pavimento_ativo), None)
            if pav is None or not (getattr(pav, "blocos", None) or getattr(pav, "sapatas", None)):
                continue
            novos = planta.arranjo_na_fundacao()
            if not novos:
                continue
            alterados = []
            for ident, desl in novos.items():
                alterados.extend(cm.alterar(ed, ident, deslocamento_titulo_nascimento=desl).alterados)
            self._executar_dominio(cm.Diferenca("Títulos dos pilares junto das fundações", ed.id,
                                                alterados=tuple(alterados)))

    def _sem_edicao_nas_formas(self, diferenca=None, anotacao: bool = False) -> bool:
        """J.14b: fôrmas (Ctrl+P) sem edição de modelagem; avisa e devolve True quando é para recusar. Pedido de
        11/11/2026 19h20: a edição de anotação (cotas, textos, legendas, eixos, cortes, posição dos títulos) é livre."""
        from estructo.modelo.comandos import so_anotacao
        if not self.plotagem_ligada or anotacao or (diferenca is not None and so_anotacao(diferenca)):
            return False
        self.statusBar().showMessage("Fôrmas (Ctrl+P) não edita a modelagem (só anotações): Ctrl+P volta ao "
                                     "modelador", 5000)
        return True

    def alternar_plotagem(self) -> bool:
        """Ctrl+P (pedido de 11/11/2026): liga ou desliga o estado fôrmas do esquema de plotagem (J.14b; substitui a
        tabela de penas da D-62). Devolve se ficou ligado."""
        self.definir_estado_plotagem("modelador" if self.plotagem_ligada else "formas")
        return self.plotagem_ligada

    def alternar_verificacao(self) -> bool:
        """Ctrl+Shift+V (J.14b): liga ou desliga o estado verificação. Devolve se ficou ligado."""
        ligada = getattr(self, "estado_plotagem", "modelador") == "verificacao"
        self.definir_estado_plotagem("modelador" if ligada else "verificacao")
        return not ligada

    def _todas_as_plantas(self) -> list:
        plantas = []
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                plantas += [p for p in aba.plantas.values() if shiboken6.isValid(p)]
        return plantas

    def menu_arranjo(self) -> QMenu:
        from estructo.vistas import ARRANJOS_MODELADOR
        menu = QMenu("Vistas lado a lado", self)
        atual = self.arranjo_modelador()
        for arranjo in ARRANJOS_MODELADOR:
            acao = menu.addAction(arranjo)
            acao.setCheckable(True)
            acao.setChecked(arranjo == atual)
            acao.triggered.connect(lambda _=False, a=arranjo: self.definir_arranjo(a))
        return menu

    def _mostrar_menu_arranjo(self) -> None:
        botao = self.ribbon.ancora("ver.lado_a_lado")
        self._menu_arranjo = self.menu_arranjo()
        self._menu_arranjo.popup(botao.mapToGlobal(botao.rect().bottomLeft()))

    def editar_parametros_visualizacao(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.parametros_visualizacao import JanelaParametrosVisualizacao, SubstituirModelosVista
        janela = JanelaParametrosVisualizacao(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirModelosVista(self.projeto, janela.modelos))

    def grupos_parametros_planta(self) -> dict:
        """Predefinido 1, Predefinido 2 e o padrão dos parâmetros da planta, gravados no programa (fora do projeto)."""
        import json
        grupos = {}
        if not hasattr(self, "configuracoes"):
            return grupos
        for nome in ("Predefinido 1", "Predefinido 2", "padrao"):
            texto = self.configuracoes.value(f"parametros_planta/{nome}", "")
            try:
                dados = json.loads(str(texto)) if texto else None
            except ValueError:
                dados = None
            if isinstance(dados, dict):
                grupos[nome] = dados
        return grupos

    def titulos_parametros_planta(self) -> dict[str, str]:
        """D-72 (11/11/2026 19h00): títulos que o usuário deu ao Predefinido 1 e 2, gravados no programa."""
        if not hasattr(self, "configuracoes"):
            return {}
        return {n: str(t) for n in ("Predefinido 1", "Predefinido 2")
                if (t := self.configuracoes.value(f"parametros_planta/titulo/{n}", ""))}

    def gravar_titulo_parametros_planta(self, nome: str, titulo: str) -> None:
        if not hasattr(self, "configuracoes"):
            return
        if titulo:
            self.configuracoes.setValue(f"parametros_planta/titulo/{nome}", titulo)
        else:
            self.configuracoes.remove(f"parametros_planta/titulo/{nome}")

    # Redefinir padrão do aplicativo (D-72, Eng. Rodrigo em 11/11/2026 19h00): o que não volta ao de instalação
    CHAVES_MANTIDAS_NA_REDEFINICAO = ("templates/recentes", "recentes", "janela/")

    def redefinir_padrao_do_aplicativo(self, confirmar: bool = True) -> bool:
        """Apaga as preferências gravadas no programa (padrões do usuário: parâmetros e grupos da planta, estilos de
        anotação, cotas, camadas, cargas, atalhos, tema, arranjo das janelas...); voltam os de instalação. Ficam os
        arquivos recentes e a posição da janela. Os projetos não mudam."""
        if not hasattr(self, "configuracoes"):
            return False
        if confirmar and QMessageBox.question(
                self, "Redefinir padrão do aplicativo",
                "Todas as preferências gravadas no programa voltam às de instalação (parâmetros da planta, "
                "Predefinidos, estilos de anotação, cotas, camadas, atalhos, tema...). Os projetos não mudam.\n\n"
                "Redefinir agora?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return False
        for chave in self.configuracoes.allKeys():
            if not chave.startswith(self.CHAVES_MANTIDAS_NA_REDEFINICAO):
                self.configuracoes.remove(chave)
        self.configuracoes.sync()
        self.statusBar().showMessage("Padrões de instalação restaurados; algumas preferências valem ao reabrir o "
                                     "Estructo", 8000)
        return True

    def gravar_grupo_parametros_planta(self, nome: str, valores: dict) -> None:
        import json
        if hasattr(self, "configuracoes"):
            self.configuracoes.setValue(f"parametros_planta/{nome}", json.dumps(valores, sort_keys=True))

    def editar_parametros_planta(self, planta=None) -> None:
        """Parâmetros de visualização da planta (pedidos de 11/11/2026 10h02 e 10h16, modelo TQS): o que aparece na
        vista, item a item. Sem planta aberta, abre os modelos de vista do projeto."""
        planta = planta or self._planta_de_trabalho()
        if planta is None:
            self.editar_parametros_visualizacao()
            return
        janela = self.executar_janela_parametros_planta(planta)
        if janela is not None:
            planta.definir_parametros_visualizacao(janela.valores())

    def executar_janela_parametros_planta(self, planta):
        from estructo_ui.janelas.parametros_planta import JanelaParametrosPlanta
        janela = JanelaParametrosPlanta(planta.parametros_efetivos(), planta.esquema(), self.grupos_parametros_planta(),
                                        self, titulos=self.titulos_parametros_planta())
        janela.grupoGravado.connect(self.gravar_grupo_parametros_planta)
        janela.tituloMudou.connect(self.gravar_titulo_parametros_planta)
        return janela if janela.exec() else None

    def _atualizar_modelos_nos_editores(self) -> None:
        if self.projeto is None:
            return
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.definir_modelos(self.projeto.modelos_vista)

    def _mostrar_menu_paineis(self) -> None:
        botao = self.ribbon.ancora("janela.paineis")
        self.menu_paineis.popup(botao.mapToGlobal(botao.rect().bottomLeft()))

    # --- seleção ↔ inspector (B.6) --------------------------------------------------------
    def _ao_selecionar(self) -> None:
        itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
        # P.13c: outro edifício escolhido: a Central do anterior sai da tela (volta com Central de avisos)
        central_id = getattr(self, "central_edificio_id", None)
        if central_id is not None and self.projeto is not None:
            e = self._edificio_selecionado()
            if e is not None and e.id != central_id:
                from estructo import avisos as av
                self.central, self.central_edificio_id = av.Central(), None
                self.central_avisos.mostrar(self.central)
                self._atualizar_marcadores()
        if self._contexto_antes_do_comando is None:   # D.2R: com comando de criação ativo a aba Colocar fica
            self._contexto_da_selecao(itens)
        if not self._do_3d:
            self._fora_da_arvore = frozenset()      # seleção feita na árvore: a laje clicada no 3D sai
        if not (self._do_3d and not itens):
            self._atualizar_vista(itens)            # clique no 3D que esvazia a árvore: a vista continua no edifício
        self._sincronizar_selecao_3d(itens)
        if not itens and self._fora_da_arvore:
            self._mostrar_fora_da_arvore()
        elif not itens:
            self.inspector.limpar()
        elif itens == [self.item_projeto]:
            if self.projeto is None:
                self.inspector.limpar(SEM_PROJETO, "Use Novo (Ctrl+N) ou Abrir (Ctrl+O) na aba Projeto.")
            else:
                self.inspector.mostrar(DESCRICAO_PROJETO, [atributos_do_projeto(self.projeto)],
                                       self.projeto.obra.nome or "(obra sem nome)")
        elif self._tipo_da_selecao(itens) in ("pilar", "viga"):
            self._mostrar_elementos([i.data() for i in itens])
        elif self._tipo_da_selecao(itens) == "objeto_volumetria":       # N.2
            objetos = [o for o in (self._elemento_fora_da_arvore(i.data()[-1]) for i in itens) if o is not None]
            if objetos:
                self.inspector.mostrar(vol_ui.descricao_para(objetos),
                                       [vol_ui.AtributosVolumetria(o, self._pavimento_do_objeto(o)) for o in objetos],
                                       objetos[0].nome)
        elif self._tipo_da_selecao(itens) == "referencia_externa":        # P.17g
            self._mostrar_referencias([i.data() for i in itens])
        elif len(itens) == 1 and isinstance(itens[0].data(), tuple) and itens[0].data()[0] == "grupo":
            self.inspector.limpar(itens[0].text(), "Os elementos e suas propriedades entram com o "
                                  "editor (G05A).")
        elif len(itens) == 1:
            self.inspector.limpar(itens[0].text(), "Os dados deste item entram nas janelas de entrada da Fase C.")
        else:
            self.inspector.limpar(f"{len(itens)} itens selecionados", "Seleção de tipos diferentes.")

    # --- seleção cruzada com as vistas 3D (I.4) ------------------------------------------------
    def _vistas_3d(self) -> list:
        vistas = []
        if shiboken6.isValid(self.vista_principal) and self.vista_principal.vista3d is not None:
            vistas.append(self.vista_principal.vista3d)
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                vistas.extend(v for v in aba.vistas3d.values() if shiboken6.isValid(v))
        vistas.extend(j.vista for j in self.janelas_3d if shiboken6.isValid(j))
        return vistas

    def abrir_vista3d_em_janela(self, edificio=None):
        """Vista 3D do edifício mostrado (ou do pavimento de trabalho) numa janela própria (VIS-05)."""
        from estructo_ui.vista3d.janela import JanelaVista3D
        edificio = edificio or self.vista_principal.edificio or self._edificio_de_trabalho()
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = self.pavimento_atual if any(p.id == self.pavimento_atual for p in edificio.pavimentos) else None
        janela = JanelaVista3D(edificio, pav, self.vista_principal.fundo_escuro)
        janela.vista.elementoClicado.connect(self._ao_clicar_elemento)
        janela.vista.pedirEstilos.connect(self.editar_estilos_3d)
        janela.vista.comandoModelo.connect(self.comando_da_barra_3d)
        janela.vista.selecionar(self._selecao_3d)
        janela.fechada.connect(lambda j: self.janelas_3d.remove(j) if j in self.janelas_3d else None)
        self.janelas_3d.append(janela)
        janela.show()
        return janela

    def _sincronizar_selecao_3d(self, itens) -> None:
        ids = {d[-1] for d in (i.data() for i in itens)
               if isinstance(d, tuple) and d and d[0] in ("pilar", "viga", "objeto_volumetria")}
        self._selecao_3d = frozenset(ids) | self._fora_da_arvore
        for vista in self._vistas_3d():
            if vista.cena.edificio is not None:
                vista.selecionar(self._selecao_3d)
        for planta in self._plantas():
            planta.selecionar(self._selecao_3d)
        self.tabelas.selecionar(self._selecao_3d)

    # Capturas da barra de estado → snaps da planta (J.1; J.19: o nome da captura é o tipo do snap)
    def _snaps_das_capturas(self) -> set[str]:
        return {n for n, c in self.capturas.items() if c.isChecked()}

    def _capturas_gravadas(self) -> set[str]:
        """J.19: os modos ligados da última sessão (gravados no programa); de fábrica, CAPTURAS_PADRAO."""
        from estructo.geometria.snaps import normalizar_ativos
        try:
            valor = self.configuracoes.value("capturas/ligadas", None)
        except Exception:                                # noqa: BLE001 — sem configurações: o padrão
            valor = None
        if valor is None:
            return set(CAPTURAS_PADRAO)
        lista = [valor] if isinstance(valor, str) else list(valor)
        return {t for t in normalizar_ativos(x for x in lista if x) if t in ICONES_CAPTURA}

    def raio_de_captura(self) -> int:
        try:
            return max(3, min(30, int(self.configuracoes.value("capturas/raio_px", 10))))
        except (TypeError, ValueError):
            return 10

    def _capturas_mudaram(self) -> None:
        if getattr(self, "_aplicando_capturas", False):
            return
        try:
            self.configuracoes.setValue("capturas/ligadas", sorted(self._snaps_das_capturas()) or [""])
        except Exception:                                # noqa: BLE001
            pass
        self._snaps_nas_plantas()

    def definir_capturas(self, ligadas, raio_px: int | None = None) -> None:
        """Liga só os modos dados (a caixa de configuração, Ligar todos e Limpar) e, se vier, o raio em pixels."""
        self._aplicando_capturas = True
        try:
            for nome, acao in self.capturas.items():
                acao.setChecked(nome in ligadas)
        finally:
            self._aplicando_capturas = False
        if raio_px is not None:
            try:
                self.configuracoes.setValue("capturas/raio_px", int(raio_px))
            except Exception:                            # noqa: BLE001 — sem configurações: só nesta sessão
                pass
        self._capturas_mudaram()

    def abrir_janela_capturas(self, janela) -> bool:
        """Gancho dos testes: mostra a caixa de configuração e diz se foi confirmada."""
        return bool(janela.exec())

    def configurar_capturas(self) -> None:
        """J.19: caixa de configuração dos modos de captura (como a do AutoCAD): os modos com ícone, Ligar todos,
        Limpar e o raio de captura."""
        from estructo_ui.janelas.capturas import JanelaCapturas
        janela = JanelaCapturas(ICONES_CAPTURA, self._snaps_das_capturas(), self.raio_de_captura(), self)
        if self.abrir_janela_capturas(janela):
            self.definir_capturas(janela.ligadas(), janela.raio_px())

    # --- J.19c: Transformação global (origem compartilhada) -----------------------------------------
    def referencial(self):
        from estructo.geometria.coordenadas import Referencial, do_projeto
        return do_projeto(self.projeto) if self.projeto is not None else Referencial()

    def _referencial_na_planta(self, planta) -> None:
        planta.referencias_visiveis = getattr(self, "referencias_visiveis", True)   # planta aberta depois do botão
        novo = (self.referencial(), hasattr(self, "botao_compartilhada") and self.botao_compartilhada.isChecked())
        if (getattr(planta, "referencial", None), getattr(planta, "coordenadas_compartilhadas", None)) == novo:
            return          # nada mudou: qualquer alteração das configurações chega aqui, até no meio de um rebuild
        planta.referencial, planta.coordenadas_compartilhadas = novo
        if getattr(planta, "ponto_cursor", None) is not None:
            planta._atualizar_marcador()

    def _referencial_nas_plantas(self) -> None:
        for planta in self._plantas():
            self._referencial_na_planta(planta)

    def abrir_janela_transformacao(self, janela) -> int:
        """Gancho dos testes: mostra a caixa e devolve o resultado (0 cancelar, 1 OK, 2 ponto conhecido)."""
        return int(janela.exec())

    def transformacao_global(self) -> bool:
        """J.19c (pedido de 11/11/2026 20h52): origem compartilhada do projeto, para o IFC e o DXF caírem na origem
        da arquitetura. "Ponto conhecido…" pede o clique na planta e depois as coordenadas dele."""
        from estructo_ui.janelas.transformacao_global import (
            MOVER_MODELO, PEDIR_PONTO, JanelaMoverModelo, JanelaTransformacaoGlobal)
        if self.projeto is None:
            return False
        janela = JanelaTransformacaoGlobal(self.referencial(), None, self)
        resultado = self.abrir_janela_transformacao(janela)
        if resultado == MOVER_MODELO:
            mover = JanelaMoverModelo(self)
            if self.abrir_janela_transformacao(mover) == 1 and mover.valores() is not None:
                dx, dy, angulo, centro = mover.valores()
                return self.mover_modelo(dx, dy, angulo, centro)
            return False
        if resultado == PEDIR_PONTO:
            planta = self._planta_de_trabalho()
            if planta is None:
                self.statusBar().showMessage("Abra o modelador na planta para clicar o ponto conhecido", 5000)
                return False
            planta.iniciar_ponto_da_origem()
            return True
        if resultado:
            return self.definir_origem_compartilhada(janela.referencial())
        return False

    def _origem_pelo_ponto(self, ponto) -> bool:
        from estructo_ui.janelas.transformacao_global import JanelaTransformacaoGlobal
        janela = JanelaTransformacaoGlobal(self.referencial(), ponto, self)
        if self.abrir_janela_transformacao(janela) == 1:
            return self.definir_origem_compartilhada(janela.referencial())
        return False

    def mover_modelo(self, dx: float, dy: float, angulo: float = 0.0, centro=(0.0, 0.0)) -> bool:
        """J.19d: o edifício de trabalho inteiro gira e anda (comando de domínio `transformar_edificio`); os cortes
        desenhados vão junto, na mesma ação do Ctrl+Z."""
        import copy
        import math
        from estructo.modelo import comandos as cm
        edificio = self._edificio_de_trabalho()
        if edificio is None:
            return False
        try:
            dif = cm.transformar_edificio(edificio, dx, dy, angulo, centro)
            cm.Historico(copy.deepcopy(self.projeto)).executar(copy.deepcopy(dif))   # recusa antes de abrir a macro
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        c, s_ = math.cos(angulo), math.sin(angulo)

        def ponto(p):
            u = (p[0] - centro[0], p[1] - centro[1])
            return (centro[0] + c * u[0] - s_ * u[1] + dx, centro[1] + s_ * u[0] + c * u[1] + dy)
        donos = [d for d in (edificio, *edificio.pavimentos) if getattr(d, "cortes", None)]
        self.pilha_desfazer.beginMacro(dif.descricao)
        ok = self._executar_dominio(dif)
        for dono in donos if ok else ():
            novos = [copy.deepcopy(k) for k in dono.cortes]
            for k in novos:
                k.a, k.b = ponto(k.a), ponto(k.b)
            self.pilha_desfazer.push(AlterarValor(f"Cortes em {dono.nome}", f"cortes:{dono.id}",
                                                  lambda d=dono: list(d.cortes), self._escrever_cortes(dono), novos))
        self.pilha_desfazer.endMacro()
        return ok

    def definir_origem_compartilhada(self, ref) -> bool:
        """Grava X, Y e rotação no projeto (Ctrl+Z das configurações, como os Dados do projeto)."""
        import math
        if self.projeto is None or not all(math.isfinite(v) for v in (ref.x0, ref.y0, ref.rotacao)):
            return False
        pilha = self.pilha_configuracoes
        pilha.beginMacro("Transformação global")
        pilha.push(Avisar(ao_desfazer=self._referencial_nas_plantas))
        for nome, valor in (("origem_x", ref.x0), ("origem_y", ref.y0), ("rotacao_origem", ref.rotacao)):
            pilha.push(AlterarValor(f"Alterar {nome}", f"projeto:{nome}", lambda n=nome: getattr(self.projeto, n),
                                    lambda v, n=nome: setattr(self.projeto, n, v), float(valor)))
        pilha.push(Avisar(ao_refazer=self._referencial_nas_plantas))
        pilha.endMacro()
        self.projeto.registrar_alteracao()
        self.statusBar().showMessage("Origem compartilhada gravada", 4000)
        return True

    def _snaps_nas_plantas(self) -> None:
        for planta in self._plantas():
            planta.raio_snap_px = self.raio_de_captura()
            planta.definir_snaps(self._snaps_das_capturas())

    def _ligar_planta(self, planta) -> None:
        self._seletor_de_pavimento_na_barra(planta)
        planta.botao_grade.setChecked(self.botao_grade.isChecked())   # a grade segue o botão da barra de estado
        planta.medidaFeita.connect(lambda m, p=planta: self.statusBar().showMessage(
            f"Distância medida: {p._formatar_coordenada(m)} {unidade_de_apresentacao('coordenada')}", 15000))
        if getattr(self, "estado_plotagem", "modelador") != "modelador":   # planta nova segue o Ctrl+P / Ctrl+Shift+V
            planta.definir_estado_plotagem(self.estado_plotagem)
        QTimer.singleShot(0, self._atualizar_marcadores)   # J.6: o 3D do mesmo arranjo nasce logo depois da planta
        planta.raio_snap_px = self.raio_de_captura()
        self._referencial_na_planta(planta)                 # J.19c
        planta.origemEscolhida.connect(lambda x, y: self._origem_pelo_ponto((x, y)))
        planta.definir_snaps(self._snaps_das_capturas())
        planta.cursorMudou.connect(lambda texto: self.coordenadas.setText(texto or "X = —   Y = —   Z = —"))
        planta.snapsMudaram.connect(lambda ligados: self.capturas["Ortogonal"].setChecked("Ortogonal" in ligados))
        planta.rotuloMovido.connect(lambda ident, desl, p=planta: self._mover_titulo(p, ident, desl))
        planta.apagarPedido.connect(self.apagar_selecao)
        planta.menuPedido.connect(lambda gpos, ident, canto, p=planta: self.menu_da_planta(p, ident, canto).popup(gpos))
        planta.filtro_tipos = self.tipos_do_filtro() if hasattr(self, "filtro_selecao") else None
        planta.caixaSelecionou.connect(lambda ids, aditivo: self._selecionar_do_3d(
            (self._selecao_3d | frozenset(ids)) if aditivo else frozenset(ids)))
        planta.corteDesenhado.connect(lambda a, b, tipo, h, p=planta: self._criar_corte(p, a, b, tipo, h))
        planta.corteEditado.connect(self._editar_corte)
        planta.espelharPedido.connect(lambda a, b, p=planta: self._espelhar(p, a, b))
        planta.rodarPedido.connect(lambda c, ang, p=planta: self._rodar(p, c, ang))
        planta.escalarPedido.connect(lambda c, f, p=planta: self._escalar(p, c, f))
        # 11/11/2026: criado o texto, símbolo ou furo, volta ao Selecionar; cancelado ou recusado, segue no comando
        planta.desenhoPedido.connect(lambda tipo, estilo, pontos, p=planta: self._criar_desenho(p, tipo, estilo, pontos)
                                     and p.comando != "cota_continua" and p.ativar_selecionar())
        planta.verticeMovido.connect(lambda ident, k, ponto, p=planta: self._mover_vertice(p, ident, k, ponto))
        planta.parametrosPedidos.connect(lambda p=planta: self.editar_parametros_planta(p))
        planta.textoMultiplicado.connect(lambda ident, f, p=planta: self._multiplicar_texto(p, ident, f))
        planta.cadeadoClicado.connect(self.alternar_cadeado_da_cota)     # J.15g1
        planta.fonte_lancamento = self._opcoes_do_lancamento
        planta.moverPedido.connect(lambda a, b, p=planta: self._mover(p, a, b))
        planta.estenderPedido.connect(lambda a, b, caixa, p=planta: self._estender(p, a, b, caixa))
        planta.copiaBase.connect(lambda ponto, p=planta: self._copia_base(p, ponto))
        planta.colarPedido.connect(lambda ponto, p=planta: self._colar(p, ponto))
        planta.textoComando.connect(self._letra_para_linha)
        planta.elementoLancado.connect(self._lancar)
        planta.lajeLancada.connect(lambda contorno, pos, p=planta: self._lancar_laje(p, contorno, pos))
        from estructo_ui import enchimentos_planta as ench          # P.14
        planta.enchimentoConcluido.connect(lambda lajes, p=planta: ench.distribuir(self, p, lajes))
        planta.cubetaPedida.connect(lambda x, y, p=planta: ench.inserir(self, p, x, y))
        planta.justapostasPedidas.connect(lambda x1, y1, x2, y2, p=planta: ench.justapostas(self, p, (x1, y1), (x2, y2)))
        planta.teclaLancamento.connect(self._tecla_lancamento)
        planta.repetirPedido.connect(self._repetir_comando)
        planta.escNoSelecionar.connect(self._encerrar_espera_de_selecao)
        planta.encontroClicado.connect(lambda ponto, a, b, p=planta: self._menu_de_apoio(p, ponto, a, b))
        planta.previaMudou.connect(lambda previa, p=planta: self._previa_no_3d(p, previa))
        planta.lancamentoEncerrado.connect(lambda: self.barra_opcoes.cancelar() if self.barra_opcoes.ativo else None)
        planta.selecionar(self._selecao_3d)

    def _criar_corte(self, planta, a, b, tipo: str = "local", profundidade: float = 0.0) -> None:
        """J.1c: corte novo na planta, com a próxima letra livre (A, B, …, Z, AA, …) entre os do pavimento e os do
        edifício; o corte do edifício vai para o edifício (aparece em todas as plantas). Desfaz com Ctrl+Z."""
        from estructo.modelo import CortePlanta
        if self._sem_edicao_nas_formas(anotacao=True):
            return
        ed = planta.edificio
        pav = next((p for p in ed.pavimentos if p.id == planta.pavimento_ativo), None) if ed else None
        if pav is None:
            return
        usados = {c.titulo for c in ed.cortes} | {c.titulo for p in ed.pavimentos for c in p.cortes}
        k = 0
        while True:
            letra, n = "", k
            while True:
                letra = chr(ord("A") + n % 26) + letra
                n = n // 26 - 1
                if n < 0:
                    break
            if letra not in usados:
                break
            k += 1
        dono = ed if tipo == "edificio" else pav
        escrever = self._escrever_cortes(dono)
        novo = list(dono.cortes) + [CortePlanta(letra, (float(a[0]), float(a[1])), (float(b[0]), float(b[1])),
                                                tipo, float(profundidade))]
        onde = ed.nome if tipo == "edificio" else pav.nome
        self.pilha_desfazer.push(AlterarValor(f"Corte {letra} em {onde}", f"cortes:{dono.id}",
                                              lambda dono=dono: list(dono.cortes), escrever, novo))
        self.statusBar().showMessage(f"Corte {letra} criado em {onde}.", 4000)

    def _escrever_cortes(self, dono):
        def escrever(cortes, dono=dono):
            dono.cortes = list(cortes)
            if self.projeto is not None:
                self.projeto.registrar_alteracao()
            for p in self._plantas():
                p.redesenhar()
        return escrever

    def _editar_corte(self, ident: str, a, b, profundidade: float) -> bool:
        if self._sem_edicao_nas_formas(anotacao=True):
            return False
        """J.1h: grips do corte (pontas e profundidade): uma ação que o Ctrl+Z desfaz; o corte segue escolhido."""
        import dataclasses
        corte, dono = self._corte_e_dono(ident)
        if corte is None:
            return False
        h = float(profundidade) if corte.tipo != "local" else 0.0
        novo = [dataclasses.replace(c, a=(float(a[0]), float(a[1])), b=(float(b[0]), float(b[1])), profundidade=h)
                if c.id == ident else c for c in dono.cortes]
        self.pilha_desfazer.push(AlterarValor(f"Editar corte {corte.titulo}", f"cortes:{dono.id}",
                                              lambda dono=dono: list(dono.cortes), self._escrever_cortes(dono), novo))
        self._selecionar_do_3d(frozenset({ident}))
        self.statusBar().showMessage(f"Corte {corte.titulo} alterado; Ctrl+Z desfaz", 4000)
        return True

    def _apagar_cortes(self, cortes: list[str], outros: list[str]) -> bool:
        if self._sem_edicao_nas_formas(anotacao=True):
            return False
        """J.1h: Delete com cortes escolhidos: saem numa ação só (Ctrl+Z desfaz); os elementos escolhidos junto ficam
        para um segundo Delete (a pilha do modelo é outra, MOD-21)."""
        donos: dict[int, tuple] = {}
        for ident in cortes:
            corte, dono = self._corte_e_dono(ident)
            donos.setdefault(id(dono), (dono, set()))[1].add(ident)
        titulos = sorted(self._corte_e_dono(i)[0].titulo for i in cortes)
        self.pilha_desfazer.beginMacro(f"Apagar corte(s) {', '.join(titulos)}")
        for dono, apagados in donos.values():
            novo = [c for c in dono.cortes if c.id not in apagados]
            self.pilha_desfazer.push(AlterarValor(f"Apagar cortes em {dono.nome}", f"cortes:{dono.id}",
                                                  lambda dono=dono: list(dono.cortes), self._escrever_cortes(dono),
                                                  novo))
        self.pilha_desfazer.endMacro()
        self._selecionar_do_3d(frozenset(outros))
        resto = f"; {len(outros)} elemento(s) seguem escolhidos" if outros else ""
        self.statusBar().showMessage(f"Corte(s) {', '.join(titulos)} apagado(s){resto}; Ctrl+Z desfaz", 5000)
        return True

    def _mover_titulo(self, planta, ident: str, deslocamento) -> None:
        """Grip do título da viga: o deslocamento fica no modelo, com desfazer (ação do modelo, MOD-21)."""
        from estructo.modelo import comandos as cm
        if planta.edificio is None:
            return
        marca = pl_marca_nivel_do_id(ident)
        if marca is not None:                          # marca de nível da laje: o grip leva o arrasto (10/11/2026)
            if deslocamento is not None:
                self._mover_marca_nivel(planta, marca, deslocamento)
            return
        dono = pl_elemento_da_dimensao(ident)
        if dono is not None:                           # grip da dimensão: só ela anda (10/11/2026)
            self._executar_dominio(cm.alterar(planta.edificio, dono, deslocamento_dimensao=deslocamento))
            return
        obj = cm.localizar(planta.edificio, ident)[3]
        if getattr(obj, "sem_contorno", False):       # J.3c: laje só com o título: o ponto dele anda
            if deslocamento is None:
                self.statusBar().showMessage(f"{obj.nome} está sem contorno: o título não tem posição automática", 4000)
                return
            x, y = obj.ponto_titulo
            self._executar_dominio(cm.alterar(planta.edificio, ident,
                                              ponto_titulo=(x + deslocamento[0], y + deslocamento[1])))
            return
        campo = planta.campo_do_titulo(ident) if hasattr(planta, "campo_do_titulo") else "deslocamento_titulo"
        self._executar_dominio(cm.alterar(planta.edificio, ident, **{campo: deslocamento}))

    def _marcas_da_laje(self, planta, laje) -> list:
        """Marcas de nível gravadas da laje (deslocamentos do centroide, m); a automática vira gravada aqui."""
        from estructo import planta as pl
        from estructo.geometria import poligonos as pg
        if laje.marcas_nivel is not None:
            return [tuple(m) for m in laje.marcas_nivel]
        figura = next((f for f in planta.figuras if f.elemento_id == laje.id and f.camada == "ativo"), None)
        if figura is None or len(laje.contorno) < 3:
            return []
        c = pg.centroide(laje.contorno)
        return [(x - c[0], y - c[1]) for x, y in planta.posicoes_marcas_nivel(figura)]

    def _mover_marca_nivel(self, planta, marca, deslocamento) -> bool:
        from estructo.modelo import comandos as cm
        laje_id, k = marca
        laje = cm.localizar(planta.edificio, laje_id)[3]
        marcas = self._marcas_da_laje(planta, laje)
        if not 0 <= k < len(marcas):
            return False
        marcas[k] = (marcas[k][0] + deslocamento[0], marcas[k][1] + deslocamento[1])
        return self._executar_dominio(cm.alterar(planta.edificio, laje_id, marcas_nivel=marcas))

    def apagar_marcas_nivel(self, idents) -> bool:
        """Delete com marcas de nível escolhidas: sai só a marca, a laje fica (pedido de 10/11/2026)."""
        from estructo.modelo import comandos as cm
        planta = next((p for p in self._plantas() if set(idents) & set(getattr(p, "marcas_nivel_itens", {}))), None)
        if planta is None or planta.edificio is None:
            return False
        por_laje: dict[str, set[int]] = {}
        for ident in idents:
            laje_id, k = pl_marca_nivel_do_id(ident)
            por_laje.setdefault(laje_id, set()).add(k)
        alterados = []
        for laje_id, indices in por_laje.items():
            laje = cm.localizar(planta.edificio, laje_id)[3]
            marcas = [m for i, m in enumerate(self._marcas_da_laje(planta, laje)) if i not in indices]
            alterados += cm.alterar(planta.edificio, laje_id, marcas_nivel=marcas).alterados
        n = len(idents)
        dif = cm.Diferenca(f"Apagar {n} marca{'s' if n > 1 else ''} de nível", planta.edificio.id,
                           alterados=tuple(alterados))          # um Ctrl+Z desfaz o Delete inteiro (revisão m3)
        feito = self._executar_dominio(dif)
        self._selecionar_do_3d(frozenset())
        return feito

    def adicionar_marca_nivel(self, planta, ponto) -> bool:
        """Comando Nível da laje: a marca vai para o ponto clicado, na laje que o contém (10/11/2026)."""
        from estructo import planta as pl
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        pav = next((p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo), None)
        laje = next((lj for lj in (pav.lajes if pav else ()) if len(lj.contorno) >= 3
                     and pg.ponto_no_poligono(ponto, lj.contorno) != pg.FORA), None)
        if laje is None:
            self.statusBar().showMessage("Nível da laje: clique dentro de uma laje", 4000)
            return False
        c = pg.centroide(laje.contorno)
        marcas = self._marcas_da_laje(planta, laje) + [(ponto[0] - c[0], ponto[1] - c[1])]
        return self._executar_dominio(cm.alterar(planta.edificio, laje.id, marcas_nivel=marcas))

    def _plantas(self) -> list:
        """J.1: plantas de lançamento abertas nos modeladores."""
        return [p for i in range(1, self.abas_centrais.count()) if isinstance(self.abas_centrais.widget(i), EditorEmConstrucao)
                for p in self.abas_centrais.widget(i).plantas.values() if shiboken6.isValid(p)]

    def _dado_do_elemento(self, ident: str) -> tuple | None:
        """Nó da árvore do elemento (pilares e vigas; lajes e aberturas ainda não têm nó)."""
        for e in self.projeto.edificios if self.projeto else ():
            if any(p.id == ident for p in e.pilares):
                return ("pilar", e.id, ident)
            for pav in e.pavimentos:
                if any(v.id == ident for v in pav.vigas):
                    return ("viga", e.id, pav.id, ident)
        return None

    def mostrar_corte_no_3d(self, ident: str, planta=None):
        """J.1q (PLA-10): o corte da planta na vista 3D ao lado da planta (a do mesmo modelador; senão uma janela 3D
        própria): fica o que está na caixa de escopo do corte, de frente para o plano. Devolve a vista usada."""
        corte, _dono = self._corte_e_dono(ident)
        if corte is None:
            return None
        planta = planta if planta is not None else self._planta_de_trabalho()
        vista = None
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao) and planta is not None and aba.isAncestorOf(planta):
                vista = next((v for v in aba.vistas3d.values() if shiboken6.isValid(v) and not v.fechada), None)
        if vista is None:
            janela = self.abrir_vista3d_em_janela()
            vista = janela.vista if janela is not None else None
        if vista is None or not vista.mostrar_corte_da_planta(corte):
            self.statusBar().showMessage("Este corte não tem comprimento para mostrar no 3D", 4000)
            return None
        self.statusBar().showMessage(f"Corte {corte.titulo} no 3D; no menu Corte do 3D, desmarque para tirar", 5000)
        return vista

    def abrir_escada_em_3d(self, ident: str):
        """K.10e (pedido de 13/11/2026 16h42): a escada numa janela 3D própria, com a caixa de corte só em volta dela e
        dos elementos de apoio (`escadas.caixa_da_escada`), enquadrada. Devolve a janela, ou None."""
        from estructo.modelo import escadas as esc
        e = self._edificio_de_trabalho()
        if e is None:
            return None
        try:
            caixa = esc.caixa_da_escada(e, ident)
        except (LookupError, ValueError):
            caixa = None
        if caixa is None:
            self.statusBar().showMessage("Esta escada não tem geometria para mostrar no 3D", 4000)
            return None
        janela = self.abrir_vista3d_em_janela(e)
        if janela is None:
            return None
        janela.vista.ajustar_caixa_corte(*caixa)
        janela.vista.enquadrar([ident])
        nome = next((x.nome for p in e.pavimentos for x in p.escadas if x.id == ident), "")
        janela.setWindowTitle(f"Escada {nome} — 3D")
        self.statusBar().showMessage(f"Escada {nome} no 3D com a caixa de corte nela e nos apoios; arraste as faces "
                                     "da caixa para ver mais", 5000)
        return janela

    def ir_para_o_corte(self, ident: str):
        """Pedido de 11/11/2026 18h25 (botão direito na linha de corte › Ir para o Corte): a elevação na posição do
        corte, numa janela própria: o edifício inteiro, em projeção ortogonal, de frente para o plano do corte, só
        com o que está entre o plano e o fundo da caixa de escopo (a mesma região do Mostrar no 3D). Devolve a
        janela, ou None se o corte não tem comprimento."""
        corte, dono = self._corte_e_dono(ident)
        if corte is None:
            return None
        edificio = next((e for e in self.projeto.edificios if e is dono or dono in e.pavimentos), None)
        janela = self.abrir_vista3d_em_janela(edificio)
        if janela is None:
            return None
        if not janela.vista.mostrar_corte_da_planta(corte):
            janela.close()
            self.statusBar().showMessage("Este corte não tem comprimento para mostrar a elevação", 4000)
            return None
        janela.setWindowTitle(f"Estructo • Corte {corte.titulo} • {edificio.nome}")
        self.statusBar().showMessage(f"Corte {corte.titulo}: elevação na posição do corte", 5000)
        return janela

    def _corte_e_dono(self, ident: str):
        """J.1h: (corte, dono) do corte da planta com esse id (dono é o pavimento ou, no corte do edifício, o
        edifício); (None, None) se não é corte."""
        for e in self.projeto.edificios if self.projeto else ():
            for dono in (e, *e.pavimentos):
                corte = next((c for c in dono.cortes if c.id == ident), None)
                if corte is not None:
                    return corte, dono
        return None, None

    def _elemento_fora_da_arvore(self, ident: str):
        from estructo.modelo import cargas_internas as ci
        from estructo.modelo.enchimentos import cubeta_do_id, justaposta_do_id
        if ci.carga_do_id(ident) is not None:          # 23/11/2026: carga de dentro da laje ou da viga
            for e in self.projeto.edificios if self.projeto else ():
                try:
                    _pav, dono, lista, ks, cargas = ci.localizar(e, ident)
                except ComandoRecusado:
                    continue
                return CargaInternaPlanta(ident, dono, lista, ks, cargas)
            return None
        grupo = justaposta_do_id(ident)
        if grupo is not None:                          # P.14e: vigotas justapostas da treliçada
            laje = self._elemento_fora_da_arvore(grupo[0])
            n = getattr(laje, "nervura", None)
            return JustapostasLaje(laje, grupo[1]) if n is not None and 0 <= grupo[1] < len(n.justapostas) else None
        cubeta = cubeta_do_id(ident)
        if cubeta is not None:                         # P.14: cubeta da nervurada ou treliçada
            laje = self._elemento_fora_da_arvore(cubeta[0])
            n = getattr(laje, "nervura", None)
            return CubetaLaje(laje, cubeta[1]) if n is not None and 0 <= cubeta[1] < len(n.vazios) else None
        marca = pl_marca_nivel_do_id(ident)
        if marca is not None:                          # marca de nível da laje (10/11/2026): "Nível de L1"
            laje = self._elemento_fora_da_arvore(marca[0])
            return MarcaNivelLaje(laje, marca[1]) if laje is not None else None
        corte, _dono = self._corte_e_dono(ident)
        if corte is not None:
            return corte
        for e in self.projeto.edificios if self.projeto else ():
            for pav in e.pavimentos:
                for lista in (pav.lajes, pav.aberturas, pav.bordos, pav.desenhos, pav.furos_viga, pav.volumetria,
                              pav.escadas, pav.blocos, pav.muros, pav.sapatas, pav.vigas_alavanca,
                              pav.cortinas, pav.sondagens,    # P.6i2, P.6h1, P.17f
                              pav.cargas_pontuais, pav.impactos_pilar, pav.cargas_reservatorio,
                              pav.cargas_cobertura):          # 23/11/2026: as cargas soltas se escolhem
                    obj = next((o for o in lista if o.id == ident), None)
                    if obj is not None:
                        return obj
            eixo = next((x for x in e.eixos if x.id == ident), None)   # J.3i
            if eixo is not None:
                return eixo
        return None

    def comando_da_barra_3d(self, ident: str) -> bool:
        """Barra flutuante da vista 3D (pedido de 10/11/2026 04h54): o comando do modelo pedido pelo botão. Apagar é o
        Delete; os outros são os do ribbon (mover, copiar e espelhar pedem os pontos na planta, sobre a seleção)."""
        if ident == "editar.apagar":
            return bool(self.apagar_selecao())
        self.registro.executar(ident)
        return True

    def _ao_clicar_elemento(self, ident: str, aditivo: bool) -> None:
        """Clique do usuário numa vista (planta, 3D, editor): durante «Escolher na planta» dos apoios da escada (K.10c)
        o clique é a escolha; senão, a seleção (`_ao_clicar_no_3d`, que o próprio programa também chama)."""
        if getattr(self, "_escolha_apoio_escada", None) is not None:
            self._clique_na_escolha_de_apoio(ident)
            return
        self._ao_clicar_no_3d(ident, aditivo)

    def _ao_clicar_no_3d(self, ident: str, aditivo: bool) -> None:
        """Clique no 3D: escolhe o elemento (Ctrl soma ou tira); clique no vazio sem Ctrl limpa a seleção."""
        if aditivo:
            novo = self._selecao_3d ^ {ident} if ident else self._selecao_3d
        else:
            novo = frozenset({ident}) if ident else frozenset()
        self._selecionar_do_3d(novo)

    def _selecionar_do_3d(self, ids) -> None:
        """Leva uma seleção feita no 3D à árvore (e por ela ao inspector e às outras vistas 3D)."""
        from PySide6.QtCore import QItemSelection, QItemSelectionModel
        ids = frozenset(ids)
        if ids:                                      # outra seleção solta o ícone do plano de corte (revisão)
            for v in self._vistas_3d():
                if getattr(v, "icone_plano_escolhido", False):
                    v.escolher_icone_plano(False)
        dados = {i: self._dado_do_elemento(i) for i in ids}
        self._fora_da_arvore = frozenset(i for i, d in dados.items() if d is None
                                         and self._elemento_fora_da_arvore(i) is not None)
        procurados = [d for d in dados.values() if d is not None]
        selecao = QItemSelection()
        primeiro = None
        pilha = [self.nos["Edifícios"]] if procurados else []
        while pilha:
            item = pilha.pop()
            if item.data() in procurados:
                selecao.select(item.index(), item.index())
                primeiro = primeiro or item
            pilha.extend(item.child(k) for k in range(item.rowCount()))
        modelo = self.arvore.selectionModel()
        self._do_3d = True
        try:
            modelo.blockSignals(True)
            modelo.select(selecao, QItemSelectionModel.SelectionFlag.ClearAndSelect)
            modelo.blockSignals(False)
            self.arvore.viewport().update()
            if primeiro is not None:
                pai = primeiro.parent()
                while pai is not None:
                    self.arvore.expand(pai.index())
                    pai = pai.parent()
                self.arvore.scrollTo(primeiro.index())
                self.arvore.selectionModel().setCurrentIndex(primeiro.index(),
                                                             QItemSelectionModel.SelectionFlag.NoUpdate)
            self._ao_selecionar()
        finally:
            modelo.blockSignals(False)
            self._do_3d = False

    def _mostrar_fora_da_arvore(self) -> None:
        objetos = [self._elemento_fora_da_arvore(i) for i in sorted(self._fora_da_arvore)]
        objetos = [o for o in objetos if o is not None]
        from estructo.modelo import CortePlanta
        if objetos and all(isinstance(o, MarcaNivelLaje) for o in objetos):
            titulo = objetos[0].nome if len(objetos) == 1 else f"{len(objetos)} marcas de nível"
            self.inspector.limpar(titulo, "Marca de nível da laje: Delete apaga só a marca; o grip move; "
                                          "Lajes › Nível da laje põe outra.")
            return
        if objetos and all(isinstance(o, JustapostasLaje) for o in objetos):     # P.14e
            o = objetos[0]
            g = o.laje.nervura.justapostas[o.indice]
            titulo = o.nome if len(objetos) == 1 else f"{len(objetos)} grupos de vigotas justapostas"
            self.inspector.limpar(titulo, f"{g.quantidade} vigotas justapostas em {o.laje.nome}. Arraste para mover; "
                                          "Delete apaga; os blocos se redistribuem sozinhos.")
            return
        if objetos and all(isinstance(o, CubetaLaje) for o in objetos):     # P.14; P.14b: posição e tamanho
            o = objetos[0]
            titulo = o.nome if len(objetos) == 1 else f"{len(objetos)} cubetas"
            self.inspector.mostrar(jel.DESCRICAO_CUBETA, [jel.AtributosCubeta(c.laje, c.indice) for c in objetos],
                                   titulo)
            return
        from estructo.modelo.elementos import CargaCobertura, CargaPontual, CargaReservatorio, ImpactoPilar
        if objetos and all(isinstance(o, (CargaInternaPlanta, CargaPontual, CargaCobertura, CargaReservatorio,
                                          ImpactoPilar)) for o in objetos):     # 23/11/2026
            titulo = objetos[0].nome if len(objetos) == 1 else f"{len(objetos)} cargas"
            self.inspector.limpar(titulo, "Carga: dois cliques editam; arraste ou Mover leva; Delete apaga; Ctrl+Z "
                                          "desfaz. A carga da laje inteira e a da viga seguem o elemento.")
            return
        if objetos and all(isinstance(o, CortePlanta) for o in objetos):
            titulo = f"Corte {objetos[0].titulo}" if len(objetos) == 1 else f"{len(objetos)} cortes"
            self.inspector.limpar(titulo, "Delete apaga; os grips das pontas e da profundidade editam o corte.")
            return
        from estructo.modelo import Abertura, DesenhoPlanta, Eixo, Laje
        if objetos and all(isinstance(o, Eixo) for o in objetos):        # J.3i: o nome no painel
            e = next((e for e in self.projeto.edificios if any(x is objetos[0] for x in e.eixos)), None)
            self.inspector.mostrar(jel.DESCRICAO_EIXO, [jel.AtributosEixo(o, e) for o in objetos], objetos[0].nome)
            return
        if objetos and all(isinstance(o, DesenhoPlanta) and o.tipo == "Hachura" for o in objetos):   # 22/11/2026
            lista = self._hachuras_do_usuario()
            self.inspector.mostrar(jel.descricao_hachura([p.nome for p in lista]),
                                   [jel.AtributosDesenho(o, self._pavimento_do_objeto(o), lista) for o in objetos],
                                   objetos[0].nome)
            return
        if objetos and all(isinstance(o, DesenhoPlanta) and o.tipo == objetos[0].tipo for o in objetos):   # J.3h
            self.inspector.mostrar(jel.DESCRICOES_DESENHO[objetos[0].tipo],
                                   [jel.AtributosDesenho(o, self._pavimento_do_objeto(o)) for o in objetos],
                                   objetos[0].nome)
            return
        from estructo.modelo import Escada, FuroViga, ObjetoVolumetria
        from estructo.modelo.muros import Muro
        if objetos and all(isinstance(o, Muro) for o in objetos):                 # P.6c2
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]       # P.6c7d: com os níveis vinculados
            ed = self._edificio_do_pavimento(pares[0][1])
            self.inspector.mostrar(jel.com_pavimentos(jel.DESCRICAO_MURO, ed),
                                   [jel.AtributosMuro(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                                   objetos[0].nome)
            return
        from estructo.modelo.sondagens import Sondagem
        if objetos and all(isinstance(o, Sondagem) for o in objetos):            # P.17f
            self.inspector.mostrar(jel.DESCRICAO_SONDAGEM,
                                   [jel.AtributosSondagem(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                                    ((o, self._pavimento_do_objeto(o)) for o in objetos)], objetos[0].nome)
            return
        from estructo.modelo.cortinas import CortinaEstacas
        if objetos and all(isinstance(o, CortinaEstacas) for o in objetos):      # P.6h1
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]
            ed = self._edificio_do_pavimento(pares[0][1])
            self.inspector.mostrar(jel.com_pavimentos(jel.DESCRICAO_CORTINA, ed),
                                   [jel.AtributosCortina(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                                   objetos[0].nome)
            return
        from estructo.modelo.elementos import Sapata, VigaAlavanca
        for classe, descricao, atributos in ((Sapata, jel.DESCRICAO_SAPATA, jel.AtributosSapata),        # P.6i3b
                                             (VigaAlavanca, jel.DESCRICAO_VIGA_ALAVANCA, jel.AtributosVigaAlavanca)):
            if objetos and all(isinstance(o, classe) for o in objetos):
                self.inspector.mostrar(descricao, [atributos(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                                                   ((o, self._pavimento_do_objeto(o)) for o in objetos)],
                                       objetos[0].nome)
                return
        if objetos and all(isinstance(o, Escada) for o in objetos):               # K.9b3
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]       # K.10: níveis e apoios
            ed = self._edificio_do_pavimento(pares[0][1])
            self.inspector.mostrar(jel.com_pavimentos(jel.DESCRICAO_ESCADA, ed),
                                   [jel.AtributosEscada(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                                   objetos[0].nome)
            return
        if objetos and all(isinstance(o, ObjetoVolumetria) for o in objetos):     # N.2
            self.inspector.mostrar(vol_ui.descricao_para(objetos),
                                   [vol_ui.AtributosVolumetria(o, self._pavimento_do_objeto(o)) for o in objetos],
                                   objetos[0].nome)
            return
        laje_com_forma = bool(objetos) and all(isinstance(o, Laje) and o.nervura is not None for o in objetos)
        for classe, descricao, atributos in ((Laje, jel.DESCRICAO_LAJE_NERVURADA if laje_com_forma     # P.11a
                                              else jel.DESCRICAO_LAJE, jel.AtributosLaje),
                                             (Abertura, jel.DESCRICAO_ABERTURA, jel.AtributosAbertura),
                                             (FuroViga, jel.DESCRICAO_FURO_VIGA, jel.AtributosFuroViga)):
            if objetos and all(isinstance(o, classe) for o in objetos):      # J.3: lajes e aberturas no painel
                adaptadores = [atributos(o, self._pavimento_do_objeto(o)) for o in objetos]
                if classe is Laje and adaptadores:       # J.9: a laje do tipo também se edita numa ocorrência
                    descricao = self._na_ocorrencia(descricao, adaptadores, adaptadores[0].pavimento)
                self.inspector.mostrar(descricao, adaptadores, objetos[0].nome)
                return
        tipo = type(objetos[0]).__name__ if objetos else ""
        titulo = (f"{tipo} {objetos[0].nome}".strip() if len(objetos) == 1 else f"{len(objetos)} elementos")
        self.inspector.limpar(titulo, "Seleção de tipos diferentes: escolha um tipo para ver as propriedades.")

    def _edificio_do_pavimento(self, pavimento):
        return next((e for e in (self.projeto.edificios if self.projeto else ())
                     if any(p is pavimento for p in e.pavimentos)), None) if pavimento is not None else None

    def _pavimento_do_objeto(self, objeto):
        for e in self.projeto.edificios if self.projeto else ():
            for pav in e.pavimentos:
                if any(x is objeto for x in (*pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos, *pav.desenhos,
                                             *pav.furos_viga, *pav.volumetria, *pav.escadas,
                                             *pav.blocos, *pav.muros, *pav.sapatas, *pav.vigas_alavanca,
                                             *pav.cortinas, *pav.sondagens)):   # P.6i2, P.6h1, P.17f
                    return pav
        return None

    # --- pilares e vigas no inspector (D.2K) ------------------------------------------------
    def _edificio(self, e_id: str):
        return next((e for e in self.projeto.edificios if e.id == e_id), None) if self.projeto else None

    def _elemento(self, dado: tuple):
        e = self._edificio(dado[1])
        if e is None:
            return None, None
        if dado[0] == "pilar":
            return e, next((p for p in e.pilares if p.id == dado[2]), None)
        pav = next((p for p in e.pavimentos if p.id == dado[2]), None)
        return e, next((v for v in pav.vigas if v.id == dado[3]), None) if pav else None

    def _mostrar_elementos(self, dados: list[tuple]) -> None:
        pares = [self._elemento(d) for d in dados]
        pares = [(e, o) for e, o in pares if o is not None]
        if not pares:
            self.inspector.limpar()
            return
        if dados[0][0] == "pilar":
            edificio = pares[0][0]
            if any(e is not edificio for e, _ in pares):
                self.inspector.limpar(f"{len(pares)} pilares", "Pilares de edifícios diferentes: selecione um edifício.")
                return
            objetos = [jel.AtributosPilar(edificio, p, self.pavimento_atual) for _, p in pares]
            pav = next((x for x in edificio.pavimentos if x.id == self.pavimento_atual), None)
            if pav is not None and not all(p.lance(pav.id) is not None for _, p in pares):
                pav = None                               # J.9: só se todos passam pela planta de trabalho
            self.inspector.mostrar(self._na_ocorrencia(jel.descricao_pilar(edificio), objetos, pav), objetos,
                                   pares[0][1].nome)
        else:
            objetos = [jel.AtributosViga(v, self._pavimento_da_viga(d))
                       for d, v in ((d, self._elemento(d)[1]) for d in dados) if v is not None]
            pav = objetos[0].pavimento if objetos and all(o.pavimento is objetos[0].pavimento for o in objetos) \
                else None
            self.inspector.mostrar(self._na_ocorrencia(jel.DESCRICAO_VIGA, objetos, pav), objetos, pares[0][1].nome)

    def _na_ocorrencia(self, descricao, adaptadores, pav):
        """J.9: planta que se repete ganha o grupo Ocorrência no painel; a ocorrência escolhida da planta fica guardada
        na janela (o painel é refeito a cada comando) e volta a "todas" se a planta não tem mais tantas."""
        if pav is None or pav.repeticoes <= 1:
            return descricao
        n = self._ocorrencias_no_painel.get(pav.id, jel.TODAS_OCORRENCIAS)
        n = n if n <= pav.repeticoes else jel.TODAS_OCORRENCIAS
        for a in adaptadores:
            a.pavimento_ocorrencia, a.ocorrencia = pav.id, n
        return jel.com_ocorrencia(descricao, pav.repeticoes)

    def _pavimento_da_viga(self, dado: tuple):
        e = self._edificio(dado[1])
        return next((p for p in e.pavimentos if p.id == dado[2]), None) if e else None

    # --- títulos dos elementos (07/11/2026) ---------------------------------------------------
    # --- P.17g: referências externas ligadas ao DXF (D-392 item 10) ---------------------------------------------
    def _pasta_do_projeto(self):
        from pathlib import Path
        return Path(self.caminho_projeto).parent if getattr(self, "caminho_projeto", None) else None

    def _mostrar_referencias(self, dados: list) -> None:
        from estructo_ui.referencias_externas import DESCRICAO_REFERENCIA, AtributosReferencia
        objetos = []
        for d in dados:
            e = next((x for x in self.projeto.edificios if x.id == d[1]), None) if self.projeto else None
            pav = next((p for p in e.pavimentos if p.id == d[2]), None) if e is not None else None
            ref = next((x for x in pav.desenhos if x.id == d[3]), None) if pav is not None else None
            if ref is not None:
                objetos.append(AtributosReferencia(ref, e, self._pasta_do_projeto()))
        if objetos:
            self.inspector.mostrar(DESCRICAO_REFERENCIA, objetos, objetos[0].obj.nome)

    def _configurar_referencias(self, objetos, alteracoes: dict) -> None:
        """Visível, cores originais, bloqueio e escala pelo `configurar_referencia`, uma ação só no Ctrl+Z."""
        from estructo.desenho.referencia_externa import configurar_referencia
        difs = []
        for o in objetos:
            try:
                campos = o.campos_do_dominio(alteracoes)
                if campos:
                    difs.append(configurar_referencia(o.edificio, o.obj.id, **campos))
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
        if not difs:
            return
        self.pilha_desfazer.beginMacro(difs[0].descricao if len(difs) == 1 else "Configurar referências externas")
        for dif in difs:
            self._executar_dominio(dif)
        self.pilha_desfazer.endMacro()

    def pedir_arquivo_referencia(self):
        """Gancho dos testes: o DXF novo da referência (Trocar arquivo…) ou None."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _ = QFileDialog.getOpenFileName(self, "Trocar arquivo da referência externa", "",
                                                 "Desenho DXF (*.dxf)")
        return caminho or None

    def recarregar_referencia(self, objeto, trocar: bool = False) -> bool:
        """Botões do painel: relê o DXF ligado, ou liga a referência a outro DXF (mesma configuração e inserção)."""
        from estructo.desenho.referencia_externa import recarregar_referencia
        caminho = None
        if trocar:
            caminho = self.pedir_arquivo_referencia()
            if not caminho:
                return False
        try:
            dif = recarregar_referencia(objeto.edificio, objeto.obj.id, caminho, self._pasta_do_projeto())
        except (ValueError, ComandoRecusado) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        feito = bool(self._executar_dominio(dif))
        if feito:
            self.statusBar().showMessage(f"{dif.descricao}: em dia com o arquivo", 4000)
        return feito

    def _vigiar_referencias(self) -> None:
        """Vigia os DXF ligados (QFileSystemWatcher). Quando a lista de arquivos muda (projeto aberto, referência
        inserida ou trocada), confere todos e recarrega os que mudaram desde a última leitura."""
        from estructo.desenho import referencia_externa as rx
        arquivos = sorted({rx.config(d)["arquivo"] for e in (self.projeto.edificios if self.projeto else [])
                           for pav in e.pavimentos for d in rx.referencias_do_pavimento(pav)} - {""})
        if arquivos == getattr(self, "_arquivos_vigiados", None):
            return
        self._arquivos_vigiados = arquivos
        vigia = getattr(self, "_vigia_referencias", None)
        if vigia is None:
            from PySide6.QtCore import QFileSystemWatcher
            vigia = self._vigia_referencias = QFileSystemWatcher(self)
            vigia.fileChanged.connect(self._arquivo_de_referencia_mudou)
        if vigia.files():
            vigia.removePaths(vigia.files())
        from pathlib import Path
        existentes = [a for a in arquivos if Path(a).is_file()]
        if existentes:
            vigia.addPaths(existentes)
        self.recarregar_referencias_alteradas()

    def _arquivo_de_referencia_mudou(self, caminho: str) -> None:
        """O DXF mudou no disco: espera o programa que grava terminar (meio segundo) e recarrega."""
        from PySide6.QtCore import QTimer

        def depois() -> None:
            from pathlib import Path
            vigia = getattr(self, "_vigia_referencias", None)
            if vigia is not None and Path(caminho).is_file() and caminho not in vigia.files():
                vigia.addPath(caminho)                 # o CAD que grava trocando o arquivo tira o caminho do vigia
            self.recarregar_referencias_alteradas()
        QTimer.singleShot(500, depois)

    def recarregar_referencias_alteradas(self) -> int:
        """Recarrega as referências cujo DXF mudou; devolve quantas."""
        from estructo.desenho import referencia_externa as rx
        if self.projeto is None:
            return 0
        n = 0
        for e in self.projeto.edificios:
            for ident in rx.referencias_alteradas(e, self._pasta_do_projeto()):
                try:
                    dif = rx.recarregar_referencia(e, ident, pasta_projeto=self._pasta_do_projeto())
                except ComandoRecusado:
                    continue
                n += bool(self._executar_dominio(dif))
        if n:
            self.statusBar().showMessage(f"{n} referência(s) externa(s) recarregada(s): o DXF mudou", 5000)
        return n

    def _acao_campo(self, chave: str, acao: str) -> None:
        objetos = self.inspector.objetos
        if not objetos or self.projeto is None:
            return
        objeto = objetos[0]
        tipo = getattr(objeto, "tipo_titulo", None)
        if acao == "proximo_titulo" and tipo:
            from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
            atual = objeto.get("nome")
            titulo = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo, tipo), objeto.titulos_em_uso(),
                                    ignorar=atual)
            self.inspector.preencher(chave, titulo)
            self.statusBar().showMessage(f"Próximo título disponível: {titulo} (Aplicar para confirmar)", 5000)
        elif acao == "padrao_titulo":
            self.editar_padroes_titulo(tipo)
        elif acao == "etapas_muro":
            self.editar_etapas_muro(objeto)
        elif acao == "camadas_muro":
            self.editar_camadas_muro(objeto)
        elif acao in (jel.ACAO_COR_HACHURA, jel.ACAO_FUNDO_HACHURA, jel.ACAO_COR_BORDA_HACHURA):   # 22/11/2026
            from PySide6.QtWidgets import QColorDialog
            atual = objeto.get(chave) or "#808080"
            cor = QColorDialog.getColor(QColor(atual), self, "Cor da hachura")
            if cor.isValid():
                self.inspector.preencher(chave, cor.name().upper())
        elif acao == jel.ACAO_DADOS_SONDAGEM:                              # P.17f
            self.editar_dados_sondagem(objeto)
        elif acao == jel.ACAO_APOIOS_ESCADA:
            self.editar_apoios_escada(objeto)
        elif acao in ("recarregar_referencia", "trocar_referencia"):       # P.17g
            self.recarregar_referencia(objeto, trocar=acao == "trocar_referencia")

    def editar_apoios_escada(self, objeto, apoios: list | None = None,
                             escolhido: tuple[int, str] | None = None) -> None:
        """K.10b: a tabela dos apoios da escada; o OK aplica pelo comando de domínio `alterar` (painel com `dominio`),
        uma ação só no Ctrl+Z. K.10c: «Escolher na planta» fecha a janela e espera o clique no elemento
        (`_escolha_apoio_escada`); o clique reabre a janela com a lista em edição (`apoios`) e o elemento na linha
        (`escolhido` = (linha, id))."""
        from estructo_ui.janelas.apoios_escada import ESCOLHER, JanelaApoiosEscada
        escada = objeto.obj
        if objeto.edificio is None or objeto.pavimento is None:
            return
        self.janela_apoios_escada = janela = JanelaApoiosEscada(escada, objeto.edificio, objeto.pavimento.id, self,
                                                                apoios=apoios)
        if escolhido is not None:
            janela.definir_elemento(*escolhido)
        resultado = janela.exec()
        self.janela_apoios_escada = None
        if resultado == ESCOLHER:
            self._escolha_apoio_escada = (objeto, janela.apoios(), janela.linha_a_escolher, janela.ids_candidatos())
            self.statusBar().showMessage(f"Apoios da {escada.nome}: clique no elemento de apoio (no vazio, volta à "
                                         "tabela)", 8000)
            return
        if resultado and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"apoios": janela.apoios()})
            self._ao_clicar_no_3d(escada.id, False)          # o painel volta com o resumo novo

    def _clique_na_escolha_de_apoio(self, ident: str) -> None:
        """K.10c: clique durante «Escolher na planta». Elemento que pode apoiar: volta à tabela com ele na linha;
        vazio: volta à tabela sem mudar; outro elemento: avisa e continua esperando."""
        objeto, apoios, linha, candidatos = self._escolha_apoio_escada
        if ident and ident not in candidatos:
            self.statusBar().showMessage("Esse elemento não pode apoiar a escada (vigas, lajes, muros, blocos e pilares "
                                         "das plantas dela); clique em outro ou no vazio", 6000)
            return
        self._escolha_apoio_escada = None
        self.editar_apoios_escada(objeto, apoios, (linha, ident) if ident else None)

    def editar_etapas_muro(self, objeto) -> None:
        """P.6c7b: a tabela das etapas construtivas do muro; o OK aplica pelo comando de domínio `alterar` (painel com
        `dominio`), uma ação só no Ctrl+Z."""
        from estructo_ui.janelas.etapas_muro import JanelaEtapasMuro
        muro = objeto.obj
        edificio = next((e for e in self.projeto.edificios if any(
            any(x is muro for x in p.muros) for p in e.pavimentos)), None)
        self.janela_etapas_muro = janela = JanelaEtapasMuro(muro, edificio, self)
        if janela.exec() and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"etapas": janela.etapas()})
            self._ao_clicar_no_3d(muro.id, False)            # o painel volta com o resumo novo
        self.janela_etapas_muro = None

    def editar_dados_sondagem(self, objeto) -> None:
        """P.17f: o boletim do furo (NSPT, camadas, NA); o OK aplica pelo comando de domínio `alterar`, uma ação só no
        Ctrl+Z."""
        from estructo_ui.janelas.sondagem import JanelaDadosSondagem
        s = objeto.obj
        planta = self._planta_de_trabalho()
        e = getattr(planta, "edificio", None)
        pav = next((p for p in e.pavimentos if any(x is s for x in p.sondagens)), None) if e is not None else None
        self.janela_dados_sondagem = janela = JanelaDadosSondagem(
            s, self, cota_planta=float(pav.cota) if pav is not None else 0.0)   # boca vazia = cota da planta
        if self.executar_janela_esquema(janela) and janela.alterado():
            self._aplicar_pelo_dominio([objeto], janela.campos())
            self._ao_clicar_no_3d(s.id, False)
        self.janela_dados_sondagem = None

    def abrir_perfil_solo(self) -> bool:
        """P.17f: Geotecnia › Perfil do solo: o perfil pelas sondagens selecionadas na planta (duas ou mais), na ordem
        da reta do primeiro ao último furo escolhido; sem seleção, todas as sondagens da planta."""
        from estructo.modelo import sondagens as sg
        from estructo_ui.janelas.sondagem import JanelaPerfilSolo
        planta = self._planta_de_trabalho()
        e = getattr(planta, "edificio", None)
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None:
            self.statusBar().showMessage("Abra o modelador na planta das sondagens para ver o perfil do solo", 5000)
            return False
        escolhidas = set(getattr(planta, "selecao", ()) or ())
        furos = [s for s in pav.sondagens if s.id in escolhidas] or list(pav.sondagens)
        furos = [s for s in furos if not sg.validar_sondagem(s, "s") and s.camadas]
        if len(furos) < 2:
            self.statusBar().showMessage("O perfil do solo precisa de duas sondagens com camadas nesta planta "
                                         "(selecione as do perfil)", 6000)
            return False
        self.janela_perfil_solo = janela = JanelaPerfilSolo(sg.perfil(furos, float(pav.cota)), self)
        self.executar_janela_esquema(janela)
        return True

    def editar_camadas_muro(self, objeto) -> None:
        """P.6c8c2: a tabela das camadas do aterro do muro; o OK aplica pelo comando de domínio `alterar`, uma ação só
        no Ctrl+Z."""
        from estructo_ui.janelas.camadas_muro import JanelaCamadasMuro
        muro = objeto.obj
        edificio = next((e for e in self.projeto.edificios if any(
            any(x is muro for x in p.muros) for p in e.pavimentos)), None)
        self.janela_camadas_muro = janela = JanelaCamadasMuro(muro, edificio, self)
        if janela.exec() and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"camadas": janela.camadas()})
            self._ao_clicar_no_3d(muro.id, False)
        self.janela_camadas_muro = None

    def _edificio_selecionado(self):
        """Edifício do item escolhido na árvore; sem escolha, o do pavimento de trabalho."""
        indices = self.arvore.selectionModel().selectedIndexes() if self.projeto else []
        dado = self.modelo_arvore.itemFromIndex(indices[0]).data() if indices else None
        if isinstance(dado, tuple) and len(dado) > 1:
            for e in self.projeto.edificios:
                if e.id == dado[1]:
                    return e
        return self._edificio_de_trabalho()

    def editar_anotacoes(self, disciplina: str = "", *, compatibilizacao: bool = False) -> None:
        """Anotações e compatibilização do edifício (D.2O.1, ANO-01 e ANO-04)."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        from estructo.modelo.anotacoes import DISCIPLINAS
        from estructo_ui.janelas.anotacoes import JanelaAnotacoes, SubstituirAnotacoes
        if compatibilizacao and not disciplina:
            disciplina = DISCIPLINAS[0]
        self.janela_anotacoes = janela = JanelaAnotacoes(self.projeto, e, disciplina, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirAnotacoes(self.projeto, e, janela.anotacoes))
        self.janela_anotacoes = None

    def criar_folha(self):
        """Folha nova na pasta Desenhos da planta (D.2O.2, DOC-13); entra na lista de emissão "Em edição"."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        from estructo_ui.janelas.emissao import DialogoCriarFolha, SubstituirFolhas
        indices = self.arvore.selectionModel().selectedIndexes()
        dado = self.modelo_arvore.itemFromIndex(indices[0]).data() if indices else None
        planta = dado[2] if isinstance(dado, tuple) and dado[0] in ("pavimento", "grupo", "folha") else self.pavimento_atual
        escritorio = getattr(self.projeto.criterios_pranchas, "modelo_carimbo", "") == "Escritório"
        dialogo = DialogoCriarFolha(e, planta or "", self, escritorio)
        if not dialogo.exec():
            return None
        folha = dialogo.folha()
        self._configurar(SubstituirFolhas(self.projeto, e, e.folhas + [folha], f"Criar folha {folha.titulo}"))
        if folha.pavimento_id:
            self.selecionar_na_arvore(("folha", e.id, folha.pavimento_id, folha.id))
        self.statusBar().showMessage(f"Folha {folha.titulo} criada, em edição na lista de emissão", 5000)
        return folha

    def criar_folhas_de_continuacao(self, edificio, folhas) -> bool:
        """«Puxar detalhes» (DOC-18): as folhas de continuação entram na lista de emissão, em edição."""
        from estructo_ui.janelas.emissao import SubstituirFolhas
        if not folhas:
            return True
        self._configurar(SubstituirFolhas(self.projeto, edificio, edificio.folhas + list(folhas),
                                          "Criar folhas de continuação " + ", ".join(f.titulo for f in folhas)))
        self.statusBar().showMessage("Folhas de continuação criadas: " + ", ".join(f.titulo for f in folhas), 6000)
        return True

    def editar_lista_emissao(self) -> None:
        """Lista de emissão do edifício (D.2O.2, DOC-02)."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        from estructo_ui.janelas.emissao import JanelaListaEmissao, SubstituirFolhas
        janela = JanelaListaEmissao(self.projeto, e, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirFolhas(self.projeto, e, janela.folhas, "Alterar lista de emissão"))
        if janela.folha_para_abrir:                    # pedido de 23/11/2026: «Abrir folha» na lista
            self.abrir_folha(e.id, janela.folha_para_abrir)

    def emitir_folhas(self, pasta: str | None = None, folha_ids=None, formatos=None, sem_revisao: bool | None = None,
                      data: str | None = None):
        """P.7l (DOC-19, DOC-23): Emitir as folhas do edifício em DXF e PDF numa pasta; as emitidas ganham a revisão
        (numa alteração da lista de emissão), a não ser que «Emitir sem gerar revisão» esteja marcado. Os argumentos
        pulam a janela (testes e MCP). Devolve o `ResultadoEmissao` (None se cancelado)."""
        import datetime

        from estructo.desenho import emitir as emt
        from estructo_ui.janelas.emissao import SubstituirFolhas
        e = self._edificio_selecionado() if self.projeto else None
        if e is None or not e.folhas:
            self.statusBar().showMessage("Crie as folhas na lista de emissão antes de emitir", 5000)
            return None
        pela_janela = folha_ids is None
        if pela_janela:
            from estructo_ui.janelas.emitir import JanelaEmitir
            janela = JanelaEmitir(self.projeto, e, pasta or "", self)
            if not self.executar_janela_emitir(janela):
                return None
            pasta, folha_ids, formatos = janela.pasta.text().strip(), janela.escolhidas(), janela.formatos()
            sem_revisao = janela.sem_revisao.isChecked()
            subpasta = janela.subpasta.isChecked()
        else:
            subpasta = False
        data = data or datetime.date.today().strftime("%d/%m/%Y")
        r = emt.emitir(self.projeto, e, folha_ids, pasta, data, formatos or emt.FORMATOS, bool(sem_revisao),
                       self.projeto.criterios_pranchas, lambda pav, caminho, e=e: self._gravar_planta(e, pav, caminho),
                       subpasta)
        if r.emitidas:
            self._configurar(SubstituirFolhas(self.projeto, e, r.folhas, f"Emitir {len(r.emitidas)} folha(s)"))
        self.statusBar().showMessage(f"Emitidos {len(r.arquivos)} arquivo(s) em {r.pasta or pasta}"
                                     + (f"; {len(r.avisos)} aviso(s)" if r.avisos else ""), 8000)
        if r.avisos and pela_janela:
            QMessageBox.information(self, "Emitir", "\n".join(r.avisos))
        return r

    def executar_janela_emitir(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def _gravar_planta(self, edificio, pavimento_id: str, caminho: str) -> float:
        """P.7l: a planta de fôrmas do pavimento em DXF (P.7l1), numa vista da planta fora da tela. Devolve o N da
        escala 1:N da vista (a do PDF da folha, P.7l2)."""
        from estructo.desenho import config_dwg as cd
        from estructo.desenho import esquema_plotagem as ep
        from estructo_ui.planta import exportar_dxf as ex
        from estructo_ui.planta.vista import VistaPlanta
        vista = VistaPlanta()
        try:
            vista.carregar(edificio, pavimento_id)
            try:
                config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
            except (ep.EsquemaInvalido, cd.ConfigDwgInvalida):
                config = cd.padrao()
            tabela = pref.ler_tabelas_camadas(self.configuracoes).get("formas")
            ex.exportar_planta_formas(vista, caminho, config, tabela)
            return vista.escala_vista
        finally:
            vista.deleteLater()

    def editar_criterios_pranchas(self) -> None:
        """Critérios da distribuição de pranchas do projeto (D.2O.3, DOC-05)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.criterios_pranchas import JanelaCriteriosPranchas, SubstituirCriteriosPranchas
        janela = JanelaCriteriosPranchas(self.projeto, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirCriteriosPranchas(self.projeto, janela.criterios()))

    def abrir_memorial(self) -> None:
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        self.abrir_editor(alvo_do_item(("pasta_edificio", e.id, "memorial"), self._rotulos))

    def editar_padroes_titulo(self, tipo: str | None = None) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.titulos import JanelaPadroesTitulo, SubstituirPadroesTitulo
        janela = JanelaPadroesTitulo(self.projeto, tipo if isinstance(tipo, str) else None, self)
        if janela.exec():
            self._configurar(SubstituirPadroesTitulo(self.projeto, janela.padroes()))

    def inserir_pilar(self, ajustar=None, selecionar: bool = True):
        """Cria um pilar pelos dados (ou pelo clique na planta, J.2) e o seleciona."""
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        self._garantir_modelador(e)
        pilar = jel.novo_pilar(e, self.projeto.padroes_titulo)
        if ajustar is not None:
            ajustar(pilar)                 # opções da barra, antes de entrar no desfazer
        if not self._executar_dominio(criar(e, pilar)):
            return None
        if selecionar:
            self._selecionar_dado(("pilar", e.id, pilar.id))
        return pilar

    def inserir_viga(self, ajustar=None, selecionar: bool = True):
        e = self._edificio_de_trabalho()
        pav = next((p for p in e.pavimentos if p.id == self.pavimento_atual), None) if e else None
        if pav is None:
            self.statusBar().showMessage("Escolha o pavimento de trabalho na barra superior", 4000)
            return None
        self._garantir_modelador(e)
        viga = jel.nova_viga(pav, self.projeto.padroes_titulo)
        if ajustar is not None:
            ajustar(viga)
        if len(viga.pontos) > 1:                       # 22/11/2026 21h25: lançada pela face, o eixo fica no CG
            from estructo.modelo.comandos_modelador import levar_eixo_ao_cg
            levar_eixo_ao_cg(viga)
        if not self._executar_dominio(criar(e, viga, pav.id)):
            return None
        if selecionar:
            self._selecionar_dado(("viga", e.id, pav.id, viga.id))
        return viga

    # --- lançamento na planta (J.2, PLA-39, PLA-46) ---------------------------------------------------
    _ALINHAMENTO = {"eixo": "Eixo", "inferior": "Face inferior", "superior": "Face superior"}

    def _opcoes_do_lancamento(self) -> dict:
        """Opções da barra para a prévia e o elemento lançado: b e h digitados ou da seção do catálogo (MOD-17; sem
        valor válido, os padrões do modelo), ângulo e inserção do pilar; DFS, alinhamento e captura da viga."""
        if not self.barra_opcoes.ativo or self.projeto is None:
            return {}
        valores = self.barra_opcoes.valores()
        b, h = (v if isinstance(v, float) and v > 0 else None for v in (valores.get("b"), valores.get("h")))
        carga = valores.get("carga")
        carga = carga if isinstance(carga, float) and carga > 0 else 0.0
        if self.barra_opcoes.comando == "modelagem.laje":
            return {"h": valores.get("h"), "carga": carga}
        if self.barra_opcoes.comando == "modelagem.pilar":
            padrao = el.LancePilar("")
            return {"b": b or padrao.b, "h": h or padrao.h, "angulo": valores.get("angulo") or 0.0,
                    "insercao": valores.get("insercao") or "Centro", "tem_secao": bool(b and h),
                    "forma": valores.get("forma") or "Retangular", "trabalho": valores.get("trabalho") or "Compressão"}
        padrao = el.Viga()
        return {"b": b or padrao.b, "h": h or padrao.h, "dfs": valores.get("dfs") or 0.0, "carga": carga,
                "alinhamento": self._ALINHAMENTO.get(valores.get("referencia"), padrao.alinhamento),
                "captura": valores.get("captura") or "Vértice", "tem_secao": bool(b and h)}

    def iniciar_apoios(self) -> bool:
        """J.2c (resposta à D-30): em cada encontro de vigas sem pilar o usuário diz qual viga apoia em qual."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para definir os apoios", 4000)
            return False
        planta.iniciar_apoios()
        self._ultimo_comando = "vigas.apoios"
        self.statusBar().showMessage("Apoios: clique num encontro de vigas (círculo) e escolha quem apoia em quem", 6000)
        return True

    def _menu_de_apoio(self, planta, ponto, a: str, b: str):
        """Menu do encontro: "Va apoia em Vb" ou "Vb apoia em Va" (a escolhida fica marcada)."""
        from PySide6.QtWidgets import QMenu
        pav = next((p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo), None)
        vigas = {v.id: v for v in pav.vigas} if pav else {}
        if a not in vigas or b not in vigas:
            return None
        menu = QMenu(self)
        for x, y in ((a, b), (b, a)):
            acao = menu.addAction(f"{vigas[x].nome} apoia em {vigas[y].nome}")
            acao.setCheckable(True)
            acao.setChecked(y in vigas[x].apoios)
            acao.triggered.connect(lambda _c=False, x=x, y=y: self.definir_apoio(planta, x, y))
        pixel = planta.canvas.mapFromScene(*ponto)
        menu.popup(planta.canvas.viewport().mapToGlobal(pixel))
        return menu

    def definir_apoio(self, planta, apoiada: str, recebe: str) -> bool:
        """`apoiada` apoia em `recebe`: entra nos apoios dela e sai dos da outra (uma ação só, desfaz com Ctrl+Z)."""
        from estructo.modelo import comandos as cm
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None)
        vigas = {v.id: v for v in pav.vigas} if pav else {}
        if apoiada not in vigas or recebe not in vigas:
            return False
        entradas = []
        if recebe not in vigas[apoiada].apoios:
            entradas += cm.alterar(e, apoiada, apoios=[*vigas[apoiada].apoios, recebe]).alterados
        if apoiada in vigas[recebe].apoios:
            entradas += cm.alterar(e, recebe, apoios=[i for i in vigas[recebe].apoios if i != apoiada]).alterados
        if not entradas:
            return True
        nomes = (vigas[apoiada].nome, vigas[recebe].nome)
        ok = self._executar_dominio(cm.Diferenca(f"{nomes[0]} apoia em {nomes[1]}", e.id, alterados=tuple(entradas)))
        if ok:
            self.statusBar().showMessage(f"{nomes[0]} apoia em {nomes[1]}", 4000)
        return ok

    def iniciar_viga_entre_pilares(self) -> bool:
        """Colocar viga › Entre pilares (pedido de 11/11/2026 18h38 e 18h39): a barra de comando pede os dois pilares;
        o usuário os escolhe (clique, Shift soma) e o Enter cria a viga reta de eixo a eixo (dos pontos de inserção
        x; y), com a seção e as opções da barra da viga (ou as lembradas). Mais ou menos de dois pilares: erro, e o
        comando continua esperando. Esc encerra."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a viga entre pilares", 4000)
            return False
        op = self._opcoes_do_lancamento() if self.barra_opcoes.comando == "modelagem.viga" else {}
        if not op:
            guardados = self.barra_opcoes._guardados.get("modelagem.viga", {})
            padrao = el.Viga()
            b, h = (v if isinstance(v, float) and v > 0 else None for v in (guardados.get("b"), guardados.get("h")))
            op = {"b": b or padrao.b, "h": h or padrao.h, "dfs": guardados.get("dfs") or 0.0, "carga": 0.0,
                  "alinhamento": self._ALINHAMENTO.get(guardados.get("referencia"), padrao.alinhamento),
                  "tem_secao": bool(b and h)}
        if self.barra_opcoes.ativo:
            self.barra_opcoes.guardar()
        self._encerrar_espera_de_selecao(silencioso=True)
        for p in self._plantas():
            p.ativar_selecionar()                   # os cliques escolhem (a barra da viga se fecha)
            p.confirma_selecao = True               # o botão direito conclui, como o Enter (regra de 11/11/2026)
        self._viga_entre_pilares = op
        self._ultimo_comando = "colocar.viga.entre_pilares"
        self.mostrar_dica("colocar.viga.entre_pilares", "Selecione os dois pilares (Shift soma) e tecle Enter. "
                          "Esc cancela.")
        self.statusBar().showMessage("Viga entre pilares: selecione os dois pilares e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def _encerrar_viga_entre_pilares(self, silencioso: bool = False) -> None:
        if getattr(self, "_viga_entre_pilares", None) is not None:
            self._viga_entre_pilares = None
            if not silencioso:
                self.statusBar().showMessage("Viga entre pilares cancelada", 3000)

    def concluir_viga_entre_pilares(self) -> bool:
        """Enter da viga entre pilares: exatamente dois pilares escolhidos (só pilares contam; outro elemento junto
        não impede). A viga liga os pontos de inserção dos pilares no pavimento de trabalho."""
        op = getattr(self, "_viga_entre_pilares", None)
        e = self._edificio_de_trabalho()
        if op is None or e is None:
            return False
        ids = set(self._ids_do_modelo())
        pilares = [p for p in e.pilares if p.id in ids]
        if len(pilares) != 2:
            mensagem = ("Selecione apenas dois pilares" if len(pilares) > 2 else
                        f"Selecione os dois pilares ({len(pilares)} escolhido{'s' if len(pilares) != 1 else ''})")
            self.statusBar().showMessage(f"Viga entre pilares: {mensagem.lower()} e tecle Enter", 6000)
            self.mostrar_dica("colocar.viga.entre_pilares", f"{mensagem} e tecle Enter. Esc cancela.")
            return False
        a, b = pilares
        if math.dist((a.x, a.y), (b.x, b.y)) <= 1e-6:
            self.statusBar().showMessage("Os dois pilares estão no mesmo ponto", 5000)
            return False

        def ajustar_viga(viga):
            viga.pontos = [(float(a.x), float(a.y)), (float(b.x), float(b.y))]
            if op["tem_secao"]:
                viga.b, viga.h = op["b"], op["h"]
            viga.dfs, viga.alinhamento = op["dfs"], op["alinhamento"]
            viga.cargas = _carga_da_barra(op.get("carga", 0.0))
        criado = self.inserir_viga(ajustar_viga, selecionar=False)
        if criado is None:
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        if op["tem_secao"]:
            self._secao_no_catalogo(op["b"], op["h"], "V")
        for p in self._plantas():
            p.elementoClicado.emit("", False)          # a seleção dos pilares sai
        self.statusBar().showMessage(f"{criado.nome} lançada entre {a.nome} e {b.nome} (Enter repete)", 5000)
        return True

    def _lembrar_comando(self, id_comando: str) -> None:
        """22/11/2026 20h25: o comando executado pelo registro (inclusive o que abre janela) é o último, para o botão
        direito e o Enter repetirem; navegação, arquivo e liga/desliga da interface ficam fora (`teclas_globais`)."""
        from estructo_ui.teclas_globais import repetivel
        if repetivel(id_comando):
            self._ultimo_comando = id_comando

    def cancelar_com_esc(self, origem) -> bool:
        """Esc com o foco fora da planta (ribbon, painéis, barra de opções): cancela o comando em curso nas plantas e
        na barra de opções, como o Esc dentro da planta. Sem comando, o Esc segue para quem tem o foco."""
        plantas = self._plantas()
        if any(origem is p or p.isAncestorOf(origem) for p in plantas if isinstance(origem, QWidget)):
            return False                                  # a planta trata o próprio Esc (vista.cancelar)
        em_curso = [p for p in plantas if p.comando is not None or getattr(p, "lancamento", None) is not None]
        if not em_curso and not self.barra_opcoes.ativo:
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        for p in em_curso:
            p.cancelar()
        return True

    def _repetir_comando(self) -> bool:
        """PLA-50 (Eng. Rodrigo, 09/11/2026): sem comando em curso, o botão direito (fora de seleção) ou o Enter na
        planta repete o último comando executado, como no AutoCAD."""
        if getattr(self, "_viga_entre_pilares", None) is not None:
            return self.concluir_viga_entre_pilares()   # 18h38: o Enter conclui a viga entre pilares
        if getattr(self, "_bloco_por_selecao", None) is not None:
            return self.concluir_bloco()                # Q.2b4: o Enter ou o botão direito inserem o bloco
        if getattr(self, "_associar_pilares", False):
            return self.concluir_associar_pilares()     # Associar pilares: o Enter ou o botão direito abrem a janela
        if getattr(self, "_sapata_por_selecao", None) is not None:
            return self.concluir_sapata()               # P.6i2
        if getattr(self, "_viga_alavanca_por_selecao", None) is not None:
            return self.concluir_viga_alavanca()        # P.6i2
        if self.barra_opcoes.ativo:
            return False
        if self._ultimo_comando is None:
            self.statusBar().showMessage("Nenhum comando para repetir", 3000)
            return False
        if any(p.comando is not None for p in self._plantas()):
            return False
        rotulo = self.registro.obter(self._ultimo_comando).rotulo
        self.registro.executar(self._ultimo_comando)
        self.lista_comandos.addItem(f"Repetir: {rotulo}")
        return True

    def _secao_no_catalogo(self, b: float, h: float, prefixo: str) -> None:
        """MOD-17: a seção b × h usada no lançamento entra no catálogo de Seções do projeto, sem duplicar (seção
        igual é reaproveitada). Fica fora do Ctrl+Z do modelo (MOD-21), como as outras janelas de configuração."""
        from estructo.modelo.catalogo_secoes import secao_do_lancamento
        if self.projeto is None:
            return
        secao, nova = secao_do_lancamento(self.projeto.secoes, b, h, prefixo)
        if nova:
            self._configurar(SubstituirSecoes(self.projeto, [*self.projeto.secoes, secao]))
            self._atualizar_secoes_da_barra()

    def _atualizar_secoes_da_barra(self) -> None:
        """Seção nova no catálogo: a escolha da barra passa a mostrá-la (sem perder os valores digitados)."""
        barra = self.barra_opcoes
        if not barra.ativo or "secao" not in barra.campos or self.projeto is None:
            return
        campo = barra.campos["secao"]
        lista = self._secoes_da_barra({"modelagem.pilar": "P", "modelagem.viga": "V"}.get(barra.comando, ""))
        barra._dimensoes = {i: (b, h) for _n, i, b, h in lista}
        for n, i, _b, _h in lista:
            if campo.findData(i) < 0:
                campo.addItem(n, i)
        barra._dimensao_digitada()

    def _secoes_da_barra(self, prefixo: str) -> list:
        """(nome, id, b, h) das seções do tipo já usadas no edifício de trabalho (22/11/2026, sem o botão Seções)."""
        from estructo.modelo.catalogo_secoes import lista_da_barra
        if self.projeto is None or not prefixo:
            return []
        return lista_da_barra(self.projeto.secoes, self._edificio_de_trabalho(), prefixo)

    def _previa_no_3d(self, planta, previa) -> None:
        """J.2g: prévia fantasma no 3D do elemento que o próximo clique cria (a mesma geometria do modelo)."""
        from estructo.geometria.previa import solidos_da_previa
        prismas = []
        if previa is not None and planta.edificio is not None:
            prismas = solidos_da_previa(planta.edificio, planta.pavimento_ativo, previa[0], previa[1],
                                        self._opcoes_do_lancamento())
        for vista in self._vistas_3d():
            if vista.cena.edificio is planta.edificio or not prismas:
                vista.definir_previa(prismas)

    def _lancar(self, tipo: str, pontos) -> None:
        """Clique na planta no comando Pilar ou Viga: cria o elemento com as opções da barra, sem sair do comando.
        Fechamento de bordo (J.2f): só os pontos, sem opções."""
        if tipo == "Bordo":
            self._lancar_bordo(pontos)
            return
        if tipo == "Abertura":
            self._lancar_abertura(pontos)
            return
        if tipo == "Escada":
            self._lancar_escada(pontos)
            return
        if tipo == "Muro":
            self._lancar_muro(pontos)
            return
        if tipo == "Cortina":
            self._lancar_cortina(pontos)
            return
        if tipo == "Sondagem":
            self._lancar_sondagem(pontos)
            return
        op = self._opcoes_do_lancamento()
        if not op:
            return
        self.barra_opcoes.guardar()
        if tipo == "Pilar":
            def ajustar_pilar(pilar, p=pontos[0]):
                pilar.x, pilar.y = float(p[0]), float(p[1])
                if op["tem_secao"]:
                    for lance in pilar.lances:
                        lance.b, lance.h = op["b"], op["h"]
                pilar.angulo, pilar.insercao = op["angulo"], op["insercao"]
                el.definir_forma(pilar, op["forma"])            # 20/11/2026: L, U, T e circular já no lançamento
                pilar.trabalho = op["trabalho"]
            criado = self.inserir_pilar(ajustar_pilar, selecionar=False)
        else:
            ligada = None
            planta = self._planta_de_trabalho()
            pav = next((p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo), None) \
                if planta is not None and planta.edificio is not None else None
            from estructo.geometria import poligonos as pg
            no_pilar = planta is not None and any(          # ponta capturada num pilar: vale a captura (revisor m2)
                f.tipo == "Pilar" and f.camada == "ativo" and pg.ponto_no_poligono(tuple(pontos[-1]), c) != pg.FORA
                for f in planta.figuras for c in f.contornos)
            if pav is not None and pav.vigas and not no_pilar:   # 09/11/2026 22h19: liga na viga perpendicular
                from estructo.geometria.ligacao_vigas import ligar_ponta
                pontos, k = ligar_ponta(pontos, [(v.pontos, v.b) for v in pav.vigas])
                ligada = pav.vigas[k].nome if k is not None else None

            def ajustar_viga(viga):
                viga.pontos = [(float(x), float(y)) for x, y in pontos]
                if op["tem_secao"]:
                    viga.b, viga.h = op["b"], op["h"]
                viga.dfs, viga.alinhamento = op["dfs"], op["alinhamento"]
                viga.cargas = _carga_da_barra(op["carga"])
            criado = self.inserir_viga(ajustar_viga, selecionar=False)
        if criado is not None:
            if op["tem_secao"]:                       # só depois do lançamento aceito (revisor m4)
                self._secao_no_catalogo(op["b"], op["h"], "P" if tipo == "Pilar" else "V")
            ligacao = f", ligada à {ligada}" if tipo == "Viga" and ligada else ""
            self.statusBar().showMessage(f"{criado.nome} lançado{ligacao}; clique para o próximo (Esc encerra)", 4000)

    def iniciar_bordo(self) -> bool:
        """J.2f (PLA-27): fechamento de bordo por cliques na planta, como a viga (botão direito ou Enter conclui, U
        desfaz o vértice, Esc sai); fecha o contorno da laje onde não há viga."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar o fechamento de bordo", 4000)
            return False
        planta.iniciar_lancamento("Bordo")
        self._ultimo_comando = "lajes.bordo"
        self.statusBar().showMessage("Fechamento de bordo: escolha a forma na barra da planta (poligonal: clique os pontos e Enter conclui; "
                                     "retangular: dois cantos; circular: centro e raio)", 6000)
        return True

    def iniciar_muro(self) -> bool:
        """P.6c2 (D-158): muro de arrimo lançado como uma viga: cada clique é um vértice da linha de lançamento (a face
        livre no L-INT, a divisa no L-EXT); Enter ou botão direito concluem, U desfaz o vértice, Esc sai. A seção e o
        lado do aterro vêm do padrão do domínio e se ajustam no painel; as armaduras saem do dimensionamento no
        processamento (P.6c3a, D-270), não do modelador."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar o muro", 4000)
            return False
        planta.iniciar_lancamento("Muro")
        self._ultimo_comando = "geotecnia.muro_arrimo"
        self.statusBar().showMessage("Muro de arrimo: clique os pontos da linha (face livre; aterro à esquerda do "
                                     "sentido); Enter conclui, U desfaz o ponto, Esc sai", 6000)
        return True

    def _lancar_muro(self, pontos) -> bool:
        from estructo.modelo import muros as mu
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or len(pontos) < 2:
            return False
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Muro"),
                              [x.nome for x in pav.muros])
        muro = mu.Muro(nome=nome, pontos=[(float(x), float(y)) for x, y in pontos])
        if not self._executar_dominio(criar(e, muro, pav.id)):
            return False
        self.statusBar().showMessage(f"{nome} lançado: {mu.comprimento(muro):.2f} m; ajuste a seção no painel "
                                     "(as armaduras saem do dimensionamento)".replace(".", ",", 1), 6000)
        return True

    def iniciar_cortina(self) -> bool:
        """P.6h1 e P.17f: cortina de estacas lançada como o muro: cada clique é um vértice do eixo das estacas; Enter ou
        botão direito concluem, U desfaz o vértice, Esc sai. Tipologia, diâmetro, espaçamento e viga de coroamento
        vêm do padrão do domínio e se ajustam no painel."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a cortina de estacas", 4000)
            return False
        planta.iniciar_lancamento("Cortina")
        self._ultimo_comando = "geotecnia.cortina_estacas"
        self.statusBar().showMessage("Cortina de estacas: clique os pontos do eixo das estacas (solo contido à "
                                     "esquerda do sentido); Enter conclui, U desfaz o ponto, Esc sai", 6000)
        return True

    def _lancar_cortina(self, pontos) -> bool:
        from estructo.modelo import cortinas as ct
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or len(pontos) < 2:
            return False
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "CortinaEstacas"),
                              [x.nome for x in pav.cortinas])
        cortina = ct.CortinaEstacas(nome=nome, pontos=[(float(x), float(y)) for x, y in pontos])
        if not self._executar_dominio(criar(e, cortina, pav.id)):
            return False
        n = len(ct.estacas_em_planta(cortina))
        self.statusBar().showMessage(f"{nome} lançada: {ct.comprimento(cortina):.2f} m, {n} estacas; ajuste a "
                                     "tipologia e o diâmetro no painel".replace(".", ",", 1), 6000)
        return True

    def iniciar_sondagem(self) -> bool:
        """P.17f: cada clique na planta lança um furo de sondagem (SP-01, SP-02…); os dados do boletim (NSPT, camadas,
        NA) entram pelo botão «Dados do furo…» do painel, digitados ou lidos do laudo em PDF. Esc sai."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a sondagem", 4000)
            return False
        planta.iniciar_lancamento("Sondagem")
        self._ultimo_comando = "geotecnia.sondagem"
        self.statusBar().showMessage("Sondagem: clique onde fica o furo; os dados do boletim vão no painel (Dados do "
                                     "furo…); Esc sai", 6000)
        return True

    def _lancar_sondagem(self, pontos) -> bool:
        from estructo.modelo import sondagens as sg
        from estructo.modelo.titulos import PadraoTitulo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or not pontos:
            return False
        usados = [x.nome for p in e.pavimentos for x in p.sondagens]
        nome = proximo_titulo(PadraoTitulo("Sondagem", "SP-", digitos=2), usados)
        x, y = pontos[0]
        s = sg.Sondagem(nome=nome, x=float(x), y=float(y))
        if not self._executar_dominio(criar(e, s, pav.id)):
            return False
        self.statusBar().showMessage(f"{nome} lançada; clique para a próxima (Esc encerra)", 4000)
        return True

    def iniciar_escada(self) -> bool:
        """K.10h (pedido de 13/11/2026 ~14h): a janela inicial pede o tipo e os níveis onde a escada nasce e morre
        (pavimento ou nível auxiliar); Aplicar segue para os cliques (`comecar_escada`). Antes (K.9b3) eram dois
        cliques na planta ativa, com o pé na planta de baixo."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a escada", 4000)
            return False
        from estructo_ui.janelas.lancamento_escada import DialogoEscada
        dialogo = DialogoEscada(planta.edificio, planta.pavimento_ativo, getattr(self, "_tipo_escada", "Lisa"), self)
        self._dialogo_escada = dialogo

        def ao_fechar(resultado, d=dialogo):
            if resultado == QDialog.DialogCode.Accepted:
                self.comecar_escada(*d.niveis(), d.tipo())
        dialogo.finished.connect(ao_fechar)
        dialogo.open()
        self._ultimo_comando = "lajes.escada"
        return True

    def _ir_para_pavimento(self, pavimento_id: str) -> None:
        combo = self.barra_topo.pavimento
        i = combo.findData(pavimento_id)
        if i >= 0 and combo.currentIndex() != i:
            combo.setCurrentIndex(i)
        planta = self._planta_de_trabalho()
        if planta is not None and planta.pavimento_ativo != pavimento_id:
            planta.definir_pavimento(pavimento_id)

    def comecar_escada(self, nivel_inicio, nivel_fim, tipo: str = "Lisa") -> bool:
        """K.10h: depois da janela inicial, vai à planta onde a escada nasce e conduz os cliques (`_passo_escada`)."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        self._tipo_escada = tipo
        self._fluxo_escada = {"inicio": nivel_inicio, "fim": nivel_fim, "tipo": tipo, "fase": "inicio",
                              "p0": None, "apoio0": None}
        from estructo.modelo import escadas as esc
        inicio_pav = nivel_inicio.pavimento if nivel_inicio is not None else esc.planta_de_baixo(planta.edificio,
                                                                                                 nivel_fim.pavimento)
        self._fluxo_escada["planta_inicio"] = inicio_pav
        self._ir_para_pavimento(inicio_pav)
        planta.iniciar_lancamento("Escada")
        planta.fluxo_escada = self._passo_escada
        self._ultimo_comando = "lajes.escada"
        self.statusBar().showMessage("Escada: clique o elemento onde ela nasce (viga, pilar, laje, muro ou bloco); "
                                     "Esc sai", 8000)
        return True

    def _nome_do_pavimento(self, pavimento_id: str) -> str:
        e = self._planta_de_trabalho().edificio
        return next((p.nome for p in e.pavimentos if p.id == pavimento_id), pavimento_id)

    def _passo_escada(self, evento: str, ponto) -> None:
        """K.10h: clique no apoio inicial (trava o ponto), botão direito ou Enter troca para a planta onde a escada morre
        (o ponto inicial fica preso, como a base da viga), clique no apoio final lança pelo comando `criar`."""
        from estructo.modelo import escadas as esc
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        f = getattr(self, "_fluxo_escada", None)
        planta = self._planta_de_trabalho()
        if f is None or planta is None:
            return
        e = planta.edificio
        if evento == "clique" and f["fase"] in ("inicio", "aguarda_direito"):
            ap = esc.apoio_no_ponto(e, f["planta_inicio"], ponto)
            f["p0"] = ap[2] if ap else (float(ponto[0]), float(ponto[1]))
            f["apoio0"] = ap
            f["fase"] = "aguarda_direito"
            planta.pontos_viga, planta.base = [f["p0"]], f["p0"]
            onde = f"em {self._rotulo_apoio(e, ap)}" if ap else "sem elemento de apoio sob o clique"
            self.statusBar().showMessage(f"Escada: início {onde}. Botão direito ou Enter: vai para "
                                         f"{self._nome_do_pavimento(f['fim'].pavimento)}", 8000)
        elif evento == "direito" and f["fase"] == "aguarda_direito":
            self._ir_para_pavimento(f["fim"].pavimento)
            planta.pontos_viga, planta.base = [f["p0"]], f["p0"]      # o início fica preso na planta de chegada
            f["fase"] = "fim"
            self.statusBar().showMessage("Escada: clique o elemento onde ela morre", 8000)
        elif evento == "clique" and f["fase"] == "fim":
            ap = esc.apoio_no_ponto(e, f["fim"].pavimento, ponto)
            p1 = ap[2] if ap else (float(ponto[0]), float(ponto[1]))
            apoios = [el.ApoioEscada(a[1], a[0], extremo) for a, extremo in ((f["apoio0"], "Início"), (ap, "Fim"))
                      if a is not None]
            try:
                limites = esc.limites_de_conforto(self.projeto, e)              # K.10j: critérios de conforto
                campos = esc.campos_do_lancamento(e, f["inicio"], f["fim"], f["p0"], p1, apoios, limites)
            except ValueError as erro:
                self.statusBar().showMessage(f"Escada: {erro}", 6000)
                return
            dono = campos.pop("pavimento")
            pav = next(p for p in e.pavimentos if p.id == dono)
            nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Escada"),
                                  [x.nome for x in pav.escadas])
            escada = el.Escada(nome=nome, tipo=f["tipo"], **campos)
            self._fluxo_escada = None
            planta.fluxo_escada = None
            planta.pontos_viga, planta.base = [], None
            if self._executar_dominio(criar(e, escada, pav.id)):
                n = esc.numero_de_espelhos(escada)
                atende = esc.degraus_por_conforto(escada.espelho * n, esc.comprimento(escada), limites)[3]
                aviso = "" if atende else "; fora das faixas de conforto, ajuste a linha ou os degraus no painel"
                self.statusBar().showMessage(f"{nome} lançada: {n} espelhos de {escada.espelho * 100:.1f} cm e pisos "
                                             f"de {escada.piso * 100:.1f} cm".replace(".", ",") + aviso, 8000)
            planta.ativar_selecionar()

    @staticmethod
    def _rotulo_apoio(e, ap) -> str:
        from estructo.modelo import comandos as cmd_mod
        try:
            obj = cmd_mod.localizar(e, ap[1])[3]
        except cmd_mod.ComandoRecusado:
            return ap[0]
        return f"{obj.nome} ({ap[0]})"

    def _lancar_escada(self, pontos) -> bool:
        from estructo.modelo import escadas as esc
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or len(pontos) != 2:
            return False
        try:
            campos = esc.parametros_por_dois_pontos(e, pav.id, pontos[0], pontos[1])
        except ValueError as erro:
            self.statusBar().showMessage(f"Escada: {erro}", 5000)
            return False
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Escada"),
                              [x.nome for x in pav.escadas])
        escada = el.Escada(nome=nome, **campos)
        if not self._executar_dominio(criar(e, escada, pav.id)):
            return False
        n = esc.numero_de_espelhos(escada)
        self.statusBar().showMessage(f"{nome} lançada: {n} espelhos de {escada.espelho * 100:.1f} cm e pisos de "
                                     f"{escada.piso * 100:.1f} cm; ajuste no painel".replace(".", ","), 6000)
        return True

    def iniciar_abertura(self, tipo: str = "Shaft") -> bool:
        """J.3: abertura (shaft, passagem) desenhada por cliques dentro de uma laje (Enter ou botão direito fecha o
        polígono, U desfaz o vértice, Esc sai); fica hospedada na laje que contém o polígono. `tipo`: "Shaft" ou, por
        Lajes › Furo em capa, "Furo em laje" (não mexe nos enchimentos)."""
        self._tipo_abertura = tipo
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar a abertura", 4000)
            return False
        planta.iniciar_lancamento("Abertura")
        self._ultimo_comando = "modelagem.abertura" if tipo == "Shaft" else "lajes.furo_capa"
        self.statusBar().showMessage("Abertura: escolha a forma na barra da planta (retangular: dois cantos; circular: centro e "
                                     "raio; poligonal: clique os vértices e Enter fecha)", 6000)
        return True

    def _lancar_abertura(self, pontos) -> bool:
        """A laje hospedeira é a do pavimento que contém a abertura inteira, sem encostar no contorno (o mesmo critério
        da validação); sem laje, recusa."""
        from estructo.geometria import poligonos as pg
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return False
        contorno = [(float(x), float(y)) for x, y in pontos]
        if abs(pg.area_assinada(contorno)) <= 1e-9:
            self.statusBar().showMessage("Abertura sem área", 4000)
            return False
        laje = next((lj for lj in pav.lajes if pg.contido_estritamente(contorno, lj.contorno)), None)
        if laje is None:
            self.statusBar().showMessage("A abertura precisa ficar inteira dentro de uma laje, sem encostar na borda",
                                         5000)
            return False
        abertura = el.Abertura(nome=proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [],
                                                                  "Abertura"), [a.nome for a in pav.aberturas]),
                               laje_id=laje.id, contorno=contorno, tipo=getattr(self, "_tipo_abertura", "Shaft"))
        if not self._executar_dominio(criar(e, abertura, pav.id)):
            return False
        self.statusBar().showMessage(f"{abertura.nome} em {laje.nome}; desenhe a próxima (Esc encerra)", 4000)
        return True

    def _lancar_bordo(self, pontos) -> bool:
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return False
        bordo = el.FechamentoBordo(nome=proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [],
                                                                      "Bordo"), [b.nome for b in pav.bordos]),
                                   pontos=[(float(x), float(y)) for x, y in pontos])
        if not self._executar_dominio(criar(e, bordo, pav.id)):
            return False
        self.statusBar().showMessage(f"{bordo.nome} lançado; o vazio fechado já aceita laje", 4000)
        return True

    def _lancar_laje(self, planta, contorno, posicao) -> bool:
        """J.2e (PLA-27): laje no vazio confirmado, com o h da barra e o título onde o usuário clicou (deslocamento em
        relação ao centroide); as vigas do contorno são as que têm um trecho sobre os lados do painel."""
        from estructo.geometria import poligonos as pg
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        op = self._opcoes_do_lancamento()
        h = op.get("h")
        if pav is None:
            return False
        if not h or h <= 0:
            self.statusBar().showMessage("Laje: informe o h na barra de opções", 5000)
            return False
        if pg.problemas_poligono(contorno):
            self.statusBar().showMessage("Laje: contorno inválido (lados cruzados ou repetidos)", 5000)
            return False
        if planta.titulo_sobre_vazio(posicao):      # J.15p (C-08): o título é o ponto que faz a laje existir
            self.statusBar().showMessage("Laje: o título não pode ficar sobre uma abertura ou um shaft; "
                                         "clique dentro da laje", 6000)
            return False
        from estructo.geometria.encontros import area_em_comum
        sobre = next((lj for lj in pav.lajes if area_em_comum(contorno, lj.contorno) > 1e-4), None)
        if sobre is not None:                         # J.3: o contorno desenhado não entra em outra laje
            self.statusBar().showMessage(f"Laje: o contorno entra na {sobre.nome}", 5000)
            return False
        self.barra_opcoes.guardar()
        c = pg.centroide(contorno)
        laje = el.Laje(nome=proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Laje"),
                                           [lj.nome for lj in pav.lajes]),
                       contorno=[(float(x), float(y)) for x, y in contorno], espessura=float(h),
                       vigas_contorno=pl.vigas_do_painel(planta.figuras, contorno),
                       deslocamento_titulo=(float(posicao[0] - c[0]), float(posicao[1] - c[1])),
                       cargas=_carga_da_barra(op.get("carga", 0.0)))
        if not self._executar_dominio(criar(e, laje, pav.id)):
            return False
        self.statusBar().showMessage(f"{laje.nome} lançada; clique no próximo vazio (Esc encerra)", 4000)
        return True

    def _tecla_lancamento(self, tecla: str) -> None:
        """F2: próximo ponto de inserção do pilar (Centro, Canto 1…4) ou alinhamento da viga (eixo, faces); F4: gira
        o pilar 90° no sentido anti-horário (MOD-18 a MOD-20)."""
        campos = self.barra_opcoes.campos
        if self.barra_opcoes.comando == "modelagem.pilar":
            if tecla == "F2" and "insercao" in campos:
                ordem = [v for _, v in INSERCAO_PILAR]
                atual = campos["insercao"].valor()
                campos["insercao"].definir_valor(ordem[(ordem.index(atual) + 1) % len(ordem)] if atual in ordem else ordem[0])
            elif tecla == "F4" and "angulo" in campos:
                campos["angulo"].definir_valor(((campos["angulo"].valor() or 0.0) + math.pi / 2) % (2 * math.pi))   # interno em rad
        elif self.barra_opcoes.comando == "modelagem.viga" and tecla == "F2" and "referencia" in campos:
            ordem = [v for _, v in REFERENCIAS_VIGA]
            atual = campos["referencia"].valor()
            campos["referencia"].definir_valor(ordem[(ordem.index(atual) + 1) % len(ordem)] if atual in ordem else ordem[0])
        for planta in self._plantas():
            planta._atualizar_marcador()
            self._previa_no_3d(planta, planta.previa_do_lancamento())    # F2/F4 mudam a prévia sem mover o cursor

    # --- J.22: desfazer por pavimento ----------------------------------------------------------------------------
    def _chave_desfazer(self):
        """O pavimento de trabalho (e o edifício dele): a pilha em que as ações entram e que Desfazer usa."""
        e = self._edificio_de_trabalho() if self.projeto is not None else None
        return (e.id if e is not None else None, self.pavimento_atual)

    @property
    def pilha_desfazer(self) -> QUndoStack:
        """A pilha do modelo do pavimento de trabalho (criada na primeira vez), ativa no grupo."""
        pilha = self.pilha_da_chave(self._chave_desfazer())
        if self.grupo_desfazer.activeStack() is not pilha:
            self.grupo_desfazer.setActiveStack(pilha)
        return pilha

    def pilha_da_chave(self, chave) -> QUndoStack:
        """A pilha do modelo de uma chave (edifício, pavimento), criada na primeira vez, sem trocar a ativa."""
        pilha = self._pilhas_modelo.get(chave)
        if pilha is None:
            # sem undoLimit: a pilha descartaria comandos que o Historico guarda e os dois sairiam de sincronia
            pilha = QUndoStack(self)
            # cada pilha avisa as próprias mudanças; o grupo não, porque trocar a pilha ativa (trocar de pavimento)
            # emitiria indexChanged e refaria tabelas e ocorrências sem nada ter mudado no modelo
            pilha.indexChanged.connect(self._apos_alteracao)
            pilha.cleanChanged.connect(self._ao_mudar_limpo)
            self._pilhas_modelo[chave] = pilha
            self.grupo_desfazer.addStack(pilha)
        return pilha

    def _ativar_pilha_do_pavimento(self) -> None:
        """J.22: trocar o pavimento de trabalho troca a pilha ativa (os botões Desfazer/Refazer acompanham)."""
        if getattr(self, "grupo_desfazer", None) is not None and self.projeto is not None:
            self.pilha_desfazer  # noqa: B018 (a propriedade cria e ativa a pilha do pavimento)

    def _pilhas_do_modelo(self) -> list:
        return list(self._pilhas_modelo.values())

    def _mover_no_modelo(self, desfazendo: bool) -> bool:
        """Desfazer/Refazer do modelo no pavimento de trabalho. Fora de ordem (outro pavimento fez ações depois), o
        histórico confere antes; se recusar, nada muda e a barra diz por quê."""
        from estructo_ui.desfazer import comandos_de_dominio
        pilha = self.pilha_desfazer
        if not (pilha.canUndo() if desfazendo else pilha.canRedo()):
            return False
        comando = pilha.command(pilha.index() - 1 if desfazendo else pilha.index())
        n = comandos_de_dominio(comando)
        if n and self.historico is not None:
            motivo = self.historico.motivo_para_nao_mover(self._chave_desfazer(), n, desfazendo)
            if motivo:
                verbo = "Desfazer" if desfazendo else "Refazer"
                self.statusBar().showMessage(f"{verbo}: {motivo}", 8000)
                return False
        pilha.undo() if desfazendo else pilha.redo()
        return True

    def desfazer_modelo(self) -> bool:
        return self._mover_no_modelo(True)

    def refazer_modelo(self) -> bool:
        return self._mover_no_modelo(False)

    def ha_alteracoes(self) -> bool:
        """Alterações não salvas no modelo, nas configurações ou numa pilha já descartada."""
        return self.projeto is not None and (any(not p.isClean() for p in self._pilhas_do_modelo())
                                             or not self.pilha_configuracoes.isClean()
                                             or self._alteracoes_fora_das_pilhas)

    def _limpar_pilhas(self) -> None:
        for pilha in self._pilhas_do_modelo():
            pilha.clear()
            pilha.setClean()
        self.pilha_configuracoes.clear()
        self.pilha_configuracoes.setClean()
        self._alteracoes_fora_das_pilhas = False

    def _assinatura_das_plantas(self) -> tuple:
        """O que as ações guardadas do modelo pressupõem: edifícios, plantas (IDs e ordem) e os lances dos pilares
        (nasce/morre), que dependem das plantas. Cota e altura das plantas não entram: as ações guardam os elementos
        pelos IDs das plantas, sem cota (J.8)."""
        if self.projeto is None:
            return ()
        return tuple((e.id, tuple(p.id for p in e.pavimentos),
                      tuple((pil.id, repr(pil.lances)) for pil in e.pilares)) for e in self.projeto.edificios)

    def _repeticoes(self) -> dict:
        return {} if self.projeto is None else {
            (e.id, p.id): p.repeticoes for e in self.projeto.edificios for p in e.pavimentos}

    def _configurar(self, comando) -> None:
        """Alteração feita numa janela de configuração (MOD-21): aplica sem entrar no Ctrl+Z.

        As ações guardadas do modelo trazem o elemento inteiro (com os lances do pilar, que
        dependem das plantas). Se a configuração mexeu em edifícios, plantas ou lances, desfazer
        uma ação antiga deixaria o modelo incoerente: o histórico do modelo recomeça (hipótese
        conservadora, avisada na barra de status). Seções, materiais e critérios não recomeçam.

        J.8 (pendência do G05A): replicar o tipo (mais repetições), mudar cota ou altura não recomeça: as plantas e os
        lances são os mesmos e o "desfazer tudo" do modelo volta ao edifício vazio. Menos repetições recomeça
        (hipótese conservadora: uma exceção guardada numa ocorrência que deixou de existir não teria onde voltar)."""
        antes, repeticoes = self._assinatura_das_plantas(), self._repeticoes()
        self.pilha_configuracoes.push(comando)
        depois = self._repeticoes()
        menos = any(depois.get(k, 0) < n for k, n in repeticoes.items())
        if (antes != self._assinatura_das_plantas() or menos) and any(p.count() for p in self._pilhas_do_modelo()):
            self._alteracoes_fora_das_pilhas = (self._alteracoes_fora_das_pilhas
                                                or any(not p.isClean() for p in self._pilhas_do_modelo()))
            for pilha in self._pilhas_do_modelo():
                pilha.clear()
            self.historico = Historico(self.projeto)
            self.statusBar().showMessage("Edifício ou plantas alterados: o histórico de desfazer do modelo recomeçou", 6000)

    def inverter_vigas(self) -> bool:
        """J.15h: Vigas › Inverter o sentido nas vigas escolhidas: título e dimensão girados 180° (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        try:
            dif = cm.inverter_vigas(e, self._selecao_3d)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Inverter o sentido: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    def unir_vigas(self) -> bool:
        """J.15j: Vigas › Unir com duas vigas escolhidas que se encontram pela ponta: vira uma só e a de maior numeração
        sai (Ctrl+Z separa de novo)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        vigas = [i for i in self._selecao_3d if self._tipo_do_id(e, i) == "Viga"]
        try:
            if len(vigas) != 2:
                raise ComandoRecusado("escolha duas vigas que se encontram pela ponta")
            a, b = sorted(vigas)
            dif = cm.unir_vigas(e, a, b)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Unir vigas: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self._selecionar_do_3d(frozenset(x.id for x in dif.alterados[:1]))
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    @staticmethod
    def _tipo_do_id(edificio, ident: str) -> str:
        from estructo.modelo import comandos as cm
        try:
            return cm.localizar(edificio, ident)[0]
        except cm.ComandoRecusado:      # id de outro edifício ou já apagado
            return ""

    def alternar_cadeado_da_cota(self, ident: str) -> bool:
        """J.15g1: clique no cadeado da cota: fechado (paramétrica) solta; aberto (comum) amarra aos vértices."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        try:
            dif = cm.alternar_cota_parametrica(e, ident)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Cadeado: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    def _executar_dominio(self, diferenca) -> bool:
        """Comando de domínio (H.2) no desfazer: valida e, se recusar, nada muda e a barra avisa."""
        from estructo.modelo.contorno_lajes import ajustar_lajes
        edificio = next((e for e in self.projeto.edificios if e.id == diferenca.edificio_id), None) \
            if self.projeto is not None else None
        if edificio is not None:                      # J.3c: lajes que o comando abre ou fecha, na mesma ação
            diferenca = ajustar_lajes(edificio, diferenca)
        if self._sem_edicao_nas_formas(diferenca):    # depois do ajuste: o que ele acrescenta também conta
            return False
        try:
            self.pilha_desfazer.push(ComandoDominio(self.historico, diferenca, self._propagar_diferenca,
                                                    self._chave_desfazer()))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        return True

    def executar_dominio_ia(self, diferenca, chave, origem: str) -> None:
        """M.2b (ADR-0008, 4): a diferença pedida pela IA entra como qualquer ação do usuário, pelo `ComandoDominio`
        na pilha do pavimento dela (Ctrl+Z desfaz). Recusa sobe como `ComandoRecusado` e nada muda."""
        from estructo.modelo.contorno_lajes import ajustar_lajes
        if self.projeto is None or self.historico is None:
            raise ComandoRecusado("nenhum projeto aberto")
        edificio = next((e for e in self.projeto.edificios if e.id == diferenca.edificio_id), None)
        if edificio is not None:
            diferenca = ajustar_lajes(edificio, diferenca)
        if self.plotagem_ligada and not so_anotacao_dif(diferenca):
            raise ComandoRecusado("Fôrmas (Ctrl+P) não edita a modelagem")
        chave = chave if chave is not None else self._chave_desfazer()
        self.pilha_da_chave(chave).push(ComandoDominio(self.historico, diferenca, self._propagar_diferenca, chave,
                                                       origem=origem))
        self.statusBar().showMessage(diferenca.descricao, 4000)
        self.realcar_ia([e.id for e in (*diferenca.criados, *diferenca.alterados)])

    def realcar_ia(self, ids) -> None:
        """M.2b2 (ADR-0008, 6): o que a IA criou ou mudou fica selecionado na planta e no 3D (o realce some na
        próxima seleção do engenheiro)."""
        ids = frozenset(ids)
        if not ids:
            return
        for planta in self._plantas():
            planta.selecionar(ids)
        for vista in self._vistas_3d():
            if shiboken6.isValid(vista):
                vista.selecionar(ids)

    def mostrar_previa_ia(self, previa) -> None:
        """M.2b2: prévia fantasma da proposta selecionada no painel (planta e 3D); None tira."""
        for planta in self._plantas():
            planta.definir_previa_ia(previa)
        for vista in self._vistas_3d():
            if shiboken6.isValid(vista):
                vista.definir_previa(list(previa.prismas) if previa is not None else [])

    def _propagar_diferenca(self, diferenca) -> None:
        """I.3: a diferença do domínio (executar, desfazer, refazer) vai para todas as vistas 3D abertas."""
        self._memo_consistencia = {}       # J.7: a consistência deste comando, para os marcadores e a validação
        if shiboken6.isValid(self.vista_principal):
            self.vista_principal.aplicar_diferenca(diferenca)
        for janela in self.janelas_3d:
            if shiboken6.isValid(janela):
                janela.vista.aplicar(diferenca)
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.aplicar_diferenca(diferenca)
        if any(e.tipo in ("VistaFolha", "DocumentoDesenho")
               for e in (*diferenca.criados, *diferenca.apagados, *diferenca.alterados)):
            self.redesenhar_folhas()          # P.7c: desfazer e refazer das vistas e dos documentos
            self.atualizar_pasta()            # P.7i: os detalhes da pasta e as miniaturas
        self._atualizar_marcadores(self._memo_consistencia)

    def editar_estilos_3d(self, vista=None) -> None:
        """Estilos de visualização (I.6c/I.6d, VIS-06 e VIS-07): o estilo por tipo e o da seção cortada ficam no
        projeto (pilha das configurações, MOD-21); a cor e a transparência dos selecionados agem na vista que pediu."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.estilos_3d import JanelaEstilos3D, SubstituirEstilo3D
        janela = JanelaEstilos3D(self.projeto.estilo_3d, vista, self)
        self._janela_estilos = janela
        if janela.exec() and janela.estilo != self.projeto.estilo_3d:
            self._configurar(SubstituirEstilo3D(self.projeto, janela.estilo))

    def _aplicar_estilo_3d(self) -> None:
        """Estilo do projeto em todas as vistas 3D abertas: só os lotes afetados mudam (quem chama ainda pode
        remontar a cena por outro motivo, como o `_recarregar_3d`)."""
        from estructo.estilo3d import EstiloVisualizacao
        from estructo_ui.vista3d.widget import Vista3D
        estilo = self.projeto.estilo_3d if self.projeto is not None else EstiloVisualizacao()
        Vista3D.estilo_projeto = copy.deepcopy(estilo)
        for vista in self._vistas_3d():
            if vista.cena.estilo != estilo:
                vista.cena.definir_estilo(Vista3D.estilo_projeto)
                vista.desenhar()

    def editar_estilos_planta(self) -> None:
        """Estilos da planta (pedido de 10/11/2026 05h11), primeira página da Central de estilos do modelador."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.estilos_planta import JanelaEstilosPlanta
        janela = JanelaEstilosPlanta(self.projeto.estilo_planta, self)
        if janela.exec() and janela.alterado():
            self.aplicar_estilo_planta(janela.estilo())

    def alternar_cota_parametrica(self, ligada: bool | None = None) -> None:
        """Cota paramétrica (pedido de 11/11/2026 00h28): ligada, os pontos medidos que caem num vértice de pilar ou
        de viga ficam amarrados nele e a cota acompanha o elemento. Vale para as cotas novas."""
        self.cota_parametrica = (not self.cota_parametrica) if ligada is None else bool(ligada)
        self.configuracoes.setValue("cotas/parametrica", self.cota_parametrica)
        botao = self.ribbon.botoes.get("desenho.cota_parametrica")
        if botao is not None:
            botao.setCheckable(True)
            botao.setChecked(self.cota_parametrica)
        self.statusBar().showMessage("Cota paramétrica " + ("ligada: as cotas novas acompanham pilares e vigas"
                                                            if self.cota_parametrica else "desligada"), 4000)

    def estilos_anotacao(self, edificio=None):
        """Os estilos de anotação do edifício (o de trabalho, se não vier outro); gravação inválida: os Padrão."""
        from estructo.desenho import estilos_anotacao as ea
        e = edificio if edificio is not None else (self._edificio_de_trabalho() if self.projeto is not None else None)
        try:
            return ea.ler(getattr(e, "estilos_anotacao", None) or {})
        except ea.EstilosAnotacaoInvalidos:
            return ea.ler({})

    def padrao_estilos_anotacao(self) -> dict:
        """O padrão do usuário (gravado no programa, fora do projeto); vazio se não houver ou estiver inválido."""
        from estructo.desenho import estilos_anotacao as ea
        texto = self.configuracoes.value("estilos_anotacao/texto", "") if hasattr(self, "configuracoes") else ""
        if not texto:
            return {}
        try:
            return ea.de_texto(str(texto))
        except ea.EstilosAnotacaoInvalidos:
            return {}

    def gravar_padrao_estilos_anotacao(self, dados: dict) -> None:
        from estructo.desenho import estilos_anotacao as ea
        self.configuracoes.setValue("estilos_anotacao/texto", ea.para_texto(dados))
        self.configuracoes.sync()

    def editar_estilos_anotacao(self) -> bool:
        """Pedido de 11/11/2026 09h20: estilos da tag, do texto com chamada, da nota e do título da planta, no
        edifício (vão no template). O que muda vai pela pilha das configurações; os desenhos de cada estilo acompanham
        por um comando de domínio (Ctrl+Z do modelo)."""
        e = self._edificio_de_trabalho() if self.projeto is not None else None
        if e is None:
            self.statusBar().showMessage("Abra um edifício para editar os estilos de anotação", 5000)
            return False
        from estructo_ui.janelas.estilos_anotacao import JanelaEstilosAnotacao
        janela = JanelaEstilosAnotacao(e.estilos_anotacao, self.padrao_estilos_anotacao(), self)
        janela.padraoGravado.connect(self.gravar_padrao_estilos_anotacao)
        if not self.executar_janela_estilos(janela) or not janela.alterado():
            return False
        return self.aplicar_estilos_anotacao(e, janela.dados(), janela.renomeados)

    def executar_janela_estilos(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def aplicar_estilos_anotacao(self, edificio, dados: dict, renomeados: dict | None = None) -> bool:
        from estructo.desenho import estilos_anotacao as ea
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.estilos_anotacao import SubstituirEstilosAnotacao
        self._configurar(SubstituirEstilosAnotacao(self.projeto, edificio, dados))
        mudancas = ea.desenhos_a_atualizar(edificio, ea.ler(dados), renomeados or {})
        if mudancas:
            dif = cm.Diferenca("Desenhos seguem os estilos de anotação", edificio.id, alterados=tuple(
                a for ident, campos in mudancas.items() for a in cm.alterar(edificio, ident, **campos).alterados))
            self._executar_dominio(dif)
        for planta in self._plantas():
            planta.redesenhar()
        self.statusBar().showMessage(f"Estilos de anotação de {edificio.nome} alterados"
                                     + (f"; {len(mudancas)} desenho(s) atualizado(s)" if mudancas else ""), 4000)
        return True

    def editar_estilo_cota(self) -> None:
        """Estilo de cota (pedido de 11/11/2026 00h31): texto, cor, símbolo, unidade e precisão; fica no projeto."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.estilo_cota import JanelaEstiloCota
        janela = JanelaEstiloCota(self.projeto.estilo_planta, self)
        if janela.exec() and janela.alterado():
            self.aplicar_estilo_planta(janela.estilo())

    def editar_esquema_plotagem(self) -> bool:
        """J.14c: janela do esquema de plotagem do edifício (três estados, conversão, exportar e importar). O que muda
        vai pela pilha das configurações (como os estilos da planta) e as plantas redesenham."""
        e = self._edificio_de_trabalho() if self.projeto is not None else None
        if e is None:
            self.statusBar().showMessage("Abra um edifício para configurar o esquema de plotagem", 5000)
            return False
        from estructo_ui.janelas.esquema_plotagem import JanelaEsquemaPlotagem
        janela = JanelaEsquemaPlotagem(e.esquema_plotagem, self)
        if not self.executar_janela_esquema(janela) or not janela.alterado():
            return False
        return self.aplicar_esquema_plotagem(e, janela.sobreposicao())

    def editar_estilos_plotagem(self) -> bool:
        """21/11/2026 23h40: estilos de plotagem do edifício (os do programa, os salvos e o de cada categoria de
        pavimento) e o estilo da planta aberta. A tabela vai pela pilha das configurações; as plantas redesenham."""
        from estructo_ui.janelas.estilos_plotagem import JanelaEstilosPlotagem, SubstituirEstilosPlotagem
        planta = self._planta_de_trabalho()
        e = getattr(planta, "edificio", None) or (self._edificio_de_trabalho() if self.projeto is not None else None)
        if e is None:
            self.statusBar().showMessage("Abra a planta de um edifício para escolher o estilo de plotagem", 5000)
            return False
        atual = planta.estilo_plotagem() if planta is not None and hasattr(planta, "estilo_plotagem") else None
        esquema = planta.esquema() if planta is not None and hasattr(planta, "esquema") else None
        janela = JanelaEstilosPlotagem(e.estilos_plotagem, atual or "Planta de fôrmas", self, esquema=esquema)
        if not self.executar_janela_esquema(janela):
            return False
        if janela.alterado():
            self._configurar(SubstituirEstilosPlotagem(self.projeto, e, janela.dados()))
        if planta is not None and janela.aplicar_na_planta is not None:
            planta.estilo_plotagem_escolhido = janela.aplicar_na_planta
        for p in self._plantas():
            p._esquema_conferido = False
            p.redesenhar()
        nome = planta.estilo_plotagem() if planta is not None and hasattr(planta, "estilo_plotagem") else ""
        self.statusBar().showMessage(f"Estilo de plotagem da planta: {nome}", 5000)
        return True

    def executar_janela_esquema(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def exportar_planta_dxf(self, caminho: str | None = None) -> bool:
        """P.7l1: a planta do pavimento de trabalho em DXF, como sai nas fôrmas (Ctrl+P), com as layers da
        configuração do DWG do edifício e, se o LAYERST.DAT de fôrmas estiver importado nas Preferências, os nomes e
        as cores das layers do TQS."""
        from estructo.desenho import config_dwg as cd
        from estructo.desenho import esquema_plotagem as ep
        from estructo.desenho import planta_dxf as pd
        from estructo_ui.planta import exportar_dxf as ex
        planta = self._planta_de_trabalho()
        if planta is None or getattr(planta, "edificio", None) is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra a planta de um pavimento para exportar o DXF", 5000)
            return False
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None)
        if caminho is None:
            nome = f"{e.nome}-{pav.nome if pav is not None else 'planta'}-formas.dxf".replace(" ", "_")
            caminho, _ = QFileDialog.getSaveFileName(self, "Planta de fôrmas em DXF", nome, "Desenho DXF (*.dxf)")
            if not caminho:
                return False
        try:
            esquema = ep.do_edificio(e.esquema_plotagem)
            config = cd.do_edificio(e.config_dwg, esquema)
        except (ep.EsquemaInvalido, cd.ConfigDwgInvalida):
            config = cd.padrao()
        tabela = pref.ler_tabelas_camadas(self.configuracoes).get("formas")
        try:
            _, rel = ex.exportar_planta_formas(planta, caminho, config, tabela)
        except (OSError, pd.PlantaDxfInvalida) as erro:
            QMessageBox.critical(self, "Não foi possível exportar", f"{caminho}\n\n{erro}")
            return False
        origem = "layers do LAYERST.DAT" if tabela is not None else "layers da configuração do DWG"
        self.statusBar().showMessage(f"Planta exportada: {caminho} ({rel.resumo()}, {origem})", 8000)
        return True

    def editar_config_dwg(self) -> bool:
        """J.14d: layers do DWG do edifício (começam iguais às layers da fôrma do esquema de plotagem)."""
        from estructo.desenho import esquema_plotagem as ep
        e = self._edificio_de_trabalho() if self.projeto is not None else None
        if e is None:
            self.statusBar().showMessage("Abra um edifício para configurar o DWG", 5000)
            return False
        from estructo_ui.janelas.config_dwg import JanelaConfigDwg, SubstituirConfigDwg
        try:
            esquema = ep.do_edificio(e.esquema_plotagem)
        except ep.EsquemaInvalido:
            esquema = ep.padrao()
        janela = JanelaConfigDwg(e.config_dwg, esquema, self)
        if not self.executar_janela_esquema(janela) or not janela.alterado():
            return False
        self._configurar(SubstituirConfigDwg(self.projeto, e, janela.sobreposicao()))
        self.statusBar().showMessage(f"Configuração do DWG de {e.nome} alterada", 4000)
        return True

    def aplicar_esquema_plotagem(self, edificio, sobreposicao: dict) -> bool:
        from estructo_ui.janelas.esquema_plotagem import SubstituirEsquemaPlotagem
        self._configurar(SubstituirEsquemaPlotagem(self.projeto, edificio, sobreposicao))
        for planta in self._plantas():
            planta._esquema_conferido = False
            planta.redesenhar()
        self.statusBar().showMessage(f"Esquema de plotagem de {edificio.nome} alterado", 4000)
        return True

    def aplicar_estilo_planta(self, estilo) -> None:
        """Grava o estilo no projeto pela pilha das configurações (Ctrl+Z das configurações volta)."""
        from estructo_ui.janelas.estilos_planta import SubstituirEstiloPlanta
        self._configurar(SubstituirEstiloPlanta(self.projeto, estilo))

    def _aplicar_estilo_planta(self) -> None:
        """Estilo do projeto em todas as plantas abertas: as que tinham outro estilo redesenham."""
        from estructo.estilo_planta import EstiloPlanta
        from estructo_ui.planta.vista import VistaPlanta
        estilo = copy.deepcopy(self.projeto.estilo_planta if self.projeto is not None else EstiloPlanta())
        if estilo == VistaPlanta.estilo_projeto:
            return
        VistaPlanta.estilo_projeto = estilo
        for planta in self._plantas():
            planta.redesenhar()

    def _recarregar_3d(self, _indice: int = 0) -> None:
        """Configuração mudou (plantas, cotas, edifício trocado): as vistas 3D remontam a cena."""
        self._aplicar_estilo_planta()
        import json
        for planta in self._plantas():                 # J.14c: esquema de plotagem desfeito ou refeito
            sobre = getattr(planta.edificio, "esquema_plotagem", None) or {}
            if planta._cache_esquema[0] is not None and \
                    json.dumps(sobre, sort_keys=True, ensure_ascii=False) != planta._cache_esquema[0]:
                planta.redesenhar()
        if not shiboken6.isValid(self.vista_principal):
            return
        self._aplicar_estilo_3d()
        self.vista_principal.recarregar_modelo()
        for janela in list(self.janelas_3d):       # janela própria: remonta, ou fecha se o edifício saiu do projeto
            if not shiboken6.isValid(janela):
                continue
            if self.projeto is None or not any(e is janela.edificio for e in self.projeto.edificios):
                janela.close()
            else:
                janela.vista.carregar(janela.edificio, janela.vista.cena.pavimento_ativo, enquadrar=False)
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.recarregar_3d()
        self._atualizar_marcadores()

    def _fonte_3d(self):
        """Edifício e pavimento ativo da janela 3D do modelador."""
        e = self._edificio_de_trabalho()
        pav = self.pavimento_atual if e is not None and any(p.id == self.pavimento_atual for p in e.pavimentos) else None
        return e, pav

    # --- renumerar pelo CG (J.1o, PLA-45) ---------------------------------------------------------
    def menu_renumerar(self) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("menuRenumerar")
        menu.addAction("Pilares do edifício pelo CG", lambda: self.renumerar("Pilar"))
        menu.addAction("Vigas do pavimento pelo CG", lambda: self.renumerar("Viga"))
        menu.addAction("Lajes do pavimento pelo CG", lambda: self.renumerar("Laje"))
        menu.addSeparator()
        menu.addAction("Só os selecionados pelo CG", self.renumerar_selecionados).setObjectName("renumerarSelecionados")
        menu.setToolTip("Esquerda para a direita, de cima para baixo; vigas: horizontais e depois verticais "
                        "(da esquerda para a direita, de baixo para cima). Números únicos, a partir do primeiro número "
                        "do padrão de títulos. Com elementos selecionados, só eles são renumerados.")
        return menu

    def renumerar_selecionados(self) -> bool:
        """Pedido de 10/11/2026 00h26: renumera só a seleção (pilares, vigas e lajes), pelo CG, num Ctrl+Z."""
        from estructo.modelo import comandos as cm
        from estructo.modelo import numeracao as nu
        e = self._edificio_de_trabalho()
        ids = self._ids_do_modelo()
        if e is None or not ids:
            self.statusBar().showMessage("Selecione os elementos a renumerar", 4000)
            return False
        tipos = []
        for i in ids:
            try:
                t = cm.localizar(e, i)[0]
            except cm.ComandoRecusado:
                continue
            if t in ("Pilar", "Viga", "Laje") and t not in tipos:
                tipos.append(t)
        if not tipos:
            self.statusBar().showMessage("Renumerar vale para pilares, vigas e lajes", 4000)
            return False
        difs = []
        try:
            for t in tipos:
                d = nu.renumerar(e, t, self.pavimento_atual or "", self.projeto.padroes_titulo, somente=ids)
                if not d.vazia:
                    difs.append(d)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not difs:
            self.statusBar().showMessage("Numeração da seleção já está na ordem pelo CG", 4000)
            return False
        dif = cm.Diferenca("Renumerar os selecionados pelo CG", e.id,
                           alterados=tuple(x for d in difs for x in d.alterados))
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{dif.descricao}: {len(dif.alterados)} título(s) trocados", 5000)
        return True

    def renumerar(self, tipo: str) -> bool:
        """Renumera pelo CG (ação do modelo, Ctrl+Z desfaz): pilares no edifício, vigas e lajes no pavimento atual.
        J.26 (pedido de 11/11/2026 22h46): com elementos desse tipo selecionados, só eles são renumerados."""
        from estructo.modelo import comandos as cm
        from estructo.modelo import numeracao as nu
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro", 4000)
            return False
        selecionados = [i for i in self._ids_do_modelo() if self._tipo_do_id(e, i) == tipo]
        try:
            dif = nu.renumerar(e, tipo, self.pavimento_atual or "", self.projeto.padroes_titulo,
                               somente=selecionados or None)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if dif.vazia:
            self.statusBar().showMessage("Numeração já está na ordem pelo CG", 4000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{dif.descricao}: {len(dif.alterados)} título(s) trocados", 5000)
        return True

    # --- menu do botão direito (J.1k, PLA-38 e PLA-42) -----------------------------------------
    def menu_da_planta(self, planta, ident: str, canto: str = "") -> QMenu:
        """Menu da seleção na planta: Propriedades, Mover, Copiar, Apagar, Copiar e Aplicar propriedades e, num canto
        de pilar, o Ponto fixo. Mover e Copiar entram com o J.2d (aparecem desligados)."""
        from estructo.modelo import comandos as cm
        menu = QMenu(self)
        menu.setObjectName("menuPlanta")
        e = self._edificio_de_trabalho()
        tudo = [i for i in self._selecao_3d if i]
        sel = self._ids_do_modelo()                  # J.1h: cortes só no Apagar

        def tipo_de(i):
            try:
                return cm.localizar(e, i)[0]
            except (KeyError, LookupError, cm.ComandoRecusado):
                return None
        tipos = {tipo_de(i) for i in sel} if e is not None else set()
        propriedades = menu.addAction("Propriedades", lambda: self._mostrar_propriedades(flutuante=True))
        propriedades.setEnabled(bool(sel))
        menu.addSeparator()
        menu.addAction("Mover\tF4", self.mover_selecao).setEnabled(bool(sel))
        menu.addAction("Copiar\tCtrl+Shift+C", self.copiar_selecao).setEnabled(bool(sel))
        menu.addAction("Espelhar", self.espelhar_selecao).setEnabled(bool(sel))
        menu.addAction("Converter elementos…", self.converter_elementos).setEnabled(bool(sel))
        menu.addAction("Colar\tCtrl+V", self.colar).setEnabled(self._area_copia is not None)
        menu.addAction("Apagar\tDelete", self.apagar_selecao).setEnabled(bool(tudo))
        menu.addSeparator()
        copiar = menu.addAction("Copiar propriedades", lambda: self._copiar_propriedades(sel[0], tipo_de(sel[0])))
        copiar.setEnabled(len(sel) == 1 and None not in tipos)
        origem = self._propriedades_copiadas
        aplicar = menu.addAction("Aplicar propriedades", self.aplicar_propriedades)
        aplicar.setEnabled(bool(origem) and bool(sel) and tipos == {origem[1]} and sel != [origem[0]])
        if origem:
            aplicar.setToolTip(f"De {origem[2]} ({origem[1].lower()})")
        cortes = [i for i in tudo if self._corte_e_dono(i)[0] is not None]
        if cortes:                                   # J.1q: o corte escolhido no 3D
            menu.addSeparator()
            alvo = ident if ident in cortes else cortes[0]
            ir = menu.addAction("Ir para o Corte", lambda: self.ir_para_o_corte(alvo))
            ir.setObjectName("irParaCorte")
            ir.setEnabled(len(cortes) == 1)
            ver = menu.addAction("Mostrar no 3D", lambda: self.mostrar_corte_no_3d(alvo, planta))
            ver.setObjectName("mostrarCorte3d")
            ver.setEnabled(len(cortes) == 1)
        if "Escada" in tipos and len(sel) == 1:     # K.10e (pedido de 13/11/2026 16h42)
            menu.addSeparator()
            menu.addAction("Abrir em 3D", lambda: self.abrir_escada_em_3d(sel[0])).setObjectName("abrirEscada3d")
        pilar = next((p for p in e.pilares if p.id == ident), None) if e is not None else None
        if pilar is not None:
            menu.addSeparator()
            if canto:
                menu.addAction("Ponto fixo neste vértice",
                               lambda: self._fixar_canto(planta, pilar.id, canto)).setObjectName("pontoFixo")
            if pilar.insercao != "Centro":
                menu.addAction("Tirar ponto fixo", lambda: self._fixar_canto(planta, pilar.id, "Centro"))
        return menu

    _propriedades_copiadas: tuple | None = None       # (ID, tipo, nome) da origem do Copiar propriedades
    _area_copia: tuple | None = None                  # J.2d: (ID do edifício, IDs, ponto base, contornos)

    # --- mover, copiar e colar (J.2d, PLA-16, PLA-41) ---------------------------------------------
    def _planta_de_trabalho(self):
        plantas = self._plantas()
        atual = self.abas_centrais.currentWidget()
        return next((p for p in plantas if atual is not None and atual.isAncestorOf(p)), plantas[0] if plantas else None)

    def alternar_ortogonal(self) -> bool:
        """Shift+F10 (e F8/F10 na vista): liga ou desliga o Ortogonal da planta de trabalho; vale no meio de um comando."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        planta.alternar_ortogonal()
        return True

    def medir_distancia(self) -> bool:
        """Ferramentas > Medir distância (pedido de 10/11/2026 05h01): liga o Medir da planta de trabalho (dois pontos,
        com os snaps); sem planta aberta, a medição de distância da vista 3D."""
        planta = self._planta_de_trabalho()
        if planta is not None:
            planta.botao_medir.setChecked(True)
            self.statusBar().showMessage("Medir: clique os dois pontos na planta (Esc cancela)", 6000)
            return True
        vista = next(iter(self._vistas_3d()), None)
        if vista is not None:
            vista.modos_medicao["Distância"].setChecked(True)
            self.statusBar().showMessage("Medir: clique os dois pontos no 3D (Esc conclui)", 6000)
            return True
        self.statusBar().showMessage("Abra um edifício para medir", 4000)
        return False

    def aceitar_elemento_sob_o_cursor(self):
        """J.15l2 (referência TQS V22, "Brilho de seleção", 11/11/2026 02h22): comando de edição pelo acelerador sem
        nada escolhido aceita na hora o elemento que brilha sob o cursor (o mesmo que o clique escolheria) e segue.
        Devolve a planta de trabalho."""
        planta = self._planta_de_trabalho()
        if (planta is not None and planta.comando is None and not planta.selecao and planta.brilho_id
                and planta.brilho.isVisible()):
            self._selecionar_do_3d(frozenset({planta.brilho_id}))
        return planta

    def mover_selecao(self) -> bool:
        """F4 (ou M+Enter): Mover a seleção por ponto base e destino. No lançamento do pilar, o F4 gira 90°."""
        if any(p.lancamento is not None for p in self._plantas()):
            self._tecla_lancamento("F4")
            return False
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_mover():
            self.statusBar().showMessage("Selecione na planta o que mover", 4000)
            return False
        self.mostrar_dica("editar.mover", "O elemento acompanha o mouse: clique a posição final (ou digite x;y e "
                          "Enter: o deslocamento a partir do ponto de referência). F + Enter: o elemento volta ao "
                          "lugar e você clica o ponto inicial e o final, e ele anda na direção e pela distância da "
                          "reta entre os dois. Esc cancela.")
        return True

    def estender_selecao(self) -> bool:
        """F12 ou S+Enter (stretch, pedido de 10/11/2026): com a seleção da caixa da direita para a esquerda, ponto
        base e destino; os pilares cruzados andam inteiros, vigas, lajes e desenhos esticam pelos vértices na caixa."""
        planta = self._planta_de_trabalho()
        if planta is None or not planta.iniciar_estender():
            self.statusBar().showMessage("Estender: selecione com a caixa da direita para a esquerda (cruzando) e "
                                         "tecle F12 de novo", 6000)
            return False
        self._ultimo_comando = "editar.estender"
        self.statusBar().showMessage("Estender: clique o ponto base e o destino (x;y digitado vale; Esc cancela)", 6000)
        return True

    def nascer_morrer(self, janela_pronta=None) -> bool:
        """Nasce / morre (pedido de 10/11/2026): a janela com o esquema dos pavimentos para escolher graficamente a
        planta em que os pilares escolhidos nascem e morrem; um Ctrl+Z desfaz todos. `janela_pronta(janela)` é o
        gancho dos testes (em vez do exec)."""
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.nasce_morre import JanelaNasceMorre
        e = self._edificio_de_trabalho()
        pilares = [p for p in (e.pilares if e else ()) if p.id in set(self._ids_do_modelo())]
        if not pilares:
            self.statusBar().showMessage("Nasce / morre: escolha um ou mais pilares na planta", 5000)
            return False
        diferentes = len({(p.nasce_pavimento_id, p.morre_pavimento_id) for p in pilares}) > 1
        janela = JanelaNasceMorre(e, [p.nome for p in pilares], pilares[0].nasce_pavimento_id,
                                  pilares[0].morre_pavimento_id, self, diferentes=diferentes)
        if not (janela_pronta(janela) if janela_pronta else janela.exec()):
            return False
        nasce, morre = janela.escolha()
        alterados = []
        for p in pilares:
            if (p.nasce_pavimento_id, p.morre_pavimento_id) != (nasce, morre):
                alterados += cm.alterar(e, p.id, nasce_pavimento_id=nasce, morre_pavimento_id=morre).alterados
        if not alterados:
            return False
        nomes = ", ".join(p.nome for p in pilares)
        return self._executar_dominio(cm.Diferenca(f"Nasce / morre de {nomes}", e.id, alterados=tuple(alterados)))

    def _estender(self, planta, a, b, caixa) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids or caixa is None:
            return False
        try:
            dif = cm.estender(e, ids, caixa, b[0] - a[0], b[1] - a[1], planta.pavimento_ativo or "")
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not dif.alterados:
            self.statusBar().showMessage("Estender: nenhum vértice dentro da caixa", 5000)
            return False
        return self._executar_dominio(dif)

    def espelhar_selecao(self) -> bool:
        """Espelhar a seleção (09/11/2026 22h34): dois pontos do eixo de simetria, como a Linha; depois a pergunta
        se apaga os originais (decisão das 22h37)."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_espelhar():
            self.statusBar().showMessage("Selecione na planta o que espelhar", 4000)
            return False
        self._ultimo_comando = "editar.espelhar"
        self.statusBar().showMessage("Espelhar: clique os dois pontos do eixo de simetria (Esc cancela)", 6000)
        return True

    def rodar_selecao(self) -> bool:
        """J.4 Rodar (D.2L): centro, direção de referência e direção final na planta; os elementos giram em volta do
        centro (Ctrl+Z desfaz). Para cópias giradas ou ângulo digitado: Converter elementos › Girar."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_rodar():
            self.statusBar().showMessage("Selecione na planta o que rodar", 4000)
            return False
        self._ultimo_comando = "editar.rodar"
        self.statusBar().showMessage("Rodar: clique o centro, um ponto da direção de referência e o da direção final "
                                     "(Esc cancela)", 6000)
        return True

    def _rodar(self, planta, centro, angulo: float) -> bool:
        import math
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids or abs(angulo) <= 1e-12:
            return False
        try:
            dif = cm.girar(e, ids, centro, angulo)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            presas = cm.lajes_presas(e, ids)
            self.statusBar().showMessage(AVISO_LAJE_PRESA if presas else
                                         f"{dif.descricao} ({math.degrees(angulo):.1f}°); Ctrl+Z desfaz", 5000)
        return ok

    def escalar_selecao(self) -> bool:
        """J.13 Escalar (pedido de 11/11/2026 00h33): ponto base e fator (digitado, ou referência e novo comprimento
        por cliques); só textos, desenhos e anotações escalam, os elementos estruturais da seleção ficam."""
        planta = self._planta_de_trabalho()
        if planta is None or not planta.iniciar_escalar():
            self.statusBar().showMessage("Selecione na planta os textos, desenhos ou anotações a escalar (os "
                                         "elementos estruturais não escalam)", 5000)
            return False
        self._ultimo_comando = "editar.escalar"
        ignorados = len(planta.elementos_escolhidos() - planta.ids_escalaveis())
        self.statusBar().showMessage("Escalar: clique o ponto base" + (
            f"; {ignorados} elemento(s) estrutural(is) da seleção não escala(m)" if ignorados else ""), 6000)
        return True

    def _escalar(self, planta, centro, fator: float) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            return False
        if abs(fator - 1.0) <= 1e-12:
            self.statusBar().showMessage("Escalar: fator 1, nada mudou", 4000)
            return False
        try:
            dif = cm.escalar(e, ids, centro, fator)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            fora = len(set(ids)) - len(dif.alterados)
            self.statusBar().showMessage(f"{dif.descricao} (fator {fator:.4g})".replace(".", ",") + (
                f"; {fora} elemento(s) estrutural(is) ficou(aram) como estava(m)" if fora else "") + "; Ctrl+Z desfaz",
                5000)
        return ok

    def selecionar_semelhantes(self) -> bool:
        """J.4 Selecionar semelhantes (D.2L): na planta de trabalho, os elementos do mesmo tipo e da mesma seção que
        os escolhidos (pilar: b × h ou o polígono nesta planta; viga: b × h; laje: tipo e h; os demais: o tipo)."""
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        ids = self._ids_do_modelo()
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None or not ids:
            self.statusBar().showMessage("Selecione na planta um elemento para achar os semelhantes", 4000)
            return False
        from estructo.modelo import comandos as cm

        def chave(obj):
            tipo = type(obj).__name__
            if tipo == "Pilar":
                lance = obj.lance(pav.id)
                if lance is None:
                    return None
                return tipo, round(lance.b, 4), round(lance.h, 4), tuple(lance.poligono or ())
            if tipo == "Viga":
                return tipo, round(obj.b, 4), round(obj.h, 4)
            if tipo == "Laje":
                return tipo, obj.tipo, round(obj.espessura, 4)
            if tipo == "DesenhoPlanta":
                return tipo, obj.tipo
            return (tipo,)
        alvos = set()
        for ident in ids:
            try:
                alvos.add(chave(cm.localizar(e, ident)[3]))
            except cm.ComandoRecusado:
                continue
        alvos.discard(None)
        candidatos = [*e.pilares, *pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos, *pav.desenhos,
                      *pav.furos_viga, *pav.escadas, *pav.muros, *pav.cortinas, *e.eixos]
        achados = frozenset(o.id for o in candidatos if chave(o) in alvos)
        self._selecionar_do_3d(achados)
        self.statusBar().showMessage(f"Selecionar semelhantes: {len(achados)} elemento(s)", 5000)
        return bool(achados)

    def abrir_converter(self, n: int, centro):
        """A janela do Converter elementos (os testes trocam por uma que já responde)."""
        from estructo_ui.janelas.converter import JanelaConverter
        janela = JanelaConverter(n, centro, self)
        return janela.pedido() if janela.exec() else None

    def converter_elementos(self) -> bool:
        """Converter elementos (22h45): matriz em X/Y com número de cópias, mover, matriz polar, girar, reflexão."""
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        ids = self._ids_do_modelo()
        if planta is None or planta.edificio is None or not ids:
            self.statusBar().showMessage("Selecione na planta o que converter", 4000)
            return False
        contornos = [p for c in planta._contornos_da_selecao() for p in c]
        centro = pg.centroide(contornos) if len(contornos) >= 3 else (0.0, 0.0)
        if len(contornos) >= 3:
            xs, ys = [p[0] for p in contornos], [p[1] for p in contornos]
            centro = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)     # centro da caixa da seleção
        pedido = self.abrir_converter(len(ids), centro)
        if pedido is None:
            return False
        op, v = pedido
        e = planta.edificio
        if op == "Reflexão":
            return self.espelhar_selecao()
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            if type(obj).__name__ in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, type(obj).__name__), usados)
            if type(obj).__name__ == "Eixo":             # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                nome = obj.nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            nome = obj.nome
            while nome in usados:
                nome += "'"
            return nome
        try:
            if op == "Copiar":
                dif = cm.matriz(e, ids, v["dx"], v["nx"], v["dy"], v["ny"], nomear)
            elif op == "Mover":
                dif = cm.mover(e, ids, v["dx"], v["dy"])
            elif op == "Matriz polar":
                dif = cm.matriz_polar(e, ids, v["centro"], v["n_itens"], v["angulo_entre"], v["girar_elementos"], nomear)
            else:
                dif = cm.girar(e, ids, v["centro"], v["angulo"], v["apagar_originais"], nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            presas = cm.lajes_presas(e, ids) if op in ("Mover", "Girar") and dif.alterados else []
            self.statusBar().showMessage(AVISO_LAJE_PRESA if presas else f"{dif.descricao}; Ctrl+Z desfaz", 5000)
        return ok

    def perguntar_apagar_originais(self) -> bool | None:
        """True apaga os originais, False mantém (cria as cópias espelhadas), None cancela."""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Espelhar", "Apagar os elementos originais?",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                 | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Cancel:
            return None
        return r == QMessageBox.StandardButton.Yes

    def _espelhar(self, planta, a, b) -> bool:
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            self.statusBar().showMessage("Nada para espelhar: os cortes não se espelham", 4000)
            return False
        apagar = self.perguntar_apagar_originais()
        if apagar is None:
            return False
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            if type(obj).__name__ in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, type(obj).__name__), usados)
            if type(obj).__name__ == "Eixo":             # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                nome = obj.nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            nome = obj.nome
            while nome in usados:
                nome += "'"
            return nome
        try:
            dif = cm.espelhar(e, ids, a, b, apagar_originais=apagar, nomear=nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        from estructo.modelo.enchimentos import ids_novos
        novas_cubetas = frozenset(ids_novos(dif, ids)) if ok and not apagar else frozenset()
        if ok and (dif.criados or novas_cubetas):
            self._selecionar_do_3d(frozenset(x.id for x in dif.criados) | novas_cubetas)
        elif ok and cm.lajes_presas(e, ids):
            self.statusBar().showMessage(AVISO_LAJE_PRESA, 6000)
        return ok

    def iniciar_linha(self) -> bool:
        """Linha (L): linhas de construção na planta; somem no zoom ou quando outro comando termina."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar linhas", 4000)
            return False
        planta.iniciar_linha()
        self._ultimo_comando = "desenho.linha"
        self.statusBar().showMessage("Linha: clique os pontos (Esc encerra; as linhas somem no zoom ou no fim do "
                                     "próximo comando)", 6000)
        return True

    def perguntar_texto(self, titulo: str, atual: str = "") -> str | None:
        """Texto de várias linhas do Texto e da Nota (gancho para os testes); vazio ou cancelado: None."""
        texto, ok = QInputDialog.getMultiLineText(self, titulo, "Texto:", atual)
        return texto if ok and texto.strip() else None

    def perguntar_furo(self, furo, viga):
        """Janela "Dados de furos em vigas" (gancho dos testes); cancelada: None."""
        from estructo_ui.janelas.furo_viga import JanelaFuroViga
        janela = JanelaFuroViga(furo, viga, self)
        return janela.furo() if janela.exec() == JanelaFuroViga.DialogCode.Accepted else None

    def criar_furo_viga(self, planta, ponto) -> bool:
        """J.3b (PLA-09): o clique escolhe a viga da planta mais perto (até meia largura + 10 cm do eixo) e a posição
        do furo ao longo dela; a janela pede os dados. Os últimos dados digitados voltam no próximo furo."""
        import math
        from estructo.modelo import FuroViga
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        perto = []
        for v in pav.vigas:
            if len(v.pontos) < 2:
                continue
            s = posicao_na_viga(v, ponto)
            lugar = ponto_na_viga(v, s)
            if lugar is not None:
                perto.append((math.dist(lugar[0], ponto) - (v.b / 2 + abs(v.excentricidade)), v, s))
        perto = [x for x in perto if x[0] <= 0.10]
        if not perto:
            self.statusBar().showMessage("Furo em viga: clique sobre uma viga", 5000)
            return False
        _d, viga, posicao = min(perto, key=lambda x: x[0])
        usados = {f.nome for f in pav.furos_viga}
        n = 1
        while f"F{n}" in usados:
            n += 1
        base = getattr(self, "_ultimo_furo", None)
        furo = FuroViga(f"F{n}", viga_id=viga.id, posicao=round(posicao, 4))
        if base is not None:
            for campo in ("formato", "largura", "altura", "referencia", "distancia", "chamada"):
                setattr(furo, campo, getattr(base, campo))
        dados = self.perguntar_furo(furo, viga)
        if dados is None:
            return False
        self._ultimo_furo = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def perguntar_carga_pontual(self, carga, edificio, titulo: str = "Carga pontual"):
        """Gancho para os testes: a janela da carga pontual (D-461); a carga lida ou None."""
        from estructo_ui.janelas.carga_pontual import JanelaCargaPontual
        janela = JanelaCargaPontual(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaCargaPontual.DialogCode.Accepted else None

    def criar_carga_pontual(self, planta, ponto) -> bool:
        """D-461: o clique dá o ponto; a janela pede as componentes. Os últimos valores voltam na próxima carga, com o
        nome seguinte (C1, C2...)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaPontual
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        from estructo.cargas.posicao import onde_cai
        recebe, _i, motivo = onde_cai(e, pav, ponto)        # D-466: recusa antes de abrir a janela
        if not recebe:
            self.statusBar().showMessage(f"Carga pontual: não pode ser lançada {motivo}", 6000)
            return False
        usados = {c.nome for c in pav.cargas_pontuais}
        n = 1
        while f"C{n}" in usados:
            n += 1
        base = getattr(self, "_ultima_pontual", None)
        carga = CargaPontual(f"C{n}", pontos=[(round(ponto[0], 4), round(ponto[1], 4))])
        if base is not None:
            for campo in ("permanente", "variavel", "caso_permanente", "caso_variavel", "descricao"):
                setattr(carga, campo, list(getattr(base, campo)) if isinstance(getattr(base, campo), list)
                        else getattr(base, campo))
        dados = self.perguntar_carga_pontual(carga, e)
        if dados is None:
            return False
        self._ultima_pontual = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_carga_pontual(self, ident: str) -> bool:
        """D-461: dois cliques na carga pontual abrem a janela dela; OK grava pelo `alterar` (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, carga = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_carga_pontual(carga, e, f"Carga pontual {carga.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("nome", "permanente", "variavel", "caso_permanente", "caso_variavel",
                                                 "descricao") if getattr(dados, k) != getattr(carga, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_cobertura(self, carga, edificio, titulo: str = "Carga de cobertura"):
        """Gancho para os testes: a janela da carga de cobertura (D-464); a carga lida ou None."""
        from estructo_ui.janelas.cobertura import JanelaCobertura
        janela = JanelaCobertura(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaCobertura.DialogCode.Accepted else None

    def criar_cobertura(self, planta, a, b) -> bool:
        """D-464: dois cantos opostos dão o retângulo; a janela pede o telhado. A última composição volta na próxima,
        com o nome seguinte (CB1, CB2...)."""
        import math as _m
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaCobertura, retangulo_cobertura
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None or _m.isclose(a[0], b[0], abs_tol=1e-6) or _m.isclose(a[1], b[1], abs_tol=1e-6):
            return False
        usados = {c.nome for c in pav.cargas_cobertura}
        n = 1
        while f"CB{n}" in usados:
            n += 1
        cantos = [(round(x, 4), round(y, 4)) for x, y in (a, b)]
        carga = CargaCobertura(f"CB{n}", pontos=retangulo_cobertura(*cantos))
        base = getattr(self, "_ultima_cobertura", None)
        if base is not None:
            for campo in ("composicao", "permanente", "variavel", "caso_permanente", "caso_variavel", "descricao",
                          "origem"):
                setattr(carga, campo, getattr(base, campo))
        dados = self.perguntar_cobertura(carga, e)
        if dados is None:
            return False
        self._ultima_cobertura = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_cobertura(self, ident: str) -> bool:
        """D-464: dois cliques na cobertura abrem a janela; OK grava pelo `alterar` (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, carga = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_cobertura(carga, e, f"Carga de cobertura {carga.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("nome", "composicao", "permanente", "variavel", "caso_permanente",
                                                 "caso_variavel", "descricao", "origem")
                  if getattr(dados, k) != getattr(carga, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_carga_linear(self, titulo: str, onde: str = "", editando=None):
        """Gancho para os testes: a janela da carga linear (D-467); (natureza, valor, descrição, origem, caso) ou None.
        `editando`: a carga lançada que a janela abre preenchida (23/11/2026)."""
        from estructo_ui.janelas.carga_linear import JanelaCargaLinear
        janela = JanelaCargaLinear(self._edificio_de_trabalho(), self.projeto.perfil_unidades, self, titulo, onde,
                                   editando if editando is not None else getattr(self, "_ultima_linear", None),
                                   editando is not None)
        return janela.carga() if janela.exec() == JanelaCargaLinear.DialogCode.Accepted else None

    def criar_parede_laje(self, planta, pontos) -> bool:
        """D-467: a polilinha clicada vira uma carga linear da laje do primeiro trecho (parede sobre laje, K.4d);
        recusada fora da laje ou sobre abertura e furo (D-466)."""
        import math as _m
        from estructo.cargas.posicao import linha_sobre_vazio, onde_cai
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaLinearLaje
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        pts = [(round(float(x), 4), round(float(y), 4)) for x, y in pontos]
        pts = [q for i, q in enumerate(pts) if i == 0 or _m.dist(q, pts[i - 1]) > 1e-6]
        if pav is None or len(pts) < 2:
            return False
        meio = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
        laje = next((lj for lj in pav.lajes if len(lj.contorno) >= 3 and
                     pg.ponto_no_poligono(meio, [tuple(q) for q in lj.contorno]) == pg.DENTRO), None)
        if laje is None:
            tipo, _i, motivo = onde_cai(e, pav, meio)
            dica = "use «Carga em trecho de viga»" if tipo in ("Viga", "Pilar") else motivo
            self.statusBar().showMessage(f"Parede sobre laje: o primeiro trecho não está dentro de uma laje ({dica})",
                                         6000)
            return False
        motivo = linha_sobre_vazio(pav, pts)
        if motivo:
            self.statusBar().showMessage(f"Parede sobre laje: {motivo}", 6000)
            return False
        dados = self.perguntar_carga_linear(f"Parede sobre a laje {laje.nome}")
        if dados is None:
            return False
        natureza, valor, texto, origem, caso = dados
        self._ultima_linear = CargaLinearLaje(pts, natureza, valor, texto, origem, caso)
        nova = CargaLinearLaje(pts, natureza, valor, texto or "parede", origem, caso)
        return self._executar_dominio(cm.alterar(e, laje.id, cargas_lineares=[*laje.cargas_lineares, nova]))

    def criar_carga_viga(self, planta, a, b) -> bool:
        """D-467: dois cliques sobre a viga marcam o trecho (projetados no eixo); a carga vale só nele."""
        import math as _m
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        figura = self._figura_no_ponto(planta, a, tipos=("Viga",)) if pav is not None else None
        viga = next((v for v in pav.vigas if figura is not None and v.id == figura.elemento_id), None) \
            if pav is not None else None
        if viga is None:
            self.statusBar().showMessage("Carga em trecho de viga: o primeiro clique tem de cair sobre a viga", 6000)
            return False
        pts = [tuple(map(float, q)) for q in viga.pontos]

        def abscissa(p):
            melhor, inicio = None, 0.0
            for u, v in zip(pts, pts[1:]):
                lg = _m.dist(u, v)
                if lg > 0:
                    t = min(max(((p[0] - u[0]) * (v[0] - u[0]) + (p[1] - u[1]) * (v[1] - u[1])) / lg ** 2, 0.0), 1.0)
                    q = (u[0] + t * (v[0] - u[0]), u[1] + t * (v[1] - u[1]))
                    d = _m.dist(p, q)
                    if melhor is None or d < melhor[0]:
                        melhor = (d, inicio + t * lg)
                inicio += lg
            return melhor[1] if melhor else 0.0
        s0, s1 = sorted((round(abscissa(a), 4), round(abscissa(b), 4)))
        if s1 - s0 < 0.01:
            self.statusBar().showMessage("Carga em trecho de viga: o trecho precisa de comprimento", 6000)
            return False
        onde = f"{viga.nome}: trecho de {s0:.2f} a {s1:.2f} m do início do eixo ({s1 - s0:.2f} m)".replace(".", ",")
        dados = self.perguntar_carga_linear(f"Carga na viga {viga.nome}", onde)
        if dados is None:
            return False
        natureza, valor, texto, origem, caso = dados
        self._ultima_linear = CargaAplicada(natureza, valor, texto, origem, caso)
        nova = CargaAplicada(natureza, valor, texto, origem, caso, (s0, s1))
        return self._executar_dominio(cm.alterar(e, viga.id, cargas=[*viga.cargas, nova]))

    def editar_carga_interna(self, ident: str) -> bool:
        """23/11/2026: dois cliques numa carga de dentro da laje ou da viga abrem a janela dela, preenchida; OK grava
        pelo `alterar` do dono (Ctrl+Z desfaz). A posição (pontos, região, trecho) fica; muda-se pelo arrasto."""
        import dataclasses
        from estructo.modelo import cargas_internas as ci
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _pav, dono, lista, _ks, cargas = ci.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        atual = cargas[0]
        nome = ci.nome_da_carga(dono, lista, atual)
        linear = lista == "cargas_lineares" or type(dono).__name__ == "Viga"
        onde = f"{dono.nome}: {len(cargas)} cargas juntas; a janela edita a primeira" if len(cargas) > 1 else ""
        dados = (self.perguntar_carga_linear if linear else self.perguntar_carga_area)(
            nome[:1].upper() + nome[1:], onde, editando=atual)     # a janela abre com os valores da carga
        if dados is None:
            return False
        if linear:
            natureza, valor, texto, origem, caso = dados
        else:
            natureza, valor, texto, caso = dados
            mesma = (natureza, valor) == (atual.natureza, atual.valor)
            origem = atual.origem if mesma else None  # a janela da área não traz a origem: fica se o valor ficou
        nova = dataclasses.replace(atual, natureza=natureza, valor=valor, descricao=texto, origem=origem, caso=caso)
        if nova == atual:
            return True
        try:
            dif = ci.substituir(e, ident, [nova, *cargas[1:]])
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        return self._executar_dominio(dif)

    def perguntar_carga_area(self, titulo: str, onde: str = "", editando=None):
        """Gancho para os testes: a janela da carga por área (D-468); (natureza, valor, descrição, caso) ou None.
        `editando`: a carga lançada que a janela abre preenchida (23/11/2026)."""
        from estructo_ui.janelas.carga_area import JanelaCargaArea
        janela = JanelaCargaArea(self._edificio_de_trabalho(), self.projeto.perfil_unidades, self, titulo, onde,
                                 editando if editando is not None else getattr(self, "_ultima_area", None),
                                 editando is not None)
        return janela.carga() if janela.exec() == JanelaCargaArea.DialogCode.Accepted else None

    def _laje_no_ponto(self, planta, ponto):
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return None, None
        from estructo.geometria import poligonos as pg
        laje = next((lj for lj in pav.lajes if len(lj.contorno) >= 3 and
                     pg.ponto_no_poligono(ponto, [tuple(q) for q in lj.contorno]) == pg.DENTRO), None)
        return pav, laje

    def criar_carga_regiao(self, planta, pontos) -> bool:
        """D-468: o polígono clicado vira uma carga por área só nele, na laje que contém o centroide; recusado fora da
        laje, sobre furo ou sobre abertura (D-466)."""
        import math as _m
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada, _problema_da_regiao
        pts = [(round(float(x), 4), round(float(y), 4)) for x, y in pontos]
        pts = [q for i, q in enumerate(pts) if i == 0 or _m.dist(q, pts[i - 1]) > 1e-6]
        if len(pts) > 3 and _m.dist(pts[0], pts[-1]) <= 1e-6:
            pts.pop()
        if len(pts) < 3 or pg.problemas_poligono(pts) or abs(pg.area_assinada(pts)) <= pg.TOL:
            self.statusBar().showMessage("Carga em região: clique 3 vértices ou mais, sem lados cruzados", 6000)
            return False
        pav, laje = self._laje_no_ponto(planta, pg.centroide(pts))
        motivo = "a região não está dentro de uma laje" if laje is None else _problema_da_regiao(laje, pts)
        if not motivo and any(a.laje_id == laje.id and len(a.contorno) >= 3 and
                              pg.se_sobrepoem(pts, [tuple(q) for q in a.contorno]) for a in pav.aberturas):
            motivo = "a região passa sobre uma abertura"
        if motivo:
            self.statusBar().showMessage(f"Carga em região: {motivo}", 6000)
            return False
        area = abs(pg.area_assinada(pts))
        onde = f"{laje.nome}: região de {area:.2f} m²".replace(".", ",")
        dados = self.perguntar_carga_area(f"Carga em região da laje {laje.nome}", onde)
        if dados is None:
            return False
        natureza, valor, texto, caso = dados
        self._ultima_area = CargaAplicada(natureza, valor, texto, None, caso)
        nova = CargaAplicada(natureza, valor, texto, None, caso, regiao=pts)
        return self._executar_dominio(cm.alterar(planta.edificio, laje.id, cargas=[*laje.cargas, nova]))

    def criar_adicional_laje(self, planta, ponto) -> bool:
        """D-468: clique dentro da laje; a carga por área vale na laje inteira (como na janela de cargas da laje)."""
        from estructo.cargas.posicao import onde_cai
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada
        pav, laje = self._laje_no_ponto(planta, tuple(map(float, ponto)))
        if laje is None:
            motivo = onde_cai(planta.edificio, pav, ponto)[2] if pav is not None else "sem planta"
            self.statusBar().showMessage(f"Adicional em laje: o clique não caiu numa laje ({motivo})", 6000)
            return False
        dados = self.perguntar_carga_area(f"Adicional na laje {laje.nome}", f"{laje.nome}: a laje inteira")
        if dados is None:
            return False
        natureza, valor, texto, caso = dados
        self._ultima_area = CargaAplicada(natureza, valor, texto, None, caso)
        nova = CargaAplicada(natureza, valor, texto, None, caso)
        return self._executar_dominio(cm.alterar(planta.edificio, laje.id, cargas=[*laje.cargas, nova]))

    def perguntar_reservatorio(self, carga, edificio, titulo: str = "Reservatório"):
        """Gancho para os testes: a janela do reservatório (D-470); o reservatório lido ou None."""
        from estructo_ui.janelas.reservatorio import JanelaReservatorio
        janela = JanelaReservatorio(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaReservatorio.DialogCode.Accepted else None

    def _reservatorio_novo(self, pav):
        """O reservatório que a janela abre: o último modelo usado (ou 1.000 L), com o próximo nome RSn."""
        import copy as _copy
        from estructo.cargas.reservatorios import POR_CODIGO
        from estructo.modelo.elementos import CargaReservatorio
        n = 1 + len(pav.cargas_reservatorio)
        while any(x.nome == f"RS{n}" for x in pav.cargas_reservatorio):
            n += 1
        base = getattr(self, "_ultimo_reservatorio", None)
        if base is not None:
            novo = _copy.deepcopy(base)
            novo.id = CargaReservatorio().id
        else:
            r = POR_CODIGO["FTL1000"]
            novo = CargaReservatorio(modelo=r.codigo, capacidade=r.capacidade, diametro=r.diametro_base,
                                     altura=r.altura)
        novo.nome, novo.pontos, novo.revisao = f"RS{n}", [], 0
        return novo

    def _escolher_reservatorio(self, planta) -> bool:
        """Pedido de 23/11/2026 10h33: primeiro a carga (a janela), depois ela fica presa ao cursor, tracejada, até o
        clique sobre a laje; não precisa clicar na laje antes."""
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None:
            return False
        novo = self._reservatorio_novo(pav)
        dados = self.perguntar_reservatorio(novo, e, f"Reservatório {novo.nome}")
        if dados is None:
            return False
        self._ultimo_reservatorio = dados
        self._reservatorio_escolhido = dados
        planta.diametro_reservatorio = float(dados.diametro or 0.0)
        return True

    def _erro_reservatorio(self, texto: str) -> None:
        self.statusBar().showMessage(texto, 8000)
        self._estado("erro", texto)

    def criar_reservatorio(self, planta, ponto) -> bool:
        """D-470: o clique é o centro. Desde 23/11/2026 (Eng. Rodrigo) a caixa d'água inteira tem de estar contida numa
        laje, fora de furo e abertura; senão, a mensagem de erro e o comando continua. Com a carga já escolhida
        (`_escolher_reservatorio`), o clique só posiciona; sem ela, a janela vem com o último modelo usado."""
        import copy as _copy
        from estructo.cargas.posicao import reservatorio_na_laje
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        q = (round(float(ponto[0]), 4), round(float(ponto[1]), 4))
        escolhido = getattr(self, "_reservatorio_escolhido", None)
        if escolhido is not None:
            from estructo.modelo.elementos import CargaReservatorio
            dados = _copy.deepcopy(escolhido)
            dados.id = CargaReservatorio().id
            dados.nome = self._reservatorio_novo(pav).nome
            dados.pontos = [q]
        else:
            novo = self._reservatorio_novo(pav)
            novo.pontos = [q]
            dados = self.perguntar_reservatorio(novo, e, f"Reservatório {novo.nome}")
            if dados is None:
                return False
            self._ultimo_reservatorio = dados
        _laje, motivo = reservatorio_na_laje(pav, q, float(dados.diametro or 0.0))
        if motivo:
            self._erro_reservatorio(f"Reservatório {dados.nome}: {motivo}")
            return False
        self._reservatorio_escolhido = None
        planta.diametro_reservatorio = 0.0
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_reservatorio(self, ident: str) -> bool:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, atual = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_reservatorio(atual, e, f"Reservatório {atual.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("modelo", "capacidade", "diametro", "altura", "natureza", "caso_id",
                                                 "descricao") if getattr(dados, k) != getattr(atual, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_impacto(self, impacto, nome_pilar: str = ""):
        """Gancho para os testes: a janela do impacto em pilar (D-465); o impacto lido ou None."""
        from estructo_ui.janelas.impacto import JanelaImpacto
        janela = JanelaImpacto(impacto, nome_pilar, self.projeto.perfil_unidades, self)
        return janela.impacto() if janela.exec() == JanelaImpacto.DialogCode.Accepted else None

    def criar_impacto(self, planta, ponto) -> bool:
        """D-465: o clique escolhe o pilar da planta; se ele já tem impacto nesta planta, a janela edita o que existe."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import ImpactoPilar
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        figura = self._figura_no_ponto(planta, ponto, tipos=("Pilar",)) if pav is not None else None
        if figura is None:
            self.statusBar().showMessage("Impacto em pilar: clique dentro de um pilar", 5000)
            return False
        pilar = next((p for p in e.pilares if p.id == figura.elemento_id), None)
        existente = next((i for i in pav.impactos_pilar if i.pilar_id == figura.elemento_id), None)
        if existente is not None:
            return self.editar_impacto(existente.id)
        base = getattr(self, "_ultimo_impacto", None)
        novo = ImpactoPilar(figura.elemento_id, nome=f"IMP {pilar.nome}" if pilar else "IMP")
        if base is not None:
            novo.protecao, novo.distancia, novo.angulo = base.protecao, base.distancia, base.angulo
        dados = self.perguntar_impacto(novo, pilar.nome if pilar else "")
        if dados is None:
            return False
        self._ultimo_impacto = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_impacto(self, ident: str) -> bool:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, atual = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        pilar = next((p for p in e.pilares if p.id == atual.pilar_id), None)
        dados = self.perguntar_impacto(atual, pilar.nome if pilar else "")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("protecao", "distancia", "angulo", "descricao")
                  if getattr(dados, k) != getattr(atual, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    @staticmethod
    def _figura_no_ponto(planta, ponto, tipos=("Pilar", "Viga"), fora=()):
        """Figura do pavimento ativo (pilar ou viga) que contém o ponto; a menor, se houver mais de uma."""
        from estructo.geometria import poligonos as pg
        achadas = []
        for f in planta.figuras:
            if f.tipo not in tipos or f.camada != "ativo" or f.elemento_id in fora or not f.contornos:
                continue
            if any(len(c) >= 3 and pg.ponto_no_poligono(ponto, c) != pg.FORA for c in f.contornos):
                achadas.append((sum(abs(pg.area_assinada(c)) for c in f.contornos if len(c) >= 3), f))
        return min(achadas, key=lambda x: x[0])[1] if achadas else None

    def ajustar_face_nos_pontos(self, planta, ponto_viga, ponto_alvo) -> bool:
        """J.15k: o primeiro clique escolhe a viga e a face dela (a mais perto do clique); o segundo, o pilar ou a viga
        de referência e a face dele mais perto do clique. A viga anda até as faces ficarem alinhadas (Ctrl+Z volta)."""
        from estructo.modelo import comandos as cm
        from estructo.planta import aresta_mais_proxima
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        # a mesma regra do brilho da parte (J.15l3): a viga mais perto, até meia largura + 10 cm do eixo
        achado = self._viga_perto(pav, ponto_viga) if pav is not None else None
        if achado is None:
            self.statusBar().showMessage("Ajustar face: o primeiro clique precisa ser numa viga", 5000)
            return False
        viga_id = achado[0].id
        alvo = self._figura_no_ponto(planta, ponto_alvo, fora=(viga_id,))
        if alvo is None:
            self.statusBar().showMessage("Ajustar face: o segundo clique precisa ser num pilar ou noutra viga", 5000)
            return False
        aresta = aresta_mais_proxima(alvo.contornos, ponto_alvo)
        try:
            dif = cm.ajustar_face(e, viga_id, ponto_viga, aresta)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"Ajustar face: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    @staticmethod
    def _viga_perto(pav, ponto, fora=()):
        """(viga, posição no eixo) da viga mais perto do clique, até meia largura + 10 cm do eixo (como o furo)."""
        import math
        from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
        perto = []
        for v in pav.vigas:
            if len(v.pontos) < 2 or v.id in fora:
                continue
            s = posicao_na_viga(v, ponto)
            lugar = ponto_na_viga(v, s)
            if lugar is not None:
                perto.append((math.dist(lugar[0], ponto) - (v.b / 2 + abs(v.excentricidade)), v, s))
        perto = [x for x in perto if x[0] <= 0.10]
        if not perto:
            return None
        _d, viga, posicao = min(perto, key=lambda x: x[0])
        return viga, posicao

    def viga_x_viga_nos_pontos(self, planta, ponto1, ponto2) -> bool:
        """J.15o: Vigas › Viga × viga. O primeiro clique escolhe a viga 1 e a ponta mais perto; o segundo, a viga 2 e
        o trecho dela. A distância máxima vem do critério de fôrmas do edifício (50 cm por padrão)."""
        from estructo import criterios as cr
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        a = self._viga_perto(pav, ponto1)
        b = self._viga_perto(pav, ponto2, fora=(a[0].id,) if a else ())
        if a is None or b is None:
            self.statusBar().showMessage("Viga × viga: clique perto da ponta de uma viga e depois sobre a outra", 5000)
            return False
        dmax = cr.valor_efetivo("formas_viga_viga_distancia_maxima", self.projeto.criterios, e.norma,
                                edificio=e.id).valor
        try:
            dif = cm.viga_x_viga(e, a[0].id, ponto1, b[0].id, ponto2, dmax)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"Viga × viga: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    def dividir_viga_no_ponto(self, planta, ponto) -> bool:
        """J.15i: o clique escolhe a viga mais perto (como o furo) e o ponto do corte ao longo dela; o trecho depois do
        corte vira uma viga nova com o próximo título livre. Um Ctrl+Z junta de novo."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        achado = self._viga_perto(pav, ponto)
        if achado is None:
            self.statusBar().showMessage("Dividir viga: clique sobre uma viga", 5000)
            return False
        viga, posicao = achado
        usados = [v.nome for v in pav.vigas]
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo, "Viga"), usados)
        try:
            return self._executar_dominio(cm.dividir_viga(e, viga.id, posicao, nome))
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False

    def perguntar_revisao(self) -> str | None:
        """Número ou letra da revisão no meio da nuvem (pode ficar vazio); cancelado: None (gancho dos testes)."""
        texto, ok = QInputDialog.getText(self, "Nuvem de revisão", "Revisão (pode ficar vazio):",
                                         text=getattr(self, "_ultima_revisao", ""))
        if not ok:
            return None
        self._ultima_revisao = texto.strip()
        return self._ultima_revisao

    def perguntar_chamada(self, tipo: str) -> tuple[str, str, str] | None:
        """Texto (várias linhas), ponta da chamada e, na tag, a forma (gancho dos testes); cancelado: None."""
        from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QPlainTextEdit
        from estructo.modelo import elementos as el
        anterior = dict(getattr(self, "_ultima_chamada", {}))
        estilo = self.estilos_anotacao().atual(tipo)       # pedido de 11/11/2026 09h20: a ponta e a forma do estilo
        anterior.update(terminacao=estilo.terminacao, forma_tag=estilo.forma_tag)
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Tag" if tipo == "Tag" else "Texto com chamada")
        forma = QFormLayout(dialogo)
        texto = QPlainTextEdit(anterior.get(f"texto_{tipo}", ""))
        texto.setFixedHeight(90 if tipo == "Chamada" else 50)
        ponta = QComboBox()
        ponta.addItems(el.TERMINACOES_CHAMADA)
        ponta.setCurrentText(anterior.get("terminacao", el.TERMINACOES_CHAMADA[0]))
        forma.addRow("Texto:", texto)
        forma.addRow("Ponta da chamada:", ponta)
        figura = QComboBox()
        figura.addItems(el.FORMAS_TAG)
        figura.setCurrentText(anterior.get("forma_tag", el.FORMAS_TAG[0]))
        if tipo == "Tag":
            forma.addRow("Forma da tag:", figura)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        forma.addRow(botoes)
        if dialogo.exec() != QDialog.DialogCode.Accepted or not texto.toPlainText().strip():
            return None
        self._ultima_chamada = {f"texto_{tipo}": texto.toPlainText(), "terminacao": ponta.currentText(),
                                "forma_tag": figura.currentText()}
        return texto.toPlainText(), ponta.currentText(), figura.currentText()

    def perguntar_inclinacao(self) -> tuple[str, float] | None:
        """Texto de cima e inclinação (%) do símbolo de inclinação (gancho para os testes)."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Inclinação")
        forma = QFormLayout(dialogo)
        texto = QLineEdit(self._ultima_inclinacao[0])
        valor = QDoubleSpinBox()
        valor.setRange(-1000.0, 1000.0)
        valor.setDecimals(2)
        valor.setSuffix(" %")
        valor.setValue(self._ultima_inclinacao[1])
        forma.addRow("Texto de cima:", texto)
        forma.addRow("Inclinação (embaixo):", valor)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        forma.addRow(botoes)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return None
        self._ultima_inclinacao = (texto.text(), valor.value())
        return self._ultima_inclinacao

    _ultima_hachura: dict = {}

    def _hachuras_do_usuario(self, edificio=None):
        """As hachuras do usuário: as do edifício (template) ou, sem elas, o padrão do usuário ou as de fábrica."""
        from estructo.desenho import biblioteca_hachuras as bh
        from estructo_ui import preferencias as pref
        if edificio is None:
            planta = self._planta_de_trabalho()
            edificio = planta.edificio if planta is not None else None
        return (bh.do_edificio(edificio) if edificio is not None else None) or pref.ler_hachuras(self.configuracoes)

    def perguntar_hachura(self):
        """Os campos da hachura (padrão, escala, ângulo, cores, transparências, fundo e borda) pela janela, com as
        predefinidas do usuário (pedidos de 22/11/2026 21h01 a 21h05); gancho dos testes, que pode devolver a tupla
        (padrão, cor, opacidade, ...); cancelada: None. Repete a última."""
        from estructo_ui import preferencias as pref
        from estructo_ui.janelas.hachura import JanelaHachura
        from estructo.desenho import biblioteca_hachuras as bh
        planta = self._planta_de_trabalho()
        ed = planta.edificio if planta is not None else None
        lista = self._hachuras_do_usuario(ed)
        janela = JanelaHachura(self._ultima_hachura, lista, self)
        aceita = janela.exec()
        # 21h07: a lista do usuário fica no edifício (vai no template); gravar e apagar valem mesmo no Cancelar
        if ed is not None and janela.biblioteca != lista:
            ed.hachuras = bh.para_edificio(janela.biblioteca)
            if self.projeto is not None:
                self.projeto.registrar_alteracao()
        if janela.gravar_como_padrao:
            pref.gravar_hachuras(self.configuracoes, janela.biblioteca)
        if not aceita:
            return None
        self._ultima_hachura = janela.campos()
        return self._ultima_hachura

    _ultima_inclinacao = ("", 1.0)

    def iniciar_anotacao(self, anotacao: str) -> bool:
        """J.3h: Texto, Nível (planta ou vista), Inclinação e Nota gravados na planta (decisão de 09/11/2026 22h39)."""
        if anotacao in vol_ui.COMANDOS:                          # N.2b: a volumetria também se cria no 3D
            return self._iniciar_volumetria(anotacao)
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar", 4000)
            return False
        if anotacao in ("hachura", "hachura_retangulo") and not planta.modo_plotagem:
            # pedido de 11/11/2026 19h27: só no modo fôrmas; 22/11/2026 20h48 («não estava funcionando»): em vez de
            # recusar com um aviso no rodapé, o comando entra no modo fôrmas e segue
            self.registro.executar("ver.plotagem")
            if not planta.modo_plotagem:
                self.statusBar().showMessage("Hachura: só no modo fôrmas (Ctrl+P)", 5000)
                return False
        if anotacao == "reservatorio" and not self._escolher_reservatorio(planta):
            return False
        planta.iniciar_anotacao(anotacao)
        self._ultimo_comando = {"nivel_laje": "lajes.nivel", "furo_viga": "vigas.furos", "dividir_viga": "vigas.dividir",
                                "carga_pontual": "modelagem.carga_pontual", "cobertura": "cargas.plano_cobertura",
                                "impacto_pilar": "cargas.impacto", "parede_laje": "cargas.parede_laje",
                                "carga_viga": "cargas.linear_viga", "carga_regiao": "cargas.area_regiao",
                                "adicional_laje": "cargas.adicional_laje", "reservatorio": "cargas.reservatorio",
                 "ajustar_face": "vigas.ajustar_face", "viga_viga": "vigas.viga_viga", **vol_ui.COMANDOS}.get(anotacao,
                                                                                         f"desenho.{anotacao}")
        nome, dica = ANOTACOES_DESENHO[anotacao]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _iniciar_volumetria(self, comando: str) -> bool:
        """N.2/N.2b: o sólido se cria na planta ou no 3D; o que concluir primeiro encerra o comando nos dois."""
        if not vol_ui.preparar(self, comando):                   # N.4c2: o paramétrico escolhe na biblioteca antes
            return False
        planta = self._planta_de_trabalho()
        vistas = [v for v in self._vistas_3d() if v.cena.edificio is not None]
        if planta is None and not vistas:
            self.statusBar().showMessage("Abra o modelador ou a vista 3D para criar o sólido", 4000)
            return False
        if planta is not None:
            planta.iniciar_anotacao(comando)
        ativa = (lambda p=planta, c=comando: p.comando == c) if planta is not None else None
        vol_ui.iniciar_no_3d(vistas, comando, ativa, self._volumetria_do_3d)
        self._ultimo_comando = vol_ui.COMANDOS[comando]
        nome, dica = ANOTACOES_DESENHO[comando]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _volumetria_do_3d(self, vista, tipo: str, pontos) -> bool:
        """N.2b: cliques no 3D pediram o sólido: cria pelo comando de domínio e volta ao Selecionar."""
        from estructo.modelo import volumetria as vol
        try:
            dif = vol.criar_pelo_3d(vista.cena.edificio, tipo, pontos)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            dif = None
        feito = dif is not None and self._executar_dominio(dif)
        for v in self._vistas_3d():
            v.encerrar_volumetria()
        planta = self._planta_de_trabalho()
        if planta is not None and planta.comando in vol_ui.COMANDOS:
            planta.ativar_selecionar()
        return feito

    def abrir_malha_eixos(self, origem) -> dict | None:
        """Gancho para os testes: a janela da malha; cancelada: None."""
        from estructo_ui.janelas.malha_eixos import JanelaMalhaEixos
        janela = JanelaMalhaEixos(origem, self)
        return janela.pedido() if janela.exec() == JanelaMalhaEixos.DialogCode.Accepted else None

    @staticmethod
    def _centros_dos_pilares(planta, edificio, todo_edificio: bool = False) -> list:
        """Pedido de 21/11/2026: centros (centroide da seção) dos pilares da planta de trabalho, para os eixos pelos
        pilares; `todo_edificio` (ou sem planta): todos os lances de todos os pilares."""
        from estructo.geometria import poligonos as pg
        from estructo.geometria.solidos import contorno_do_pilar
        pav_id = getattr(planta, "pavimento_ativo", None) if planta is not None and not todo_edificio else None
        centros = []
        for p in edificio.pilares:
            lances = [p.lance(pav_id)] if pav_id else list(p.lances)
            for lance in lances:
                if lance is None:
                    continue
                try:
                    q = pg.centroide(list(contorno_do_pilar(p, lance)))
                except (ValueError, ZeroDivisionError):
                    q = (p.x, p.y)
                if all(abs(q[0] - c[0]) > 1e-6 or abs(q[1] - c[1]) > 1e-6 for c in centros):
                    centros.append(q)
        return centros

    def perguntar_eixos_pelos_pilares(self, n_pilares: int) -> dict | None:
        """Gancho para os testes: a configuração prévia dos eixos pelos pilares; cancelada: None."""
        from estructo_ui.janelas.eixos_pilares import JanelaEixosPelosPilares
        janela = JanelaEixosPelosPilares(n_pilares, self)
        return janela.pedido() if janela.exec() == JanelaEixosPelosPilares.DialogCode.Accepted else None

    def eixos_pelos_pilares(self) -> bool:
        """Pedido do Eng. Rodrigo (21/11/2026): malha de eixos sobre os pilares existentes, com configuração prévia
        (distância máxima para criar um eixo novo, rótulos, ângulo) e cotagem entre eixos e acumulada na planta de
        trabalho. Um Ctrl+Z desfaz tudo (eixos e cotas numa diferença só)."""
        from estructo.desenho import cotas_eixos as ce
        from estructo.desenho.cotas import PREFIXO_COTA
        from estructo.geometria import malha_eixos as me
        from estructo.modelo import DesenhoPlanta, Eixo
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import _novo_id as el_novo_id
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        if e is None:
            self.statusBar().showMessage("Abra o modelador para criar os eixos pelos pilares", 4000)
            return False
        pedido = self.perguntar_eixos_pelos_pilares(len(self._centros_dos_pilares(planta, e)))
        if pedido is None:
            return False
        centros = self._centros_dos_pilares(planta, e)
        if not centros:
            self.statusBar().showMessage("Nenhum pilar para gerar os eixos", 4000)
            return False
        origem, ex, ey = me.malha_pelos_pontos(centros, pedido["distancia_maxima"], pedido["angulo"])
        n_x = len(ex) + 1
        grupo_x, grupo_y = el_novo_id(), el_novo_id()
        outras = [] if pedido.get("todas_plantas", True) else \
            sorted(p.id for p in e.pavimentos if p.id != planta.pavimento_ativo)
        eixos = [Eixo(nome, pontos=[a, b], grupo=grupo_x if k < n_x else grupo_y, ocultos=list(outras),
                      orientacao="" if pedido["angulo"] else ("Vertical" if k < n_x else "Horizontal"))
                 for k, (nome, a, b) in enumerate(me.malha(origem, ex, ey, pedido["angulo"], pedido["extensao"],
                                                           pedido["primeiro_x"], pedido["primeiro_y"]))]
        repetidos = sorted({x.nome for x in eixos} & {x.nome for x in e.eixos})
        if repetidos:
            self.statusBar().showMessage(f"Já existem eixos com os nomes {', '.join(repetidos)}: escolha outros "
                                         "rótulos iniciais", 8000)
            return False
        criados = [cm.Entrada(x.id, "Eixo", "", len(e.eixos) + k, x) for k, x in enumerate(eixos)]
        plantas = [p for p in e.pavimentos if p.id == planta.pavimento_ativo or not outras]
        for pav in (plantas if (pedido["cadeia"] or pedido["acumulada"]) else []):
            usados = {d.nome for d in pav.desenhos}
            base = len(pav.desenhos)
            n, cadeias = 1, {}
            for c in ce.cotas_dos_eixos(eixos, cadeia=pedido["cadeia"], acumulada=pedido["acumulada"],
                                        metros_por_mm=planta._mm_vista(1.0)):
                while f"{PREFIXO_COTA}{n}" in usados:
                    n += 1
                usados.add(f"{PREFIXO_COTA}{n}")
                extra = {"modo_cota": "acumulada"} if c.acumulada else \
                    {"cadeia": cadeias.setdefault(c.orientacao, el_novo_id())}
                d = DesenhoPlanta("Cota linear", f"{PREFIXO_COTA}{n}", pontos=list(c.pontos), estilo="planta",
                                  orientacao=c.orientacao, ancoras=list(c.ancoras), **extra)
                criados.append(cm.Entrada(d.id, "DesenhoPlanta", pav.id, base, d))
                base += 1
        return self._executar_dominio(cm.Diferenca(f"Eixos pelos pilares ({len(eixos)} eixos)", e.id,
                                                   criados=tuple(criados)))

    def malha_de_eixos(self) -> bool:
        """J.3i: eixos de locação do edifício em malha (espaçamentos em X e Y); um Ctrl+Z desfaz a malha toda.
        Nome que já existe no edifício recusa a malha (o Eng. Rodrigo escolhe o primeiro nome)."""
        from estructo.geometria import malha_eixos as me
        from estructo.modelo import Eixo
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import _novo_id as el_novo_id
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Abra um edifício para criar a malha de eixos", 4000)
            return False
        pedido = self.abrir_malha_eixos((0.0, 0.0))
        if pedido is None:
            return False
        # pedido de 11/11/2026 18h25: cada direção da malha é um grupo (mover um eixo move os do mesmo alinhamento)
        n_x = len(pedido.get("espacos_x") or ()) + 1
        grupo_x, grupo_y = el_novo_id(), el_novo_id()
        eixos = [Eixo(nome, pontos=[a, b], grupo=grupo_x if k < n_x else grupo_y)
                 for k, (nome, a, b) in enumerate(me.malha(**pedido))]
        repetidos = sorted({x.nome for x in eixos} & {x.nome for x in e.eixos})
        if repetidos:
            self.statusBar().showMessage(f"Já existem eixos com os nomes {', '.join(repetidos)}: escolha outros "
                                         "nomes iniciais", 8000)
            return False
        criados = tuple(cm.Entrada(x.id, "Eixo", "", len(e.eixos) + k, x) for k, x in enumerate(eixos))
        return self._executar_dominio(cm.Diferenca(f"Malha de {len(eixos)} eixos", e.id, criados=criados))

    def _criar_desenho(self, planta, tipo: str, estilo: str, pontos) -> bool:
        from estructo.modelo import DesenhoPlanta
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        from estructo_ui import comandos_modelador as cmod
        if tipo in cmod.TIPOS_PEDIDOS:                           # Ver e modelador (thread «Interface e funções»)
            return self.comandos_modelador.pedido(planta, tipo, estilo, pontos)
        if tipo == "Detalhe":                                    # J.20: o detalhe típico escolhido na janela
            return self._inserir_detalhe(planta, tuple(pontos[0]))
        if tipo == "NivelLaje" and e is not None:                # marca de nível da laje (10/11/2026)
            return self.adicionar_marca_nivel(planta, tuple(pontos[0]))
        if tipo == "FuroViga" and e is not None:                 # J.3b
            return self.criar_furo_viga(planta, tuple(pontos[0]))
        if tipo == "CargaPontual" and e is not None:             # D-461
            return self.criar_carga_pontual(planta, tuple(pontos[0]))
        if tipo == "ParedeLaje" and e is not None:               # D-467
            return self.criar_parede_laje(planta, [tuple(q) for q in pontos])
        if tipo == "CargaViga" and e is not None:                # D-467
            return self.criar_carga_viga(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "CargaRegiao" and e is not None:              # D-468
            return self.criar_carga_regiao(planta, [tuple(q) for q in pontos])
        if tipo == "AdicionalLaje" and e is not None:            # D-468
            return self.criar_adicional_laje(planta, tuple(pontos[0]))
        if tipo == "CargaReservatorio" and e is not None:        # D-470
            return self.criar_reservatorio(planta, tuple(pontos[0]))
        if tipo == "ImpactoPilar" and e is not None:             # D-465
            return self.criar_impacto(planta, tuple(pontos[0]))
        if tipo == "CargaCobertura" and e is not None:           # D-464
            return self.criar_cobertura(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "Volumetria" and e is not None:               # N.2: sólido de volumetria pelo comando de domínio
            try:
                dif = vol_ui.criar_pela_planta(e, pav_id, estilo, pontos)
            except ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
            return dif is not None and self._executar_dominio(dif)
        if tipo == "DividirViga" and e is not None:              # J.15i
            return self.dividir_viga_no_ponto(planta, tuple(pontos[0]))
        if tipo == "VigaViga" and e is not None:                 # J.15o
            return self.viga_x_viga_nos_pontos(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "AjustarFace" and e is not None:              # J.15k
            return self.ajustar_face_nos_pontos(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "Eixo" and e is not None:                     # J.3i: um eixo por dois pontos
            from estructo.geometria.malha_eixos import proximo_nome
            from estructo.modelo import Eixo
            usados = {x.nome for x in e.eixos}
            nome = proximo_nome(e.eixos[-1].nome) if e.eixos else "1"
            while nome in usados:
                nome = proximo_nome(nome)
            (x0, y0), (x1, y1) = (tuple(q) for q in pontos[:2])
            if estilo == "Horizontal":                    # pedido de 11/11/2026 09h04
                y1 = y0
            elif estilo == "Vertical":
                x1 = x0
            orientacao = estilo if estilo in ("Horizontal", "Vertical", "Inclinado") else ""
            return self._executar_dominio(cm.criar(e, Eixo(nome, pontos=[(x0, y0), (x1, y1)],
                                                           orientacao=orientacao)))
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        campos = {}
        if tipo in ("Texto", "Nota"):
            texto = self.perguntar_texto(tipo)
            if texto is None:
                return False
            campos["texto"] = texto
        elif tipo == "Inclinação":
            resposta = self.perguntar_inclinacao()
            if resposta is None:
                return False
            campos["texto"], campos["inclinacao"] = resposta
        elif tipo == "Título":                                   # pedido de 10/11/2026 04h59
            texto = self.perguntar_texto("Título da planta", f"PLANTA DE FÔRMAS DO PAVIMENTO {pav.nome.upper()}")
            if texto is None:
                return False
            campos["texto"] = texto                             # a altura (8 mm no Padrão) vem do estilo
        elif tipo == "Hachura":                                  # pedido de 11/11/2026 19h27
            resposta = self.perguntar_hachura()
            if resposta is None:
                return False
            if not isinstance(resposta, dict):
                resposta = dict(zip(("padrao_hachura", "cor", "opacidade", "escala_hachura", "angulo_hachura",
                                     "fundo_hachura", "opacidade_fundo"), resposta))
            campos.update({"opacidade": 1.0, **resposta})    # sem transparência dada: opaca (a 0,45 é da nota)
            estilo = "planta"
        elif tipo == "Nuvem":                                    # pedido de 05h00: o número da revisão no meio
            texto = self.perguntar_revisao()
            if texto is None:
                return False
            campos.update(texto=texto, altura_texto=ALTURA_REVISAO_MM)
        elif tipo in ("Chamada", "Tag"):                         # pedidos de 05h00 e 05h01
            resposta = self.perguntar_chamada(tipo)
            if resposta is None:
                return False
            campos["texto"], campos["terminacao"], forma = resposta
            if tipo == "Tag":
                campos["forma_tag"] = forma
        elif tipo.startswith("Cota "):                         # 11/11/2026: estilo = orientação da linear
            from estructo.desenho import cotas as ct
            pontos = [tuple(q) for q in pontos]
            if tipo == "Cota linear" and not estilo:
                estilo = ct.orientacao_linear(*pontos)
            if planta.geometria_da_cota(tipo, pontos, estilo) is None:
                self.statusBar().showMessage(f"{tipo}: os pontos não definem a medida", 4000)
                return False
            ancoras = []
            if self.cota_parametrica:                         # amarra os pontos medidos aos vértices
                mapa = planta.mapa_de_ancoras()
                ancoras = [ct.ancora_no_ponto(mapa, q) for q in pontos[:ct.MEDIDOS_COTA[tipo]]]
                if not any(ancoras):
                    ancoras = []
            campos.update(orientacao=estilo if tipo == "Cota linear" else "", ancoras=ancoras)
            if planta.comando == "cota_continua":             # J.15g1: os elos levam o mesmo identificador
                if not planta.cadeia_cota_id:
                    import uuid
                    planta.cadeia_cota_id = uuid.uuid4().hex
                campos["cadeia"] = planta.cadeia_cota_id
            estilo = "planta"
        from estructo.desenho import estilos_anotacao as ea
        if tipo in ea.TIPOS:                                    # pedido de 11/11/2026 09h20: o estilo em uso
            campos = {**ea.campos_para_desenho(self.estilos_anotacao(e), tipo), **campos}
        prefixo = PREFIXO_DESENHO[tipo]
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"{prefixo}{n}" in usados:
            n += 1
        desenho = DesenhoPlanta(tipo, f"{prefixo}{n}", pontos=[tuple(q) for q in pontos], estilo=estilo, **campos)
        return self._executar_dominio(cm.criar(e, desenho, pav_id))

    # --- J.20 detalhes típicos (pedido de 11/11/2026 20h22) ------------------------------------------------------
    _detalhe_a_inserir = None

    def caminho_detalhes_tipicos(self) -> Path:
        """A biblioteca do escritório fica na pasta das bibliotecas (Configurações); sem pasta, na de recuperação do
        usuário, que sempre existe."""
        from estructo.desenho import detalhes_tipicos as dt
        pasta = self.preferencias.pasta_bibliotecas or self.preferencias.pasta_recuperacao_efetiva()
        return Path(pasta) / ("detalhes-tipicos" + dt.EXTENSAO)

    def perguntar_detalhe_tipico(self, planta=None):
        """Abre a janela da biblioteca (gancho dos testes); devolve o detalhe escolhido para inserir, ou None."""
        from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
        janela = JanelaDetalhesTipicos(self.caminho_detalhes_tipicos(),
                                       (lambda n, c, k, p=planta: self.detalhe_da_selecao(p, n, c, k))
                                       if planta is not None else None,
                                       pode_inserir=planta is not None and planta.modo_plotagem, parent=self,
                                       redefinir=self.redefinir_detalhes_inseridos)
        janela.exec()
        return janela.escolhido

    def perguntar_redefinicao(self, detalhe, inseridos) -> list[str] | None:
        """Gancho dos testes (P.2c): os IDs que o usuário marcou, ou None se deixou como estão."""
        from estructo_ui.janelas.redefinir_detalhes import JanelaRedefinirDetalhes
        janela = JanelaRedefinirDetalhes(detalhe, inseridos, self)
        return janela.escolhidos() if janela.exec() else None

    def redefinir_detalhes_inseridos(self, detalhe) -> str | None:
        """P.2c: depois de salvar um detalhe no editor, oferece levar o conteúdo novo aos já inseridos no projeto
        (opcional, com a lista do que muda). Cada edifício é um comando de domínio com desfazer."""
        from estructo.modelo import comandos as cm
        if self.projeto is None:
            return None
        por_edificio = [(e, cm.detalhes_inseridos(e, detalhe.id)) for e in self.projeto.edificios]
        por_edificio = [(e, ins) for e, ins in por_edificio if ins]
        if not any(cm.diferenca_do_inserido(d, detalhe) for _e, ins in por_edificio for _p, d in ins):
            return None
        nomes = {p.id: f"{e.nome} › {p.nome}" for e, _ins in por_edificio for p in e.pavimentos}
        lista = [(nomes.get(pav, pav), d) for _e, ins in por_edificio for pav, d in ins]
        ids = self.perguntar_redefinicao(detalhe, lista)
        if not ids:
            return "Os inseridos ficaram como estavam"
        feitos = 0
        for e, ins in por_edificio:
            meus = [d.id for _p, d in ins if d.id in ids]
            if not meus:
                continue
            try:
                dif = cm.redefinir_detalhes(e, detalhe, meus)
            except cm.ComandoRecusado:
                continue
            if self._executar_dominio(dif):
                feitos += len(dif.alterados)
        return f"{feitos} inserido(s) redefinido(s)"

    def _fundacao_selecionada(self, lista: str):
        """P.6i3c: (edifício, pavimento, elemento) da única sapata ou viga alavanca (`lista`) selecionada na planta."""
        ids = set(self._ids_do_modelo())
        e = self._edificio_de_trabalho()
        achados = [(pav, x) for pav in (e.pavimentos if e else []) for x in getattr(pav, lista, []) if x.id in ids]
        return (e, *achados[0]) if len(achados) == 1 else (e, None, None)

    def abrir_sapata(self) -> bool:
        """Armaduras › Sapata (P.6a3b): a aplicação de sapata no editor gráfico, numa janela própria. P.6i3c: com uma
        sapata lançada selecionada na planta, a forma e os pilares vêm dela (`aplicacoes.do_modelo.dados_da_sapata`);
        o arranjo é o de partida da janela, salvo a malha inferior do último cálculo da mesma sapata (P.6i3d5c)."""
        from estructo.aplicacoes import do_modelo as dm
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.janelas.sapata import JanelaSapata, dados_iniciais
        doc = None
        e, pav, sapata = self._fundacao_selecionada("sapatas")
        gravado = self._detalhe_gravado(e, "sapata", sapata) if sapata is not None else None
        if gravado is not None:                          # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravado)
            return True
        armadura = self.armadura_calculada_da_sapata(sapata) if sapata is not None else None
        if sapata is not None:
            try:
                doc = sd.novo(dm.dados_da_sapata(e, pav.id, sapata, dados_iniciais(), armadura=armadura))
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
                return False
        janela = JanelaSapata(doc, parent=self,
                              gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_sapata = janela
        if sapata is not None and armadura:              # P.6i3d5c: malha inferior do último cálculo
            r = self._calculos_sapata[sapata.id][1]
            if r.motor is not None:                      # Q.9g4: associada pelo motor do SapataCalc
                ruim = r.flexao_atende is False or bool(armadura.get("falhas"))
                janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — armaduras do SapataCalc"
                                      f"{', flexão não atende' if ruim else ''}")
            else:
                ruim = r.flexao_atende is False or any(not a.ok for a in armadura.values())
                janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — malha inferior "
                                      f"{'do cálculo, flexão não atende' if ruim else 'dimensionada'}")
            origem = ("armaduras do SapataCalc" if r.motor is not None else "malha inferior do cálculo")
            avisos = "; ".join(armadura.get("avisos") or []) if r.motor is not None else ""
            self.statusBar().showMessage(f"{sapata.nome}: forma e pilares do modelo; {origem} "
                                         f"(Fundações › Calcular sapata){'. ' + avisos if avisos else ''}", 9000)
        elif sapata is not None:                         # revisão P.6i3c: o aviso fica no título, não só na barra
            janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — armadura de partida, não dimensionada")
            self.statusBar().showMessage(f"{sapata.nome}: forma e pilares do modelo; armadura de partida até o "
                                         "cálculo (Fundações › Calcular sapata)", 6000)
        return True

    def abrir_muro(self) -> bool:
        """P.6c5a: Armaduras › Muro com um muro selecionado na planta: o detalhamento do muro no editor, com o arranjo
        do cálculo (D-270). Sem cálculo válido guardado, calcula agora (o mesmo do Calcular muro); cálculo com erro não
        abre. Com detalhe do muro já gravado no projeto, abre esse (uma cópia: gravar no projeto é o comando de domínio)
        e a janela mostra se ele ficou desatualizado (P.6c5b)."""
        import copy

        from estructo.aplicacoes import do_modelo as dmo
        from estructo.aplicacoes import muro_desenho as md
        from estructo.fundacoes.muros.central import calcular_muro
        from estructo_ui.janelas.muro import JanelaMuro
        e, pav, muro = self._fundacao_selecionada("muros")
        if muro is None:
            self.statusBar().showMessage("Selecione um muro de arrimo na planta para detalhar", 5000)
            return False
        dados = self.dados_do_detalhamento_do_muro(muro, pav)
        if dados is None:
            r = calcular_muro(self.projeto, e, muro)
            self._guardar_calculo_muro(muro, r)
            try:
                dados = dmo.dados_do_muro(muro, r, e, pav.id)
            except ValueError as erro:
                self.statusBar().showMessage(f"{muro.nome}: {r.erro or erro}", 8000)
                return False
        from estructo.fundacoes.muros.central import situacao_do_muro
        situacao = situacao_do_muro(muro, self._calculos_muro[muro.id][1])
        gravados = md.documentos_do_muro(e, muro.id)       # um detalhe por muro: o trecho se troca na janela
        if gravados:                                       # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravados[0].id)
            return True
        try:
            doc = copy.deepcopy(gravados[0]) if gravados else md.novo(dados)
        except ValueError as erro:
            self.statusBar().showMessage(f"{muro.nome}: {erro}", 8000)
            return False
        janela = JanelaMuro(doc, dados, parent=self,
                            gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None,
                            situacao=situacao)
        janela.show()
        self._janela_muro = janela
        return True

    def abrir_escada(self) -> bool:
        """P.6g3: Armaduras › Escada com uma escada selecionada na planta: o detalhamento do lance no editor, com a
        armação de partida por arranjo (D-266/D-352) e o arranjo editável. Com detalhe da escada já gravado no projeto,
        abre esse (uma cópia: gravar no projeto é o comando de domínio) e a janela mostra se ele ficou desatualizado em
        relação à escada de hoje (reconciliação, como o muro)."""
        import copy

        from estructo.aplicacoes import escada_aplicacao as ea
        from estructo_ui.janelas.escada import JanelaEscada
        e, pav, escada = self._fundacao_selecionada("escadas")
        if escada is None:
            self.statusBar().showMessage("Selecione uma escada na planta para detalhar", 5000)
            return False
        gravados = ea.documentos_da_escada(e, escada.id)
        try:
            doc = copy.deepcopy(gravados[0]) if gravados else ea.novo(ea.dados_da_escada(e, pav, escada))
            atuais = ea.dados_da_escada(e, pav, escada, ea.dados(doc).parametros)
        except ValueError as erro:
            self.statusBar().showMessage(f"{escada.nome}: {erro}", 8000)
            return False
        janela = JanelaEscada(doc, atuais, parent=self,
                              gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_escada = janela
        return True

    def abrir_alavanca(self) -> bool:
        """Armaduras › Viga alavanca (P.6a4d2c): a sapata de divisa com viga alavanca no editor, numa janela própria.
        P.6i3c: com uma viga alavanca lançada selecionada, a geometria vem do modelo
        (`aplicacoes.do_modelo.dados_da_viga_alavanca`), com a sapata do equilíbrio quando ele é uma sapata."""
        from estructo.aplicacoes import alavanca_desenho as ad
        from estructo.aplicacoes import do_modelo as dm
        from estructo_ui.janelas.alavanca import JanelaAlavanca, dados_iniciais, sapata2_inicial
        doc = None
        e, pav, va = self._fundacao_selecionada("vigas_alavanca")
        gravado = self._detalhe_gravado(e, "alavanca", va) if va is not None else None
        if gravado is not None:                          # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravado)
            return True
        if va is not None:
            d0 = dados_iniciais()
            try:
                doc = ad.novo(*dm.dados_da_viga_alavanca(e, pav, va, d0, sapata2_inicial(d0)))
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                self.statusBar().showMessage(f"{va.nome}: {erro}", 6000)
                return False
        janela = JanelaAlavanca(doc, parent=self,
                                gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_alavanca = janela
        if va is not None:
            janela.setWindowTitle(f"Viga alavanca {va.nome} (do modelo) — armadura de partida, não dimensionada")
            self.statusBar().showMessage(f"{va.nome}: geometria do modelo; armadura de partida até o dimensionamento",
                                         6000)
        return True

    def abrir_detalhes_tipicos(self) -> bool:
        """Desenho › Detalhes típicos: só com a planta no modo fôrmas, como a hachura (o detalhe é da plotagem). A
        biblioteca abre; o detalhe escolhido fica no cursor até o clique do ponto de inserção."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para inserir detalhes típicos", 4000)
            return False
        if not planta.modo_plotagem:
            self.statusBar().showMessage("Detalhes típicos: só no modo fôrmas (Ctrl+P)", 5000)
            return False
        detalhe = self.perguntar_detalhe_tipico(planta)
        if detalhe is None:
            return False
        self._detalhe_a_inserir = detalhe
        planta.iniciar_anotacao("detalhes_tipicos")
        self._ultimo_comando = "desenho.detalhes_tipicos"
        self.statusBar().showMessage(f"{detalhe.nome}: {ANOTACOES_DESENHO['detalhes_tipicos'][1]}", 6000)
        return True

    def gerenciar_detalhes_tipicos(self) -> bool:
        """Ferramentas › Blocos de detalhes: a mesma biblioteca, para cadastrar e organizar fora da planta."""
        planta = self._planta_de_trabalho()
        if planta is not None and planta.modo_plotagem:
            return self.abrir_detalhes_tipicos()
        self.perguntar_detalhe_tipico(planta)
        return True

    def detalhe_da_selecao(self, planta, nome: str, categoria: str, escala: int):
        """O detalhe com o que está na planta: as anotações selecionadas (textos, cotas, hachuras, notas…) e as linhas
        e formas de construção à vista. Base: o canto de baixo à esquerda de tudo. Devolve o detalhe ou a mensagem."""
        from estructo.desenho import detalhes_tipicos as dt
        pav = planta._pavimento_ativo_obj() if planta is not None else None
        if pav is None:
            return "Abra a planta do pavimento"
        anots = [d for d in pav.desenhos if d.id in planta.selecao and d.tipo != "Detalhe"]
        prims = [dt.Primitiva("Linha", [tuple(a), tuple(b)])
                 for a, b in list(planta.linhas_temporarias) + list(planta.curvas_temporarias)
                 if math.dist(a, b) > 1e-9]
        if not anots and not prims:
            return ("Nada para o detalhe: desenhe com Linha, Polilinha, Círculo… e selecione os textos, cotas e "
                    "hachuras antes")
        pontos = [q for p in prims for q in p.pontos] + [q for a in anots for q in a.pontos]
        base = (min(x for x, _ in pontos), min(y for _, y in pontos))
        try:
            return dt.de_selecao(nome, categoria, int(round(planta.escala_vista)), base, prims, anots, escala)
        except ValueError as erro:
            return str(erro)

    def _inserir_detalhe(self, planta, ponto) -> bool:
        from estructo.desenho import detalhes_tipicos as dt
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None or self._detalhe_a_inserir is None:
            return False
        desenho = dt.desenho_de_insercao(self._detalhe_a_inserir, ponto)
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"DT{n}" in usados:
            n += 1
        desenho.nome = f"DT{n}"
        return self._executar_dominio(cm.criar(e, desenho, pav_id))

    def perguntar_lados(self, atual: int) -> int | None:
        """Número de lados do polígono (gancho para os testes)."""
        n, ok = QInputDialog.getInt(self, "Polígono", "Número de lados:", atual, 3, 64)
        return n if ok else None

    def iniciar_forma(self, forma: str) -> bool:
        """J.3g: Polilinha, Retângulo, Polígono, Círculo, Arco ou Elipse na planta; temporários como a Linha
        (decisão de 09/11/2026 22h39): dão snap e somem no zoom ou no fim do próximo comando."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar", 4000)
            return False
        if forma == "poligono":
            lados = self.perguntar_lados(planta.lados_poligono)
            if lados is None:
                return False
            planta.lados_poligono = lados
        planta.iniciar_forma(forma)
        self._ultimo_comando = f"desenho.{forma}"
        nome, dica = FORMAS_DESENHO[forma]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _ids_do_modelo(self) -> list[str]:
        """A seleção sem os cortes da planta (J.1h): o que Mover, Copiar e as propriedades levam."""
        return [i for i in self._selecao_3d if i and self._corte_e_dono(i)[0] is None
                and pl_marca_nivel_do_id(i) is None]           # marcas de nível: só Delete e grip (revisão m4)

    def _mover(self, planta, a, b) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            return False
        try:
            dif = cm.mover(e, ids, b[0] - a[0], b[1] - a[1])
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        presas = cm.lajes_presas(e, ids)
        ok = self._executar_dominio(dif)
        if ok and presas:
            self.statusBar().showMessage(AVISO_LAJE_PRESA, 6000)
        return ok

    def _mover_vertice(self, planta, ident: str, indice: int, ponto) -> bool:
        """Grip no vértice (09/11/2026): pilar vira poligonal, viga arrasta a extremidade; Ctrl+Z desfaz."""
        from estructo.modelo import comandos as cm
        if planta.edificio is None:
            return False
        try:
            dif = cm.mover_vertice(planta.edificio, ident, indice, ponto, planta.pavimento_ativo,
                                   referencia=getattr(planta, "referencia_grip", None))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            planta.redesenhar()
            return False
        ok = self._executar_dominio(dif)
        if ok:
            self._selecionar_do_3d(frozenset({ident}))
        return ok

    def _multiplicar_texto(self, planta, ident: str, fator: float) -> bool:
        """J.15m: número digitado no grip de escala do texto multiplica a altura (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        if planta.edificio is None:
            return False
        try:
            dif = cm.multiplicar_texto(planta.edificio, ident, fator)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            planta.redesenhar()
            return False
        ok = self._executar_dominio(dif)
        if ok:
            self._selecionar_do_3d(frozenset({ident}))
        return ok

    def copiar_selecao(self) -> bool:
        """Ctrl+Shift+C: pede o ponto base da cópia (clique ou x;y digitado), PLA-41."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_copia():
            self.statusBar().showMessage("Selecione na planta o que copiar", 4000)
            return False
        self.statusBar().showMessage("Copiar: clique ou digite (x;y) o ponto base", 6000)
        return True

    def _copia_base(self, planta, ponto) -> None:
        ids = tuple(self._ids_do_modelo())
        if planta.edificio is None or not ids:
            return
        self._area_copia = (planta.edificio.id, ids, (float(ponto[0]), float(ponto[1])), planta._contornos_da_selecao())
        self.statusBar().showMessage(f"{len(ids)} elemento(s) copiado(s); Ctrl+V cola", 5000)

    def colar(self) -> bool:
        """Ctrl+V: a cópia acompanha o cursor; o clique ou x;y digitado define onde fica o ponto base."""
        planta = self._planta_de_trabalho()
        if self._area_copia is None or planta is None:
            self.statusBar().showMessage("Nada copiado: selecione e Ctrl+Shift+C", 4000)
            return False
        planta.iniciar_colar(self._area_copia[2], self._area_copia[3])
        self.statusBar().showMessage("Colar: clique a posição do ponto base ou digite x;y (deslocamento) ou #x;y", 6000)
        return True

    def _colar(self, planta, ponto) -> bool:
        """Cópias transladadas de (ponto − base), nos mesmos pavimentos dos originais, com os próximos títulos livres
        (hipótese D-37); seleciona as cópias. Ação do modelo (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        if e is None or self._area_copia is None:
            return False
        if self._area_copia[0] != e.id:
            self.statusBar().showMessage("A cópia é de outro edifício: copie neste edifício (Ctrl+Shift+C)", 5000)
            return False
        ids = []
        from estructo.modelo import enchimentos as en
        for ident in self._area_copia[1]:
            if en.cubeta_do_id(ident) is not None:          # P.14b: cubeta copiada dentro da laje dela
                ids.append(ident)
                continue
            try:
                cm.localizar(e, ident)
                ids.append(ident)
            except (KeyError, LookupError, ComandoRecusado):
                continue
        if not ids:
            self.statusBar().showMessage("Os elementos copiados não existem mais", 4000)
            return False
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            tipo = type(obj).__name__
            if tipo in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, tipo), usados)
            nome = obj.nome
            if tipo == "Eixo":                           # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            while nome in usados:
                nome += "'"
            return nome
        base = self._area_copia[2]
        try:
            dif = cm.copiar(e, ids, ponto[0] - base[0], ponto[1] - base[1], nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self._selecionar_do_3d(frozenset(c.id for c in dif.criados) | frozenset(en.ids_novos(dif, ids)))
        return True

    def executar_linha(self, texto: str | None = None) -> bool:
        """Linha de comando: abreviatura (M, CO, P, V…), ID ou nome do comando, + Enter."""
        from estructo_ui.comandos import ABREVIATURAS
        texto = (self.linha_comando.text() if texto is None else texto).strip()
        self.linha_comando.clear()
        if not texto:
            return False
        planta = self._planta_de_trabalho()
        if texto.upper() == "F" and planta is not None and planta.mover_por_dois_pontos():   # 11/11/2026: F+Enter
            self.mostrar_dica("editar.mover", "Mover: clique o ponto inicial e depois o final; a seleção anda pela "
                              "reta entre os dois (distância digitada vale). Esc cancela.")
            planta.canvas.setFocus()
            return True
        alvo = ABREVIATURAS.get(texto.upper())
        if alvo is None:
            alvo = next((c.id for c in self.registro.todos()
                         if texto.lower() in (c.id.lower(), c.rotulo.lower())), None)
        if alvo is None:
            self.statusBar().showMessage(f"Comando desconhecido: {texto}", 4000)
            return False
        self.registro.executar(alvo)
        planta = self._planta_de_trabalho()
        if planta is not None:
            planta.canvas.setFocus()
        return True

    def dicas_extras(self) -> dict[str, str]:
        """Dicas das formas e anotações da aba Desenho: as frases que a barra de estado já usava."""
        extras = {f"desenho.{k}": d for k, (_n, d) in FORMAS_DESENHO.items()}
        ids = {"nivel_laje": "lajes.nivel", "furo_viga": "vigas.furos", "dividir_viga": "vigas.dividir",
               "carga_pontual": "modelagem.carga_pontual", "cobertura": "cargas.plano_cobertura",
               "impacto_pilar": "cargas.impacto", "parede_laje": "cargas.parede_laje",
               "carga_viga": "cargas.linear_viga", "carga_regiao": "cargas.area_regiao",
               "adicional_laje": "cargas.adicional_laje", "reservatorio": "cargas.reservatorio",
                 "ajustar_face": "vigas.ajustar_face", "viga_viga": "vigas.viga_viga", **vol_ui.COMANDOS}
        extras.update({ids.get(k, f"desenho.{k}"): d for k, (_n, d) in ANOTACOES_DESENHO.items()})
        return {k: d[0].upper() + d[1:] + ("" if d.endswith((".", ")")) else ".") for k, d in extras.items()}

    def mostrar_dica(self, id_comando: str, texto: str | None = None) -> None:
        """Barra de comando: nome do comando (com o atalho) e a dica dele; `texto` troca a dica pelo passo atual."""
        from estructo_ui.dicas_comandos import dica
        try:
            comando = self.registro.obter(id_comando)
        except KeyError:
            return
        atalho = self.registro.atalho(comando.id)
        self.nome_comando.setText(comando.rotulo + (f"  ({atalho})" if atalho else ""))
        if texto is not None and ":" in texto.split(" ")[0]:
            texto = texto.split(":", 1)[1].strip()        # "Mover: clique…" → só a dica (o nome já está ao lado)
        self.dica_comando.setText(texto or dica(comando, self.dicas_extras()))

    def _atualizar_sugestoes(self, texto: str) -> None:
        """Lista suspensa da linha de comando: refaz a lista a cada letra; vazia, fecha."""
        popup = self.completador_comando.popup()
        planta = self._planta_de_trabalho()
        if texto.strip().upper() == "F" and planta is not None and getattr(planta, "mover_flutuante", False):
            popup.hide()                                       # F+Enter do Mover: não é comando novo
            return
        self.modelo_sugestoes.clear()
        for comando, rotulo in self.registro.sugestoes(texto):
            item = QStandardItem(icone(comando.icone), rotulo)
            item.setData(comando.id, Qt.ItemDataRole.UserRole)
            item.setEditable(False)
            self.modelo_sugestoes.appendRow(item)
        if self.modelo_sugestoes.rowCount() == 0:
            popup.hide()
            return
        self.completador_comando.complete()
        popup.setCurrentIndex(self.completador_comando.completionModel().index(0, 0))   # Enter direto: o acelerador

    def _executar_sugestao(self, indice: QModelIndex) -> None:
        ident = indice.data(Qt.ItemDataRole.UserRole)
        self.linha_comando.clear()
        if ident:
            self.executar_linha(ident)

    def _letra_para_linha(self, letra: str) -> None:
        self.linha_comando.setText(self.linha_comando.text() + letra)
        self.linha_comando.setFocus()

    def _dois_cliques_no_elemento(self, ident: str) -> None:
        """Dois cliques num elemento abrem as propriedades; num texto (pedido de 11/11/2026 18h30), a caixa flutuante
        do texto junto do cursor."""
        from estructo_ui.janelas.texto_flutuante import TIPOS_COM_TEXTO
        obj = self._elemento_fora_da_arvore(ident) if ident else None
        if type(obj).__name__ == "BlocoEstacas":
            self.editar_bloco(ident)                     # Q.2b3: a janela das dimensões, preenchida
            return
        if type(obj).__name__ == "Sapata":
            self.editar_sapata(ident)                    # P.6i3b: a janela do lançamento, preenchida
            return
        if type(obj).__name__ == "VigaAlavanca":
            self.editar_viga_alavanca(ident)             # P.6i3b
            return
        if type(obj).__name__ == "CargaPontual":
            self.editar_carga_pontual(ident)             # D-461: a janela da carga, preenchida
            return
        if type(obj).__name__ == "CargaCobertura":
            self.editar_cobertura(ident)                 # D-464
            return
        if type(obj).__name__ == "ImpactoPilar":
            self.editar_impacto(ident)                   # D-465
            return
        if type(obj).__name__ == "CargaReservatorio":
            self.editar_reservatorio(ident)              # D-470
            return
        if isinstance(obj, CargaInternaPlanta):
            self.editar_carga_interna(ident)             # 23/11/2026: parede, região, adicional, carga na viga
            return
        if getattr(obj, "tipo", None) in TIPOS_COM_TEXTO and hasattr(obj, "texto"):
            self.abrir_caixa_texto(ident)
            return
        self._mostrar_propriedades(flutuante=True)

    def abrir_caixa_texto(self, ident: str, posicao=None):
        """A caixa flutuante do texto `ident`, perto de `posicao` (global; padrão: o cursor). Devolve a caixa."""
        from PySide6.QtGui import QCursor
        from estructo_ui.janelas.texto_flutuante import CaixaTextoFlutuante
        obj = self._elemento_fora_da_arvore(ident)
        if obj is None:
            return None
        planta = self._planta_de_trabalho()
        cor = planta.cores["titulo"] if planta is not None else "#FFFFFF"
        anterior = getattr(self, "_caixa_texto", None)
        if anterior is not None and shiboken6.isValid(anterior):
            anterior.close()
        caixa = CaixaTextoFlutuante(obj, cor, self)
        caixa.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def aplicar(campos: dict) -> None:
            from estructo.modelo import comandos as cm
            e = self._edificio_de_trabalho()
            try:
                dif = cm.alterar(e, ident, **campos)
            except cm.ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
            if self._executar_dominio(dif):
                novo = self._elemento_fora_da_arvore(ident)
                if novo is not None:
                    caixa.desenho = novo                 # o próximo Aplicar compara com o gravado
        caixa.aplicado.connect(aplicar)
        caixa.adjustSize()
        ponto = posicao if posicao is not None else QCursor.pos()
        caixa.move(ponto.x() + 12, ponto.y() + 12)
        caixa.show()
        self._caixa_texto = caixa
        return caixa

    def _mostrar_propriedades(self, flutuante: bool = False) -> None:
        """Mostra o painel Propriedades. `flutuante` (pedidos de 11/11/2026 18h43 e 18h44: dois cliques no título ou
        no elemento e o menu Propriedades do botão direito): o painel sai da lateral e flutua no centro da janela; o
        OK (o Aplicar, que passa a se chamar OK) ou o Cancelar o devolvem à lateral."""
        painel = self.painel_propriedades
        painel.show()
        if flutuante and not painel.isFloating():
            painel.setFloating(True)
            painel.resize(max(painel.width(), 380), max(560, min(720, self.height() - 120)))
            centro = self.frameGeometry().center()
            painel.move(centro.x() - painel.width() // 2, centro.y() - painel.height() // 2)
            self.inspector.barra.botao_aplicar.setText("OK")
            self._propriedades_flutuando = True
        painel.raise_()
        if painel.isFloating():
            painel.activateWindow()

    def _devolver_propriedades(self) -> None:
        """OK ou Cancelar no painel flutuante: volta à lateral direita, onde ele fica."""
        if not getattr(self, "_propriedades_flutuando", False):
            return
        self._propriedades_flutuando = False
        self.inspector.barra.botao_aplicar.setText("Aplicar")
        self.painel_propriedades.setFloating(False)           # volta ao lugar de antes na lateral

    def _copiar_propriedades(self, ident: str, tipo: str | None) -> None:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None or tipo is None:
            return
        nome = cm.localizar(e, ident)[3].nome
        self._propriedades_copiadas = (ident, tipo, nome)
        self.statusBar().showMessage(f"Propriedades de {nome} copiadas: selecione outros e Aplicar propriedades", 5000)

    def aplicar_propriedades(self) -> bool:
        """Leva as propriedades copiadas à seleção (só do mesmo tipo), numa ação do modelo (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None or self._propriedades_copiadas is None:
            return False
        try:
            dif = cm.aplicar_propriedades(e, self._propriedades_copiadas[0], [i for i in self._selecao_3d if i])
        except (cm.ComandoRecusado, KeyError, LookupError) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if dif.vazia:
            self.statusBar().showMessage("Nada a aplicar: as propriedades já são iguais", 4000)
            return False
        if self._executar_dominio(dif):
            self.statusBar().showMessage(f"Propriedades de {self._propriedades_copiadas[2]} aplicadas em "
                                         f"{len(dif.alterados)} elemento(s)", 5000)
            self._selecionar_do_3d(self._selecao_3d)         # o inspector relê os valores
            return True
        return False

    def _fixar_canto(self, planta, pilar_id: str, canto: str) -> bool:
        from estructo import planta as pl
        from estructo.modelo import comandos as cm
        e = planta.edificio
        pilar = next((p for p in e.pilares if p.id == pilar_id), None) if e is not None else None
        sit = pl.situacao_do_pilar(e, pilar, planta.pavimento_ativo) if pilar is not None else None
        pavimento = sit[1].id if sit is not None else planta.pavimento_ativo     # o lance que a planta mostra (revisão m1)
        try:
            dif = cm.fixar_canto_pilar(e, pilar_id, canto, pavimento)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        if canto != "Centro":
            self.statusBar().showMessage("Ponto fixo: o pilar fica alinhado por este canto em todas as plantas", 5000)
        return True

    def apagar_selecao(self) -> bool:
        """Delete: apaga do modelo os elementos selecionados, como ação do modelo (Ctrl+Z desfaz). Quem depende deles
        perde a referência (viga apoiada, laje contornada) e as aberturas de uma laje apagada saem junto."""
        from estructo.modelo import comandos as cm
        vista = next((v for v in self._vistas_3d() if getattr(v, "icone_plano_escolhido", False)), None)
        if vista is not None:                        # ícone do plano de corte escolhido: sai o plano (10/11/2026)
            return vista.excluir_plano()
        if not self._selecao_3d:
            self.aceitar_elemento_sob_o_cursor()     # J.15l2: Delete com o elemento brilhando sob o cursor
        ids = [i for i in self._selecao_3d if i]
        marcas = [i for i in ids if pl_marca_nivel_do_id(i) is not None]
        if marcas:                                   # marcas de nível: sai só a marca (10/11/2026)
            resto = [i for i in ids if i not in marcas]
            feito = self.apagar_marcas_nivel(marcas)
            if not resto:
                return feito
            self._selecionar_do_3d(frozenset(resto))   # seleção mista: o resto sai em seguida (revisão m2)
            return self.apagar_selecao() or feito
        e = self._edificio_de_trabalho()
        cortes = [i for i in ids if self._corte_e_dono(i)[0] is not None]
        if cortes:                                   # J.1h: cortes da planta saem pela pilha (desenho, não modelo)
            return self._apagar_cortes(cortes, [i for i in ids if i not in cortes])
        if not ids or e is None:
            self.statusBar().showMessage("Selecione um elemento para apagar", 3000)
            return False
        planta = self._planta_de_trabalho()
        eixos = [i for i in ids if any(x.id == i for x in e.eixos)]
        if eixos and planta is not None and planta.edificio is e and planta.pavimento_ativo:
            # 21/11/2026: o eixo apagado numa planta some só dela; as cotas dos eixos da planta se refazem
            try:
                dif = cm.ocultar_eixos(e, planta.pavimento_ativo, eixos)
            except ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
            if not self._executar_dominio(dif):
                return False
            resto = [i for i in ids if i not in eixos]
            self._selecionar_do_3d(frozenset(resto))
            self.statusBar().showMessage(f"{len(eixos)} eixo(s) apagado(s) desta planta; Ctrl+Z desfaz", 5000)
            return self.apagar_selecao() if resto else True
        existentes = []
        for ident in ids:
            if "#cubeta:" in ident or "#justaposta:" in ident or "#carga:" in ident:   # P.14 e cargas: sai só ele
                existentes.append(ident)
                continue
            try:
                cm.localizar(e, ident)
                existentes.append(ident)
            except (KeyError, LookupError, ComandoRecusado):
                continue
        if not existentes:
            return False
        try:
            diferenca = cm.apagar(e, existentes, propagar=True)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(diferenca):
            return False
        self._selecionar_do_3d(frozenset())
        ajustados = f", {len(diferenca.alterados)} dependente(s) ajustado(s)" if diferenca.alterados else ""
        self.statusBar().showMessage(f"{len(diferenca.apagados)} elemento(s) apagado(s){ajustados}; Ctrl+Z desfaz",
                                     5000)
        return True

    def abrir_janela_copiar_planta(self, janela) -> list[str] | None:
        """Gancho dos testes: mostra a janela e devolve os grupos escolhidos (None: cancelou)."""
        return janela.grupos() if janela.exec() else None

    def copiar_planta(self) -> bool:
        """Copiar planta (pedido de 11/11/2026 19h14): da planta atual para a planta escolhida (padrão: a
        imediatamente acima), nas mesmas coordenadas, com a escolha do que copiar. Um comando de domínio (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.copiar_planta import JanelaCopiarPlanta
        planta = self._planta_de_trabalho()
        ed = planta.edificio if planta is not None else self._edificio_de_trabalho()
        pav_id = planta.pavimento_ativo if planta is not None else self.pavimento_atual
        origem = next((p for p in ed.pavimentos if p.id == pav_id), None) if ed is not None else None
        if origem is None:
            self.statusBar().showMessage("Abra a planta de um pavimento para copiar", 5000)
            return False
        outras = [p for p in sorted(ed.pavimentos, key=lambda p: -p.cota) if p.id != origem.id]
        if not outras:
            self.statusBar().showMessage(f"{origem.nome} é a única planta: não há para onde copiar", 5000)
            return False
        # 23/11/2026 (Eng. Rodrigo): coluna para escolher o destino; vem marcada a de cima (ou, na última, a de baixo)
        padrao = cm.pavimento_acima(ed, origem.id) or outras[0]
        janela = JanelaCopiarPlanta(origem.nome, padrao.nome, self, [(p.id, p.nome) for p in outras], padrao.id)
        grupos = self.abrir_janela_copiar_planta(janela)
        if not grupos:
            return False
        destino_id = janela.destino() or padrao.id
        try:
            dif = cm.copiar_planta(ed, origem.id, grupos, destino_id)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao + "; Ctrl+Z desfaz", 6000)
        return True

    def _edificio_de_trabalho(self):
        """Edifício do pavimento de trabalho (ou o primeiro)."""
        if self.projeto is None or not self.projeto.edificios:
            return None
        return next((e for e in self.projeto.edificios if any(p.id == self.pavimento_atual for p in e.pavimentos)),
                    self.projeto.edificios[0])

    def _garantir_modelador(self, e) -> None:
        """Os comandos Criar são do modelador: fora dele, abre o modelador do pavimento de
        trabalho (onde o painel Propriedades fica visível, ADR-0003 rev. 2)."""
        if self.no_editor():
            return
        pav_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else None
        if pav_id is None and e.pavimentos:
            pav_id = sorted(e.pavimentos, key=lambda p: p.cota)[0].id
        if pav_id is not None:
            aba = self.ribbon.currentIndex()
            self.abrir_editor(alvo_do_item(("pavimento", e.id, pav_id), self._rotulos))
            self.ribbon.setCurrentIndex(aba)

    def _selecionar_dado(self, dado: tuple) -> None:
        self.arvore.selectionModel().clearSelection()
        self._selecionar_por_dados(self.nos["Edifícios"], [dado])

    def _aplicar_propriedades(self, alteracoes: dict) -> None:
        objetos = self.inspector.objetos
        nervura = {k: alteracoes[k] for k in jel.CAMPOS_NERVURA if k in alteracoes}
        if nervura and objetos and all(isinstance(o, jel.AtributosLaje) for o in objetos):    # P.11a: pelo domínio
            alteracoes = {k: v for k, v in alteracoes.items() if k not in nervura}
            if not self._aplicar_nervura(objetos, nervura) or not alteracoes:
                return
        if objetos and all(getattr(o, "dominio", False) for o in objetos):
            self._aplicar_pelo_dominio(objetos, alteracoes)
            return
        if "ocorrencia" in alteracoes or any(getattr(o, "na_ocorrencia", lambda: False)() for o in objetos):
            self._aplicar_na_ocorrencia(objetos, dict(alteracoes))
            return
        # o sinal do Qt devolve o dicionário em ordem alfabética: volta à ordem dos campos (o
        # escopo da seção do pilar vem antes das dimensões)
        ordem = [c for c in self.inspector.campos if c in alteracoes] + [c for c in alteracoes
                                                                       if c not in self.inspector.campos]
        # dados do projeto (obra, unidades) são configuração: fora do Ctrl+Z do modelo (MOD-21)
        # (o projeto aparece sozinho no inspector, nunca junto de elementos)
        do_projeto = self.projeto is not None and any(getattr(o, "objeto", None) is self.projeto for o in objetos)
        pilha = self.pilha_configuracoes if do_projeto else self.pilha_desfazer
        pilha.beginMacro("Alterar propriedades")
        if not do_projeto:      # I.3/I.5: as vistas 3D refazem só os elementos editados (ou remontam, se não souber)
            difs = self._diferencas_das_propriedades(objetos)
            atualizar_3d = ((lambda: [self._propagar_diferenca(d) for d in difs]) if difs is not None
                            else self._recarregar_3d)
            pilha.push(Avisar(ao_desfazer=atualizar_3d))
        for objeto in objetos:
            if hasattr(objeto, "estado"):      # desfazer por instantâneo (seções do pilar por planta)
                antes = objeto.estado()
                for chave in ordem:
                    objeto[chave] = alteracoes[chave]
                pilha.push(TrocarEstado("Alterar propriedades", objeto.restaurar, antes,
                                                      objeto.estado()))
                continue
            for chave, valor in ((c, alteracoes[c]) for c in ordem):
                pilha.push(AlterarValor(
                    f"Alterar {chave}", f"{id(objeto)}:{chave}", lambda o=objeto, k=chave: o.get(k),
                    lambda v, o=objeto, k=chave: o.__setitem__(k, v), valor))
        if not do_projeto:
            pilha.push(Avisar(ao_refazer=atualizar_3d))
        pilha.endMacro()
        if self.projeto is not None:
            self.projeto.registrar_alteracao()

    def _aplicar_nervura(self, objetos, campos: dict) -> bool:
        """P.11a: capa e ângulo das vigotas pelo `enchimentos.alterar_nervura` (diferença, desfazer e redistribuição)."""
        import math
        from estructo.modelo.enchimentos import alterar_nervura
        lajes = [o.laje for o in objetos]
        e = next((x for x in self.projeto.edificios if any(lajes[0] in p.lajes for p in x.pavimentos)), None)
        if e is None:
            return False
        try:
            dif = alterar_nervura(e, [lj.id for lj in lajes], capa=campos.get("nervura_capa"),
                                  angulo=(math.degrees(campos["nervura_angulo"]) if "nervura_angulo" in campos
                                          else None))
        except (ValueError, ComandoRecusado) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        return bool(self._executar_dominio(dif))

    def _aplicar_pelo_dominio(self, objetos, alteracoes: dict) -> None:
        """N.2: o painel dos objetos de volumetria altera pelo comando de domínio `alterar_volumetria` (diferença,
        validação e desfazer do H.2; o caminho do MCP, PLANEJAMENTO 10.1), uma ação só no Ctrl+Z."""
        from estructo.modelo.comandos import alterar
        from estructo.modelo.volumetria import ObjetoVolumetria, alterar_volumetria
        if all(getattr(o, "referencia_externa", False) for o in objetos):     # P.17g: configuração da referência
            self._configurar_referencias(objetos, alteracoes)
            return
        if all(hasattr(o, "comando") for o in objetos):          # P.14b: cubetas, uma diferença para todas
            e = next((x for x in self.projeto.edificios if any(objetos[0].laje in p.lajes for p in x.pavimentos)), None)
            try:
                dif = objetos[0].comando(e, objetos, alteracoes) if e is not None else None
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
            if dif is not None:
                self._executar_dominio(dif)
            return
        difs = []
        for o in objetos:
            volumetria = isinstance(o.obj, ObjetoVolumetria)
            lista = "volumetria" if volumetria else getattr(o, "lista", None) or (
                "muros" if type(o.obj).__name__ == "Muro" else "escadas")             # P.6i3b: sapatas e VA
            e = next((x for x in self.projeto.edificios if any(
                any(y is o.obj for y in getattr(p, lista)) for p in x.pavimentos)), None)
            try:
                campos = o.campos_do_dominio(alteracoes)
                if e is not None and campos:          # K.9b3: a escada pelo `alterar` (validação e desfazer do H.2)
                    difs.append(alterar_volumetria(e, o.obj.id, **campos) if volumetria
                                else alterar(e, o.obj.id, **campos))
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
        if not difs:
            return
        self.pilha_desfazer.beginMacro("Alterar volumetria" if all(isinstance(o.obj, ObjetoVolumetria) for o in objetos)
                                       else f"Alterar {objetos[0].obj.nome}" if len(objetos) == 1 else "Alterar")
        for dif in difs:
            self._executar_dominio(dif)
        self.pilha_desfazer.endMacro()

    def _aplicar_na_ocorrencia(self, objetos, alteracoes: dict) -> None:
        """J.9: "Editar em" troca a ocorrência do painel (estado da tela, fora do Ctrl+Z); com uma ocorrência escolhida,
        os campos editados vão pelo comando de domínio `definir_na_ocorrencia`, um por elemento, numa ação só do Ctrl+Z
        (o tipo não muda; o valor igual ao do tipo tira a exceção)."""
        from estructo.modelo import pavimento_tipo as pt
        from estructo.modelo.comandos import ComandoRecusado
        if "ocorrencia" in alteracoes:
            n = alteracoes.pop("ocorrencia")
            for o in objetos:
                if getattr(o, "pavimento_ocorrencia", None):
                    self._ocorrencias_no_painel[o.pavimento_ocorrencia] = n
                    o.ocorrencia = n
        if alteracoes and not any(o.na_ocorrencia() for o in objetos):
            self._aplicar_propriedades(alteracoes)        # voltou a "todas": edição normal do tipo
            return
        if alteracoes:
            difs = []
            for o in objetos:
                elemento = o._elemento()
                edificio = getattr(o, "edificio", None) or next(
                    (e for e in self.projeto.edificios if any(p.id == o.pavimento_ocorrencia for p in e.pavimentos)))
                campos = {k: v for k, v in alteracoes.items() if v != o.get(k)}
                if not campos:
                    continue
                try:
                    difs.append(pt.definir_na_ocorrencia(edificio, elemento.id, o.pavimento_ocorrencia, o.ocorrencia,
                                                         **campos))
                except ComandoRecusado as recusa:
                    self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                    return
            if difs:
                self.pilha_desfazer.beginMacro(f"Alterar só na ocorrência {objetos[0].ocorrencia}")
                for dif in difs:
                    self._executar_dominio(dif)
                self.pilha_desfazer.endMacro()
        self._ao_selecionar()                              # o painel mostra a ocorrência escolhida

    def _diferencas_das_propriedades(self, objetos) -> list | None:
        """Pilares e vigas do painel Propriedades como diferenças de "alterados" (uma por edifício), para as vistas 3D
        refazerem só esses elementos pelo estado do edifício. None se houver objeto de outro tipo (remonta tudo)."""
        from estructo.modelo.comandos import Diferenca, Entrada
        por_edificio: dict[str, list] = {}
        for o in objetos:                                # J.3h (revisor m5): o desenho vai por diferença (a planta
            alvo = (getattr(o, "pilar", None) or getattr(o, "viga", None) or getattr(o, "laje", None)   # refaz; o 3D
                    or getattr(o, "abertura", None) or getattr(o, "desenho", None) or getattr(o, "eixo", None)
                    or getattr(o, "furo", None))                     # não tem nada)
            if alvo is None or self.projeto is None:
                return None
            e = getattr(o, "edificio", None) or next(
                (e for e in self.projeto.edificios if any(v is alvo for p in e.pavimentos
                                                          for v in (*p.vigas, *p.lajes, *p.aberturas,
                                                                    *p.desenhos, *p.furos_viga))), None)
            if e is None:
                return None
            por_edificio.setdefault(e.id, []).append(Entrada(alvo.id, type(alvo).__name__, ""))
        return [Diferenca("Alterar propriedades", eid, alterados=tuple(v)) for eid, v in por_edificio.items()]

    def _apos_alteracao(self, _indice: int = 0) -> None:
        if not shiboken6.isValid(self.modelo_arvore):
            return  # janela sendo destruída
        if getattr(self, "central_edificio_id", None) is not None:   # P.13c: o modelo mudou depois da Central
            self.central_avisos.marcar_desatualizada(True)
        self.atualizar_estado_do_projeto()
        self._atualizar_modelos_nos_editores()     # D.2M: desfazer/refazer dos parâmetros de visualização
        self._atualizar_tabelas()
        self._ao_selecionar()

    # --- projeto: novo, abrir, salvar (C.2) ------------------------------------------------
    def nome_do_projeto(self) -> str:
        if self.projeto is None:
            return SEM_PROJETO
        return self.projeto.obra.nome or "(obra sem nome)"

    # --- tabelas de elementos (J.10) --------------------------------------------------------------------------
    def _atualizar_tabelas(self) -> None:
        """Tabelas da planta de trabalho; com o painel recolhido, só ficam marcadas para refazer ao aparecer."""
        tabelas = getattr(self, "tabelas", None)
        if tabelas is None or not shiboken6.isValid(tabelas):
            return
        edificio = self._edificio_de_trabalho()
        pav = self.pavimento_atual if edificio is not None and any(
            p.id == self.pavimento_atual for p in edificio.pavimentos) else ""
        tabelas.definir(edificio, pav, visivel=self.painel_tabelas.isVisible())

    def _ao_mostrar_tabelas(self, visivel: bool) -> None:
        if visivel and self.tabelas.atrasada:
            self.tabelas.atualizar()
            self.tabelas.selecionar(self._selecao_3d)

    def _selecionar_das_tabelas(self, ids) -> None:
        """Linha escolhida na tabela: o mesmo caminho da seleção no 3D (árvore, painel, planta e vistas)."""
        self._selecionar_do_3d(frozenset(ids))

    def _ao_mudar_limpo(self, _limpo: bool) -> None:
        """Só o "*" do título depende do estado limpo; o resto vem com `_apos_alteracao` (J.7: sem validar duas
        vezes a cada desfazer)."""
        if shiboken6.isValid(self.modelo_arvore):
            nome = self.nome_do_projeto()
            self.barra_topo.titulo.setText(f"{TITULO} | {nome}{' *' if self.ha_alteracoes() else ''}")

    def atualizar_estado_do_projeto(self) -> None:
        nome = self.nome_do_projeto()
        alterado = self.ha_alteracoes()
        self.item_projeto.setText(nome)
        self.barra_topo.titulo.setText(f"{TITULO} | {nome}{' *' if alterado else ''}")
        import estructo.unidades as un
        if self.projeto is not None:      # apresentação ativa = a do projeto (D.2G)
            un.definir_apresentacao(un.tabela_de_unidades(self.projeto.perfil_unidades, self.projeto.unidades),
                                    self.projeto.casas_decimais)
        else:
            un.definir_apresentacao()
        self.unidades.setText(f"Unidades: {unidade_de_apresentacao('forca')} · "
                              f"{unidade_de_apresentacao('comprimento')} · {unidade_de_apresentacao('dimensao_secao')}")
        self.lista_ocorrencias.clear()
        ligadas = fn.ligadas(self.projeto.funcionalidades) if self.projeto else None
        if ligadas != self.ribbon.ligadas:
            self.ribbon.aplicar_funcionalidades(ligadas)
        self._atualizar_seletor_pavimento()
        self._atualizar_no_edificios()
        self._atualizar_no_materiais()
        self._atualizar_no_criterios()
        if self.projeto is None:
            from estructo_ui import recentes as rec
            self.pagina_recentes.mostrar(rec.ler(self.configuracoes))
            self.inicio.setCurrentWidget(self.pagina_recentes)
            self._estado("info", "Nenhum projeto aberto")
            return
        self.inicio.setCurrentWidget(self.vista_principal)
        from estructo.modelo import consistencia_planta as cp
        # J.7: logo depois de um comando, a consistência dele já foi feita para os marcadores (vale só uma vez)
        memo, self._memo_consistencia = getattr(self, "_memo_consistencia", {}), {}
        with cp.memorizado(memo):
            problemas = validar(self.projeto)
        for p in problemas:
            item = QListWidgetItem(icone("erro" if p.severidade == ERRO else "aviso"), p.mensagem)
            item.setToolTip(f"{p.caminho}\nImpede o processamento" if p.severidade == ERRO else p.caminho)
            partes = p.chave.split(":") if p.chave.startswith("C-0") else []
            if len(partes) >= 3:                     # J.6: dois cliques vão ao pavimento e selecionam os elementos
                item.setData(Qt.ItemDataRole.UserRole, (partes[1], tuple(partes[2:])))
            self.lista_ocorrencias.addItem(item)
        from estructo.auditoria import auditar
        for p in auditar(self.projeto):     # auditoria do projeto: avisos para verificação
            item = QListWidgetItem(icone("aviso"), p.mensagem)
            item.setToolTip(p.caminho)
            self.lista_ocorrencias.addItem(item)
        erros = sum(p.severidade == ERRO for p in problemas)
        if erros:
            self._estado("aviso", f"Projeto incompleto • {erros} pendência(s) em Ocorrências")
        else:
            self._estado("ok", "Dados do projeto completos")

    def _atualizar_no_edificios(self) -> None:
        """Árvore como no Gerenciador do TQS (ADR-0003 rev. 2): Edifício › Espacial, Pilares,
        Fundações, Pavimentos › pavimento (de cima para baixo; a planta de formas é o próprio
        pavimento) › Vigas, Lajes, Escadas."""
        no = self.nos["Edifícios"]
        self._vigiar_referencias()                     # P.17g: DXF ligados (projeto aberto, referência nova)
        chave = self._chave_arvore()
        if chave is not None and chave == getattr(self, "_ultima_chave_arvore", None) \
                and no.rowCount() == sum(1 for e in self.projeto.edificios if not self._e_variante(e)):
            return        # J.7: nada do que a árvore mostra mudou (editar a seção de um pilar): não remonta
        self._ultima_chave_arvore = chave
        selecionados = [self.modelo_arvore.itemFromIndex(i).data()
                        for i in self.arvore.selectionModel().selectedIndexes()
                        if self._dentro_de(self.modelo_arvore.itemFromIndex(i), no)]
        no.removeRows(0, no.rowCount())
        self._rotulos = {"": self.nome_do_projeto()}
        if self.projeto is None:
            return
        itens_edificio: dict[str, QStandardItem] = {}
        for e in self.projeto.edificios:
            item_e = QStandardItem(icone("edificio"), self._rotulo_edificio(e))
            item_e.setData(("edificio", e.id))
            itens_edificio[e.id] = item_e
            self._rotulos[e.id] = e.nome or "(sem nome)"
            for chave, nome, nome_icone in PASTAS_DO_EDIFICIO:
                item = QStandardItem(icone(nome_icone), nome)
                item.setData(("pasta_edificio", e.id, chave))
                if chave == "pilares":            # pilares do edifício (D.2K)
                    for pilar in e.pilares:
                        filho = QStandardItem(icone("pilar"), pilar.nome or "(sem nome)")
                        filho.setData(("pilar", e.id, pilar.id))
                        item.appendRow(filho)
                item_e.appendRow(item)
            item_pavs = QStandardItem(icone("pavimentos"), "Pavimentos")
            item_pavs.setData(("pavimentos", e.id))
            for pav in sorted(e.pavimentos, key=lambda p: -p.cota):
                rotulo = pav.nome if pav.repeticoes == 1 else f"{pav.nome} (×{pav.repeticoes})"
                self._rotulos[pav.id] = rotulo or "(sem nome)"
                item_p = QStandardItem(icone("pavimento"), rotulo)
                item_p.setData(("pavimento", e.id, pav.id))
                for chave, nome, nome_icone in PASTAS_DO_PAVIMENTO:
                    item_g = QStandardItem(icone(nome_icone), nome)
                    item_g.setData(("grupo", e.id, pav.id, chave))
                    if chave == "desenhos":        # folhas da planta (D.2O.2, DOC-13)
                        for folha in da_planta(e.folhas, pav.id):
                            self._rotulos[folha.id] = folha.titulo or "(sem título)"
                            self._rotulos[f"estado:{folha.id}"] = f"{folha.formato} • {folha.status} • {folha.rotulo_revisao}"
                            self._rotulos[f"status:{folha.id}"] = folha.status
                            filho = QStandardItem(icone("pranchas"), folha.titulo or "(sem título)")
                            filho.setData(("folha", e.id, pav.id, folha.id))
                            item_g.appendRow(filho)
                    if chave == "volumetria":      # N.2: sólidos de volumetria da planta
                        for obj in pav.volumetria:
                            filho = QStandardItem(icone(vol_ui.ICONES.get(obj.tipo, "vol_caixa")),
                                                  obj.nome or "(sem nome)")
                            filho.setData(("objeto_volumetria", e.id, pav.id, obj.id))
                            item_g.appendRow(filho)
                    if chave == "referencias":     # P.17g: DXF ligados ao pavimento
                        from estructo.desenho.referencia_externa import referencias_do_pavimento
                        from estructo_ui.referencias_externas import rotulo_na_arvore
                        for ref in referencias_do_pavimento(pav):
                            filho = QStandardItem(icone("planta"), rotulo_na_arvore(ref))
                            filho.setData(("referencia_externa", e.id, pav.id, ref.id))
                            item_g.appendRow(filho)
                    if chave == "vigas":           # vigas da planta (D.2K)
                        for viga in pav.vigas:
                            filho = QStandardItem(icone("viga"), viga.nome or "(sem nome)")
                            filho.setData(("viga", e.id, pav.id, viga.id))
                            item_g.appendRow(filho)
                    item_p.appendRow(item_g)
                item_pavs.appendRow(item_p)
            item_e.appendRow(item_pavs)
            for chave, nome, nome_icone in PASTAS_DE_REVISAO:   # D.2O.1: pendências abertas no rótulo
                if chave in ("anotacoes", "compatibilizacao"):
                    n = sum(a.aberta and bool(a.disciplina) == (chave == "compatibilizacao") for a in e.anotacoes)
                else:   # lista de emissão: folhas que ainda não estão emitidas em dia
                    n = sum(f.status != "Emitida" for f in e.folhas) if chave == "emissao" else 0
                item = QStandardItem(icone(nome_icone), f"{nome} ({n})" if n else nome)
                item.setData(("pasta_edificio", e.id, chave))
                item_e.appendRow(item)
        # variantes (pedido de 21/11/2026): dentro do principal, na pasta «Variantes»; o principal fica na raiz
        pastas_variantes: dict[str, QStandardItem] = {}
        for e in self.projeto.edificios:
            if not self._e_variante(e):
                no.appendRow(itens_edificio[e.id])
        for e in self.projeto.edificios:
            if self._e_variante(e):
                pasta = pastas_variantes.get(e.variante_de)
                if pasta is None:
                    pasta = pastas_variantes[e.variante_de] = QStandardItem(icone("copiar"), "Variantes")
                    pasta.setData(("variantes", e.variante_de))
                    itens_edificio[e.variante_de].appendRow(pasta)
                pasta.appendRow(itens_edificio[e.id])
        for pasta in pastas_variantes.values():
            pasta.setText(f"Variantes ({pasta.rowCount()})")
        self.arvore.expand(no.index())
        for linha in range(no.rowCount()):
            edificio = no.child(linha)
            self.arvore.expand(edificio.index())
            self.arvore.expand(self._pasta_pavimentos(edificio).index())
        if selecionados:                   # a seleção sobrevive à remontagem (inspector aberto)
            self._selecionar_por_dados(no, selecionados)

    def _chave_arvore(self):
        """Tudo o que `_atualizar_no_edificios` mostra (nomes, ids, ordem, rótulos de folhas e pendências); None sem
        projeto. Igual à da última montagem = árvore em dia."""
        if self.projeto is None:
            return None
        from estructo.desenho.referencia_externa import e_referencia as _e_ref
        from estructo_ui.referencias_externas import rotulo_na_arvore as _rotulo_ref
        chave = [self.nome_do_projeto()]
        for e in self.projeto.edificios:
            chave.append((e.id, e.nome, e.variante_de, e.variante.get("descricao", ""),
                          tuple((p.id, p.nome) for p in e.pilares),
                          tuple((pav.id, pav.nome, pav.repeticoes, pav.cota,
                                 tuple((v.id, v.nome) for v in pav.vigas),
                                 tuple((o.id, o.nome, o.tipo) for o in pav.volumetria),   # N.2
                                 tuple((d.id, d.nome, _rotulo_ref(d)) for d in pav.desenhos        # P.17g
                                       if _e_ref(d)),
                                 tuple((f.id, f.titulo, f.formato, f.status, f.rotulo_revisao)
                                       for f in da_planta(e.folhas, pav.id))) for pav in e.pavimentos),
                          tuple((a.aberta, bool(a.disciplina)) for a in e.anotacoes),
                          tuple(f.status for f in e.folhas)))
        return tuple(chave)

    def _e_variante(self, e) -> bool:
        """Variante com o principal no projeto (ligação quebrada: fica na raiz, e a validação acusa)."""
        return bool(e.variante_de) and any(x.id == e.variante_de for x in self.projeto.edificios)

    @staticmethod
    def _rotulo_edificio(e) -> str:
        nome = e.nome or "(sem nome)"
        descricao = e.variante.get("descricao", "") if e.variante_de else ""
        return f"{nome} — {descricao}" if descricao else nome

    @staticmethod
    def _dentro_de(item, no) -> bool:
        while item is not None:
            if item is no:
                return True
            item = item.parent()
        return False

    def _selecionar_por_dados(self, no, dados: list) -> None:
        from PySide6.QtCore import QItemSelectionModel
        pilha = [no.child(i) for i in range(no.rowCount())]
        while pilha:
            item = pilha.pop()
            if item.data() in dados:
                self.arvore.scrollTo(item.index())
                self.arvore.selectionModel().select(item.index(), QItemSelectionModel.SelectionFlag.Select)
            pilha.extend(item.child(i) for i in range(item.rowCount()))

    def pavimentos_do_edificio(self, edificio: QStandardItem) -> list[QStandardItem]:
        """Nós de pavimento de um edifício na árvore, de cima para baixo."""
        pasta = self._pasta_pavimentos(edificio)
        return [pasta.child(i) for i in range(pasta.rowCount())]

    @staticmethod
    def _pasta_pavimentos(edificio: QStandardItem) -> QStandardItem:
        """Nó "Pavimentos" do edifício (depois dele vêm Anotações e Compatibilização, D.2O.1)."""
        return next(edificio.child(i) for i in range(edificio.rowCount())
                    if isinstance(edificio.child(i).data(), tuple) and edificio.child(i).data()[0] == "pavimentos")

    # --- tela inicial: itens da pasta, vista e editores (ADR-0003 rev. 2) ---------------------
    def _caminho(self, item: QStandardItem) -> list[tuple[str, object]]:
        """Caminho clicável da coluna; a pasta intermediária "Pavimentos" fica de fora para caber."""
        caminho, atual = [], item
        while item is not None and item is not self.item_projeto:
            dado = item.data()
            if item is atual or not (isinstance(dado, tuple) and dado[0] == "pavimentos"):
                caminho.append((item.text(), dado))
            item = item.parent()
        return list(reversed(caminho))

    def _edificio_da_vista(self, dado):
        """Edifício do nó (edifício ou pasta Pavimentos); na pasta Edifícios, o do pavimento de trabalho."""
        if self.projeto is None:
            return None
        if isinstance(dado, tuple) and len(dado) > 1:
            e = next((e for e in self.projeto.edificios if e.id == dado[1]), None)
            if e is not None:
                return e
        return self._edificio_de_trabalho()

    def _atualizar_vista(self, itens: list[QStandardItem]) -> None:
        if not shiboken6.isValid(self.vista_principal):
            return
        if len(itens) == 1 and itens[0] is self.item_projeto:
            itens = [self.nos["Edifícios"]]
        if len(itens) == 1 and alvo_do_item(itens[0].data(), self._rotulos) is not None:
            item = itens[0]
        elif itens:
            return   # critérios, materiais, várias seleções: a vista continua no que estava
        else:
            item = self.nos["Edifícios"]   # nada selecionado: a estrutura inteira
        if self.projeto is None:
            self.vista_principal.definir_modelo(None)
            self.vista_principal.mostrar(None)
            self.itens.mostrar([], [])
            self._atualizar_estado_navegacao()
            return
        alvo = alvo_do_item(item.data(), self._rotulos)
        self.vista_principal.mostrar(alvo)
        edificio = self._edificio_da_vista(item.data()) if alvo.titulo == "Estrutura 3D" else None
        pav = self.pavimento_atual if edificio is not None and any(p.id == self.pavimento_atual
                                                                    for p in edificio.pavimentos) else None
        self.vista_principal.definir_modelo(edificio, pav)
        filhos = [item.child(i).data() for i in range(item.rowCount())]
        self._item_da_pasta = item
        self.itens.mostrar(self._caminho(item), produtos_da_pasta(item.data(), self._rotulos, filhos,
                                                                  self._detalhes_da_pasta(item.data())), atual=alvo)
        self._atualizar_estado_navegacao()

    def _miniatura_do_detalhe(self, alvo, tamanho: int, escuro: bool):
        from estructo_ui.folha.miniatura_documento import miniatura_do_alvo
        return miniatura_do_alvo(self.projeto.edificios if self.projeto else [], alvo, tamanho, escuro)

    def _previa_do_detalhe(self, alvo, largura: int, altura: int, escuro: bool):
        from estructo_ui.folha.desenho_vista import previa_do_documento
        for e in (self.projeto.edificios if self.projeto else []):
            doc = next((d for d in e.documentos if d.id == alvo.ref), None)
            if doc is not None:
                return previa_do_documento(doc, largura, altura, escuro, self.projeto.criterios_pranchas)
        return None

    def _detalhes_da_pasta(self, dado) -> list:
        """P.7i (DOC-15): os detalhes de armadura do projeto que a pasta mostra, com miniatura."""
        from estructo.desenho import arvore_detalhes as ad
        from estructo_ui.navegador import _local as _local_do_dado
        from estructo_ui.navegador import produto_do_detalhe
        if self.projeto is None or not isinstance(dado, tuple) or len(dado) < 2:
            return []
        e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
        if e is None or not e.documentos:
            return []
        if dado[0] == "pasta_edificio" and dado[2] in ad.PASTAS_DO_EDIFICIO:
            pasta, pav = dado[2], ""
        elif dado[0] == "grupo" and dado[3] in ("vigas", "lajes", "desenhos"):
            pasta, pav = dado[3], dado[2]
        elif dado[0] == "edificio":
            pasta, pav = ad.SEM_PAVIMENTO, ""
        else:
            return []
        local = _local_do_dado(dado, self._rotulos)
        return [produto_do_detalhe(d, f"{local} › {d.pavimento}" if d.pavimento and not pav else local)
                for d in ad.detalhes_da_pasta(e, pasta, pav)]

    TIPO_PARA_DETALHAR = {"Pilar": "pilares", "Viga": "vigas", "Laje": "lajes", "Sapata": "sapatas",
                          "VigaAlavanca": "sapatas", "BlocoEstacas": "blocos", "Muro": "muros", "Escada": "escadas"}

    def detalhe_do_elemento(self, edificio, obj, pav_id: str = ""):
        """O documento de detalhe do elemento: pelo nome (o detalhe de iguais chama «P1=P4») e, fora das pastas do
        edifício (pilares, fundações), pelo pavimento. None se não há."""
        nome = getattr(obj, "nome", "")
        for d in edificio.documentos:
            if nome and nome in [x.strip() for x in (d.nome or "").split("=")] and \
                    (not d.pavimento_id or not pav_id or d.pavimento_id == pav_id):
                return d
        return None

    def abrir_armaduras_da_selecao(self) -> bool:
        """Armaduras › Armaduras (pedido de 23/11/2026: «deixe liberado os editores de armadura para todos os
        elementos»): o elemento escolhido na planta (pilar, viga, laje, sapata, viga alavanca, bloco, muro, escada)
        abre no editor de armaduras do detalhe dele. Sem detalhe, o Detalhar elementos daquele tipo roda antes."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        ids = [i for i in self._selecao_3d if i] if self.projeto is not None else []
        if e is None or not ids:
            self.statusBar().showMessage("Armaduras: escolha um elemento na planta (pilar, viga, laje, sapata, bloco, "
                                         "muro ou escada); a pasta do tipo na árvore também abre o editor", 6000)
            return False
        try:
            tipo, pav_id, _i, obj = cm.localizar(e, ids[0])
        except cm.ComandoRecusado:
            self.statusBar().showMessage("Armaduras: o escolhido não é um elemento armado", 5000)
            return False
        doc = self.detalhe_do_elemento(e, obj, pav_id)
        if doc is None and tipo in self.TIPO_PARA_DETALHAR:
            self.detalhar_elementos([self.TIPO_PARA_DETALHAR[tipo]])
            doc = self.detalhe_do_elemento(e, obj, pav_id)
        if doc is None:
            self.statusBar().showMessage(f"Armaduras: {obj.nome} ainda não tem detalhe (veja as ocorrências do "
                                         "Detalhar elementos)", 8000)
            return False
        self.abrir_detalhe(doc.id)
        return True

    def abrir_editor_da_pasta(self, alvo: Alvo) -> bool:
        """Pedido de 23/11/2026 («editor gráfico de vigas ainda aparece em construção»): a pasta de um tipo de elemento
        (Vigas, Lajes, Pilares, Fundações…) abre o editor de armaduras no primeiro detalhe dela; os outros ficam em
        «Itens da pasta». Sem detalhe, a barra diz como gerar, em vez da aba vazia."""
        item = getattr(self, "_item_da_pasta", None)
        dado = item.data() if item is not None and shiboken6.isValid(item) else None
        chave = alvo.miniatura
        if not (isinstance(dado, tuple) and dado and dado[-1] == chave):
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
            dado = itens[0].data() if itens else dado
        detalhes = []
        if isinstance(dado, tuple) and len(dado) >= 3:
            from estructo.desenho import arvore_detalhes as ad
            e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
            if e is not None:
                pav = "" if chave in ad.PASTAS_DO_EDIFICIO else (dado[2] if len(dado) > 3 else "")
                detalhes = ad.detalhes_da_pasta(e, chave, pav)
        if not detalhes:
            onde = f" em {alvo.local}" if alvo.local else ""
            self.statusBar().showMessage(f"Nenhum detalhe de {alvo.titulo.lower()}{onde}: Armaduras › Detalhar "
                                         "elementos gera os detalhes", 8000)
            return False
        self.abrir_detalhe(detalhes[0].documento_id)
        if len(detalhes) > 1:
            self.statusBar().showMessage(f"{detalhes[0].nome}: os outros {len(detalhes) - 1} detalhe(s) de "
                                         f"{alvo.titulo.lower()} estão em «Itens da pasta»", 6000)
        return True

    def atualizar_pasta(self) -> None:
        """Refaz a lista de itens da pasta escolhida (P.7i: um detalhe gravado ou apagado aparece na hora)."""
        item = getattr(self, "_item_da_pasta", None)
        if item is None or not shiboken6.isValid(self.itens):
            return
        try:
            dado = item.data()
        except RuntimeError:
            return
        filhos = [item.child(i).data() for i in range(item.rowCount())]
        alvo = alvo_do_item(dado, self._rotulos)
        self.itens.mostrar(self._caminho(item), produtos_da_pasta(dado, self._rotulos, filhos,
                                                                  self._detalhes_da_pasta(dado)), atual=alvo)

    def _ao_clicar_na_arvore(self, indice) -> None:
        """Clique do usuário numa pasta: a etapa (e a aba) dela vem junto, como a aba do sistema
        ativo no TQS (decisão 2a). Só no clique; trocar de pavimento ou selecionar por código não muda."""
        item = self.modelo_arvore.itemFromIndex(indice)
        destino = etapa_da_pasta(item.data()) if item is not None else None
        if destino is None:
            return
        numero, aba = destino
        if numero != self.etapa_atual:
            self.trocar_etapa(numero)
        if aba is not None:
            for i in range(self.ribbon.count()):
                if self.ribbon.tabText(i) == aba:
                    self.ribbon.setCurrentIndex(i)
                    break

    def abrir_editor(self, alvo: Alvo) -> None:
        """Duplo clique na vista, botão "Abrir no …" ou duplo clique num item: abre o editor numa
        aba da janela (decisão 1a). Os editores ainda não existem (G05A e G10A): a aba avisa."""
        if self.projeto is None or alvo is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        if alvo.editor == LISTA_EMISSAO:                         # D.2O.2: janela, não aba
            self.editar_lista_emissao()
            return
        if alvo.editor in (ANOTACOES, COMPATIBILIZACAO):         # D.2O.1: janela, não aba
            self.editar_anotacoes(disciplina_do_alvo(alvo) if alvo.editor == COMPATIBILIZACAO else "",
                                  compatibilizacao=alvo.editor == COMPATIBILIZACAO)
            return
        if alvo.editor in ("Dados do edifício", "Critérios"):   # pastas Dados e Critérios do pavimento
            if alvo.editor == "Critérios":
                self.editar_criterios()
            else:
                itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
                dado = itens[0].data() if itens else None
                self.editar_edificio(dado[1] if isinstance(dado, tuple) and len(dado) > 1 else None)
            return
        if alvo.editor == EDITOR_ARMADURAS and alvo.ref:                  # P.7i (DOC-16): o detalhe do projeto
            self.abrir_detalhe(alvo.ref)
            return
        if alvo.editor.startswith("Editor gráfico de "):  # pedido de 23/11/2026: sem a aba «em construção»
            self.abrir_editor_da_pasta(alvo)
            return
        if alvo.editor == EDITOR_FOLHAS and self.abrir_folha() is not None:   # P.7c: o editor de folhas
            self.trocar_etapa(alvo.etapa)
            return
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao) and _mesmo_editor(aba.alvo, alvo):
                self.abas_centrais.setCurrentIndex(i)
                break
        else:
            editor = EditorEmConstrucao(alvo, self.projeto.modelos_vista if self.projeto else None,
                                        self.arranjo_modelador(), self._fonte_3d)
            editor.elementoClicado.connect(self._ao_clicar_elemento)
            editor.comandoModelo.connect(self.comando_da_barra_3d)
            editor.propriedadesPedidas.connect(self._dois_cliques_no_elemento)            # dois cliques no elemento
            # o editor refaz as janelas: fora do evento de dois cliques da planta que vai ser apagada
            editor.arranjoPedido.connect(lambda a: QTimer.singleShot(0, lambda: self.definir_arranjo(a)))
            editor.abrirEmJanela.connect(self.abrir_vista3d_em_janela)
            editor.pedirEstilos.connect(self.editar_estilos_3d)
            editor.plantaCriada.connect(self._ligar_planta)
            for planta in editor.plantas.values():
                self._ligar_planta(planta)
            for vista in list(editor.vistas3d.values()) + list(editor.plantas.values()):
                vista.selecionar(self._selecao_3d)
            local = _edificio_do_local(alvo.local) if alvo.modelador else alvo.local   # um modelador por edifício
            rotulo = f"{'Modelador' if alvo.modelador else alvo.titulo} • {local}" if local else alvo.editor
            indice = self.abas_centrais.addTab(editor, rotulo)
            self.abas_centrais.setTabToolTip(indice, f"{alvo.editor} • {alvo.local}")
            self.abas_centrais.setCurrentIndex(indice)
        self.trocar_etapa(alvo.etapa)
        local = f" ({alvo.local})" if alvo.local else ""
        mensagem = f"{alvo.editor}{local}: em construção"
        self.lista_comandos.addItem(mensagem)   # a própria aba avisa; a barra de estado fica livre

    def abrir_folha(self, edificio_id: str | None = None, folha_id: str | None = None):
        """P.7c: a folha (a do nó selecionado na árvore, se nenhuma for dada) na aba do editor de folhas, uma aba por
        folha. As vistas mudam pelos comandos de domínio, no desfazer da janela. Devolve a aba (None sem folha)."""
        from estructo_ui.folha.vista_folha import AbaFolha
        if self.projeto is None:
            return None
        if folha_id is None:
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
            dado = itens[0].data() if itens else None
            if not (isinstance(dado, tuple) and dado and dado[0] == "folha"):
                return None
            edificio_id, folha_id = dado[1], dado[3]
        edificio = next((e for e in self.projeto.edificios if e.id == edificio_id), None)
        folha = next((f for f in edificio.folhas if f.id == folha_id), None) if edificio is not None else None
        if folha is None:
            return None
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, AbaFolha) and aba.folha_id == folha_id:
                self.abas_centrais.setCurrentIndex(i)
                return aba
        aba = AbaFolha(self.projeto, edificio, folha_id, self._executar_dominio,
                       atualizar=lambda fid, data, e=edificio: self.atualizar_detalhamento_da_folha(e, fid, data),
                       salvar=lambda fid, e=edificio: self.salvar_folha(e, fid),
                       criar_folhas=lambda folhas, e=edificio: self.criar_folhas_de_continuacao(e, folhas))
        aba.vista.abrirDocumento.connect(lambda doc_id, e=edificio: self.abrir_documento_do_projeto(e, doc_id))
        aba.vista.selecaoMudou.connect(lambda *_, a=aba: self.propriedades_da_folha(a))
        aba.vista.folhaMudou.connect(lambda *_, a=aba: self.propriedades_da_folha(a))
        indice = self.abas_centrais.addTab(aba, f"Folha • {folha.titulo or '(sem título)'}")
        self.abas_centrais.setTabToolTip(indice, f"{EDITOR_FOLHAS} • {folha.formato} • {folha.status}")
        self.abas_centrais.setCurrentIndex(indice)
        return aba

    def propriedades_da_folha(self, aba) -> None:
        """Pedido de 14/11/2026: com a aba da folha à frente e nenhuma vista escolhida, o painel Propriedades mostra a
        folha (formato, carimbo, pavimentos, elementos detalhados) e, embaixo, a marcação vermelha de atualizar."""
        if self.abas_centrais.currentWidget() is not aba:
            return
        folha = aba.vista.folha
        if folha is None:
            self.inspector.limpar()
            return
        v = next((x for x in aba.vista.vistas() if x.id == aba.vista.selecionada), None)
        if v is not None:
            self.inspector.limpar(v.nome or "Vista", f"Vista na escala 1:{v.escala}. Arraste para mover, Delete apaga, "
                                  "duplo clique abre o detalhe. Clique fora das vistas para ver a folha.")
            return
        aba.propriedades.atualizar()
        self.inspector.mostrar_painel(f"Folha {folha.titulo or '(sem título)'}", aba.propriedades,
                                      aba.propriedades.sinal)

    def salvar_folha(self, edificio, folha_id: str) -> bool:
        """P.7k (DOC-18): a folha montada passa a «aguardando emissão», numa alteração da lista de emissão (desfazer)."""
        import copy

        from estructo.modelo.emissao import salvar_folha
        from estructo_ui.janelas.emissao import SubstituirFolhas
        folhas = copy.deepcopy(edificio.folhas)
        folha = next((f for f in folhas if f.id == folha_id), None)
        if folha is None or not salvar_folha(folha):
            return False
        self._configurar(SubstituirFolhas(self.projeto, edificio, folhas, f"Salvar folha {folha.titulo}"))
        self.statusBar().showMessage(f"{folha.titulo}: aguardando emissão", 5000)
        return True

    def atualizar_detalhamento_da_folha(self, edificio, folha_id: str, data: str) -> bool:
        """P.7g (DOC-21): a revisão seguinte da folha, com a descrição das alterações, numa alteração da lista de
        emissão (como a janela da lista de emissão grava)."""
        import copy

        from estructo.modelo.emissao import atualizar_detalhamento
        from estructo_ui.janelas.emissao import SubstituirFolhas
        folhas = copy.deepcopy(edificio.folhas)
        folha = next((f for f in folhas if f.id == folha_id), None)
        if folha is None:
            return False
        try:
            revisao = atualizar_detalhamento(folha, data)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 5000)
            return False
        self._configurar(SubstituirFolhas(self.projeto, edificio, folhas, f"Atualizar detalhamento {folha.titulo}"))
        self.statusBar().showMessage(f"{folha.titulo}: {revisao.rotulo} aguardando emissão ({revisao.descricao})", 6000)
        return True

    def abrir_detalhe(self, documento_id: str):
        """P.7i (DOC-16): duplo clique no detalhe da árvore abre o editor de armaduras dele. O detalhe feito por uma
        aplicação (sapata, viga alavanca) abre na janela da aplicação, com «Gravar no projeto»; o desenhado à mão, no
        editor gráfico do documento (OK grava). O editor completo de cada elemento, com Verificar, é a P.7j."""
        import copy
        if self.projeto is None:
            return None
        e = next((x for x in self.projeto.edificios if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return None
        # pedido do Eng. Rodrigo (23/11/2026): sapata, viga alavanca, bloco e muro também no editor de armaduras comum
        # (as janelas antigas das aplicações ficam só para criar o detalhe que ainda não existe no projeto)
        return self.abrir_documento_do_projeto(e, documento_id)

    def _detalhe_gravado(self, e, tipo: str, elemento) -> str | None:
        """O id do detalhe gravado no projeto do elemento (`tipo` da aplicação e o nome dele), ou None."""
        nome = getattr(elemento, "nome", None)
        for d in (e.documentos if e is not None else ()):
            a = d.aplicacao if isinstance(d.aplicacao, dict) else {}
            if a.get("tipo") == tipo and (d.nome == nome or (a.get("dados") or {}).get("nome") == nome):
                return d.id
        return None

    def gravar_detalhe_no_projeto(self, doc) -> str:
        """P.7i: grava o detalhe da aplicação no projeto: o mesmo documento (pelo id) é alterado; um novo entra no
        edifício do pavimento de trabalho, com esse pavimento (D-262). Devolve a mensagem ("" se não gravou)."""
        import copy

        from estructo.desenho import folha as fl
        from estructo.modelo import comandos as cm
        if self.projeto is None or not self.projeto.edificios:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return ""
        dados = doc.aplicacao.get("dados") if isinstance(doc.aplicacao, dict) else None
        nome = dados.get("nome") if isinstance(dados, dict) else None
        if isinstance(nome, str) and nome.strip() and nome != doc.nome:     # o nome do elemento é o do detalhe
            doc = copy.copy(doc)
            doc.nome = nome.strip()
        e = next((x for x in self.projeto.edificios if any(d.id == doc.id for d in x.documentos)), None)
        if e is not None:
            atual = next(d for d in e.documentos if d.id == doc.id)
            campos = {c: copy.deepcopy(getattr(doc, c)) for c in ("nome", "escala", "niveis", "objetos", "aplicacao")
                      if getattr(doc, c) != getattr(atual, c)}
            if not campos:
                return f"{doc.nome}: nada mudou"
            from estructo.desenho import verificacao as vf
            aviso = vf.aviso_de_reedicao(e, doc.id)              # P.7j (DOC-22): verificado ou já emitido
            if aviso and not self._confirmar_reedicao(doc.nome, aviso):
                return ""
            ok = self._executar_dominio(vf.alterar_detalhe(e, doc.id, **campos))
            mensagem = f"{doc.nome} atualizado no projeto" if ok else ""
        else:
            e = self._edificio_de_trabalho() or self.projeto.edificios[0]
            novo = copy.deepcopy(doc)
            novo.pavimento_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else ""
            # P.15a (D-391): o detalhe ajustado na janela da aplicação é trabalho do engenheiro: «Editada», para o
            # Detalhar elementos não o refazer com os dados iniciais
            from estructo.desenho import verificacao as vf
            novo.verificacao = vf.EDITADA
            try:
                ok = self._executar_dominio(fl.documento_no_projeto(e, novo))
            except cm.ComandoRecusado as recusa:
                self.statusBar().showMessage(str(recusa), 5000)
                return ""
            mensagem = f"{doc.nome} gravado no projeto ({e.nome})" if ok else ""
        if mensagem:
            self.statusBar().showMessage(mensagem, 5000)
            self.atualizar_pasta()
        return mensagem

    def perguntar_tipos_detalhar(self) -> tuple | None:
        """P.15a: quais elementos detalhar (todos marcados); None = cancelou."""
        from PySide6.QtWidgets import QDialogButtonBox

        from estructo.aplicacoes import detalhar as dtl
        caixa = QDialog(self)
        caixa.setWindowTitle("Detalhar elementos")
        coluna = QVBoxLayout(caixa)
        coluna.addWidget(QLabel("Gerar os detalhes de armação do edifício pelas aplicações. O detalhe editado ou "
                                "verificado não é sobrescrito."))
        marcas = {}
        for t in dtl.TIPOS:
            marcas[t] = QCheckBox(dtl.ROTULOS[t])
            marcas[t].setChecked(True)
            coluna.addWidget(marcas[t])
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(caixa.accept)
        botoes.rejected.connect(caixa.reject)
        coluna.addWidget(botoes)
        if not caixa.exec():
            return None
        return tuple(t for t in dtl.TIPOS if marcas[t].isChecked())

    def detalhar_elementos(self, tipos=None):
        """P.15a: os detalhes dos elementos do edifício de trabalho pelas aplicações, num comando de domínio (um
        desfazer); devolve o `detalhar.Resultado` (None sem projeto ou cancelado)."""
        from estructo.aplicacoes import detalhar as dtl
        if self.projeto is None or not self.projeto.edificios:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if tipos is None:
            tipos = self.perguntar_tipos_detalhar()
            if not tipos:
                return None
        e = self._edificio_de_trabalho() or self.projeto.edificios[0]
        try:
            res = dtl.detalhar(self.projeto, e, tipos, pilares=self.processamentos_pilares.get(e.id),
                               sapatas=self.processamentos_sapatas.get(e.id),
                               blocos=self.processamentos_blocos.get(e.id))
        except ValueError as erro:
            self.statusBar().showMessage(f"Detalhar elementos: {erro}", 8000)
            return None
        if res.refeitos_emitidos:                 # P.15b (D-391): refazer em folha emitida pede confirmação
            nomes = ", ".join(res.refeitos_emitidos.values())
            if not self.confirmar_detalhar(f"O cálculo mudou {nomes}, que já está(ão) em folha emitida. Refazer? A "
                                           "folha passa a «Atualizar detalhamento». Não: o detalhe fica como está, "
                                           "marcado ⚠."):
                res = dtl.sem_refazer(res, list(res.refeitos_emitidos))
        if not res.diferenca.vazia and not self._executar_dominio(res.diferenca):
            return None
        self.statusBar().showMessage(f"Detalhar elementos: {res.resumo()}", 15000)
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return res

    def confirmar_detalhar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Detalhar elementos", texto) == QMessageBox.StandardButton.Yes

    def refazer_detalhe_pelo_calculo(self, documento_id: str) -> bool:
        """P.15b (D-391): o detalhe volta ao cálculo de agora («Gerada», sem a marca); a edição se perde, por isso
        confirma; em folha emitida, a folha passa a «Atualizar detalhamento»."""
        from estructo.aplicacoes import detalhar as dtl
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return False
        doc = next(d for d in e.documentos if d.id == documento_id)
        try:
            dif = dtl.refazer_pelo_calculo(self.projeto, e, documento_id)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Refazer pelo cálculo: {recusa}", 8000)
            return False
        texto = f"Refazer {doc.nome} pelo cálculo de agora? A edição feita no detalhe se perde."
        if vf.folhas_emitidas_com(e, documento_id):
            texto += " Ele está em folha emitida: a folha passa a «Atualizar detalhamento»."
        if not self.confirmar_detalhar(texto) or not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{doc.nome} refeito pelo cálculo", 5000)
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return True

    def perguntar_tipo_estribo(self, nome: str, atual: str) -> str | None:
        from PySide6.QtWidgets import QInputDialog
        from estructo.modelo.elementos import TIPOS_ESTRIBO_VIGA
        t, ok = QInputDialog.getItem(self, "Tipo de estribo", f"Estribos de {nome}:", list(TIPOS_ESTRIBO_VIGA),
                                     TIPOS_ESTRIBO_VIGA.index(atual) if atual in TIPOS_ESTRIBO_VIGA else 0, False)
        return t if ok else None

    def escolher_tipo_estribo(self, documento_id: str) -> bool:
        """D-413 (pedido do Eng. Rodrigo, 18/11/2026): no detalhe da viga, o tipo do estribo (Automático, Normal,
        Fechado, Aberto, Em C) fica na viga (`Viga.tipo_estribo`, comando `alterar`) e o detalhe é refeito pelo cálculo."""
        from estructo.modelo import comandos as cm
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return False
        doc = next(d for d in e.documentos if d.id == documento_id)
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in e.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            self.statusBar().showMessage("Tipo de estribo: o detalhe não é de uma viga do modelo", 8000)
            return False
        t = self.perguntar_tipo_estribo(viga.nome, viga.tipo_estribo)
        if t is None or t == viga.tipo_estribo:
            return False
        return self.aplicar_tipo_estribo(e, viga, documento_id, t)

    def aplicar_tipo_estribo(self, edificio, viga, documento_id: str, tipo: str) -> bool:
        """Grava o tipo na viga (comando `alterar`) e refaz o detalhe pelo cálculo (D-413)."""
        from estructo.modelo import comandos as cm
        if not self._executar_dominio(cm.alterar(edificio, viga.id, tipo_estribo=tipo)):
            return False
        return self.refazer_detalhe_pelo_calculo(documento_id)

    def _escala_nas_vistas(self, edificio, documento_id: str, antes: int, depois: int) -> None:
        """As vistas do detalhe nas folhas que estavam na escala do documento passam para a escala nova (a vista com
        escala própria, trocada na folha, fica como está)."""
        from estructo.desenho import folha as fo
        for v in [v for v in edificio.vistas_folha if v.documento_id == documento_id and int(v.escala) == int(antes)]:
            self._executar_dominio(fo.alterar_vista(edificio, v.id, escala=int(depois)))

    def abrir_documento_do_projeto(self, edificio, documento_id: str, continuar=None):
        """P.7c: duplo clique numa vista da folha abre o documento numa janela do editor gráfico; OK grava a edição
        no projeto por um comando (desfazer da janela) e as folhas que mostram o documento se redesenham."""
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        doc = next((d for d in edificio.documentos if d.id == documento_id), None)
        if doc is None:
            return None
        from estructo.desenho import verificacao as vf
        janela = JanelaDocumentoProjeto(doc, self, projeto=self.projeto, edificio=edificio)
        if continuar is not None:            # outra planta do pavimento: mesma janela e mesmo zoom (23/11/2026)
            janela.continuar_de(continuar)
        janela.gravar_para_trocar = lambda j: self._gravar_ao_trocar_planta(edificio, j)
        if not janela.exec():
            return janela
        doc = getattr(janela, "original", doc)    # a planta trocada na mesma janela é a que fica (23/11/2026)
        campos = janela.campos_alterados()                         # P.3h: objetos e níveis
        if campos:
            aviso = vf.aviso_de_reedicao(edificio, doc.id)          # P.7j (DOC-22)
            if aviso and not self._confirmar_reedicao(doc.nome, aviso):
                return janela
        if janela.verificar_pedido and doc.verificacao != vf.VERIFICADA:
            campos["verificacao"] = vf.VERIFICADA                     # P.7j (DOC-17): salvar e verificar
        if campos:
            escala_antes = doc.escala
            self._executar_dominio(vf.alterar_detalhe(edificio, doc.id, **campos))
            if "escala" in campos:                  # a escala do detalhe vai para a prancha (23/11/2026 19h26)
                self._escala_nas_vistas(edificio, doc.id, escala_antes, int(campos["escala"]))
            self.redesenhar_folhas()
        seguinte = self._pedido_de_arquivo(edificio, janela, doc.id)    # menu Arquivo do editor (23/11/2026)
        if seguinte is not None:
            return seguinte
        if getattr(janela, "igualar_pedido", False):
            from estructo_ui.folha.editor_documento import tipo_igualavel
            tipo = tipo_igualavel(doc)
            if tipo is not None:
                self.igualar_elementos_similares(edificio, tipo)
        tipo_estribo = getattr(janela, "tipo_estribo_pedido", None)
        if tipo_estribo:                     # janela do estribo (22/11/2026): troca o tipo, refaz e reabre o editor
            viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
            viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
            if viga is not None and self.aplicar_tipo_estribo(edificio, viga, doc.id, tipo_estribo):
                return self.abrir_documento_do_projeto(edificio, doc.id)
        if getattr(janela, "liberar_tqs_pedido", False) and self.liberar_armadura_tqs(edificio, doc):   # T.5N2b
            return self.abrir_documento_do_projeto(edificio, doc.id)
        juntar = getattr(janela, "juntar_pedido", None)
        if juntar and self.aplicar_edicao_armadura(edificio, doc, juntar):    # juntar/agrupar ferros (23/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        furo = getattr(janela, "furo_pedido", None)
        if furo and self.aplicar_furo_da_viga(edificio, doc.id, *furo):   # furo desenhado no editor (22/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        alojamento = getattr(janela, "alojamento_pedido", None)
        if alojamento and self.aplicar_alojamento(edificio, *alojamento):   # «Escolher alojamento» (23/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        grampo = getattr(janela, "grampo_pedido", None)
        if grampo and self.aplicar_grampo(edificio, *grampo):             # «Adicionar grampo» (22/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        corte = getattr(janela, "corte_pedido", None)
        if corte and self.adicionar_corte_na_viga(edificio, doc, corte):    # «Adicionar corte» (23/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        prot = getattr(janela, "protensao_pedido", None)
        if prot and self.aplicar_protensao(edificio, doc, prot):           # aba «Protensão» (W.7, 23/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        if getattr(janela, "diagramas_pedido", False):                     # «Diagramas» da aba Protensão
            viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
            pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
            if pav is not None:
                self.pavimento_atual = pav.id
                self.abrir_diagramas_viga(viga_id)
        secao = janela.secao_pedido() if hasattr(janela, "secao_pedido") and campos else {}
        if secao:                            # ferramentas de seção do pilar gravadas no modelo (22/11/2026)
            self.gravar_secao_editor(edificio, secao)
        planta = getattr(janela, "trocar_planta_pedido", None)
        if planta:                           # seletor de plantas do pavimento no editor de lajes (22/11/2026)
            return self.abrir_documento_do_projeto(edificio, planta, getattr(janela, "vista_ao_trocar", None))
        editado = getattr(janela, "furo_editado_pedido", None)
        if editado and self.alterar_furo_da_viga(edificio, doc.id, *editado):   # «Editar furo» (23/11/2026)
            return self.abrir_documento_do_projeto(edificio, doc.id)
        return janela

    def _gravar_ao_trocar_planta(self, edificio, janela) -> bool:
        """Troca de planta na mesma janela do editor (23/11/2026 19h41): grava a edição da planta atual como o OK faria
        (aviso de reedição, comando de domínio, escala nas vistas, folhas redesenhadas). False = o usuário desistiu."""
        from estructo.desenho import verificacao as vf
        doc = janela.original
        campos = janela.campos_alterados()
        if not campos:
            return True
        aviso = vf.aviso_de_reedicao(edificio, doc.id)
        if aviso and not self._confirmar_reedicao(doc.nome, aviso):
            return False
        escala_antes = doc.escala
        self._executar_dominio(vf.alterar_detalhe(edificio, doc.id, **campos))
        if "escala" in campos:
            self._escala_nas_vistas(edificio, doc.id, escala_antes, int(campos["escala"]))
        self.redesenhar_folhas()
        return True

    def _pedido_de_arquivo(self, edificio, janela, documento_id: str | None):
        """Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): Salvar como (cópia no projeto,
        comando `criar`), Novo (desenho limpo em rascunho), Abrir (outro desenho) e Salvar (grava e reabre). None
        quando não há pedido."""
        from estructo.desenho import arquivo_editor as ae
        from estructo.desenho import documento as dd
        from estructo.modelo import comandos as cm
        destino = getattr(janela, "salvar_como_pedido", None)
        if destino:
            try:
                copia = ae.para_salvar(janela.documento(), copia=True, **destino)
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Salvar como: {erro}", 8000)
                return janela
            if self._executar_dominio(cm.criar(edificio, copia)):
                self.redesenhar_folhas()
                return self.abrir_documento_do_projeto(edificio, copia.id)
            return janela
        novo = getattr(janela, "novo_pedido", None)
        if novo:
            formato, nome, escala = novo
            try:
                return self.abrir_rascunho(edificio, ae.novo_documento(formato, nome, escala))
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Novo desenho: {erro}", 8000)
                return janela
        outro = getattr(janela, "abrir_pedido", None)
        if outro:
            return self.abrir_documento_do_projeto(edificio, outro)
        if getattr(janela, "reabrir_pedido", False) and documento_id:
            return self.abrir_documento_do_projeto(edificio, documento_id)
        return None

    def abrir_rascunho(self, edificio, doc):
        """O desenho novo do menu Arquivo, em rascunho: só entra no projeto (comando `criar`, com desfazer) quando é
        salvo com pavimento e pasta; fechado sem salvar, some."""
        from estructo.desenho import arquivo_editor as ae
        from estructo.desenho import documento as dd
        from estructo.modelo import comandos as cm
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        janela = JanelaDocumentoProjeto(doc, self, projeto=self.projeto, edificio=edificio, rascunho=True)
        if not janela.exec():
            return janela
        salvo_id = None
        destino = janela.salvar_pedido or janela.salvar_como_pedido
        if destino and not janela.descartar_pedido:
            try:
                salvo = ae.para_salvar(janela.documento(), **destino)
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Salvar desenho: {erro}", 8000)
                return janela
            if self._executar_dominio(cm.criar(edificio, salvo)):
                salvo_id = salvo.id
                self.statusBar().showMessage(f"Desenho «{salvo.nome}» salvo no projeto", 8000)
        janela.salvar_como_pedido = None                  # já tratado acima (o rascunho não tem original a copiar)
        if janela.reabrir_pedido and salvo_id and not (janela.novo_pedido or janela.abrir_pedido):
            return self.abrir_documento_do_projeto(edificio, salvo_id)
        seguinte = self._pedido_de_arquivo(edificio, janela, salvo_id)
        return janela if seguinte is None else seguinte

    def lances_do_pilar(self, edificio, pilar) -> list:
        """[(lance_id, rótulo, arranjo atual)] dos lances dimensionados do pilar (o processamento dos pilares; sem ele,
        dimensiona antes, pelo processamento global)."""
        proc = self.processamentos_pilares.get(edificio.id) or self.dimensionar_pilares(mostrar=False)
        pp = proc.pilares.get(pilar.id) if proc is not None else None
        if pp is None:
            return []
        return [(la.lance_id, f"Lance até {la.nivel}", la.resultado.escolha.arranjo) for la in pp.lances
                if la.resultado is not None and not isinstance(la.resultado, Exception)
                and getattr(la.resultado, "escolha", None) is not None]

    def lance_processado(self, edificio, pilar, lance_id: str):
        """O `LanceProcessado` do lance (esforços, seção e solicitações do dimensionamento) para o «Verificar seção» e
        os «Efeitos locais» do editor (22/11/2026); dimensiona antes, pelo processamento global, se ainda não há."""
        proc = self.processamentos_pilares.get(edificio.id) or self.dimensionar_pilares(mostrar=False)
        pp = proc.pilares.get(pilar.id) if proc is not None else None
        if pp is None:
            return None
        return next((la for la in pp.lances if la.lance_id == lance_id), None)

    def alternativas_de_alojamento(self, edificio, pilar, lance_id: str) -> list:
        """Os alojamentos que atendem ao lance (`pilares.alojamento.alternativas`), calculados fora da linha da
        interface com a janela de espera."""
        import time
        from concurrent.futures import ThreadPoolExecutor

        from PySide6.QtWidgets import QApplication, QProgressDialog

        from estructo.pilares import alojamento as al
        from estructo.pilares.opcoes import opcoes_dos_criterios
        proc = self.processamentos_pilares.get(edificio.id)
        if proc is None:
            return []
        crit = getattr(self.projeto, "criterios", ()) or ()

        def opcoes(p, planta):
            return opcoes_dos_criterios(crit, edificio.norma, edificio=edificio.id, pavimento=planta, elemento=p.id)
        planta = lance_id.partition("#")[0]
        espera = QProgressDialog(f"Verificando os alojamentos de {pilar.nome}…", "", 0, 0, self)
        espera.setCancelButton(None)
        espera.setWindowTitle("Escolher alojamento")
        espera.show()
        with ThreadPoolExecutor(1) as ex:
            fut = ex.submit(al.alternativas, edificio, pilar, lance_id, proc.esforcos,
                            opcoes=opcoes(pilar, planta))
            while not fut.done():
                QApplication.processEvents()
                time.sleep(0.02)
        espera.close()
        try:
            return fut.result()
        except ValueError as erro:
            self.statusBar().showMessage(f"Escolher alojamento: {erro}", 8000)
            return []

    def aplicar_alojamento(self, edificio, pilar_id: str, lance_id: str, arranjo: dict) -> bool:
        """«Escolher alojamento» (pedido do Eng. Rodrigo, 23/11/2026): o arranjo escolhido entra no pilar (comando
        `alterar`, com desfazer), os pilares são dimensionados de novo e os detalhes refeitos."""
        from estructo.modelo import comandos as cm
        pilar = next((p for p in edificio.pilares if p.id == pilar_id), None)
        if pilar is None:
            return False
        novos = {**(pilar.alojamentos or {}), lance_id: dict(arranjo)}
        if not self._executar_dominio(cm.alterar(edificio, pilar.id, alojamentos=novos)):
            return False
        if self.dimensionar_pilares(mostrar=False) is None:
            return False
        return self.detalhar_elementos(("pilares",)) is not None

    def gravar_secao_editor(self, edificio, pedido: dict) -> bool:
        """Ferro em corte, barras em círculo e estribo circular do editor (Eng. Rodrigo, 22/11/2026: «sim, faça isso»)
        entram no pilar (comando `alterar`, com desfazer) e são refeitos a cada detalhamento; o desenho já os tem."""
        from estructo.modelo import comandos as cm
        ok = True
        for pid, por_lance in pedido.items():
            pilar = next((p for p in edificio.pilares if p.id == pid), None)
            if pilar is None:
                continue
            novos = {k: [dict(o) for o in v] for k, v in (pilar.secao_editor or {}).items()}
            for lance, ops in por_lance.items():
                novos.setdefault(lance, []).extend(ops)
            ok = bool(self._executar_dominio(cm.alterar(edificio, pilar.id, secao_editor=novos))) and ok
        return ok

    def aplicar_grampo(self, edificio, pilar_id: str, lance_id: str, pedido: dict) -> bool:
        """«Adicionar grampo» (pedido do Eng. Rodrigo, 22/11/2026): em todas as barras menos as de canto
        (`{"todas": True}`) ou o par escolhido à mão (`{"par": ["x" | "y", k]}`) entra no pilar (comando `alterar`, com
        desfazer) e os detalhes dos pilares são refeitos (o grampo não muda o dimensionamento)."""
        from estructo.modelo import comandos as cm
        pilar = next((p for p in edificio.pilares if p.id == pilar_id), None)
        if pilar is None:
            return False
        atual = dict((pilar.grampos_editor or {}).get(lance_id) or {})
        if pedido.get("todas"):
            atual["todas"] = True
        if pedido.get("par"):
            pares = [list(p) for p in atual.get("pares", [])]
            if list(pedido["par"]) not in pares:
                pares.append(list(pedido["par"]))
            atual["pares"] = pares
        novos = {**(pilar.grampos_editor or {}), lance_id: atual}
        if not self._executar_dominio(cm.alterar(edificio, pilar.id, grampos_editor=novos)):
            return False
        return self.detalhar_elementos(("pilares",)) is not None

    def adicionar_corte_na_viga(self, edificio, doc, corte: dict) -> bool:
        """«Adicionar corte» (pedido do Eng. Rodrigo, 23/11/2026): o corte entra na viga (comando `alterar`, com
        desfazer) e o detalhe se refaz pelo cálculo, com o corte ao lado dos existentes."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, cortes_extras=[*viga.cortes_extras, dict(corte)])):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_protensao(self, edificio, doc, acao: dict) -> bool:
        """Aba «Protensão» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): a ação do editor de cabos vira
        os campos da viga (`protensao.editor.campos_da_acao`: ajustes do detalhe ou edições do cabo médio, que valem
        no cálculo), gravados pelo comando `alterar` (desfazer); o detalhe se refaz pelo cálculo."""
        from estructo.modelo import comandos as cm
        from estructo.protensao import editor as ped
        from estructo.protensao import processamento as ppr
        from estructo.vigas import processamento as pr
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
        if pav is None:
            return False
        viga = next(v for v in pav.vigas if v.id == viga_id)
        vp = None
        if acao.get("tipo") not in ("cabo", "restaurar_cabo", "restaurar_detalhe"):
            try:                  # o detalhe dos cabos de agora (o cabo pode ter sido editado depois do cache)
                proc = pr.processar_pavimento(self.projeto, edificio, pav.id)
                ppr.processar_protendidas(self.projeto, edificio, proc, vigas=[viga_id])
                vp = proc.vigas.get(viga_id)
            except Exception as erro:                       # noqa: BLE001 (grelha que não monta)
                self.statusBar().showMessage(f"Protensão: {str(erro)[:160]}", 8000)
                return False
            if vp is None or vp.protensao is None:
                self.statusBar().showMessage(f"Protensão: {viga.nome} sem cálculo de protensão", 8000)
                return False
        try:
            campos = ped.campos_da_acao(viga, vp, acao)
        except ValueError as erro:
            self.statusBar().showMessage(f"Protensão: {erro}", 8000)
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, **campos)):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def gravar_cabo_da_viga(self, edificio, viga, edicoes) -> bool:
        """«Gravar cabo na viga» dos Diagramas da viga protendida (W.8): as edições do cabo médio entram na viga
        (comando `alterar`, com desfazer); o detalhe dela se refaz pelo cálculo, se já existe."""
        from estructo.modelo import comandos as cm
        if not self._executar_dominio(cm.alterar(edificio, viga.id, cabo_edicoes=[list(x) for x in edicoes])):
            return False
        doc = next((d for d in edificio.documentos if isinstance(d.aplicacao, dict)
                    and d.aplicacao.get("viga_id") == viga.id and d.tipo == "armadura_viga"), None)
        if doc is not None:
            self.refazer_detalhe_pelo_calculo(doc.id)
        return True

    def liberar_armadura_tqs(self, edificio, doc) -> bool:
        """«Liberar armadura do TQS» do editor (T.5N2b, 24/11/2026): apaga a armadura importada da viga (comando
        `alterar`, com desfazer) e refaz o detalhe pelo cálculo do Estructo."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None or not viga.armadura_tqs:
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, armadura_tqs={})):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_edicao_armadura(self, edificio, doc, edicao: dict) -> bool:
        """«Juntar ferros»/«Agrupar» do editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026): a edição entra
        na viga (comando `alterar`, com desfazer) e o detalhe é refeito pelo cálculo com ela."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id,
                                                 edicoes_armadura=[*viga.edicoes_armadura, edicao])):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_furo_da_viga(self, edificio, documento_id: str, furo, pavimento_id: str) -> bool:
        """Furo inserido no editor de armaduras da viga (pedido do Eng. Rodrigo, 22/11/2026): cria o furo na viga
        (comando `criar`, com desfazer; `em_planta` diz se aparece na planta do modelador) e refaz o detalhe pelo
        cálculo, que passa a considerar o furo."""
        from estructo.modelo import comandos as cm
        try:
            dif = cm.criar(edificio, furo, pavimento_id)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Inserir furo: {recusa}", 8000)
            return False
        if not self._executar_dominio(dif):
            return False
        if not self.refazer_detalhe_pelo_calculo(documento_id):
            return False
        self._avisar_furo(edificio, furo)
        return True

    def alterar_furo_da_viga(self, edificio, documento_id: str, furo_id: str, campos: dict) -> bool:
        """«Editar furo» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): comando `alterar` no furo (com
        desfazer), detalhe refeito pelo cálculo e o aviso se o furo ficou inadequado."""
        from estructo.modelo import comandos as cm
        try:
            dif = cm.alterar(edificio, furo_id, **campos)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Editar furo: {recusa}", 8000)
            return False
        if not self._executar_dominio(dif) or not self.refazer_detalhe_pelo_calculo(documento_id):
            return False
        furo = next((f for p in edificio.pavimentos for f in getattr(p, "furos_viga", []) if f.id == furo_id), None)
        if furo is not None:
            self._avisar_furo(edificio, furo)
        return True

    def verificacao_do_furo(self, edificio, viga_id: str, nome_furo: str):
        """(atende, linhas) do «Verificar furo» (pedido do Eng. Rodrigo, 23/11/2026), pelo processamento global das
        vigas (janela de andamento); None se a viga não fecha."""
        from estructo import execucao_global as eg
        from estructo.vigas import furos as fur
        pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
        if pav is None or self.processar_global(eg.DIMENSIONAR["vigas"], "Verificar furo", edificio) is None:
            return None
        proc = self.processamentos_vigas.get(pav.id)
        vp = proc.vigas.get(viga_id) if proc is not None else None
        if vp is None or not vp.ok:
            return None
        v = next((x for x in vp.dimensionamento.furos if x.furo.nome == nome_furo), None)
        return None if v is None else fur.relatorio(v)

    def _avisar_furo(self, edificio, furo) -> None:
        """Furo inadequado (pedido do Eng. Rodrigo, 23/11/2026: grande, cortando armadura, junto do cobrimento, na zona
        comprimida): o relatório da verificação vai para a tela."""
        r = self.verificacao_do_furo(edificio, furo.viga_id, furo.nome)
        if r is not None and not r[0]:
            self.avisar_furo(f"Furo {furo.nome} inadequado", r[1])

    def avisar_furo(self, titulo: str, linhas) -> None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(self, titulo, "\n".join(linhas))

    def igualar_elementos_similares(self, edificio, tipo: str):
        """Pedido do Eng. Rodrigo (21/11/2026): o botão «Igualar elementos similares» do editor de armaduras. Iguala os
        elementos de `tipo` («blocos», «sapatas», «pilares») com a mesma geometria e armação, até 5 por grupo (comando
        de domínio, com desfazer), e refaz os detalhes desse tipo (os igualados com a tarja). Devolve o
        `detalhar.Resultado` (None se nada mudou ou não deu)."""
        from estructo.aplicacoes import detalhar as dtl
        from estructo.aplicacoes import igualar as ig
        procs = {"pilares": self.processamentos_pilares.get(edificio.id),
                 "sapatas": self.processamentos_sapatas.get(edificio.id),
                 "blocos": self.processamentos_blocos.get(edificio.id)}
        try:
            dif = ig.diferenca(self.projeto, edificio, tipo, procs[tipo])
        except ValueError as erro:
            self.statusBar().showMessage(f"Igualar elementos similares: {erro}", 8000)
            return None
        if dif.vazia:
            self.statusBar().showMessage("Igualar elementos similares: nenhum elemento similar a igualar", 8000)
            return None
        if not self._executar_dominio(dif):
            return None
        return self.detalhar_elementos((tipo,))

    def memorial_detalhado(self, documento_ids, caminho: str | None = None) -> list | None:
        """P.9d: o memorial detalhado dos detalhes escolhidos, em PDF (sem `caminho`, pergunta onde gravar). Não entra
        na lista de emissão nem gera revisão."""
        from datetime import date

        from estructo.desenho import emitir as emt
        ids = [i for i in documento_ids if i]
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id in ids for d in x.documentos)), None)
        if e is None:
            return None
        if caminho is None:
            from PySide6.QtWidgets import QFileDialog
            caminho, _ = QFileDialog.getSaveFileName(self, "Memorial detalhado", "Memorial detalhado.pdf",
                                                     "PDF (*.pdf)")
            if not caminho:
                return None
        avisos = emt.memorial_da_selecao(self.projeto, e, ids, caminho, date.today().strftime("%d/%m/%Y"))
        gravou = not any(a.startswith("Nenhum elemento") for a in avisos)
        self.statusBar().showMessage((f"Memorial detalhado gravado em {caminho}" if gravou else avisos[-1])
                                     + (f"; {len(avisos)} aviso(s)" if gravou and avisos else ""), 8000)
        return avisos

    def verificar_detalhe(self, documento_id: str) -> bool:
        """P.7j (DOC-17): marca o detalhe como verificado e detalhado (menu do detalhe na pasta ou o editor). Não mexe
        no desenho, por isso não marca folha para atualizar."""
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        e = next((x for x in (self.projeto.edificios if self.projeto else []) if any(d.id == documento_id
                                                                                       for d in x.documentos)), None)
        if e is None:
            return False
        try:
            ok = self._executar_dominio(vf.verificar(e, documento_id))
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(str(recusa), 5000)
            return False
        if ok:
            nome = next(d.nome for d in e.documentos if d.id == documento_id)
            self.statusBar().showMessage(f"{nome} verificado", 5000)
        return ok

    def _confirmar_reedicao(self, nome: str, aviso: str) -> bool:
        """DOC-22: a caixa que avisa, ao salvar, que o detalhe já foi verificado ou emitido."""
        resposta = QMessageBox.question(self, f"Salvar {nome}", f"{aviso}\n\nSalvar a edição?")
        return resposta == QMessageBox.StandardButton.Yes

    def redesenhar_folhas(self) -> None:
        from estructo_ui.folha.vista_folha import AbaFolha
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, AbaFolha):
                aba.vista.redesenhar()

    def fechar_editor(self, indice: int) -> None:
        if indice > 0:
            editor = self.abas_centrais.widget(indice)
            if isinstance(editor, EditorEmConstrucao) and not self._pode_sair_do_modelador():
                return
            self.abas_centrais.removeTab(indice)
            if isinstance(editor, EditorEmConstrucao):
                editor.fechar_vistas3d()
            editor.deleteLater()

    def _pode_sair_do_modelador(self) -> bool:
        """J.23 (pedido de 11/11/2026 22h33): sair do modelador com alterações pergunta se salva. Salvar grava (pede o
        arquivo se for o primeiro); Fechar sem salvar só fecha (as alterações continuam no projeto aberto); Cancelar
        fica no modelador."""
        if not self.ha_alteracoes():
            return True
        resposta = self._perguntar_sair_do_modelador()
        if resposta == "salvar":
            return self.salvar_projeto()
        return resposta == "fechar"

    def _perguntar_sair_do_modelador(self) -> str:
        """"salvar", "fechar" (sem salvar) ou "cancelar"."""
        caixa = QMessageBox(QMessageBox.Icon.Question, "Sair do modelador",
                            f"Salvar as alterações em '{self.nome_do_projeto()}' antes de sair do modelador?",
                            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel, self)
        caixa.setObjectName("caixaSairModelador")
        sem_salvar = caixa.addButton("Fechar sem salvar", QMessageBox.ButtonRole.DestructiveRole)
        caixa.setDefaultButton(QMessageBox.StandardButton.Save)
        caixa.exec()
        if caixa.clickedButton() is sem_salvar:
            return "fechar"
        if caixa.standardButton(caixa.clickedButton()) == QMessageBox.StandardButton.Save:
            return "salvar"
        return "cancelar"

    def no_editor(self) -> bool:
        return self.abas_centrais.currentIndex() > 0

    def _aplicar_perfil_de_area(self) -> None:
        """Perfil de área de trabalho: no Início, Itens da pasta e barra de estado de navegação;
        no editor, Propriedades e a barra de estado de desenho (decisões 3 e 5 do estudo)."""
        editor = self.no_editor()
        self.painel_itens.setVisible(not editor)
        self.painel_propriedades.setVisible(editor)
        if editor and not getattr(self, "_perfil_editor", False):
            # D.2R: ao entrar no modelador, Propriedades na proporção do Revit (≈ 13 % da tela); o painel Edifícios
            # começa recolhido numa faixa fina (Eng. Rodrigo, 09/11/2026: mais área útil)
            self.resizeDocks([self.painel_propriedades], [250], Qt.Orientation.Horizontal)
            self.recolher_painel_projeto()
        elif not editor and getattr(self, "_perfil_editor", False) and self.painel_projeto_recolhido:
            self.expandir_painel_projeto()                      # fora do modelador, a árvore volta inteira
        self._perfil_editor = editor
        from estructo_ui.folha.vista_folha import AbaFolha
        aba = self.abas_centrais.currentWidget()
        if isinstance(aba, AbaFolha):
            self.propriedades_da_folha(aba)
        elif getattr(getattr(self, "inspector", None), "painel_externo", None) is not None:
            self.inspector.limpar()
        self._navegacao_visivel = not editor
        self._mostrar_estado_navegacao(self.statusBar().currentMessage())
        for w in self._estado_de_editor:
            w.setVisible(editor)
        self._atualizar_estado_navegacao()

    def _atualizar_estado_navegacao(self) -> None:
        alvo = self.vista_principal.alvo
        if self.projeto is None or alvo is None:
            self.estado_navegacao.setText("")
            return
        partes = alvo.local.split(" › ") if alvo.local else []
        rotulo = "Obra" if partes == [self._rotulos.get("")] else "Edifício"
        texto = f"{rotulo}: {partes[0]}" if partes else ""
        if len(partes) > 1:
            texto += f"   Pavimento: {partes[1]}"
        self.estado_navegacao.setText(f"{texto}   Item: {alvo.titulo}".strip())

    def _atualizar_no_criterios(self) -> None:
        no = self.nos["Critérios"]
        no.removeRows(0, no.rowCount())
        n = len(self.projeto.criterios) if self.projeto else 0
        no.setText(f"Critérios ({n} sobrescrita{'s' if n != 1 else ''})" if n else "Critérios")
        if self.projeto is None:
            return
        item = QStandardItem(icone("info"), "Durabilidade e incêndio")
        item.setData(("durabilidade",))
        no.appendRow(item)

    def _atualizar_no_materiais(self) -> None:
        no = self.nos["Materiais"]
        no.removeRows(0, no.rowCount())
        for m in (self.projeto.materiais if self.projeto else []):
            item = QStandardItem(icone("materiais"), m.nome)
            item.setData(("material", m.id))
            no.appendRow(item)
        no = self.nos["Seções"]
        no.removeRows(0, no.rowCount())
        for s in (self.projeto.secoes if self.projeto else []):
            item = QStandardItem(icone("viga"), s.nome)
            item.setData(("secao", s.id))
            no.appendRow(item)

    def _ao_clicar_duas_vezes(self, indice) -> None:
        item = self.modelo_arvore.itemFromIndex(indice)
        dado = item.data() if item is not None else None
        if item is self.nos["Edifícios"]:
            self.editar_edificio()
        elif item is self.nos["Materiais"] or (isinstance(dado, tuple) and dado[0] == "material"):
            self.editar_materiais()
        elif item is self.nos["Seções"] or (isinstance(dado, tuple) and dado[0] == "secao"):
            self.editar_secoes()
        elif item is self.nos["Critérios"]:
            self.editar_criterios()
        elif dado == ("durabilidade",):
            self.editar_durabilidade()
        elif isinstance(dado, tuple) and dado[0] == "pavimento":
            self.abrir_modelador(dado)
        elif isinstance(dado, tuple) and dado[0] == "edificio":
            self.editar_edificio(dado[1])
        elif isinstance(dado, tuple) and dado[0] == "grupo" and dado[-1] == "dados":
            self.editar_edificio(dado[1])
        elif isinstance(dado, tuple) and dado[0] == "grupo" and dado[-1] == "criterios_pavimento":
            self.editar_criterios()
        elif isinstance(dado, tuple) and dado[0] in ("grupo", "pasta_edificio"):
            self.abrir_editor(alvo_do_item(dado, self._rotulos))

    # --- botão direito no edifício da árvore (pedido do Eng. Rodrigo, 21/11/2026) --------------------------------
    ACOES_EDIFICIO = ("Duplicar edifício", "Editar edifício", "Renomear edifício", "Apagar edifício")
    # variantes (pedido de 21/11/2026): o menu da variante troca «Duplicar» pelas ações dela
    ACOES_VARIANTE = ("Comparar com o principal", "Tornar principal", "Editar edifício", "Renomear edifício",
                      "Apagar edifício")
    ICONES_ACOES = {"Duplicar edifício": "copiar", "Editar edifício": "editar_edificio", "Renomear edifício": "texto",
                    "Apagar edifício": "apagar", "Comparar com o principal": "colisoes",
                    "Tornar principal": "edificio"}

    def _menu_da_arvore(self, posicao) -> None:
        from PySide6.QtWidgets import QMenu
        item = self.modelo_arvore.itemFromIndex(self.arvore.indexAt(posicao))
        dado = item.data() if item is not None else None
        if item is self.item_projeto and self.projeto is not None:   # pedido de 23/11/2026: o nó do projeto
            menu = QMenu(self.arvore)
            acao = menu.addAction(icone("fechar"), "Fechar projeto")
            acao.setObjectName("menuFecharProjeto")
            acao.triggered.connect(lambda *_: self.fechar_projeto())
            menu.exec(self.arvore.viewport().mapToGlobal(posicao))
            return
        if not (isinstance(dado, tuple) and dado[0] == "edificio"):
            return
        menu = QMenu(self.arvore)
        e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
        acoes = self.ACOES_VARIANTE if e is not None and e.variante_de else self.ACOES_EDIFICIO
        for rotulo in acoes:
            acao = menu.addAction(icone(self.ICONES_ACOES[rotulo]), rotulo)
            acao.triggered.connect(lambda *_, r=rotulo, i=dado[1]: self.acao_no_edificio(r, i))
        menu.exec(self.arvore.viewport().mapToGlobal(posicao))

    def pedir_nome_edificio(self, edificio) -> str | None:
        """Gancho dos testes: o nome novo (janela com «Sugerir nome padrão») ou None."""
        from estructo_ui.janelas.edificio import DialogoRenomearEdificio
        dialogo = DialogoRenomearEdificio(self.projeto, edificio, self)
        return dialogo.nome_escolhido() if dialogo.exec() else None

    def pedir_modo_duplicar(self, edificio) -> tuple[str, str] | None:
        """Gancho dos testes: ("variante", descrição), ("novo", "") ou None (cancelado)."""
        from estructo_ui.janelas.edificio import DialogoDuplicarEdificio
        dialogo = DialogoDuplicarEdificio(edificio, self)
        return dialogo.escolha() if dialogo.exec() else None

    def mostrar_comparacao(self, variante) -> list[str]:
        """Abre a comparação com o principal e devolve as diferenças (os testes trocam por um gancho sem janela)."""
        from estructo_ui.janelas.edificio import DialogoCompararVariante
        dialogo = DialogoCompararVariante(self.projeto, variante, self)
        dialogo.exec()
        return dialogo.diferencas

    def confirmar_apagar_edificio(self, edificio) -> bool:
        """Gancho dos testes: confirmação antes de apagar."""
        resposta = QMessageBox.question(
            self, "Apagar edifício", f"Apagar {edificio.nome} com as plantas, as folhas e os critérios dele?\n"
            "Ctrl+Z na aba Projeto (configurações) desfaz.")
        return resposta == QMessageBox.StandardButton.Yes

    def acao_no_edificio(self, acao: str, edificio_id: str) -> bool:
        from estructo_ui.janelas import edificio as jed
        e = next((x for x in self.projeto.edificios if x.id == edificio_id), None) if self.projeto else None
        if e is None:
            return False
        if acao == "Editar edifício":
            self.editar_edificio(e.id)
            return True
        if acao == "Duplicar edifício":
            modo = self.pedir_modo_duplicar(e)
            if modo is None:
                return False
            if modo[0] == "variante":
                autor = self.projeto.obra.autores[0].split("|")[0].strip() if self.projeto.obra.autores else ""
                self._configurar(jed.criar_variante(self.projeto, e, modo[1], date.today().strftime("%d/%m/%Y"),
                                                    autor))
            else:
                self._configurar(jed.duplicar(self.projeto, e))
            self.statusBar().showMessage(f"{self.projeto.edificios[-1].nome} criado", 4000)
            return True
        if acao == "Comparar com o principal" and e.variante_de:
            self.mostrar_comparacao(e)
            return True
        if acao == "Tornar principal" and e.variante_de:
            self._configurar(jed.tornar_principal(self.projeto, e))
            self.statusBar().showMessage(f"{e.nome} é o principal", 4000)
            return True
        if acao == "Renomear edifício":
            nome = self.pedir_nome_edificio(e)
            if nome and nome != e.nome:
                self._configurar(jed.RenomearEdificio(self.projeto, e, nome))
                return True
            return False
        if acao == "Apagar edifício" and self.confirmar_apagar_edificio(e):
            self._configurar(jed.apagar(self.projeto, e))
            self.statusBar().showMessage(f"{e.nome} apagado", 4000)
            return True
        return False

    def editar_edificio(self, edificio_id: str | None = None, aba: str | None = None) -> None:
        """Abre Edifício e pavimentos (C.3). Sem edifício no projeto, cria o primeiro."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        if not self.projeto.edificios:
            from estructo.modelo import adicionar_edificio, edificio_padrao
            adicionar_edificio(self.projeto, edificio_padrao(self.projeto), date.today().strftime("%d/%m/%Y"))
            self.pilha_configuracoes.resetClean()
        alvo = next((e for e in self.projeto.edificios if e.id == edificio_id), self.projeto.edificios[0])
        janela = JanelaEdificio(alvo, self, self.projeto)
        if aba:
            indice = next((k for k in range(janela.abas.count()) if janela.abas.tabText(k) == aba), -1)
            if indice >= 0:
                janela.abas.setCurrentIndex(indice)
        if janela.exec():
            self._configurar(SubstituirEdificio(self.projeto, alvo, janela.edificio()))
            self._aplicar_obra(janela)

    def abrir_calculadora_viga(self) -> None:
        """V.13b (D-289): calculadora de viga isolada (seção e esforços na seção), sem projeto aberto também; janela não
        modal, uma só."""
        from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
        janela = getattr(self, "_calculadora_viga", None)
        if janela is None:
            janela = self._calculadora_viga = vigiar_verificacao(JanelaCalculadoraViga(self))
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def abrir_calculadora_pilar(self) -> None:
        """U.12e: calculadora de pilar isolado (lance retangular e uma combinação de ELU); janela não modal, uma só."""
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        janela = getattr(self, "_calculadora_pilar", None)
        if janela is None:
            janela = self._calculadora_pilar = vigiar_verificacao(JanelaCalculadoraPilar(self))
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def abrir_secao_obliqua(self) -> None:
        """U.12f1: seção avulsa à flexão composta oblíqua (retangular ou circular); janela não modal, uma só."""
        from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
        janela = getattr(self, "_secao_obliqua", None)
        if janela is None:
            janela = self._secao_obliqua = vigiar_verificacao(JanelaSecaoObliqua(self))
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def editar_unidades(self) -> None:
        """Unidades do projeto por categoria, com casas decimais (D.2G)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.unidades import JanelaUnidades, SubstituirUnidades
        janela = JanelaUnidades(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirUnidades(self.projeto, *janela.resultado()))

    def _templates_recentes(self) -> list[str]:
        valor = self.configuracoes.value("templates/recentes", [])
        return [str(v) for v in (valor if isinstance(valor, list) else [valor] if valor else [])]

    def _lembrar_template(self, caminho: str) -> None:
        lista = [caminho] + [c for c in self._templates_recentes() if c != caminho]
        self.configuracoes.setValue("templates/recentes", lista[:10])

    def novo_edificio(self) -> None:
        """Novo edifício (07/11/2026): primeiro a escolha do template e do que criar (edifício ou
        template de edifício), como o Novo projeto do Revit; depois os Dados do edifício."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo.modelo import edificio_padrao
        from estructo_ui.janelas.novo_edificio import DialogoNovoEdificio
        escolha = DialogoNovoEdificio(self.preferencias.pasta_bibliotecas, self._templates_recentes(), self)
        if not escolha.exec():
            return
        nomes = {e.nome for e in self.projeto.edificios}
        n = len(self.projeto.edificios) + 1
        while f"Edifício {n}" in nomes:
            n += 1
        novo = edificio_padrao(self.projeto, f"Edifício {n}")
        novo.estilos_anotacao = self.padrao_estilos_anotacao()   # pedido de 11/11/2026 09h20: o padrão do usuário
        janela = JanelaEdificio(novo, self, self.projeto)
        template = escolha.template_escolhido()
        if template and janela.carregar_template(template):
            self._lembrar_template(template)
        if escolha.criar_template():
            janela.setWindowTitle("Novo template de edifício — Dados do edifício")
            janela.barra.botao_aplicar.setText("Salvar template…")
            janela.barra.botao_aplicar.setEnabled(True)
            if janela.exec() and janela.salvar_template():
                self.lista_comandos.addItem("Template de edifício salvo")
            return
        janela.setWindowTitle("Novo edifício — Dados do edifício")
        janela.barra.botao_aplicar.setText("Criar edifício")
        if janela.exec():
            self._configurar(AdicionarEdificio(self.projeto, janela.edificio(), janela.criterios_template,
                                                       date.today().strftime("%d/%m/%Y")))
            self._aplicar_obra(janela)

    def _aplicar_obra(self, janela) -> None:
        """Pedido de 21/11/2026: obra, cliente, autores e local editados nos Dados do edifício (configuração do
        projeto, fora do Ctrl+Z do modelo, como no painel do projeto)."""
        from estructo_ui.janelas.edificio import AlterarObra
        nova = janela.obra()
        if nova is not None:
            self._configurar(AlterarObra(self.projeto, nova))

    def editar_materiais(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaMateriais(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirMateriais(self.projeto, janela.materiais()))

    def editar_secoes(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaSecoes(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirSecoes(self.projeto, janela.secoes))

    def editar_criterios(self, assunto: str = "", chaves: tuple[str, ...] = (), so_alterados: bool = False) -> None:
        """Central de critérios; pelo ⚙ de um grupo, já filtrada nos critérios dele (D.2B.4)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaCriterios(self.projeto, self, assunto=assunto, chaves=tuple(chaves), so_alterados=so_alterados)
        janela.redefinirPadraoApp.connect(lambda: self.redefinir_padrao_do_aplicativo())
        if janela.exec():
            self._configurar(SubstituirCriterios(self.projeto, janela.criterios(), janela.norma.currentText()))

    # --- funcionalidades (D.2B.6) ------------------------------------------------------------
    def editar_funcionalidades(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaFuncionalidades(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirFuncionalidades(self.projeto, janela.funcionalidades()))

    def _confirmar_ativacao(self, nome: str, rotulo: str) -> bool:
        resposta = QMessageBox.question(
            self, "Funcionalidade desligada",
            f"{rotulo} faz parte de {nome}, que está desligada neste projeto.\n\nLigar {nome} agora?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
        return resposta == QMessageBox.StandardButton.Yes

    def oferecer_funcionalidade(self, id_comando: str) -> None:
        """Comando de funcionalidade desligada (busca ou atalho): oferece ligar e então executa."""
        comando = self.registro.obter(id_comando)
        nome = fn.nome(comando.funcionalidade)
        if self.projeto is None or not self._confirmar_ativacao(nome, comando.rotulo):
            self.statusBar().showMessage(f"{comando.rotulo}: {nome} está desligada neste projeto", 5000)
            return
        self._configurar(SubstituirFuncionalidades(
            self.projeto, list(self.projeto.funcionalidades) + [comando.funcionalidade]))
        self.registro.executar(id_comando)

    # --- configurações e recuperação (D.1) -------------------------------------------------
    def abrir_sobre(self, desde: str = "") -> None:
        """Arquivo › Sobre o Estructo: versão e novidades (14/11/2026)."""
        from estructo_ui.janelas.sobre import JanelaSobre
        novidades = versao_programa.novidades(desde=desde) if desde else None
        self.janela_sobre = JanelaSobre(self, novidades=novidades, desde=desde)
        self.janela_sobre.open()

    def _clicar_versao(self) -> None:
        """Botão da versão na barra superior: abre o Sobre (com as novidades desde a versão anterior, depois de uma
        atualização) e volta a mostrar só o número."""
        desde, self._versao_anterior = getattr(self, "_versao_anterior", ""), ""
        self.abrir_sobre(desde)
        self._mostrar_versao_na_barra()

    def _avisar_atualizacao(self) -> None:
        """Na primeira abertura depois de uma atualização, a lista de comandos e a barra de estado dizem de que
        versão para qual o programa foi e quantas atualizações entraram (Arquivo › Sobre mostra quais)."""
        atual = versao_programa.atual().numero
        anterior = str(self.configuracoes.value("versao/ultima_aberta", "") or "")
        self._versao_anterior = ""
        if versao_programa.chave(atual) is None:
            self._mostrar_versao_na_barra()
            return                        # sem contagem (sem git ou clone raso): nada a comparar nem guardar
        self.configuracoes.setValue("versao/ultima_aberta", atual)
        self._versao_anterior = anterior if versao_programa.mais_nova(atual, anterior) else ""
        if self._versao_anterior:
            n = versao_programa.chave(atual)[2] - versao_programa.chave(anterior)[2]
            texto = (f"Estructo atualizado: {anterior} → {atual} ({n} atualizaç{'ão' if n == 1 else 'ões'}). "
                     "Arquivo › Sobre o Estructo mostra as novidades.")
            self.lista_comandos.addItem(texto)
        self._mostrar_versao_na_barra()

    def _mostrar_versao_na_barra(self) -> None:
        botao = self.barra_topo.versao
        atual = versao_programa.atual().numero
        novidade = bool(getattr(self, "_versao_anterior", ""))
        botao.setText(f"{atual} • novidades" if novidade else atual)
        botao.setToolTip(f"Atualizado de {self._versao_anterior} para {atual}: clique para ver o que mudou"
                         if novidade else f"Estructo {atual}: versão e novidades")
        botao.setProperty("novidade", novidade)
        botao.style().unpolish(botao)
        botao.style().polish(botao)

    def abrir_configuracoes(self) -> None:
        janela = JanelaConfiguracoes(self.preferencias, self.registro, self)
        if janela.exec():
            janela.aplicar_atalhos()
            antes = self.preferencias
            self.preferencias = janela.preferencias()
            self.vista_principal.definir_fundo_escuro(self.preferencias.vista_escura)
            pref.gravar(self.configuracoes, self.preferencias)
            self._aplicar_opcoes_ia(antes, self.preferencias)
            self._configurar_recuperacao()
            self.statusBar().showMessage("Configurações gravadas", 4000)

    def editar_tabela_cargas(self) -> None:
        """Biblioteca de cargas do escritório (D.2C), gravada por usuário como as camadas."""
        perfil = self.projeto.perfil_unidades if self.projeto else self.preferencias.perfil_unidades
        janela = JanelaTabelaCargas(pref.ler_biblioteca_cargas(self.configuracoes), perfil, self,
                                    pasta=self.preferencias.pasta_bibliotecas)
        if janela.exec() and janela.alterado:
            pref.gravar_biblioteca_cargas(self.configuracoes, janela.biblioteca)
            self.statusBar().showMessage("Tabela de cargas gravada", 4000)

    def editar_casos_carga(self) -> bool:
        """D-460: casos de carga do edifício de trabalho; OK troca o edifício pelo `SubstituirEdificio`, como a janela
        Edifício e pavimentos (configuração, fora do Ctrl+Z da planta)."""
        import copy as _copy
        from estructo_ui.janelas.casos_carga import JanelaCasosCarga
        from estructo_ui.janelas.edificio import SubstituirEdificio
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Casos de carga: abra um projeto com edifício", 5000)
            return False
        janela = JanelaCasosCarga(e, self)
        if not self.abrir_janela_casos(janela):
            return False
        casos = janela.casos()
        if [(c.nome, c.natureza, c.descricao, c.id) for c in casos] == [
                (c.nome, c.natureza, c.descricao, c.id) for c in e.casos_carga]:
            return True
        novo = _copy.deepcopy(e)
        novo.casos_carga = casos
        self._configurar(SubstituirEdificio(self.projeto, e, novo))
        self.statusBar().showMessage(f"Casos de carga: {len(casos)} do usuário além dos padrões", 4000)
        return True

    def abrir_janela_casos(self, janela) -> bool:
        """Gancho para os testes: a janela dos casos de carga; True se aceita."""
        return bool(janela.exec())

    def editar_camadas(self) -> None:
        """Tabelas de conversão de camadas do escritório (D.2), gravadas por usuário."""
        janela = JanelaCamadas(pref.ler_tabelas_camadas(self.configuracoes), self)
        if janela.exec():
            pref.gravar_tabelas_camadas(self.configuracoes, janela.tabelas)
            self.statusBar().showMessage("Tabelas de camadas gravadas", 4000)

    def _configurar_recuperacao(self) -> None:
        self.temporizador_recuperacao.stop()
        if self.preferencias.recuperacao:
            self.temporizador_recuperacao.start(self.preferencias.intervalo_recuperacao * 60_000)
        self.temporizador_salvamento.stop()
        if self.preferencias.salvamento_automatico:
            self.temporizador_salvamento.start(self.preferencias.intervalo_salvamento * 60_000)

    def salvar_automatico(self) -> Path | None:
        """J.23 (pedido de 11/11/2026 22h32): grava o projeto alterado no próprio arquivo, guardando antes o arquivo
        anterior como versão numerada (Obra.0001.estr…). Projeto sem arquivo fica com a cópia de recuperação; com um
        comando em curso (lançando, movendo), espera o próximo intervalo. Devolve a versão guardada, se houve."""
        from estructo_ui import versoes as ver
        if (self.projeto is None or self.caminho_projeto is None or not self.ha_alteracoes()
                or not self.preferencias.salvamento_automatico or self.barra_opcoes.comando
                or any(p.comando is not None for p in self._plantas())):
            return None
        try:
            versao = ver.guardar_versao(self.caminho_projeto, self.preferencias.versoes_salvamento)
        except OSError as erro:
            self.statusBar().showMessage(f"Salvamento automático: a versão anterior não foi guardada ({erro})", 8000)
            return None
        if not self.salvar_projeto(silencioso=True):      # erro vai à barra de estado, sem caixa a cada intervalo
            return None
        self.statusBar().showMessage(f"Salvo automaticamente: {self.caminho_projeto}"
                                     + (f" (anterior em {Path(versao).name})" if versao else ""), 5000)
        return versao

    def caminho_recuperacao(self) -> Path:
        nome = (self.projeto.obra.nome if self.projeto else "") or "sem-nome"
        seguro = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in nome).strip() or "sem-nome"
        return Path(self.preferencias.pasta_recuperacao_efetiva()) / f"{seguro}.recuperacao{arquivo_provisorio.EXTENSAO}"

    def salvar_recuperacao(self) -> Path | None:
        """Cópia do projeto com alterações não salvas; não mexe no arquivo do usuário."""
        if not self.ha_alteracoes() or not self.preferencias.recuperacao:
            return None
        destino = self.caminho_recuperacao()
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            arquivo_provisorio.salvar(self.projeto, destino)
        except (OSError, ValueError) as erro:
            self.statusBar().showMessage(f"Recuperação automática falhou: {erro}", 8000)
            return None
        self.statusBar().showMessage(f"Cópia de recuperação: {destino}", 4000)
        return destino

    def arquivos_de_recuperacao(self) -> list[Path]:
        pasta = Path(self.preferencias.pasta_recuperacao_efetiva())
        return sorted(pasta.glob(f"*.recuperacao{arquivo_provisorio.EXTENSAO}")) if pasta.is_dir() else []

    def _avisar_recuperacao(self) -> None:
        copias = self.arquivos_de_recuperacao()
        if copias:
            self.lista_ocorrencias.addItem(
                f"Há {len(copias)} cópia(s) de recuperação em {copias[0].parent}. Abra com Projeto › Abrir.")
            self.statusBar().showMessage(f"Cópias de recuperação encontradas: {len(copias)}", 10000)

    def _apagar_recuperacao(self) -> None:
        try:
            self.caminho_recuperacao().unlink(missing_ok=True)
        except OSError:
            pass

    def salvar_biblioteca(self, caminho: str | None = None) -> bool:
        """Grava materiais e critérios de escritório do projeto como biblioteca (C.8)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return False
        if caminho is None:
            sugestao = str(Path(self.preferencias.pasta_bibliotecas or ".") / ("biblioteca" + biblioteca.EXTENSAO))
            caminho, _ = QFileDialog.getSaveFileName(
                self, "Salvar como biblioteca", sugestao, f"Biblioteca Estructo (*{biblioteca.EXTENSAO})")
            if not caminho:
                return False
        nome = Path(caminho).name.removesuffix(biblioteca.EXTENSAO)
        try:
            biblioteca.salvar(biblioteca.do_projeto(self.projeto, nome), caminho)
        except (OSError, ValueError) as erro:      # P.15a: o `silencioso` do salvamento automático não existe aqui
            QMessageBox.critical(self, "Não foi possível salvar", f"{caminho}\n\n{erro}")
            return False
        self.statusBar().showMessage(f"Biblioteca salva: {caminho}", 5000)
        return True

    def aplicar_biblioteca(self, caminho: str | None = None) -> bool:
        """Abre uma biblioteca, mostra antes/depois e aplica com um passo de desfazer (C.8)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return False
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Aplicar biblioteca", self.preferencias.pasta_bibliotecas, f"Biblioteca Estructo (*{biblioteca.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return False
        try:
            lida = biblioteca.abrir(caminho)
        except (OSError, biblioteca.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível abrir", f"{caminho}\n\n{erro}")
            return False
        janela = JanelaAplicarBiblioteca(self.projeto, lida, self)
        if not janela.exec():
            return False
        materiais, criterios = janela.resultado()
        self._configurar(SubstituirPorBiblioteca(self.projeto, materiais, criterios, lida.nome))
        return True

    # --- K.4c: cargas lançadas e somatório ---------------------------------------------------------
    def _laje_ou_viga_selecionada(self):
        """(edifício, tipo, elemento) da seleção quando ela é uma laje ou uma viga só; senão None."""
        if self.projeto is None:
            return None
        from estructo.modelo import Laje
        vigas = self._selecionados("viga")
        lajes = [o for o in (self._elemento_fora_da_arvore(i) for i in sorted(self._fora_da_arvore))
                 if isinstance(o, Laje)]
        if len(vigas) + len(lajes) != 1:
            return None
        if vigas:
            e, viga = self._elemento(vigas[0])
            return (e, "Viga", viga) if viga is not None else None
        laje = lajes[0]
        e = next((e for e in self.projeto.edificios for pav in e.pavimentos if any(x is laje for x in pav.lajes)), None)
        return (e, "Laje", laje) if e is not None else None

    def editar_cargas_do_elemento(self) -> bool:
        """Cargas por área da laje ou lineares da viga selecionada (K.4c), gravadas pelo comando `alterar`."""
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
        alvo = self._laje_ou_viga_selecionada()
        if alvo is None:
            self.statusBar().showMessage("Selecione uma laje ou uma viga para lançar as cargas", 5000)
            return False
        e, tipo, elemento = alvo
        from estructo.modelo.casos_carga import casos_do_edificio
        janela = JanelaCargasElemento(elemento, tipo, self.projeto.perfil_unidades,
                                      pref.ler_biblioteca_cargas(self.configuracoes), self,
                                      casos=casos_do_edificio(e))
        if not janela.exec():
            return False
        cargas, campos = janela.cargas(), {}
        if cargas != list(elemento.cargas):
            campos["cargas"] = cargas
        if tipo == "Laje" and janela.cargas_lineares() != list(elemento.cargas_lineares):   # K.4d: paredes
            campos["cargas_lineares"] = janela.cargas_lineares()
        if not campos:
            return True
        ok = self._executar_dominio(cm.alterar(e, elemento.id, **campos))
        if ok:
            paredes = len(elemento.cargas_lineares) if tipo == "Laje" else 0
            self.statusBar().showMessage(f"Cargas de {elemento.nome}: {len(cargas)} lançada(s)"
                                         + (f", {paredes} parede(s)" if paredes else ""), 4000)
        return ok

    def abrir_modelo_analitico(self):
        """K.5: o modelo analítico (pórtico e grelhas) em janela própria, com o sólido desligado."""
        from estructo_ui.vista3d.analitico import JanelaModeloAnalitico
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else None
        janela = JanelaModeloAnalitico(self.projeto, e, pav)
        janela.fechada.connect(lambda j: self.janelas_3d.remove(j) if j in self.janelas_3d else None)
        self.janelas_3d.append(janela)
        janela.show()
        return janela

    def abrir_visualizador_grelha(self, resultado: str = "M"):
        """Fatia 1 (17/11/2026): visualizador de grelha do pavimento atual (modo Piso, como o do TQS): diagramas,
        deslocamentos, reações, cargas e a consulta do elemento. A grelha é vista e analisada por pavimento."""
        from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not any(p.vigas or p.lajes for p in e.pavimentos):
            self.statusBar().showMessage("Nenhum pavimento com vigas ou lajes: não há grelha para mostrar", 5000)
            return None
        pav = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else None
        try:
            janela = VisualizadorGrelha(self.projeto, e, pav, resultado)
        except Exception as erro:          # grelha que não monta (mecanismo): a mensagem do solver vai para a barra
            self.lista_processamento.addItem(f"Grelha do pavimento não resolvida: {erro}")
            self.statusBar().showMessage(f"Grelha do pavimento não resolvida: {str(erro)[:140]}", 8000)
            return None
        self.janelas_grelha.append(janela)
        janela.destroyed.connect(lambda *_: self.janelas_grelha.remove(janela) if janela in self.janelas_grelha
                                 else None)
        janela.show()
        return janela

    def abrir_diagramas_viga(self, viga_id: str | None = None):
        """Diagramas da viga (18/11/2026, proposta 06 com os ajustes do Eng. Rodrigo): M, V, T e w por combinação da
        viga escolhida (na planta ou na árvore; sem escolha, a primeira do pavimento atual), com a barra e os apoios
        alinhados. Usa o processamento da grelha do pavimento; processa se ainda não houver."""
        from estructo.vigas import diagramas as dg
        from estructo_ui.janelas.diagramas_viga import JanelaDiagramasViga
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = next((p for p in e.pavimentos if p.id == self.pavimento_atual), None)
        if pav is None or not pav.vigas:
            self.statusBar().showMessage("O pavimento atual não tem vigas", 5000)
            return None
        ids = {v.id for v in pav.vigas}
        if viga_id is None:
            planta = self._planta_de_trabalho()
            escolhidas = [i for i in (planta.selecao if planta is not None else ()) if i in ids]
            escolhidas += [t[3] for t in self._selecionados("viga") if t[3] in ids]
            viga_id = escolhidas[0] if escolhidas else pav.vigas[0].id
        proc = self.processamentos_vigas.get(pav.id) or self.dimensionar_vigas(mostrar=False)
        if proc is None or viga_id not in proc.vigas:
            return None
        try:
            dados = dg.montar(proc, viga_id)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 8000)
            return None
        protensao = None
        vp = proc.vigas[viga_id]
        if getattr(vp, "protensao", None) is not None:      # viga protendida (W.8, 23/11/2026): cabo, Mp, tensões
            from estructo.protensao import diagramas as pdg
            viga = next(v for v in pav.vigas if v.id == viga_id)
            edicoes = [list(x) for x in (viga.cabo_edicoes or [])]
            dados.protensao = pdg.montar(vp.protensao, edicoes)
            protensao = {"prot": vp.protensao, "edicoes": edicoes,
                         "recalcular": lambda ed_, vp=vp, viga=viga: pdg.recalcular(vp, e, pav, viga, ed_),
                         "gravar": lambda ed_, viga=viga: self.gravar_cabo_da_viga(e, viga, ed_)}
        janela = JanelaDiagramasViga(dados, pav.nome, protensao=protensao)
        self.janelas_grelha.append(janela)
        janela.destroyed.connect(lambda *_: self.janelas_grelha.remove(janela) if janela in self.janelas_grelha
                                 else None)
        janela.show()
        return janela

    # --- processamento global com janela de andamento (pedido do Eng. Rodrigo, 22/11/2026) ---------------------------
    # «Ao clicar em calcular ou nos botões verificar, o programa trava» e «o dimensionamento do edifício sempre deve
    # passar pelo processamento global; quero uma janela de progresso e andamento». Todo Dimensionar passa pelo
    # `processar_global`: o cálculo roda fora da linha da interface (`janelas.andamento`), o pórtico se resolve uma
    # vez para pilares, sapatas e blocos, e os resultados voltam aqui (Central, comandos de domínio, tabelas).
    def processar_global(self, grupos, titulo: str = "Processamento global", edificio=None, detalhar: bool = False):
        """Roda o global de `grupos` (chaves de `estructo.processamento`) do edifício de trabalho na janela de
        andamento e aplica o resultado. Devolve o `execucao_global.ResultadoGlobal` (None sem edifício). `detalhar`:
        o Processar do plano também gera os detalhes dos grupos escolhidos (22/11/2026). Usa todos os processadores
        da máquina (pedido do Eng. Rodrigo, 22/11/2026): o cálculo roda em processos de trabalho, a tela não disputa
        com eles."""
        from estructo import execucao_global as eg
        from estructo_ui.janelas.andamento import JanelaAndamento
        e = edificio or self._edificio_de_trabalho()
        if e is None or self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        processos = eg.processos_disponiveis()
        self.janela_andamento = janela = JanelaAndamento(self.projeto, e, grupos, self, processos=processos,
                                                         titulo=titulo, configuracoes=self.configuracoes,
                                                         detalhar=detalhar)
        janela.exec()
        self.janela_andamento = None
        r = janela.resultado
        if r is None:
            return None
        self._aplicar_global(e, r)
        fim = getattr(janela, "_fim", None)
        self.mostrar_relatorio_global(e, r, titulo, None if fim is None else fim - janela._inicio)
        return r

    def mostrar_relatorio_global(self, e, r, titulo: str = "Processamento global", duracao: float | None = None):
        """Pedido do Eng. Rodrigo (22/11/2026): ao fim do global, a janela com a lista de erros, elementos sem
        dimensionamento e avisos (`estructo.relatorio_global`). Não modal; a anterior é substituída."""
        from estructo import relatorio_global as rg
        from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
        anterior = getattr(self, "janela_relatorio_global", None)
        if anterior is not None:
            anterior.close()
        self.janela_relatorio_global = janela = JanelaRelatorioGlobal(
            rg.ocorrencias(e, r), self, titulo, duracao=duracao)
        janela.show()
        janela.raise_()
        return janela

    def _aplicar_global(self, e, r) -> None:
        """Os resultados do global no estado da janela (na linha da interface): processamentos guardados para o
        «Detalhar elementos», listas da Central, alturas de bloco pelos comandos (D-428) e o painel Processamento."""
        from estructo import avisos as av
        from estructo import execucao_global as eg
        from estructo.fundacoes.blocos import processamento as pb
        from estructo.vigas import central as vc
        nomes = {p.id: p.nome for p in e.pavimentos}
        for aviso in r.avisos_portico:
            self.lista_processamento.addItem(f"Pórtico: {aviso}")
        if eg.PORTICO in r.erros:
            self.lista_processamento.addItem(f"Pórtico não resolvido ({r.erros[eg.PORTICO]})")
        self.atualizar_central(mostrar=False)
        estado, mensagens = "ok", []
        for pav_id, erro in r.erros_vigas.items():
            self.lista_processamento.addItem(f"{nomes.get(pav_id, pav_id)}: grelha não resolvida ({erro})")
            estado = "erro"
        for pav_id, proc in r.vigas.items():
            self.processamentos_vigas[pav_id] = proc
            n_ok = sum(1 for vp in proc.vigas.values() if vp.ok)
            mensagem = (f"{nomes.get(pav_id, pav_id)}: {n_ok} de {len(proc.vigas)} viga(s) dimensionada(s) pela "
                        "grelha do pavimento")
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(proc.vigas) and estado == "ok":
                estado = "aviso"
        if r.vigas:
            vc.registrar(self.central, self.projeto, e, [vp.resultado_central(pid)
                                                         for pid, pp in self.processamentos_vigas.items()
                                                         for vp in pp.vigas.values()])
        if r.pilares is not None:
            self.processamentos_pilares[e.id] = r.pilares
            av.montar_central(self.projeto, e, {av.PILARES: r.pilares.resultados}, self.central)
            lances = [la for p in r.pilares.pilares.values() for la in p.lances]
            n_ok = sum(1 for la in lances if la.ok)
            mensagem = f"Pilares: {n_ok} de {len(lances)} lance(s) dimensionado(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(lances) and estado == "ok":
                estado = "aviso"
        if r.sapatas is not None:
            self.processamentos_sapatas[e.id] = r.sapatas
            n_ok = sum(1 for s in r.sapatas.sapatas.values() if s.ok)
            mensagem = f"Sapatas: {n_ok} de {len(r.sapatas.sapatas)} sapata(s) dimensionada(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(r.sapatas.sapatas) and estado == "ok":
                estado = "aviso"
        if r.blocos is not None:
            # D-428: a altura automática aumentada para a treliça fechar vai ao modelo pelos comandos (desfazer)
            for dif in pb.diferencas_das_alturas(e, r.blocos):
                self._executar_dominio(dif)
            self.processamentos_blocos[e.id] = r.blocos
            n_ok = sum(1 for b in r.blocos.blocos.values() if b.ok)
            mensagem = f"Blocos: {n_ok} de {len(r.blocos.blocos)} bloco(s) dimensionado(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(r.blocos.blocos) and estado == "ok":
                estado = "aviso"
        if r.detalhes is not None:
            mensagem = self._aplicar_detalhes_do_global(e, r)
            if mensagem:
                self.lista_processamento.addItem(mensagem)
                mensagens.append(mensagem)
        for passo, erro in r.erros.items():
            if passo != eg.PORTICO:
                self.lista_processamento.addItem(f"{eg.TITULOS.get(passo, 'Processamento')}: {erro}")
            estado = "erro"
        self.central_avisos.mostrar(self.central, nomes)
        if r.cancelado:
            self._estado("aviso", "Processamento cancelado pelo usuário")
        elif estado == "erro":
            self._estado("erro", f"Processamento com {len(r.erros) + len(r.erros_vigas)} erro(s)")
        else:
            self._estado(estado, mensagens[-1] if len(mensagens) == 1 else "Processamento global concluído")

    def _aplicar_detalhes_do_global(self, e, r) -> str:
        """O passo de detalhamento do global no projeto: a mesma regra e o mesmo comando do «Detalhar elementos» (um
        desfazer; editado e verificado não se sobrescrevem; folha emitida pede confirmação, D-391). Os muros
        calculados ficam guardados para o editor do muro. Devolve a mensagem do painel Processamento."""
        from estructo.aplicacoes import detalhar as dtl
        for muro_id, res in r.muros.items():
            muro = next((m for p in e.pavimentos for m in getattr(p, "muros", None) or [] if m.id == muro_id), None)
            if muro is not None:
                self._guardar_calculo_muro(muro, res)
        res = dtl.detalhar(self.projeto, e, r.tipos_detalhados, docs=r.detalhes, avisos=r.avisos_detalhes)
        if res.refeitos_emitidos:
            nomes = ", ".join(res.refeitos_emitidos.values())
            if not self.confirmar_detalhar(f"O cálculo mudou {nomes}, que já está(ão) em folha emitida. Refazer? A "
                                           "folha passa a «Atualizar detalhamento». Não: o detalhe fica como está, "
                                           "marcado ⚠."):
                res = dtl.sem_refazer(res, list(res.refeitos_emitidos))
        if not res.diferenca.vazia and not self._executar_dominio(res.diferenca):
            return "Detalhamento: não aplicado ao projeto"
        for aviso in res.avisos:
            self.lista_processamento.addItem(f"Detalhamento: {aviso}")
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return f"Detalhamento: {res.resumo()}"

    def dimensionar_vigas(self, mostrar: bool = True):
        """Fatia 1 (17/11/2026): Dimensionamento › Vigas › Dimensionar: vigas pela grelha de cada pavimento
        (esforços → V.5 → V.6 → flecha), avisos na Central (VIG-) e os resultados. Desde 22/11/2026 pelo processamento
        global, na janela de andamento. Devolve o processamento do pavimento atual."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = next((p for p in e.pavimentos if p.id == self.pavimento_atual), None)
        if pav is None or not pav.vigas:
            self.statusBar().showMessage("O pavimento atual não tem vigas para dimensionar", 5000)
            return None
        if self.processar_global(eg.DIMENSIONAR["vigas"], "Dimensionar vigas", e) is None:
            return None
        proc = self.processamentos_vigas.get(pav.id)
        if proc is not None and mostrar:
            self.mostrar_resultados_vigas()
        return proc

    def dimensionar_pilares(self, mostrar: bool = True):
        """Fatia de pilares (19/11/2026): Dimensionamento › Pilares › Dimensionar: pórtico do edifício de trabalho,
        dimensionamento de todos os lances (`pilares.processamento`), avisos PIL- na Central e a tabela de resultados.
        O processamento fica guardado para o «Detalhar elementos» sair com a armação dimensionada. Desde 22/11/2026
        pelo processamento global, na janela de andamento (lance a lance)."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not e.pilares:
            self.statusBar().showMessage("O edifício não tem pilares para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["pilares"], "Dimensionar pilares", e)
        if r is None or r.pilares is None:
            return None
        if mostrar:
            self.mostrar_resultados_pilares()
        return r.pilares

    def dimensionar_fundacoes(self, mostrar: bool = True):
        """Dimensionamento › Fundações › Dimensionar: as sapatas (fatia de sapatas) e os blocos sobre estacas (fatia
        de blocos, 21/11/2026) do edifício de trabalho, pelo pórtico. Cada processamento fica guardado para o
        «Detalhar elementos» sair com a armadura dimensionada. Desde 22/11/2026 pelo processamento global (um pórtico
        só para as duas), na janela de andamento."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        tem_sapatas = any(getattr(p, "sapatas", None) for p in e.pavimentos)
        tem_blocos = any(getattr(p, "blocos", None) for p in e.pavimentos)
        if not (tem_sapatas or tem_blocos):
            self.statusBar().showMessage("O edifício não tem sapatas nem blocos para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["fundacoes"], "Dimensionar fundações", e)
        if r is None:
            return None
        feitos = [x for x, tem in ((r.sapatas, tem_sapatas), (r.blocos, tem_blocos)) if tem]
        if mostrar:
            self.mostrar_resultados_fundacoes()
        return feitos

    def mostrar_resultados_fundacoes(self):
        """Dimensionamento › Fundações › Resultados: a janela das sapatas e a dos blocos (as que houver)."""
        e = self._edificio_de_trabalho()
        if e is None:
            return None
        if e.id not in self.processamentos_sapatas and e.id not in self.processamentos_blocos:
            return self.dimensionar_fundacoes(mostrar=True)
        janelas = []
        if e.id in self.processamentos_sapatas:
            janelas.append(self.mostrar_resultados_sapatas())
        if e.id in self.processamentos_blocos:
            janelas.append(self.mostrar_resultados_blocos())
        return janelas

    def mostrar_resultados_blocos(self):
        from estructo_ui.janelas.resultados_blocos import JanelaResultadosBlocos
        e = self._edificio_de_trabalho()
        proc = self.processamentos_blocos.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_blocos(mostrar=True) if e is not None else None
        self.janela_resultados_blocos = janela = JanelaResultadosBlocos(proc, e, self)
        janela.show()
        return janela

    def dimensionar_blocos(self, mostrar: bool = True):
        """Fatia de blocos (21/11/2026): pórtico do edifício de trabalho, ações na fundação e o cálculo de todos os
        blocos sobre estacas (`fundacoes.blocos.processamento`). Desde 22/11/2026 pelo processamento global."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not any(getattr(p, "blocos", None) for p in e.pavimentos):
            self.statusBar().showMessage("O edifício não tem blocos para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["blocos"], "Dimensionar blocos", e)
        if r is None or r.blocos is None:
            return None
        if mostrar:
            self.mostrar_resultados_blocos()
        return r.blocos

    def dimensionar_sapatas(self, mostrar: bool = True):
        """Fatia de sapatas (19/11/2026): pórtico do edifício de trabalho, ações na fundação e o cálculo de todas as
        sapatas pelo motor do SapataCalc (`fundacoes.sapatas.processamento`). O processamento fica guardado para o
        «Detalhar elementos» sair com a armadura dimensionada. Desde 22/11/2026 pelo processamento global."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not any(getattr(p, "sapatas", None) for p in e.pavimentos):
            self.statusBar().showMessage("O edifício não tem sapatas para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["sapatas"], "Dimensionar sapatas", e)
        if r is None or r.sapatas is None:
            return None
        if mostrar:
            self.mostrar_resultados_sapatas()
        return r.sapatas

    def mostrar_resultados_sapatas(self):
        from estructo_ui.janelas.resultados_sapatas import JanelaResultadosSapatas
        e = self._edificio_de_trabalho()
        proc = self.processamentos_sapatas.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_sapatas(mostrar=True) if e is not None else None
        self.janela_resultados_sapatas = janela = JanelaResultadosSapatas(proc, e, self)
        janela.show()
        return janela

    def mostrar_resultados_pilares(self):
        from estructo_ui.janelas.resultados_pilares import JanelaResultadosPilares
        e = self._edificio_de_trabalho()
        proc = self.processamentos_pilares.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_pilares(mostrar=True) if e is not None else None
        self.janela_resultados_pilares = janela = JanelaResultadosPilares(proc, e.nome, self)
        janela.show()
        return janela

    def mostrar_resultados_vigas(self):
        from estructo_ui.janelas.resultados_vigas import JanelaResultadosVigas
        e = self._edificio_de_trabalho()
        proc = self.processamentos_vigas.get(self.pavimento_atual)
        if e is None or proc is None:
            return self.dimensionar_vigas(mostrar=True) if e is not None else None
        pav = next(p for p in e.pavimentos if p.id == proc.pavimento_id)
        self.janela_resultados_vigas = janela = JanelaResultadosVigas(proc, pav.nome, self)
        janela.show()
        return janela

    def mostrar_somatorio_cargas(self) -> None:
        from estructo_ui.janelas.somatorio_cargas import JanelaSomatorioCargas
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        JanelaSomatorioCargas(self.projeto, e, self.projeto.perfil_unidades, self).exec()

    def editar_durabilidade(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaDurabilidade(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirDurabilidade(self.projeto, janela.regioes(), janela.incendio()))

    def _estado(self, nome_icone: str, texto: str) -> None:
        self.simbolo_estado.setPixmap(icone(nome_icone).pixmap(16, 16))
        self.texto_estado.setText(texto)
        self.texto_estado.setToolTip(texto)

    def _aplicar_opcoes_ia(self, antes, depois) -> None:
        """M.2b2: só o que mudou no diálogo vale já; gravar outra opção não mexe no nível escolhido no painel."""
        if depois.ia_mcp_nivel != antes.ia_mcp_nivel:
            self.sessao_ia.trocar_nivel(depois.ia_mcp_nivel)
        if depois.ia_mcp_ao_abrir and not antes.ia_mcp_ao_abrir:
            self._ligar_ia_ao_abrir(depois)            # marcou: liga já, se há projeto aberto
        elif antes.ia_mcp_ao_abrir and not depois.ia_mcp_ao_abrir and self.sessao_ia.ligada:
            self.sessao_ia.desligar()                  # desmarcou: desliga

    def _ligar_ia_ao_abrir(self, preferencias=None) -> None:
        """M.2b2: com a opção "ligar ao abrir um projeto", o servidor MCP sobe quando há projeto aberto."""
        if self.projeto is None or not (preferencias or self.preferencias).ia_mcp_ao_abrir or self.sessao_ia.ligada:
            return
        try:
            self.sessao_ia.ligar()
        except Exception as erro:  # noqa: BLE001 - porta ou permissão: o projeto abre do mesmo jeito
            self.statusBar().showMessage(f"IA (MCP): o servidor não ligou ({erro})", 8000)

    def definir_projeto(self, projeto: Projeto | None, caminho=None) -> None:
        self.barra_opcoes.cancelar()   # seções e unidades eram do projeto anterior (revisão D.2B)
        self.projeto, self.caminho_projeto = projeto, caminho
        self.historico = Historico(projeto) if projeto is not None else None   # comandos de domínio (H.2)
        self._escolha_apoio_escada = None                # K.10c: a espera do clique era do projeto anterior
        if hasattr(self, "central_avisos"):              # P.13b: a Central era do projeto anterior
            from estructo import avisos as av
            self.central, self.central_edificio_id = av.Central(), None
            self.central_avisos.mostrar(self.central)
        if getattr(self, "sessao_ia", None) is not None:     # M.2b: propostas eram do projeto anterior
            self.sessao_ia.sessao = None
            self.sessao_ia.mudou.emit()
            self._ligar_ia_ao_abrir()
        if shiboken6.isValid(self.vista_principal):
            self.vista_principal.definir_modelo(None)    # I.3: limpar as pilhas não remonta o edifício anterior
        self._limpar_pilhas()
        self._recarregar_3d()                            # janelas 3D do modelador: o edifício do projeto novo
        self.atualizar_estado_do_projeto()
        self.arvore.selectionModel().clearSelection()
        self._ao_selecionar()
        self.definir_filtro_selecao(TIPOS_SELECIONAVEIS)   # filtro e referências não passam de um projeto a outro
        self._definir_referencias(True)

    def pode_descartar_alteracoes(self) -> bool:
        """Pergunta antes de perder alterações não salvas. True = pode seguir."""
        if not self.ha_alteracoes():
            return True
        resposta = QMessageBox.question(
            self, "Alterações não salvas", f"Salvar as alterações em '{self.nome_do_projeto()}'?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save)
        if resposta == QMessageBox.StandardButton.Save:
            return self.salvar_projeto()
        if resposta == QMessageBox.StandardButton.Discard:
            self._apagar_recuperacao()   # descartar foi escolha do usuário
            return True
        return False

    def fechar_projeto(self) -> bool:
        """Pedido de 23/11/2026: «Fechar projeto» no botão direito do nó do projeto. Pede para salvar o que mudou (como
        Novo e Abrir), fecha as abas dos editores e deixa a janela sem projeto."""
        if self.projeto is None or not self.pode_descartar_alteracoes():
            return False
        for i in range(self.abas_centrais.count() - 1, 0, -1):   # a aba Início (0) fica
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.fechar_vistas3d()
            self.abas_centrais.removeTab(i)
            aba.deleteLater()
        self.definir_projeto(None)
        self.pilha_configuracoes.clear()
        self.atualizar_estado_do_projeto()
        self.statusBar().showMessage("Projeto fechado", 4000)
        return True

    def novo_projeto(self) -> None:
        if not self.pode_descartar_alteracoes():
            return
        assistente = AssistenteNovoProjeto(self, self.preferencias.perfil_unidades)
        if assistente.exec():
            self.definir_projeto(assistente.projeto())
            self.pilha_configuracoes.resetClean()  # projeto novo ainda não está em disco
            self.atualizar_estado_do_projeto()
            if self.projeto.edificios:      # parâmetros do edifício definidos já na criação (07/11/2026)
                self.editar_edificio(self.projeto.edificios[0].id)

    def abrir_projeto(self, caminho: str | None = None) -> bool:
        if not self.pode_descartar_alteracoes():
            return False
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Abrir projeto", self.preferencias.pasta_projetos,
                f"Projeto Estructo (*{arquivo_projeto.EXTENSAO} *{arquivo_provisorio.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return False
        try:
            aberto = arquivo_projeto.abrir_detalhado(caminho)
            if aberto.somente_leitura:   # emissão registrada e esquema antigo (ADR-0004)
                resposta = QMessageBox.question(
                    self, "Migrar projeto emitido",
                    f"{caminho}\n\nO projeto tem folhas emitidas e foi gravado numa versão anterior do arquivo. "
                    "Migrar para a versão atual? O arquivo em disco só muda quando você salvar.")
                if resposta != QMessageBox.StandardButton.Yes:
                    return False
                aberto = arquivo_projeto.abrir_detalhado(caminho, confirmar_migracao=True)
        except arquivo_projeto.ArquivoMaisNovo as erro:     # 14/11/2026: programa mais antigo que o arquivo
            QMessageBox.warning(self, "Projeto de uma versão mais nova", f"{caminho}\n\n{erro}")
            return False
        except (OSError, sqlite3.Error, arquivo_provisorio.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível abrir", f"{caminho}\n\n{erro}")
            return False
        projeto = aberto.projeto
        este = versao_programa.atual().numero
        if versao_programa.mais_nova(aberto.versao_programa, este):
            self.lista_comandos.addItem(f"Projeto salvo pelo Estructo {aberto.versao_programa}, mais novo que este "
                                        f"({este}). Atualize o Estructo pelo atalho para ver as novidades.")
        from estructo.modelo import completar_criterios_dos_edificios
        criados = completar_criterios_dos_edificios(projeto)   # projetos anteriores a 07/11/2026
        # JSON provisório: importado com os mesmos IDs; o primeiro Salvar pede o nome do .estr
        self.definir_projeto(projeto, caminho if aberto.origem == "estructo" else None)
        if aberto.origem == "json_provisorio":
            self.lista_comandos.addItem(f"Projeto importado do formato provisório: {Path(caminho).name}. "
                                        f"Salve como {arquivo_projeto.EXTENSAO}.")
        from estructo_ui import recentes as rec
        rec.registrar(self.configuracoes, projeto, str(caminho))
        if criados:
            self.lista_comandos.addItem(f"Critérios próprios criados para os edifícios ({criados} valores, "
                                        "cópia do padrão)")
        return True

    def abrir_recente(self, recente) -> bool:
        """Duplo clique numa miniatura: abre o projeto e seleciona o edifício no Início."""
        from estructo_ui import recentes as rec
        if not Path(recente.caminho).is_file():
            QMessageBox.critical(self, "Projeto não encontrado", f"{recente.caminho}\n\nO arquivo foi movido ou apagado; "
                                 "ele sai da lista de recentes.")
            rec.remover(self.configuracoes, recente.caminho)
            self.pagina_recentes.mostrar(rec.ler(self.configuracoes))
            return False
        if not self.abrir_projeto(recente.caminho):
            return False
        self.abas_centrais.setCurrentIndex(0)
        self.selecionar_na_arvore(("edificio", recente.edificio_id))
        return True

    def salvar_projeto(self, como: bool = False, silencioso: bool = False) -> bool:
        if self.projeto is None:
            self.statusBar().showMessage("Nenhum projeto aberto para salvar", 4000)
            return False
        caminho = self.caminho_projeto
        if como or caminho is None:
            sugestao = str(Path(self.preferencias.pasta_projetos or ".")
                           / ((self.projeto.obra.nome or "projeto") + arquivo_projeto.EXTENSAO))
            caminho, _ = QFileDialog.getSaveFileName(
                self, "Salvar projeto", sugestao, f"Projeto Estructo (*{arquivo_projeto.EXTENSAO})")
            if not caminho:
                return False
            if not caminho.endswith(arquivo_projeto.EXTENSAO):
                caminho += arquivo_projeto.EXTENSAO
        try:
            arquivo_projeto.salvar(self.projeto, caminho)
        except (OSError, ValueError) as erro:
            if silencioso:                     # J.23: o salvamento automático não abre caixa no meio do trabalho
                self.statusBar().showMessage(f"Salvamento automático falhou: {caminho} ({erro})", 10000)
            else:
                QMessageBox.critical(self, "Não foi possível salvar", f"{caminho}\n\n{erro}")
            return False
        self._apagar_recuperacao()   # a cópia de recuperação perde a razão de existir
        self.caminho_projeto = caminho
        from estructo_ui import recentes as rec
        rec.registrar(self.configuracoes, self.projeto, str(caminho))
        for pilha in self._pilhas_do_modelo():
            pilha.setClean()
        self.pilha_configuracoes.setClean()
        self._alteracoes_fora_das_pilhas = False
        situacao = " (incompleto)" if self.projeto.incompleto() else ""
        self.statusBar().showMessage(f"Projeto salvo{situacao}: {caminho}", 6000)
        self.atualizar_estado_do_projeto()
        return True

    def lancar_bloco(self, aceitar=None) -> bool:
        """Q.2b2/Q.2b4 (fluxo do Eng. Rodrigo, 13/11/2026): Modelagem › Fundação abre a janela com as dimensões do bloco
        (estacas, arranjo, diâmetro, espaçamento, folga, altura); "Aplicar" passa à planta, que pede o pilar ou os
        pilares (caixa ou Shift soma); Enter ou o botão direito confirmam (`concluir_bloco`). `aceitar(dialogo) ->
        bool` substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import DialogoBloco
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar o bloco", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoBloco(parametros(self.projeto.criterios, e.norma, edificio=e.id),
                               getattr(self, "_valores_bloco", None), self)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_bloco = dialogo.valores()            # a próxima janela repete as escolhas
        self._bloco_por_selecao = dict(self._valores_bloco)
        self._ultimo_comando = "modelagem.fundacao"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True                      # o botão direito com seleção confirma (não abre o menu)
        self.mostrar_dica("modelagem.fundacao", "Selecione o pilar ou os pilares do bloco (caixa ou Shift soma) e "
                          "tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Bloco: selecione o pilar ou os pilares e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def _pilares_para_fundacao(self, id_comando: str, minimo: int = 1):
        """Pilares da seleção para a fundação (outros elementos juntos não impedem): (edifício, pavimento, pilares), ou
        None depois de avisar na barra de comando (sem pilares bastantes, pilar que não nasce na planta ou que já tem
        bloco); o comando continua esperando."""
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return None
        ids = set(self._ids_do_modelo())
        escolhidos = [p for p in e.pilares if p.id in ids]

        def avisar(texto):
            self.statusBar().showMessage(texto, 6000)
            self.mostrar_dica(id_comando, f"{texto}. Esc cancela.")
            return None
        if len(escolhidos) < minimo:
            return avisar("Selecione ao menos um pilar e tecle Enter" if minimo == 1 else
                          f"Selecione ao menos {minimo} pilares e tecle Enter ({len(escolhidos)} escolhido"
                          f"{'s' if len(escolhidos) != 1 else ''})")
        fora = [p.nome for p in escolhidos if p.nasce_pavimento_id != pav.id]
        if fora:
            return avisar(f"{', '.join(fora)} não nasce{'m' if len(fora) > 1 else ''} nesta planta")
        for lista, nome in ((pav.blocos, "bloco"), (getattr(pav, "sapatas", []), "sapata")):   # P.6i2: e sapatas
            ocupados = {i for b in lista for i in b.pilares}
            com = [p.nome for p in escolhidos if p.id in ocupados]
            if com:
                return avisar(f"{', '.join(com)} já {'têm' if len(com) > 1 else 'tem'} {nome}")
        return e, pav, escolhidos

    def _inserir_bloco(self, valores: dict, e, pav, pilares, id_comando: str) -> bool:
        """Monta o bloco pelo domínio e o põe no modelo pelo comando `criar` (com desfazer)."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import montar_bloco
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Bloco"),
                              [x.nome for x in pav.blocos])
        try:
            bloco = montar_bloco(valores, e, pav.id, [p.id for p in pilares], nome,
                                 parametros(self.projeto.criterios, e.norma, edificio=e.id))
        except ValueError as erro:
            self.statusBar().showMessage(f"Bloco: {erro}", 6000)
            self.mostrar_dica(id_comando, f"{str(erro)[0].upper()}{str(erro)[1:]}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, bloco, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        self._planta_de_trabalho().selecionar({bloco.id})
        self.statusBar().showMessage(f"{bloco.nome} lançado: {len(bloco.estacas)} estaca(s), h = "
                                     f"{bloco.altura:.2f} m (Enter repete)".replace(".", ",", 1), 6000)
        return True

    def concluir_bloco(self) -> bool:
        """Enter ou botão direito do bloco: os pilares da seleção que nascem na planta. Sem pilar, ou com pilar já num
        bloco, o comando avisa e continua esperando."""
        valores = getattr(self, "_bloco_por_selecao", None)
        if valores is None:
            return False
        escolha = self._pilares_para_fundacao("modelagem.fundacao")
        return escolha is not None and self._inserir_bloco(valores, *escolha, "modelagem.fundacao")

    def editar_bloco(self, ident: str, aceitar=None) -> bool:
        """Q.2b3: dois cliques num bloco lançado abrem a janela das dimensões preenchida com as do bloco
        (`modelo.blocos.parametros_do_bloco`); Aplicar refaz estacas, contorno e altura pelo domínio, mantendo a posição,
        o ângulo e os pilares, e o comando `alterar` põe a mudança no modelo, com desfazer."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo.modelo import blocos as bl
        from estructo.modelo import comandos as cm
        from estructo_ui.blocos.lancamento import DialogoBloco, montar_bloco
        e = self._edificio_de_trabalho()
        achado = None
        for pav in (e.pavimentos if e else []):
            achado = next(((pav, b) for b in pav.blocos if b.id == ident), None)
            if achado:
                break
        if achado is None:
            return False
        pav, bloco = achado
        try:
            valores = bl.parametros_do_bloco(bloco)
        except ValueError as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return False
        nomes = {p.id: p.nome for p in e.pilares}
        crit = parametros(self.projeto.criterios, e.norma, edificio=e.id)
        dialogo = DialogoBloco(crit, valores, self, pilares=tuple(nomes.get(i, i) for i in bloco.pilares),
                               editar=bloco.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            novo = montar_bloco(dialogo.valores(), e, pav.id, bloco.pilares, bloco.nome, crit, origem=bloco.origem,
                                angulo=bloco.angulo, embutimento=bloco.embutimento)
            dif = cm.alterar(e, ident, contorno=novo.contorno, estacas=novo.estacas, altura=novo.altura,
                             arranjo=novo.arranjo, espacamento_d=novo.espacamento_d, folga_borda=novo.folga_borda,
                             altura_automatica=novo.altura_automatica)
        except (ValueError, cm.ComandoRecusado) as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{bloco.nome} alterado: {len(novo.estacas)} estaca(s), h = "
                                     f"{novo.altura:.2f} m".replace(".", ",", 1), 6000)
        return True

    def iniciar_associar_pilares(self) -> bool:
        """Fundações › Associar pilares (Eng. Rodrigo, 13/11/2026): a barra de comando pede os pilares que vão nascer
        na mesma fundação (caixa ou Shift soma); Enter ou botão direito abrem a janela com o tipo (bloco sobre estacas;
        a sapata associada vem com o elemento sapata) e as dimensões; Aplicar insere (`concluir_associar_pilares`)."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para associar pilares", 4000)
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        self._associar_pilares = True
        self._ultimo_comando = "fundacoes.associar_pilares"
        self.mostrar_dica("fundacoes.associar_pilares", "Selecione os pilares a associar (caixa ou Shift soma) e tecle "
                          "Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Associar pilares: selecione os pilares e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_associar_pilares(self, aceitar=None) -> bool:
        """Enter ou botão direito do Associar pilares: ao menos dois pilares; a janela das dimensões (com a prévia) e o
        tipo; Aplicar insere o bloco. Cancelar na janela mantém o comando esperando. `aceitar(dialogo) -> bool`
        substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import DialogoBloco
        if not getattr(self, "_associar_pilares", False):
            return False
        escolha = self._pilares_para_fundacao("fundacoes.associar_pilares", minimo=2)
        if escolha is None:
            return False
        e, pav, pilares = escolha
        dialogo = DialogoBloco(parametros(self.projeto.criterios, e.norma, edificio=e.id),
                               getattr(self, "_valores_bloco", None), self, pilares=tuple(p.nome for p in pilares))
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        if dialogo.tipo is not None and dialogo.tipo.currentData() == "sapata":   # P.6i2: sapata associada
            return self._associar_em_sapata(e, pav, pilares, aceitar)
        self._valores_bloco = dialogo.valores()
        return self._inserir_bloco(self._valores_bloco, e, pav, pilares, "fundacoes.associar_pilares")

    def _associar_em_sapata(self, e, pav, pilares, aceitar=None) -> bool:
        """P.6i2: a janela da sapata associada, com a prévia sobre as seções dos pilares escolhidos."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import sapatas as sp
        from estructo_ui.sapatas.lancamento import DialogoSapata
        try:
            locais = sp.secoes_locais(e, pav.id, pilares)
        except (ValueError, ZeroDivisionError) as erro:
            self.statusBar().showMessage(f"Sapata: {erro}", 6000)
            return False
        dialogo = DialogoSapata(getattr(self, "_valores_sapata", None), self,
                                pilares=[(p.nome, s) for p, s in zip(pilares, locais)], tipo_fixo="Associada")
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_sapata = dialogo.valores()
        return self._inserir_sapata(self._valores_sapata, e, pav, pilares, "fundacoes.associar_pilares", "Associada")

    def lancar_sapata(self, aceitar=None) -> bool:
        """P.6i2: Fundações › Sapata abre a janela (tipo, base por abas ou B × L, lado da divisa, h1/h0, prévia);
        "Aplicar" passa à planta, que pede o pilar (ou os pilares da associada); Enter ou o botão direito inserem
        (`concluir_sapata`). `aceitar(dialogo) -> bool` substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.sapatas.lancamento import DialogoSapata
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a sapata", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoSapata(getattr(self, "_valores_sapata", None), self)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_sapata = dialogo.valores()
        self._sapata_por_selecao = dict(self._valores_sapata)
        self._ultimo_comando = "fundacoes.sapata"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        associada = self._valores_sapata["tipo"] == "Associada"
        texto = ("Selecione os pilares da sapata associada (caixa ou Shift soma)" if associada else
                 "Selecione o pilar da sapata")
        self.mostrar_dica("fundacoes.sapata", f"{texto} e tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage(f"Sapata: {texto[0].lower()}{texto[1:]} e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_sapata(self) -> bool:
        """Enter ou botão direito da sapata: os pilares da seleção (um; dois ou mais na associada). Sem pilar, ou com
        pilar já numa fundação, o comando avisa e continua esperando."""
        valores = getattr(self, "_sapata_por_selecao", None)
        if valores is None:
            return False
        escolha = self._pilares_para_fundacao("fundacoes.sapata", minimo=2 if valores["tipo"] == "Associada" else 1)
        return escolha is not None and self._inserir_sapata(valores, *escolha, "fundacoes.sapata")

    def _inserir_sapata(self, valores: dict, e, pav, pilares, id_comando: str, tipo: str | None = None) -> bool:
        """Monta a sapata pelo domínio e a põe no modelo pelo comando `criar` (com desfazer)."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo_ui.sapatas.lancamento import montar_sapata
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Sapata"),
                              [x.nome for x in getattr(pav, "sapatas", [])])
        try:
            sapata = montar_sapata(valores, e, pav.id, [p.id for p in pilares], nome, tipo)
        except ValueError as erro:
            self.statusBar().showMessage(f"Sapata: {erro}", 6000)
            self.mostrar_dica(id_comando, f"{str(erro)[0].upper()}{str(erro)[1:]}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, sapata, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        self._planta_de_trabalho().selecionar({sapata.id})
        xs, ys = [q[0] for q in sapata.contorno], [q[1] for q in sapata.contorno]
        self.statusBar().showMessage(f"{sapata.nome} lançada ({sapata.tipo.lower()}): {max(xs) - min(xs):.2f} × "
                                     f"{max(ys) - min(ys):.2f} m, h = {sapata.altura:.2f}/{sapata.altura_borda:.2f} m "
                                     "(Enter repete)".replace(".", ","), 6000)
        return True

    def lancar_viga_alavanca(self, aceitar=None) -> bool:
        """P.6i2: Fundações › Viga alavanca: a janela pede a seção; a planta pede a sapata de divisa e o equilíbrio
        (outra sapata ou um pilar); Enter ou o botão direito inserem (`concluir_viga_alavanca`)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.sapatas.lancamento import DialogoVigaAlavanca
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a viga alavanca", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoVigaAlavanca(getattr(self, "_valores_viga_alavanca", None), self)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_viga_alavanca = dialogo.valores()
        self._viga_alavanca_por_selecao = dict(self._valores_viga_alavanca)
        self._ultimo_comando = "fundacoes.viga_alavanca"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        self.mostrar_dica("fundacoes.viga_alavanca", "Selecione a sapata de divisa e o equilíbrio (outra sapata ou um "
                          "pilar) e tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Viga alavanca: selecione a sapata de divisa e o equilíbrio e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_viga_alavanca(self) -> bool:
        """Enter ou botão direito da viga alavanca: na seleção, uma sapata de divisa e um equilíbrio (outra sapata ou
        um pilar). Fora disso, o comando avisa e continua esperando."""
        from estructo.modelo import sapatas as sp
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        valores = getattr(self, "_viga_alavanca_por_selecao", None)
        if valores is None:
            return False
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return False
        ids = set(self._ids_do_modelo())
        sapatas = [s for s in getattr(pav, "sapatas", []) if s.id in ids]
        pilares = [p for p in e.pilares if p.id in ids]
        divisas = [s for s in sapatas if s.tipo == "Divisa"]
        texto = ""
        if len(sapatas) + len(pilares) != 2 or not divisas:
            texto = "Selecione uma sapata de divisa e o equilíbrio (outra sapata ou um pilar)"
        elif len(divisas) == 2:
            livres = [s for s in divisas if not any(v.sapata_divisa == s.id for v in pav.vigas_alavanca)]
            if len(livres) != 1:
                texto = "Duas sapatas de divisa: a viga alavanca sai da que ainda não tem; escolha uma só"
            divisas = livres
        if not texto:
            divisa = divisas[0]
            outro = next(x.id for x in (*sapatas, *pilares) if x.id != divisa.id)
            nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "VigaAlavanca"),
                                  [x.nome for x in pav.vigas_alavanca])
            try:
                va = sp.viga_alavanca_entre(e, pav, divisa.id, outro, valores["b"], valores["h"], nome)
            except ValueError as erro:
                texto = f"{str(erro)[0].upper()}{str(erro)[1:]}"
        if texto:
            self.statusBar().showMessage(texto, 6000)
            self.mostrar_dica("fundacoes.viga_alavanca", f"{texto}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, va, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        planta.selecionar({va.id})
        self.statusBar().showMessage(f"{va.nome} lançada: {divisa.nome} → equilíbrio, {va.b * 100:.0f}x{va.h * 100:.0f} "
                                     "(Enter repete)", 6000)
        return True

    def _achar_na_fundacao(self, lista: str, ident: str):
        e = self._edificio_de_trabalho()
        for pav in (e.pavimentos if e else []):
            obj = next((x for x in getattr(pav, lista, []) if x.id == ident), None)
            if obj is not None:
                return e, pav, obj
        return e, None, None

    def editar_sapata(self, ident: str, aceitar=None) -> bool:
        """P.6i3b: dois cliques numa sapata lançada abrem a janela do lançamento preenchida
        (`sapatas.parametros_da_sapata`); Aplicar refaz a base em volta dos mesmos pilares, na mesma posição e ângulo
        (`sapatas.campos_redimensionados`), pelo comando `alterar` (desfazer). `aceitar(dialogo) -> bool` substitui o
        exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import comandos as cm
        from estructo.modelo import sapatas as sp
        from estructo_ui.sapatas.lancamento import DialogoSapata
        e, pav, sapata = self._achar_na_fundacao("sapatas", ident)
        if sapata is None:
            return False
        try:
            valores = sp.parametros_da_sapata(e, pav.id, sapata)
            _p, locais = sp.secoes_no_sistema_da_sapata(e, pav.id, sapata)
        except (ValueError, ZeroDivisionError) as erro:
            self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
            return False
        nomes = {p.id: p.nome for p in e.pilares}
        dialogo = DialogoSapata(valores, self, pilares=[(nomes.get(i, i), s) for i, s in zip(sapata.pilares, locais)],
                                tipo_fixo="Associada" if sapata.tipo == "Associada" else "", editar=sapata.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            dif = cm.alterar(e, ident, **sp.campos_redimensionados(e, pav.id, sapata, dialogo.valores()))
        except (ValueError, cm.ComandoRecusado) as erro:
            self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{sapata.nome} alterada", 6000)
        return True

    def editar_viga_alavanca(self, ident: str, aceitar=None) -> bool:
        """P.6i3b: dois cliques na viga alavanca abrem a janela da seção preenchida; Aplicar muda b e h pelo comando
        `alterar` (desfazer)."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import comandos as cm
        from estructo_ui.sapatas.lancamento import DialogoVigaAlavanca
        e, _pav, va = self._achar_na_fundacao("vigas_alavanca", ident)
        if va is None:
            return False
        dialogo = DialogoVigaAlavanca({"b": va.b, "h": va.h}, self, editar=va.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            dif = cm.alterar(e, ident, **dialogo.valores())
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"{va.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{va.nome} alterada: {va.b * 100:.0f}x{va.h * 100:.0f} → "
                                     f"{dif.alterados[0].depois.b * 100:.0f}x{dif.alterados[0].depois.h * 100:.0f}", 6000)
        return True

    def _encerrar_espera_de_selecao(self, silencioso: bool = False) -> None:
        """Esc ou outro comando: encerra o que espera seleção na planta (viga entre pilares, bloco)."""
        self._escolha_apoio_escada = None                 # K.10c: «Escolher na planta» dos apoios da escada
        if getattr(self, "_bloco_por_selecao", None) is not None:
            self._bloco_por_selecao = None
            if not silencioso:
                self.statusBar().showMessage("Bloco cancelado", 3000)
        if getattr(self, "_associar_pilares", False):
            self._associar_pilares = False
            if not silencioso:
                self.statusBar().showMessage("Associar pilares cancelado", 3000)
        for attr, texto in (("_sapata_por_selecao", "Sapata"), ("_viga_alavanca_por_selecao", "Viga alavanca")):
            if getattr(self, attr, None) is not None:   # P.6i2
                setattr(self, attr, None)
                if not silencioso:
                    self.statusBar().showMessage(f"{texto} cancelada", 3000)
        self._encerrar_viga_entre_pilares(silencioso)
        for p in self._plantas():
            p.confirma_selecao = False

    def calcular_bloco_selecionado(self, esforcos: dict | None = None):
        """Q.8b1: Fundações › Calcular bloco com um bloco selecionado na planta: abre a janela de cálculo do bloco do
        modelo (geometria do modelo, esforços por pilar e caso, visualizador). Devolve a janela (ou None)."""
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.calculo_modelo import JanelaBlocoDoModelo
        e = self._edificio_de_trabalho()
        ids = set(self._ids_do_modelo())
        achado = next(((pav, b) for pav in (e.pavimentos if e else []) for b in pav.blocos if b.id in ids), None)
        if achado is None:
            self.statusBar().showMessage("Selecione um bloco na planta para calcular", 5000)
            return None
        pav, bloco = achado
        try:
            from estructo.analitico.combinacoes import coeficientes_do_projeto
            janela = JanelaBlocoDoModelo(e, pav.id, bloco,
                                         parametros(self.projeto.criterios, e.norma, edificio=e.id, elemento=bloco.id),
                                         esforcos, coeficientes=coeficientes_do_projeto(self.projeto, e))
        except ValueError as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return None
        self._janela_bloco = janela
        janela.show()
        return janela

    def calcular_sapata_selecionada(self, esforcos: dict | None = None):
        """P.6i3d5b: Fundações › Calcular sapata com uma sapata selecionada na planta: abre a janela de cálculo da
        sapata do modelo (esforços por pilar e caso, resumo e avisos). Devolve a janela (ou None)."""
        from estructo.criterios import valor_efetivo
        from estructo_ui.sapatas.calculo_modelo import JanelaSapataDoModelo
        e = self._edificio_de_trabalho()
        ids = set(self._ids_do_modelo())
        achado = next(((pav, s) for pav in (e.pavimentos if e else []) for s in getattr(pav, "sapatas", ())
                       if s.id in ids), None)
        if achado is None:
            self.statusBar().showMessage("Selecione uma sapata na planta para calcular", 5000)
            return None
        pav, sapata = achado
        from estructo.analitico.combinacoes import coeficientes_do_projeto
        crit = self.projeto.criterios

        def criterio(chave):
            return float(valor_efetivo(chave, crit, e.norma, edificio=e.id, elemento=sapata.id).valor)

        janela = JanelaSapataDoModelo(e, pav.id, sapata, criterio("peso_especifico_concreto_armado"),
                                      criterio("sapatas_gama_reaterro"), esforcos,
                                      coeficientes=coeficientes_do_projeto(self.projeto, e))
        self._janela_calculo_sapata = janela
        janela.calculado.connect(lambda r, s=sapata: self._guardar_calculo_sapata(s, r))
        if janela.resultado is not None:
            self._guardar_calculo_sapata(sapata, janela.resultado)
        janela.show()
        return janela

    def _assinatura_sapata(self, sapata):
        """P.6i3d5c: o que o cálculo da sapata usou do modelo: ela mesma, os materiais efetivos (fck, fyk, cobrimento,
        que podem vir do edifício) e as seções dos pilares que nascem nela."""
        import copy
        from estructo.fundacoes.sapatas.calculo import materiais
        from estructo.modelo.sapatas import secao_do_pilar
        e = self._edificio_de_trabalho()
        pav = next((p for p in (e.pavimentos if e else []) if sapata in getattr(p, "sapatas", ())), None)
        try:
            secoes = tuple(tuple(map(tuple, secao_do_pilar(e, p, pav.id))) for p in e.pilares if p.id in sapata.pilares)
            return copy.deepcopy(sapata), materiais(e, sapata), secoes
        except (AttributeError, ValueError, TypeError, IndexError):
            return None

    def calcular_muro_selecionado(self):
        """P.6c8d1: Geotecnia › Contenções › Calcular muro com um muro selecionado na planta: abre a janela de cálculo
        (estabilidade e dimensionamento em cada etapa, `fundacoes.muros.central`). Devolve a janela (ou None)."""
        from estructo_ui.janelas.calculo_muro import JanelaCalculoMuro
        e, pav, muro = self._fundacao_selecionada("muros")
        if muro is None:
            self.statusBar().showMessage("Selecione um muro de arrimo na planta para calcular", 5000)
            return None
        janela = JanelaCalculoMuro(self.projeto, e, pav.id, muro)
        self._janela_calculo_muro = janela
        janela.calculado.connect(lambda r, m=muro: self._guardar_calculo_muro(m, r))
        if janela.resultado is not None:
            self._guardar_calculo_muro(muro, janela.resultado)
        janela.show()
        return janela

    def _guardar_calculo_muro(self, muro, resultado) -> None:
        """P.6c8d1: o último cálculo do muro, com uma cópia dele na hora (o arranjo só vale para o mesmo muro)."""
        import copy
        if not hasattr(self, "_calculos_muro"):
            self._calculos_muro = {}
        self._calculos_muro[muro.id] = (copy.deepcopy(muro), resultado)

    def dados_do_detalhamento_do_muro(self, muro, pav=None):
        """P.6c8d2: os dados do detalhamento do muro (`aplicacoes.do_modelo.dados_do_muro`) com o arranjo do último
        cálculo, se ele ainda vale; senão None (o P.6c5 abre o editor com eles). Vale quando o muro é o mesmo e o
        cálculo refeito agora, com o edifício e os critérios atuais (fck das fundações, CAA, empuxo, γ…), dá o mesmo
        arranjo com os mesmos materiais: o que o muro herda do edifício também invalida o arranjo guardado."""
        from estructo.aplicacoes.do_modelo import dados_do_muro
        from estructo.fundacoes.muros.central import calcular_muro
        guardado = getattr(self, "_calculos_muro", {}).get(muro.id)
        e = self._edificio_de_trabalho()
        if guardado is None or guardado[0] != muro or guardado[1].erro is not None or e is None:
            return None
        agora = calcular_muro(self.projeto, e, muro)
        try:
            pid = pav.id if pav is not None else None
            antes, depois = dados_do_muro(muro, guardado[1], e, pid), dados_do_muro(muro, agora, e, pid)
        except ValueError:
            return None
        return antes if antes == depois else None

    def _guardar_calculo_sapata(self, sapata, resultado) -> None:
        """P.6i3d5c: o último cálculo da sapata, com a assinatura dela na hora (a armadura só vale para a mesma)."""
        if not hasattr(self, "_calculos_sapata"):
            self._calculos_sapata = {}
        self._calculos_sapata[sapata.id] = (self._assinatura_sapata(sapata), resultado)

    def armadura_calculada_da_sapata(self, sapata) -> dict | None:
        """P.6i3d5c: a envoltória da armadura inferior do último cálculo, se nada do que ele usou mudou desde então."""
        guardado = getattr(self, "_calculos_sapata", {}).get(sapata.id)
        if (guardado is None or guardado[0] is None or guardado[0] != self._assinatura_sapata(sapata)
                or guardado[1].erro is not None):
            return None
        if guardado[1].motor is not None:                  # Q.9g4: associada pelo motor do SapataCalc
            return guardado[1].motor["envoltoria"]
        arm = {eixo: arr for eixo, (arr, _comb) in guardado[1].armadura.items() if arr is not None}
        return arm or None

    def abrir_calculadora_bloco(self) -> None:
        """P.12c: calculadora de bloco sobre estacas isolado, em janela própria (não altera o modelo)."""
        from estructo_ui.blocos.calculadora import CalculadoraBloco
        self._calculadora_bloco = vigiar_verificacao(CalculadoraBloco())
        self._calculadora_bloco.show()

    def abrir_calculadora_sapata(self):
        """P.12b1: calculadora de sapata isolada, em janela própria (não altera o modelo). γc, γ do reaterro e os
        coeficientes das combinações vêm dos critérios do projeto aberto; sem projeto, dos padrões."""
        from estructo.criterios import POR_CHAVE, valor_efetivo
        from estructo_ui.sapatas.calculadora import CalculadoraSapata
        chaves = ("peso_especifico_concreto_armado", "sapatas_gama_reaterro")
        gama_c, gama_r = (float(POR_CHAVE[k].padrao) for k in chaves)
        coef = None
        e = self._edificio_de_trabalho() if self.projeto else None
        if e is not None:
            from estructo.analitico.combinacoes import coeficientes_do_projeto
            crit = self.projeto.criterios
            gama_c, gama_r = (float(valor_efetivo(k, crit, e.norma, edificio=e.id).valor) for k in chaves)
            coef = coeficientes_do_projeto(self.projeto, e)
        self._calculadora_sapata = vigiar_verificacao(CalculadoraSapata(gama_c, gama_r, coef))
        self._calculadora_sapata.show()
        return self._calculadora_sapata

    def abrir_calculadora_alavanca(self):
        """P.12b2: calculadora de viga alavanca isolada. Ainda não há motor de dimensionamento da viga alavanca (os
        esforços chegam com o G04T/G10A): abre o editor da sapata de divisa com viga alavanca (P.6a4) fora do modelo,
        com a armadura informada, e o título diz que ela não foi dimensionada. Nada entra no projeto."""
        from estructo_ui.janelas.alavanca import JanelaAlavanca
        janela = JanelaAlavanca(None, parent=self)
        janela.setWindowTitle("Calculadora — viga alavanca (armadura informada, não dimensionada)")
        vigiar_verificacao(janela)
        janela.show()
        self._calculadora_alavanca = janela
        return janela

    # --- comportamento -----------------------------------------------------------------
    def _ligar_comandos(self) -> None:
        r = self.registro
        r.definir_acao("janela.restaurar_layout", self.restaurar_layout_padrao)
        r.definir_acao("projeto.novo", self.novo_projeto)
        r.definir_acao("projeto.abrir", self.abrir_projeto)
        r.definir_acao("projeto.salvar", self.salvar_projeto)
        r.definir_acao("projeto.edificio", self.editar_edificio)
        r.definir_acao("projeto.pavimentos", self.editar_edificio)
        r.definir_acao("projeto.novo_edificio", self.novo_edificio)
        r.definir_acao("projeto.unidades", self.editar_unidades)
        r.definir_acao("modelagem.padrao_titulos", self.editar_padroes_titulo)
        r.definir_acao("ver.tema", self.trocar_tema)                                   # D.2M
        r.definir_acao("ver.lado_a_lado", self._mostrar_menu_arranjo)
        r.definir_acao("ver.plotagem", self.alternar_plotagem)
        r.definir_acao("ver.verificacao", self.alternar_verificacao)                # J.14b
        r.definir_acao("ver.parametros", self.editar_parametros_visualizacao)
        r.definir_acao("ver.estilos_plotagem", self.editar_estilos_plotagem)
        r.definir_acao("modelo.parametros_visualizacao", lambda: self.editar_parametros_planta())
        r.definir_acao("projeto.materiais", self.editar_materiais)
        # projeto.secoes saiu (22/11/2026): a seção é do elemento; `editar_secoes` fica para o catálogo antigo
        r.definir_acao("projeto.criterios", self.editar_criterios)
        r.definir_acao("fundacoes.calcular_bloco", self.calcular_bloco_selecionado)       # Q.8b1
        r.definir_acao("fundacoes.calcular_sapata", self.calcular_sapata_selecionada)    # P.6i3d5b
        r.definir_acao("calculadora.bloco", self.abrir_calculadora_bloco)                # P.12c
        r.definir_acao("calculadora.sapata", self.abrir_calculadora_sapata)              # P.12b1
        r.definir_acao("calculadora.alavanca", self.abrir_calculadora_alavanca)          # P.12b2
        r.definir_acao("fundacoes.associar_pilares", self.iniciar_associar_pilares)       # 13/11/2026
        r.definir_acao("modelagem.fundacao", self.lancar_bloco)                          # Q.2b2
        r.definir_acao("fundacoes.sapata", self.lancar_sapata)                          # P.6i2
        r.definir_acao("fundacoes.viga_alavanca", self.lancar_viga_alavanca)            # P.6i2
        r.definir_acao("projeto.criterios_alterados", lambda: self.editar_criterios(so_alterados=True))
        r.definir_acao("calculadora.viga", self.abrir_calculadora_viga)                 # V.13b (D-289)
        r.definir_acao("calculadora.pilar", self.abrir_calculadora_pilar)               # U.12e
        r.definir_acao("calculadora.secao_obliqua", self.abrir_secao_obliqua)          # U.12f1
        self.ribbon.criteriosPedidos.connect(self.editar_criterios)
        r.definir_acao("programa.configuracoes", self.abrir_configuracoes)
        r.definir_acao("programa.sobre", self.abrir_sobre)
        self.barra_topo.versao.clicked.connect(self._clicar_versao)
        r.definir_acao("programa.camadas", self.editar_camadas)
        r.definir_acao("projeto.tabela_cargas", self.editar_tabela_cargas)
        r.definir_acao("lajes.carregamentos", self.editar_cargas_do_elemento)
        r.definir_acao("modelagem.carga_distribuida", self.editar_cargas_do_elemento)
        r.definir_acao("cargas.ler", self.mostrar_somatorio_cargas)
        r.definir_acao("analise.modelo_analitico", self.abrir_modelo_analitico)
        # fatia 1 (17/11/2026): visualizador de grelha do pavimento e dimensionamento das vigas pela grelha
        r.definir_acao("analise.diagramas", lambda: self.abrir_visualizador_grelha("M"))
        r.definir_acao("analise.deformada", lambda: self.abrir_visualizador_grelha("w"))
        r.definir_acao("analise.reacoes", lambda: self.abrir_visualizador_grelha("R"))
        r.definir_acao("dimensionamento.vigas.processar", self.dimensionar_vigas)
        r.definir_acao("dimensionamento.vigas.resultados", self.mostrar_resultados_vigas)
        r.definir_acao("dimensionamento.pilares.processar", self.dimensionar_pilares)      # fatia de pilares
        r.definir_acao("dimensionamento.pilares.resultados", self.mostrar_resultados_pilares)
        r.definir_acao("dimensionamento.fundacoes.processar", self.dimensionar_fundacoes)   # sapatas e blocos
        r.definir_acao("dimensionamento.fundacoes.resultados", self.mostrar_resultados_fundacoes)
        r.definir_acao("analise.diagramas_viga", self.abrir_diagramas_viga)
        r.definir_acao("projeto.biblioteca_salvar", self.salvar_biblioteca)
        r.definir_acao("projeto.biblioteca_aplicar", self.aplicar_biblioteca)
        # 22/11/2026 (Eng. Rodrigo): a durabilidade (CAA, controle, cobrimentos) é do edifício; o botão abre a aba
        # Cobrimentos dos Dados do edifício de trabalho, sem repetir a tabela numa janela do projeto
        r.definir_acao("projeto.durabilidade", lambda: self.editar_edificio(
            getattr(self._edificio_de_trabalho(), "id", None), aba="Cobrimentos"))
        r.definir_acao("projeto.incendio", self.editar_durabilidade)
        r.definir_acao("janela.paineis", self._mostrar_menu_paineis)
        r.definir_acao("editar.desfazer", self.desfazer_modelo)
        r.definir_acao("editar.refazer", self.refazer_modelo)
        r.definir_acao("programa.pesquisar", self._focar_pesquisa)
        for id_comando in OPCOES_DO_COMANDO:
            r.definir_acao(id_comando, lambda i=id_comando: self.iniciar_comando(i))
        r.definir_acao("edificio.editar", lambda: self._editar_edificio_selecionado("edificio"))
        r.definir_acao("pavimento.editar", lambda: self._editar_edificio_selecionado("pavimento"))
        r.definir_acao("pavimento.tornar_atual", self._tornar_pavimento_atual)
        r.definir_acao("material.editar", self.editar_materiais)
        r.definir_acao("secao.editar", self.editar_secoes)
        r.definir_acao("projeto.funcionalidades", self.editar_funcionalidades)
        # aba Modelo (D.2J)
        r.definir_acao("modelo.pavimento_atual", self._escolher_pavimento_atual)
        r.definir_acao("modelo.pavimento_acima", lambda: self.mudar_pavimento(-1))
        r.definir_acao("modelo.pavimento_abaixo", lambda: self.mudar_pavimento(+1))
        r.definir_acao("modelo.referencias_visiveis", self.alternar_referencias)
        self.referencias_visiveis = True
        if "modelo.referencias_visiveis" in self.ribbon.botoes:
            self.ribbon.botoes["modelo.referencias_visiveis"].setCheckable(True)
            self.ribbon.botoes["modelo.referencias_visiveis"].setChecked(True)
        # o 3D do modelador é o mesmo da aba Ver (G02): um comando só por trás dos dois botões
        r.definir_acao("modelo.visualizacao_3d", lambda: r.executar("ver.vista3d"))
        r.definir_acao("editar.filtro", self._mostrar_filtro_selecao)
        for chave, tipo in FILTROS_RAPIDOS.items():           # pedido de 11/11/2026 19h49
            r.definir_acao(chave, lambda t=tipo: self.alternar_filtro_rapido(t))
        self._marcar_filtros_rapidos()
        r.definir_acao("modelo.capturas", lambda: self._mostrar_menu(self.menu_capturas, "modelo.capturas"))
        r.definir_acao("modelo.transformacao_global", self.transformacao_global)   # J.19c
        r.definir_acao("modelagem.consistencia", self.consistencia_da_planta)
        r.definir_acao("modelagem.central", self.atualizar_central)          # P.13b
        # J.6 (5.1, MOD-04): marcadores clicáveis das ocorrências da consistência, ligados por padrão
        r.definir_acao("modelagem.marcadores", lambda: self.mostrar_marcadores(not self.marcadores_visiveis))
        self.marcadores_visiveis = True
        if "modelagem.marcadores" in self.ribbon.botoes:
            self.ribbon.botoes["modelagem.marcadores"].setCheckable(True)
            self.ribbon.botoes["modelagem.marcadores"].setChecked(True)
        # J.1o (PLA-45): renumerar pelo CG
        r.definir_acao("pilares.renumerar", lambda: self.renumerar("Pilar"))
        r.definir_acao("vigas.apoios", self.iniciar_apoios)
        r.definir_acao("editar.mover", self.mover_selecao)
        r.definir_acao("ferramentas.medir", self.medir_distancia)
        r.definir_acao("ferramentas.estilos_planta", self.editar_estilos_planta)   # 10/11/2026 05h11
        r.definir_acao("lajes.bordo", self.iniciar_bordo)
        r.definir_acao("lajes.escada", self.iniciar_escada)
        from estructo_ui import enchimentos_planta as ench          # P.14: enchimentos das lajes
        r.definir_acao("lajes.enchimentos", lambda: ench.abrir_catalogo(self))
        r.definir_acao("lajes.distribuir_nervuras", lambda: ench.iniciar_distribuir(self))
        r.definir_acao("lajes.inserir_cubeta", lambda: ench.iniciar_cubeta(self))
        r.definir_acao("lajes.vigotas_justapostas", lambda: ench.iniciar_justapostas(self))
        r.definir_acao("lajes.apagar_enchimentos", lambda: ench.apagar_todos(self))
        r.definir_acao("geotecnia.muro_arrimo", self.iniciar_muro)          # P.6c2
        r.definir_acao("geotecnia.cortina_estacas", self.iniciar_cortina)   # P.6h1
        r.definir_acao("geotecnia.sondagem", self.iniciar_sondagem)         # P.17f
        r.definir_acao("geotecnia.perfil_solo", self.abrir_perfil_solo)     # P.17f
        r.definir_acao("geotecnia.verificar", self.calcular_muro_selecionado)   # P.6c8d1
        r.definir_acao("modelagem.abertura", lambda: self.iniciar_abertura())
        r.definir_acao("editar.copiar", self.copiar_selecao)
        r.definir_acao("editar.espelhar", self.espelhar_selecao)
        r.definir_acao("editar.rodar", self.rodar_selecao)                        # J.4
        r.definir_acao("editar.escalar", self.escalar_selecao)                    # J.13
        r.definir_acao("editar.semelhantes", self.selecionar_semelhantes)         # J.4
        r.definir_acao("editar.estender", self.estender_selecao)
        r.definir_acao("pilares.nascer_morrer", self.nascer_morrer)
        r.definir_acao("editar.converter", self.converter_elementos)
        r.definir_acao("desenho.linha", self.iniciar_linha)
        for forma in FORMAS_DESENHO:
            r.definir_acao(f"desenho.{forma}", lambda f=forma: self.iniciar_forma(f))
        for anotacao in ANOTACOES_DESENHO:
            if anotacao not in ("nivel_laje", "furo_viga", "dividir_viga", "ajustar_face", "viga_viga", "carga_pontual", "cobertura", "impacto_pilar",
                                "parede_laje", "carga_viga", "carga_regiao", "adicional_laje", "reservatorio",
                                "detalhes_tipicos",         # J.20: o detalhe abre a biblioteca antes do clique
                                *vol_ui.COMANDOS):                       # esses são das abas Lajes e Vigas
                r.definir_acao(f"desenho.{anotacao}", lambda a=anotacao: self.iniciar_anotacao(a))
        r.definir_acao("desenho.cota_parametrica", self.alternar_cota_parametrica)   # 11/11/2026
        r.definir_acao("vigas.inverter", self.inverter_vigas)                      # J.15h
        r.definir_acao("vigas.unir", self.unir_vigas)                              # J.15j
        r.definir_acao("desenho.estilo_cota", self.editar_estilo_cota)
        r.definir_acao("desenho.estilos_anotacao", self.editar_estilos_anotacao)
        r.definir_acao("desenho.detalhes_tipicos", self.abrir_detalhes_tipicos)        # J.20
        r.definir_acao("armaduras.muro", self.abrir_muro)                              # P.6c5a
        r.definir_acao("armaduras.escada", self.abrir_escada)                          # P.6g3
        r.definir_acao("armaduras.detalhar", self.detalhar_elementos)                  # P.15a
        r.definir_acao("detalhamento.armaduras", self.abrir_armaduras_da_selecao)      # pedido de 23/11/2026
        r.definir_acao("armaduras.sapata", self.abrir_sapata)                          # P.6a3b
        r.definir_acao("armaduras.alavanca", self.abrir_alavanca)                      # P.6a4d2c
        r.definir_acao("ferramentas.blocos", self.gerenciar_detalhes_tipicos)
        r.definir_acao("projeto.esquema_plotagem", self.editar_esquema_plotagem)  # J.14c
        r.definir_acao("projeto.config_dwg", self.editar_config_dwg)              # J.14d
        r.definir_acao("documentacao.planta_dxf", self.exportar_planta_dxf)       # P.7l1
        r.definir_acao("documentacao.exportar", lambda: self.emitir_folhas())    # P.7l (DOC-19)
        r.definir_acao("desenho.malha_eixos", self.malha_de_eixos)                 # J.3i
        r.definir_acao("desenho.eixos_pilares", self.eixos_pelos_pilares)          # 21/11/2026
        r.definir_acao("modelagem.eixos", self.malha_de_eixos)
        r.definir_acao("modelagem.inserir_eixo", lambda: self.iniciar_anotacao("eixo"))
        r.definir_acao("lajes.nivel", lambda: self.iniciar_anotacao("nivel_laje"))
        r.definir_acao("vigas.furos", lambda: self.iniciar_anotacao("furo_viga"))   # J.3b
        r.definir_acao("modelagem.carga_pontual", lambda: self.iniciar_anotacao("carga_pontual"))   # D-461
        r.definir_acao("cargas.plano_cobertura", lambda: self.iniciar_anotacao("cobertura"))       # D-464
        r.definir_acao("cargas.impacto", lambda: self.iniciar_anotacao("impacto_pilar"))           # D-465
        r.definir_acao("cargas.parede_laje", lambda: self.iniciar_anotacao("parede_laje"))         # D-467
        r.definir_acao("cargas.linear_viga", lambda: self.iniciar_anotacao("carga_viga"))          # D-467
        r.definir_acao("cargas.area_regiao", lambda: self.iniciar_anotacao("carga_regiao"))       # D-468
        r.definir_acao("cargas.adicional_laje", lambda: self.iniciar_anotacao("adicional_laje"))   # D-468
        r.definir_acao("cargas.reservatorio", lambda: self.iniciar_anotacao("reservatorio"))       # D-470
        r.definir_acao("cargas.casos", self.editar_casos_carga)                    # D-460
        r.definir_acao("vigas.dividir", lambda: self.iniciar_anotacao("dividir_viga"))   # J.15i
        r.definir_acao("vigas.ajustar_face", lambda: self.iniciar_anotacao("ajustar_face"))   # J.15k
        r.definir_acao("vigas.viga_viga", lambda: self.iniciar_anotacao("viga_viga"))         # J.15o
        for anotacao, ident in vol_ui.COMANDOS.items():                                  # N.2: volumetria
            r.definir_acao(ident, lambda a=anotacao: self.iniciar_anotacao(a))
        for ident, acao in vol_ui.ACOES.items():                                         # N.4c3: grupo
            r.definir_acao(ident, lambda a=acao: a(self))
        r.definir_acao("editar.colar", self.colar)
        r.definir_acao("ver.vista3d_janela", self.abrir_vista3d_em_janela)            # pedido de 11/11/2026 18h37
        r.definir_acao("modelagem.copiar_planta", self.copiar_planta)                  # pedido de 11/11/2026 19h14
        r.definir_acao("pilares.dados", lambda: self.dados_do_lancamento("modelagem.pilar"))   # 18h44
        r.definir_acao("vigas.dados", lambda: self.dados_do_lancamento("modelagem.viga"))
        r.definir_acao("lajes.dados", lambda: self.dados_do_lancamento("modelagem.laje"))
        r.definir_acao("colocar.viga.entre_pilares", self.iniciar_viga_entre_pilares)       # 18h38
        # P.16a: os modos da aba «Colocar» e os comandos do modelador que já tinham o motor
        r.definir_acao("colocar.pilar.ponto", lambda: self.iniciar_comando("modelagem.pilar"))
        r.definir_acao("colocar.viga.linha", lambda: self.iniciar_comando("modelagem.viga"))
        r.definir_acao("colocar.viga.cadeia", self.colocar_viga_em_cadeia)                  # P.16b
        r.definir_acao("vigas.inserir_face_inferior", lambda: self.colocar_viga_alinhada("inferior"))
        r.definir_acao("vigas.inserir_face_superior", lambda: self.colocar_viga_alinhada("superior"))
        r.definir_acao("pilares.ponto_insercao", lambda: self.modificar_insercao_pilar("F2"))
        r.definir_acao("pilares.rotacionar", lambda: self.modificar_insercao_pilar("F4"))
        r.definir_acao("colocar.laje.contorno", lambda: self.colocar_laje("contorno"))
        r.definir_acao("colocar.laje.ponto_interno", lambda: self.colocar_laje("ponto"))
        r.definir_acao("colocar.laje.retangulo", lambda: self.colocar_laje("retangulo"))
        r.definir_acao("pilares.editar", lambda: self.editar_selecionado(("Pilar",), "Editar pilar"))
        r.definir_acao("vigas.editar", lambda: self.editar_selecionado(("Viga",), "Editar viga"))
        r.definir_acao("lajes.editar", lambda: self.editar_selecionado(("Laje",), "Editar laje"))
        for ident, rotulo in (("fundacoes.dados", "Dados da fundação"), ("fundacoes.alterar", "Alterar fundação")):
            r.definir_acao(ident, lambda rotulo=rotulo: self.editar_selecionado(FUNDACOES_EDITAVEIS, rotulo))
        r.definir_acao("lajes.aberturas", self.iniciar_abertura)
        r.definir_acao("ver.distancia", self.medir_distancia)
        r.definir_acao("ver.vista3d", self.mostrar_vista3d)
        r.definir_acao("modelagem.numeracao", lambda: self._mostrar_menu(self.menu_renumerar(), "modelagem.numeracao"))
        r.definir_acao(COMANDO_MODIFICAR, self.barra_opcoes.cancelar)
        r.definir_acao("ver.minimizar_ribbon", lambda: self.minimizar_ribbon())   # D.2R
        r.definir_acao("ver.area_maxima", self.area_maxima)
        r.definir_acao("documentacao.anotacoes", self.editar_anotacoes)              # D.2O.1
        r.definir_acao("bim.compatibilizacao", lambda: self.editar_anotacoes(compatibilizacao=True))
        r.definir_acao("documentacao.criar_folha", self.criar_folha)                 # D.2O.2
        r.definir_acao("documentacao.lista_emissao", self.editar_lista_emissao)
        r.definir_acao("documentacao.memorial", self.abrir_memorial)
        r.definir_acao("documentacao.criterios_pranchas", self.editar_criterios_pranchas)   # D.2O.3
        r.definir_acao("ferramentas.compactar", lambda: self.compactar_modelo())      # FER-01 (H.5)
        r.definir_acao("ferramentas.restaurar", lambda: self.restaurar_modelo())
        r.definir_acao("ferramentas.limpar_edificio", lambda: self.limpar_edificio())   # 22/11/2026, D-459
        r.definir_acao("analise.processar", self.processar)
        r.definir_acao("modelo.processar_pavimento", lambda: self.processar(so_pavimento=True))
        # thread «Interface e funções» (15/11/2026): os comandos do modelador e das vistas que estavam em construção
        from estructo_ui.comandos_modelador import ComandosModelador
        self.comandos_modelador = ComandosModelador(self)
        self.comandos_modelador.registrar(r)
        r.funcionalidade_ligada = self.ribbon.disponivel
        r.funcionalidadeDesligada.connect(self.oferecer_funcionalidade)
        r.emConstrucao.connect(self._comando_em_construcao)
        # P.10 (Eng. Rodrigo, 13/11/2026): botão em construção bloqueado para clique; o atalho e a linha de comando
        # continuam avisando «em construção» pelo registro
        self.ribbon.marcar_em_construcao(r.implementado)
        r.acaoDefinida.connect(lambda _i: self.ribbon.marcar_em_construcao())
        r.executado.connect(lambda i: setattr(self, "_ultimo_comando", i) if i in REPETIVEIS else None)
        self.barra_opcoes.aceito.connect(self._opcoes_aceitas)
        self.barra_opcoes.recusado.connect(self._opcoes_recusadas)
        self.barra_opcoes.cancelado.connect(self._comando_cancelado)
        self.barra_opcoes.tecla.connect(self._tecla_lancamento)
        # Delete apaga os elementos selecionados (Eng. Rodrigo, 09/11/2026); só nas vistas centrais, para não roubar a
        # tecla dos campos e tabelas dos painéis
        self.atalho_apagar = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.centralWidget())
        self.atalho_apagar.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.atalho_apagar.activated.connect(self.apagar_selecao)
        self.atalho_cancelar = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.atalho_cancelar.activated.connect(self.barra_opcoes.cancelar)
        self.atalho_cancelar.setEnabled(False)   # só com comando ativo: Esc segue normal nas tabelas
        # 22/11/2026 20h25: Esc cancela e fecha as janelas soltas; todo comando executado vira o último (repetir)
        from estructo_ui.teclas_globais import FiltroEsc
        self.filtro_esc = FiltroEsc(self)
        QApplication.instance().installEventFilter(self.filtro_esc)
        r.executado.connect(self._lembrar_comando)
        # 21/11/2026: Shift+F10 liga e desliga o Ortogonal em qualquer ponto da janela, também com comando em andamento
        self.atalho_ortogonal = QShortcut(QKeySequence("Shift+F10"), self)
        self.atalho_ortogonal.activated.connect(self.alternar_ortogonal)
        for comando in r.todos():
            acao = r.qaction(comando.id, self)
            if self._tecla_simples(r.atalho(comando.id)) or comando.id in ATALHOS_DAS_VISTAS:
                # P, V, L...: só nas vistas, para não roubar a digitação em tabelas, listas e campos
                acao.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                self.centralWidget().addAction(acao)
            else:
                self.addAction(acao)
        for id_, botao in self.barra_topo.botoes.items():
            botao.setToolTip(f"{r.obter(id_).rotulo} ({r.atalho(id_)})" if r.atalho(id_) else r.obter(id_).rotulo)
        for id_, botao in self.ribbon.botoes.items():
            if r.atalho(id_):
                botao.setToolTip(f"{botao.text()} ({r.atalho(id_)})")
        self.menu_arquivo = QMenu("Arquivo", self)
        self.menu_arquivo.setObjectName("menuArquivo")
        # 16/11/2026: o grupo Interface saiu da aba Ver; tema e layout ficam também à mão no Arquivo
        for id_ in ("projeto.novo", "projeto.abrir", "projeto.salvar", None, "programa.configuracoes", "ver.tema",
                    "janela.restaurar_layout", None, "programa.sobre"):
            if id_ is None:
                self.menu_arquivo.addSeparator()
            else:
                self.menu_arquivo.addAction(r.qaction(id_, self))
        self.barra_topo.arquivo.setMenu(self.menu_arquivo)
        self.grupo_desfazer.canUndoChanged.connect(self.barra_topo.botoes["editar.desfazer"].setEnabled)
        self.grupo_desfazer.canRedoChanged.connect(self.barra_topo.botoes["editar.refazer"].setEnabled)
        self.barra_topo.botoes["editar.desfazer"].setEnabled(False)
        self.barra_topo.botoes["editar.refazer"].setEnabled(False)
        # Busca universal na barra superior (D.2B.5): o modelo do completador é refeito a cada tecla
        self._resultados_busca: list[Resultado] = []
        self.modelo_busca = QStandardItemModel(self)
        self.completador = QCompleter(self.modelo_busca, self)
        self.completador.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completador.setMaxVisibleItems(16)
        self.completador.popup().setObjectName("listaBusca")
        self.completador.popup().setMinimumWidth(520)   # caminho e atalho não cabem nos 260 px do campo
        self.completador.setWidget(self.barra_topo.pesquisa)
        self.completador.activated[QModelIndex].connect(self._ao_escolher_na_busca)
        self.barra_topo.pesquisa.textEdited.connect(self._atualizar_busca)
        self.barra_topo.pesquisa.returnPressed.connect(
            lambda: self._executar_da_pesquisa(self.barra_topo.pesquisa.text()))

    @staticmethod
    def _tecla_simples(atalho: str) -> bool:
        from PySide6.QtGui import QKeySequence
        sequencia = QKeySequence(atalho)
        if sequencia.isEmpty():
            return False
        return sequencia[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier

    def _focar_pesquisa(self) -> None:
        self.barra_topo.pesquisa.setFocus()
        self.barra_topo.pesquisa.selectAll()

    def _atualizar_busca(self, texto: str) -> None:
        self._resultados_busca = buscar(texto, self.registro, self.projeto)
        self.modelo_busca.clear()
        grupo = None
        for i, r in enumerate(self._resultados_busca):
            if r.grupo != grupo:
                grupo = r.grupo
                cabecalho = QStandardItem(grupo.upper())
                cabecalho.setFlags(Qt.ItemFlag.NoItemFlags)
                fonte = cabecalho.font()
                fonte.setBold(True)
                cabecalho.setFont(fonte)
                self.modelo_busca.appendRow(cabecalho)
            item = QStandardItem(r.texto)
            item.setData(i, Qt.ItemDataRole.UserRole)
            self.modelo_busca.appendRow(item)
        if self._resultados_busca:
            self.completador.complete()
            # o índice atual começa no cabeçalho do grupo: vai para o primeiro resultado
            for linha in range(self.modelo_busca.rowCount()):
                if self.modelo_busca.item(linha).data(Qt.ItemDataRole.UserRole) is not None:
                    self.completador.popup().setCurrentIndex(self.modelo_busca.index(linha, 0))
                    break
        else:
            self.completador.popup().hide()

    def _ao_escolher_na_busca(self, indice: QModelIndex) -> None:
        posicao = indice.data(Qt.ItemDataRole.UserRole)
        if posicao is not None and 0 <= posicao < len(self._resultados_busca):
            self.executar_resultado(self._resultados_busca[posicao])
        elif self._resultados_busca:   # cabeçalho: o primeiro resultado
            self.executar_resultado(self._resultados_busca[0])

    def _executar_da_pesquisa(self, texto: str) -> None:
        """Enter sem escolher na lista: o primeiro resultado."""
        atual = self.completador.popup().currentIndex()
        if self.completador.popup().isVisible() and atual.data(Qt.ItemDataRole.UserRole) is not None:
            return   # há resultado marcado na lista: o completador já trata a escolha
        resultados = buscar(texto, self.registro, self.projeto)
        if not resultados:
            self.statusBar().showMessage(f"Nenhum comando ou item encontrado para '{texto}'", 4000)
            return
        self.executar_resultado(resultados[0])

    def executar_resultado(self, resultado: Resultado) -> None:
        self.barra_topo.pesquisa.clear()
        self.completador.popup().hide()
        if resultado.tipo == "comando":
            self.registro.executar(resultado.alvo[0])
        elif resultado.tipo == "criterio":
            self.editar_criterios(assunto=resultado.rotulo, chaves=resultado.alvo)
        else:
            dado = ("pavimento", *resultado.alvo) if resultado.tipo == "pavimento" else (resultado.tipo, resultado.alvo[0])
            self.selecionar_na_arvore(dado)
            if resultado.tipo == "pavimento":
                self._tornar_pavimento_atual()

    def selecionar_na_arvore(self, dado: tuple) -> bool:
        pendentes = [self.modelo_arvore.item(0)]
        while pendentes:
            item = pendentes.pop()
            if item.data() == dado:
                pai = item.parent()
                while pai is not None:
                    self.arvore.expand(pai.index())
                    pai = pai.parent()
                self.arvore.setCurrentIndex(item.index())
                # I.4: o item pode já ser o atual sem estar selecionado (o 3D tirou da seleção ao ocultar)
                from PySide6.QtCore import QItemSelectionModel
                self.arvore.selectionModel().select(item.index(), QItemSelectionModel.SelectionFlag.ClearAndSelect)
                self.arvore.scrollTo(item.index())
                return True
            pendentes.extend(item.child(i) for i in range(item.rowCount()))
        return False

    def _ao_trocar_aba(self, indice: int) -> None:
        if self.ribbon.etapa_atual:
            nome = etapa(self.ribbon.etapa_atual).nome
            self.barra_topo.ambiente.setText(f"{nome} › {self.ribbon.tabText(indice)}")

    # --- etapas (ADR-0003, ACESSO-FERRAMENTAS 3.3) ------------------------------------------
    def _montar_barra_de_etapas(self) -> None:
        # Faixa horizontal logo abaixo da barra superior (pedido do Eng. Rodrigo em 07/11/2026:
        # a barra vertical da esquerda sai, a lateral fica para a árvore de edifícios)
        barra = QToolBar("Etapas", self)
        barra.setObjectName("barraEtapas")
        barra.setOrientation(Qt.Orientation.Horizontal)
        barra.setMovable(False)
        barra.setFloatable(False)
        barra.setIconSize(QSize(16, 16))
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        barra.toggleViewAction().setVisible(False)   # não sai pelo menu de painéis
        self.grupo_etapas = QActionGroup(self)
        self.grupo_etapas.setExclusive(True)
        self.acoes_etapa: dict[int, object] = {}
        for e in ETAPAS:
            id_comando = f"etapa.{e.numero}"
            acao = self.registro.qaction(id_comando, self)
            acao.setCheckable(True)
            acao.setIcon(icone_claro(e.icone))
            acao.setIconText(e.nome)   # sem número (pedido do Eng. Rodrigo, 07/11/2026)
            atalho = self.registro.atalho(id_comando)
            acao.setToolTip(f"Etapa {e.numero}: {e.nome} ({atalho})" if atalho else f"Etapa {e.numero}: {e.nome}")
            self.grupo_etapas.addAction(acao)
            barra.addAction(acao)
            self.registro.definir_acao(id_comando, lambda n=e.numero: self.trocar_etapa(n))
            self.acoes_etapa[e.numero] = acao
        self.barra_etapas = barra
        self._coluna_topo.insertWidget(1, barra)

    @property
    def etapa_atual(self) -> int:
        return self.ribbon.etapa_atual

    def trocar_etapa(self, numero: int) -> None:
        """Troca o ribbon da etapa. Pavimento, seleção, vistas e inspector ficam (regra 3.1.4)."""
        self.ribbon.mostrar_etapa(numero)
        self.acoes_etapa[numero].setChecked(True)
        self._ao_trocar_aba(self.ribbon.currentIndex())

    # --- aba contextual e comando ativo (3.5 e 3.6) ----------------------------------------
    @staticmethod
    def _tipo_da_selecao(itens) -> str | None:
        """Tipo comum da seleção na árvore, ou None (nada, nó de grupo ou tipos diferentes)."""
        dados = [i.data() for i in itens]
        if not dados or not all(isinstance(d, tuple) for d in dados):
            return None
        tipos = {d[0] for d in dados}
        return tipos.pop() if len(tipos) == 1 else None

    def _contexto_da_selecao(self, itens) -> None:
        """Aba `Modificar | <tipo>` da seleção; com pilar, viga ou laje fica ativa a aba do tipo (PLA-43)."""
        tipo = self._tipo_da_selecao(itens)
        self.ribbon.mostrar_contexto(tipo)
        if tipo in ABA_DO_TIPO:
            self.mostrar_aba(ABA_DO_TIPO[tipo])

    def _selecionados(self, tipo: str) -> list[tuple]:
        itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
        return [i.data() for i in itens if isinstance(i.data(), tuple) and i.data()[0] == tipo]

    def _editar_edificio_selecionado(self, tipo: str) -> None:
        """Comando contextual chamado também pela busca: sem seleção, abre o primeiro edifício."""
        selecionados = self._selecionados(tipo)
        self.editar_edificio(selecionados[0][1] if selecionados else None)

    def _tornar_pavimento_atual(self) -> None:
        selecionados = self._selecionados("pavimento")
        if not selecionados:
            self.statusBar().showMessage("Selecione um pavimento na árvore", 4000)
        else:
            combo = self.barra_topo.pavimento
            combo.setCurrentIndex(max(combo.findData(selecionados[0][2]), 0))

    def iniciar_comando(self, id_comando: str) -> None:
        """Comando de criação: abre a barra de opções (o clique na planta entra no G02)."""
        self._encerrar_espera_de_selecao(silencioso=True)   # outro comando encerra a viga entre pilares e o bloco
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        rotulo = self.registro.obter(id_comando).rotulo
        # D.2R: aba "Modificar | Colocar <tipo>" enquanto o comando estiver ativo (como no Revit)
        contexto = CONTEXTO_DO_COMANDO.get(id_comando)
        if contexto is not None:
            if self._contexto_antes_do_comando is None:
                self._contexto_antes_do_comando = (self.ribbon.contexto_atual,)
            self.ribbon.mostrar_contexto(None)
            self.ribbon.mostrar_contexto(contexto)
        # sem valores lembrados: a primeira seção da lista; sem nenhuma, as dimensões padrão do modelo. 22/11/2026
        # (decisão do Eng. Rodrigo): a lista vem das b × h já usadas no edifício pelo tipo (sem o botão Seções)
        prefixo = {"modelagem.pilar": "P", "modelagem.viga": "V"}.get(id_comando, "")
        lista = self._secoes_da_barra(prefixo)
        dimensoes = {i: (b, h) for _n, i, b, h in lista}
        do_tipo = [i for _n, i, _b, _h in lista]
        padroes = {}
        if id_comando in ("modelagem.pilar", "modelagem.viga"):
            if dimensoes:
                primeira = do_tipo[0] if do_tipo else next(iter(dimensoes))
                padroes = {"secao": primeira, "b": dimensoes[primeira][0], "h": dimensoes[primeira][1]}
            elif id_comando == "modelagem.pilar":
                padroes = {"b": el.LancePilar("").b, "h": el.LancePilar("").h}
            else:
                padroes = {"b": el.Viga().b, "h": el.Viga().h}
        self.barra_opcoes.iniciar(id_comando, rotulo, perfil=self.projeto.perfil_unidades,
                                  secoes=[(n, i) for n, i, _b, _h in lista],
                                  dimensoes=dimensoes, padroes=padroes)
        # MOD-17: janela de inserção com a geometria e as configurações básicas (lembradas por tipo); resposta à D-38:
        # abre quando o tipo ainda não tem seção definida (pilar e viga: nenhuma seção "P…"/"V…" no catálogo; laje:
        # nenhum h usado nesta sessão). Com seção, o comando segue direto pela barra de opções
        # pedido de 11/11/2026 18h44: depois do primeiro lançamento (ou da janela aceita) o comando repetido usa a
        # última seção sem perguntar de novo; outra seção, só pelo botão Dados do pilar, da viga ou da laje (que
        # força a janela) ou pelas propriedades do elemento
        forcar = getattr(self, "_forcar_insercao", False)
        self._forcar_insercao = False
        sem_secao = forcar or (not self.barra_opcoes.tem_guardados(id_comando) and (
            not do_tipo if prefixo else id_comando == "modelagem.laje"))
        if sem_secao:
            from estructo_ui.janelas.insercao import JanelaInsercao
            janela = JanelaInsercao(self.barra_opcoes, rotulo, self.projeto.perfil_unidades, self)
            if not self.abrir_janela_insercao(janela):
                self.barra_opcoes.cancelar()
                return
            janela.aplicar_na_barra()
            self.barra_opcoes.guardar()                   # a seção escolhida vale para os próximos
        self.atalho_cancelar.setEnabled(True)
        self.statusBar().showMessage(f"{rotulo}: confira as opções e clique na planta (Esc cancela)", 5000)
        self._ultimo_comando = id_comando
        if id_comando in ("modelagem.pilar", "modelagem.viga", "modelagem.laje"):   # J.2: a planta passa a lançar
            modo_laje, self._modo_laje = getattr(self, "_modo_laje", "auto"), "auto"     # P.16a: aba «Colocar laje»
            modo_viga, self._modo_viga = getattr(self, "_modo_viga", "linha"), "linha"   # P.16b: «Em cadeia»
            for planta in self._plantas():
                planta.iniciar_lancamento({"modelagem.pilar": "Pilar", "modelagem.viga": "Viga"}.get(id_comando, "Laje"),
                                          modo_laje, modo_viga)

    def colocar_laje(self, modo: str) -> None:
        """P.16a: os modos da aba «Colocar laje»: Contorno (todo clique é vértice; Enter fecha), Ponto interno (o clique
        no vazio entre as vigas) e Retângulo (dois cantos opostos). Depois, o título segue o cursor como antes."""
        self._modo_laje = modo
        self.iniciar_comando("modelagem.laje")
        self._modo_laje = "auto"
        self._ultimo_comando = {"contorno": "colocar.laje.contorno", "ponto": "colocar.laje.ponto_interno",
                                "retangulo": "colocar.laje.retangulo"}[modo]     # repetir volta ao mesmo modo
        dica = {"contorno": "clique os vértices do contorno e tecle Enter",
                "ponto": "clique dentro do vazio entre as vigas e tecle Enter",
                "retangulo": "clique dois cantos opostos"}[modo]
        self.statusBar().showMessage(f"Laje: {dica}; depois clique onde fica o título (Esc cancela)", 6000)

    def colocar_viga_em_cadeia(self) -> None:
        """P.16b: «Colocar viga › Em cadeia»: cada clique fecha uma viga reta e o fim dela é o início da próxima (vigas
        separadas, não uma viga contínua poligonal); Enter ou Esc encerram a cadeia."""
        self._modo_viga = "cadeia"
        self.iniciar_comando("modelagem.viga")
        self._modo_viga = "linha"
        self._ultimo_comando = "colocar.viga.cadeia"
        self.statusBar().showMessage("Viga em cadeia: cada clique fecha uma viga e começa a próxima (Esc encerra)", 6000)

    def colocar_viga_alinhada(self, referencia: str) -> None:
        """P.16b: Vigas › Alinhada pela face inferior ou superior: o lançamento da viga com a referência já na face
        (a mesma do F2 na barra de opções)."""
        self.iniciar_comando("modelagem.viga")
        campo = self.barra_opcoes.campos.get("referencia") if self.barra_opcoes.comando == "modelagem.viga" else None
        if campo is None:
            return
        campo.definir_valor(referencia)
        self._ultimo_comando = f"vigas.inserir_face_{referencia}"
        for planta in self._plantas():
            planta._atualizar_marcador()

    def modificar_insercao_pilar(self, tecla: str) -> bool:
        """P.16b: Pilares › Ponto de inserção (F2) e Ângulo de inserção (F4): no lançamento do pilar, o mesmo que a
        tecla; fora dele, as propriedades do pilar selecionado (onde ficam o ângulo e a inserção)."""
        if self.barra_opcoes.comando == "modelagem.pilar":
            self._tecla_lancamento(tecla)
            return True
        return self.editar_selecionado(("Pilar",), "Ponto de inserção" if tecla == "F2" else "Ângulo de inserção")

    def editar_selecionado(self, tipos: tuple[str, ...], rotulo: str) -> bool:
        """P.16a: Editar pilar, viga ou laje e Dados da fundação: a janela do elemento selecionado, a mesma dos dois
        cliques (propriedades; bloco, sapata e viga alavanca na janela do lançamento, preenchida)."""
        e = self._edificio_de_trabalho()
        alvo = next((i for i in sorted(self._selecao_3d) if i and e is not None and self._tipo_do_id(e, i) in tipos),
                    None)
        if alvo is None:
            self.statusBar().showMessage(f"{rotulo}: selecione o elemento na planta ou no 3D antes", 5000)
            return False
        self._dois_cliques_no_elemento(alvo)
        return True

    def mostrar_vista3d(self) -> None:
        """P.16a: Ver › Vista 3D: o modelador aberto passa a mostrar a planta e o 3D lado a lado (o arranjo que já tem
        3D fica); sem modelador aberto, o 3D numa janela."""
        from estructo.vistas import ARRANJOS_MODELADOR
        modelador = any(isinstance(self.abas_centrais.widget(i), EditorEmConstrucao)
                        and self.abas_centrais.widget(i).alvo.modelador for i in range(1, self.abas_centrais.count()))
        if not modelador:
            self.abrir_vista3d_em_janela()
            return
        if "3D" not in self.arranjo_modelador():
            self.definir_arranjo(ARRANJOS_MODELADOR[1])

    def abrir_janela_insercao(self, janela) -> bool:
        """Gancho para os testes: a janela de inserção (MOD-17); True se aceita."""
        return bool(janela.exec())

    def dados_do_lancamento(self, id_comando: str) -> None:
        """Botões Dados do pilar, da viga e da laje (pedido de 11/11/2026 18h44): a janela de inserção abre de novo
        e o lançamento segue com a seção escolhida, que passa a ser a lembrada."""
        self._forcar_insercao = True
        self.registro.executar(id_comando)
        self._forcar_insercao = False

    def _opcoes_aceitas(self, id_comando: str, valores: dict) -> None:
        rotulo = self.registro.obter(id_comando).rotulo
        criado = self._inserir_por_dados(id_comando, valores)
        feito = f"{criado} inserido pelos dados; " if criado else ""
        mensagem = f"{rotulo}: opções aceitas; {feito}o lançamento na planta entra com as vistas (G02)"
        self.lista_comandos.addItem(mensagem)   # a própria aba avisa; a barra de estado fica livre

    def _inserir_por_dados(self, id_comando: str, valores: dict) -> str | None:
        """Enter no comando Pilar ou Viga cria o elemento com as opções da barra (D.2K): seção
        retangular do catálogo, ângulo e inserção do pilar; DFS e alinhamento da viga. A posição
        em planta fica para o lançamento gráfico (G05A)."""
        if id_comando not in ("modelagem.pilar", "modelagem.viga") or self.projeto is None:
            return None
        b, h = (v if isinstance(v, float) and v > 0 else None for v in (valores.get("b"), valores.get("h")))
        prefixo = "P" if id_comando == "modelagem.pilar" else "V"
        if id_comando == "modelagem.pilar":
            def ajustar_pilar(pilar):
                if b and h:
                    for lance in pilar.lances:
                        lance.b, lance.h = b, h
                pilar.angulo = valores.get("angulo", 0.0) or 0.0
                pilar.insercao = valores.get("insercao") or pilar.insercao
                el.definir_forma(pilar, valores.get("forma") or "Retangular")
                pilar.trabalho = valores.get("trabalho") or pilar.trabalho
            pilar = self.inserir_pilar(ajustar_pilar)
            if pilar and b and h:
                self._secao_no_catalogo(b, h, prefixo)
            return pilar.nome if pilar else None

        def ajustar_viga(viga):
            if b and h:
                viga.b, viga.h = b, h
            viga.dfs = valores.get("dfs", 0.0) or 0.0
            viga.alinhamento = {"eixo": "Eixo", "inferior": "Face inferior", "superior": "Face superior"}.get(
                valores.get("referencia"), viga.alinhamento)
        viga = self.inserir_viga(ajustar_viga)
        if viga and b and h:
            self._secao_no_catalogo(b, h, prefixo)
        return viga.nome if viga else None

    def _opcoes_recusadas(self, _id_comando: str, campos: list) -> None:
        self.statusBar().showMessage(f"Corrija antes de continuar: {', '.join(campos)}", 5000)

    def _comando_cancelado(self, id_comando: str) -> None:
        self.atalho_cancelar.setEnabled(False)
        for planta in self._plantas():
            if planta.lancamento is not None or planta.comando is not None:
                planta.ativar_selecionar()          # 21/11/2026: um Esc só volta ao Selecionar
        if self._contexto_antes_do_comando is not None:
            self._contexto_antes_do_comando = None
            self.ribbon.mostrar_contexto(None)     # volta a aba em que o usuário estava
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
            self._contexto_da_selecao(itens)       # a aba de seleção sai da seleção atual
        self.statusBar().showMessage(f"{self.registro.obter(id_comando).rotulo}: comando cancelado", 3000)

    # --- pavimento de trabalho -------------------------------------------------------------
    def _atualizar_seletor_pavimento(self) -> None:
        combo = self.barra_topo.pavimento
        anterior = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        if self.projeto is not None:
            varios = len(self.projeto.edificios) > 1
            unidade = unidade_de_apresentacao("comprimento", self.projeto.perfil_unidades)
            for e in self.projeto.edificios:
                for pav in sorted(e.pavimentos, key=lambda p: -p.cota):
                    nome = pav.nome or "(sem nome)"
                    cota = formatar_numero(de_interna(pav.cota, "comprimento", unidade))
                    texto = f"{nome}  ({cota} {unidade})"
                    combo.addItem(f"{e.nome or '(sem nome)'} › {texto}" if varios else texto, pav.id)
        if combo.count() == 0:
            combo.addItem("—", None)
        indice = combo.findData(anterior) if anterior is not None else -1
        combo.setCurrentIndex(indice if indice >= 0 else 0)
        combo.setEnabled(combo.currentData() is not None)
        combo.blockSignals(False)
        self.pavimento_atual = combo.currentData()
        self._ativar_pilha_do_pavimento()
        self._sincronizar_seletores_planta()
        self._atualizar_tabelas()

    def _seletor_de_pavimento_na_barra(self, planta) -> None:
        """Pedido de 10/11/2026 00h18: o seletor de pavimento sempre à vista no modelador, na barra da planta, só com
        os pavimentos do edifício da planta; trocar nele troca o do topo, e ele acompanha o pavimento da planta."""
        janela = planta.parentWidget()
        barra = janela.findChild(QToolBar, "barraJanela") if janela is not None else None
        if barra is None or barra.findChild(QComboBox, "pavimentoModelador") is not None:
            return
        combo = QComboBox()
        combo.setObjectName("pavimentoModelador")
        combo.activated.connect(lambda _i, c=combo: self._escolher_na_barra(c))
        # 21/11/2026 (Eng. Rodrigo): Pavimento acima e abaixo sempre à vista no modelador, ao lado do seletor
        botoes = []
        for id_cmd, nome_icone, dica in (("modelo.pavimento_acima", "pavimento_acima", "Pavimento acima"),
                                         ("modelo.pavimento_abaixo", "pavimento_abaixo", "Pavimento abaixo")):
            botao = QToolButton()
            botao.setObjectName(f"botao_{nome_icone}")
            botao.setIcon(icone(nome_icone))
            botao.setAutoRaise(True)
            atalho = self.registro.atalho(id_cmd)
            botao.setToolTip(dica + (f" ({atalho})" if atalho else ""))
            botao.clicked.connect(lambda _=False, c=id_cmd: self.registro.executar(c))
            botoes.append(botao)
        antes = getattr(barra, "acao_ferramentas", None)    # 21/11/2026: na linha única, antes das ferramentas
        if antes is not None:
            barra.insertWidget(antes, QLabel(" Pavimento "))
            barra.insertWidget(antes, combo)
            for botao in botoes:
                barra.insertWidget(antes, botao)
            barra.insertSeparator(antes)
        else:
            barra.addSeparator()
            barra.addWidget(QLabel(" Pavimento "))
            barra.addWidget(combo)
            for botao in botoes:
                barra.addWidget(botao)
        self._seletores_planta = [*self._seletores_planta, (combo, planta)]
        self._sincronizar_seletores_planta()
        self._levar_para_linha_contexto(barra, janela)

    def _levar_para_linha_contexto(self, barra, origem) -> None:
        """A barra da janela da planta sai do editor e entra na linha de contexto (21/11/2026); some com a janela."""
        self._linha_barras.addWidget(barra)
        self._barras_contexto.append((barra, origem))
        origem.destroyed.connect(barra.deleteLater)
        self._atualizar_linha_contexto()

    def _atualizar_linha_contexto(self) -> None:
        """Mostra só a barra do editor da guia atual; sem nenhuma, o nome da guia (a linha não muda de altura)."""
        atual = self.abas_centrais.currentWidget()
        vivas, alguma = [], False
        for barra, origem in self._barras_contexto:
            if not (shiboken6.isValid(barra) and shiboken6.isValid(origem)):
                continue
            vivas.append((barra, origem))
            mostrar = atual is not None and atual.isAncestorOf(origem)
            barra.setVisible(mostrar)
            alguma = alguma or mostrar
        self._barras_contexto = vivas
        indice = self.abas_centrais.currentIndex()
        self.rotulo_contexto.setText("" if alguma else f"  {self.abas_centrais.tabText(indice)}" if indice >= 0 else "")
        self.rotulo_contexto.setVisible(not alguma)

    _seletores_planta: list = []

    def _escolher_na_barra(self, combo) -> None:
        topo = self.barra_topo.pavimento
        indice = topo.findData(combo.currentData())
        if indice >= 0:
            topo.setCurrentIndex(indice)

    def _sincronizar_seletores_planta(self) -> None:
        """Refaz a lista de cada seletor da barra (pavimentos do edifício da planta) e marca o pavimento da planta."""
        vivos = []
        topo = self.barra_topo.pavimento
        for combo, planta in self._seletores_planta:
            if not (shiboken6.isValid(combo) and shiboken6.isValid(planta)):
                continue
            vivos.append((combo, planta))
            ids = {p.id for p in planta.edificio.pavimentos} if planta.edificio is not None else set()
            combo.blockSignals(True)
            combo.clear()
            for k in range(topo.count()):
                if topo.itemData(k) in ids:
                    combo.addItem(topo.itemText(k).split(" › ")[-1], topo.itemData(k))
            combo.setCurrentIndex(max(combo.findData(planta.pavimento_ativo), 0))
            combo.setEnabled(combo.count() > 0)
            combo.blockSignals(False)
        self._seletores_planta = vivos

    def _ao_trocar_pavimento(self, _indice: int) -> None:
        self.pavimento_atual = self.barra_topo.pavimento.currentData()
        self._ativar_pilha_do_pavimento()
        self._atualizar_tabelas()
        if self.inspector.descricao is not None and self.inspector.descricao.tipo == "Pilar":
            self._ao_selecionar()          # a seção mostrada é a da planta de trabalho
        self._pavimento_nas_vistas_3d()

    def _pavimento_nas_vistas_3d(self) -> None:
        """I.3: o pavimento de trabalho é o ativo dos modos isolado e vizinhos, nas vistas do mesmo edifício."""
        if not shiboken6.isValid(self.vista_principal):
            return
        vistas = [self.vista_principal.vista3d] + [v for i in range(1, self.abas_centrais.count())
                                                   if isinstance(self.abas_centrais.widget(i), EditorEmConstrucao)
                                                   for v in self.abas_centrais.widget(i).vistas3d.values()]
        for v in vistas:
            if v is None or not shiboken6.isValid(v) or v.cena.edificio is None:
                continue
            pav = self.pavimento_atual if any(p.id == self.pavimento_atual for p in v.cena.edificio.pavimentos) else None
            if pav is not None and pav != v.cena.pavimento_ativo:
                v.definir_pavimento(pav)
        for planta in self._plantas():
            if planta.edificio is not None and any(p.id == self.pavimento_atual for p in planta.edificio.pavimentos):
                planta.definir_pavimento(self.pavimento_atual)
        self._sincronizar_seletores_planta()

    # --- modelador e aba Modelo (D.2J) -------------------------------------------------------
    def abrir_modelador(self, dado: tuple) -> None:
        """Duplo clique num pavimento: abre o modelador dele na etapa Modelo, aba Modelo (MOD-01),
        e o torna o pavimento de trabalho."""
        if self.projeto is None:
            return
        combo = self.barra_topo.pavimento
        indice = combo.findData(dado[2])
        if indice >= 0:
            combo.setCurrentIndex(indice)
        self.abrir_editor(alvo_do_item(dado, self._rotulos))
        self.mostrar_aba("Modelo")

    def mostrar_aba(self, nome: str) -> bool:
        for i in range(self.ribbon.count()):
            if self.ribbon.tabText(i) == nome:
                self.ribbon.setCurrentIndex(i)
                return True
        return False

    def mudar_pavimento(self, passo: int) -> None:
        """Pavimento acima (−1) ou abaixo (+1): o seletor lista do mais alto para o mais baixo."""
        combo = self.barra_topo.pavimento
        if combo.currentData() is None:
            self.statusBar().showMessage("Nenhum pavimento no projeto", 4000)
            return
        novo = combo.currentIndex() + passo
        if 0 <= novo < combo.count():
            combo.setCurrentIndex(novo)
        else:
            self.statusBar().showMessage("Não há pavimento " + ("acima" if passo < 0 else "abaixo"), 3000)

    def _escolher_pavimento_atual(self) -> None:
        if self.barra_topo.pavimento.isEnabled():
            self.barra_topo.pavimento.showPopup()

    def _definir_referencias(self, visiveis: bool) -> None:
        self.referencias_visiveis = visiveis
        botao = self.ribbon.botoes.get("modelo.referencias_visiveis")
        if botao is not None:
            botao.setChecked(visiveis)
        for planta in self._plantas() if hasattr(self, "abas_centrais") else ():
            if getattr(planta, "referencias_visiveis", True) != visiveis:
                planta.referencias_visiveis = visiveis
                planta.redesenhar()

    def alternar_referencias(self) -> None:
        """Liga ou desliga as referências externas (Modelo › Referência externa) em todas as plantas abertas."""
        self._definir_referencias(not self.referencias_visiveis)
        self.statusBar().showMessage(
            "Referências externas " + ("visíveis" if self.referencias_visiveis else "ocultas"), 4000)

    def _montar_filtro_selecao(self) -> None:
        self.filtro_selecao: set[str] = set(TIPOS_SELECIONAVEIS)
        self.menu_filtro = QMenu("Filtro de seleção", self)
        self.menu_filtro.setObjectName("menuFiltroSelecao")
        todos = self.menu_filtro.addAction("Todos")
        todos.triggered.connect(lambda: self.definir_filtro_selecao(TIPOS_SELECIONAVEIS))
        self.menu_filtro.addSeparator()
        self.acoes_filtro = {}
        for tipo in TIPOS_SELECIONAVEIS:
            acao = self.menu_filtro.addAction(tipo)
            acao.setCheckable(True)
            acao.setChecked(True)
            acao.toggled.connect(lambda ligado, t=tipo: self._alternar_tipo_filtro(t, ligado))
            self.acoes_filtro[tipo] = acao
        self.menu_filtro.addSeparator()
        for tipo in TIPOS_SELECIONAVEIS:   # "Só vigas", "Só pilares"...: o uso mais comum
            self.menu_filtro.addAction(f"Só {tipo.lower()}").triggered.connect(
                lambda _=False, t=tipo: self.definir_filtro_selecao((t,)))

    def _mostrar_filtro_selecao(self) -> None:
        self._mostrar_menu(self.menu_filtro, "editar.filtro")

    def _mostrar_menu(self, menu: QMenu, id_botao: str) -> None:
        botao = self.ribbon.botoes.get(id_botao)
        if botao is not None and botao.isVisible():
            menu.popup(botao.mapToGlobal(botao.rect().bottomLeft()))
        else:
            menu.popup(self.cursor().pos())

    def _alternar_tipo_filtro(self, tipo: str, ligado: bool) -> None:
        (self.filtro_selecao.add if ligado else self.filtro_selecao.discard)(tipo)
        self._avisar_filtro()

    def definir_filtro_selecao(self, tipos) -> None:
        """Só os tipos dados podem ser selecionados na planta e no 3D (MOD-03)."""
        for tipo, acao in self.acoes_filtro.items():
            acao.blockSignals(True)
            acao.setChecked(tipo in tipos)
            acao.blockSignals(False)
        self.filtro_selecao = {t for t in TIPOS_SELECIONAVEIS if t in tipos}
        self._avisar_filtro()

    def alternar_filtro_rapido(self, tipo: str) -> None:
        """Botão "Só pilares" (e vigas, lajes, fundações): liga o filtro só daquele tipo; com ele já ligado, volta a
        selecionar todos os tipos."""
        if self.filtro_selecao == {tipo}:
            self.definir_filtro_selecao(TIPOS_SELECIONAVEIS)
        else:
            self.definir_filtro_selecao((tipo,))

    def _marcar_filtros_rapidos(self) -> None:
        botoes = getattr(getattr(self, "ribbon", None), "botoes", {})
        for chave, tipo in FILTROS_RAPIDOS.items():
            botao = botoes.get(chave)
            if botao is None:
                continue
            botao.setCheckable(True)
            botao.blockSignals(True)
            botao.setChecked(self.filtro_selecao == {tipo})
            botao.blockSignals(False)

    def tipos_do_filtro(self) -> frozenset | None:
        """Tipos do modelo que o filtro de seleção deixa escolher; None sem filtro (todos, inclusive eixos e furos)."""
        if self.filtro_selecao == set(TIPOS_SELECIONAVEIS):
            return None
        return frozenset(t for g in self.filtro_selecao for t in TIPOS_DO_FILTRO[g])

    def _avisar_filtro(self) -> None:
        tipos = self.tipos_do_filtro()
        for planta in (self._plantas() if hasattr(self, "abas_centrais") else ()):
            planta.filtro_tipos = tipos
            planta.apagar_brilho()
        if self.filtro_selecao == set(TIPOS_SELECIONAVEIS):
            texto = ""
        elif not self.filtro_selecao:
            texto = "Seleção: nenhum tipo"
        else:
            texto = "Seleção: só " + ", ".join(t.lower() for t in TIPOS_SELECIONAVEIS if t in self.filtro_selecao)
        self.rotulo_filtro.setText(texto)
        self.rotulo_filtro.setVisible(bool(texto))
        self._marcar_filtros_rapidos()

    # --- J.6 (5.1, MOD-04): marcadores clicáveis da consistência -----------------------------------------------
    def mostrar_marcadores(self, visiveis: bool) -> None:
        self.marcadores_visiveis = visiveis
        botao = self.ribbon.botoes.get("modelagem.marcadores")
        if botao is not None and botao.isChecked() != visiveis:
            botao.setChecked(visiveis)
        self._atualizar_marcadores()
        self.statusBar().showMessage("Marcadores de consistência " + ("visíveis" if visiveis else "ocultos"), 4000)

    def _atualizar_marcadores(self, memo: dict | None = None) -> None:
        """As ocorrências da consistência de cada edifício nas plantas e nas vistas 3D abertas (refeitas a cada
        comando, desfazer e refazer). Com `memo` (o do comando, J.7), a conta fica para a validação que vem logo
        depois, em `atualizar_estado_do_projeto`."""
        from estructo.modelo import consistencia_planta as cp
        if not shiboken6.isValid(self):
            return

        def do_edificio(e) -> list:
            if e is None or not getattr(self, "marcadores_visiveis", True) or self.projeto is None \
                    or not any(x is e for x in self.projeto.edificios):
                return []
            # P.13b: os erros e avisos da Central (das frentes, depois do processamento) com lugar na planta
            from estructo import avisos as av
            extras = (av.marcadores_da_central(self.central, {p.id for p in e.pavimentos})
                      if getattr(self, "central_edificio_id", None) == e.id else [])
            return cp.ocorrencias(e) + extras
        with cp.memorizado({} if memo is None else memo):
            for planta in self._plantas():
                planta.definir_marcadores(do_edificio(planta.edificio))
            for vista in self._vistas_3d():
                vista.definir_marcadores(do_edificio(vista.cena.edificio))

    def atualizar_central(self, mostrar: bool = True) -> bool:
        """P.13b/P.13c: refaz na Central as listas que não dependem de resultado (consistência, conforto das escadas,
        enchimentos; `avisos.montar_central`) para o edifício selecionado e mostra o painel. As listas das frentes de
        cálculo (vigas, pilares, fundações) vêm do último processamento (`RegistroProcessamento.avisos`)."""
        from estructo import avisos as av
        e = self._edificio_selecionado() if self.projeto is not None else None
        if e is None:
            return False
        if self.central_edificio_id != e.id:
            # P.13c: o edifício começa com a Central do último processamento (as listas das frentes de cálculo)
            try:
                self.central = av.central_do_registro(e.processamento)
            except (ValueError, KeyError, TypeError):
                self.central = av.Central()
            self.central_edificio_id = e.id
        av.montar_central(self.projeto, e, None, self.central)     # P.13c: as frentes do modelo
        self.central_avisos.mostrar(self.central, {p.id: p.nome for p in e.pavimentos})
        self._atualizar_marcadores()
        if mostrar:
            self.painel_central.show()
            self.painel_central.raise_()
        n = self.central.contagem()
        self._estado("erro" if n[av.ERRO_GRAVE] else ("aviso" if n[av.ERRO] or n[av.AVISO] else "ok"),
                     f"Central: {n[av.ERRO_GRAVE]} erro(s) grave(s), {n[av.ERRO]} erro(s), {n[av.AVISO]} aviso(s)")
        return True

    def ir_para_aviso(self, pav_id: str, elemento_id: str) -> bool:
        """P.13b: dois cliques numa linha da Central: a planta vai ao pavimento do aviso e o elemento fica
        selecionado em todas as vistas."""
        if not elemento_id:
            return False
        if pav_id and pav_id != self.pavimento_atual:
            indice = self.barra_topo.pavimento.findData(pav_id)
            if indice >= 0:
                self.barra_topo.pavimento.setCurrentIndex(indice)
        self._selecionar_do_3d(frozenset({elemento_id}))
        return True

    def ir_para_ocorrencia(self, item) -> bool:
        """Dois cliques numa ocorrência com elementos (C-01 a C-06): a planta vai para o pavimento dela e os
        elementos ficam selecionados em todas as vistas."""
        dado = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if not dado:
            return False
        pav_id, ids = dado
        if pav_id and pav_id != self.pavimento_atual:
            indice = self.barra_topo.pavimento.findData(pav_id)
            if indice >= 0:
                self.barra_topo.pavimento.setCurrentIndex(indice)
        self._selecionar_do_3d(frozenset(ids))
        marcador = next((m for p in self._plantas() for m in p.marcadores_consistencia
                         if m.pavimento_id == pav_id and set(m.ids) & set(ids)), None)
        if marcador is not None:                          # 23/11/2026: a linha elástica aponta a ocorrência
            self._apontar_erro(marcador)
        return True

    def _apontar_erro(self, marcador) -> bool:
        """23/11/2026 (Eng. Rodrigo): a planta vai para o pavimento do erro e uma linha elástica liga o marcador ao
        cursor (Esc solta)."""
        if marcador.pavimento_id and marcador.pavimento_id != self.pavimento_atual:
            indice = self.barra_topo.pavimento.findData(marcador.pavimento_id)
            if indice >= 0:
                self.barra_topo.pavimento.setCurrentIndex(indice)
        plantas = [p for p in self._plantas() if p.pavimento_ativo == marcador.pavimento_id]
        for planta in plantas:
            planta.apontar_erro(marcador.ponto)
        return bool(plantas)

    def _apontar_primeiro_erro(self) -> bool:
        """O erro que a linha elástica aponta: o primeiro erro (depois o primeiro aviso) da planta ativa; sem nenhum
        nela, o primeiro das outras plantas."""
        marcadores = [m for p in self._plantas() for m in p.marcadores_consistencia if m.ponto is not None]
        if not marcadores:
            for planta in self._plantas():
                planta.largar_erro()
            return False
        ordem = sorted(marcadores, key=lambda m: (m.severidade != "erro", m.pavimento_id != self.pavimento_atual))
        return self._apontar_erro(ordem[0])

    def consistencia_da_planta(self) -> tuple[list, list] | None:
        """Refaz a lista de ocorrências e a mostra (MOD-04): erros que impedem o processamento e
        observações para verificação."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        from estructo.auditoria import consistencia
        self.atualizar_estado_do_projeto()
        impedimentos, observacoes = consistencia(self.projeto)
        for dock in self.paineis_inferiores():
            dock.show()
        self.painel_ocorrencias.raise_()
        self._atualizar_marcadores()
        self._apontar_primeiro_erro()
        mensagem = (f"Consistência: {len(impedimentos)} erro(s) que impedem o processamento, "
                    f"{len(observacoes)} observação(ões)")
        self.lista_comandos.addItem(mensagem)
        self._estado("erro" if impedimentos else "ok", mensagem)
        return impedimentos, observacoes

    def processar(self, so_pavimento: bool = False) -> bool:
        """Processar (F5) ou processar o pavimento: só roda sem erros de consistência (MOD-04). Depois abre a
        janela com o plano (D.2P, PRC-01/03); a execução entra nos gates de análise."""
        resultado = self.consistencia_da_planta()
        if resultado is None:
            return False
        impedimentos, _ = resultado
        # P.13c: a Central do edifício é refeita antes; erro grave nela (consistência) também bloqueia
        self.atualizar_central(mostrar=False)
        from estructo import avisos as av
        # pedido da frente de Análise (14/11/2026): os erros graves da análise (mecanismo, nó solto) são do
        # processamento anterior e o novo os refaz; mantidos, um grave já corrigido travaria o Processar para sempre
        if av.ANALISE in self.central.por_origem:
            self.central.limpar(av.ANALISE)
            self.central_avisos.mostrar(self.central, {p.id: p.nome for p in (self._edificio_selecionado() or
                                                                               self.projeto.edificios[0]).pavimentos})
        graves = self.central.avisos(gravidade=av.ERRO_GRAVE)
        if impedimentos or graves:
            primeiro = impedimentos[0].mensagem if impedimentos else graves[0].mensagem
            n = f"{len(impedimentos)} erro(s) em Ocorrências e {len(graves)} erro(s) grave(s) na Central de avisos"
            mensagem = f"Processamento bloqueado: resolva {n} (o primeiro: {primeiro})"
            n = len(impedimentos) + len(graves)
            self.lista_processamento.addItem(mensagem)
            self._estado("erro", f"Processamento bloqueado: {n} erro(s)")
            if graves:
                self.painel_central.show()
                self.painel_central.raise_()
            return False
        e = self._edificio_selecionado()
        if e is None:
            return False
        from estructo.processamento import GLOBAL, PAVIMENTO
        from estructo_ui.janelas.processamento import JanelaProcessamento
        pav_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else ""
        self.janela_processamento = janela = JanelaProcessamento(e, PAVIMENTO if so_pavimento else GLOBAL, pav_id, self,
                                                                      self.projeto.criterios if self.projeto else ())
        aceito = bool(janela.exec())
        self.janela_processamento = None
        if not aceito:
            return False
        escopo, grupos, pav_escolhido = janela.escopo(), janela.grupos(), janela.planta.currentData() or ""
        self.lista_processamento.addItem(janela.descricao())
        self.painel_processamento.show()
        self.painel_processamento.raise_()
        # 22/11/2026 (pedido do Eng. Rodrigo): o plano aceito roda na janela de andamento (pórtico, grelhas e vigas,
        # pilares e fundações; os demais grupos ainda não têm execução e ficam anotados na descrição do plano). O
        # pavimento isolado roda as vigas dele com o global (o pórtico dos pilares é sempre o do edifício inteiro).
        from estructo import execucao_global as eg
        if escopo == GLOBAL:
            self.processar_global(grupos, "Processamento global", e, detalhar=True)
        elif "vigas" in grupos:
            r = self.processar_global(eg.DIMENSIONAR["vigas"], "Processamento do pavimento", e)
            if r is not None and pav_escolhido not in r.vigas and pav_escolhido not in r.erros_vigas:
                self.lista_processamento.addItem("O pavimento escolhido não tem vigas para processar")
        # P.13c: a Central do processamento; a execução (G05) passa o resultado das frentes de cálculo a
        # `avisos.montar_central` e a grava no registro com `avisos.gravar_no_registro`
        self.painel_central.show()
        return True

    def compactar_modelo(self, destino: str | None = None, conteudo: str | None = None) -> Path | None:
        """Cópia única para enviar ou arquivar (FER-01): o projeto salvo, com o conteúdo escolhido no
        seletor (FER-02: backup, envio para conferência ou completo)."""
        if self.projeto is None or self.caminho_projeto is None or self.ha_alteracoes():
            QMessageBox.information(self, "Compactar modelo", "Salve o projeto antes de compactar.")
            return None
        if conteudo is None:
            from estructo_ui.janelas.compactar import DialogoCompactar
            seletor = DialogoCompactar(self, str(self.configuracoes.value("compactar/conteudo", "backup")))
            if not seletor.exec():
                return None
            conteudo = seletor.conteudo()
            self.configuracoes.setValue("compactar/conteudo", conteudo)
        origem = Path(self.caminho_projeto)
        if destino is None:
            destino, _ = QFileDialog.getSaveFileName(
                self, "Compactar modelo", str(origem.with_name(origem.stem + "-compactado" + arquivo_projeto.EXTENSAO)),
                f"Projeto Estructo (*{arquivo_projeto.EXTENSAO})")
            if not destino:
                return None
        resultados = origem.with_name(origem.stem + "-resultados")
        try:
            saida = arquivo_projeto.compactar(origem, resultados, destino, conteudo)
        except (OSError, sqlite3.Error, arquivo_provisorio.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível compactar", f"{destino}\n\n{erro}")
            return None
        self.statusBar().showMessage(f"Modelo compactado: {saida}", 6000)
        return saida

    def restaurar_modelo(self, caminho: str | None = None) -> bool:
        """Abre um modelo compactado e devolve os resultados guardados nele à pasta ao lado (FER-01)."""
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Restaurar modelo", self.preferencias.pasta_projetos, f"Projeto Estructo (*{arquivo_projeto.EXTENSAO})")
            if not caminho:
                return False
        origem = Path(caminho)
        if not self.pode_descartar_alteracoes():
            return False
        try:
            extraidos = arquivo_projeto.restaurar(origem, origem.with_name(origem.stem + "-resultados"))
        except (OSError, sqlite3.Error, arquivo_provisorio.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível restaurar", f"{caminho}\n\n{erro}")
            return False
        if not self.abrir_projeto(str(origem)):
            return False
        try:
            conteudo = arquivo_projeto.conteudo_compactado(origem)
        except (OSError, sqlite3.Error, arquivo_provisorio.ArquivoInvalido):
            conteudo = ""
        from estructo_ui.janelas.compactar import OPCOES
        rotulo = next((r for c, r, _ in OPCOES if c == conteudo), "")
        tipo = f" ({rotulo})" if rotulo else ""
        aviso = "; processe de novo para ter os resultados" if conteudo == "backup" else ""
        self.lista_comandos.addItem(f"Modelo restaurado{tipo}: {origem.name} ({len(extraidos)} arquivo(s) de resultado){aviso}")
        return True

    def limpar_edificio(self, categorias=None, edificio=None) -> dict | None:
        """Ferramentas › Modelo › Limpar edifício (pedido do Eng. Rodrigo, 22/11/2026): apaga do edifício os resultados
        do processamento, os desenhos de armação, as folhas emitidas (se marcadas) e os arquivos da pasta de resultados
        (`estructo.limpeza`, D-459).
        Sem `categorias`, a janela mostra a contagem de cada uma e é a confirmação. Os desenhos saem por um comando de
        domínio (um Ctrl+Z); o registro do processamento e os arquivos não voltam. Devolve o resumo do que saiu."""
        from estructo import limpeza as lp
        e = edificio or (self._edificio_selecionado() if self.projeto is not None else None)
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pasta = lp.pasta_resultados(self.caminho_projeto)
        lev = lp.levantar(e, pasta)
        if categorias is None:
            if lev.vazio:
                QMessageBox.information(self, "Limpar edifício",
                                        f"O edifício «{e.nome}» não tem processamento, desenhos nem relatórios a limpar.")
                return None
            from estructo_ui.janelas.limpar_edificio import DialogoLimparEdificio
            dialogo = DialogoLimparEdificio(e.nome, lev, len(self.projeto.edificios) > 1, self)
            if not dialogo.exec():
                return None
            categorias = dialogo.categorias()
        categorias = set(categorias)
        resumo = {"desenhos": 0, "folhas": 0, "processamento": False, "arquivos": 0, "falhas": []}
        folhas_fora = lp.folhas_a_apagar(e, categorias)          # antes da diferença (a lista não muda nela)
        dif = lp.diferenca_desenhos(e, categorias)
        if not dif.vazia:
            if not self._executar_dominio(dif):
                return None
            resumo["desenhos"] = sum(1 for x in dif.apagados if x.tipo == "DocumentoDesenho")
        if folhas_fora:                                          # pedido de 22/11/2026 19h37: folhas já emitidas
            from estructo_ui.janelas.emissao import SubstituirFolhas
            self._configurar(SubstituirFolhas(self.projeto, e, lp.folhas_restantes(e, categorias),
                                              f"Limpar {len(folhas_fora)} folha(s) emitida(s)"))
            resumo["folhas"] = len(folhas_fora)
        if lp.PROCESSAMENTO in categorias and lev.processamento:
            lp.limpar_registro(e)
            resumo["processamento"] = True
            self._alteracoes_fora_das_pilhas = True          # o registro mudou fora do desfazer: pede salvar
        if lp.PROCESSAMENTO in categorias:                   # os resultados guardados na sessão também saem
            ids = {e.id} | {p.id for p in e.pavimentos}
            for guardados in (self.processamentos_vigas, self.processamentos_pilares, self.processamentos_sapatas,
                              self.processamentos_blocos):
                for chave in [k for k in guardados if k in ids]:
                    del guardados[chave]
            self.lista_processamento.clear()
            if self.central_edificio_id == e.id:             # a Central se refaz só com as listas do modelo
                self.central_edificio_id = None
            self.atualizar_central(mostrar=False)
        arquivos = [a for c in (lp.PROCESSAMENTO, lp.RELATORIOS) if c in categorias for a in lev.arquivos.get(c, [])]
        feitos, resumo["falhas"] = lp.apagar_arquivos(arquivos)
        resumo["arquivos"] = len(feitos)
        partes = []
        if resumo["processamento"]:
            partes.append("processamento")
        if resumo["desenhos"]:
            partes.append(f"{resumo['desenhos']} desenho(s)")
        if resumo["folhas"]:
            partes.append(f"{resumo['folhas']} folha(s) emitida(s)")
        if resumo["arquivos"]:
            partes.append(f"{resumo['arquivos']} arquivo(s)")
        texto = f"Edifício {e.nome} limpo: " + (", ".join(partes) if partes else "nada a apagar")
        if resumo["falhas"]:
            texto += f"; {len(resumo['falhas'])} arquivo(s) em uso não foram apagados"
        self.statusBar().showMessage(texto, 8000)
        return resumo

    def _comando_em_construcao(self, id_comando: str) -> None:
        rotulo = self.registro.obter(id_comando).rotulo
        mensagem = f"{rotulo}: comando em construção"
        self.lista_comandos.addItem(mensagem)
        self.statusBar().showMessage(mensagem, 4000)


__all__ = ["JanelaPrincipal", "ABAS"]
