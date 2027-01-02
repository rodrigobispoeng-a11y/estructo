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
import os
import sqlite3
import sys
import time
from datetime import date
from pathlib import Path

from PySide6.QtCore import QModelIndex, QObject, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import (
    QAction, QActionGroup, QKeySequence, QPainter, QShortcut, QStandardItem, QStandardItemModel, QUndoStack,
)
from PySide6.QtWidgets import (
    QComboBox, QCompleter, QDockWidget, QFrame, QHBoxLayout, QHeaderView, QLabel, QSizePolicy,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QDialog, QFileDialog, QMessageBox, QTabBar, QTabWidget,
    QToolBar, QToolButton, QTreeView, QVBoxLayout, QWidget,
)

import shiboken6

import estructo
from estructo import funcionalidades as fn
from estructo import versao as versao_programa
from estructo.estilo3d import EXIBICOES
from estructo.modelo import ERRO, Projeto, validar
from estructo.modelo import arquivo as arquivo_projeto
from estructo.modelo import arquivo_provisorio
from estructo.modelo.emissao import da_planta
from estructo.modelo.barras_de_aco import PADRAO as PERFIL_PADRAO
from estructo.modelo.pre_moldado import e_metalico, e_misto, e_pre_moldado
from estructo.planta import elemento_da_dimensao as pl_elemento_da_dimensao
from estructo.planta import marca_nivel_do_id as pl_marca_nivel_do_id
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.barra_opcoes import INSERCAO_PILAR, OPCOES_DO_COMANDO, REFERENCIAS_VIGA, BarraOpcoes
from estructo_ui.busca import Resultado, buscar
from estructo_ui.comandos import ATALHOS_DAS_VISTAS, RegistroComandos
from estructo_ui.desfazer import AlterarValor, Avisar, ComandoDominio
from estructo_ui.teclas_globais import vigiar_verificacao
from estructo_ui.janelas import elementos as jel
from estructo_ui import volumetria as vol_ui
from estructo_ui.inspector import Inspector
from estructo_ui.conjuntos_tela import ControleConjuntos
from estructo_ui.marcas_tela import ControleMarcas
from estructo_ui.grupos_tela import ControleGrupos
from estructo_ui.pecas_exatas_tela import ControlePecasExatas
from estructo_ui.vistas_desenho_tela import ControleVistasDesenho
from estructo_ui.ligacoes_tela import ControleLigacoes
from estructo_ui.padroes_ligacao_tela import PadroesDeLigacao
from estructo_ui.layers_tela import ControleLayers
from estructo_ui import lotes_tela
from estructo_ui.navegador import (
    PASTAS_DE_REVISAO, PASTAS_DO_EDIFICIO, PASTAS_DO_PAVIMENTO, EditorEmConstrucao, PainelItens, VistaPrincipal,
    alvo_do_item,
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
from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades, SubstituirFuncionalidades
from estructo_ui.janelas.edificio import AdicionarEdificio, JanelaEdificio, SubstituirEdificio
from estructo_ui.janelas.materiais import JanelaMateriais, SubstituirMateriais
from estructo_ui.janelas.secoes import JanelaSecoes, SubstituirSecoes
from estructo_ui.janelas.projeto import DESCRICAO_PROJETO, atributos_do_projeto
from estructo_ui.principal.armaduras_elemento import ArmadurasElementoMixin
from estructo_ui.principal.licenca import LicencaMixin
from estructo_ui.principal.recuperacao import RecuperacaoMixin
from estructo_ui.principal.verificacao_elemento import VerificacaoElementoMixin
from estructo_ui.principal.comum import (  # noqa: F401 — reexportados (testes e outras telas importam daqui)
    ALTURA_REVISAO_MM, ANOTACOES_DESENHO, AVISO_LAJE_PRESA, FORMAS_DESENHO, PREFIXO_DESENHO, TIPOS_SELECIONAVEIS,
    CargaInternaPlanta, _edificio_do_local, _mesmo_editor,
)
from estructo_ui.principal import perfis_e_materiais
from estructo_ui.principal.detalhes_tipicos import DetalhesTipicosMixin
from estructo_ui.principal.edicao import EdicaoPlantaMixin
from estructo_ui.principal.mapa import MapaAproveitamentoMixin
from estructo_ui.principal.processamento import ProcessamentoMixin
from estructo_ui.principal.referencias import ReferenciasExternasMixin
from estructo_ui.principal.origem_armaduras import OrigemDasArmadurasMixin
from estructo_ui.principal.selecao_mista import SelecaoMistaMixin
from estructo_ui.principal.tela_inicial import TelaInicialMixin
from estructo_ui.ribbon import ABAS, COMANDO_MODIFICAR, CONTEXTO_DO_COMANDO, ETAPAS, Ribbon, etapa

# capturas (pedido de 11/11/2026; J.19, pedido de 19h22: os modos do AutoCAD): ícone de cada modo, os que têm botão na
# barra de estado (os demais ficam na lista e na caixa de configuração) e os ligados de fábrica
from estructo_ui.capturas_comuns import (  # noqa: E402,F401 — os mesmos modos no editor de armaduras
    CAPTURAS_NA_BARRA, CAPTURAS_PADRAO, ICONES_CAPTURA, NOMES_CAPTURA,
)
LINHAS_DICA = 1                     # dica da barra de comando numa linha (21/11/2026; antes 3, pedido de 11/11)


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




class CubetaLaje:
    """P.14: cubeta (ou bloco de enchimento) escolhida na planta: é um vazio da laje, não elemento da árvore."""

    def __init__(self, laje, indice: int) -> None:
        self.laje, self.indice = laje, indice
        self.nome = f"{laje.nome}-C{indice + 1}"





# P.16a: «Dados da fundação» e «Alterar fundação» abrem a janela do lançamento destes, preenchida
FUNDACOES_EDITAVEIS = ("BlocoEstacas", "Sapata", "Tubulao", "VigaAlavanca")
NOMES_TIPO_PAINEL = {"BlocoEstacas": "Bloco sobre estacas", "Sapata": "Sapata", "Tubulao": "Tubulão",
                     "VigaAlavanca": "Viga alavanca", "SoldaMetalica": "Solda"}
# PLA-50: comandos que o botão direito ou o Enter repetem (os de lançamento e edição na planta)
REPETIVEIS = frozenset({*OPCOES_DO_COMANDO, "lajes.bordo", "lajes.escada", "lajes.rampa", "pilares.inclinado", "geotecnia.muro_arrimo", "piscinas.parede", "geotecnia.cortina_estacas", "geotecnia.sondagem", "modelagem.abertura", "lajes.furo_capa", "vigas.apoios", "editar.mover", "editar.copiar",
                        "editar.espelhar", "editar.rodar", "editar.escalar", "editar.estender", "desenho.linha", *(f"desenho.{c}" for c in FORMAS_DESENHO),
                        *(f"desenho.{c}" for c in ANOTACOES_DESENHO)})
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, icone_claro, pintar
from estructo_ui.textos_tela import sem_codigos

TITULO = "ESTRUCTO"
SEM_PROJETO = "Sem projeto"
ETAPA_INICIAL = 2  # Modelo, como no Conceito A
VERSAO_LAYOUT = 6  # aumentar quando a disposição padrão dos painéis mudar
NOS_PROJETO = (
    ("Edifícios", "edificio"), ("Critérios", "criterios"), ("Materiais", "materiais"), ("Seções", "viga"),
    ("Vistas", "planta"), ("Ações", "cargas"), ("Modelo analítico", "eixos"),
    ("Resultados", "resultados"), ("Pranchas", "pranchas"),
)


# tipos do modelo de cada grupo do filtro (pedido de 11/11/2026 19h16: o filtro vale também na caixa de seleção)
# Pedido de 11/11/2026 19h49: botões de acesso rápido do grupo Elementos ("Só pilares" etc.)
FILTROS_RAPIDOS = {"editar.filtro_pilares": "Pilares", "editar.filtro_vigas": "Vigas", "editar.filtro_lajes": "Lajes",
                   "editar.filtro_fundacoes": "Fundações", "editar.filtro_cargas": "Cargas",   # Só cargas: 20h52
                   "editar.filtro_cotas": "Cotas e textos"}                                      # 20/12/2026
TIPOS_DO_FILTRO = {"Pilares": ("Pilar",), "Vigas": ("Viga",), "Lajes": ("Laje",),
                   "Fundações": ("Sapata", "Bloco", "Estaca", "Tubulão", "Fundação", "VigaAlavanca", "Enchimento do cálice"), "Cargas": ("Carga",),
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
        self.rotulo_pavimento = QLabel("Pavimento")
        linha.addWidget(self.rotulo_pavimento)
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("seletorPavimento")
        self.pavimento.setMinimumWidth(150)
        # IU.3: o nome do pavimento com a cota aparece inteiro («Reservatório (22,28 m)» saía cortado)
        self.pavimento.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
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
        # IU.3: a dica inteira cabe em tela larga (com 220 px saía «Buscar comando, critério, pa…»); em tela estreita
        # a busca encolhe até 220 px antes de cortar o título da obra
        self.pesquisa.setMinimumWidth(220)
        self.pesquisa.setMaximumWidth(340)
        self.pesquisa.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        linha.addWidget(self.pesquisa, 1)
        self.processar = QToolButton()
        self.processar.setObjectName("topo_processar")
        self.processar.setText("Processar")
        self.processar.setIcon(icone_claro("processar_global_topo"))   # selo branco no botão petróleo
        self.processar.setIconSize(QSize(18, 18))
        self.processar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.processar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.processar.setAutoRaise(True)
        linha.addWidget(self.processar)
        self.botoes["analise.processar"] = self.processar

    def mostrar_pavimento(self, sim: bool) -> None:
        self.rotulo_pavimento.setVisible(sim)
        self.pavimento.setVisible(sim)


# PLA-43 (09/11/2026): selecionar um elemento (planta, 3D ou árvore) deixa ativa a aba do tipo no ribbon
ABA_DO_TIPO = {"pilar": "Pilares", "viga": "Vigas", "laje": "Lajes"}


# JA.10: por classe de janela, a assinatura (contagem de referências, nº de objetos filhos) da última janela que a
# varredura do `gc.get_referrers` achou livre (`JanelaPrincipal._liberar_janelas_fechadas`)
_ASSINATURA_LIVRE: dict[type, tuple[int, int]] = {}
_REFS_DA_FUNCAO = 2


def _por_perfil(barra, op: dict) -> None:
    """MET.20b: o perfil escolhido na barra, na viga ou em todos os lances do pilar."""
    for x in getattr(barra, "lances", [barra]):
        x.perfil = op.get("perfil") or ""
        el.sincronizar_perfil(x)


def _ids_guardados(dono) -> set[int]:
    """Os `id` dos objetos guardados nos atributos de `dono` e, um nível abaixo, dentro das listas, tuplas, conjuntos e
    dicionários (valores) desses atributos. Complementa o `gc.get_referrers` da limpeza das janelas fechadas (IU.F22),
    que não enxerga os objetos congelados por `gc.freeze` (16/12/2026)."""
    ids: set[int] = set()
    for valor in vars(dono).values():
        ids.add(id(valor))
        if isinstance(valor, dict):
            ids.update(map(id, valor.values()))
        elif isinstance(valor, (list, tuple, set, frozenset)):
            ids.update(map(id, valor))
    return ids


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


# Item 10 da revisão de otimização (24/11/2026): seções da janela em módulos de `estructo_ui.principal`, cada uma um
# mixin herdado aqui (antes de QMainWindow, como os métodos estavam na própria classe)
class JanelaPrincipal(OrigemDasArmadurasMixin, ReferenciasExternasMixin, EdicaoPlantaMixin, DetalhesTipicosMixin, TelaInicialMixin,
                      ProcessamentoMixin, MapaAproveitamentoMixin, RecuperacaoMixin, LicencaMixin,
                      VerificacaoElementoMixin, ArmadurasElementoMixin, SelecaoMistaMixin, QMainWindow):
    def __init__(self, configuracoes: QSettings | None = None) -> None:
        super().__init__()
        # IU.F73 (13/12/2026): o shapely carregado na linha da interface antes de qualquer linha de fundo (miniatura,
        # malhas do 3D, gravação). O primeiro `import` dele em duas linhas ao mesmo tempo devolvia o módulo pela metade
        # («partially initialized module 'shapely'», notebook, OBRA-7): a conferência do modelador e os marcadores «!»
        # da planta falhavam calados. ~10 ms.
        import shapely.geometry  # noqa: F401
        import shapely.ops  # noqa: F401
        self.configuracoes = configuracoes or configuracoes_do_usuario()
        self.layers = ControleLayers(self)               # IU.LM1
        self.conjuntos = ControleConjuntos(self)         # MET.26
        self.grupos = ControleGrupos(self)               # MET.22g
        self.vistas_desenho = ControleVistasDesenho(self)
        self.pecas_exatas = ControlePecasExatas(self)    # MET.22f
        self.ligacoes = ControleLigacoes(self)           # MET.29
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
        self.padroes_ligacao = PadroesDeLigacao(                               # MET.38c
            self.configuracoes, lambda: self.preferencias.pasta_bibliotecas or self.preferencias.pasta_recuperacao_efetiva(), self)
        self.caminho_detalhes_tipicos()        # P.6h3b: a biblioteca do escritório fica conhecida do detalhamento
        from estructo_ui.tema.qt import registrar_fontes
        # pedido de 11/11/2026 21h22: as GOST que vão com o programa e as TrueType da pasta de fontes do usuário
        registrar_fontes(getattr(self.preferencias, "pasta_fontes_shx", ""))
        self.temporizador_recuperacao = QTimer(self)
        self.temporizador_recuperacao.setObjectName("temporizadorRecuperacao")
        self.temporizador_recuperacao.timeout.connect(lambda: self.salvar_recuperacao(segundo_plano=True))
        # IU.F37 (11/12/2026): com a interface parada, o texto de cada documento de desenho vai sendo preparado para o
        # Ctrl+S (`arquivo.aquecer_textos`, ~15 ms por vez): depois de abrir a obra ou de refazer os desenhos, o salvar
        # seguinte já acha tudo pronto
        self.temporizador_textos = QTimer(self)
        self.temporizador_textos.setObjectName("temporizadorTextos")
        self.temporizador_textos.setInterval(self.INTERVALO_TEXTOS_PRONTOS_MS)
        self.temporizador_textos.timeout.connect(self._preparar_textos_do_salvar)
        self.temporizador_textos.start()
        self.temporizador_salvamento = QTimer(self)          # J.23: salvamento automático incremental
        self.temporizador_salvamento.setObjectName("temporizadorSalvamento")
        self.temporizador_salvamento.timeout.connect(lambda: self.salvar_automatico(segundo_plano=True))   # IU.F43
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
        self._indice_configuracoes = 0     # índice da pilha visto por último (`_so_configuracao_sem_3d`)
        self._ocorrencias_no_painel: dict[str, int] = {}   # J.9: ocorrência escolhida no painel, por planta
        self.pilha_configuracoes.setUndoLimit(50)   # só marca alterado/limpo; não guarda além disso
        self._alteracoes_fora_das_pilhas = False
        self.ribbon.comandoAcionado.connect(self.registro.executar)
        for id_, botao in self.barra_topo.botoes.items():
            botao.clicked.connect(lambda _=False, i=id_: self.registro.executar(i))

        # Centro: aba Início (vista do item escolhido) + uma aba por editor aberto (ADR-0003 rev. 2)
        # outra janela ou projeto anterior não passa o estilo. I10 (fluidez, 11/12/2026): só se a vista 3D já foi
        # importada; senão ela nasce com o estilo padrão e o VTK (5–13 s na partida do notebook) fica para depois
        _widget3d = sys.modules.get("estructo_ui.vista3d.widget")
        if _widget3d is not None:
            from estructo.estilo3d import EstiloVisualizacao as _Estilo
            _widget3d.Vista3D.estilo_projeto = _Estilo()
        self.vista_principal = VistaPrincipal()
        self.vista_principal.abrirEditor.connect(self.abrir_editor)
        self.vista_principal.abrirEmModeloVista.connect(self.abrir_editor_no_modelo)   # clique na prévia da planta
        self.vista_principal.miniatura_de = self._miniatura_do_detalhe     # P.7i
        self.vista_principal.miniatura_modelo = self._miniatura_do_modelo  # 26/11/2026: planta guardada do pavimento
        self.vista_principal.previa_de = self._previa_do_detalhe          # 14/11/2026: o detalhe em quase toda a área
        # I.4: seleção cruzada árvore ↔ vistas 3D (lajes e aberturas ainda não estão na árvore: ficam à parte)
        self._selecao_3d: frozenset[str] = frozenset()
        self._chaves_3d: frozenset[str] | None = None      # o que o clique no 3D escolheu (peças), 28/11/2026
        self._fora_da_arvore: frozenset[str] = frozenset()
        self._do_3d = False
        self.vista_principal.elementoClicado.connect(self._ao_clicar_elemento)
        self.vista_principal.areaEscolhida.connect(self._ao_escolher_area)
        self._ligar_menu_do_3d(self.vista_principal)
        self.vista_principal.abrirEmJanela.connect(self.abrir_vista3d_em_janela)
        self.vista_principal.pedirEstilos.connect(self.editar_estilos_3d)
        self.vista_principal.comandoModelo.connect(self.comando_da_barra_3d)
        self.vistas_de_trabalho: list = []   # MET.20c: janelas das vistas de trabalho
        self._vista_do_comando, self._modelador_atrasado = None, []      # MT.1: `_na_vista_de_trabalho`
        self.janelas_3d: list = []           # I.6: vistas 3D em janela própria (VIS-05)
        self.janelas_grelha: list = []       # fatia da viga: visualizadores de grelha abertos
        self.processamentos_vigas: dict = {}  # fatia da viga: processamento da grelha por pavimento
        self.processamentos_pilares: dict = {}  # fatia de pilares: processamento do pórtico por edifício
        self.processamentos_sapatas: dict = {}  # fatia de sapatas: processamento do pórtico por edifício
        self.processamentos_radier: dict = {}   # SE.4b: `radier.ProcessamentoRadiers` por edifício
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
        self.inspector.tiposEscolhidos.connect(self.escolher_tipos_da_selecao)       # IU.TM1
        self.inspector.conjuntosAlterados.connect(lambda c: pref.gravar_conjuntos_de_propriedades(self.configuracoes, c))
        self.inspector.aviso.connect(lambda texto: self.statusBar().showMessage(texto, 6000))
        self.inspector.definir_conjuntos(pref.ler_conjuntos_de_propriedades(self.configuracoes))
        self.inspector.cartao.abrirRelatorio.connect(self.mostrar_relatorios)      # R.11
        self.inspector.cartao.abrirPerfis.connect(self.abrir_lista_de_perfis)      # MET.21g
        self.inspector.lotes.definido.connect(self.definir_lote_das_pecas)         # AS.8b
        self.marcas = ControleMarcas(self)                                         # AS.2n
        self.pilha_configuracoes.indexChanged.connect(self._apos_alteracao)
        self.pilha_configuracoes.indexChanged.connect(lambda *_: self._referencial_nas_plantas())   # J.19c
        self.pilha_configuracoes.indexChanged.connect(self._recarregar_3d)
        self.pilha_configuracoes.indexChanged.connect(lambda *_: self.pecas_exatas.modelo_mudou())
        self.pilha_configuracoes.indexChanged.connect(lambda *_: self.vistas_desenho.modelo_mudou())      # MET.22g: critérios do detalhe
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
        perfis_e_materiais.carregar(self)      # BP.1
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
        self.itens.miniatura_modelo = self._miniatura_do_modelo           # 26/11/2026: 3D do edifício, planta
        self.itens.itemEscolhido.connect(self.vista_principal.mostrar)
        self.itens.itemAberto.connect(self.abrir_editor)
        self.itens.verificarPedido.connect(lambda alvo: self.verificar_detalhe(alvo.ref))
        self.itens.refazerPedido.connect(lambda alvo: self.refazer_detalhe_pelo_calculo(alvo.ref))   # P.15b
        self.itens.tipoEstriboPedido.connect(lambda alvo: self.escolher_tipo_estribo(alvo.ref))      # D-413
        self.itens.voltarFolhaPedido.connect(lambda alvo: self.voltar_desenho_para_folha(alvo.ref))   # 25/11/2026
        self.itens.folhaNovaPedido.connect(lambda alvo: self.por_desenho_em_folha_nova(alvo.ref))
        self.itens.memorialPedido.connect(lambda alvos, nivel: self.memorial_detalhado([a.ref for a in alvos],
                                                                                        nivel=nivel))
        self.itens.exportarPedido.connect(lambda alvo, formato: self.exportar_relatorio_pilares(alvo.pagina, formato))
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
        pintar(self.dica_comando, lambda: f"color:{CORES.texto_secundario};")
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
        pintar(self.rotulo_filtro, lambda: f"color:{CORES.ambar}; font-weight:600;")
        self.rotulo_filtro.setVisible(False)
        barra.addPermanentWidget(self.rotulo_filtro)
        self.botao_layers = QToolButton()            # IU.LM1: só com layer oculto, congelado ou bloqueado; o clique abre a caixa
        self.botao_layers.setObjectName("botaoLayers")
        self.botao_layers.setAutoRaise(True)
        self.botao_layers.setToolTip("Há layers ocultos, congelados ou bloqueados, peças ocultas ou grupos ocultos ou bloqueados. Clique para abrir a caixa.")
        pintar(self.botao_layers, lambda: f"color:{CORES.ambar}; font-weight:600;")
        self.botao_layers.setVisible(False)
        self.botao_layers.clicked.connect(self._abrir_o_que_esconde)
        barra.addPermanentWidget(self.botao_layers)
        rotulo_capturas = QLabel("Capturas:")
        barra.addPermanentWidget(rotulo_capturas)
        # D.2R: ocorrências recolhidas num botão com a contagem (como o ícone de avisos do Revit)
        self.botao_ocorrencias = QToolButton()
        self.botao_ocorrencias.setObjectName("botaoOcorrencias")
        # 13/12/2026 (Eng. Rodrigo): só o «!» com as quantidades; o clique abre a janela flutuante da consistência
        self.botao_ocorrencias.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.botao_ocorrencias.setAutoRaise(True)
        self.botao_ocorrencias.clicked.connect(lambda: self.alternar_janela_consistencia())
        self.janela_consistencia = None
        modelo = self.lista_ocorrencias.model()
        for sinal in (modelo.rowsInserted, modelo.rowsRemoved, modelo.modelReset):
            sinal.connect(lambda *_: None if self._ocorrencias_em_lote else self._atualizar_botao_ocorrencias())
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
        from estructo_ui.janelas.janela_consistencia import contagem, texto_do_indicador
        itens = [self.lista_ocorrencias.item(i) for i in range(n)]
        erros, avisos = contagem(itens)
        self.botao_ocorrencias.setText(texto_do_indicador(erros, avisos))
        # pintar: a cor é lida no tema a cada troca (claro/escuro), sem ficar gravada na folha
        pintar(self.botao_ocorrencias, lambda: "QToolButton {{ color: {}; font-weight: bold; }}".format(
            CORES.vermelho if erros else (CORES.ambar if avisos else CORES.texto_secundario)))
        self.botao_ocorrencias.setToolTip(f"Consistência: {erros} erro(s) que impedem o processamento e {avisos} "
                                          "aviso(s) (clique para abrir ou fechar a lista)")

    def alternar_janela_consistencia(self) -> None:
        """O «!» da barra de estado (13/12/2026): abre a janela flutuante da consistência ou a fecha se aberta."""
        janela = self.janela_consistencia
        if janela is not None and shiboken6.isValid(janela) and janela.isVisible():
            self.janela_consistencia.close()
            return
        self.mostrar_janela_consistencia()

    def mostrar_janela_consistencia(self, linha: int = 0) -> None:
        """Janela pequena por cima da planta, como a do TQS V26: a lista, «<<», «>>» e «Sair»."""
        from estructo_ui.janelas.janela_consistencia import JanelaConsistencia
        if self.janela_consistencia is None or not shiboken6.isValid(self.janela_consistencia):
            self.janela_consistencia = JanelaConsistencia(self)
            self.janela_consistencia.irPara.connect(self.ir_para_ocorrencia)
            self.janela_consistencia.corrigir.connect(self.corrigir_apoio)
        self.janela_consistencia.mostrar([*(self.lista_ocorrencias.item(i) for i in range(self.lista_ocorrencias.count())),
                                          *self._itens_dos_apoios()], linha)

    def _itens_dos_apoios(self) -> list:
        """PRE.5a: os apoios das vigas pré-moldadas fora da cota ou sem consolo, com as correções. Só na abertura da
        janela: a conta lê os vãos de todas as vigas, e a validação de cada comando não a paga."""
        from estructo.modelo import apoios_pre_moldados as ap
        from estructo_ui.janelas.janela_consistencia import PAPEL_CORRECOES
        e = self._edificio_selecionado() if self.projeto is not None else None
        if e is None:
            return []
        conferencia = ap.Conferencia(e, self.projeto.criterios)
        itens = []
        for codigo, texto, apoios in ap.mensagens(conferencia.pendencias):
            grave = codigo in ap.IMPEDEM
            item = QListWidgetItem(icone("erro" if grave else "aviso"), texto)
            item.setToolTip("Apoio da viga pré-moldada" + (". Impede o processamento" if grave else ""))
            item.setData(Qt.ItemDataRole.UserRole,
                         (apoios[0].pavimento_id, tuple(dict.fromkeys((apoios[0].viga_id, *(a.apoio_id for a in apoios))))))
            item.setData(PAPEL_CORRECOES, [c for a in apoios for c in conferencia.correcoes(a)])
            itens.append(item)
        return itens

    def corrigir_apoio(self, correcao, em_todos: bool = False) -> bool:
        """PRE.5a: a correção escolhida na consistência (ou a de mesmo nome em cada apoio da lista), num comando só."""
        from estructo.modelo import apoios_pre_moldados as ap
        e = self._edificio_selecionado() if self.projeto is not None else None
        if e is None:
            return False
        try:
            feito = self._executar_dominio(ap.Conferencia(e, self.projeto.criterios).corrigir(correcao, em_todos))
        except ComandoRecusado as recusa:                 # o modelo mudou com a janela aberta
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            feito = False
        self.mostrar_janela_consistencia(self.janela_consistencia.lista.currentRow() if self.janela_consistencia else 0)
        return feito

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
        self.esperar_salvamento_automatico()    # IU.F43: o salvamento automático em curso termina antes de perguntar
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
        for janela in [*self.janelas_3d, *self.vistas_de_trabalho, *self.janelas_grelha]:
            if shiboken6.isValid(janela):
                janela.close()
        self.ligacoes.fechar()           # MET.29
        self.esperar_miniatura_3d()      # IU.F42: o 3D da miniatura em curso noutra linha termina antes de sair
        if getattr(self, "_preparo_folhas", None) is not None:
            self._preparo_folhas.parar()      # EM.9: a preparação das folhas em curso para antes de sair
        super().closeEvent(evento)

    def _fundo_das_janelas_3d(self, escuro: bool | None = None) -> None:
        """As vistas 3D fora da principal com as cores do tema atual. `escuro`: a preferência mudou, e vale para as que abrem
        com ela (o modelo analítico e os esforços têm o próprio botão de fundo)."""
        from estructo_ui.vista3d.janela import JanelaVista3D
        for janela in self.janelas_3d:
            if not shiboken6.isValid(janela):
                continue
            if isinstance(janela, JanelaVista3D):
                janela.definir_fundo_do_tema(escuro)
            else:
                janela.vista.definir_fundo_escuro(janela.vista.renderer.escuro)
        for i in range(1, self.abas_centrais.count()):
            for vista in getattr(self.abas_centrais.widget(i), "vistas3d", {}).values():
                if shiboken6.isValid(vista) and not vista.fechada:
                    vista.definir_fundo_escuro(vista.renderer.escuro)

    def _fechar_janelas_de_outro_projeto(self) -> None:
        """Diagramas da viga, grelha e lajes protendidas de um edifício que saiu do projeto: mostravam a obra anterior, e
        gravar por elas iria para ela."""
        for janela in list(self.janelas_grelha):
            if shiboken6.isValid(janela) and (self.projeto is None or not any(e is janela.edificio
                                                                              for e in self.projeto.edificios)):
                janela.close()

    # --- aba Ver no estilo do Revit (D.2M) --------------------------------------------------
    def trocar_tema(self, nome: str | None = None) -> None:
        """VIS-02: claro ↔ escuro. Recolore na hora as janelas abertas (IU.9) e a escolha fica nas preferências."""
        from PySide6.QtWidgets import QApplication
        from estructo_ui.tema import tema_atual
        from estructo_ui.tema.qt import aplicar_tema
        nome = nome if isinstance(nome, str) else ("claro" if tema_atual() == "escuro" else "escuro")
        aplicar_tema(QApplication.instance(), nome)
        self.configuracoes.setValue("interface/tema", nome)
        self.vista_principal.definir_fundo_escuro(self.vista_principal.fundo_escuro)
        self._fundo_das_janelas_3d()
        self.atualizar_dicas_ribbon()                      # o cinza das dicas acompanha o tema
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.definir_arranjo(aba.arranjo)
        self.statusBar().showMessage(f"Tema {nome}", 3000)

    def aplicar_tamanho_texto(self, nome: str) -> None:
        """IU.3: troca o tamanho do texto da interface sem reiniciar (a folha de estilo é refeita no tema atual)."""
        from PySide6.QtWidgets import QApplication
        from estructo_ui.tema.qt import aplicar_tema
        aplicar_tema(QApplication.instance(), tamanho_texto=nome)
        self.ribbon._ajustar_altura()
        self.atualizar_dicas_ribbon()
        self.statusBar().showMessage(f"Tamanho do texto: {nome}", 3000)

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
                for vista in aba.vistas3d.values():
                    vista.selecionar(self._selecao_das_vistas())
                for vista in aba.plantas.values():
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
            if pav is None or not (getattr(pav, "blocos", None) or getattr(pav, "sapatas", None) or getattr(pav, "tubuloes", None)):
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
        # IU.F89 (14/12/2026): OK sem mudar nada não redesenha a planta (OBRA-7: 0,12 a 0,3 s refazendo o mesmo desenho)
        if janela is not None and janela.alterado():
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
        from estructo_ui.folha.vista_folha import AbaFolha
        aba = self.abas_centrais.currentWidget()
        if isinstance(aba, AbaFolha):
            # EM.10 (13/12/2026): com a folha à frente (a árvore fica escondida no editor), o painel é o da folha; cada
            # comando na folha trocava o painel pelo «Nada selecionado» e de volta (~0,2 s), e o Ctrl+Z deixava o vazio
            self.propriedades_da_folha(aba)
            das_pecas = self._edificio_das_pecas(self._selecao_3d)
            self.marcas.escolheu(das_pecas, lotes_tela.de_aco(das_pecas, self._selecao_3d))     # o 3D noutra janela
            return
        dados = [i.data() for i in itens]
        mista = bool(itens) and all(isinstance(d, tuple) and d[0] in ("pilar", "viga", "objeto_volumetria", "piscina") for d in dados) \
            and (bool(self._fora_da_arvore) or len({d[0] for d in dados}) > 1)
        if mista and self._mostrar_mista(dados):                          # IU.TM1
            pass
        elif not itens and self._fora_da_arvore:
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
        elif self._tipo_da_selecao(itens) == "piscina":                    # PS.3b
            objetos = [o for o in (self._elemento_fora_da_arvore(i.data()[-1]) for i in itens) if o is not None]
            if objetos:
                self.inspector.mostrar(jel.descricao_da_piscina(objetos),
                                       [jel.AtributosPiscina(o, self._pavimento_do_objeto(o)) for o in objetos],
                                       objetos[0].nome)
        elif self._tipo_da_selecao(itens) == "referencia_externa":        # P.17g
            self._mostrar_referencias([i.data() for i in itens])
        elif len(itens) == 1 and isinstance(itens[0].data(), tuple) and itens[0].data()[0] == "grupo":
            self.inspector.limpar(itens[0].text(), "Selecione um elemento do grupo para ver as propriedades.")
        elif len(itens) == 1:
            self.inspector.limpar(itens[0].text(), "Clique duas vezes para abrir os dados deste item.")
        else:
            self.inspector.limpar(f"{len(itens)} itens selecionados", "Seleção de tipos diferentes.")
        self.mostrar_resultado_da_selecao(itens)
        das_pecas = self._edificio_das_pecas(self._selecao_3d)
        lotes_tela.preencher(self.inspector.lotes, das_pecas, self._selecao_3d)      # AS.8b
        self.marcas.escolheu(das_pecas, self.inspector.lotes.ids)                    # AS.2n
        self._atualizar_lista_de_tipos(dados)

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

    def _teclas_da_exibicao(self) -> dict[str, str]:
        return {k: self.registro.atalho(f"ver.exibicao_{k}") for k in EXIBICOES}

    def definir_exibicao_3d(self, exibicao: str) -> bool:
        """Estilo de exibição do 3D em uso: o que está sob o mouse ou com o foco; senão, o primeiro à mostra."""
        from PySide6.QtWidgets import QApplication
        vistas = [v for v in self._vistas_3d() if v.isVisible() and v.cena.edificio is not None]
        vista = next((v for v in vistas if v.underMouse()), None) or next(
            (v for v in vistas if v.isAncestorOf(QApplication.focusWidget() or v)), None) or next(iter(vistas), None)
        if vista is None:
            self.statusBar().showMessage("Abra a vista 3D para trocar o estilo", 4000)
            return False
        vista.definir_exibicao(exibicao)
        self.statusBar().showMessage(f"3D: {EXIBICOES[exibicao][0]}", 3000)
        return True

    def abrir_vista3d_em_janela(self, edificio=None):
        """Vista 3D do edifício mostrado (ou do pavimento de trabalho) numa janela própria (VIS-05)."""
        from estructo_ui.vista3d.janela import JanelaVista3D
        edificio = edificio or self.vista_principal.edificio or self._edificio_de_trabalho()
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = self.pavimento_atual if any(p.id == self.pavimento_atual for p in edificio.pavimentos) else None
        janela = JanelaVista3D(edificio, pav, self.vista_principal.fundo_escuro)
        # federação (28/11/2026): IFC com IfcMapConversion vem para a origem compartilhada do projeto (J.19c)
        from estructo.bim.exportar_ifc import Georreferencia
        janela.georreferencia = Georreferencia.do_projeto(self.projeto)
        self.layers.ligar_3d(janela.vista)               # IU.LM1
        janela.definir_atalhos_da_exibicao(self._teclas_da_exibicao())
        janela.vista.elementoClicado.connect(self._ao_clicar_elemento)
        self._ligar_menu_do_3d(janela.vista)
        janela.vista.areaEscolhida.connect(self._ao_escolher_area)
        janela.vista.pedirEstilos.connect(self.editar_estilos_3d)
        janela.vista.comandoModelo.connect(self.comando_da_barra_3d)
        janela.vista.selecionar(self._selecao_das_vistas())
        janela.fechada.connect(lambda j: self.janelas_3d.remove(j) if j in self.janelas_3d else None)
        # marcações capturadas no 3D viram anotação do edifício (aba BIM / Compatibilização, 27/11/2026)
        autores = getattr(getattr(self.projeto, "obra", None), "autores", None) or []
        janela.autor_anotacao = autores[0] if autores else ""
        janela.anotacaoCriada.connect(lambda a, img, e=edificio: self.anotacao_da_vista_3d(e, a, img))
        janela.enviar_render = lambda jpeg, w, h, e=edificio, **kw: self.render_para_folha(e, jpeg, w, h, **kw)
        # janela 3D única (01/12/2026): «Enviar à prancha» leva a vista à folha de perspectivas com título e escala
        janela.enviar_prancha = lambda jpeg, w, h, lm, nome, e=edificio, **op: self.vista_3d_para_folha(
            e, jpeg, w, h, lm, nome, **op)
        janela.salvar_detalhe_bim = lambda d, substituir=None, e=edificio: self.salvar_detalhe_bim(e, d, substituir)
        # IFC das disciplinas (27/11/2026): os do edifício abrem juntos, na mesma origem; mudar grava no projeto
        import os
        janela.pasta_base = os.path.dirname(self.caminho_projeto) if self.caminho_projeto else None
        if edificio.modelos_ifc:
            janela.definir_modelos_ifc(edificio.modelos_ifc)
        janela.modelosIfcAlterados.connect(lambda lista, e=edificio: self.modelos_ifc_alterados(e, lista))
        # vistas salvas (28/11/2026): as do edifício aparecem no painel «Vistas»; salvar, renomear e excluir gravam
        janela.definir_vistas_salvas(getattr(edificio, "vistas_salvas", []))
        janela.vistasSalvasAlteradas.connect(lambda lista, e=edificio: self.vistas_salvas_alteradas(e, lista))
        # organizador (28/11/2026): os grupos do edifício, com cor e olho; criar, editar e excluir gravam
        janela.definir_grupos_3d(getattr(edificio, "grupos_3d", []))
        janela.gruposAlterados.connect(lambda lista, e=edificio: self.grupos_3d_alterados(e, lista))
        # caixas de corte salvas (28/11/2026): as do edifício no painel «Caixas de corte»; mudar grava no projeto
        janela.definir_caixas_corte(getattr(edificio, "caixas_corte", []))
        janela.caixasCorteAlteradas.connect(lambda lista, e=edificio: self.caixas_corte_alteradas(e, lista))
        janela.anexoPedido.connect(lambda e=edificio, j=janela: self.anexar_do_3d(e, j))
        self.janelas_3d.append(janela)
        janela.show()
        self.atualizar_mapa()                                # R.12
        self.marcas._no_3d()                                 # AS.2n: a peça já escolhida
        return janela

    def pasta_anexos(self):
        """Pasta dos anexos dos itens (28/11/2026): ao lado do projeto salvo («<projeto>-anexos»); sem projeto salvo, a
        pasta temporária da sessão, como as capturas."""
        import tempfile
        from pathlib import Path
        if self.caminho_projeto:
            caminho = Path(self.caminho_projeto)
            return caminho.with_name(f"{caminho.stem}-anexos")
        return Path(tempfile.gettempdir()) / "estructo-anexos"

    def pasta_capturas(self):
        """Pasta das capturas das anotações: ao lado do projeto salvo («<projeto>-capturas»); sem projeto salvo, a
        pasta temporária da sessão (a captura volta para junto do projeto quando ele for salvo é passo futuro)."""
        import tempfile
        from pathlib import Path
        if self.caminho_projeto:
            caminho = Path(self.caminho_projeto)
            return caminho.with_name(f"{caminho.stem}-capturas")
        return Path(tempfile.gettempdir()) / "estructo-capturas"

    def vista_3d_para_folha(self, edificio, jpeg: bytes, largura: int, altura: int, largura_m: float,
                            nome: str, **opcoes) -> str:
        """A vista 3D (Detalhe BIM ou não) na folha de perspectivas, com título e escala gráfica (01/12/2026)."""
        from estructo.desenho import detalhe3d_folha as d3
        from estructo.modelo import comandos as cm
        try:
            dif = d3.enviar_vista_3d(edificio, jpeg, largura, altura, largura_m, nome,
                                     self.projeto.criterios_pranchas, **opcoes)
        except cm.ComandoRecusado as recusa:
            raise ValueError(str(recusa)) from recusa
        if not self._executar_dominio(dif):
            raise ValueError("a vista não entrou na folha")
        self.statusBar().showMessage(dif.descricao, 6000)
        return dif.descricao

    def render_para_folha(self, edificio, jpeg: bytes, largura: int, altura: int, criar_folha: bool = False) -> str:
        """O render da vista 3D vai para a folha de perspectivas (01/12/2026), num passo do desfazer. Devolve o aviso;
        levanta ValueError com o motivo da recusa (sem a folha ou sem lugar). Com `criar_folha` e sem a folha, cria
        antes uma folha de perspectivas vazia (outro passo do desfazer, 05/12/2026)."""
        from estructo.desenho import perspectivas_folha as pf
        if criar_folha and pf.folha_de_perspectivas(edificio) is None:
            from estructo_ui.janelas.emissao import SubstituirFolhas
            folha = pf.folha_de_perspectivas_nova(edificio, self.projeto.criterios_pranchas)
            self._configurar(SubstituirFolhas(self.projeto, edificio, edificio.folhas + [folha],
                                              f"Criar folha {folha.titulo}"))
        dif = pf.enviar_render(edificio, jpeg, largura, altura, self.projeto.criterios_pranchas)
        if not self._executar_dominio(dif):
            raise ValueError("A imagem não entrou na folha.")
        aviso = dif.descricao
        self.statusBar().showMessage(aviso, 6000)
        return aviso

    def anotacao_da_vista_3d(self, edificio, anotacao, imagem) -> None:
        """Grava a captura da vista 3D (PNG) e acrescenta a anotação ao edifício numa alteração."""
        from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
        pasta = self.pasta_capturas()
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / f"anotacao-{anotacao.id}.png"
        if imagem is not None and not imagem.isNull() and imagem.save(str(arquivo), "PNG"):
            anotacao.captura = str(arquivo)
        self._configurar(SubstituirAnotacoes(self.projeto, edificio, edificio.anotacoes + [anotacao]))
        area = f"compatibilização {anotacao.disciplina}" if anotacao.disciplina else "anotações internas"
        aviso = f"Anotação «{anotacao.titulo}» criada em {area}"
        if anotacao.disciplina and self.caminho_projeto:     # o relatório ao lado do projeto se refaz sozinho
            try:
                self.relatorio_compatibilizacao(edificio, self.caminho_relatorio_compatibilizacao(edificio),
                                                abrir=False)
                aviso += "; relatório de compatibilização atualizado"
            except OSError as erro:
                aviso += f"; relatório não atualizado ({erro})"
        self.statusBar().showMessage(aviso, 6000)

    def caminho_relatorio_compatibilizacao(self, edificio, disciplina: str | None = None):
        """PDF ao lado do projeto; o de uma disciplina leva a sigla dela no nome (…-compatibilizacao-EST-ARQ.pdf)."""
        from pathlib import Path
        base = Path(self.caminho_projeto) if self.caminho_projeto else self.pasta_capturas() / "projeto"
        nome = "".join(c if c.isalnum() or c in "-_" else "-" for c in edificio.nome).strip("-") or "edificio"
        sufixo = "-" + "-".join(disciplina.replace("×", " ").split()) if disciplina else ""
        return base.with_name(f"{base.stem}-{nome}-compatibilizacao{sufixo}.pdf")

    def relatorio_compatibilizacao(self, edificio=None, caminho=None, abrir: bool = True, disciplina=None):
        """Relatório de compatibilização do edifício em PDF (G.11): todas as anotações das disciplinas, com as
        capturas; sem caminho, grava ao lado do projeto. Devolve o caminho, ou None sem edifício."""
        import os

        from estructo.desenho.relatorio_compatibilizacao import gerar_pdf
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        caminho = caminho or self.caminho_relatorio_compatibilizacao(edificio, disciplina)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        pasta = os.path.dirname(self.caminho_projeto) if self.caminho_projeto else None
        n = gerar_pdf(self.projeto, edificio, caminho, pasta_base=pasta,
                      disciplinas=[disciplina] if disciplina else None)
        if abrir:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(caminho)))
            self.statusBar().showMessage(f"Relatório de compatibilização com {n} anotação(ões): {caminho}", 6000)
        return caminho

    # --- Importar IFC e BCF (BIM, 28/11/2026) ----------------------------------------------------------------------
    def importar_ifc(self, edificio=None):
        """BIM › Importar IFC: abre o 3D da compatibilização e pede o IFC da disciplina (arquivo e disciplina), na
        mesma origem da estrutura. Devolve a janela 3D."""
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        janela = self.abrir_3d_compatibilizacao(edificio)
        if janela is not None:
            janela.pedir_ifc()
        return janela

    def pedir_arquivo_dxf_3d(self, sugestao: str) -> str:
        """Arquivo .dxf do 3D (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar 3D em DXF", sugestao, "Desenho DXF (*.dxf)")
        return caminho

    def exportar_dxf_3d(self, edificio=None, caminho: str | None = None):
        """BIM › Exportar 3D em DXF (28/11/2026): os sólidos da estrutura que a vista 3D desenha (recortados na face),
        sem os IFC das outras disciplinas. Devolve o caminho, ou None."""
        from pathlib import Path

        from estructo.bim.dxf_3d import exportar_dxf_3d, nomes_dos_elementos
        from estructo.cena3d import Cena3D
        from estructo_ui.vista3d.malha import _peca
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        cena = Cena3D()
        cena.carregar(edificio)
        if not cena.exibidos:
            self.statusBar().showMessage("O edifício não tem elementos no 3D", 5000)
            return None
        if caminho is None:
            base = Path(self.caminho_projeto).parent if self.caminho_projeto else Path.home()
            caminho = self.pedir_arquivo_dxf_3d(str(base / f"{edificio.nome}-3D.dxf"))
            if not caminho:
                return None
        n = exportar_dxf_3d(cena.exibidos.values(), caminho, _peca, nomes_dos_elementos(edificio),
                            {p.id: p.nome for p in edificio.pavimentos})
        self.statusBar().showMessage(f"3D da estrutura em DXF com {n} peças: {caminho}", 6000)
        return caminho

    def pedir_arquivo_ifc(self, sugestao: str) -> str:
        """Arquivo .ifc da exportação (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar IFC", sugestao, "Modelo IFC4 (*.ifc)")
        return caminho

    def perguntar_armaduras_ifc(self) -> bool:
        """BIM.2b: «com armaduras» (as barras dos detalhamentos gerados); os testes trocam por uma função."""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Exportar IFC", "Exportar também as armaduras detalhadas (barras como "
                                 "IfcReinforcingBar)?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return r == QMessageBox.Yes

    def perguntar_escopo_ifc(self, opcoes: list[tuple[str, str]]) -> str | None:
        """BIM.7: o que exportar (edifício inteiro, a planta atual ou a seleção); os testes trocam por uma função.
        `opcoes`: [(chave, texto)]; devolve a chave escolhida, ou None se cancelou."""
        from PySide6.QtWidgets import QInputDialog
        textos = [t for _k, t in opcoes]
        texto, ok = QInputDialog.getItem(self, "Exportar IFC", "Exportar:", textos, 0, False)
        return next((k for k, t in opcoes if t == texto), None) if ok else None

    def _escopo_ifc(self, edificio):
        """(pavimentos, elementos) da exportação: None, None para o edifício inteiro (sem pergunta quando não há
        planta atual nem seleção)."""
        opcoes = [("edificio", f"Edifício inteiro ({edificio.nome})")]
        pav = next((p for p in edificio.pavimentos if p.id == self.pavimento_atual), None)
        if pav is not None:
            opcoes.append(("pavimento", f"Só a planta atual ({pav.nome})"))
        selecao = sorted(getattr(self, "_selecao_3d", frozenset()) or ())
        if selecao:
            opcoes.append(("selecao", f"Só os elementos selecionados ({len(selecao)})"))
        if len(opcoes) == 1:
            return None, None
        escolha = self.perguntar_escopo_ifc(opcoes)
        if escolha is None:
            return False
        if escolha == "pavimento":
            return [pav.id], None
        if escolha == "selecao":
            return None, selecao
        return None, None

    def exportar_ifc(self, edificio=None, caminho: str | None = None, armaduras: bool | None = None):
        """BIM › Exportar IFC (28/11/2026, PLANEJAMENTO 15): IFC4 da estrutura com sólidos extrudados recortados na
        face, um andar por pavimento e a origem compartilhada do projeto (J.19c). Devolve o caminho, ou None."""
        from pathlib import Path

        from estructo.bim.exportar_ifc import exportar_edificio
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        escopo = self._escopo_ifc(edificio)
        if escopo is False:
            return None
        pavimentos, elementos = escopo
        if caminho is None:
            base = Path(self.caminho_projeto).parent if self.caminho_projeto else Path.home()
            sufixo = (next(p.nome for p in edificio.pavimentos if p.id == pavimentos[0]) if pavimentos
                      else "selecao" if elementos else "estrutura")
            caminho = self.pedir_arquivo_ifc(str(base / f"{edificio.nome}-{sufixo}.ifc"))
            if not caminho:
                return None
        if armaduras is None:
            armaduras = self.perguntar_armaduras_ifc()
        avisos: list = []
        from estructo_ui.janelas import em_segundo_plano
        projeto = self.projeto
        n = em_segundo_plano.executar(          # 04/12/2026: janela de andamento (o IFC do edifício leva segundos)
            lambda: exportar_edificio(edificio, caminho, projeto, armaduras=armaduras, avisos=avisos,
                                      pavimentos=pavimentos, elementos=elementos),
            f"Gravando o IFC4 de {edificio.nome}…", self, "Exportar IFC")
        if not n:
            self.statusBar().showMessage("Nada a exportar: sem elementos no 3D", 5000)
            return None
        falta = f" ({len(avisos)} peças sem barras posicionadas)" if avisos else ""
        self.statusBar().showMessage(f"IFC4 da estrutura com {n} elementos{falta}: {caminho}", 8000)
        return caminho

    def pedir_arquivo_viewer(self, sugestao: str) -> str:
        """Arquivo .html do viewer (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _f = QFileDialog.getSaveFileName(self, "Gerar viewer para cliente e obra", sugestao,
                                                  "Página do navegador (*.html)")
        return caminho

    def pedir_opcoes_viewer(self) -> dict | None:
        """Opções do viewer (pedido do Eng. Rodrigo, 04/12/2026): armaduras e IFC embutido; G14V.12 senha das pranchas;
        G14V.13 (09/12/2026) os IFC da coordenação escolhidos numa lista. None = cancelou (os testes trocam por uma
        função)."""
        import os

        from estructo.bim.viewer import publicar as pub
        from estructo.bim.viewer.coordenacao import ifcs_do_edificio
        from estructo_ui.janelas.opcoes_viewer import DialogoOpcoesViewer
        edificio = getattr(self, "_edificio_do_viewer", None)
        pasta = os.path.dirname(self.caminho_projeto) if self.caminho_projeto else ""
        ifcs = ifcs_do_edificio(edificio, pasta) if edificio is not None else []
        visiveis = {m.id for m in getattr(edificio, "modelos_ifc", []) or [] if m.visivel}
        from estructo_ui import relatorios_viewer as rv
        caixa = DialogoOpcoesViewer(ifcs, pub.configurado(), visiveis, self,
                                    relatorios=rv.situacao(self._contexto_do_viewer(edificio)))
        if not caixa.exec():
            return None
        return caixa.opcoes()

    def _contexto_do_viewer(self, edificio):
        """O contexto dos relatórios quando o último processamento é deste edifício; senão None."""
        ctx = self.contexto_dos_relatorios()
        return ctx if ctx is not None and edificio is not None and ctx.edificio.id == edificio.id else None

    def _relatorios_do_viewer(self, edificio, pasta, quais) -> list:
        """G14V.14 (22/12/2026): os PDF do resumo estrutural e do relatório geral, gravados ao lado do viewer."""
        from PySide6.QtWidgets import QApplication

        from estructo import resumo_estrutural as re_
        from estructo_ui import relatorios_viewer as rv
        from estructo_ui.janelas import em_segundo_plano
        ctx = self._contexto_do_viewer(edificio) if quais else None
        if ctx is None:
            return []
        if rv.RESUMO in quais and re_.o_que_falta(ctx):
            em_segundo_plano.executar(lambda aviso: re_.calcular_o_que_falta(ctx, aviso),
                                      "Calculando a estabilidade global e as flechas do resumo…", self,
                                      "Gerar viewer", com_aviso=True)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)      # o PDF é montado na linha da interface
        try:
            return rv.gerar(ctx, pasta, quais)
        finally:
            QApplication.restoreOverrideCursor()

    def gerar_viewer(self, edificio=None, caminho: str | None = None):
        """G14V.2: Emitir › Gerar viewer. Um HTML único com o 3D da estrutura e as folhas emitidas (PDF) que estão na
        pasta escolhida, para o cliente e a obra abrirem no navegador sem o Estructo. Devolve o caminho, ou None."""
        from functools import partial
        from pathlib import Path

        from estructo.bim.viewer import exportar_viewer, pranchas_da_pasta
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        if caminho is None:
            base = Path(self.caminho_projeto).parent if self.caminho_projeto else Path.home()
            caminho = self.pedir_arquivo_viewer(str(base / f"{edificio.nome}-viewer.html"))
            if not caminho:
                return None
        self._edificio_do_viewer = edificio          # G14V.13: a lista dos IFC da coordenação do diálogo
        opcoes = self.pedir_opcoes_viewer()
        if opcoes is None:
            return None
        import os
        opcoes.setdefault("pasta_projeto", os.path.dirname(self.caminho_projeto) if self.caminho_projeto else "")
        # 04/12/2026: o estilo 3D e os dados da obra vêm do projeto; armaduras e IFC pelas opções
        from estructo.bim.viewer import publicar as pub
        logins = list(opcoes.pop("logins", None) or [])
        no_site = bool(logins) and pub.configurado()    # G14V.12: pranchas no site, com login; o 3D aberto
        relatorios = self._relatorios_do_viewer(edificio, Path(caminho).parent, opcoes.pop("relatorios", None) or [])
        exportar_viewer = partial(exportar_viewer, projeto=self.projeto, pranchas_no_site=no_site,
                                  relatorios=relatorios, **opcoes)

        pranchas = pranchas_da_pasta(Path(caminho).parent)
        obra = getattr(getattr(self.projeto, "obra", None), "nome", "") or ""
        from estructo_ui.janelas import em_segundo_plano
        avisos: list = []
        exportar_viewer = partial(exportar_viewer, avisos=avisos)
        em_segundo_plano.executar(lambda: exportar_viewer(edificio, caminho, pranchas, obra=obra),   # 04/12/2026
                                  "Montando o viewer (3D, disciplinas e folhas)…" if opcoes.get("coordenacao")
                                  else "Montando o viewer (3D e folhas)…", self, "Gerar viewer")
        from estructo.bim.viewer.coordenacao import tamanho_mb
        n_ifc = len(opcoes.get("coordenacao") or ())
        extra = f", {n_ifc} IFC da coordenação" if n_ifc else ""
        extra += f", {len(relatorios)} relatório(s)" if relatorios else ""
        falta = f" ({'; '.join(a for a in avisos if a.startswith('IFC'))})" if any(a.startswith("IFC") for a in avisos) else ""
        self.statusBar().showMessage(f"Viewer com o 3D{extra} e {len(pranchas)} folha(s), "
                                     f"{tamanho_mb(Path(caminho).stat().st_size)}: {caminho}{falta}", 8000)
        from estructo.desenho import perspectivas_folha as pf
        antes = self._qr_das_folhas(edificio)
        url = self.publicar_viewer(caminho)
        if url and self._qr_das_folhas(edificio) != antes:
            # G14V.10 (08/12/2026): QR novo; as folhas com o QR que já estão na pasta são regravadas com ele e o
            # viewer sai de novo, com o mesmo código de link, para levar a folha 001 com o QR para dentro dele
            from estructo.desenho import emitir as emt
            docs = {d.id for d in pf.documentos_com_qr(edificio)}
            folhas = {v.folha_id for v in edificio.vistas_folha if v.documento_id in docs}
            refeitos = emt.regravar_na_pasta(self.projeto, edificio, folhas, Path(caminho).parent,
                                             self.projeto.criterios_pranchas)
            if refeitos:
                pranchas = pranchas_da_pasta(Path(caminho).parent)
                if not no_site:                         # com as pranchas no site, o HTML não as leva
                    em_segundo_plano.executar(lambda: exportar_viewer(edificio, caminho, pranchas, obra=obra),
                                              "Montando o viewer com o QR nas folhas…", self, "Gerar viewer")
                    self.publicar_viewer(caminho)
        if url and no_site:
            self.publicar_pranchas_com_login(caminho, url, [*pranchas, *relatorios], logins)
        return caminho

    def publicar_pranchas_com_login(self, caminho: str, url: str, pranchas, logins) -> dict | None:
        """G14V.12 (pedido do Eng. Rodrigo, 08/12/2026): as folhas PDF vão ao site, só para quem entra com login e
        senha; o 3D segue aberto. Copia o link com os acessos para a área de transferência e os mostra."""
        from PySide6.QtWidgets import QApplication

        from estructo.bim.viewer import publicar as pub
        try:
            from estructo_ui.janelas import em_segundo_plano
            acessos = em_segundo_plano.executar(lambda: pub.publicar_pranchas(caminho, pranchas, logins),
                                                "Enviando as pranchas ao site…", self, "Gerar viewer")
        except pub.ErroPublicacao as erro:
            self.statusBar().showMessage(str(erro), 8000)
            return None
        if set(acessos) == {pub.LOGIN_OBRA}:            # senha por obra (decisão de 08/12/2026)
            texto = (f"Modelo 3D e pranchas: {url}\nSenha das pranchas (aba «Pranchas»): "
                     f"{acessos[pub.LOGIN_OBRA]}")
        else:
            texto = "\n".join([f"Modelo 3D e pranchas: {url}", "Pranchas: na aba «Pranchas», entre com"]
                              + [f"  login {login}  senha {senha}" for login, senha in acessos.items()])
        from estructo_ui import relatorios_viewer as rv
        if any(rv.do_viewer(pr) for pr in pranchas):
            texto += "\nA mesma senha abre os relatórios (aba «Relatórios»)."
        QApplication.clipboard().setText(texto)
        self.mostrar_acessos_viewer(texto)
        return acessos

    def mostrar_acessos_viewer(self, texto: str) -> None:
        """Gancho dos testes: os logins e senhas das pranchas (já copiados para a área de transferência)."""
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, "Viewer publicado", texto + "\n\n(Copiado para a área de transferência. As "
                                "senhas ficam no arquivo .link ao lado do viewer; o site guarda só o hash.)")

    def _qr_das_folhas(self, edificio) -> list[str]:
        """G14V.10: os links dos QR dos documentos já gerados (o bloco do Viewer e o QR antigo)."""
        from estructo.desenho import perspectivas_folha as pf
        return [d.aplicacao.get("qr", "") for d in pf.documentos_com_qr(edificio)]

    def publicar_viewer(self, caminho: str) -> str | None:
        """G14V.3 (D-940): com a senha do site no computador, publica no site EstructoCalc e copia o link (o do QR
        das pranchas) para a área de transferência. Sem a senha, o viewer fica só no arquivo."""
        from PySide6.QtWidgets import QApplication

        from estructo.bim.viewer import publicar as pub
        if not pub.configurado():
            return None
        try:
            url = pub.publicar_viewer(caminho)
        except pub.ErroPublicacao as erro:
            self.statusBar().showMessage(str(erro), 8000)
            return None
        QApplication.clipboard().setText(url)
        self.ligar_qr_ao_viewer(url)
        self.statusBar().showMessage(f"Viewer publicado: {url} (link copiado e posto no QR das perspectivas)", 10000)
        return url

    def ligar_qr_ao_viewer(self, url: str) -> bool:
        """G14V.3 (D-940): o link publicado vira o «Link do modelo 3D» do estilo das perspectivas (G.10b4), que gera
        o QR da folha. Pelo comando de critérios (desfaz com Ctrl+Z); G14V.10: os blocos do Viewer das folhas já geradas
        são refeitos com o link (comando de domínio). Mesmo link e QR já em dia, nada muda."""
        from dataclasses import replace

        from estructo import perspectiva as pv
        from estructo_ui.janelas.criterios_pranchas import SubstituirCriteriosPranchas
        if self.projeto is None:
            return False
        c = self.projeto.criterios_pranchas
        estilo = pv.EstiloPerspectiva.de_dict(getattr(c, "estilo_perspectiva", None) or None)
        mudou = estilo.link_modelo != url
        if mudou:
            estilo.link_modelo = url
            self._configurar(SubstituirCriteriosPranchas(self.projeto,
                                                         replace(c, estilo_perspectiva=estilo.para_dict())))
        # G14V.10 (08/12/2026): as folhas já geradas guardam o QR antigo (ou o lugar vazio); refaz o bloco do Viewer
        from estructo.desenho import perspectivas_folha as pf
        for edificio in self.projeto.edificios:
            dif = pf.ligar_qr_dos_documentos(edificio, url)
            if dif is not None and self._executar_dominio(dif):
                mudou = True
        if not mudou:
            return False
        if hasattr(self, "redesenhar_folhas"):
            self.redesenhar_folhas()
        return True

    def perguntar_criar_furos(self, n: int) -> bool:
        """Gancho dos testes: criar os furos de passagem sugeridos?"""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Interferências", f"{n} tubos atravessam vigas na horizontal. Criar os furos de "
                                 "passagem nas vigas (circulares, tubo + a folga dos critérios de vigas)?", QMessageBox.Yes | QMessageBox.No,
                                 QMessageBox.No)
        return r == QMessageBox.Yes

    def verificar_interferencias(self, edificio=None) -> int:
        """BIM › Coordenação › Interferências (28/11/2026): a estrutura contra cada IFC de disciplina do edifício (na
        origem compartilhada); cada interferência nova vira anotação de compatibilização da disciplina do IFC, com
        marcação no ponto. Devolve o nº de anotações criadas."""
        import datetime
        import os

        from estructo.bim import interferencias as it
        from estructo.bim.dxf_3d import nomes_dos_elementos
        from estructo.bim.exportar_ifc import Georreferencia
        from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc
        from estructo.cena3d import Cena3D
        from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        modelos = list(getattr(edificio, "modelos_ifc", []) or []) if edificio is not None else []
        if not modelos:
            self.statusBar().showMessage("Carregue os IFC das outras disciplinas (BIM › Importar IFC) primeiro", 5000)
            return 0
        cena = Cena3D()
        cena.carregar(edificio)
        prismas = list(cena.exibidos.values())
        nomes = nomes_dos_elementos(edificio)
        pavs = {p.id: p.pavimento_id for p in prismas}
        pasta = os.path.dirname(self.caminho_projeto) if self.caminho_projeto else ""
        geo = Georreferencia.do_projeto(self.projeto)
        hoje = datetime.date.today().strftime("%d/%m/%Y")
        autores = getattr(getattr(self.projeto, "obra", None), "autores", None) or []
        from estructo import criterios as cr
        folga_furo = float(cr.valor_efetivo("vigas_folga_furo_passagem", getattr(self.projeto, "criterios", ()) or (),
                                            edificio.norma, edificio=edificio.id).valor)   # D-932
        novas, falhas, furos, falhas_furo = [], [], [], []
        for m in modelos:
            caminho = m.caminho if os.path.isabs(m.caminho) or not pasta else os.path.join(pasta, m.caminho)
            try:
                from estructo_ui.janelas import em_segundo_plano          # fluidez (11/12/2026): fora da linha da tela
                malhas = em_segundo_plano.executar(lambda c=caminho: ler_ifc(c, geo), "Lendo o modelo IFC…", self,
                                                   titulo="Ler IFC")
            except ErroLeituraIFC:
                falhas.append(m.nome or m.caminho)
                continue
            achados = it.interferencias(prismas, malhas)
            pares, avisos_furo = it.furos_sugeridos(achados, edificio, malhas, prismas, folga=folga_furo)
            furos += [x for x in pares if not any(x[0] == y[0] and x[1].viga_id == y[1].viga_id
                                                  and abs(x[1].posicao - y[1].posicao) <= 0.05 for y in furos)]
            falhas_furo += avisos_furo
            novas += it.anotacoes(achados, m.disciplina, nomes, list(edificio.anotacoes) + novas, pavs, hoje,
                                  autores[0] if autores else "")
        if novas:
            self._configurar(SubstituirAnotacoes(self.projeto, edificio, edificio.anotacoes + novas))
        aviso = f"Interferências: {len(novas)} novas anotações de compatibilização"
        # furos de passagem sugeridos nas vigas (28/11/2026, D-932): só com o sim do engenheiro; a verificação da
        # 13.2.5.1 vem no processamento das vigas
        criados = 0
        if furos and self.perguntar_criar_furos(len(furos)):
            from estructo.modelo import comandos as cm
            usados: dict = {}
            for pav_id, furo in furos:
                pav = next(p for p in edificio.pavimentos if p.id == pav_id)
                nomes_pav = usados.setdefault(pav_id, {f.nome for f in pav.furos_viga})
                n = 1
                while f"F{n}" in nomes_pav:
                    n += 1
                furo.nome = f"F{n}"
                nomes_pav.add(furo.nome)
                if self._executar_dominio(cm.criar(edificio, furo, pav_id)):
                    criados += 1
            aviso += f"; {criados} furos de passagem criados nas vigas"
        if falhas_furo:
            aviso += f"; {len(falhas_furo)} tubos verticais (sem furo de viga)"
        if falhas:
            aviso += f"; IFC que não abriram: {', '.join(falhas)}"
        self.statusBar().showMessage(aviso, 8000)
        return len(novas)

    def menu_bcf(self) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("menu_bcf")
        exp = menu.addAction(icone("bcf"), "Exportar BCF…")
        exp.setObjectName("bcf_exportar")
        exp.setToolTip("Grava os itens da compatibilização em BCF 2.1 (.bcfzip), com comentários, vista e captura, "
                       "para abrir no Trimble Connect, Revit, Navisworks, Solibri ou BIMcollab")
        exp.triggered.connect(lambda: self.exportar_bcf())
        imp = menu.addAction(icone("importar_bcf"), "Importar BCF…")
        imp.setObjectName("bcf_importar")
        imp.setToolTip("Lê um .bcfzip de outra disciplina: tópicos novos viram itens da compatibilização; os que já "
                       "existem ganham os comentários novos e o status")
        imp.triggered.connect(lambda: self.importar_bcf())
        menu.setToolTipsVisible(True)
        return menu

    def pedir_arquivo_bcf(self, salvar: bool, sugestao: str = "") -> str:
        """Arquivo .bcfzip (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        if salvar:
            caminho, _f = QFileDialog.getSaveFileName(self, "Exportar BCF", sugestao, "BCF (*.bcfzip *.bcf)")
        else:
            caminho, _f = QFileDialog.getOpenFileName(self, "Importar BCF", sugestao, "BCF (*.bcfzip *.bcf)")
        return caminho

    def pedir_disciplina_bcf(self, caminho: str) -> str | None:
        """Disciplina dos tópicos sem rótulo EST × … (pelo nome do arquivo); os testes trocam por uma função."""
        import os

        from estructo_ui.vista3d.painel_ifc import DialogoDisciplinaIFC
        d = DialogoDisciplinaIFC(os.path.basename(caminho), self)
        d.setWindowTitle("Importar BCF da disciplina")
        return d.disciplina.currentData() if d.exec() else None

    def exportar_bcf(self, edificio=None, caminho: str | None = None, disciplina: str | None = None):
        """Os itens da compatibilização (todas as disciplinas ou uma) em BCF 2.1. Devolve o caminho, ou None."""
        from pathlib import Path

        from estructo.bim.bcf import exportar_bcf
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        itens = [a for a in edificio.anotacoes if a.disciplina and (disciplina is None or a.disciplina == disciplina)]
        if not itens:
            self.statusBar().showMessage("Nenhum item de compatibilização para exportar", 5000)
            return None
        if caminho is None:
            caminho = self.pedir_arquivo_bcf(True, str(self.caminho_relatorio_compatibilizacao(edificio, disciplina)
                                                        .with_suffix(".bcfzip")))
            if not caminho:
                return None

        def captura(a):
            try:
                return Path(a.captura).read_bytes() if a.captura else None
            except OSError:
                return None
        n = exportar_bcf(itens, caminho, captura)
        self.statusBar().showMessage(f"BCF gravado com {n} {'item' if n == 1 else 'itens'}: {caminho}", 6000)
        return caminho

    def importar_bcf(self, edificio=None, caminho: str | None = None, disciplina: str | None = None):
        """Lê o .bcfzip e leva os tópicos aos itens da compatibilização numa alteração (com desfazer). Devolve
        (novos, atualizados), ou None."""
        import copy

        from estructo.bim.bcf import ErroBCF, importar_bcf, mesclar
        from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        caminho = caminho or self.pedir_arquivo_bcf(False)
        if not caminho:
            return None
        try:
            topicos = importar_bcf(caminho)
        except ErroBCF as erro:
            self.statusBar().showMessage(f"BCF não lido: {erro}", 8000)
            return None
        disciplina = disciplina or self.pedir_disciplina_bcf(caminho)
        if not disciplina:
            return None
        pasta = self.pasta_capturas()

        def gravar(a, dados):
            pasta.mkdir(parents=True, exist_ok=True)
            arquivo = pasta / f"anotacao-{a.id}.png"
            arquivo.write_bytes(dados)
            return str(arquivo)
        anotacoes = copy.deepcopy(edificio.anotacoes)
        novos, atualizados = mesclar(anotacoes, topicos, disciplina, gravar)
        if novos or atualizados:
            self._configurar(SubstituirAnotacoes(self.projeto, edificio, anotacoes))
        self.statusBar().showMessage(f"BCF importado: {novos} novos, {atualizados} atualizados", 6000)
        return novos, atualizados

    def janela_compatibilizacao(self, edificio=None):
        """Relatório de compatibilização na tela (27/11/2026): cartões das disciplinas › itens › vista e comentários,
        no modelo da Lista de emissão. OK grava numa alteração; «Gerar PDF» e «Abrir na vista 3D» agem ao fechar."""
        import os

        from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
        from estructo_ui.janelas.relatorio_compatibilizacao import JanelaRelatorioCompatibilizacao
        edificio = edificio or (self._edificio_selecionado() if self.projeto else None)
        if edificio is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        pasta = os.path.dirname(self.caminho_projeto) if self.caminho_projeto else None
        self.janela_compat = janela = JanelaRelatorioCompatibilizacao(self.projeto, edificio, pasta, self)
        janela.pasta_anexos = str(self.pasta_anexos())
        ok = janela.exec()
        self.janela_compat = None
        if ok and janela.alterado():
            self._configurar(SubstituirAnotacoes(self.projeto, edificio, janela.anotacoes))
        if ok and janela.pedir_pdf:
            self.relatorio_compatibilizacao(edificio, disciplina=janela.pdf_disciplina)
        if ok and janela.pedir_3d:
            self.abrir_3d_compatibilizacao(edificio)
        if ok and janela.anotacao_para_abrir:
            self.abrir_anotacao_no_3d(edificio, janela.anotacao_para_abrir)
        return janela

    def modelos_ifc_alterados(self, edificio, modelos) -> None:
        """Os IFC carregados ou com estilo trocado na vista 3D entram no projeto numa alteração só."""
        from estructo_ui.janelas.anotacoes import SubstituirModelosIFC
        if modelos != edificio.modelos_ifc:
            self._configurar(SubstituirModelosIFC(self.projeto, edificio, modelos))

    def vistas_salvas_alteradas(self, edificio, vistas) -> None:
        """As vistas salvas, renomeadas, reordenadas ou excluídas na vista 3D entram no projeto (com desfazer)."""
        from estructo_ui.janelas.anotacoes import SubstituirVistasSalvas
        if vistas != edificio.vistas_salvas:
            self._configurar(SubstituirVistasSalvas(self.projeto, edificio, vistas))

    def caixas_corte_alteradas(self, edificio, caixas) -> None:
        """As caixas de corte salvas, renomeadas, marcadas para a prancha ou excluídas na vista 3D entram no projeto
        (com desfazer)."""
        from estructo_ui.janelas.anotacoes import SubstituirCaixasCorte
        if caixas != edificio.caixas_corte:
            self._configurar(SubstituirCaixasCorte(self.projeto, edificio, caixas))

    NOVO_ITEM_ANEXO = "Novo item com esta vista…"

    def pedir_arquivos_anexo(self) -> list[str]:
        """Arquivos a anexar (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminhos, _f = QFileDialog.getOpenFileNames(self, "Adicionar anexo", "", "Todos os arquivos (*)")
        return caminhos

    def escolher_item_anexo(self, opcoes: list[str]) -> str | None:
        """Item que recebe o anexo (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getItem(self, "Adicionar anexo", "Item da compatibilização", opcoes, 0, False)
        return texto if ok else None

    def anexar_do_3d(self, edificio, janela=None, caminhos: list[str] | None = None):
        """«Adicionar anexo» da barra da seleção do 3D (28/11/2026): os arquivos vão para a pasta dos anexos e para
        um item da compatibilização, escolhido na lista ou criado com a vista (como a captura). Numa alteração, com
        desfazer. Devolve o item, ou None."""
        import copy
        import datetime

        from estructo.modelo.anotacoes import anexar
        from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
        caminhos = self.pedir_arquivos_anexo() if caminhos is None else caminhos
        if not caminhos:
            return None
        itens = [a for a in edificio.anotacoes if a.disciplina]
        rotulos = {f"{k}. {a.disciplina} · {a.titulo}": a.id for k, a in enumerate(itens, start=1)}
        opcoes = ([self.NOVO_ITEM_ANEXO] if janela is not None else []) + list(rotulos)
        escolha = self.escolher_item_anexo(opcoes) if opcoes else None
        if not escolha:
            return None
        if escolha == self.NOVO_ITEM_ANEXO:
            criada = janela.capturar_anotacao()
            if criada is None:
                return None
            alvo_id = criada.id
        else:
            alvo_id = rotulos[escolha]
        anotacoes = copy.deepcopy(edificio.anotacoes)
        alvo = next(a for a in anotacoes if a.id == alvo_id)
        autores = getattr(getattr(self.projeto, "obra", None), "autores", None) or []
        hoje = datetime.date.today().strftime("%d/%m/%Y")
        novos = []
        for c in caminhos:
            try:
                novos.append(anexar(alvo, c, self.pasta_anexos(), autores[0] if autores else "", hoje))
            except OSError as erro:
                self.statusBar().showMessage(f"Anexo não copiado: {erro}", 6000)
        if not novos:
            return None
        self._configurar(SubstituirAnotacoes(self.projeto, edificio, anotacoes))
        self.statusBar().showMessage(f"{len(novos)} anexo(s) em «{alvo.titulo}»", 6000)
        return next(a for a in edificio.anotacoes if a.id == alvo_id)

    def grupos_3d_alterados(self, edificio, grupos) -> None:
        """Os grupos do organizador mudados na vista 3D entram no projeto (com desfazer)."""
        from estructo.modelo import comandos as cm
        antes, depois = {g.id: g for g in edificio.grupos_3d}, {g.id: g for g in grupos}
        usados = [v.nome for v in edificio.vistas_desenho if v.grupo_id in antes.keys() - depois.keys()]
        if usados:                                   # MET.22g
            self.statusBar().showMessage(f"O grupo é usado por {', '.join(usados)}; apague antes a vista ou troque o grupo dela", 8000)
            self._grupos_nas_vistas(edificio)
            return
        dif = cm.diferenca_dos_grupos(edificio, grupos)
        if not dif.vazia and not self._executar_dominio(dif):
            self._grupos_nas_vistas(edificio)        # recusado: a vista 3D volta ao que está no projeto

    def _abrir_o_que_esconde(self) -> None:
        """A caixa de grupos quando só há grupo oculto ou bloqueado; senão, a de layers."""
        layers = self.layers.atual()
        e = layers.estado if layers is not None else None
        so_grupos = e is not None and (e.dos_grupos or e.presos) and not (e.fora or e.bloqueados or e.pecas or e.so_pecas)
        (self.grupos if so_grupos else self.layers).abrir_caixa()

    def _grupos_nas_vistas(self, edificio) -> None:
        for janela in self.janelas_3d:
            if shiboken6.isValid(janela) and janela.edificio is edificio and \
                    getattr(janela, "grupos_3d", edificio.grupos_3d) != edificio.grupos_3d:
                janela.definir_grupos_3d(edificio.grupos_3d)
        self.grupos.mudaram()                        # MET.22g

    def abrir_3d_compatibilizacao(self, edificio=None):
        """Vista 3D da estrutura com os IFC das disciplinas e o painel «Modelos» aberto, para carregar outros."""
        janela = self.abrir_vista3d_em_janela(edificio)
        if janela is not None:
            janela.acoes_trilho["modelos"].setChecked(True)
            janela._abrir_painel(0, True)
            janela.setWindowTitle(f"Estructo • Compatibilização 3D • {janela.edificio.nome}")
        return janela

    def abrir_anotacao_no_3d(self, edificio, anotacao_id: str):
        """Vista 3D na câmera em que a anotação foi feita, com as marcações dela."""
        import copy
        a = next((x for x in edificio.anotacoes if x.id == anotacao_id), None)
        janela = self.abrir_vista3d_em_janela(edificio)
        if a is None or janela is None:
            return janela
        # câmera e, nos itens feitos depois das vistas salvas (28/11/2026), corte, visibilidade e olho dos IFC
        janela.aplicar_estado(a.camera, a.estado)
        camada = janela.vista.marcacoes()
        camada.marcacoes = copy.deepcopy(a.marcacoes)
        janela.vista.desenhar_agora()
        return janela

    def _sincronizar_selecao_3d(self, itens) -> None:
        ids = {d[-1] for d in (i.data() for i in itens)
               if isinstance(d, tuple) and d and d[0] in ("pilar", "viga", "objeto_volumetria", "piscina")}
        self._selecao_3d = frozenset(ids) | self._fora_da_arvore
        self.conjuntos.conferir()                   # MET.26
        if not self._do_3d:
            self._chaves_3d = None                  # seleção pela árvore: o elemento inteiro, sem peça
        for vista in self._vistas_3d():
            if vista.cena.edificio is not None:
                vista.conjunto = self.conjuntos.marcado         # MET.26
                vista.selecionar(self._selecao_das_vistas())
        for planta in self._plantas():
            planta.selecionar(self._selecao_3d)
        self.tabelas.selecionar(self._selecao_3d)
        for janela in self.vistas_de_trabalho:
            janela.definir_selecao(self._selecao_3d)
        if (posicao := self._janela_da_posicao()) is not None:         # MET.32
            posicao.definir_selecao(self._selecao_3d)
        if (curva := getattr(self, "janela_curva", None)) is not None:         # AS.4c
            curva.definir_selecao(self._selecao_3d)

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
        if (self.projeto is None or not all(math.isfinite(v) for v in (ref.x0, ref.y0, ref.rotacao))
                or not self._licenca_permite_edicao()):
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
        self.layers.ligar_planta(planta)                 # IU.LM1
        self._seletor_de_pavimento_na_barra(planta)
        if planta.edificio is not None and planta.pavimento_ativo:       # 26/11/2026: miniatura da planta aberta
            self.pedir_miniatura(("pavimento", planta.edificio.id, planta.pavimento_ativo))
        planta.botao_grade.setChecked(self.botao_grade.isChecked())   # a grade segue o botão da barra de estado
        planta.medidaFeita.connect(lambda m, p=planta: self.statusBar().showMessage(
            f"Distância medida: {p._formatar_coordenada(m)} {unidade_de_apresentacao('coordenada')}", 15000))
        if getattr(self, "estado_plotagem", "modelador") != "modelador":   # planta nova segue o Ctrl+P / Ctrl+Shift+V
            planta.definir_estado_plotagem(self.estado_plotagem)
        QTimer.singleShot(0, self._atualizar_marcadores)   # J.6: o 3D do mesmo arranjo nasce logo depois da planta
        QTimer.singleShot(0, self.atualizar_mapa)          # R.12: idem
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
        planta.caixaSelecionou.connect(lambda ids, aditivo, p=planta: self._ao_selecionar_por_caixa(p, ids, aditivo))
        planta.corteDesenhado.connect(lambda a, b, tipo, h, p=planta: self._criar_corte(p, a, b, tipo, h))
        planta.corteEditado.connect(self._editar_corte)
        planta.espelharPedido.connect(lambda a, b, p=planta: self._espelhar(p, a, b))
        planta.rodarPedido.connect(lambda c, ang, p=planta: self._rodar(p, c, ang))
        planta.escalarPedido.connect(lambda c, f, p=planta: self._escalar(p, c, f))
        # 11/11/2026: criado o texto, símbolo ou furo, volta ao Selecionar; cancelado ou recusado, segue no comando
        planta.desenhoPedido.connect(lambda tipo, estilo, pontos, p=planta: self._criar_desenho(p, tipo, estilo, pontos)
                                     and p.comando != "cota_continua" and p.ativar_selecionar())
        planta.comprimentoPedido.connect(lambda ident, novo, inicio, p=planta: self._mudar_comprimento(p, ident, novo, inicio))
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
        from estructo_ui import paineis_planta as pap               # PRE.8
        planta.enchimentoConcluido.connect(lambda lajes, p=planta: (
            pap if p.rotulo_enchimento in pap.ROTULOS else ench).distribuir(self, p, lajes))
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
        if self._sem_edicao_nas_formas(anotacao=True) or not self._licenca_permite_edicao():
            return
        ed = planta.edificio
        pav = next((p for p in ed.pavimentos if p.id == planta.pavimento_ativo), None) if ed else None
        if pav is None:
            return
        from estructo.modelo import proxima_letra_corte
        letra = proxima_letra_corte({c.titulo for c in ed.cortes} | {c.titulo for p in ed.pavimentos for c in p.cortes})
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
            antes = list(dono.cortes)
            dono.cortes = list(cortes)
            self._folhas_com_o_corte_mudado(dono, antes)
            if self.projeto is not None:
                self.projeto.registrar_alteracao()
            for p in self._plantas():
                p.redesenhar()
        return escrever

    def _folhas_com_o_corte_mudado(self, dono, antes) -> None:
        """SF.3: as folhas que desenham as linhas de corte mudadas ficam desatualizadas."""
        from estructo.modelo.invalidacao import marcar_cortes
        e = next((x for x in (self.projeto.edificios if self.projeto is not None else ())
                  if x is dono or any(p is dono for p in x.pavimentos)), None)
        if e is not None and marcar_cortes(e, dono, antes, dono.cortes):
            self._atualizar_no_edificios()
            self.redesenhar_folhas()

    def _editar_corte(self, ident: str, a, b, profundidade: float) -> bool:
        """J.1h: grips do corte (pontas e profundidade): uma ação que o Ctrl+Z desfaz; o corte segue escolhido."""
        if self._sem_edicao_nas_formas(anotacao=True):
            return False
        if not self._licenca_permite_edicao():
            for p in self._plantas():                  # o corte arrastado volta ao lugar
                p.redesenhar()
            return False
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
        """J.1h: Delete com cortes escolhidos: saem numa ação só (Ctrl+Z desfaz); os elementos escolhidos junto ficam
        para um segundo Delete (a pilha do modelo é outra, MOD-21)."""
        if self._sem_edicao_nas_formas(anotacao=True) or not self._licenca_permite_edicao():
            return False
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
        if type(obj).__name__ == "Laje" and campo == "deslocamento_titulo":   # 07/12/2026: painel vazio leva a laje
            self._executar_dominio(cm.mover_titulo_da_laje(planta.edificio, ident, deslocamento))
            return
        self._executar_dominio(cm.alterar(planta.edificio, ident, **{campo: deslocamento}))

    def _marcas_da_laje(self, planta, laje) -> list:
        """Marcas de nível gravadas da laje (deslocamentos do centroide, m); a automática vira gravada aqui."""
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

    _metalicas_da_selecao: dict | None = None

    def _elemento_fora_da_arvore(self, ident: str):
        if self._metalicas_da_selecao is not None and ident in self._metalicas_da_selecao:
            return self._metalicas_da_selecao[ident]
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
                              pav.escadas, pav.blocos, pav.muros, pav.sapatas, pav.tubuloes, pav.vigas_alavanca,
                              pav.cortinas, pav.sondagens, pav.consolos,    # P.6i2, P.6h1, P.17f, P.12e1c
                              pav.paredes, pav.piscinas,      # PS.3b
                              pav.cargas_pontuais, pav.impactos_pilar, pav.cargas_reservatorio,
                              pav.cargas_cobertura):          # 23/11/2026: as cargas soltas se escolhem
                    obj = next((o for o in lista if o.id == ident), None)
                    if obj is not None:
                        return obj
            barra = next((x for x in e.barras_metalicas if x.id == ident), None)   # MET.20c
            if barra is not None:
                return barra
            chapas = next((x for x in e.conjuntos_metalicos if x.id == ident), None)   # AS.9a: telhas e painéis
            if chapas is not None:
                return chapas
            detalhe = next((x for x in (*e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas) if x.id == ident), None)   # MET.25
            if detalhe is not None:
                return detalhe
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
        from estructo.cena3d import elemento_da_chave
        if self.layers.bloqueado(elemento_da_chave(ident)):         # IU.LM1
            return
        planta = next((p for p in self._plantas() if getattr(p, "_clique_de_selecao", False)), None)
        todas = self._com_o_trelicado(planta, [ident]) if ident and planta is not None else frozenset()
        if len(todas) > 1:
            antes, self._chaves_3d = self._selecao_3d if aditivo else frozenset(), None
            self._selecionar_do_3d(antes - todas if todas <= antes else antes | todas)
            return
        self._ao_clicar_no_3d(ident, aditivo)

    @staticmethod
    def _com_o_trelicado(planta, ids) -> frozenset:
        """MET.20f2: na planta, o pilar treliçado metálico é uma figura só (o id do primeiro banzo): escolhê-la leva todas as barras dele."""
        if planta.edificio is None or not planta.edificio.conjuntos_metalicos:
            return frozenset(ids)
        from estructo.modelo.conjuntos_metalicos import com_o_trelicado_inteiro
        return frozenset(com_o_trelicado_inteiro(planta.edificio, list(ids)))

    def _ao_selecionar_por_caixa(self, planta, ids, aditivo: bool) -> None:
        """A caixa da planta escolhe elementos inteiros. MA.2: as peças do clique anterior saem da conta; sem isso, o
        Shift ou o Ctrl seguinte partia delas e a seleção da caixa se perdia."""
        antes, self._chaves_3d = self._selecao_3d if aditivo else frozenset(), None
        self._selecionar_do_3d(self._com_o_trelicado(planta, ids) | antes)

    def _ao_clicar_no_3d(self, ident: str, aditivo: bool) -> None:
        """Clique no 3D: escolhe o elemento (Ctrl soma ou tira); clique no vazio sem Ctrl limpa a seleção. O clique pode
        trazer a peça (a ocorrência num pavimento, 28/11/2026): a árvore, o inspector e os comandos recebem o elemento
        dela, e as vistas 3D, a peça (`_selecao_das_vistas`)."""
        from estructo.cena3d import elemento_da_chave
        chaves = set(self._chaves_3d if self._chaves_3d is not None else self._selecao_3d)
        if aditivo:
            novo = chaves ^ {ident} if ident else chaves
        else:
            novo = {ident} if ident else set()
        self._chaves_3d = frozenset(novo)
        self._selecionar_do_3d(frozenset(elemento_da_chave(k) for k in novo))

    def _ao_escolher_area(self, chaves, aditivo: bool) -> None:
        """Seleção por área no 3D (fatia 4, 28/11/2026): as peças ou elementos pegos; Ctrl soma à seleção."""
        from estructo.cena3d import elemento_da_chave
        if getattr(self, "_escolha_apoio_escada", None) is not None:          # o clique ali escolhe o apoio, um só
            return
        atuais = set(self._chaves_3d if self._chaves_3d is not None else self._selecao_3d)
        layers = self.layers.atual()                     # IU.LM1: o bloqueado não se escolhe
        chaves = {k for k in chaves if layers is None or not layers.bloqueado(elemento_da_chave(k))}
        novo = (atuais | chaves) if aditivo else chaves
        self._chaves_3d = frozenset(novo)
        self._selecionar_do_3d(frozenset(elemento_da_chave(k) for k in novo))

    def _selecao_das_vistas(self) -> frozenset[str]:
        """A seleção que vai às vistas 3D: a do projeto, com a peça escolhida no 3D no lugar do elemento dela."""
        from estructo.cena3d import elemento_da_chave
        if not self._chaves_3d:
            return self._selecao_3d
        pecas = {k for k in self._chaves_3d if elemento_da_chave(k) != k and elemento_da_chave(k) in self._selecao_3d}
        trocados = {elemento_da_chave(k) for k in pecas}
        return frozenset(pecas) | (self._selecao_3d - trocados)

    def _selecionar_do_3d(self, ids) -> None:
        """Leva uma seleção feita no 3D à árvore (e por ela ao inspector e às outras vistas 3D)."""
        self._modelador_em_dia()
        from estructo.modelo import trechos_viga
        self._selecao_pendente = None              # IU.F115: a seleção de agora vence a que esperava o quadro
        with trechos_viga.memoria():               # IU.F114: os vãos de cada viga uma vez por seleção
            if self._adiar_selecao_para_depois_do_quadro(ids):
                return
            self._selecionar_do_3d_agora(ids)

    SELECAO_DEPOIS_DO_QUADRO = os.environ.get("ESTRUCTO_SELECAO_DEPOIS_DO_QUADRO", "1") != "0"

    def _selecionar_depois_do_comando_em_duas_etapas(self, ids) -> None:
        """IU.F145 (20/12/2026, comandos ≤ 50 ms com o 3D à vista): a seleção que o comando troca (o Delete limpa) entra
        nas plantas na hora e, com a planta do comando em duas etapas (IU.F105), a árvore, o painel e as vistas 3D vêm
        logo depois do quadro, como no clique (IU.F115) e como o 3D do comando. Apagar uma viga no LAZER da OBRA-7: o
        3D redesenhava (sem a seleção, com a viga ainda lá) antes do quadro da planta. Fora disso: na hora."""
        planta = self._planta_de_trabalho() if hasattr(self, "_planta_de_trabalho") else None
        if planta is not None and getattr(planta, "_etapa2_pendente", False):
            from estructo.modelo import trechos_viga
            self._selecao_pendente = None
            with trechos_viga.memoria():
                if self._adiar_selecao_para_depois_do_quadro(ids, planta=planta):
                    return
        self._selecionar_do_3d(ids)

    def _adiar_selecao_para_depois_do_quadro(self, ids, planta=None) -> bool:
        """IU.F115 (15/12/2026, selecionar com um clique ≤ 50 ms): o clique na planta mostra a seleção (realce, grips,
        trecho) no quadro do clique; a árvore, a aba do ribbon, o painel de propriedades, as tabelas e as vistas 3D
        vêm logo depois do quadro (como os comandos, IU.F108), com a seleção daquele momento. Os comandos (Delete,
        Mover, propriedades) leem `_selecao_3d`, que já é a nova. Na OBRA-7 eles somavam ~15–20 ms antes do quadro.
        Só o clique da planta visível (`_clique_de_selecao`); 3D, árvore e o próprio programa: na hora, como antes.
        ESTRUCTO_SELECAO_DEPOIS_DO_QUADRO=0 desliga. True se ficou para depois.
        IU.F145 (20/12/2026): `planta` dada é a do comando em duas etapas (a seleção que o Delete limpa), no lugar da
        do clique."""
        if not self.SELECAO_DEPOIS_DO_QUADRO:
            return False
        plantas = self._plantas()
        if planta is None:
            planta = next((p for p in plantas if getattr(p, "_clique_de_selecao", False)), None)
        # MT.1: o clique na vista de trabalho e na Estrutura 3D espera o quadro delas
        canvas = getattr(planta, "canvas", None) or next((j.quadro for j in getattr(self, "vistas_de_trabalho", ()) if j.quadro.no_clique), None)
        if canvas is None or not hasattr(canvas, "depois_de_pintar") or not canvas.isVisible():
            return False
        ids = frozenset(ids)
        metalicas = {x.id for e in (self.projeto.edificios if self.projeto else ()) for x in (*e.barras_metalicas, *e.chapas_metalicas, *e.parafusos_metalicos)} \
            if len(ids) > 8 else frozenset()                      # MT.2e: a janela de seleção pega o galpão inteiro
        dados = {i: self._dado_do_elemento(i) for i in ids - metalicas}
        fora = ids & metalicas | {i for i, d in dados.items() if d is None and self._elemento_fora_da_arvore(i) is not None}
        # a mesma conta de `_sincronizar_selecao_3d` (o que a árvore marcaria), feita sem percorrer a árvore
        selecao = frozenset(d[-1] for d in dados.values() if d is not None and d[0] in ("pilar", "viga")) | fora
        self._fora_da_arvore = fora
        self._selecao_3d = selecao
        for p in plantas:
            p.selecionar(selecao)
        self._selecao_pendente = (ids, selecao)
        canvas.depois_de_pintar(self._selecao_depois_do_quadro)
        QTimer.singleShot(200, self._selecao_depois_do_quadro)   # sem quadro (janela coberta): mesmo assim
        return True

    def _selecao_depois_do_quadro(self) -> None:
        pendente, self._selecao_pendente = getattr(self, "_selecao_pendente", None), None
        if pendente is None or not shiboken6.isValid(self) or not shiboken6.isValid(self.modelo_arvore):
            return
        ids, selecao = pendente
        if getattr(self, "_selecao_3d", None) != selecao:
            return                                   # a seleção mudou por outro caminho (árvore, comando): fica a dela
        from estructo.modelo import trechos_viga
        with trechos_viga.memoria():
            self._selecionar_do_3d_agora(ids)

    def _selecionar_do_3d_agora(self, ids) -> None:
        # MT.1: com muitas peças, um índice no lugar de procurar cada uma no edifício
        self._metalicas_da_selecao = {x.id: x for e in self.projeto.edificios for x in (*e.barras_metalicas, *e.chapas_metalicas, *e.parafusos_metalicos)} \
            if self.projeto is not None and len(ids) > 20 else None
        try:
            self._selecionar_na_arvore(ids)
        finally:
            self._metalicas_da_selecao = None

    def _selecionar_na_arvore(self, ids) -> None:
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
        if type(objetos[0]).__name__ == "ConjuntoMetalico" and len(objetos) == 1:         # AS.9a
            from estructo.modelo import fechamentos as fc
            o = objetos[0]
            e = next(e for e in self.projeto.edificios if any(x is o for x in e.conjuntos_metalicos))
            self.inspector.limpar(o.nome, f"{o.tipo}, {fc.descrever(e, o)} Aço › {o.tipo} abre os valores desta macro para mudar. Delete apaga.")
            return
        if type(objetos[0]).__name__ == "SoldaMetalica" and len(objetos) == 1:            # MET.41
            from estructo.aplicacoes import simbolos_de_solda as ss
            e = next(e for e in self.projeto.edificios if any(x is objetos[0] for x in e.soldas_metalicas))
            m = next((m for m in ss.marcas(e) if objetos[0].id in m.soldas), None)
            if m is not None:
                self.inspector.limpar("Solda de obra" if m.obra else "Solda do conjunto", f"Une {m.lista}. Delete apaga a solda e separa as peças, que ficam no lugar.")
                return
        painel = self._painel_do_tipo(objetos)
        if painel is not None:
            self.inspector.mostrar(*painel)
            return
        tipos = {type(o).__name__ for o in objetos}
        if len(tipos) == 1:
            # AB.6 (06/12/2026): elemento de um tipo só sem descrição no painel (o bloco sobre estacas): nada do nome
            # interno da classe nem do aviso de «tipos diferentes»; o caminho para editar
            tipo = tipos.pop()
            nome_tipo = NOMES_TIPO_PAINEL.get(tipo, "Elemento")
            titulo = objetos[0].nome if len(objetos) == 1 else f"{len(objetos)} × {nome_tipo}"
            self.inspector.limpar(titulo, f"{nome_tipo}: dois cliques no elemento abrem os dados para editar."
                                  if tipo in FUNDACOES_EDITAVEIS else
                                  f"{nome_tipo}: as propriedades deste elemento ainda não estão no painel.")
            self.inspector.subtitulo.setText(nome_tipo if len(objetos) == 1 else "")
            return
        if not self._mostrar_mista([]):                # IU.TM1
            self.inspector.limpar(f"{len(objetos)} elementos", "As propriedades destes elementos não estão no painel.")

    def _painel_do_tipo(self, objetos) -> tuple | None:
        """(descrição, adaptadores, título) dos elementos de um tipo só fora da árvore; None sem descrição no painel."""
        from estructo.modelo import Abertura, DesenhoPlanta, Eixo, Laje
        if objetos and all(isinstance(o, Eixo) for o in objetos):        # J.3i: o nome no painel
            e = next((e for e in self.projeto.edificios if any(x is objetos[0] for x in e.eixos)), None)
            return (jel.DESCRICAO_EIXO, [jel.AtributosEixo(o, e) for o in objetos], objetos[0].nome)
        from estructo.modelo.barras_metalicas import BarraMetalica
        if objetos and all(isinstance(o, BarraMetalica) for o in objetos):      # MET.20c
            e = next(e for e in self.projeto.edificios if any(x is objetos[0] for x in e.barras_metalicas))
            adaptadores = [jel.AtributosBarraMetalica(o, e) for o in objetos]
            self._com_os_verificados(adaptadores, objetos)
            return (jel.descricao_barra_metalica(e, adaptadores), adaptadores, objetos[0].nome)
        from estructo.modelo.pecas_soldadas import ChapaMetalica, ParafusosMetalicos
        for tipo, campo, descricao, adaptador in ((ChapaMetalica, "chapas_metalicas", jel.descricao_chapa_metalica, jel.AtributosChapaMetalica),
                                                  (ParafusosMetalicos, "parafusos_metalicos", jel.descricao_parafusos_metalicos,
                                                   jel.AtributosParafusosMetalicos)):      # MET.25
            if objetos and all(isinstance(o, tipo) for o in objetos):
                e = next(e for e in self.projeto.edificios if any(x is objetos[0] for x in getattr(e, campo)))
                adaptadores = [adaptador(o, e) for o in objetos]
                return (descricao(adaptadores), adaptadores, objetos[0].nome)
        if objetos and all(isinstance(o, DesenhoPlanta) and o.tipo == "Hachura" for o in objetos):   # 22/11/2026
            lista = self._hachuras_do_usuario()
            return (jel.descricao_hachura([p.nome for p in lista]),
                    [jel.AtributosDesenho(o, self._pavimento_do_objeto(o), lista) for o in objetos],
                    objetos[0].nome)
        if objetos and all(isinstance(o, DesenhoPlanta) and o.tipo == objetos[0].tipo for o in objetos):   # J.3h
            return (jel.DESCRICOES_DESENHO[objetos[0].tipo],
                    [jel.AtributosDesenho(o, self._pavimento_do_objeto(o)) for o in objetos],
                    objetos[0].nome)
        from estructo.modelo import Escada, FuroViga, ObjetoVolumetria
        from estructo.modelo.muros import Muro
        if objetos and all(isinstance(o, Muro) for o in objetos):                 # P.6c2
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]       # P.6c7d: com os níveis vinculados
            ed = self._edificio_do_pavimento(pares[0][1])
            return (jel.com_pavimentos(jel.DESCRICAO_MURO, ed),
                    [jel.AtributosMuro(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                    objetos[0].nome)
        from estructo.modelo.sondagens import Sondagem
        if objetos and all(isinstance(o, Sondagem) for o in objetos):            # P.17f
            return (jel.DESCRICAO_SONDAGEM,
                    [jel.AtributosSondagem(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                                    ((o, self._pavimento_do_objeto(o)) for o in objetos)], objetos[0].nome)
        from estructo.modelo.piscinas import Parede, Piscina
        for classe, descricao, atributos in ((Parede, jel.DESCRICAO_PAREDE, jel.AtributosParede),        # PS.3b
                                             (Piscina, jel.DESCRICAO_PISCINA, jel.AtributosPiscina)):
            if objetos and all(isinstance(o, classe) for o in objetos):
                if classe is Piscina:
                    descricao = jel.descricao_da_piscina(objetos)       # RS.4
                return (descricao, [atributos(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                                    ((o, self._pavimento_do_objeto(o)) for o in objetos)],
                    objetos[0].nome)
        from estructo.modelo.consolos import Consolo
        if objetos and all(isinstance(o, Consolo) for o in objetos):              # P.12e1c
            adaptadores = [jel.AtributosConsolo(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                           ((o, self._pavimento_do_objeto(o)) for o in objetos)]
            return (jel.descricao_consolo(adaptadores), adaptadores, objetos[0].nome)
        from estructo.modelo.cortinas import CortinaEstacas
        if objetos and all(isinstance(o, CortinaEstacas) for o in objetos):      # P.6h1
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]
            ed = self._edificio_do_pavimento(pares[0][1])
            return (jel.com_pavimentos(jel.DESCRICAO_CORTINA, ed),
                    [jel.AtributosCortina(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                    objetos[0].nome)
        from estructo.modelo.elementos import Sapata, Tubulao, VigaAlavanca
        for classe, descricao, atributos in ((Sapata, jel.DESCRICAO_SAPATA, jel.AtributosSapata),        # P.6i3b
                                             (Tubulao, jel.DESCRICAO_TUBULAO, jel.AtributosTubulao),       # SE.6b1
                                             (VigaAlavanca, jel.DESCRICAO_VIGA_ALAVANCA, jel.AtributosVigaAlavanca)):
            if objetos and all(isinstance(o, classe) for o in objetos):
                return (descricao, [atributos(o, pav, self._edificio_do_pavimento(pav)) for o, pav in
                                    ((o, self._pavimento_do_objeto(o)) for o in objetos)],
                    objetos[0].nome)
        if objetos and all(isinstance(o, Escada) for o in objetos):               # K.9b3
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]       # K.10: níveis e apoios
            ed = self._edificio_do_pavimento(pares[0][1])
            return (jel.com_pavimentos(jel.DESCRICAO_ESCADA, ed),
                    [jel.AtributosEscada(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                    objetos[0].nome)
        if objetos and all(isinstance(o, ObjetoVolumetria) for o in objetos):     # N.2
            return (vol_ui.descricao_para(objetos),
                    [vol_ui.AtributosVolumetria(o, self._pavimento_do_objeto(o)) for o in objetos],
                    objetos[0].nome)
        if objetos and all(isinstance(o, Laje) and jel.e_rampa(o) for o in objetos):      # VI.10e7
            pares = [(o, self._pavimento_do_objeto(o)) for o in objetos]
            return (jel.com_pavimentos(jel.DESCRICAO_RAMPA, self._edificio_do_pavimento(pares[0][1])),
                    [jel.AtributosRampa(o, pav, self._edificio_do_pavimento(pav)) for o, pav in pares],
                    objetos[0].nome)
        laje_com_forma = bool(objetos) and all(isinstance(o, Laje) and o.nervura is not None for o in objetos)
        alveolar = laje_com_forma and all(o.nervura.painel is not None for o in objetos)                 # PRE.8
        for classe, descricao, atributos in ((Laje, jel.descricao_alveolar(objetos) if alveolar
                                              else jel.DESCRICAO_LAJE_NERVURADA if laje_com_forma     # P.11a
                                              else jel.DESCRICAO_LAJE, jel.AtributosLaje),
                                             (Abertura, jel.DESCRICAO_ABERTURA, jel.AtributosAbertura),
                                             (FuroViga, jel.DESCRICAO_FURO_VIGA, jel.AtributosFuroViga)):
            if objetos and all(isinstance(o, classe) for o in objetos):      # J.3: lajes e aberturas no painel
                pavs = [self._pavimento_do_objeto(o) for o in objetos]
                adaptadores = [atributos(o, pav, self._edificio_do_pavimento(pav)) if alveolar else atributos(o, pav)
                               for o, pav in zip(objetos, pavs, strict=True)]
                if alveolar and classe is Laje:
                    for a in adaptadores:
                        a.criterios = tuple(getattr(self.projeto, "criterios", ()) or ())
                if classe is Laje and adaptadores:       # J.9: a laje do tipo também se edita numa ocorrência
                    descricao = self._na_ocorrencia(descricao, adaptadores, adaptadores[0].pavimento)
                return (descricao, adaptadores, objetos[0].nome)
        return None

    def _edificio_do_pavimento(self, pavimento):
        return next((e for e in (self.projeto.edificios if self.projeto else ())
                     if any(p is pavimento for p in e.pavimentos)), None) if pavimento is not None else None

    def _pavimento_do_objeto(self, objeto):
        if self._pavimentos_da_selecao is not None:        # IU.TM1: muitas peças, uma passada só
            return self._pavimentos_da_selecao.get(id(objeto))
        for e in self.projeto.edificios if self.projeto else ():
            for pav in e.pavimentos:
                if any(x is objeto for x in self._objetos_do_pavimento(pav)):
                    return pav
        return None

    @staticmethod
    def _objetos_do_pavimento(pav) -> tuple:
        return (*pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos, *pav.desenhos, *pav.furos_viga, *pav.volumetria, *pav.escadas,
                *pav.blocos, *pav.muros, *pav.sapatas, *pav.tubuloes, *pav.vigas_alavanca, *pav.cortinas, *pav.sondagens,
                *pav.consolos, *pav.paredes, *pav.piscinas)            # P.6i2, P.6h1, P.17f, P.12e1c, PS.3b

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
            self._com_os_verificados(objetos, [p for _, p in pares])
            pav = next((x for x in edificio.pavimentos if x.id == self.pavimento_atual), None)
            if pav is not None and not all(p.lance(pav.id) is not None for _, p in pares):
                pav = None                               # J.9: só se todos passam pela planta de trabalho
            self.inspector.mostrar(self._na_ocorrencia(jel.descricao_pilar(edificio, objetos), objetos, pav), objetos,
                                   pares[0][1].nome)
        else:
            trecho = self._trecho_escolhido_na_planta(pares)
            if trecho is not None:                      # 13/12/2026: face do vão = só o trecho (TQS V26)
                edificio, viga = pares[0]
                obj = jel.AtributosTrechoViga(edificio, viga, trecho)
                self.inspector.mostrar(jel.DESCRICAO_TRECHO_VIGA, [obj], obj.nome)
                return
            objetos = [jel.AtributosViga(v, self._pavimento_da_viga(d))
                       for d, v in ((d, self._elemento(d)[1]) for d in dados) if v is not None]
            self._com_os_verificados(objetos, [o.viga for o in objetos])
            pav = objetos[0].pavimento if objetos and all(o.pavimento is objetos[0].pavimento for o in objetos) \
                else None
            self.inspector.mostrar(self._na_ocorrencia(jel.descricao_viga(pares[0][0], objetos), objetos, pav), objetos,
                                   pares[0][1].nome)

    def _com_os_verificados(self, adaptadores, elementos) -> None:
        """MET.35d: o painel mostra os comprimentos de flambagem que o último processamento global achou."""
        guardado = getattr(self, "resultado_global", None)
        perfis = getattr(getattr(guardado[1], "metalicas", None), "perfis", ()) if guardado else ()
        for a, x in zip(adaptadores, elementos, strict=True):
            a.verificados = tuple(p for p in perfis if p.elemento_id == x.id)

    def _trecho_escolhido_na_planta(self, pares) -> int | None:
        """O vão da viga escolhido pela face na planta (`VistaPlanta.trecho_escolhido`), se a seleção é só ela."""
        from estructo.modelo.trechos_viga import vaos_da_viga
        if len(pares) != 1 or pares[0][1].perfil:         # MET.20b: na de aço o perfil é da viga toda
            return None
        viga = pares[0][1]
        for planta in self._plantas():
            escolhido = getattr(planta, "trecho_escolhido", None)
            if escolhido is not None and escolhido[0] == viga.id \
                    and 0 <= escolhido[1] < len(vaos_da_viga(pares[0][0], viga)):
                return escolhido[1]
        return None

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
        perfil = valores.get("perfil") if isinstance(valores.get("perfil"), str) else ""       # MET.20b
        if self.barra_opcoes.comando == "modelagem.pilar":
            padrao = el.LancePilar("", perfil=perfil)
            return {"b": b or padrao.b, "h": h or padrao.h, "perfil": perfil, "angulo": valores.get("angulo") or 0.0,
                    "insercao": valores.get("insercao") or "Centro", "tem_secao": bool(b and h),
                    "forma": valores.get("forma") or "Retangular", "trabalho": valores.get("trabalho") or "Compressão"}
        padrao = el.Viga(perfil=perfil)
        return {"b": b or padrao.b, "h": h or padrao.h, "perfil": perfil, "dfs": valores.get("dfs") or 0.0, "carga": carga,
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
            de_aco = self._em_edificio_metalico()
            guardados = self.barra_opcoes.lembrados("modelagem.viga", de_aco)
            perfil = guardados.get("perfil") or (PERFIL_PADRAO["modelagem.viga"] if de_aco else "")
            padrao = el.Viga(perfil=perfil)
            b, h = (v if isinstance(v, float) and v > 0 else None for v in (guardados.get("b"), guardados.get("h")))
            op = {"b": b or padrao.b, "h": h or padrao.h, "perfil": perfil, "dfs": guardados.get("dfs") or 0.0, "carga": 0.0,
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
            _por_perfil(viga, op)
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

    def abrir_ajuda_comandos(self, inicial: str | None = None):
        """F1 (D-640, lote 3): a ajuda dos comandos, aberta no botão sob o mouse ou no último comando usado."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication, QToolButton

        from estructo_ui.ajuda_comandos import JanelaAjudaComandos
        if inicial is None:
            sob = QApplication.widgetAt(QCursor.pos())
            while sob is not None and not isinstance(sob, QToolButton):
                sob = sob.parentWidget()
            nome = sob.objectName() if sob is not None else ""
            inicial = nome if nome in {c.id for c in self.registro.todos()} else (self._ultimo_comando or "")
        janela = JanelaAjudaComandos(self.registro, self, extras=self.dicas_extras(), inicial=inicial)
        janela.ver_manual.connect(lambda id_: self.abrir_manual(comando=id_))
        self._janela_ajuda = janela
        janela.open()
        return janela

    def _lembrar_comando(self, id_comando: str) -> None:
        """22/11/2026 20h25: o comando executado pelo registro (inclusive o que abre janela) é o último, para o botão
        direito e o Enter repetirem; navegação, arquivo e liga/desliga da interface ficam fora (`teclas_globais`)."""
        from estructo_ui.teclas_globais import repetivel
        if repetivel(id_comando):
            self._ultimo_comando = id_comando

    def _liberar_janelas_fechadas(self, _id_comando: str = "") -> None:
        """IU.F22 (06/12/2026): libera as janelas de diálogo criadas e já fechadas pelo comando que acabou.

        Um QDialog filho da janela principal continua vivo depois do `exec()` (Critérios deixava ~2 mil widgets a cada
        abertura; 48 comandos somavam 26 mil), o que deixa a troca de tema, a busca e o Qt inteiro mais lentos. Só sai a
        janela que nasceu desde o último comando, está escondida e que nenhum objeto Python guarda (atributo, lista,
        dicionário): a referência do pai e os métodos e closures dela mesma não contam. Janela solta aberta por
        `show()` e escondida depois (seleção na planta) nasceu num comando anterior e fica.

        JA.10 (20/12/2026, frente JA): o `gc.get_referrers` percorre o heap inteiro (OBRA-7: ~1 milhão de objetos fora
        do congelado, 60–75 ms; sem o congelamento, 1,8 milhão e ~190 ms) a cada janela fechada. As referências que uma
        janela livre tem (o pai, as closures e métodos dela mesma) se repetem de uma abertura a outra da mesma classe:
        a 1ª janela livre de cada classe passa pela varredura e deixa a assinatura (classe, contagem de referências,
        nº de objetos filhos); a seguinte com a mesma assinatura sai sem varredura. Qualquer referência a mais (um
        atributo, uma lista) muda a contagem e manda para a varredura. A janela guardada num atributo da principal é
        conferida antes, sem varredura; a guardada num objeto congelado (que a varredura não vê) fica, porque a
        contagem passa das referências achadas.
        JA.20 (20/12/2026, frente JA): a varredura da 1ª janela livre de cada classe (OBRA-7: ~140 ms na nuvem, o
        dobro no notebook) travava a tela na hora de fechar a janela. Agora a janela sem assinatura conhecida fica
        marcada e a varredura roda depois, com o engenheiro parado (`_varrer_janelas_adiadas`); a de assinatura
        conhecida continua saindo na hora."""
        filhas = self.findChildren(QDialog, options=Qt.FindChildOption.FindDirectChildrenOnly)
        # a marca fica no próprio objeto (o id() do Python se repete depois que uma janela é liberada)
        novas = [w for w in filhas if not w.property("iuf22_vista")]
        for w in filhas:
            w.setProperty("iuf22_vista", True)
        w = None        # noqa: F841 (a variável do laço não pode segurar uma janela: mudaria a contagem de referências)
        self._liberar_janelas(filhas, novas, varrer=False)

    # JA.20: espera do engenheiro parado antes da varredura adiada (s) e intervalo entre as conferências (ms)
    CALMA_VARREDURA_S = 0.8
    INTERVALO_VARREDURA_MS = 400

    def _varrer_janelas_adiadas(self, forcar: bool = False) -> None:
        """JA.20: varre as janelas fechadas que esperavam a varredura do `gc.get_referrers`, quando o engenheiro está
        parado há `CALMA_VARREDURA_S` (senão confere de novo depois); `forcar` varre já (testes)."""
        from estructo import prioridade
        parado = prioridade.segundos_sem_entrada()
        if not forcar and parado is not None and parado < self.CALMA_VARREDURA_S:
            self._agendar_varredura()
            return
        filhas = self.findChildren(QDialog, options=Qt.FindChildOption.FindDirectChildrenOnly)
        novas = [w for w in filhas if w.property("iuf22_adiada")]
        for w in novas:
            w.setProperty("iuf22_adiada", False)
        w = None        # noqa: F841 (idem)
        self._liberar_janelas(filhas, novas, varrer=True)

    def _agendar_varredura(self) -> None:
        relogio = getattr(self, "_relogio_varredura", None)
        if relogio is None:
            relogio = self._relogio_varredura = QTimer(self)
            relogio.setSingleShot(True)
            relogio.timeout.connect(self._varrer_janelas_adiadas)
        if not relogio.isActive():
            relogio.start(self.INTERVALO_VARREDURA_MS)

    def _liberar_janelas(self, filhas: list, novas: list, varrer: bool) -> None:
        """Libera as janelas de `novas` (escondidas e que ninguém guarda); sem `varrer`, a que pediria a varredura do
        heap fica marcada para `_varrer_janelas_adiadas`. `filhas` e `novas` guardam as janelas: a varredura as
        desconta (mesmo arranjo de referências nos dois caminhos, para a assinatura valer nos dois)."""
        import gc
        import sys
        import types
        guardadas_na_janela = None
        for w in novas:
            if w.isVisible() or w.testAttribute(Qt.WidgetAttribute.WA_DeleteOnClose):
                continue
            if guardadas_na_janela is None:
                guardadas_na_janela = _ids_guardados(self)
            if id(w) in guardadas_na_janela:
                continue
            assinatura = (sys.getrefcount(w), len(w.findChildren(QObject)))
            if _ASSINATURA_LIVRE.get(type(w)) == assinatura:
                w.deleteLater()
                continue
            if not varrer:
                w.setProperty("iuf22_adiada", True)
                self._agendar_varredura()
                continue
            referencias = gc.get_referrers(w)
            # referência que a varredura não vê (objeto congelado pelo `coleta_lixo`): a contagem passa da soma das
            # que ela achou (fora a principal, que pode estar congelada) mais a do pai (a principal) e as 2 desta
            # função (a variável do laço e o argumento do `getrefcount`)
            vistas = sum(1 for ref in referencias if ref is not self)
            guardada = assinatura[0] > vistas + 1 + _REFS_DA_FUNCAO
            for ref in ([] if guardada else referencias):
                if ref is self or ref is filhas or ref is novas or isinstance(ref, (types.CellType, types.FrameType)):
                    continue
                if isinstance(ref, types.MethodType) and ref.__self__ is w:
                    continue
                guardada = True
                break
            if not guardada:
                # 16/12/2026 (Eng. Rodrigo: «Consistência da planta» dava «Internal C++ object (QListWidget) already
                # deleted»): o `gc.get_referrers` não enxerga a geração permanente, e o `coleta_lixo` congela
                # (`gc.freeze`) a janela principal com o dicionário dos atributos. A janela da consistência, guardada em
                # `self.janela_consistencia` para ser reaberta, parecia solta e era apagada. Os atributos da janela
                # (e as listas, tuplas, conjuntos e dicionários guardados neles) são conferidos acima, à parte.
                _ASSINATURA_LIVRE[type(w)] = assinatura
                w.deleteLater()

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
        if getattr(self, "_tubulao_por_selecao", None) is not None:
            return self.concluir_tubulao()              # SE.6b1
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
        if tipo == "Corrida":
            self._lancar_corrida(pontos)
            return
        if tipo == "Cortina":
            self._lancar_cortina(pontos)
            return
        if tipo == "Parede":
            self._lancar_parede(pontos)
            return
        if tipo == "CortePiscina":
            self._lancar_corte_piscina(pontos)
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
                _por_perfil(pilar, op)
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
                _por_perfil(viga, op)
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

    def iniciar_parede(self) -> bool:
        """PS.3b: parede de concreto da piscina lançada como a viga: cada clique é um vértice da linha média; Enter ou
        botão direito concluem, U desfaz o vértice, Esc sai. Espessura, altura e desnível do topo no painel."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a parede", 4000)
            return False
        planta.iniciar_lancamento("Parede")
        self._ultimo_comando = "piscinas.parede"
        self.statusBar().showMessage("Parede de concreto: clique os pontos da linha média (feche no primeiro ponto "
                                     "para o anel da piscina); Enter conclui, U desfaz o ponto, Esc sai", 6000)
        return True

    def _lancar_parede(self, pontos) -> bool:
        from estructo.modelo import piscinas as ps
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or len(pontos) < 2:
            return False
        parede = ps.Parede(nome=ps.proximo_nome(pav.paredes, "PA"), pontos=[(float(x), float(y)) for x, y in pontos])
        if not self._executar_dominio(criar(e, parede, pav.id)):
            return False
        L = sum(math.dist(a, b) for a, b in zip(parede.pontos, parede.pontos[1:]))
        self.statusBar().showMessage(f"{parede.nome} lançada: {L:.2f} m; ajuste espessura, altura e desnível no "
                                     "painel".replace(".", ",", 1), 6000)
        return True

    def iniciar_corte_piscina(self) -> bool:
        """Cortes da piscina nas posições escolhidas em planta (pedido do Eng. Rodrigo, 28/11/2026 17h17 Cuiabá): dois
        cliques dão a linha do corte (ajustada a paralela a x ou a y); o corte vai para a piscina que a linha cruza, com
        a próxima letra livre, e o detalhe sai com ele no lugar dos A-A e B-B automáticos. Esc sai."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para traçar o corte da piscina", 4000)
            return False
        planta.iniciar_lancamento("CortePiscina")
        self._ultimo_comando = "piscinas.corte"
        self.statusBar().showMessage("Corte da piscina: clique o início e o fim da linha do corte (paralela a x ou a y); "
                                     "Esc sai", 6000)
        return True

    def _lancar_corte_piscina(self, pontos) -> bool:
        from estructo.modelo import piscinas as ps
        from estructo.modelo.comandos import alterar
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None or len(pontos) < 2:
            return False
        try:
            pis, corte = ps.corte_na_planta(pav, pontos[0], pontos[-1])
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False
        if not self._executar_dominio(alterar(e, pis.id, cortes=[*pis.cortes, corte])):
            return False
        self.statusBar().showMessage(f"Corte {corte['nome']}-{corte['nome']} na {pis.nome}; o detalhe sai com ele",
                                     6000)
        return True

    def criar_piscina(self) -> bool:
        """PS.3b: Geotecnia › Piscinas › Criar piscina: a piscina com as paredes, lajes, escadas e enchimentos
        selecionados na planta (`piscinas.piscina_da_selecao`), pelo comando de domínio `criar`."""
        from estructo.modelo import piscinas as ps
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            self.statusBar().showMessage("Abra o modelador na planta e selecione as paredes e lajes da piscina", 5000)
            return False
        try:
            pis = ps.piscina_da_selecao(pav, self._ids_do_modelo())
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False
        if not self._executar_dominio(criar(e, pis, pav.id)):
            return False
        self.statusBar().showMessage(f"{pis.nome} criada: {len(pis.paredes)} parede(s), {len(pis.lajes)} laje(s), "
                                     f"{len(pis.escadas)} escada(s), {len(pis.enchimentos)} enchimento(s)", 6000)
        return True

    def calcular_piscina(self):
        """PS.4: Geotecnia › Piscinas › Calcular piscina: a janela de cálculo da piscina selecionada (pela árvore ou
        por um elemento dela) ou da única do pavimento. Devolve a janela (ou None)."""
        from estructo.modelo import piscinas as ps
        from estructo_ui.janelas.calculo_piscina import JanelaCalculoPiscina
        ids = set(self._ids_do_modelo())
        ids |= {d[-1] for d in (self.modelo_arvore.itemFromIndex(i).data()
                                for i in self.arvore.selectionModel().selectedIndexes())
                if isinstance(d, tuple) and d and d[0] == "piscina"}
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else self._edificio_de_trabalho()
        pavs = [p for p in e.pavimentos if planta is None or p.id == planta.pavimento_ativo] if e else []
        if e and not any(ps.piscina_da_selecao_ou_unica(p, ids) for p in pavs):
            pavs = list(e.pavimentos)                 # a piscina escolhida na árvore pode ser de outro pavimento
        achado = next(((p, x) for p in pavs if (x := ps.piscina_da_selecao_ou_unica(p, ids)) is not None), None)
        if achado is None:
            self.statusBar().showMessage("Selecione a piscina (na árvore) ou uma parede dela para calcular", 5000)
            return None
        pav, pis = achado
        if ps.eh_reservatorio(pis):                  # RS.4: o reservatório lançado abre na calculadora, com o vínculo
            janela = self.abrir_reservatorio_na_calculadora(e, pav, pis)
            if janela is not None:
                return janela
        janela = JanelaCalculoPiscina(self.projeto, e, pav, pis)
        self._janela_calculo_piscina = janela
        janela.show()
        return janela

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
                self.comecar_escada(*d.niveis(), d.tipo(), d.largura())
        dialogo.finished.connect(ao_fechar)
        dialogo.open()
        self._ultimo_comando = "lajes.escada"
        return True

    def iniciar_pilar_inclinado(self) -> bool:
        """Pilar inclinado (Eng. Rodrigo, 27/11/2026; D-576): a janela pede os pavimentos inicial e final e a seção;
        Aplicar segue para os cliques (`comecar_pilar_inclinado`)."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra o modelador na planta para lançar o pilar inclinado", 4000)
            return False
        if len(planta.edificio.pavimentos) < 2:
            self.statusBar().showMessage("Pilar inclinado: o edifício precisa de dois pavimentos ou mais", 5000)
            return False
        from estructo_ui.janelas.lancamento_pilar_inclinado import DialogoPilarInclinado
        dialogo = DialogoPilarInclinado(planta.edificio, planta.pavimento_ativo,
                                        getattr(self, "_secao_inclinado", (0.20, 0.40, "Retangular")), self)
        self._dialogo_pilar_inclinado = dialogo

        def ao_fechar(resultado, d=dialogo):
            if resultado == QDialog.DialogCode.Accepted:
                self.comecar_pilar_inclinado(*d.pavimentos(), d.secao())
        dialogo.finished.connect(ao_fechar)
        dialogo.open()
        self._ultimo_comando = "pilares.inclinado"
        return True

    def comecar_pilar_inclinado(self, inicial_id: str, final_id: str, secao) -> bool:
        """D-576: vai ao pavimento inicial e conduz os cliques (`_passo_pilar_inclinado`), como a escada (K.10h)."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        self._secao_inclinado = tuple(secao)
        self._fluxo_inclinado = {"inicial": inicial_id, "final": final_id, "secao": tuple(secao), "fase": "base",
                                 "p0": None}
        self._ir_para_pavimento(inicial_id)
        planta.iniciar_lancamento("PilarInclinado")
        planta.secao_inclinado = tuple(secao)
        planta.fluxo_escada = self._passo_pilar_inclinado
        self._ultimo_comando = "pilares.inclinado"
        self.statusBar().showMessage("Pilar inclinado: clique o ponto de inserção da base; Esc sai", 8000)
        return True

    def _passo_pilar_inclinado(self, evento: str, ponto) -> None:
        """D-576: 1º clique trava a base (a ponta de cima fica presa ao mouse), botão direito ou Enter sobe para o
        pavimento final, 2º clique lança pelo comando `lancar_pilar_inclinado`."""
        from estructo.modelo import comandos as cmd_mod
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        f = getattr(self, "_fluxo_inclinado", None)
        planta = self._planta_de_trabalho()
        if f is None or planta is None:
            return
        e = planta.edificio
        if evento == "clique" and f["fase"] in ("base", "aguarda_direito"):
            f["p0"], f["fase"] = (float(ponto[0]), float(ponto[1])), "aguarda_direito"
            planta.pontos_viga, planta.base = [f["p0"]], f["p0"]
            self.statusBar().showMessage("Pilar inclinado: base marcada. Botão direito ou Enter: sobe para "
                                         f"{self._nome_do_pavimento(f['final'])}", 8000)
        elif evento == "direito" and f["fase"] == "aguarda_direito":
            self._ir_para_pavimento(f["final"])
            planta.pontos_viga, planta.base = [f["p0"]], f["p0"]     # a base fica presa na planta de chegada
            f["fase"] = "topo"
            self.statusBar().showMessage("Pilar inclinado: clique o ponto de inserção do topo", 8000)
        elif evento == "clique" and f["fase"] == "topo":
            b, h, forma = f["secao"]
            nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Pilar"),
                                  [x.nome for x in e.pilares])
            novo = el.Pilar(nome=nome, forma=forma, insercao="Centro", lances=[el.LancePilar("", b, h)],
                            moldada_no_local=e_misto(e))
            self._fluxo_inclinado = None
            planta.fluxo_escada = None
            planta.pontos_viga, planta.base = [], None
            try:
                dif = cmd_mod.lancar_pilar_inclinado(e, novo, f["inicial"], f["final"], f["p0"], ponto)
            except cmd_mod.ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Pilar inclinado: {recusa}", 6000)
                planta.ativar_selecionar()
                return
            if self._executar_dominio(dif):
                self.statusBar().showMessage(f"{nome} lançado, inclinado de {self._nome_do_pavimento(f['inicial'])} a "
                                             f"{self._nome_do_pavimento(f['final'])}", 6000)
            planta.ativar_selecionar()

    def _ir_para_pavimento(self, pavimento_id: str) -> None:
        combo = self.barra_topo.pavimento
        i = combo.findData(pavimento_id)
        if i >= 0 and combo.currentIndex() != i:
            combo.setCurrentIndex(i)
        planta = self._planta_de_trabalho()
        if planta is not None and planta.pavimento_ativo != pavimento_id:
            planta.definir_pavimento(pavimento_id)

    def comecar_escada(self, nivel_inicio, nivel_fim, tipo: str = "Lisa", largura: float = 1.20) -> bool:
        """K.10h: depois da janela inicial, vai à planta onde a escada nasce e conduz os cliques (`_passo_escada`)."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        self._tipo_escada = tipo
        self._fluxo_escada = {"inicio": nivel_inicio, "fim": nivel_fim, "tipo": tipo, "fase": "inicio",
                              "p0": None, "apoio0": None, "largura": largura}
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
        (o ponto inicial fica preso, como a base da viga), clique no apoio final lança pelo comando `criar`. K.9d4: as que mudam
        de direção pedem ainda um clique na direção em que partem."""
        from estructo.modelo import escadas as esc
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
            if f["tipo"] in el.TIPOS_ESCADA_GIRO:              # K.9d4: falta a direção em que ela parte
                f |= {"fase": "direcao", "p1": p1, "apoio1": ap}
                planta.pontos_viga, planta.base = [f["p0"]], f["p0"]
                self.statusBar().showMessage("Escada: clique um ponto na direção em que ela parte do pé", 8000)
                return
            self._concluir_escada(f, planta, p1, ap)
        elif evento == "clique" and f["fase"] == "direcao":
            self._concluir_escada(f, planta, f["p1"], f["apoio1"], (float(ponto[0]), float(ponto[1])))

    def _concluir_escada(self, f, planta, p1, ap, direcao=None) -> None:
        """O último clique: monta a escada pelos níveis e pelos pontos e lança pelo comando `criar`."""
        from estructo.modelo import escadas as esc
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        if e is not None:
            apoios = [el.ApoioEscada(a[1], a[0], extremo) for a, extremo in ((f["apoio0"], "Início"), (ap, "Fim"))
                      if a is not None]
            try:
                limites = esc.limites_de_conforto(self.projeto, e)              # K.10j: critérios de conforto
                campos = esc.campos_do_lancamento(e, f["inicio"], f["fim"], f["p0"], p1, apoios, limites, f["tipo"],
                                                  direcao, f.get("largura", 1.20))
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
            lancou = self._executar_dominio(criar(e, escada, pav.id))
            if lancou and direcao is not None:
                n, (a, b) = esc.numero_de_espelhos(escada), esc.eg.pontas(escada)["topo"][0]
                longe = math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), p1)
                aviso = f"; a chegada ficou a {longe * 100:.0f} cm do ponto clicado, ajuste no painel" if longe > 0.01 else ""
                self.statusBar().showMessage(f"{nome} lançada: {n} espelhos de {escada.espelho * 100:.1f} cm e pisos "
                                             f"de {escada.piso * 100:.1f} cm".replace(".", ",") + aviso, 8000)
            elif lancou:
                n = esc.numero_de_espelhos(escada)
                atende = esc.degraus_por_conforto(escada.espelho * n, esc.comprimento(escada), limites)[3]
                aviso = "" if atende else "; fora das faixas de conforto, ajuste a linha ou os degraus no painel"
                self.statusBar().showMessage(f"{nome} lançada: {n} espelhos de {escada.espelho * 100:.1f} cm e pisos "
                                             f"de {escada.piso * 100:.1f} cm".replace(".", ",") + aviso, 8000)
            planta.ativar_selecionar()

    def iniciar_rampa(self) -> bool:
        """VI.10e7 (pedido de 24/12/2026): a janela pede os níveis do pé e do topo, o contorno, a espessura e as cargas;
        Aplicar segue para os cliques (`comecar_rampa`)."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a rampa", 4000)
            return False
        from estructo_ui.janelas.lancamento_rampa import DialogoRampa
        dialogo = DialogoRampa(planta.edificio, planta.pavimento_ativo, getattr(self, "_dados_rampa", None), self)
        self._dialogo_rampa = dialogo

        def ao_fechar(resultado, d=dialogo):
            if resultado == QDialog.DialogCode.Accepted:
                self.comecar_rampa(d.dados())
        dialogo.finished.connect(ao_fechar)
        dialogo.open()
        self._ultimo_comando = "lajes.rampa"
        return True

    def comecar_rampa(self, dados) -> bool:
        """VI.10e7: vai à planta do pé e conduz os cliques (`_passo_rampa`)."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        from estructo.modelo import escadas as esc
        self._dados_rampa = dados
        pe = dados.inicio.pavimento if dados.inicio is not None else esc.planta_de_baixo(planta.edificio, dados.fim.pavimento)
        self._fluxo_rampa = {"dados": dados, "planta_pe": pe, "pontos": []}
        self._ir_para_pavimento(pe)
        planta.iniciar_lancamento("Rampa")
        planta.fluxo_escada = self._passo_rampa
        planta.forma_da_rampa = self._forma_da_rampa
        self._ultimo_comando = "lajes.rampa"
        self.statusBar().showMessage("Rampa: clique os dois cantos do pé; Esc sai", 8000)
        return True

    def _forma_da_rampa(self, pontos, cursor) -> list:
        """O contorno até o cursor: o retângulo sobre o pé ou a poligonal em andamento."""
        from estructo.modelo.rampas_lancamento import retangulo
        if len(pontos) == 2 and self._fluxo_rampa["dados"].forma == "Retangular":
            try:
                return retangulo(*pontos, cursor)
            except ValueError:
                return pontos
        return [*pontos, cursor]

    def _passo_rampa(self, evento: str, ponto) -> None:
        """VI.10e7: os dois cliques do pé, na planta dele; depois, na planta do topo, um ponto do topo (retangular) ou os
        outros vértices até Enter ou o botão direito (poligonal). U tira o último clique."""
        f, planta = getattr(self, "_fluxo_rampa", None), self._planta_de_trabalho()
        if f is None or planta is None:
            return
        pontos, retangular, topo = f["pontos"], f["dados"].forma == "Retangular", f["dados"].fim.pavimento
        if evento == "clique":
            q = (float(ponto[0]), float(ponto[1]))
            if pontos and math.dist(pontos[-1], q) <= 1e-6:
                return
            if retangular and len(pontos) == 2:
                self._concluir_rampa(f, planta, self._forma_da_rampa(pontos, q))
                return
            pontos.append(q)
            if len(pontos) == 2:
                self._ir_para_pavimento(topo)
        elif evento == "desfazer" and pontos:
            pontos.pop()
            if len(pontos) == 1:
                self._ir_para_pavimento(f["planta_pe"])
        elif evento == "direito" and len(pontos) >= 4:
            self._concluir_rampa(f, planta, pontos)
            return
        # no retangular o último clique parte do meio do pé: a distância digitada é o comprimento da rampa
        base = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(pontos, pontos[1:])] if retangular and len(pontos) == 2 else pontos
        planta.pontos_viga, planta.base = list(pontos), base[-1] if base else None
        planta._atualizar_marcador()
        falta = ("clique os dois cantos do pé" if not pontos else "clique o outro canto do pé" if len(pontos) == 1 else
                 f"em {self._nome_do_pavimento(topo)}, " + ("clique um ponto na linha do topo" if retangular else
                 "clique os outros vértices" + ("; Enter ou botão direito conclui" if len(pontos) >= 4 else "")))
        self.statusBar().showMessage(f"Rampa: {falta}", 8000)

    def _concluir_rampa(self, f, planta, contorno) -> None:
        """Monta a laje em rampa pelo domínio e lança pelo comando `criar`; recusada, os cliques ficam para corrigir."""
        from estructo.modelo import rampas_lancamento as rl
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e, d = planta.edificio, f["dados"]
        pav = next(p for p in e.pavimentos if p.id == d.fim.pavimento)
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Laje"), [x.nome for x in pav.lajes])
        cargas = [el.CargaAplicada(n, v, "carga da janela Rampa") for n, v in (("Permanente", d.permanente), ("Variável", d.variavel)) if v > 0]
        try:
            pav, laje, ligadas = rl.montar(e, d.inicio, d.fim, contorno, d.espessura, nome, cargas)
        except ValueError as erro:
            self.statusBar().showMessage(f"Rampa: {erro}", 8000)
            return
        if not self._executar_dominio(criar(e, laje, pav.id)):
            return
        self._fluxo_rampa = None
        planta.fluxo_escada = None
        planta.pontos_viga, planta.base = [], None
        pe, topo = ligadas
        onde = [f"{ponta} {f'ligado a {a}' if a else 'apoiado na planta dele' if ap else 'solto: não há viga nem laje perto, no nível dele'}"
                for ponta, a, ap in (("pé", pe, laje.rampa_apoiada[0]), ("topo", topo, laje.rampa_apoiada[1]))]
        comp = rl.comprimento(laje)
        self.statusBar().showMessage(f"{nome} lançada: {(max(laje.rampa) - min(laje.rampa)) / comp * 100:.1f} % em {comp:.2f} m; "
                                     .replace(".", ",") + "; ".join(onde), 8000)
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

    def _mover_no_modelo(self, desfazendo: bool, chave=None) -> bool:
        """Desfazer/Refazer do modelo no pavimento de trabalho, ou no da `chave` (editor aberto noutro). Fora de ordem (outro pavimento fez ações depois), o
        histórico confere antes; se recusar, nada muda e a barra diz por quê."""
        from estructo_ui.desfazer import comandos_de_dominio
        pilha = self.pilha_desfazer if chave is None else self.pilha_da_chave(chave)
        if not (pilha.canUndo() if desfazendo else pilha.canRedo()):
            return False
        comando = pilha.command(pilha.index() - 1 if desfazendo else pilha.index())
        n = comandos_de_dominio(comando)
        if n and self.historico is not None:
            motivo = self.historico.motivo_para_nao_mover(chave or self._chave_desfazer(), n, desfazendo)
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
        if not self._licenca_permite_edicao():         # G15.2: leitura e emissão (D-920)
            return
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
            self.historico.conferir_depois = self.CONFERIR_DEPOIS   # MS.5d: a conferência inteira vem logo depois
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
        from estructo.modelo.edicao_especial import unir_duas_vigas
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        vigas = [i for i in self._selecao_3d if self._tipo_do_id(e, i) == "Viga"]
        try:
            if len(vigas) != 2:
                raise ComandoRecusado("escolha duas vigas que se encontram pela ponta")
            a, b = sorted(vigas)
            dif = unir_duas_vigas(e, a, b)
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

    def _executar_dominio(self, diferenca, chave=None) -> bool:
        """Comando de domínio (H.2) no desfazer: valida e, se recusar, nada muda e a barra avisa. `chave`: a pilha do
        pavimento de um editor que pode estar aberto noutro; sem ela, a do pavimento de trabalho."""
        if not self._licenca_permite_edicao():         # G15.2: leitura e emissão (D-920)
            return False
        from estructo.modelo.contorno_lajes import ajustar_lajes
        from estructo.modelo.grupos_de_perfis import espalhar
        from estructo.modelo.ligacoes_modelo import ajustar_ligacoes
        edificio = next((e for e in self.projeto.edificios if e.id == diferenca.edificio_id), None) \
            if self.projeto is not None else None
        if edificio is not None and (motivo := self.layers.recusa(edificio, diferenca)):      # IU.LM1
            self.statusBar().showMessage(f"Não foi possível: {motivo}", 8000)
            return False
        if edificio is not None:                      # J.3c: lajes que o comando abre ou fecha, na mesma ação
            niveis, avisos, armaduras = diferenca.niveis, diferenca.avisos, diferenca.armaduras
            diferenca = ajustar_ligacoes(edificio, espalhar(edificio, ajustar_lajes(edificio, diferenca)))          # MET.21h: os grupos de perfis; MET.28: as ligações das peças mudadas
            if diferenca.niveis != niveis or diferenca.armaduras is not armaduras:       # AS.2d: quem ajusta monta a diferença de novo
                from dataclasses import replace
                diferenca = replace(diferenca, niveis=niveis, armaduras=armaduras)
            if avisos and avisos != diferenca.avisos[:len(avisos)]:
                from dataclasses import replace
                diferenca = replace(diferenca, avisos=tuple(dict.fromkeys((*avisos, *diferenca.avisos))))
        if self._sem_edicao_nas_formas(diferenca):    # depois do ajuste: o que ele acrescenta também conta
            return False
        if diferenca.sem_mudanca:                     # grip solto no mesmo ponto: nada a fazer nem a desfazer
            return True
        from estructo.desenho import folha as fl
        try:
            # GD.12 (14/12/2026): o comando e o que a tela refaz em seguida (folhas, propriedades, carimbo, conflitos)
            # numa memória só: a caixa de cada documento e a relação do aço contadas uma vez
            with fl.memoria(self.chave_memoria_folhas()):
                pilha = self.pilha_desfazer if chave is None else self.pilha_da_chave(chave)
                pilha.push(ComandoDominio(self.historico, diferenca, self._propagar_diferenca,
                                          chave or self._chave_desfazer()))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        self.layers.avisar_criados(edificio, diferenca)
        self._avisar_do_comando(diferenca)
        return True

    def _avisar_do_comando(self, diferenca) -> None:
        """AS.6j: o que o comando mudou além do pedido, como o grampo do piso que perdeu o lugar. Depois do texto de quem o deu, que tomaria a barra."""
        if diferenca.avisos:
            QTimer.singleShot(0, self, lambda: self.ligacoes.avisar(" ".join(diferenca.avisos)))

    def executar_dominio_ia(self, diferenca, chave, origem: str) -> None:
        """M.2b (ADR-0008, 4): a diferença pedida pela IA entra como qualquer ação do usuário, pelo `ComandoDominio`
        na pilha do pavimento dela (Ctrl+Z desfaz). Recusa sobe como `ComandoRecusado` e nada muda."""
        from estructo.modelo.contorno_lajes import ajustar_lajes
        from estructo.modelo.grupos_de_perfis import espalhar
        from estructo.modelo.ligacoes_modelo import ajustar_ligacoes
        if self.projeto is None or self.historico is None:
            raise ComandoRecusado("nenhum projeto aberto")
        if self.modo_leitura:                          # G15.2: leitura e emissão (D-920)
            raise ComandoRecusado("licença em modo de leitura e emissão; ative em Arquivo › Licença")
        edificio = next((e for e in self.projeto.edificios if e.id == diferenca.edificio_id), None)
        if edificio is not None:
            if motivo := self.layers.recusa(edificio, diferenca):      # IU.LM1
                raise ComandoRecusado(motivo)
            avisos = diferenca.avisos
            diferenca = ajustar_ligacoes(edificio, espalhar(edificio, ajustar_lajes(edificio, diferenca)))
            if avisos and avisos != diferenca.avisos[:len(avisos)]:
                from dataclasses import replace
                diferenca = replace(diferenca, avisos=tuple(dict.fromkeys((*avisos, *diferenca.avisos))))
        if self.plotagem_ligada and not so_anotacao_dif(diferenca):
            raise ComandoRecusado("Fôrmas (Ctrl+P) não edita a modelagem")
        chave = chave if chave is not None else self._chave_desfazer()
        self.pilha_da_chave(chave).push(ComandoDominio(self.historico, diferenca, self._propagar_diferenca, chave,
                                                       origem=origem))
        self.statusBar().showMessage(diferenca.descricao, 4000)
        self.realcar_ia([e.id for e in (*diferenca.criados, *diferenca.alterados)])
        self._avisar_do_comando(diferenca)

    def realcar_ia(self, ids) -> None:
        """M.2b2 (ADR-0008, 6): o que a IA criou ou mudou fica selecionado na planta, no 3D e na árvore, e é nele que o Delete, o
        Mover e as propriedades agem (antes agiam na seleção anterior, que a tela já não mostrava)."""
        ids = frozenset(ids)
        if ids:
            self._selecionar_do_3d(ids)

    def mostrar_previa_ia(self, previa) -> None:
        """M.2b2: prévia fantasma da proposta selecionada no painel (planta e 3D); None tira."""
        for planta in self._plantas():
            planta.definir_previa_ia(previa)
        for vista in self._vistas_3d():
            if shiboken6.isValid(vista):
                vista.definir_previa(list(previa.prismas) if previa is not None else [])

    def _na_vista_de_trabalho(self, janela, comando, *args):
        """MT.1: o comando dado na vista de trabalho aparece primeiro nela; a planta e o 3D do modelador, que estão atrás, logo depois do quadro."""
        self._vista_do_comando = janela
        try:
            return comando(*args)
        finally:
            self._vista_do_comando = None

    def _modelador_em_dia(self) -> None:
        """As diferenças que a planta e as vistas 3D do modelador ainda não receberam, na ordem dos comandos."""
        while self._modelador_atrasado:
            diferenca = self._modelador_atrasado.pop(0)
            if shiboken6.isValid(self.vista_principal):
                self.vista_principal.aplicar_diferenca(diferenca)
            for janela in self.janelas_3d:
                if shiboken6.isValid(janela):
                    janela.vista.aplicar(diferenca)
            self._editores_em_dia(diferenca)

    def _editores_em_dia(self, diferenca) -> None:
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.aplicar_diferenca(diferenca)

    def _propagar_diferenca(self, diferenca) -> None:
        """I.3: a diferença do domínio (executar, desfazer, refazer) vai para todas as vistas 3D abertas."""
        # J.7: a consistência deste comando, para os marcadores e a validação (11/12/2026: a que a validação do comando
        # já fez, se o modelo não mudou depois)
        self.pecas_exatas.diferenca(diferenca)       # MET.22f: antes das vistas, que voltam ao modelo o que mudou
        self.layers.modelo_mudou()                   # IU.LM1: o tipo, o perfil ou a função pode ter mudado o layer
        self.ligacoes.modelo_mudou()                 # MET.29
        historico = getattr(self, "historico", None)
        self._memo_consistencia = historico.memo_consistencia() if historico is not None else {}
        if diferenca.niveis:                         # AS.2d: os pavimentos mudaram junto: tudo se monta de novo, como em Dados do edifício
            self._modelador_em_dia()
            self._referencial_nas_plantas()
            self._recarregar_3d(None)
            self._editores_em_dia(diferenca)
        else:
            for janela in self.vistas_de_trabalho:
                janela.aplicar(diferenca)
        if (posicao := self._janela_da_posicao()) is not None:         # MET.32
            posicao.recarregar()
        if (curva := getattr(self, "janela_curva", None)) is not None:         # AS.4c
            curva.recarregar()
        em_uso = self._vista_do_comando
        if not diferenca.niveis:
            self._modelador_atrasado.append(diferenca)
        if em_uso is not None and self.SELECAO_DEPOIS_DO_QUADRO and em_uso.isVisible():
            em_uso.depois_do_comando(self._modelador_em_dia)
            QTimer.singleShot(200, self._modelador_em_dia)       # sem quadro (janela coberta): mesmo assim
        else:
            self._modelador_em_dia()
        mudados = {e.tipo for e in (*diferenca.criados, *diferenca.apagados, *diferenca.alterados)}
        if "GrupoOrganizador" in mudados:            # MET.22g
            self._grupos_nas_vistas(next((e for e in self.projeto.edificios if e.id == diferenca.edificio_id), None))
        self.vistas_desenho.modelo_mudou(so_elas=mudados <= {"VistaDesenho"})
        if any(e.tipo in ("VistaFolha", "DocumentoDesenho")
               for e in (*diferenca.criados, *diferenca.apagados, *diferenca.alterados)):
            from estructo.desenho import folha as fl
            with fl.memoria(self.chave_memoria_folhas()):   # GD.12: no desfazer e refazer também (fora do comando)
                self.redesenhar_folhas()      # P.7c: desfazer e refazer das vistas e dos documentos
            self.atualizar_pasta()            # P.7i: os detalhes da pasta e as miniaturas
            self.pedir_preparo_das_folhas()   # EM.9: os desenhos novos das folhas em segundo plano
        if self._conferencia_adiada():
            return
        self._modelador_em_dia()
        self._atualizar_marcadores(self._memo_consistencia)

    # MS.5d (12/12/2026, Eng. Rodrigo: conferência «como o TQS, em segundo plano»; a Central «não precisa ser
    # instantânea»): o comando confere só os elementos dele e aparece na hora; a validação do projeto inteiro, a lista
    # de ocorrências e os marcadores vêm logo depois, quando a tela fica parada
    ESPERA_CONFERENCIA_MS = 250
    # os testes antigos da janela desligam (tests/conftest.py põe ESTRUCTO_CONFERIR_NO_COMANDO=1): recusa no comando
    CONFERIR_DEPOIS = os.environ.get("ESTRUCTO_CONFERIR_NO_COMANDO") != "1"

    def _conferencia_adiada(self) -> bool:
        """True se a validação do estado atual ficou para depois (o histórico confere depois e ainda não validou):
        marca o temporizador, que recomeça a cada comando."""
        historico = getattr(self, "historico", None)
        if (historico is None or not getattr(historico, "conferir_depois", False) or historico.projeto is not self.projeto
                or getattr(self, "_conferindo", False) or historico.problemas(self.memo_documentos()) is not None):
            return False
        temporizador = getattr(self, "_temporizador_conferencia", None)
        if temporizador is None:
            temporizador = self._temporizador_conferencia = QTimer(self)
            temporizador.setSingleShot(True)
            temporizador.setInterval(self.ESPERA_CONFERENCIA_MS)
            temporizador.timeout.connect(self._conferir_agora)
        temporizador.start()
        return True

    # M5 (12/12/2026, Eng. Rodrigo: comandos do modelador sempre abaixo de 100 ms): a conferência adiada vai em fatias
    # de até FATIA_CONFERENCIA_MS, com a tela atendendo os eventos entre elas (era um bloco de 60 a 90 ms no OBRA-7,
    # logo depois de cada comando). O resultado é o mesmo (`Historico.validar_em_passos`)
    FATIA_CONFERENCIA_MS = 8

    def _conferir_agora(self) -> None:
        """A validação adiada (`_conferencia_adiada`): com o botão do mouse apertado (arrasto em curso), espera mais.
        M5: começa a conferência em fatias (`_continuar_conferencia`); se já há uma em curso para o mesmo modelo, ela
        segue."""
        from PySide6.QtWidgets import QApplication
        if not shiboken6.isValid(self) or self.projeto is None:
            return
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            self._temporizador_conferencia.start()
            return
        historico = getattr(self, "historico", None)
        if historico is None or historico.projeto is not self.projeto:
            self._conferencia_em_curso = None
            self._conferir_de_uma_vez()
            return
        em_curso = getattr(self, "_conferencia_em_curso", None)
        if em_curso is not None and em_curso[0] is historico and not historico.mudou_desde(em_curso[1]):
            return                                        # a mesma conferência já está nas fatias
        passos = self._passos_da_conferencia(historico)
        self._conferencia_em_curso = (historico, historico.marca_do_modelo(), passos, {})
        self._continuar_conferencia()

    def _passos_da_conferencia(self, historico):
        """Os passos da validação do histórico e, depois, os dos documentos montados (um gerador: `close` larga os
        dois)."""
        passos = historico.validar_em_passos()
        try:
            yield from passos
        finally:
            passos.close()
        yield from self._documentos_em_passos()

    def _documentos_em_passos(self):
        """GD.12 (14/12/2026): a conferência de cada documento montado depois da última (abrir uma folha monta os
        desenhos dela: 229 na de perspectivas da OBRA-3), um por passo nas fatias; a lista de ocorrências do fim
        acha todos prontos (`memo_documentos`) em vez de conferir ~0,2 s de uma vez na linha da tela."""
        from estructo.modelo import _mensagens_do_documento
        from estructo.modelo.documentos_sob_demanda import itens_crus, montado
        projeto = self.projeto
        for e in (projeto.edificios if projeto is not None else ()):
            for d in list(itens_crus(e.documentos)):
                if montado(d):
                    memo = self.memo_documentos()
                    g = memo.get(id(d))
                    if g is None or g[0] is not d:
                        _mensagens_do_documento(d, memo)
                        yield

    def _conferir_de_uma_vez(self) -> None:
        """Sem histórico do projeto aberto: a validação de antes, num bloco só."""
        self._conferindo = True
        try:
            self._memo_consistencia = {}
            self.atualizar_estado_do_projeto()
            self._atualizar_marcadores({})
        finally:
            self._conferindo = False

    def _continuar_conferencia(self) -> None:
        """M5: uma fatia da conferência em curso; a seguinte vem pelo laço de eventos (singleShot 0). Se o modelo mudou
        desde o começo, larga a conferência e marca outra (a do estado novo); no fim, a lista de ocorrências e os
        marcadores, cada um na sua vez."""
        from estructo.modelo import consistencia_planta as cp
        em_curso = getattr(self, "_conferencia_em_curso", None)
        if em_curso is None or not shiboken6.isValid(self):
            return
        historico, marca, passos, memo = em_curso
        if self.projeto is None or historico is not getattr(self, "historico", None) or historico.mudou_desde(marca):
            self._conferencia_em_curso = None
            passos.close()
            if self.projeto is not None:
                self._conferencia_adiada()
            return
        fim = time.perf_counter() + self.FATIA_CONFERENCIA_MS / 1000
        terminou = False
        self._conferindo = True
        try:
            with cp.memorizado(memo):
                while True:                               # ao menos um passo por fatia
                    try:
                        next(passos)
                    except StopIteration:
                        terminou = True
                        break
                    if time.perf_counter() >= fim:
                        break
        except BaseException:
            self._conferencia_em_curso = None
            raise
        finally:
            self._conferindo = False
        QTimer.singleShot(0, self._terminar_conferencia if terminou else self._continuar_conferencia)

    def _terminar_conferencia(self) -> None:
        """M5: depois da última fatia, a lista de ocorrências (com a validação guardada, sem conferir o retrato de novo:
        M6) e, na vez seguinte, os marcadores."""
        em_curso = getattr(self, "_conferencia_em_curso", None)
        if em_curso is None or not shiboken6.isValid(self):
            return
        historico, marca, _passos, memo = em_curso
        if self.projeto is None or historico is not getattr(self, "historico", None) or historico.mudou_desde(marca):
            self._conferencia_em_curso = None
            if self.projeto is not None:
                self._conferencia_adiada()
            return
        temporizador = getattr(self, "_temporizador_conferencia", None)
        if temporizador is not None:        # pedido durante as fatias: esta conferência já atende (se não, ele volta)
            temporizador.stop()
        self._conferindo = True
        try:
            self._memo_consistencia = memo
            self.atualizar_estado_do_projeto()
        finally:
            self._conferindo = False
        self._conferencia_em_curso = (historico, marca, None, memo)
        QTimer.singleShot(0, self._marcadores_da_conferencia)

    def _marcadores_da_conferencia(self) -> None:
        em_curso = getattr(self, "_conferencia_em_curso", None)
        if em_curso is None or not shiboken6.isValid(self):
            return
        historico, marca, passos, memo = em_curso
        self._conferencia_em_curso = None
        if passos is None and historico is getattr(self, "historico", None) and not historico.mudou_desde(marca):
            self._atualizar_marcadores(memo)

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
        from estructo.geometria import solidos_pecas
        solidos_pecas.criterios_do_projeto = tuple(self.projeto.criterios) if self.projeto is not None else ()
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
        """P.7l1: a planta do pavimento de trabalho em DXF, como sai nas fôrmas (Ctrl+P), nas layers do modelo do
        escritório (20/12/2026, `layers_escritorio`: nomes, cores, tipos de linha e espessura «Padrão»)."""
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
            _, rel = ex.exportar_planta_formas(planta, caminho, config, tabela, layers_escritorio=True)
        except (OSError, pd.PlantaDxfInvalida) as erro:
            QMessageBox.critical(self, "Não foi possível exportar", f"{caminho}\n\n{erro}")
            return False
        origem = "layers do padrão do escritório"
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
        if self._so_configuracao_sem_3d(_indice):
            return
        self._modelador_atrasado.clear()               # a cena inteira vem do modelo de agora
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
        self._fechar_ferramentas_de_outro_tipo()             # D-4610
        for janela in list(self.vistas_de_trabalho):
            if self.projeto is None or not any(e is janela.edificio for e in self.projeto.edificios):
                janela.close()
            else:
                janela.recarregar()
        self._fechar_janelas_de_outro_projeto()
        self.ligacoes.projeto_mudou()                        # MET.29
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.recarregar_3d()
        self._atualizar_marcadores()
        if self.mapa_ligado:
            self.atualizar_mapa()                            # R.12

    def _so_configuracao_sem_3d(self, indice) -> bool:
        """11/12/2026 (modelador sem travar): os comandos de configuração que andaram desde a última vez (executar,
        desfazer ou refazer) não mudam nada do que a planta e o 3D mostram (`muda_vistas = False`, como a seção que o
        lançamento põe no catálogo): nada a remontar. Remontar o 3D da OBRA-7 levava 13 s no primeiro pilar lançado."""
        pilha = getattr(self, "pilha_configuracoes", None)
        anterior = getattr(self, "_indice_configuracoes", None)
        if pilha is None or not isinstance(indice, int):
            return False
        self._indice_configuracoes = indice
        if anterior is None or anterior == indice or max(anterior, indice) > pilha.count():
            return False
        comandos = [pilha.command(k) for k in range(min(anterior, indice), max(anterior, indice))]
        return all(c is not None and getattr(c, "muda_vistas", True) is False for c in comandos)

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
        if ident in sel:                             # R.15: a calculadora do elemento com os resultados dele
            self.acao_verificacao(menu, ident, len(sel) == 1)
            self.acao_armaduras(menu, ident, len(sel) == 1)       # R.16: o editor de armaduras dele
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
        menu.addMenu(self.layers.menu(menu))         # IU.LM1
        if self.conjuntos.tem_aco():                 # MET.26
            menu.addMenu(self.conjuntos.menu(menu))
        menu.addMenu(self.grupos.menu(menu))         # MET.22g
        self.vistas_desenho.no_menu(menu)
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
        titulos = [d for _p, d in self._titulos_da_selecao()[1]] if e is not None else []
        if len(titulos) == 1:                        # G.18 (05/12/2026): título replicado em todas as plantas
            menu.addSeparator()
            d = titulos[0]
            if d.grupo_titulo:
                menu.addAction("Apagar em todos os pavimentos",
                               self.apagar_titulo_em_todos).setObjectName("apagarTituloEmTodos")
                menu.addAction("Vincular ao grupo" if d.desvinculado else "Desvincular deste pavimento",
                               self.desvincular_titulo).setObjectName("desvincularTitulo")
            else:
                menu.addAction("Pôr em todos os pavimentos", self.replicar_titulo).setObjectName("replicarTitulo")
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
        if self.registro_falhas is not None and getattr(self, "_projeto_no_marcador", None) != self.caminho_projeto:
            self._projeto_no_marcador = self.caminho_projeto     # marcador da sessão: o arquivo aberto (28/11/2026)
            self._atualizar_marcador_da_sessao()
        self.layers.avisar_estado()                  # IU.LM1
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
        ligadas = fn.ligadas(self.projeto.funcionalidades) if self.projeto else None
        if ligadas != self.ribbon.ligadas:
            self.ribbon.aplicar_funcionalidades(ligadas)
        self._atualizar_seletor_pavimento()
        self._atualizar_no_edificios()
        self._atualizar_no_materiais()
        self._atualizar_no_criterios()
        if self.projeto is None:
            from estructo_ui import recentes as rec
            self.lista_ocorrencias.clear()
            self.pagina_recentes.mostrar(rec.ler(self.configuracoes))
            self.inicio.setCurrentWidget(self.pagina_recentes)
            self._estado("info", "Nenhum projeto aberto")
            return
        self.inicio.setCurrentWidget(self.vista_principal)
        from estructo.modelo import consistencia_planta as cp
        # J.7: logo depois de um comando, a consistência dele já foi feita para os marcadores (vale só uma vez)
        memo, self._memo_consistencia = getattr(self, "_memo_consistencia", {}), {}
        # IU.F33 (11/12/2026): a validação do último comando, guardada no histórico, se ainda vale (o projeto não
        # mudou por fora); senão valida como antes. OBRA-7: uma validação inteira a menos depois de cada comando
        problemas = (self.historico.problemas(self.memo_documentos())
                     if getattr(self, "historico", None) is not None and self.historico.projeto is self.projeto
                     else None)
        if problemas is None and self._conferencia_adiada():      # MS.5d: a lista de ocorrências vem logo depois
            self._memo_consistencia = memo
            return
        if problemas is None:
            with cp.memorizado(memo):
                if getattr(self, "historico", None) is not None and self.historico.projeto is self.projeto:
                    self.historico.validar_agora()        # guardada: o próximo comando não valida de novo
                    problemas = self.historico.problemas(self.memo_documentos())
                if problemas is None:
                    problemas = validar(self.projeto, memo_documentos=self.memo_documentos())
        entradas = []
        for p in problemas:
            partes = p.chave.split(":") if p.chave.startswith("C-0") else []
            entradas.append(("erro" if p.severidade == ERRO else "aviso", sem_codigos(p.mensagem),
                             f"{p.caminho}\nImpede o processamento" if p.severidade == ERRO else p.caminho,
                             # J.6: dois cliques vão ao pavimento e selecionam os elementos
                             (partes[1], tuple(partes[2:])) if len(partes) >= 3 else None))
        from estructo.auditoria import auditar
        for p in auditar(self.projeto):     # auditoria do projeto: avisos para verificação
            entradas.append(("aviso", sem_codigos(p.mensagem), p.caminho, None))
        self._trocar_ocorrencias(entradas)       # MS.5d: só quando a lista nova está pronta (sem piscar)
        erros = sum(p.severidade == ERRO for p in problemas)
        if erros:
            self._estado("aviso", f"Projeto incompleto • {erros} pendência(s) em Ocorrências")
        else:
            self._estado("ok", "Dados do projeto completos")

    # IU.F157 (20/12/2026, cortar os tempos do modelador): a lista de ocorrências trocada só onde mudou. Antes, a cada
    # comando, a lista inteira saía e voltava item a item, e cada item posto recontava a lista toda para o «!» da barra
    # de estado (quadrático: na obra do Eng. Rodrigo no notebook, o maior pedaço do «depois» de cada comando)
    _ocorrencias_em_lote = False
    _entradas_ocorrencias: list | None = None

    def _trocar_ocorrencias(self, entradas: list) -> None:
        """A lista com estas entradas (ícone, texto, dica, dado dos dois cliques), na ordem: as do começo e do fim
        iguais às de antes ficam; o meio é trocado; o «!» é refeito uma vez no fim. Se alguém mexeu na lista por fora
        (a contagem não bate com a anotada), ela é refeita inteira."""
        lista = self.lista_ocorrencias
        antes = self._entradas_ocorrencias
        limpou = False
        if antes is None or lista.count() != len(antes):
            antes = []
            if lista.count():
                self._ocorrencias_em_lote = True
                try:
                    lista.clear()
                finally:
                    self._ocorrencias_em_lote = False
                limpou = True
        if antes == entradas:
            self._entradas_ocorrencias = entradas
            if limpou:
                self._atualizar_botao_ocorrencias()
            return
        n_antes, n = len(antes), len(entradas)
        ini = 0
        while ini < min(n_antes, n) and antes[ini] == entradas[ini]:
            ini += 1
        fim = 0
        while fim < min(n_antes, n) - ini and antes[n_antes - 1 - fim] == entradas[n - 1 - fim]:
            fim += 1
        self._ocorrencias_em_lote = True
        try:
            if n_antes - fim > ini:
                lista.model().removeRows(ini, n_antes - fim - ini)
            for k, (nome_icone, texto, dica, dado) in enumerate(entradas[ini:n - fim]):
                item = QListWidgetItem(icone(nome_icone), texto)
                item.setToolTip(dica)
                if dado is not None:
                    item.setData(Qt.ItemDataRole.UserRole, dado)
                lista.insertItem(ini + k, item)
        finally:
            self._ocorrencias_em_lote = False
        self._entradas_ocorrencias = entradas
        self._atualizar_botao_ocorrencias()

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
        anterior = getattr(self, "_ultima_chave_arvore", None)
        self._ultima_chave_arvore = chave
        if chave is not None and anterior is not None and self._so_vigas_mudaram(anterior, chave, no):
            return        # IU.F154: só as listas de vigas mudaram (apagar, criar, renomear viga): troca só essas pastas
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
                if chave == "pre_moldados" and not e_pre_moldado(e) or chave == "metalicas" and not e_metalico(e):       # PRE.4, MET.22
                    continue
                item = QStandardItem(icone(nome_icone), nome)
                item.setData(("pasta_edificio", e.id, chave))
                if chave == "piscinas":           # PS.3b: as piscinas de cada pavimento
                    for pav in sorted(e.pavimentos, key=lambda p: -p.cota):
                        for pis in getattr(pav, "piscinas", []):
                            filho = QStandardItem(icone("piscina"), f"{pis.nome} ({pav.nome})")
                            filho.setData(("piscina", e.id, pav.id, pis.id))
                            item.appendRow(filho)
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
                            if folha.desatualizada:             # SF.1: ⚠ na árvore
                                self._rotulos[f"desatualizada:{folha.id}"] = "1"
                            else:
                                self._rotulos.pop(f"desatualizada:{folha.id}", None)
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

    # posição da lista de vigas na chave de cada pavimento (`_chave_arvore`)
    _VIGAS_NA_CHAVE = 4

    def _so_vigas_mudaram(self, anterior, chave, no) -> bool:
        """IU.F154 (20/12/2026): se de uma chave da árvore para a outra só mudaram listas de vigas de pavimentos, refaz
        só a pasta «Vigas» desses pavimentos (com a seleção que estava nela) e devolve True; senão False, e a árvore é
        remontada inteira. Apagar uma viga remontava a árvore toda (~8 ms no LAZER da OBRA-7, nuvem), e a remontagem
        ainda fechava os pavimentos abertos."""
        k = self._VIGAS_NA_CHAVE
        if len(anterior) != len(chave) or anterior[0] != chave[0] \
                or no.rowCount() != sum(1 for e in self.projeto.edificios if not self._e_variante(e)):
            return False
        mudaram = []
        for e_ant, e_nov in zip(anterior[1:], chave[1:]):
            if e_ant[:5] != e_nov[:5] or e_ant[6:] != e_nov[6:] or len(e_ant[5]) != len(e_nov[5]):
                return False
            for p_ant, p_nov in zip(e_ant[5], e_nov[5]):
                if p_ant[:k] != p_nov[:k] or p_ant[k + 1:] != p_nov[k + 1:]:
                    return False
                if p_ant[k] != p_nov[k]:
                    mudaram.append((e_nov[0], p_nov[0]))
        grupos = self._grupos_de_vigas(no, set(mudaram))
        if len(grupos) != len(mudaram):
            return False
        edificios = {e.id: e for e in self.projeto.edificios}
        modelo_sel = self.arvore.selectionModel()
        for (e_id, pav_id), item_g in grupos.items():
            pav = next(p for p in edificios[e_id].pavimentos if p.id == pav_id)
            selecionados = [item_g.child(i).data() for i in range(item_g.rowCount())
                            if modelo_sel.isSelected(item_g.child(i).index())]
            item_g.removeRows(0, item_g.rowCount())
            for viga in pav.vigas:
                filho = QStandardItem(icone("viga"), viga.nome or "(sem nome)")
                filho.setData(("viga", e_id, pav_id, viga.id))
                item_g.appendRow(filho)
            if selecionados:
                self._selecionar_por_dados(item_g, selecionados)
        return True

    @staticmethod
    def _grupos_de_vigas(no, pedidos: set) -> dict:
        """{(edifício, pavimento): pasta «Vigas»} dos pedidos; desce só por edifícios, variantes e pavimentos."""
        achados, pilha = {}, [no.child(i) for i in range(no.rowCount())]
        while pilha and len(achados) < len(pedidos):
            item = pilha.pop()
            dado = item.data()
            if not isinstance(dado, tuple):
                continue
            if dado[0] == "grupo":
                if dado[3] == "vigas" and (dado[1], dado[2]) in pedidos:
                    achados[(dado[1], dado[2])] = item
            elif dado[0] in ("edificio", "variantes", "pavimentos", "pavimento"):
                pilha.extend(item.child(i) for i in range(item.rowCount()))
        return achados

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
                                 tuple((x.id, x.nome) for x in getattr(pav, "piscinas", [])),   # PS.3b
                                 tuple((d.id, d.nome, _rotulo_ref(d)) for d in pav.desenhos        # P.17g
                                       if _e_ref(d)),
                                 tuple((f.id, f.titulo, f.formato, f.status, f.rotulo_revisao,
                                        bool(f.desatualizada))                                  # SF.1
                                       for f in da_planta(e.folhas, pav.id))) for pav in e.pavimentos),
                          tuple((a.aberta, bool(a.disciplina)) for a in e.anotacoes),
                          tuple(f.status for f in e.folhas),
                          e_pre_moldado(e), e_metalico(e)))       # no fim: `_so_vigas_mudaram` lê os pavimentos pela posição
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
        menu = self.menu_exportar_da_pasta(dado)
        if menu is not None:                       # PL.4: a pasta Pilares do pavimento exporta os relatórios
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

    def menu_exportar_da_pasta(self, dado):
        """PL.4 (Eng. Rodrigo, 15/12/2026): o menu do botão direito da pasta Pilares do pavimento, com a exportação
        dos relatórios e listagens em PDF ou TXT; None nas outras pastas."""
        from PySide6.QtWidgets import QMenu

        from estructo_ui.navegador import paginas_exportaveis
        if not paginas_exportaveis(dado):
            return None
        menu = QMenu(self.arvore)
        for rotulo, formato in (("Exportar relatórios em PDF…", "pdf"), ("Exportar relatórios em TXT…", "txt")):
            acao = menu.addAction(icone("exportar"), rotulo)
            acao.triggered.connect(lambda *_, f=formato, d=dado: self.exportar_pasta_pilares(d, f))
        return menu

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
            if janela.edificio_alterado():   # só a obra mudou: nada de passo de desfazer vazio no modelo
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

    def abrir_calculadora_protendida(self, elemento: str) -> None:
        """W.10 (D-289): calculadora de viga ou de laje protendida isolada (seção, cabo e esforços na seção), sem projeto
        aberto também; janela não modal, uma por elemento. A viga (W.10b, 05/12/2026) segue o V-PRO: com uma viga
        marcada como protendida escolhida na planta, puxa a viga do modelo; senão, a entrada avulsa biapoiada."""
        if elemento == "viga":
            self.abrir_calculadora_vpro()
            return
        from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
        janelas = self.__dict__.setdefault("_calculadoras_protendidas", {})
        janela = janelas.get(elemento)
        if janela is None:
            janela = janelas[elemento] = vigiar_verificacao(JanelaCalculadoraProtendida(self, elemento))
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def _viga_protendida_escolhida(self, viga_id: str | None = None):
        """(viga do modelo para a calculadora, contexto da passiva) da viga protendida escolhida na planta, já
        processada no global (processa as vigas se preciso); None sem viga protendida escolhida. `viga_id` (R.15): a
        viga pedida, em qualquer pavimento, no lugar da seleção."""
        from estructo.modelo import elementos as el
        e = self._edificio_de_trabalho()
        pav = next((p for p in e.pavimentos if (any(v.id == viga_id for v in p.vigas) if viga_id else
                                                p.id == self.pavimento_atual)), None) if e is not None else None
        if pav is None:
            return None
        if viga_id:
            ids = [viga_id]
        else:
            planta = self._planta_de_trabalho()
            ids = list(planta.selecao if planta is not None else ()) + [t[3] for t in self._selecionados("viga")]
        viga = next((v for v in pav.vigas if v.id in ids and el.viga_protendida(v)), None)
        if viga is None:
            return None
        # JA.19 (20/12/2026): o processamento das vigas e o V-PRO só com uma viga protendida escolhida (a 1ª abertura
        # da viga avulsa importava o processamento inteiro das vigas, ~0,16 s na nuvem, sem usar)
        from estructo.protensao import vpro
        from estructo.vigas import processamento as pv
        proc = self.processamentos_vigas.get(pav.id)
        if proc is None:
            self.dimensionar_vigas(mostrar=False)
            proc = self.processamentos_vigas.get(pav.id)
        vp = proc.vigas.get(viga.id) if proc is not None else None
        if vp is None or getattr(vp, "protensao", None) is None:
            self.statusBar().showMessage(f"{viga.nome}: sem o processamento da protensão "
                                         f"({getattr(vp, 'erro', None) or 'processe o pavimento'})", 8000)
            return None
        par = pv.parametros_da_viga(self.projeto, e, pav, viga)
        self._avisar_processamento_antigo("processamentos_vigas", pav.id, "das vigas")
        return vpro.viga_do_modelo(vp.entrada, vp.protensao), {"entrada": vp.entrada, "esforco": vp.esforco,
                                                                "par": par}

    def abrir_calculadora_vpro(self, viga_id: str | None = None):
        """W.10b: calculadora de viga protendida com o funcionamento do V-PRO (pedido do Eng. Rodrigo, 05/12/2026):
        a viga marcada como protendida escolhida na planta (geometria, cargas e esforços do processamento global) ou,
        sem ela, a viga avulsa biapoiada. `viga_id` (R.15, «Abrir verificação»): só a viga pedida; sem o processamento
        dela, None com o motivo na barra de estado."""
        from estructo_ui.janelas.calculadora_vpro import DialogoVigaAvulsa, JanelaCalculadoraVPro
        try:
            do_modelo = self._viga_protendida_escolhida(viga_id)
        except (AttributeError, KeyError, ValueError) as erro:   # sem planta ou seleção: segue para a avulsa
            self.statusBar().showMessage(str(erro), 5000)
            do_modelo = None
        if do_modelo is not None:
            viga, passiva = do_modelo
        elif viga_id:
            return None
        else:
            d = DialogoVigaAvulsa(self)
            if not d.exec():
                return None
            viga, passiva = d.viga(), None
        janela = vigiar_verificacao(JanelaCalculadoraVPro(viga, self, passiva))
        self.__dict__.setdefault("_calculadoras_vpro", []).append(janela)
        janela.show()
        janela.raise_()
        return janela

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
        try:
            if janela.exec():
                self._configurar(SubstituirCriterios(self.projeto, janela.criterios(), janela.norma.currentText()))
        finally:
            # RR.11: a janela fechada não fica viva como filha da principal (cada abertura deixava os ~900 campos
            # dela; a 5ª abertura levava 1,1 s, a 1ª 0,6)
            janela.deleteLater()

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

    def _em_edificio_metalico(self) -> bool:
        """A viga e o pilar novos saem em perfil de aço; no misto (D-4611) saem em concreto."""
        return self.projeto is not None and e_metalico(e := self._edificio_de_trabalho()) and not e_misto(e)

    def _aplicar_tipo_de_estrutura(self) -> None:
        """MET.20a e D-4610: a ribbon fica só com o que serve ao tipo de estrutura do edifício do pavimento de trabalho."""
        edificio = next((e for e in self.projeto.edificios if any(p.id == self.pavimento_atual for p in e.pavimentos)),
                        None) if self.projeto is not None else None
        from estructo_ui.ferramentas_metalicas import fora_do_edificio
        metalico = edificio is not None and e_metalico(edificio)
        ids = fora_do_edificio(edificio, (c.id for c in self.registro.todos()))
        if ids == self.registro.fora_do_tipo:
            return
        self.registro.fora_do_tipo = ids
        self.ribbon.definir_fora_do_tipo(ids)
        for numero, acao in self.acoes_etapa.items():
            acao.setVisible(not metalico or self.ribbon.etapa_a_vista(numero))
        if not self.acoes_etapa[self.etapa_atual].isVisible():
            self.trocar_etapa(2)

    def _fechar_ferramentas_de_outro_tipo(self) -> None:
        """D-4610: o que já estava aberto ou começado quando o edifício deixou de ser metálico ou pré-moldado. As vistas de outro edifício,
        ainda metálico, continuam."""
        from estructo_ui.comandos_modelador import COMANDO_DO_PONTO
        from estructo_ui.ferramentas_metalicas import JANELAS_DA_METALICA, SO_NO_PRE_MOLDADO
        for janela in (*self.vistas_de_trabalho, *(d for d in self.findChildren(QDialog) if d.objectName() in JANELAS_DA_METALICA)):
            if shiboken6.isValid(janela) and not e_metalico(janela.edificio):
                janela.close()
        self.ligacoes.tipo_mudou()
        for planta in self._plantas():
            if planta.edificio is None or e_pre_moldado(planta.edificio) or COMANDO_DO_PONTO.get(planta.comando) not in SO_NO_PRE_MOLDADO:
                continue
            planta.ativar_selecionar()

    def _avisar_fora_do_tipo(self, id_comando: str) -> None:
        from estructo_ui.ferramentas_metalicas import motivo
        self.statusBar().showMessage(f"{self.registro.obter(id_comando).rotulo}: {motivo(id_comando)}. "
                                     "O tipo de estrutura se troca em Dados do edifício.", 6000)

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
        self.janela_sobre = JanelaSobre(self, novidades=novidades, desde=desde, abrir_manual=self.abrir_manual)
        self.janela_sobre.open()

    def abrir_manual(self, capitulo: str = "", *, comando: str = "", pdf: bool = False):
        """MA.1 (02/01/2027): o manual, no capítulo pedido, na linha do comando ou já exportando em PDF. A janela é uma
        só e fica aberta ao lado do programa."""
        from estructo_ui.janelas.manual import JanelaManual, estilo_da_tela
        janela = getattr(self, "janela_manual", None)
        if janela is not None and (not janela.isVisible() or janela.estilo != estilo_da_tela()):
            janela.close()                          # refeita: o tema e os atalhos podem ter mudado
            janela.deleteLater()
            janela = None
        if janela is None:
            janela = self.janela_manual = JanelaManual(self.registro, self, extras=self.dicas_extras())
        janela.show()
        janela.raise_()
        janela.activateWindow()
        if comando:
            janela.abrir_comando(comando)
        elif capitulo:
            janela.abrir(capitulo)
        if pdf:
            janela.exportar_pdf()
        return janela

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
            for v in self._vistas_3d():
                v.mostrar_atalhos_da_exibicao(self._teclas_da_exibicao())
            for x in self.janelas_3d:
                if shiboken6.isValid(x) and hasattr(x, "definir_atalhos_da_exibicao"):    # o analítico não tem
                    x.definir_atalhos_da_exibicao(self._teclas_da_exibicao())
            self.atualizar_dicas_ribbon()
            antes = self.preferencias
            self.preferencias = janela.preferencias()
            if self.preferencias.tamanho_texto != antes.tamanho_texto:
                self.aplicar_tamanho_texto(self.preferencias.tamanho_texto)
            self.ribbon.definir_ocultar_em_construcao(self.preferencias.ocultar_em_construcao)
            self.caminho_detalhes_tipicos()
            perfis_e_materiais.carregar(self)
            self.vista_principal.definir_fundo_escuro(self.preferencias.vista_escura)
            if self.preferencias.vista_escura != antes.vista_escura:
                self._fundo_das_janelas_3d(self.preferencias.vista_escura)
            pref.gravar(self.configuracoes, self.preferencias)
            self._aplicar_opcoes_ia(antes, self.preferencias)
            self._configurar_recuperacao()
            self.statusBar().showMessage("Configurações gravadas", 4000)

    def editar_tabela_cargas(self) -> None:
        """Biblioteca de cargas do escritório (D.2C), gravada por usuário como as camadas."""
        perfil = self.projeto.perfil_unidades if self.projeto else self.preferencias.perfil_unidades
        from estructo_ui import catalogos_tqs
        janela = JanelaTabelaCargas(pref.ler_biblioteca_cargas(self.configuracoes), perfil, self,
                                    pasta=self.preferencias.pasta_bibliotecas, catalogo=catalogos_tqs.cargas(self))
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

    def salvar_automatico(self, segundo_plano: bool = False) -> Path | None:
        """J.23 (pedido de 11/11/2026 22h32): grava o projeto alterado no próprio arquivo, guardando antes o arquivo
        anterior como versão numerada (Obra.0001.estr…). Projeto sem arquivo fica com a cópia de recuperação; com um
        comando em curso (lançando, movendo), espera o próximo intervalo. Devolve a versão guardada, se houve.

        IU.F43 (11/12/2026): com `segundo_plano` (o temporizador), nada disso para a tela (OBRA-7: 0,85 s a cada
        intervalo): o texto do projeto sai noutra linha e só vale se nenhum comando mudou o modelo enquanto isso; a
        versão anterior e o arquivo novo são gravados noutra linha (`_SalvamentoAutomatico`). Devolve None (o
        resultado vai à barra de estado quando termina)."""
        from estructo_ui import versoes as ver
        if (self.projeto is None or self.caminho_projeto is None or not self.ha_alteracoes()
                or not self.preferencias.salvamento_automatico or self.barra_opcoes.comando
                or any(p.comando is not None for p in self._plantas()) or self.calculo_em_curso()
                or getattr(self, "_salvamento_automatico", None) is not None):
            return None
        if segundo_plano:
            from PySide6.QtWidgets import QApplication
            if QApplication.mouseButtons() != Qt.MouseButton.NoButton:    # um arrasto no meio: logo depois
                QTimer.singleShot(2000, self, lambda: self.salvar_automatico(segundo_plano=True))
                return None
            self._salvamento_automatico = _SalvamentoAutomatico(
                self.projeto, self.caminho_projeto, self.memo_textos_documentos("estr"), self._marca_do_modelo(),
                self.preferencias.versoes_salvamento)
            self._acompanhar_salvamento_automatico()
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

    INTERVALO_SALVAMENTO_MS = 30        # IU.F43: de quanto em quanto a tela olha o salvamento automático em curso
    NOVA_TENTATIVA_SALVAMENTO_MS = 10_000   # IU.F43: o modelo mudou durante o texto: tenta de novo daqui a pouco

    def _marca_do_modelo(self) -> tuple:
        """IU.F43: muda a cada comando de domínio (revisão do projeto), desfazer/refazer (pilhas), configuração e
        alteração fora das pilhas: igual antes e depois = o modelo não mudou (toda alteração passa pelos comandos)."""
        return (id(self.projeto), getattr(self.projeto, "revisao", None), id(self.historico),
                tuple((id(p), p.index(), p.count()) for p in self._pilhas_do_modelo()),
                self.pilha_configuracoes.index(), self.pilha_configuracoes.count(), self._alteracoes_fora_das_pilhas)

    def _acompanhar_salvamento_automatico(self) -> None:
        """IU.F43: a linha da interface olha o salvamento em curso: texto pronto e modelo igual → grava (noutra linha);
        gravado → marca salvo como o Ctrl+S; modelo mudou ou falhou → tenta de novo depois, sem gravar nada."""
        s = getattr(self, "_salvamento_automatico", None)
        if s is None:
            return
        if s.linha.is_alive():
            QTimer.singleShot(self.INTERVALO_SALVAMENTO_MS, self, self._acompanhar_salvamento_automatico)
            return
        self._concluir_fase_salvamento(s)
        if getattr(self, "_salvamento_automatico", None) is s:
            QTimer.singleShot(self.INTERVALO_SALVAMENTO_MS, self, self._acompanhar_salvamento_automatico)

    def _concluir_fase_salvamento(self, s) -> None:
        """IU.F43: uma fase do salvamento automático terminou (a linha dela já acabou)."""
        s.linha.join()
        mudou = self._marca_do_modelo() != s.marca or self.calculo_em_curso()
        if s.fase == "texto":
            if s.erro is not None or mudou:
                self._salvamento_automatico = None
                if s.erro is not None:
                    self.statusBar().showMessage(f"Salvamento automático falhou: {s.caminho} ({s.erro})", 10000)
                elif self.preferencias.salvamento_automatico:
                    QTimer.singleShot(self.NOVA_TENTATIVA_SALVAMENTO_MS, self,
                                      lambda: self.salvar_automatico(segundo_plano=True))
                return
            s.memo_textos.update(s.memo_lido)     # textos lidos num retrato válido: servem ao próximo salvar
            s.gravar_no_disco()
            return
        self._salvamento_automatico = None
        if s.erro is not None:
            self.statusBar().showMessage(f"Salvamento automático falhou: {s.caminho} ({s.erro})", 10000)
            return
        if mudou or s.caminho != self.caminho_projeto:
            # gravou o retrato do início: o que mudou depois fica para o próximo salvamento (nada marcado como salvo)
            return
        self._depois_de_salvar(s.caminho, silencioso=True)
        self.statusBar().showMessage(f"Salvo automaticamente: {self.caminho_projeto}"
                                     + (f" (anterior em {Path(s.versao).name})" if s.versao else ""), 5000)

    def esperar_salvamento_automatico(self) -> None:
        """IU.F43: Ctrl+S, abrir outro projeto ou fechar a janela: o salvamento automático em curso termina antes."""
        while (s := getattr(self, "_salvamento_automatico", None)) is not None:
            s.linha.join()
            self._concluir_fase_salvamento(s)

    def calculo_em_curso(self) -> bool:
        """Estabilidade (28/11/2026): uma janela modal aberta (processamento global, «Calculando», qualquer diálogo)
        = o modelo pode estar sendo lido por um cálculo noutra linha ou a meio de uma edição. Os temporizadores de
        salvamento e de recuperação disparam por baixo das janelas modais; nesse caso esperam o próximo intervalo."""
        from PySide6.QtWidgets import QApplication

        from estructo_ui.janelas import em_segundo_plano
        andamento = getattr(self, "janela_andamento", None)
        return (em_segundo_plano.em_curso > 0 or QApplication.activeModalWidget() is not None
                or (andamento is not None and shiboken6.isValid(andamento) and andamento.isVisible()))

    def caminho_recuperacao(self) -> Path:
        nome = (self.projeto.obra.nome if self.projeto else "") or "sem-nome"
        seguro = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in nome).strip() or "sem-nome"
        return Path(self.preferencias.pasta_recuperacao_efetiva()) / f"{seguro}.recuperacao{arquivo_provisorio.EXTENSAO}"

    def salvar_recuperacao(self, forcar: bool = False, segundo_plano: bool = False) -> Path | None:
        """Cópia do projeto com alterações não salvas; não mexe no arquivo do usuário.

        IU.F35 (11/12/2026, OBRA-7 ~10 s na linha da interface a cada 5 min): os documentos de desenho vão do texto
        guardado (`memo_textos_documentos`), «incompleto» vem da validação do último comando (`Historico.problemas`)
        e, com `segundo_plano` (o temporizador), o arquivo é gravado noutra linha e a cópia espera o botão do mouse
        ser solto (não para um arrasto no meio). O arquivo é o mesmo, byte a byte.

        Item 8 do 3º ranking (13/12/2026, OBRA-7 0,84 s, P95 2,1 s na linha da interface): com `segundo_plano` também
        o texto sai noutra linha (`_CopiaRecuperacao`, a regra do salvamento automático, IU.F43): vale só se nenhum
        comando mudou o modelo enquanto isso; senão a cópia tenta de novo daqui a pouco. Devolve o caminho da cópia
        (gravada quando o texto fica pronto; `_esperar_gravacao_recuperacao` espera)."""
        if not self.ha_alteracoes() or not self.preferencias.recuperacao or (self.calculo_em_curso() and not forcar):
            return None
        if segundo_plano:
            from PySide6.QtWidgets import QApplication
            if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
                QTimer.singleShot(2000, self, lambda: self.salvar_recuperacao(segundo_plano=True))
                return None
        destino = self.caminho_recuperacao()
        self._esperar_gravacao_recuperacao()
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            incompleto = self.incompleto_conhecido()
            if segundo_plano:
                if incompleto is None:                  # a validação fica nesta linha (o memorando é da tela)
                    incompleto = self.projeto.incompleto(self.memo_documentos())
                self._copia_recuperacao = _CopiaRecuperacao(self.projeto, destino, self.memo_textos_documentos(),
                                                            incompleto, self._marca_do_modelo())
                QTimer.singleShot(self.INTERVALO_SALVAMENTO_MS, self, self._acompanhar_copia_recuperacao)
                return destino
            partes = arquivo_provisorio.para_partes(self.projeto, self.memo_documentos(), self.memo_textos_documentos(),
                                                    incompleto)
            arquivo_provisorio.gravar_texto(partes, destino)
        except (OSError, ValueError) as erro:
            self.statusBar().showMessage(f"Recuperação automática falhou: {erro}", 8000)
            return None
        self._copia_gravada(destino)
        return destino

    def _copia_gravada(self, destino: Path) -> None:
        self.gravar_origem_da_copia(destino)       # 28/11/2026: de que arquivo veio (abrir a cópia volta a ele)
        self.statusBar().showMessage(f"Cópia de recuperação: {destino}", 4000)

    def _acompanhar_copia_recuperacao(self) -> None:
        """Item 8: a linha da interface olha o texto da cópia em curso; pronto → confere o modelo e grava."""
        c = getattr(self, "_copia_recuperacao", None)
        if c is None:
            return
        if c.linha.is_alive():
            QTimer.singleShot(self.INTERVALO_SALVAMENTO_MS, self, self._acompanhar_copia_recuperacao)
            return
        self._concluir_copia_recuperacao(c)

    def _concluir_copia_recuperacao(self, c) -> None:
        """Item 8: texto pronto (a linha dele já acabou ou acaba agora). Modelo igual ao do começo → o texto vale: os
        textos lidos entram no guardado da tela e o arquivo é gravado noutra linha. Modelo mudou → nada é gravado e a
        cópia tenta de novo daqui a pouco; erro → barra de estado."""
        c.linha.join()
        if getattr(self, "_copia_recuperacao", None) is c:
            self._copia_recuperacao = None
        if c.erro is not None:
            self.statusBar().showMessage(f"Recuperação automática falhou: {c.erro}", 8000)
            return
        if self._marca_do_modelo() != c.marca or self.calculo_em_curso() or self.projeto is not c.projeto:
            QTimer.singleShot(self.NOVA_TENTATIVA_SALVAMENTO_MS, self,
                              lambda: self.salvar_recuperacao(segundo_plano=True))
            return
        c.memo_textos.update(c.memo_lido)
        import threading
        self._gravacao_recuperacao = threading.Thread(
            target=self._gravar_recuperacao, args=(c.partes, c.destino), name="copia-de-recuperacao")
        self._gravacao_recuperacao.start()
        self._copia_gravada(c.destino)

    def _gravar_recuperacao(self, partes: list[str], destino: Path) -> None:
        """IU.F35: fora da linha da interface (só disco; o texto já está pronto). A falha aparece na próxima cópia."""
        from estructo.prioridade import baixa_prioridade, ceder
        baixa_prioridade()                    # item 8: a tela passa à frente entre uma escrita e outra
        try:
            arquivo_provisorio.gravar_texto(partes, destino, ceder=ceder)
        except OSError as erro:
            self._erro_gravacao_recuperacao = erro

    def _esperar_gravacao_recuperacao(self) -> None:
        """IU.F35: a gravação da cópia em segundo plano termina antes de outra cópia ou de apagá-la (salvar). Item 8:
        o texto em curso também (conferido e gravado, ou largado se o modelo mudou)."""
        copia = getattr(self, "_copia_recuperacao", None)
        if copia is not None:
            self._concluir_copia_recuperacao(copia)
        gravacao = getattr(self, "_gravacao_recuperacao", None)
        if gravacao is not None:
            gravacao.join()
            self._gravacao_recuperacao = None
        erro = getattr(self, "_erro_gravacao_recuperacao", None)
        if erro is not None:
            self._erro_gravacao_recuperacao = None
            self.statusBar().showMessage(f"Recuperação automática falhou: {erro}", 8000)

    def memo_textos_documentos(self, formato: str = "recuperacao") -> dict:
        """IU.F35 (11/12/2026): o JSON de cada documento de desenho para a cópia de recuperação. IU.F37: `formato`
        "estr" guarda o texto compacto do arquivo `.estr` (Ctrl+S), noutro dicionário. Cada texto vale enquanto o
        documento for o mesmo objeto com a mesma revisão (todo comando que o cria ou altera lhe dá revisão nova): um
        comando num detalhe refaz só o texto dele. O dicionário é novo a cada projeto ou histórico."""
        chave = (id(self.projeto), id(self.historico))
        if getattr(self, "_chave_memo_textos", None) != chave:
            self._chave_memo_textos, self._memos_textos = chave, {}
        return self._memos_textos.setdefault(formato, {})

    INTERVALO_TEXTOS_PRONTOS_MS = 1000      # IU.F37: tudo pronto, confere de vez em quando
    INTERVALO_TEXTOS_PREPARANDO_MS = 30     # IU.F37: preparando, 15 ms de trabalho a cada 30 ms com a tela parada

    def _preparar_textos_do_salvar(self) -> None:
        """IU.F37: um pouco do texto do Ctrl+S (`arquivo.aquecer_textos`), só com a interface parada (nenhum botão do
        mouse apertado, nenhum cálculo ou gravação noutra linha, nenhuma janela modal). O resultado é o mesmo texto
        que o salvar faria; só adianta o trabalho."""
        if (self.projeto is None or self.calculo_em_curso()
                or getattr(self, "_salvamento_automatico", None) is not None):     # IU.F43: a outra linha lê o projeto
            return
        from PySide6.QtWidgets import QApplication
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return
        pronto = arquivo_projeto.aquecer_textos(self.projeto, self.memo_textos_documentos("estr"))
        intervalo = self.INTERVALO_TEXTOS_PRONTOS_MS if pronto else self.INTERVALO_TEXTOS_PREPARANDO_MS
        if self.temporizador_textos.interval() != intervalo:
            self.temporizador_textos.setInterval(intervalo)

    def incompleto_conhecido(self) -> bool | None:
        """IU.F35/IU.F37: «incompleto» pela validação do último comando (`Historico.problemas`), sem validar o projeto
        de novo; None quando o histórico não é deste projeto (quem chama valida)."""
        if getattr(self, "historico", None) is None or self.historico.projeto is not self.projeto:
            return None
        problemas = self.historico.problemas(self.memo_documentos())
        return None if problemas is None else any(p.severidade == ERRO for p in problemas)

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
        self._esperar_gravacao_recuperacao()
        try:
            copia = self.caminho_recuperacao()
            copia.unlink(missing_ok=True)
            Path(str(copia) + ".origem.json").unlink(missing_ok=True)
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
        from estructo_ui import catalogos_tqs
        janela = JanelaCargasElemento(elemento, tipo, self.projeto.perfil_unidades,
                                      pref.ler_biblioteca_cargas(self.configuracoes), self,
                                      casos=casos_do_edificio(e), catalogo=catalogos_tqs.cargas(self))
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

    def abrir_vista_de_trabalho(self):
        """MET.20c: planos em qualquer posição do edifício para lançar pilares, vigas e barras de aço."""
        from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        def daqui(comando):
            return lambda *a: self._na_vista_de_trabalho(janela, comando, *a)
        janela = JanelaVistaTrabalho(self.projeto, e, daqui(self._executar_dominio), layers_de=self.layers.do, conjunto=self.conjuntos.marcado)
        janela.mudar_layers = lambda acao, ids=None, ed=e: self.layers.aplicar(acao, ids, ed)          # MET.26
        janela.desfazer, janela.refazer = daqui(self.desfazer_modelo), daqui(self.refazer_modelo)
        janela.recusa = lambda: self.statusBar().currentMessage()
        janela.ligacoes_do_projeto = self.ligacoes                             # MET.29
        janela.abrir_laje_mista = self.abrir_laje_mista                        # AS.9f
        janela.marca_do_modelo = self._marca_do_modelo                         # AS.2
        janela.elementoClicado.connect(lambda _i, _s, j=janela: self._selecionar_do_3d(j.selecao))
        janela.conjuntoEscolhido.connect(self._selecionar_do_3d)               # MET.26
        janela.categorias.usar_padroes(self.padroes_ligacao)                   # MET.38c
        janela.menuPedido.connect(lambda ident, onde, j=janela: self.menu_da_vista_de_trabalho(j, ident).popup(onde))      # MET.30
        janela.fechada.connect(lambda j: self.vistas_de_trabalho.remove(j) if j in self.vistas_de_trabalho else None)
        janela.ligar_propriedades(self.inspector)                              # MET.27
        janela.propriedades.aplicado.connect(lambda alteracoes, j=janela: self._aplicar_da_vista_de_trabalho(j, alteracoes))
        janela.propriedades.acaoCampo.connect(lambda c, a, j=janela: self._acao_campo(c, a, j.propriedades))
        janela.propriedades.cartao.abrirRelatorio.connect(self.mostrar_relatorios)
        janela.propriedades.lotes.definido.connect(self.definir_lote_das_pecas)                     # AS.8b
        self.marcas.ligar(janela.propriedades.marca)                                                # AS.2n
        janela.acao_rotulos.setChecked(self.configuracoes.value("vista_trabalho/rotulos", True, type=bool))
        janela.rotulosMudaram.connect(lambda ligado: self.configuracoes.setValue("vista_trabalho/rotulos", ligado))
        janela.acao_unifilar.setChecked(self.configuracoes.value("vista_trabalho/unifilar", False, type=bool))                      # IU.EX3
        janela.unifilarMudou.connect(lambda ligado: self.configuracoes.setValue("vista_trabalho/unifilar", ligado))
        self.vistas_de_trabalho.append(janela)
        janela.show()
        return janela

    def _aplicar_da_vista_de_trabalho(self, janela, alteracoes: dict) -> None:
        """As propriedades mudadas na vista de trabalho; a recusa aparece também nela (AS.7e)."""
        self.statusBar().clearMessage()
        self._aplicar_propriedades(alteracoes)
        if (motivo := self.statusBar().currentMessage()).startswith("Não"):
            janela.avisar(motivo)

    def menu_da_vista_de_trabalho(self, janela, ident: str) -> QMenu:
        """MET.30: o botão direito numa peça da vista de trabalho ou do 3D dela: o desenho da peça e o conjunto."""
        if ident not in janela.selecao:
            janela.definir_selecao(frozenset({ident}))
            janela.elementoClicado.emit(ident, False)
        menu = QMenu(janela)
        menu.setObjectName("menuVistaTrabalho")
        self.acao_armaduras(menu, ident, len(janela.selecao) == 1)
        if len(janela.selecao) == 1 and janela.pode_enrijecer(ident):              # MET.36b
            menu.addAction(icone("ligacao_enrijecedores"), "Enrijecedor aqui", lambda: janela.enrijecer_aqui(ident))
        janela.menu_da_ligacao(menu, ident)
        if self.conjuntos.tem_aco():
            menu.addMenu(self.conjuntos.menu(menu))
        return menu

    def soldar_pecas(self):
        """MET.25: as peças de aço selecionadas, soldadas num conjunto, numa peça composta ou na obra."""
        from estructo.modelo import pecas_soldadas as ps
        from estructo_ui.janelas.pecas_soldadas import JanelaSoldar
        e = self._edificio_de_trabalho()
        ids = [i for i in ps.pecas(e) if i in self._selecao_3d] if e is not None else []
        if len(ids) < 2:
            self.statusBar().showMessage("Selecione duas ou mais peças de aço (pilares, vigas, barras ou chapas) e repita o comando", 8000)
            return None
        janela = JanelaSoldar(e, ids, self._executar_dominio, self)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        janela.open()
        return janela

    def separar_pecas(self) -> bool:
        """MET.25: desfaz as soldas das peças selecionadas."""
        from estructo.modelo import pecas_soldadas as ps
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        try:
            return self._executar_dominio(ps.separar(e, self._selecao_3d))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não separado: {recusa}", 6000)
            return False

    def abrir_pecas_e_conjuntos(self, marcas: bool = False, edificio=None):
        """MET.25: o que sai da fábrica, com marcas e pesos. `marcas` (AS.2): na aba de numerar. `edificio`: outro que não o de trabalho."""
        from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
        e = edificio or self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        janela = JanelaPecasEConjuntos(self.projeto, e, self._executar_dominio, self, self._selecao_3d, marcas, JanelaPecasEConjuntos.LISTA_DEPOIS_DO_QUADRO)
        janela.acompanhar(self._marca_do_modelo)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        janela.pecasEscolhidas.connect(self._selecionar_do_3d)
        janela.show()
        return janela

    def abrir_listas_do_aco(self):
        """AS.8: busca, peso, lote, fase e planilha das peças de aço."""
        from estructo_ui.janelas import listas_aco
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        janela = listas_aco.abrir(self.projeto, e, self._executar_dominio, self, self._selecao_3d, self._marca_do_modelo)
        janela.pecasEscolhidas.connect(self._selecionar_do_3d)

        def no_3d(ponto, ids) -> None:
            if (vista := self.abrir_nos_e_barras()) is not None:
                vista.mostrar_centro_de_gravidade(ponto, ids)
        janela.centroPedido.connect(no_3d)
        janela.coresPedidas.connect(lambda c, ed=e: self.colorir_por(c, ed))   # AS.8b
        return janela

    def _edificio_das_pecas(self, ids):
        return lotes_tela.edificio_das((self._edificio_de_trabalho(), *(self.projeto.edificios if self.projeto is not None else ())), ids)

    def definir_lote_das_pecas(self, campo: str, nome: str, ids) -> None:
        """AS.8b: o lote ou a fase digitado no painel Propriedades."""
        e = self._edificio_das_pecas(ids)
        if e is not None and (texto := lotes_tela.definir(self.projeto, e, self._executar_dominio, campo, nome, ids)):
            self.statusBar().showMessage(texto, 6000)
        lotes_tela.preencher(self.inspector.lotes, self._edificio_das_pecas(self._selecao_3d), self._selecao_3d)                             # recusado, o campo volta ao que é
        self.inspector.trocou.emit()

    def abrir_exportar_cnc(self, marcas=()):
        """MET.31: as peças metálicas nos arquivos das máquinas CNC."""
        from estructo_ui.janelas import exportar_cnc
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        return exportar_cnc.abrir(self.projeto, e, self, marcas)

    def abrir_nos_e_barras(self):
        """MET.20g: a estrutura inteira em 3D, para lançar por nós e barras; aproveita a janela que já está aberta."""
        janela = self.vistas_de_trabalho[-1] if self.vistas_de_trabalho else self.abrir_vista_de_trabalho()
        if janela is not None:
            janela.abrir_3d()
            janela.raise_()
            janela.activateWindow()
        return janela

    def abrir_cargas_na_estrutura(self, ferramenta: str):
        """MET.35: a estrutura 3D com a ferramenta de carga na mão; vazia, a tabela das cargas."""
        janela = self.abrir_nos_e_barras()
        if janela is not None:
            janela.usar(ferramenta) if ferramenta else janela.abrir_tabela_de_cargas()
        return janela

    def conferir_modelo_de_aco(self):
        """AS.1: choques, peças repetidas ou soltas e parafusos que não se montam, com cada caso no 3D da vista de trabalho."""
        janela = self.abrir_nos_e_barras()
        return janela.abrir_conferencia() if janela is not None else None

    def abrir_ligacoes_por_categoria(self):
        """MET.38: a estrutura em 3D com a biblioteca de ligações ao lado."""
        janela = self.abrir_nos_e_barras()
        if janela is not None:
            janela.abrir_categorias()
        return janela

    def abrir_macro_metalica(self, tipo: str):
        """MET.20d: a vista de trabalho com a macro na mão; aproveita a que já está aberta. Sem nenhuma, a tesoura começa no 3D (MET.44)."""
        nova = not self.vistas_de_trabalho
        janela = self.abrir_vista_de_trabalho() if nova else self.vistas_de_trabalho[-1]
        if janela is not None:
            from estructo_ui.vista_trabalho.estrutura3d import MACROS
            if nova and tipo in MACROS:
                janela.abrir_3d()
            escolhida = next((c for c in janela.edificio.conjuntos_metalicos if c.tipo == tipo and c.id in getattr(self, "_fora_da_arvore", ())), None)
            if escolhida is not None:                      # AS.9a: a telha escolhida no 3D abre com os valores dela
                janela.abrir_macro(escolhida.id)
            else:
                janela.usar(tipo)
            janela.raise_()
            janela.activateWindow()
        return janela

    def abrir_lista_de_chapas(self):
        """AS.9a: telhas e painéis do edifício, com as quantidades."""
        from estructo_ui.janelas.lista_chapas import ListaChapas
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        ListaChapas(e, self).exec()

    def abrir_laje_mista(self, pai=None):
        """AS.9f: verificação das lajes de steel deck e o catálogo do fabricante, que entra no desfazer."""
        from estructo_ui.desfazer import AlterarValor
        from estructo_ui.janelas.laje_mista import JanelaLajeMista
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return

        def escrever(valor, e=e):
            e.catalogo_steel_deck = dict(valor)
            if self.projeto is not None:
                self.projeto.registrar_alteracao()

        def gravar(novo: dict) -> None:
            self.pilha_desfazer.push(AlterarValor("Catálogo de steel deck", f"catalogo_steel_deck:{e.id}", lambda: dict(e.catalogo_steel_deck), escrever, novo))
        guardado = getattr(self, "resultado_global", None)
        metalicas = getattr(guardado[1], "metalicas", None) if guardado and guardado[0] == e.id else None               # AS.9g
        JanelaLajeMista(self.projeto, e, gravar, pai or self, metalicas=metalicas).exec()

    def abrir_visualizador_esforcos(self, modelo: str | None = None, resultado: str = "My",
                                    finalidade: str | None = None):
        """Visualizador de esforços e deslocamentos do pórtico e das grelhas em 3D, no layout do TQS (pedido de
        27/11/2026). Abre no pórtico espacial; o pórtico se resolve fora da linha da interface. PV.1: `modelo` = id do
        pavimento abre a grelha dele; `finalidade` («ELU»/«ELS») já na envoltória dela."""
        from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        try:
            janela = VisualizadorEsforcos(self.projeto, e, modelo or "", resultado, finalidade=finalidade)
        except Exception as erro:          # modelo que não monta ou não resolve: a mensagem vai para a barra
            self.lista_processamento.addItem(f"Visualizador de esforços: {erro}")
            self.statusBar().showMessage(f"Visualizador de esforços: {str(erro)[:140]}", 8000)
            return None
        janela.executor = self._executar_dominio      # D-724: paredes indicadas nas flechas, com desfazer
        janela.fechada.connect(lambda j: self.janelas_3d.remove(j) if j in self.janelas_3d else None)
        self.janelas_3d.append(janela)
        janela.show()
        return janela

    def abrir_estabilidade_global(self, calcular=None):
        """S.11c2: relatório de estabilidade global (casos de vento, combinações, FAVt, γz, α e a árvore de
        explicação). O pórtico se resolve fora da linha da interface."""
        from estructo_ui.janelas import estabilidade_global
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        try:
            janela = estabilidade_global.abrir(self.projeto, e, self, calcular)
        except Exception as erro:          # pórtico que não monta ou não resolve: a mensagem vai para a barra
            self.lista_processamento.addItem(f"Estabilidade global: {erro}")
            self.statusBar().showMessage(f"Estabilidade global: {str(erro)[:140]}", 8000)
            return None
        self.janela_estabilidade = janela
        # M.2b: o memorial de cálculo usa o último relatório de cada edifício calculado nesta sessão
        self.relatorios_estabilidade = {**getattr(self, "relatorios_estabilidade", {}), e.id: janela.relatorio}
        return janela

    def abrir_interacao_solo(self, calcular=None):
        """SE.7: a interação solo-estrutura (critérios, processamento e resultados) e a bacia de recalques do edifício."""
        from estructo_ui.janelas import interacao_solo_estrutura
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        self.janela_interacao = interacao_solo_estrutura.abrir(self, e, calcular)
        return self.janela_interacao

    def abrir_portico_nao_linear(self, calcular=None):
        """NLFG.2 (VI.12): o pórtico não linear do último Processamento global; sem ele, ou com o modelo mudado depois,
        processa antes. `calcular`: troca o cálculo (testes)."""
        from estructo.analitico.nlfg import Cancelado
        from estructo_ui.janelas import portico_nao_linear as pn
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if calcular is None:
            base = self.base_do_nlfg(e)
            if base is None:
                r = self.processar_global(pn.GRUPOS, "Pórtico não linear", e)
                if r is None or r.cancelado:
                    return None
                base = self.base_do_nlfg(e)
            if base is None:
                self.statusBar().showMessage("Pórtico não linear: o processamento não deu os pilares, as vigas e o "
                                             "pórtico; veja os erros dele", 8000)
                return None
            calcular = pn.calculo(self, e, *base)
        try:
            janela = pn.abrir(self, e, calcular)
        except Cancelado:
            self.statusBar().showMessage("Pórtico não linear cancelado", 5000)
            return None
        except Exception as erro:          # pórtico que não resolve: a mensagem vai para a barra
            self.lista_processamento.addItem(f"Pórtico não linear: {erro}")
            self.statusBar().showMessage(f"Pórtico não linear: {str(erro)[:140]}", 8000)
            return None
        self.janela_nlfg = janela
        return janela

    def abrir_visualizador_grelha(self, resultado: str = "My"):
        """Diagramas, Deformada e Reações da aba Análise: o visualizador de esforços na grelha do pavimento atual, a mesma
        janela da «Grelha ELU/ELS» (Eng. Rodrigo, 02/01/2027: a janela em planta de 17/11 estava desatualizada).
        `resultado`: «My» na envoltória ELU, «D» na de serviço, «R» com o somatório das reações na primeira combinação."""
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        com_grelha = [p.id for p in e.pavimentos if p.vigas or p.lajes]
        if not com_grelha:
            self.statusBar().showMessage("Nenhum pavimento com vigas ou lajes: não há grelha para mostrar", 5000)
            return None
        pav = self.pavimento_atual if self.pavimento_atual in com_grelha else com_grelha[0]
        if resultado != "R":
            return self.abrir_visualizador_esforcos(pav, resultado, "ELS" if resultado == "D" else "ELU")
        janela = self.abrir_visualizador_esforcos(pav, "My")
        if janela is not None:
            janela.mostrar_reacoes()
        return janela

    def abrir_diagramas_viga(self, viga_id: str | None = None):
        """Diagramas da viga (18/11/2026, proposta 06 com os ajustes do Eng. Rodrigo): M, V, T e w por combinação da
        viga escolhida (na planta ou na árvore; sem escolha, a primeira do pavimento atual), com a barra e os apoios
        alinhados. Usa o processamento da grelha do pavimento; processa se ainda não houver."""
        from estructo.analitico.steel_deck_por_ocorrencia import com_as_outras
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
        self._avisar_processamento_antigo("processamentos_vigas", pav.id, "das vigas")
        try:
            dados = dg.montar(com_as_outras(self.projeto, e, proc), viga_id)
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
        janela.edificio = e
        self.janelas_grelha.append(janela)
        janela.destroyed.connect(lambda *_: self.janelas_grelha.remove(janela) if janela in self.janelas_grelha
                                 else None)
        janela.show()
        return janela

    def abrir_lajes_protendidas(self, pavimento_id: str | None = None):
        """LP.1b (05/12/2026): editor de lajes protendidas, vinculado ao pavimento atual (como o EAGLPRO do TQS, aberto
        pelo pavimento). RPU e RTE só se lançam nele; as alterações vão pela pilha de desfazer do projeto."""
        from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pid = pavimento_id or self.pavimento_atual
        pav = next((p for p in e.pavimentos if p.id == pid), None)
        if pav is None or not pav.lajes:
            self.statusBar().showMessage("O pavimento atual não tem lajes", 5000)
            return None
        janela = JanelaLajesProtendidas(self.projeto, e, pav.id, parent=self,
                                       executar=lambda dif: self._executar_dominio(dif, (e.id, pav.id)))
        self.janelas_grelha.append(janela)
        janela.destroyed.connect(lambda *_: self.janelas_grelha.remove(janela) if janela in self.janelas_grelha
                                 else None)
        janela.show()
        return janela

    # --- comportamento -----------------------------------------------------------------
    def _ligar_comandos(self) -> None:
        r = self.registro
        # I1 (revisão do código, 10/12/2026): as ações fixas de cada etapa ficam em `principal/acoes_etapas/`
        from estructo_ui.principal import acoes_etapas
        acoes_etapas.registrar(self, r)
        self.ribbon.criteriosPedidos.connect(self.editar_criterios)
        r.bloqueadoPelaLicenca.connect(self.avisar_modo_leitura)
        self.barra_topo.versao.clicked.connect(self._clicar_versao)
        for id_comando in OPCOES_DO_COMANDO:
            r.definir_acao(id_comando, lambda i=id_comando: self.iniciar_comando(i))
        self.referencias_visiveis = True
        if "modelo.referencias_visiveis" in self.ribbon.botoes:
            self.ribbon.botoes["modelo.referencias_visiveis"].setCheckable(True)
            self.ribbon.botoes["modelo.referencias_visiveis"].setChecked(True)
        # o 3D do modelador é o mesmo da aba Ver (G02): um comando só por trás dos dois botões
        r.definir_acao("modelo.visualizacao_3d", lambda: r.executar("ver.vista3d"))
        for chave, tipo in FILTROS_RAPIDOS.items():           # pedido de 11/11/2026 19h49
            r.definir_acao(chave, lambda t=tipo: self.alternar_filtro_rapido(t))
        self._marcar_filtros_rapidos()
        self.marcadores_visiveis = True
        if "modelagem.marcadores" in self.ribbon.botoes:
            self.ribbon.botoes["modelagem.marcadores"].setCheckable(True)
            self.ribbon.botoes["modelagem.marcadores"].setChecked(True)
        from estructo_ui import enchimentos_planta as ench          # P.14: enchimentos das lajes
        r.definir_acao("lajes.enchimentos", lambda: ench.abrir_catalogo(self))
        from estructo_ui import paineis_planta as pap                # PRE.8
        r.definir_acao("lajes.alveolar", lambda: pap.abrir(self))
        r.definir_acao("lajes.pi", lambda: pap.abrir(self, pi=True))
        from estructo_ui import catalogos_tqs as ctq                 # CT.1: treliças e vigotas metálicas
        r.definir_acao("lajes.catalogo_vigotas", lambda: ctq.abrir_vigotas(self))
        r.definir_acao("lajes.distribuir_nervuras", lambda: ench.iniciar_distribuir(self))
        r.definir_acao("lajes.inserir_cubeta", lambda: ench.iniciar_cubeta(self))
        r.definir_acao("lajes.vigotas_justapostas", lambda: ench.iniciar_justapostas(self))
        r.definir_acao("lajes.apagar_enchimentos", lambda: ench.apagar_todos(self))
        for forma in FORMAS_DESENHO:
            r.definir_acao(f"desenho.{forma}", lambda f=forma: self.iniciar_forma(f))
        for anotacao in ANOTACOES_DESENHO:
            if anotacao not in ("nivel_laje", "tipo_vazio", "furo_viga", "consolo", "dividir_viga", "ajustar_face", "viga_viga", "carga_pontual", "cobertura", "impacto_pilar", "empuxo",
                                "parede_laje", "carga_viga", "carga_regiao", "adicional_laje", "reservatorio", "reservatorio_concreto",
                                "detalhes_tipicos",         # J.20: o detalhe abre a biblioteca antes do clique
                                *vol_ui.COMANDOS):                       # esses são das abas Lajes e Vigas
                r.definir_acao(f"desenho.{anotacao}", lambda a=anotacao: self.iniciar_anotacao(a))
        for anotacao, ident in vol_ui.COMANDOS.items():                                  # N.2: volumetria
            r.definir_acao(ident, lambda a=anotacao: self.iniciar_anotacao(a))
        for ident, acao in vol_ui.ACOES.items():                                         # N.4c3: grupo
            r.definir_acao(ident, lambda a=acao: a(self))
        for ident, rotulo in (("fundacoes.dados", "Dados da fundação"), ("fundacoes.alterar", "Alterar fundação")):
            r.definir_acao(ident, lambda rotulo=rotulo: self.editar_selecionado(FUNDACOES_EDITAVEIS, rotulo))
        r.definir_acao(COMANDO_MODIFICAR, self.barra_opcoes.cancelar)
        # thread «Interface e funções» (15/11/2026): os comandos do modelador e das vistas que estavam em construção
        from estructo_ui.comandos_modelador import ComandosModelador
        self.comandos_modelador = ComandosModelador(self)
        self.comandos_modelador.registrar(r)
        r.funcionalidade_ligada = self.ribbon.disponivel
        r.funcionalidadeDesligada.connect(self.oferecer_funcionalidade)
        r.foraDoTipoDeEstrutura.connect(self._avisar_fora_do_tipo)
        r.emConstrucao.connect(self._comando_em_construcao)
        # P.10 (Eng. Rodrigo, 13/11/2026): botão em construção bloqueado para clique; o atalho e a linha de comando
        # continuam avisando «em construção» pelo registro
        self.ribbon.ocultar_em_construcao = self.preferencias.ocultar_em_construcao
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
        from estructo_ui import teclas_globais
        self.filtro_esc = teclas_globais.instalar(self)          # IU.F21: na aplicação só durante a entrega do Esc
        r.executado.connect(self._lembrar_comando)
        for w in self.findChildren(QDialog):
            w.setProperty("iuf22_vista", True)
        r.executado.connect(self._liberar_janelas_fechadas)   # IU.F22: janela fechada no comando não fica na memória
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
        self.atualizar_dicas_ribbon()
        self.menu_arquivo = QMenu("Arquivo", self)
        self.menu_arquivo.setObjectName("menuArquivo")
        # 16/11/2026: o grupo Interface saiu da aba Ver; tema e layout ficam também à mão no Arquivo
        for id_ in ("projeto.novo", "projeto.abrir", "projeto.salvar", None, "programa.configuracoes", "ver.tema",
                    "janela.restaurar_layout", None, "programa.manual", "programa.ajuda", "programa.licenca",
                    "programa.sobre"):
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
            aba = self.ribbon.tabText(indice)
            self.barra_topo.ambiente.setText(nome if aba == nome else f"{nome} › {aba}")   # R.13: sem repetir o nome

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
                                  dimensoes=dimensoes, padroes=padroes, de_aco=self._em_edificio_metalico())
        # MOD-17: janela de inserção com a geometria e as configurações básicas (lembradas por tipo); resposta à D-38:
        # abre quando o tipo ainda não tem seção definida (pilar e viga: nenhuma seção "P…"/"V…" no catálogo; laje:
        # nenhum h usado nesta sessão). Com seção, o comando segue direto pela barra de opções
        # pedido de 11/11/2026 18h44: depois do primeiro lançamento (ou da janela aceita) o comando repetido usa a
        # última seção sem perguntar de novo; outra seção, só pelo botão Dados do pilar, da viga ou da laje (que
        # força a janela) ou pelas propriedades do elemento
        forcar = getattr(self, "_forcar_insercao", False)
        self._forcar_insercao = False
        sem_secao = forcar or (not self.barra_opcoes.de_aco and not self.barra_opcoes.tem_guardados(id_comando) and (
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
        mensagem = f"{rotulo}: opções aceitas; {feito}clique na planta para lançar"
        self.lista_comandos.addItem(mensagem)   # a própria aba avisa; a barra de estado fica livre

    def _inserir_por_dados(self, id_comando: str, valores: dict) -> str | None:
        """Enter no comando Pilar ou Viga cria o elemento com as opções da barra (D.2K): seção
        retangular do catálogo, ângulo e inserção do pilar; DFS e alinhamento da viga. A posição
        em planta fica para o lançamento gráfico (G05A)."""
        if id_comando not in ("modelagem.pilar", "modelagem.viga") or self.projeto is None:
            return None
        b, h = (v if isinstance(v, float) and v > 0 else None for v in (valores.get("b"), valores.get("h")))
        op = {"perfil": valores.get("perfil")}
        prefixo = "P" if id_comando == "modelagem.pilar" else "V"
        if id_comando == "modelagem.pilar":
            def ajustar_pilar(pilar):
                if b and h:
                    for lance in pilar.lances:
                        lance.b, lance.h = b, h
                _por_perfil(pilar, op)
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
            _por_perfil(viga, op)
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
        self._aplicar_tipo_de_estrutura()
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
        # 11/12/2026 (Eng. Rodrigo: «os botões de alterar os pavimentos só aparecem se eu clicar no Início e voltar»):
        # a janela da planta refeita pelo modelo de vista (ou criada antes de a aba entrar) ainda não está dentro do
        # editor da guia atual nesse instante; a barra ficava escondida até a troca de guia. Confere de novo na volta
        # seguinte do laço de eventos, quando a janela já está no lugar.
        QTimer.singleShot(0, self._atualizar_linha_contexto)

    def _atualizar_linha_contexto(self) -> None:
        """Mostra só a barra do editor da guia atual; sem nenhuma, o nome da guia (a linha não muda de altura)."""
        atual = self.abas_centrais.currentWidget()
        vivas, alguma, seletor = [], False, None
        for barra, origem in self._barras_contexto:
            if not (shiboken6.isValid(barra) and shiboken6.isValid(origem)):
                continue
            vivas.append((barra, origem))
            mostrar = atual is not None and atual.isAncestorOf(origem)
            barra.setVisible(mostrar)
            alguma = alguma or mostrar
            if mostrar and seletor is None:
                seletor = barra.findChild(QComboBox, "pavimentoModelador")
        self._barras_contexto = vivas
        # R.13 (24/12/2026): com o seletor da planta à vista, o do topo repetia a mesma lista; ele volta nas outras guias.
        # Com mais de um edifício ficam os dois: só o do topo lista os pavimentos de todos
        varios = self.projeto is not None and len(self.projeto.edificios) > 1
        self.barra_topo.mostrar_pavimento(seletor is None or varios)
        self._seletor_a_vista = self.barra_topo.pavimento if seletor is None else seletor
        indice = self.abas_centrais.currentIndex()
        self.rotulo_contexto.setText("" if alguma else f"  {self.abas_centrais.tabText(indice)}" if indice >= 0 else "")
        self.rotulo_contexto.setVisible(not alguma)

    _seletores_planta: list = []
    _seletor_a_vista = None               # R.13: a lista de pavimentos à vista (a da planta ou a do topo)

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
        if self.mapa_ligado:
            self.atualizar_mapa()                            # R.12: a contagem da legenda é a do pavimento da planta

    def _ao_trocar_pavimento(self, _indice: int) -> None:
        self.pavimento_atual = self.barra_topo.pavimento.currentData()
        self._aplicar_tipo_de_estrutura()
        planta = self._planta_de_trabalho()
        if planta is not None and planta.edificio is not None and self.pavimento_atual:   # 26/11/2026: planta aberta
            self.pedir_miniatura(("pavimento", planta.edificio.id, self.pavimento_atual))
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
        combo = self._seletor_a_vista
        if combo is None or not shiboken6.isValid(combo):
            combo = self.barra_topo.pavimento
        if combo.isEnabled():
            combo.showPopup()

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
        # pedido de 20/12/2026: marcar e desmarcar vários tipos sem o menu fechar a cada clique; marcar/desmarcar todos
        from estructo_ui.janela_principal_util import MenuQueFicaAberto
        self.menu_filtro = MenuQueFicaAberto("Filtro de seleção", self)
        self.menu_filtro.setObjectName("menuFiltroSelecao")
        for texto, tipos in (("Marcar todos", TIPOS_SELECIONAVEIS), ("Desmarcar todos", ())):
            acao = self.menu_filtro.addAction(texto)
            acao.setProperty("fica_aberto", True)
            acao.triggered.connect(lambda _=False, t=tipos: self.definir_filtro_selecao(t))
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
        guardado = getattr(self, "resultado_global", None)
        metalicas = getattr(guardado[1], "metalicas", None) if guardado and guardado[0] == e.id else None
        # P.13c: as frentes do modelo; AS.9t e AS.9v: e a telha e os fixadores dela, que são os de agora com o vento do processamento
        av.montar_central(self.projeto, e, {av.PERFIS_DE_ACO: metalicas} if getattr(metalicas, "vento_nas_telhas", None) or getattr(metalicas, "fatores_da_telha", None) else None,
                          self.central)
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
        # 22/11/2026 (Eng. Rodrigo, #568): aviso da Central com ponto também liga a linha elástica do erro ao cursor
        aviso = next((a for a in self.central.avisos(elemento_id=elemento_id)
                      if a.ponto is not None and (a.pavimento_id or "") == (pav_id or "")), None)
        if aviso is not None:
            from estructo.modelo.consistencia_planta import Marcador
            self._apontar_erro(Marcador("CENTRAL", "aviso", aviso.mensagem, pav_id, tuple(aviso.ponto), (elemento_id,)))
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

    def chave_memoria_folhas(self):
        """GD.12: a chave do guardado do modelo que passa de um comando a outro (`folha.memoria(chave)`): o projeto, o
        histórico e a revisão do projeto (o que muda por fora do histórico)."""
        if self.projeto is None:
            return None
        return (id(self.projeto), id(getattr(self, "historico", None)), getattr(self.projeto, "revisao", None))

    def memo_documentos(self) -> dict:
        """IU.F3 (04/12/2026): a conferência de cada documento fica guardada enquanto nenhum comando mexe em documento
        (`Historico.geracao_documentos`); IU.F8 (05/12/2026): o F5, o salvar e a cópia de recuperação usam a mesma."""
        chave = (id(self.projeto), id(self.historico), getattr(self.historico, "geracao_documentos", None))
        if getattr(self, "_chave_memo_documentos", None) != chave:
            self._chave_memo_documentos, self._memo_documentos = chave, {}
        return self._memo_documentos

    def consistencia_da_planta(self) -> tuple[list, list] | None:
        """Refaz a lista de ocorrências e a mostra (MOD-04): erros que impedem o processamento e
        observações para verificação."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        from estructo.auditoria import consistencia
        self.atualizar_estado_do_projeto()
        impedimentos, observacoes = consistencia(self.projeto, self.memo_documentos())
        self.mostrar_janela_consistencia()        # 13/12/2026: janela flutuante (TQS), não os painéis de baixo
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
        self.global_do_processar = None          # T.7e: o resultado do global deste Processar (None = bloqueado, cancelado ou só a planta)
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
            # os avisos ficam: valem enquanto os resultados valem, também com o Processar cancelado (PRE.6b)
            ficam = [a for a in self.central.por_origem[av.ANALISE] if a.gravidade != av.ERRO_GRAVE]
            if ficam:
                self.central.registrar(av.ANALISE, ficam)
            else:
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
        from estructo.execucao_global import trrf_do_projeto
        from estructo.processamento import GLOBAL, PAVIMENTO
        from estructo_ui.janelas.processamento import JanelaProcessamento
        pav_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else ""
        self.janela_processamento = janela = JanelaProcessamento(e, PAVIMENTO if so_pavimento else GLOBAL, pav_id, self,
                                                                      self.projeto.criterios if self.projeto else (),
                                                                      trrf_do_projeto(self.projeto))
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
        # pavimento isolado (G.9) processa e detalha as lajes, as vigas e os pilares escolhidos dele, com os esforços do
        # edifício inteiro (pórtico e grelhas da memória quando o modelo não mudou).
        if escopo == GLOBAL:
            self.global_do_processar = self.processar_global(grupos, "Processamento global", e, detalhar=True)
        else:
            from estructo.processamento import DO_PAVIMENTO, SOMENTE_ESFORCOS
            escolhidos = tuple(g for g in DO_PAVIMENTO if g in grupos)
            planta = next(p for p in e.pavimentos if p.id == pav_escolhido)
            r = self.processar_global((*SOMENTE_ESFORCOS, *escolhidos), f"Processamento do pavimento {planta.nome}", e,
                                      detalhar=True, pavimento=pav_escolhido)
            for g in ("lajes", "vigas"):
                if r is not None and g in escolhidos and not getattr(planta, g):
                    self.lista_processamento.addItem(f"O pavimento {planta.nome} não tem {g} para processar")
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
        lev = lp.levantar(e, pasta, self.caminho_projeto)
        lev.resultados_sessao = self._resultados_na_sessao(e)      # LE.1: os relatórios vêm do global da sessão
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
        emitidas_fora = sum(1 for f in folhas_fora if lp.folha_emitida(f))
        restantes = lp.folhas_restantes(e, categorias)           # LE.1: antes da diferença (as vazias pelas vistas)
        dif = lp.diferenca_desenhos(e, categorias)
        if not dif.vazia:
            if not self._executar_dominio(dif):
                return None
            resumo["desenhos"] = sum(1 for x in dif.apagados if x.tipo == "DocumentoDesenho")
            from estructo.processamento import esquecer_detalhamento
            if resumo["desenhos"] and esquecer_detalhamento(e.processamento):       # SF.7
                self._alteracoes_fora_das_pilhas = True
        if folhas_fora:                                          # pedido de 22/11/2026 19h37: folhas já emitidas
            from estructo_ui.janelas.emissao import SubstituirFolhas
            # LE.1: as folhas não emitidas que ficam sem desenho saem junto (as emitidas, só marcadas)
            self._configurar(SubstituirFolhas(self.projeto, e, restantes, f"Limpar {len(folhas_fora)} folha(s)"))
            resumo["folhas"] = len(folhas_fora)
        if lp.PROCESSAMENTO in categorias and lev.processamento:
            lp.limpar_registro(e)
            resumo["processamento"] = True
            self._alteracoes_fora_das_pilhas = True          # o registro mudou fora do desfazer: pede salvar
        if lp.PROCESSAMENTO in categorias:                   # os resultados guardados na sessão também saem
            resumo["processamento"] = self._limpar_resultados_da_sessao(e) or resumo["processamento"]
        arquivos = [a for c in (lp.PROCESSAMENTO, lp.RELATORIOS) if c in categorias for a in lev.arquivos.get(c, [])]
        feitos, resumo["falhas"] = lp.apagar_arquivos(arquivos)
        resumo["arquivos"] = len(feitos)
        partes = []
        if resumo["processamento"]:
            partes.append("processamento")
        if resumo["desenhos"]:
            partes.append(f"{resumo['desenhos']} desenho(s)")
        if resumo["folhas"]:
            emitidas = f", {emitidas_fora} emitida(s)" if emitidas_fora else ""
            partes.append(f"{resumo['folhas']} folha(s){emitidas}")
        if resumo["arquivos"]:
            partes.append(f"{resumo['arquivos']} arquivo(s)")
        texto = f"Edifício {e.nome} limpo: " + (", ".join(partes) if partes else "nada a apagar")
        if resumo["falhas"]:
            texto += f"; {len(resumo['falhas'])} arquivo(s) em uso não foram apagados"
        self.statusBar().showMessage(texto, 8000)
        if hasattr(self, "atualizar_pasta"):                 # LE.1: a pasta mostrada perde os produtos na hora
            self.atualizar_pasta()
        return resumo

    def _resultados_na_sessao(self, e) -> bool:
        """LE.1: há resultado do processamento do edifício guardado nesta sessão (o global dos relatórios, os
        processamentos de cada grupo, a estabilidade global)."""
        ids = {e.id} | {p.id for p in e.pavimentos}
        guardado = getattr(self, "resultado_global", None)
        if guardado and guardado[0] == e.id:
            return True
        return any(k in ids for nome in ("processamentos_vigas", "processamentos_pilares", "processamentos_sapatas",
                                         "processamentos_blocos", "processamentos_radier", "relatorios_estabilidade",
                                         "assinaturas_global", "globais_nlfg")
                   for k in (getattr(self, nome, None) or {}))

    def _limpar_resultados_da_sessao(self, e) -> bool:
        """LE.1 (Eng. Rodrigo, 16/12/2026: «ainda ficam resquícios de relatórios»): tudo o que o processamento do
        edifício deixou fora do modelo: o global da sessão (relatórios, pasta Grelha e Pilares «em dia»), os
        processamentos de cada grupo, a estabilidade, os cálculos de muros, cortinas e sapatas, as memórias guardadas
        ao lado do projeto («.resultados») e as grelhas do último global guardadas em disco (o «Gerar detalhamento»
        pede o Processar de novo). Devolve se havia algo."""
        from estructo import limpeza as lp
        from estructo.analitico import memoria_grelhas as mg
        havia = self._resultados_na_sessao(e)
        ids = {e.id} | {p.id for p in e.pavimentos}
        for nome in ("processamentos_vigas", "processamentos_pilares", "processamentos_sapatas",
                     "processamentos_blocos", "processamentos_radier", "relatorios_estabilidade", "assinaturas_global",
                     "globais_nlfg"):
            guardados = getattr(self, nome, None)
            if isinstance(guardados, dict):
                for chave in [k for k in guardados if k in ids]:
                    del guardados[chave]
        guardado = getattr(self, "resultado_global", None)
        if guardado and guardado[0] == e.id:
            self.resultado_global = None
            self.atualizar_mapa()                            # R.12: sem resultado, sem cores
        elementos = {x.id for p in e.pavimentos for campo in ("muros", "cortinas", "sapatas")
                     for x in getattr(p, campo, None) or ()}
        for nome in ("_calculos_muro", "_calculos_cortina", "_calculos_sapata"):
            guardados = getattr(self, nome, None)
            if isinstance(guardados, dict):
                for chave in [k for k in guardados if k in elementos]:
                    havia = True
                    del guardados[chave]
        janela = getattr(self, "janela_relatorio_global", None)
        if janela is not None:
            if shiboken6.isValid(janela):
                janela.close()
            self.janela_relatorio_global = None
        if self.caminho_projeto and lp.limpar_resultados_salvos(self.caminho_projeto, e.id):
            havia = True
        salvos = getattr(self, "_resultados_salvos", None)
        if isinstance(salvos, dict) and e.id in (salvos.get("edificios") or {}):
            del salvos["edificios"][e.id]
        try:
            mg.esquecer(e, self.projeto.criterios)
        except OSError:                                   # cache em disco: sem ele, nada a esquecer
            pass
        self.__dict__.pop("_miniaturas_resultado", None)    # miniaturas da grelha e das folhas eram do global
        self.lista_processamento.clear()
        if self.central_edificio_id == e.id:             # a Central se refaz só com as listas do modelo
            self.central_edificio_id = None
        self.atualizar_central(mostrar=False)
        return havia

    def _comando_em_construcao(self, id_comando: str) -> None:
        rotulo = self.registro.obter(id_comando).rotulo
        mensagem = f"{rotulo}: comando em construção"
        self.lista_comandos.addItem(mensagem)
        self.statusBar().showMessage(mensagem, 4000)


__all__ = ["JanelaPrincipal", "ABAS"]


class _CopiaRecuperacao:
    """Item 8 do 3º ranking (13/12/2026): o texto da cópia de recuperação noutra linha (`threading`, sem Qt), com a regra
    do salvamento automático (IU.F43): a leitura é um retrato que a janela só aceita se a marca do modelo não mudou.
    A leitura usa uma cópia dos textos guardados (`memo_lido`): um texto lido no meio de um comando nunca entra no
    guardado da tela. A coleta de lixo só roda na linha da interface (`coleta_lixo.instalar`)."""

    def __init__(self, projeto, destino, memo_textos: dict, incompleto: bool, marca: tuple) -> None:
        import threading
        self.projeto, self.destino, self.marca = projeto, destino, marca
        self.memo_textos, self.memo_lido = memo_textos, dict(memo_textos)
        self.partes: list[str] | None = None
        self.erro: BaseException | None = None
        self.linha = threading.Thread(target=self._texto, args=(incompleto,), name="copia-de-recuperacao-texto")
        self.linha.start()

    def _texto(self, incompleto: bool) -> None:
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()                    # o JSON sai em pedaços e cede a vez à tela (`json_em_pedacos`)
        try:
            self.partes = arquivo_provisorio.para_partes(self.projeto, None, self.memo_lido, incompleto)
        except Exception as erro:  # noqa: BLE001  leitura no meio de uma mudança, número inválido: a tela decide
            self.erro = erro


class _SalvamentoAutomatico:
    """IU.F43 (11/12/2026): o salvamento automático noutra linha (`threading`, sem Qt), em duas fases. «texto»: o texto
    do projeto inteiro (`arquivo.preparar_gravacao`), lido enquanto a tela segue; a janela só aceita o resultado se a
    marca do modelo não mudou (nenhum comando no meio: a leitura é um retrato). «disco»: a versão anterior guardada
    (`versoes.guardar_versao`) e o arquivo novo, de forma atômica, sem ler o modelo. A coleta de lixo só roda na linha
    da interface (`coleta_lixo.instalar`), como na cópia de recuperação (IU.F35)."""

    def __init__(self, projeto, caminho, memo_textos: dict, marca: tuple, versoes: int) -> None:
        self.caminho, self.marca, self.quantas_versoes = caminho, marca, versoes
        # a leitura usa uma cópia dos textos guardados: um texto lido no meio de um comando (descartado pela marca)
        # nunca entra no guardado da tela, que vale pelo objeto e pela revisão (IU.F37)
        self.memo_textos, self.memo_lido = memo_textos, dict(memo_textos)
        self.fase = "texto"
        self.erro: BaseException | None = None
        self.versao = None
        self._gravar = None
        self.linha = self._iniciar(lambda: self._texto(projeto, self.memo_lido))

    @staticmethod
    def _iniciar(funcao):
        import threading
        linha = threading.Thread(target=funcao, name="salvamento-automatico")
        linha.start()
        return linha

    def _texto(self, projeto, memo_textos) -> None:
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()                    # item 8: o JSON sai em pedaços e cede a vez à tela (`json_em_pedacos`)
        try:
            self._gravar = arquivo_projeto.preparar_gravacao(projeto, memo_textos)
        except Exception as erro:            # noqa: BLE001  leitura no meio de uma mudança, número inválido: a tela decide
            self.erro = erro

    def gravar_no_disco(self) -> None:
        self.fase = "disco"
        self.linha = self._iniciar(self._disco)

    def _disco(self) -> None:
        from estructo_ui import versoes as ver
        try:
            self.versao = ver.guardar_versao(self.caminho, self.quantas_versoes)
            self._gravar(self.caminho)
        except (OSError, ValueError) as erro:
            self.erro = erro
        finally:
            self._gravar = None
