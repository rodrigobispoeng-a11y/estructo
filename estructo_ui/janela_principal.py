"""Janela principal do Estructo: shell do Conceito A (B.2).

Barra superior azul-marinho, ribbon, painel Projeto (árvore) à esquerda, vistas no centro,
Propriedades à direita, Ocorrências/Processamento/Comandos embaixo e barra de estado.
C.14: o centro é a área de desenho do Modelador (`estructo_ui.modelador`), que pode ocupar a
janela inteira (ambiente Modelador) e destacar o 3D numa janela própria.
Enquanto não há cálculo, nada aqui mostra resultado de engenharia: as vistas estão vazias e
identificadas como "em construção".
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, QSize, QStringListModel, Qt, QTimer
from PySide6.QtGui import QStandardItem, QStandardItemModel, QUndoStack
from PySide6.QtWidgets import (
    QCheckBox, QCompleter, QDockWidget, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QFileDialog, QMessageBox,
    QToolBar, QToolButton, QTreeView, QVBoxLayout, QWidget,
)

import shiboken6

import estructo
from estructo.modelo import ERRO, Projeto, validar
from estructo.modelo import arquivo_provisorio
from estructo.unidades import unidade_de_apresentacao
from estructo_ui import recuperacao
from estructo_ui.camadas_cad import CamadasCad
from estructo_ui.comandos import ConflitoDeAtalho, RegistroComandos
from estructo_ui.desfazer import AlterarValor
from estructo_ui.inspector import Inspector
from estructo_ui.janela_principal_util import situacao_dos_dados
from estructo.modelo import biblioteca
from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca, SubstituirPorBiblioteca
from estructo_ui.janelas.camadas_cad import JanelaCamadasCad
from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
from estructo_ui.janelas.criterios import JanelaCriterios, SubstituirCriterios
from estructo_ui.janelas.durabilidade import JanelaDurabilidade, SubstituirDurabilidade
from estructo_ui.janelas.edificio import AplicarDadosEdificio, JanelaEdificio, edificio_novo
from estructo_ui.janelas.materiais import JanelaMateriais, SubstituirMateriais
from estructo_ui.janelas.secoes import JanelaSecoes, SubstituirSecoes
from estructo_ui.janelas.projeto import DESCRICAO_PROJETO, AssistenteNovoProjeto, atributos_do_projeto
from estructo_ui.janelas.recuperacao import ABRIR, DESCARTAR, JanelaRecuperacao
from estructo_ui import modelador as md
from estructo_ui.modelador import AMBIENTE_MODELADOR, AreaDesenho, ContextoVistas, PavimentoAtivo, Vista  # noqa: F401
from estructo_ui.preferencias import Preferencias, ValoresPreferencias
from estructo_ui.ribbon import (ABAS, ATALHO_CRITERIOS_DA_ABA, COMANDO_ABRIR_MODELADOR, COMANDO_CAMADAS_CAD,
                                COMANDO_CRITERIOS, COMANDO_CRITERIOS_POR_TIPO, Ribbon)
from estructo_ui.tema.qt import icone, icone_claro

TITULO = "ESTRUCTO"
SEM_PROJETO = "Sem projeto"
TEXTO_PAVIMENTOS_INVALIDOS = "Pavimentos com dados inválidos — veja Ocorrências"
VERSAO_LAYOUT = 1  # aumentar quando a disposição padrão dos painéis mudar
NOS_PROJETO = (
    ("Critérios", "criterios"), ("Materiais", "materiais"), ("Pavimentos", "pavimentos"), ("Seções", "viga"),
    ("Vistas", "planta"), ("Ações", "cargas"), ("Modelo analítico", "eixos"),
    ("Resultados", "resultados"), ("Pranchas", "pranchas"),
)


def configuracoes_do_usuario() -> QSettings:
    """Configurações por usuário do Windows (registro HKCU\\Software\\EstructoCalc\\Estructo)."""
    return QSettings("EstructoCalc", "Estructo")


class BarraTopo(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("barraTitulo")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(10, 4, 10, 4)
        logo = QLabel()
        logo.setPixmap(icone_claro("pavimentos").pixmap(22, 22))
        linha.addWidget(logo)
        self.titulo = QLabel(f"{TITULO} | {SEM_PROJETO}")
        self.titulo.setObjectName("tituloObra")
        linha.addWidget(self.titulo)
        separador = QLabel("|")
        separador.setObjectName("ambiente")
        linha.addWidget(separador)
        self.ambiente = QLabel("")
        self.ambiente.setObjectName("ambiente")
        linha.addWidget(self.ambiente)
        linha.addStretch(1)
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
        self.pesquisa.setPlaceholderText("Pesquisar comando (Ctrl+F)")
        self.pesquisa.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.pesquisa.setFixedWidth(260)
        linha.addWidget(self.pesquisa)


class JanelaPrincipal(QMainWindow):
    def __init__(self, configuracoes: QSettings | None = None) -> None:
        super().__init__()
        self.configuracoes = configuracoes or configuracoes_do_usuario()
        # Preferências do usuário (D.1): mesmo QSettings, chaves "preferencias/..."
        self.preferencias = Preferencias(self.configuracoes)
        self.valores_preferencias: ValoresPreferencias = self.preferencias.ler()
        self._id_recuperacao: str | None = None   # nome da cópia de recuperação do projeto aberto
        # Revisão do D.1: cada janela é uma sessão; só grava e apaga as cópias com o código dela
        self._sessao_recuperacao = recuperacao.nova_sessao()
        # Cópia de outra sessão aberta pelo usuário: só é apagada depois de salvar com sucesso
        self._copia_adotada: recuperacao.CopiaRecuperacao | None = None
        self._data_copia_adotada = 0.0
        self.setObjectName("janelaPrincipal")
        self.setWindowTitle(f"{TITULO} {estructo.__version__}")
        self.resize(1366, 768)
        self.setDockOptions(QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowTabbedDocks
                            | QMainWindow.DockOption.AllowNestedDocks)

        # Barra superior + ribbon ficam acima dos painéis
        self.barra_topo = BarraTopo()
        self.ribbon = Ribbon()
        topo = QWidget()
        coluna_topo = QVBoxLayout(topo)
        coluna_topo.setContentsMargins(0, 0, 0, 0)
        coluna_topo.setSpacing(0)
        coluna_topo.addWidget(self.barra_topo)
        coluna_topo.addWidget(self.ribbon)
        self.setMenuWidget(topo)
        self.ribbon.currentChanged.connect(self._ao_trocar_aba)
        self.modelador_ativo = False
        self._layout_antes_do_modelador: dict | None = None
        modelagem = self.ribbon.nomes_das_abas().index("Modelagem")
        self.ribbon.setCurrentIndex(modelagem)  # Modelagem, como no Conceito A
        self._ao_trocar_aba(modelagem)
        self.registro = RegistroComandos(self.configuracoes, self)
        self.pilha_desfazer = QUndoStack(self)
        self.ribbon.comandoAcionado.connect(self.registro.executar)
        for id_, botao in self.barra_topo.botoes.items():
            botao.clicked.connect(lambda _=False, i=id_: self.registro.executar(i))

        # Centro (C.14): área de desenho com Planta e 3D (lado a lado por padrão) e a ribbon do
        # Modelador, que só aparece no ambiente Modelador. Pavimento e seleção ficam no contexto.
        self.contexto_vistas = ContextoVistas(self)
        self.area = AreaDesenho(self.contexto_vistas, self.preferencias)
        self.ribbon_modelador = self.area.ribbon_modelador
        self.vistas_esquerda = self.area.abas_planta
        self.vistas_direita = self.area.abas_3d
        self.setCentralWidget(self.area)
        self.ribbon_modelador.comandoAcionado.connect(self.registro.executar)
        self.ribbon_modelador.pavimentoEscolhido.connect(self.contexto_vistas.definir_pavimento)
        self.ribbon_modelador.edificioEscolhido.connect(self._escolher_edificio_ativo)
        self.contexto_vistas.alterado.connect(self._atualizar_seletor_pavimento)
        self.area.criar_janela_3d().comandoAcionado.connect(self.registro.executar)
        self.area.modo3dAlterado.connect(self._ao_mudar_modo_3d)

        # Painéis
        self.painel_projeto = self._dock("Projeto", "painelProjeto", self._conteudo_projeto(),
                                         Qt.DockWidgetArea.LeftDockWidgetArea)
        self.painel_propriedades = self._dock("Propriedades", "painelPropriedades", self._conteudo_propriedades(),
                                              Qt.DockWidgetArea.RightDockWidgetArea)
        self.lista_ocorrencias = QListWidget()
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
        self.painel_ocorrencias.raise_()
        self.resizeDocks([self.painel_projeto, self.painel_propriedades], [240, 280], Qt.Orientation.Horizontal)
        self.resizeDocks([self.painel_ocorrencias], [130], Qt.Orientation.Vertical)

        self._montar_barra_de_estado()

        self._atualizar_seletor_pavimento()     # C.14: sem projeto, o seletor diz por que está vazio
        self.menu_paineis = QMenu("Painéis", self)
        for dock in self.paineis():
            self.menu_paineis.addAction(dock.toggleViewAction())
        self._ligar_comandos()
        self.arvore.selectionModel().selectionChanged.connect(lambda *_: self._ao_selecionar())
        self.inspector.aplicado.connect(self._aplicar_propriedades)
        self.pilha_desfazer.indexChanged.connect(self._apos_alteracao)
        self.pilha_desfazer.cleanChanged.connect(self._ao_mudar_limpo)

        # Layout padrão guardado antes de aplicar o do usuário (B.3)
        self._geometria_padrao = self.saveGeometry()
        self._estado_padrao = self.saveState(VERSAO_LAYOUT)
        self.restaurar_layout_do_usuario()

        # Recuperação automática (D.1): o intervalo vem das preferências
        self.temporizador_recuperacao = QTimer(self)
        self.temporizador_recuperacao.setObjectName("temporizadorRecuperacao")
        self.temporizador_recuperacao.timeout.connect(self.salvar_recuperacao)
        # Presença da sessão (instância aberta), para outra instância não oferecer as nossas cópias
        self.temporizador_presenca = QTimer(self)
        self.temporizador_presenca.setObjectName("temporizadorPresenca")
        self.temporizador_presenca.timeout.connect(self._marcar_presenca)
        self._aplicar_preferencias()

        # Tabelas de camadas CAD (D.2.2): só o caminho fica nas preferências; o arquivo é relido aqui
        self.camadas_cad = CamadasCad(self.preferencias)
        self.camadas_cad.carregar()
        avisos_camadas = self.camadas_cad.avisos()
        if avisos_camadas:
            self.statusBar().showMessage(" · ".join(avisos_camadas), 10000)

    # --- construção -------------------------------------------------------------------
    def _dock(self, titulo: str, nome: str, conteudo: QWidget, area) -> QDockWidget:
        dock = QDockWidget(titulo, self)
        dock.setObjectName(nome)
        conteudo.setProperty("class", "painel")
        dock.setWidget(conteudo)
        self.addDockWidget(area, dock)
        return dock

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
        coluna.addWidget(barra)
        self.modelo_arvore = QStandardItemModel()
        self.projeto: Projeto | None = None
        # Avisos de leitura do arquivo aberto (domínio, ex.: C.9.6); ficam em Ocorrências até trocar de projeto.
        self.avisos_de_leitura: list[str] = []
        self.caminho_projeto = None
        raiz = QStandardItem(icone("edificio"), SEM_PROJETO)
        self.item_projeto = raiz
        self.nos: dict[str, QStandardItem] = {}
        for nome, nome_icone in NOS_PROJETO:
            no = QStandardItem(icone(nome_icone), nome)
            self.nos[nome] = no
            raiz.appendRow(no)
        self.modelo_arvore.appendRow(raiz)
        self.arvore = QTreeView()
        self.arvore.setObjectName("arvoreProjeto")
        self.arvore.setHeaderHidden(True)
        self.arvore.setModel(self.modelo_arvore)
        self.arvore.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.arvore.expandAll()
        self.arvore.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        self.arvore.doubleClicked.connect(self._ao_clicar_duas_vezes)
        coluna.addWidget(self.arvore, 1)
        caixa.setMinimumWidth(220)
        return caixa

    def _conteudo_propriedades(self) -> QWidget:
        self.inspector = Inspector()
        self.inspector.setMinimumWidth(260)
        return self.inspector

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
        barra.addWidget(QLabel("Comando:"))
        self.linha_comando = QLineEdit()
        self.linha_comando.setObjectName("linhaComando")
        self.linha_comando.setPlaceholderText("digite um comando")
        self.linha_comando.setMinimumWidth(160)
        barra.addWidget(self.linha_comando, 1)
        self.coordenadas = QLabel("X = —   Y = —   Z = —")
        self.coordenadas.setObjectName("coordenadas")
        barra.addPermanentWidget(self.coordenadas)
        self.unidades = QLabel("Unidades: tf · m · cm")
        self.unidades.setObjectName("unidades")
        barra.addPermanentWidget(self.unidades)
        barra.addPermanentWidget(QLabel("Capturas:"))
        self.capturas: dict[str, QCheckBox] = {}
        for nome, marcado in (("Ponto", True), ("Extrem.", True), ("Interseção", True),
                              ("Perpend.", False), ("Ortog.", False)):
            caixa = QCheckBox(nome)
            caixa.setChecked(marcado)
            barra.addPermanentWidget(caixa)
            self.capturas[nome] = caixa

    # --- layout (B.3) --------------------------------------------------------------------
    def paineis(self) -> list[QDockWidget]:
        return [self.painel_projeto, self.painel_propriedades, self.painel_ocorrencias,
                self.painel_processamento, self.painel_comandos]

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
        self.sair_do_modelador()
        self.restoreState(self._estado_padrao, VERSAO_LAYOUT)
        for dock in self.paineis():
            dock.setFloating(False)
            dock.show()
        self.painel_ocorrencias.raise_()
        self.statusBar().showMessage("Layout padrão restaurado", 4000)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if not self.pode_descartar_alteracoes():
            evento.ignore()
            return
        # Fechamento normal: o usuário salvou ou descartou; a cópia de recuperação não serve mais
        self.temporizador_recuperacao.stop()
        self.temporizador_presenca.stop()
        self._apagar_recuperacao()
        recuperacao.encerrar_presenca(self.valores_preferencias.recuperacao_pasta, self._sessao_recuperacao)
        # C.14: o layout gravado é o de fora do Modelador; a janela 3D destacada grava a posição
        self.sair_do_modelador()
        self.area.encerrar()
        self.salvar_layout_do_usuario()
        super().closeEvent(evento)

    def _mostrar_menu_paineis(self) -> None:
        botao = self.ribbon_modelador.botoes["janela.paineis"] if self.modelador_ativo else self.ribbon.botoes["janela.paineis"]
        self.menu_paineis.popup(botao.mapToGlobal(botao.rect().bottomLeft()))

    # --- ambiente Modelador (C.14.1) ------------------------------------------------------
    def alternar_modelador(self) -> None:
        if self.modelador_ativo:
            self.sair_do_modelador()
        else:
            self.entrar_no_modelador()

    def entrar_no_modelador(self) -> None:
        """Maximiza a área de desenho: guarda o layout atual (painéis, ribbon, aba, geometria),
        recolhe os painéis e o ribbon principal, mostra a ribbon do Modelador e maximiza a janela.
        Nada no projeto muda."""
        if self.modelador_ativo:
            return
        self._layout_antes_do_modelador = {
            "estado": self.saveState(VERSAO_LAYOUT), "retangulo": self.geometry(),
            "maximizada": self.isMaximized(), "tela_cheia": self.isFullScreen(),
            "ribbon_oculto": self.ribbon.isHidden(), "aba": self.ribbon.currentIndex(),
            "modo_3d": self.area.modo_3d, "divisor": self.area.divisor.saveState(),
        }
        self.modelador_ativo = True
        for dock in self.paineis():
            dock.hide()
        self.ribbon.hide()
        self.ribbon_modelador.show()
        self.barra_topo.ambiente.setText(AMBIENTE_MODELADOR)
        if not (self.isMaximized() or self.isFullScreen()):
            self.showMaximized()
        atalho = self.registro.atalho(COMANDO_ABRIR_MODELADOR)
        self.statusBar().showMessage(
            f"Modelador: 'Sair do Modelador'{f' ou {atalho}' if atalho else ''} volta ao layout anterior", 6000)

    def sair_do_modelador(self) -> None:
        """Volta exatamente ao layout de antes do Modelador."""
        if not self.modelador_ativo:
            return
        antes = self._layout_antes_do_modelador or {}
        self.modelador_ativo = False
        self.ribbon_modelador.hide()
        self.ribbon.setHidden(bool(antes.get("ribbon_oculto", False)))
        if "aba" in antes:
            self.ribbon.setCurrentIndex(antes["aba"])
        if not (antes.get("maximizada") or antes.get("tela_cheia")) and self.isVisible():
            self.showNormal()
        if "retangulo" in antes and not (antes.get("maximizada") or antes.get("tela_cheia")):
            self.setGeometry(antes["retangulo"])     # mesma posição e tamanho de antes
        if "estado" in antes:
            self.restoreState(antes["estado"], VERSAO_LAYOUT)
        if "modo_3d" in antes:      # o 3D volta como estava (destacado continua destacado)
            self.area.definir_modo_3d(antes["modo_3d"])
            self.area.divisor.restoreState(antes["divisor"])
        self._layout_antes_do_modelador = None
        self._ao_trocar_aba(self.ribbon.currentIndex())

    # --- pavimento ativo e seleção nas vistas (C.14) ----------------------------------------
    def _edificio_ativo(self):
        if self.projeto is None or not self.projeto.edificios:
            return None
        pav = self.contexto_vistas.pavimento
        id_ = pav.edificio_id if pav else getattr(self, "_id_edificio_ativo", None)
        return next((e for e in self.projeto.edificios if e.id == id_), self.projeto.edificios[0])

    @staticmethod
    def _instancias(edificio):
        """`Edificio.instancias()` protegido: None se os dados dos pavimentos estão estragados (ex.:
        altura ausente num pavimento repetido, que o arquivo aceita); `validar()` aponta em Ocorrências."""
        try:
            return edificio.instancias()
        except (TypeError, ValueError, AttributeError):
            return None

    def _ocorrencias(self, edificio) -> list[PavimentoAtivo]:
        """Ocorrências do edifício (domínio: `Edificio.instancias()`), do topo para a base."""
        instancias = self._instancias(edificio) or []
        return [PavimentoAtivo(edificio.id, i.pavimento_id, i.indice, i.nome) for i in reversed(instancias)]

    def _sincronizar_contexto_com_projeto(self) -> None:
        """Depois de abrir/alterar o projeto: o pavimento ativo continua se ainda existir; senão,
        o mais baixo do edifício ativo (a base da lista)."""
        edificio = self._edificio_ativo()
        ocorrencias = self._ocorrencias(edificio) if edificio is not None else []
        atual = self.contexto_vistas.pavimento
        novo = atual if atual in ocorrencias else (ocorrencias[-1] if ocorrencias else None)
        if novo == atual:
            self._atualizar_seletor_pavimento()
        else:
            self.contexto_vistas.definir_pavimento(novo)   # o seletor se atualiza pelo sinal

    def _atualizar_seletor_pavimento(self) -> None:
        if not shiboken6.isValid(self.ribbon_modelador):
            return
        edificios = self.projeto.edificios if self.projeto else []
        edificio = self._edificio_ativo()
        self.ribbon_modelador.definir_edificios([(e.id, e.nome or "(sem nome)") for e in edificios],
                                                edificio.id if edificio else None)
        perfil = self.projeto.perfil_unidades if self.projeto else self.valores_preferencias.perfil_unidades
        ocorrencias = []
        instancias = self._instancias(edificio) if edificio is not None else []
        for i in reversed(instancias or []):     # uma só chamada protegida para ocorrências e rótulos
            ocorrencias.append((PavimentoAtivo(edificio.id, i.pavimento_id, i.indice, i.nome),
                                md.rotulo_ocorrencia(i, perfil)))
        vazio = ("Nenhum projeto aberto" if self.projeto is None else
                 "Projeto sem edifício" if not edificios else
                 TEXTO_PAVIMENTOS_INVALIDOS if instancias is None else "Edifício sem pavimentos")
        self.ribbon_modelador.definir_ocorrencias(ocorrencias, self.contexto_vistas.pavimento, vazio)

    def _escolher_edificio_ativo(self, edificio_id: str) -> None:
        self._id_edificio_ativo = edificio_id
        edificio = next((e for e in (self.projeto.edificios if self.projeto else []) if e.id == edificio_id), None)
        ocorrencias = self._ocorrencias(edificio) if edificio is not None else []
        self.contexto_vistas.definir_pavimento(ocorrencias[-1] if ocorrencias else None)

    def _ao_mudar_modo_3d(self, modo: str) -> None:
        self.statusBar().showMessage(f"Vista 3D: {md.MODOS_3D[modo]}", 4000)

    # --- seleção ↔ inspector (B.6) --------------------------------------------------------
    def _ao_selecionar(self) -> None:
        itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
        self._sincronizar_selecao_com_vistas(itens)
        if not itens:
            self.inspector.limpar()
        elif itens == [self.item_projeto]:
            if self.projeto is None:
                self.inspector.limpar(SEM_PROJETO, "Use Novo (Ctrl+N) ou Abrir (Ctrl+O) na aba Projeto.")
            else:
                self.inspector.mostrar(DESCRICAO_PROJETO, [atributos_do_projeto(self.projeto)],
                                       self.projeto.obra.nome or "(obra sem nome)")
        elif len(itens) == 1:
            self.inspector.limpar(itens[0].text(), "Os dados deste item entram nas janelas de entrada da Fase C.")
        else:
            self.inspector.limpar(f"{len(itens)} itens selecionados", "Seleção de tipos diferentes.")

    def _sincronizar_selecao_com_vistas(self, itens) -> None:
        """C.14.2: a seleção da árvore é a mesma da planta e do 3D (por enquanto só o estado); um
        pavimento escolhido na árvore vira o pavimento ativo das vistas (1ª ocorrência)."""
        self.contexto_vistas.definir_selecao(
            (item.data() if item.data() is not None else ("no", item.text()), item.text()) for item in itens)
        if len(itens) == 1 and isinstance(itens[0].data(), tuple) and itens[0].data()[0] == "pavimento" \
                and len(itens[0].data()) > 2 and self.projeto is not None:
            _, edificio_id, pavimento_id = itens[0].data()[:3]
            atual = self.contexto_vistas.pavimento
            if atual is None or (atual.edificio_id, atual.pavimento_id) != (edificio_id, pavimento_id):
                edificio = next((e for e in self.projeto.edificios if e.id == edificio_id), None)
                candidatas = [o for o in (self._ocorrencias(edificio) if edificio else [])
                              if o.pavimento_id == pavimento_id and o.indice == 1]
                if candidatas:
                    self.contexto_vistas.definir_pavimento(candidatas[0])

    def _aplicar_propriedades(self, alteracoes: dict) -> None:
        objetos = self.inspector.objetos
        self.pilha_desfazer.beginMacro("Alterar propriedades")
        for objeto in objetos:
            for chave, valor in alteracoes.items():
                self.pilha_desfazer.push(AlterarValor(
                    f"Alterar {chave}", f"{id(objeto)}:{chave}", lambda o=objeto, k=chave: o.get(k),
                    lambda v, o=objeto, k=chave: o.__setitem__(k, v), valor))
        self.pilha_desfazer.endMacro()
        if self.projeto is not None:
            self.projeto.registrar_alteracao()

    def _apos_alteracao(self, _indice: int = 0) -> None:
        if not shiboken6.isValid(self.modelo_arvore):
            return  # janela sendo destruída
        self.atualizar_estado_do_projeto()
        self._ao_selecionar()

    # --- projeto: novo, abrir, salvar (C.2) ------------------------------------------------
    def nome_do_projeto(self) -> str:
        if self.projeto is None:
            return SEM_PROJETO
        return self.projeto.obra.nome or "(obra sem nome)"

    def _ao_mudar_limpo(self, _limpo: bool) -> None:
        if shiboken6.isValid(self.modelo_arvore):
            self.atualizar_estado_do_projeto()

    def atualizar_estado_do_projeto(self) -> None:
        nome = self.nome_do_projeto()
        alterado = self.projeto is not None and not self.pilha_desfazer.isClean()
        self.item_projeto.setText(nome)
        self.barra_topo.titulo.setText(f"{TITULO} | {nome}{' *' if alterado else ''}")
        self._atualizar_unidades()
        self.lista_ocorrencias.clear()
        self._atualizar_no_pavimentos()
        self._atualizar_no_materiais()
        self._atualizar_no_criterios()
        self._sincronizar_contexto_com_projeto()
        if self.projeto is None:
            self._estado("info", "Nenhum projeto aberto")
            return
        for texto in self.avisos_de_leitura:
            item = QListWidgetItem(icone("info"), texto)
            item.setToolTip("Aviso de leitura do arquivo")
            self.lista_ocorrencias.addItem(item)
        problemas = validar(self.projeto)
        for p in problemas:
            item = QListWidgetItem(icone("erro" if p.severidade == ERRO else "aviso"), p.mensagem)
            item.setToolTip(p.caminho)
            self.lista_ocorrencias.addItem(item)
        self._estado(*situacao_dos_dados(problemas))

    def _atualizar_unidades(self) -> None:
        # Sem projeto aberto, mostra o perfil das preferências (o que um projeto novo vai usar)
        perfil = self.projeto.perfil_unidades if self.projeto else self.valores_preferencias.perfil_unidades
        try:
            forca = unidade_de_apresentacao('forca', perfil)
        except KeyError:
            forca = "?"   # perfil desconhecido no arquivo: validar() já aponta em Ocorrências
        self.unidades.setText(f"Unidades: {forca} · m · cm")

    def _atualizar_no_pavimentos(self) -> None:
        no = self.nos["Pavimentos"]
        no.removeRows(0, no.rowCount())
        if self.projeto is None:
            return
        for e in self.projeto.edificios:
            item_e = QStandardItem(icone("edificio"), e.nome or "(sem nome)")
            item_e.setData(("edificio", e.id))
            for pav in sorted(e.pavimentos, key=lambda p: -p.cota):
                rotulo = pav.nome if pav.repeticoes == 1 else f"{pav.nome} (×{pav.repeticoes})"
                item_p = QStandardItem(icone("pavimento"), rotulo)
                item_p.setData(("pavimento", e.id, pav.id))
                item_e.appendRow(item_p)
            no.appendRow(item_e)
        self.arvore.expand(no.index())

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
        if item is self.nos["Pavimentos"]:
            self.editar_edificio()
        elif item is self.nos["Materiais"] or (isinstance(dado, tuple) and dado[0] == "material"):
            self.editar_materiais()
        elif item is self.nos["Seções"] or (isinstance(dado, tuple) and dado[0] == "secao"):
            self.editar_secoes()
        elif item is self.nos["Critérios"]:
            self.editar_criterios()
        elif dado == ("durabilidade",):
            self.editar_durabilidade()
        elif isinstance(dado, tuple) and dado[0] in ("edificio", "pavimento"):
            self.editar_edificio(dado[1])

    def editar_edificio(self, edificio_id: str | None = None) -> None:
        """Abre Dados do edifício (C.9.2). Sem edifício no projeto, vira "Novo edifício"."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        if not self.projeto.edificios:
            self.novo_edificio()
            return
        alvo = next((e for e in self.projeto.edificios if e.id == edificio_id), self.projeto.edificios[0])
        self._abrir_dados_do_edificio(alvo, novo=False)

    def novo_edificio(self) -> None:
        """Cria um edifício pela mesma janela; Cancelar não cria nada, OK é um passo de desfazer."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        self._abrir_dados_do_edificio(edificio_novo(self.projeto), novo=True)

    def _abrir_dados_do_edificio(self, alvo, novo: bool) -> None:
        janela = JanelaEdificio(alvo, self, projeto=self.projeto, novo=novo)

        def atalho(id_comando: str) -> None:
            self.registro.executar(id_comando)
            janela.sincronizar_com_projeto()
        janela.comandoPedido.connect(atalho)
        if janela.exec():
            # edificio_para_gravar: com "Modificado em" atualizado se o edifício mudou (C.9.4)
            self.pilha_desfazer.push(AplicarDadosEdificio(
                self.projeto, None if novo else alvo, janela.edificio_para_gravar(), janela.norma_escolhida(),
                janela.durabilidade_escolhida(), janela.materiais_escolhidos(), janela.numero_escolhido()))

    def editar_materiais(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaMateriais(self.projeto, self)
        if janela.exec():
            self.pilha_desfazer.push(SubstituirMateriais(self.projeto, janela.materiais()))

    def editar_secoes(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaSecoes(self.projeto, self)
        if janela.exec():
            self.pilha_desfazer.push(SubstituirSecoes(self.projeto, janela.secoes))

    def editar_criterios(self) -> None:
        self.abrir_criterios()

    def abrir_criterios(self, tipo: str | None = None, codigo: str | None = None) -> None:
        """Abre a janela de critérios já na seção do tipo de elemento `tipo` (C.10.2), com o critério
        `codigo` (ex.: "CR5") selecionado se dado. OK aplica com um passo de desfazer."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaCriterios(self.projeto, self, tipo=tipo, codigo=codigo)
        if janela.exec():
            self.pilha_desfazer.push(SubstituirCriterios(self.projeto, janela.criterios(), janela.norma.currentText()))

    def salvar_biblioteca(self, caminho: str | None = None) -> bool:
        """Grava materiais e critérios de escritório do projeto como biblioteca (C.8)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return False
        if caminho is None:
            pasta = Path(self.preferencias.pasta_para_dialogo("bibliotecas"))
            sugestao = str(pasta / ("biblioteca" + biblioteca.EXTENSAO))
            caminho, _ = QFileDialog.getSaveFileName(
                self, "Salvar como biblioteca", sugestao, f"Biblioteca Estructo (*{biblioteca.EXTENSAO})")
            if not caminho:
                return False
        nome = Path(caminho).name.removesuffix(biblioteca.EXTENSAO)
        try:
            biblioteca.salvar(biblioteca.do_projeto(self.projeto, nome), caminho)
        except (OSError, ValueError) as erro:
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
                self, "Aplicar biblioteca", self.preferencias.pasta_para_dialogo("bibliotecas"),
                f"Biblioteca Estructo (*{biblioteca.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return False
        # Qualquer falha ao ler ou comparar a biblioteca vira mensagem ao usuário; o projeto não
        # é tocado (nada é empilhado no desfazer antes do OK da janela de comparação).
        avisos: list[str] = []
        try:
            lida = biblioteca.abrir(caminho, avisos)
            janela = JanelaAplicarBiblioteca(self.projeto, lida, self)
        except (OSError, biblioteca.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível abrir", f"{caminho}\n\n{erro}")
            return False
        except Exception as erro:  # noqa: BLE001 — arquivo externo: nenhum erro de leitura derruba a tela
            QMessageBox.critical(self, "Não foi possível abrir",
                                 f"{caminho}\n\nBiblioteca com conteúdo inesperado ({type(erro).__name__}: {erro}).")
            return False
        if avisos:
            # Aviso de leitura (ex.: migração da flecha para vigas, DUVIDAS D-06): informa antes da
            # comparação; nada é aplicado sem o OK da janela.
            QMessageBox.information(self, "Biblioteca aberta com avisos", "\n\n".join(avisos))
            self.statusBar().showMessage(avisos[0], 8000)
        if not janela.exec():
            return False
        materiais, criterios = janela.resultado()
        self.pilha_desfazer.push(SubstituirPorBiblioteca(self.projeto, materiais, criterios, lida.nome))
        return True

    def editar_durabilidade(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaDurabilidade(self.projeto, self)
        if janela.exec():
            self.pilha_desfazer.push(SubstituirDurabilidade(self.projeto, janela.regioes(), janela.incendio()))

    def _estado(self, nome_icone: str, texto: str) -> None:
        self.simbolo_estado.setPixmap(icone(nome_icone).pixmap(16, 16))
        self.texto_estado.setText(texto)

    def definir_projeto(self, projeto: Projeto | None, caminho=None, avisos_de_leitura=None) -> None:
        # Troca de projeto só chega aqui depois de salvar ou descartar o anterior: a cópia dele sai
        self._apagar_recuperacao()
        self._id_recuperacao = None
        self._copia_adotada = None      # cópia de outra sessão não aberta: fica onde está
        self.projeto, self.caminho_projeto = projeto, caminho
        self.avisos_de_leitura = list(avisos_de_leitura or [])
        self.pilha_desfazer.clear()
        self.pilha_desfazer.setClean()
        self.atualizar_estado_do_projeto()
        self.arvore.selectionModel().clearSelection()
        self._ao_selecionar()

    def pode_descartar_alteracoes(self) -> bool:
        """Pergunta antes de perder alterações não salvas. True = pode seguir."""
        if self.projeto is None or self.pilha_desfazer.isClean():
            return True
        resposta = QMessageBox.question(
            self, "Alterações não salvas", f"Salvar as alterações em '{self.nome_do_projeto()}'?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save)
        if resposta == QMessageBox.StandardButton.Save:
            return self.salvar_projeto()
        return resposta == QMessageBox.StandardButton.Discard

    def novo_projeto(self) -> None:
        if not self.pode_descartar_alteracoes():
            return
        assistente = AssistenteNovoProjeto(self, perfil_padrao=self.valores_preferencias.perfil_unidades)
        if assistente.exec():
            self.definir_projeto(assistente.projeto())
            self.pilha_desfazer.resetClean()  # projeto novo ainda não está em disco
            self.atualizar_estado_do_projeto()

    def abrir_projeto(self, caminho: str | None = None) -> bool:
        if not self.pode_descartar_alteracoes():
            return False
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Abrir projeto", self.preferencias.pasta_para_dialogo("projetos"),
                f"Projeto Estructo (*{arquivo_provisorio.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return False
        avisos: list[str] = []
        try:
            projeto = arquivo_provisorio.abrir(caminho, avisos)
        except (OSError, arquivo_provisorio.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível abrir", f"{caminho}\n\n{erro}")
            return False
        self.definir_projeto(projeto, caminho, avisos)
        if avisos:
            # Avisos de leitura do domínio (ex.: C.9.6, cota de referência antiga descartada): informam,
            # não impedem a abertura; também ficam no painel Ocorrências.
            QMessageBox.information(self, "Projeto aberto com avisos",
                                    f"{caminho}\n\n" + "\n\n".join(avisos) + "\n\nOs avisos ficam em Ocorrências.")
            self.statusBar().showMessage(f"Projeto aberto com {len(avisos)} aviso(s) de leitura em Ocorrências", 8000)
        return True

    def salvar_projeto(self, como: bool = False) -> bool:
        if self.projeto is None:
            self.statusBar().showMessage("Nenhum projeto aberto para salvar", 4000)
            return False
        caminho = self.caminho_projeto
        if como or caminho is None:
            nome = (self.projeto.obra.nome or "projeto") + arquivo_provisorio.EXTENSAO
            # "Salvar como" de um projeto já salvo sugere a pasta dele; senão, a pasta de projetos (D.1)
            pasta = (Path(self.caminho_projeto).parent if self.caminho_projeto
                     else Path(self.preferencias.pasta_para_dialogo("projetos")))
            sugestao = str(pasta / nome)
            caminho, _ = QFileDialog.getSaveFileName(
                self, "Salvar projeto", sugestao, f"Projeto Estructo (*{arquivo_provisorio.EXTENSAO})")
            if not caminho:
                return False
            if not caminho.endswith(".json"):
                caminho += arquivo_provisorio.EXTENSAO
        elif self._original_mais_novo_que_a_copia(caminho):
            # Revisão do D.1: o original mudou depois da cópia recuperada; não grava por cima em silêncio
            escolha = self._perguntar_original_mais_novo(caminho)
            if escolha == "como":
                return self.salvar_projeto(como=True)
            if escolha != "sobrescrever":
                return False
        try:
            arquivo_provisorio.salvar(self.projeto, caminho)
        except (OSError, ValueError) as erro:
            QMessageBox.critical(self, "Não foi possível salvar", f"{caminho}\n\n{erro}")
            return False
        self._apagar_recuperacao()     # salvo normalmente: a cópia de recuperação não serve mais (D.1)
        self._id_recuperacao = None
        if self._copia_adotada is not None:   # conteúdo recuperado agora está em disco
            recuperacao.apagar_copia(self.valores_preferencias.recuperacao_pasta, self._copia_adotada.identificador)
            self._copia_adotada = None
        self.caminho_projeto = caminho
        self.pilha_desfazer.setClean()
        situacao = " (incompleto)" if self.projeto.incompleto() else ""
        self.statusBar().showMessage(f"Projeto salvo{situacao}: {caminho}", 6000)
        self.atualizar_estado_do_projeto()
        return True

    # --- comportamento -----------------------------------------------------------------
    def _ligar_comandos(self) -> None:
        r = self.registro
        r.definir_acao("janela.restaurar_layout", self.restaurar_layout_padrao)
        r.definir_acao("projeto.novo", self.novo_projeto)
        r.definir_acao("projeto.abrir", self.abrir_projeto)
        r.definir_acao("projeto.salvar", self.salvar_projeto)
        r.definir_acao("projeto.edificio", self.editar_edificio)
        r.definir_acao("projeto.novo_edificio", self.novo_edificio)
        r.definir_acao("projeto.pavimentos", self.editar_edificio)
        r.definir_acao("projeto.materiais", self.editar_materiais)
        r.definir_acao("projeto.secoes", self.editar_secoes)
        r.definir_acao("projeto.criterios", self.editar_criterios)
        r.definir_acao(COMANDO_CRITERIOS, self.editar_criterios)
        for tipo, id_comando in COMANDO_CRITERIOS_POR_TIPO.items():
            r.definir_acao(id_comando, lambda t=tipo: self.abrir_criterios(t))
        for id_comando, tipo in ATALHO_CRITERIOS_DA_ABA.items():   # C.11: abas Reservatórios e Muros
            r.definir_acao(id_comando, lambda t=tipo: self.abrir_criterios(t))
        r.definir_acao("projeto.biblioteca_salvar", self.salvar_biblioteca)
        r.definir_acao("projeto.biblioteca_aplicar", self.aplicar_biblioteca)
        r.definir_acao("projeto.durabilidade", self.editar_durabilidade)
        r.definir_acao("projeto.incendio", self.editar_durabilidade)
        r.definir_acao("janela.paineis", self._mostrar_menu_paineis)
        r.definir_acao("editar.desfazer", self.pilha_desfazer.undo)
        r.definir_acao("editar.refazer", self.pilha_desfazer.redo)
        r.definir_acao("programa.pesquisar", self._focar_pesquisa)
        r.definir_acao("programa.configuracoes", self.abrir_configuracoes)
        r.definir_acao(COMANDO_CAMADAS_CAD, self.abrir_camadas_cad)
        # C.14: Modelador e modos do 3D
        r.definir_acao(COMANDO_ABRIR_MODELADOR, self.alternar_modelador)
        r.definir_acao(md.COMANDO_SAIR_MODELADOR, self.sair_do_modelador)
        r.definir_acao(md.COMANDO_3D, self.area.alternar_3d)
        for modo, id_comando in md.COMANDO_DO_MODO.items():
            r.definir_acao(id_comando, lambda m=modo: self.area.definir_modo_3d(m))
        r.definir_acao(md.COMANDO_3D_DEVOLVER, self.area.devolver_3d)
        r.emConstrucao.connect(self._comando_em_construcao)
        self._posicionar_atalhos()
        r.atalhosAlterados.connect(self._posicionar_atalhos)
        self.pilha_desfazer.canUndoChanged.connect(self.barra_topo.botoes["editar.desfazer"].setEnabled)
        self.pilha_desfazer.canRedoChanged.connect(self.barra_topo.botoes["editar.refazer"].setEnabled)
        self.barra_topo.botoes["editar.desfazer"].setEnabled(False)
        self.barra_topo.botoes["editar.refazer"].setEnabled(False)
        # Pesquisa de comandos na barra superior
        self._texto_para_comando = {r.texto_de_pesquisa(c): c.id for c in r.todos()}
        # D.3 (C1): o modelo tem dono (a janela); antes era um temporário que o Python recolhia e a
        # lista nunca aparecia. A lista é a mesma busca do Enter (`RegistroComandos.pesquisar`: sem
        # acento, sem caixa, prefixo primeiro); o completador só mostra, sem filtrar de novo.
        self.modelo_pesquisa = QStringListModel(self)
        self.completador = QCompleter(self.modelo_pesquisa, self)
        self.completador.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completador.setMaxVisibleItems(10)
        self.completador.popup().setObjectName("listaPesquisaComandos")
        self.barra_topo.pesquisa.setCompleter(self.completador)
        self.completador.activated.connect(self._executar_da_pesquisa)
        self.barra_topo.pesquisa.textEdited.connect(self.sugerir_comandos)
        self.barra_topo.pesquisa.returnPressed.connect(self._enter_na_pesquisa)

    def _posicionar_atalhos(self) -> None:
        """Põe cada QAction onde o atalho dela vale e atualiza as dicas. Chamado de novo quando o
        usuário troca atalhos nas configurações (D.1)."""
        r = self.registro
        for comando in r.todos():
            acao = r.qaction(comando.id, self)
            self.removeAction(acao)
            self.centralWidget().removeAction(acao)
            janela_3d = self.area.janela_3d
            janela_3d.removeAction(acao)
            if self._tecla_simples(r.atalho(comando.id)):
                # P, V, L...: só nas vistas, para não roubar a digitação em tabelas, listas e campos
                acao.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                self.centralWidget().addAction(acao)
            else:
                acao.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
                self.addAction(acao)
            # C.14.2: os atalhos valem também com o foco na janela 3D destacada
            janela_3d.addAction(acao)
        for id_, botao in self.barra_topo.botoes.items():
            botao.setToolTip(f"{r.obter(id_).rotulo} ({r.atalho(id_)})" if r.atalho(id_) else r.obter(id_).rotulo)
        for id_, botao in self.ribbon.botoes.items():
            botao.setToolTip(f"{botao.text()} ({r.atalho(id_)})" if r.atalho(id_) else botao.text())
        for id_, botao in self.ribbon_modelador.botoes.items():
            if id_ == md.COMANDO_3D:
                continue      # a dica do 3D descreve o modo atual (RibbonModelador.mostrar_modo_3d)
            rotulo = r.obter(id_).rotulo
            dica = botao.text() if rotulo == botao.text() else f"{botao.text()} — {rotulo}"
            botao.setToolTip(f"{dica} ({r.atalho(id_)})" if r.atalho(id_) else dica)
        sair = self.ribbon_modelador.botoes[md.COMANDO_SAIR_MODELADOR]
        if r.atalho(COMANDO_ABRIR_MODELADOR):
            sair.setToolTip(f"Sair do Modelador ({r.atalho(COMANDO_ABRIR_MODELADOR)} alterna)")
        pesquisa = r.atalho("programa.pesquisar")
        self.barra_topo.pesquisa.setPlaceholderText(f"Pesquisar comando ({pesquisa})" if pesquisa
                                                    else "Pesquisar comando")

    # --- configurações do programa e recuperação automática (D.1) ------------------------
    def abrir_configuracoes(self, aba: str | None = None) -> bool:
        """Janela de configurações. OK grava as preferências e aplica os atalhos no registro.
        Preferência não é dado do projeto: não entra no desfazer."""
        janela = JanelaConfiguracoes(self.valores_preferencias, self.registro, self,
                                     perfil_do_projeto=self.projeto.perfil_unidades if self.projeto else None,
                                     corrigidas=list(self.preferencias.corrigidas))
        if aba:
            janela.mostrar_aba(aba)
        if not janela.exec():
            return False
        return self.aplicar_configuracoes(janela.valores(), janela.atalhos_alterados())

    def abrir_camadas_cad(self) -> None:
        """Janela das tabelas de conversão de camadas (D.2.2). Preferência do usuário, não dado do
        projeto: importar e remover gravam na hora e não entram no desfazer. Relê os arquivos ao abrir."""
        self.camadas_cad.carregar()
        janela = JanelaCamadasCad(self.camadas_cad, self,
                                  pasta_inicial=self.preferencias.pasta_para_dialogo("bibliotecas"))
        janela.exec()

    def aplicar_configuracoes(self, valores: ValoresPreferencias, atalhos: dict[str, str] | None = None) -> bool:
        try:
            if atalhos:
                self.registro.definir_atalhos(atalhos)
        except ConflitoDeAtalho as erro:
            QMessageBox.critical(self, "Atalho em conflito", str(erro))
            return False
        pasta_antiga = self.valores_preferencias.recuperacao_pasta
        self.preferencias.gravar(valores)
        if valores.recuperacao_pasta != pasta_antiga or not valores.recuperacao_ativa:
            self._apagar_recuperacao(pasta_antiga)   # a próxima cópia vai para a pasta nova
            recuperacao.encerrar_presenca(pasta_antiga, self._sessao_recuperacao)
        self._aplicar_preferencias()
        self.statusBar().showMessage("Configurações aplicadas", 4000)
        return True

    def _aplicar_preferencias(self) -> None:
        self.valores_preferencias = self.preferencias.ler()
        v = self.valores_preferencias
        if v.recuperacao_ativa:
            self.temporizador_recuperacao.start(v.recuperacao_intervalo_min * 60_000)
            self.temporizador_presenca.start(60_000)
            self._marcar_presenca()
        else:
            self.temporizador_recuperacao.stop()
            self.temporizador_presenca.stop()
        self._atualizar_unidades()

    def _marcar_presenca(self) -> None:
        recuperacao.marcar_presenca(self.valores_preferencias.recuperacao_pasta, self._sessao_recuperacao)

    def _apagar_recuperacao(self, pasta: str | None = None) -> None:
        """Apaga só a cópia desta sessão (o nome leva o código da sessão)."""
        if self._id_recuperacao:
            recuperacao.apagar_copia(pasta or self.valores_preferencias.recuperacao_pasta, self._id_recuperacao)

    def salvar_recuperacao(self) -> Path | None:
        """Grava a cópia de recuperação se há alterações não salvas (chamado pelo temporizador)."""
        v = self.valores_preferencias
        if not v.recuperacao_ativa or self.projeto is None:
            return None
        if self.pilha_desfazer.isClean():
            self._apagar_recuperacao()     # desfeito até o estado salvo: nada a recuperar
            return None
        if self._id_recuperacao is None:
            self._id_recuperacao = recuperacao.identificador_para(self.caminho_projeto, self.projeto.obra.nome,
                                                                  self._sessao_recuperacao)
        self._marcar_presenca()
        try:
            copia = recuperacao.gravar_copia(self.projeto, v.recuperacao_pasta, self._id_recuperacao,
                                             self.caminho_projeto)
        except (OSError, ValueError) as erro:
            self.statusBar().showMessage(f"Cópia de recuperação não gravada: {erro}", 8000)
            return None
        self.statusBar().showMessage("Cópia de recuperação gravada", 3000)
        return copia

    def verificar_recuperacao(self) -> str | None:
        """Na abertura do programa: se sobraram cópias, avisa e oferece abrir. Devolve a escolha."""
        pasta = self.valores_preferencias.recuperacao_pasta
        copias = recuperacao.listar_copias(pasta, ignorar_sessoes=(self._sessao_recuperacao,))
        if not copias:
            return None
        janela = JanelaRecuperacao(copias, self)
        janela.exec()
        if janela.escolha == ABRIR and janela.copia_escolhida() is not None:
            self.abrir_copia_de_recuperacao(janela.copia_escolhida())
        elif janela.escolha == DESCARTAR:     # já confirmado na janela, com a lista das cópias
            for copia in copias:
                recuperacao.apagar_copia(pasta, copia.identificador)
        return janela.escolha

    def abrir_copia_de_recuperacao(self, copia: recuperacao.CopiaRecuperacao) -> bool:
        if not self.pode_descartar_alteracoes():
            return False
        avisos: list[str] = []
        try:
            projeto = arquivo_provisorio.abrir(copia.caminho, avisos)
        except (OSError, arquivo_provisorio.ArquivoInvalido) as erro:
            QMessageBox.critical(self, "Não foi possível abrir a cópia", f"{copia.caminho}\n\n{erro}")
            return False
        try:
            data_copia = copia.caminho.stat().st_mtime
        except OSError:
            data_copia = 0.0
        self.definir_projeto(projeto, copia.origem, avisos)
        # A cópia de origem fica intacta até salvar com sucesso; as próximas cópias desta sessão
        # têm nome próprio (nunca sobrescrevem a recuperada)
        self._copia_adotada, self._data_copia_adotada = copia, data_copia
        self.pilha_desfazer.resetClean()     # o conteúdo recuperado ainda não está no arquivo original
        self.atualizar_estado_do_projeto()
        destino = Path(copia.origem).name if copia.origem else "um arquivo novo"
        self.statusBar().showMessage(f"Cópia de recuperação aberta. Salve para gravar em {destino}.", 10000)
        return True

    def _original_mais_novo_que_a_copia(self, caminho: str) -> bool:
        c = self._copia_adotada
        if c is None or not c.origem or Path(caminho).resolve() != Path(c.origem).resolve():
            return False
        try:
            return Path(caminho).stat().st_mtime > self._data_copia_adotada
        except OSError:
            return False      # original sumiu: gravar recria, nada a perder

    def caixa_original_mais_novo(self, caminho: str) -> tuple[QMessageBox, dict]:
        from datetime import datetime
        def data(t):
            return datetime.fromtimestamp(t).strftime("%d/%m/%Y %H:%M")
        caixa = QMessageBox(QMessageBox.Icon.Warning, "Original alterado depois da cópia",
                            f"O arquivo original foi modificado depois da cópia de recuperação aberta.\n\n"
                            f"Original: {caminho}\nModificado em {data(Path(caminho).stat().st_mtime)}\n"
                            f"Cópia recuperada de {data(self._data_copia_adotada)}\n\n"
                            "Gravar por cima perde o que foi salvo no original depois da cópia. "
                            "Recomendado: Salvar como, com outro nome, e comparar.", parent=self)
        caixa.setObjectName("caixaOriginalMaisNovo")
        botoes = {"como": caixa.addButton("Salvar como…", QMessageBox.ButtonRole.AcceptRole),
                  "sobrescrever": caixa.addButton("Gravar por cima", QMessageBox.ButtonRole.DestructiveRole),
                  "cancelar": caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)}
        caixa.setDefaultButton(botoes["como"])
        caixa.setEscapeButton(botoes["cancelar"])
        return caixa, botoes

    def _perguntar_original_mais_novo(self, caminho: str) -> str:
        """"como", "sobrescrever" ou "cancelar"."""
        caixa, botoes = self.caixa_original_mais_novo(caminho)
        caixa.exec()
        return next((nome for nome, b in botoes.items() if caixa.clickedButton() is b), "cancelar")

    @staticmethod
    def _tecla_simples(atalho: str) -> bool:
        from PySide6.QtGui import QKeySequence
        sequencia = QKeySequence(atalho)
        if sequencia.isEmpty():
            return False
        return sequencia[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier

    def sugestoes_de_pesquisa(self, texto: str) -> list[str]:
        """Textos da lista de sugestões para o que foi digitado (mesma ordem do Enter)."""
        return [self.registro.texto_de_pesquisa(c) for c in self.registro.pesquisar(texto)]

    def sugerir_comandos(self, texto: str) -> None:
        sugestoes = self.sugestoes_de_pesquisa(texto)
        self.modelo_pesquisa.setStringList(sugestoes)
        if sugestoes:
            self.completador.complete()
        else:
            self.completador.popup().hide()

    def _enter_na_pesquisa(self) -> None:
        # Com a lista aberta, o Enter chega aqui antes do `activated` do completador, que executa o
        # item escolhido: executar aqui também repetiria o comando (D.3, C1).
        lista = self.completador.popup()
        if lista.isVisible() and lista.currentIndex().isValid():
            return
        self._executar_da_pesquisa(self.barra_topo.pesquisa.text())

    def _focar_pesquisa(self) -> None:
        self.barra_topo.pesquisa.setFocus()
        self.barra_topo.pesquisa.selectAll()

    def _executar_da_pesquisa(self, texto: str) -> None:
        id_comando = self._texto_para_comando.get(texto)
        if id_comando is None:
            achados = self.registro.pesquisar(texto)
            if not achados:
                self.statusBar().showMessage(f"Nenhum comando encontrado para '{texto}'", 4000)
                return
            id_comando = achados[0].id
        self.barra_topo.pesquisa.clear()
        self.registro.executar(id_comando)

    def _ao_trocar_aba(self, indice: int) -> None:
        if getattr(self, "modelador_ativo", False):
            return      # no Modelador o ambiente mostrado é "Modelador"
        self.barra_topo.ambiente.setText(self.ribbon.tabText(indice))

    def _comando_em_construcao(self, id_comando: str) -> None:
        rotulo = self.registro.obter(id_comando).rotulo
        mensagem = f"{rotulo}: comando em construção"
        self.lista_comandos.addItem(mensagem)
        self.statusBar().showMessage(mensagem, 4000)


__all__ = ["JanelaPrincipal", "ABAS"]
