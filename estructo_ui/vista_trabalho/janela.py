"""Janela da vista de trabalho (MET.20c, pedido do Eng. Rodrigo de 25/12/2026): escolher ou criar um plano em qualquer posição
e lançar nele pilares, vigas e barras de aço, como no CYPE 3D e no SCIA Engineer.

O modelo só muda pelos comandos do domínio, entregues à janela principal em `executor`; `aplicar` recebe as diferenças
de qualquer tela aberta.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
                               QTabWidget, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import conferencia_modelo as cma
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import unifilar as un
from estructo.aplicacoes import tesoura_por_pontos as tp
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.aplicacoes.solidos_prontos import SolidosProntos
from estructo.geometria import simbolo_de_solda as sb
from estructo.modelo import abertura_unica as au
from estructo.modelo import arremates_da_agua as ada
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import edicao_especial as ee
from estructo.modelo import conjunto_de_pecas as cp
from estructo.modelo import contorno_da_parede as cdp
from estructo.modelo import encosto_longarinas as el
from estructo.modelo import fechamentos as fc
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.macros_guarda_corpo import ids_dos_apoios
from estructo.unidades import formatar_numero
from estructo_ui.barra_opcoes import ligar_familia
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.inspector import Inspector
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import ajuste as aju
from estructo_ui.vista_trabalho import alcas as al
from estructo_ui.vista_trabalho import cargas as cg
from estructo_ui.vista_trabalho import chapas as ch
from estructo_ui.vista_trabalho import por_categoria as pc
from estructo_ui.vista_trabalho import enrijecer as enr
from estructo_ui.vista_trabalho import estrutura3d as m3
from estructo_ui.vista_trabalho import ligacoes as lg
from estructo_ui.vista_trabalho import ligar as lgr
from estructo_ui.vista_trabalho import macros as mc
from estructo_ui.vista_trabalho import pecas as pn
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho import soldar as sld
from estructo_ui.vista_trabalho.fita import FitaVistaTrabalho, acao_da_fita
from estructo_ui.vista_trabalho.pontas import Direta

SO_TRACAO = 2                       # valor do campo Extremos
TERCA = "Terça"
PAPEL = Qt.ItemDataRole.UserRole
INSTRUCAO = {qd.SELECIONAR: "Clique num elemento para escolher. Ctrl soma, Delete apaga.",
             qd.TIRANTE: "Marque as duas pontas do tirante. Ele só trabalha esticado: contra o vento dos dois lados, lance o X.",
             qd.BARRA: "Marque as duas pontas, ou digite a coordenada. Shift trava a 45°, Esc larga o traço.",
             qd.PLANO_2: "Plano vertical: marque dois pontos aqui ou no edifício ao lado.",
             qd.PLANO_3: "Plano inclinado: marque três pontos aqui ou no edifício ao lado. Dá para trocar de vista entre eles.",
             qd.PLANO_FACE: m3.INSTRUCAO[qd.PLANO_FACE],
             **mc.COMO,
             qd.CHAPA: "Marque dois cantos opostos da chapa. Esc larga o traço.",
             qd.CONTORNO: "Marque os vértices da chapa. Enter fecha.",
             qd.PARAFUSOS: pn.COMO[qd.PARAFUSOS]}
ALCA_PLANA = "Clique o destino da ponta, ou digite x;y, @dx;dy ou a distância. Shift trava a 45°, Esc larga."
ALCA_3D = "Clique o destino da ponta, ou digite x;y;z, @dx;dy;dz ou a distância. Shift trava em X, Y ou Z, Esc larga."
PERTO_DA_VISTA = 0.6         # m: chapa paralela à vista e mais longe que isto só aparece no quadro da posição


class JanelaVistaTrabalho(pc.ModoCategorias, sld.ModoSoldar, ch.ModoChapas, aju.ModoAjuste, enr.ModoEnrijecer, lgr.ModoLigar, al.ModoAlcas, lg.ModoLigacoes, cg.ModoCargas, m3.Modo3D, QMainWindow):
    fechada = Signal(object)
    elementoClicado = Signal(str, bool)
    menuPedido = Signal(str, QPoint)             # MET.30: botão direito numa peça
    rotulosMudaram = Signal(bool)                # MET.27
    unifilarMudou = Signal(bool)                 # IU.EX3
    conjuntoEscolhido = Signal(object)           # MET.26: os ids do conjunto inteiro, também os que esta vista não mostra

    def __init__(self, projeto, edificio, executor, pai=None, layers_de=None, conjunto=None) -> None:
        super().__init__(pai)
        self.projeto, self.edificio, self.executor = projeto, edificio, executor
        self.conjunto = conjunto if conjunto is not None else cp.ConjuntoMarcado()              # MET.26: o que está em vermelho
        self._layers_de = layers_de              # IU.LM1: edifício → layers do modelador
        self.desfazer = self.refazer = lambda: None
        self.abrir_laje_mista = lambda _pai: None                          # AS.9f: a da janela principal
        self.recusa = lambda: ""                 # o motivo que a janela principal mostrou
        self.ligacoes_do_projeto = None          # MET.29: o controle da janela principal (`ligacoes_tela`)
        self.selecao: frozenset[str] = frozenset()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Vista de trabalho: {edificio.nome}")
        self.resize(1280, 800)
        self.vistas: list[vt.VistaTrabalho] = []
        self.vista = None
        self.tipo_da_macro = ""
        self._das_aguas: frozenset[str] = frozenset()      # as terças das escolhidas
        self._aguas: list = []                             # AS.9z4: as da cobertura, com a calha ou o rufo na mão
        self._por_diferenca = False
        self.conferencia = None                            # AS.1: a janela da conferência aberta sobre esta
        self.ligacao, self.tipo_da_ligacao = None, ""                      # MET.28
        self.janela_posicao = None                                         # MET.32
        self.janela_curva = None                                           # AS.4c
        self._montar()
        self._solidos, self._depois_do_comando = SolidosProntos(), []
        self._pegas = None                       # as dos parafusos, até o modelo mudar
        self._montar_soldar()
        self._refazer = QTimer(self)
        self._refazer.setSingleShot(True)
        self._refazer.timeout.connect(self._reler_o_tocado)
        self.recarregar()
        inicial = next((v for v in self.vistas if v.grupo in (vt.EIXO, vt.ALINHAMENTO)), self.vistas[0] if self.vistas else None)
        if inicial is not None:
            self.abrir_vista(inicial)
        self.usar(qd.BARRA)

    # --- montagem -------------------------------------------------------------------------------------------------
    def _montar(self) -> None:
        grupo = QActionGroup(self)
        self.acoes: dict[str, QAction] = {}                # IU.RM2: o lugar de cada uma na ribbon está em `fita.ARRANJO`
        for nome, texto, desenho in ((qd.SELECIONAR, "Selecionar", "selecionar"), (qd.BARRA, "Lançar perfil", "barra_metalica"),
                                     (qd.TIRANTE, "Tirante flexível", "tirante_flexivel"),
                                     (qd.PLANO_2, "Plano por 2 pontos", "plano_dois_pontos"), (qd.PLANO_3, "Plano por 3 pontos", "plano_tres_pontos"),
                                     (qd.PLANO_FACE, "Plano pela face", "plano_pela_face")):
            self.acoes[nome] = acao_da_fita(self, texto, desenho, INSTRUCAO[nome], lambda n=nome: self.usar(n), grupo)
        for tipo in cj.TIPOS:                              # MET.20d
            self.acoes[tipo] = acao_da_fita(self, mc.CURTOS.get(tipo, tipo), mc.DESENHOS[tipo], f"{tipo}. {mc.COMO[tipo]}", lambda t=tipo: self.usar(t), grupo)
        self._montar_3d(grupo)
        self._acoes_das_pecas(grupo)
        self._acoes_das_copias(grupo)                      # MET.29e
        self._acoes_do_ajuste(grupo)
        self._acoes_das_chapas(grupo)
        self._acoes_das_ligacoes(grupo)
        self._acoes_das_cargas(grupo)                      # MET.35
        self.fita = FitaVistaTrabalho(self.acoes)
        self._campos_do_perfil()
        self._botoes_do_canto()
        self.setMenuWidget(self.fita)

        self.arvore = QTreeWidget(headerHidden=True, minimumWidth=210)
        self.arvore.itemClicked.connect(lambda item, _c: self._abrir_item(item))
        self.posicao = qd.PosicaoNoEdificio()
        self.posicao.noMarcado.connect(self._no_marcado)
        self.quadro_plano = qd.QuadroVista()
        self.quadro_plano.pontosMarcados.connect(self._pontos_marcados)
        self.quadro_plano.pecaClicada.connect(self._peca_clicada)
        self.quadro_plano.marcadosMudaram.connect(self._dizer_o_ponto)
        self._ligar_alcas()
        self.quadro_plano.menuPedido.connect(self.menuPedido)
        self.quadro_plano.cursorMudou.connect(lambda t: self.rotulo_cursor.setText(t))
        self.quadro_plano.rotulo_do_traco = self._rotulo_do_traco
        self.quadro_plano.previa_do_traco = self._previa_do_traco
        self.painel = mc.PainelMacro()
        self.painel.mudou.connect(self._atualizar_previa)
        self.painel.aplicar.connect(self.aplicar_macro)
        self.painel.soltar.connect(self.soltar_macro)
        self.painel.apagar.connect(self.apagar_macro)
        self.painel.abrir_croqui.connect(self.abrir_croqui)
        self.painel.largar_croqui.connect(self.largar_croqui)
        self.painel.abrir_abertura.connect(self.marcar_abertura)
        self.painel.tirar_abertura.connect(self.tirar_abertura)
        self.painel.formaDaParede.connect(self._trocar_forma_da_parede)
        self.painel.marcar_parede.connect(self.marcar_parede)
        self._abertura = ""                                # AS.6: a forma da abertura do piso mostrado a que os pontos pertencem
        self.painel.listar.connect(self.listar_chapas)
        self.painel.verificar_laje.connect(lambda: self.abrir_laje_mista(self))
        self.painel.guardarPadrao.connect(self.salvar_padrao)              # AS.11b
        self.painel.fechar.connect(lambda: (self.usar(qd.SELECIONAR), self._peca_clicada("", False)))
        self.painel.hide()
        self._montar_categorias()                          # MET.38
        self._montar_painel_da_ligacao()
        self._montar_painel_do_ajuste()
        self._montar_painel_das_chapas()
        self._montar_cargas()
        self.painel_pecas = pn.PainelPecas()               # MET.25
        self.painel_pecas.mudou.connect(self._ao_mudar_as_pecas)
        self.painel_pecas.fechar.connect(lambda: self.usar(qd.SELECIONAR))
        self.painel_pecas.hide()
        self.quadro_plano.grade_de_parafusos = self.quadro_3d.grade_de_parafusos = self._grade_de_parafusos
        self.propriedades = Inspector()                    # MET.27: o mesmo conteúdo do painel Propriedades do modelador
        self._de_propriedades = None
        self._reler = QTimer(self)
        self._reler.setSingleShot(True)
        self._reler.timeout.connect(self._ler_propriedades)
        self.macro = None                                  # a do edifício que o painel mostra; None quando ele cria uma nova

        lado = QWidget()
        coluna = QVBoxLayout(lado)
        coluna.setContentsMargins(6, 6, 6, 6)
        coluna.addWidget(self.arvore, 3)
        coluna.addLayout(self._botoes_da_vista())
        coluna.addWidget(self.posicao, 2)
        self.abas = QTabWidget(documentMode=True)
        self.abas.addTab(lado, "Vistas")
        self.abas.addTab(self.categorias, "Biblioteca")
        self.abas.setTabToolTip(1, "Ligações e escadas por categoria: escolha a figura e clique na ordem dos números.")
        centro = QWidget()
        linhas = QVBoxLayout(centro)
        linhas.setContentsMargins(0, 0, 0, 0)
        linhas.setSpacing(0)
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.quadro_plano)
        self.pilha.addWidget(self.quadro_3d)
        linhas.addWidget(self._olhares())
        self.opcoes_3d.hide()
        linhas.addWidget(self.pilha, 1)
        linhas.addWidget(self._linha_de_coordenada())
        divisao = QSplitter()
        divisao.addWidget(self.abas)
        divisao.addWidget(centro)
        direita = QWidget()
        self.lado_direito = QVBoxLayout(direita)
        self.lado_direito.setContentsMargins(0, 0, 0, 0)
        for painel in (self.propriedades, self.painel, self.painel_ligacao, self.painel_ajuste, self.painel_chapas, self.painel_cargas, self.painel_nos, self.painel_pecas):
            self.lado_direito.addWidget(painel, 1)
        divisao.addWidget(direita)
        divisao.setStretchFactor(1, 1)
        divisao.setSizes([290, 990, 340])
        self.setCentralWidget(divisao)
        self.quadro_plano.campo_da_coordenada = self.quadro_3d.campo_da_coordenada = self.coordenada
        self.rotulo_cursor = QLabel("")
        self.statusBar().addPermanentWidget(self.rotulo_cursor)
        for tecla, funcao in (("Esc", self._esc), ("Delete", self.apagar_escolhidos), ("Ctrl+Z", lambda: self.desfazer()),
                              ("Ctrl+Y", lambda: self.refazer()), ("F", lambda: self.quadro.enquadrar()), ("PgUp", lambda: self.ir_para_vizinha(1)),
                              ("PgDown", lambda: self.ir_para_vizinha(-1))):
            QShortcut(QKeySequence(tecla), self, activated=funcao)

    def _acoes_das_pecas(self, grupo) -> None:
        """MET.25: chapas, parafusos e a solda das peças em conjuntos."""
        for nome, desenho in ((qd.CHAPA, "chapa_metalica"), (qd.CONTORNO, "chapa_contorno"), (qd.PARAFUSOS, "parafusos")):
            self.acoes[nome] = acao_da_fita(self, pn.TITULOS[nome], desenho, pn.COMO[nome], lambda n=nome: self.usar(n), grupo)
        for nome, texto, desenho, dica, funcao in (
                ("soldar", "Soldar", "soldar_pecas", "Une as peças num conjunto de fábrica, numa peça composta ou com solda de obra. O conjunto fica marcado com um + no centro de gravidade.", self.soldar_escolhidas),
                ("separar", "Separar", "separar_pecas", "Desfaz as soldas das peças escolhidas. As peças ficam no lugar.", self.separar_escolhidas),
                ("guardar_montada", "Guardar ligação", "guardar_ligacao",             # AS.3b
                 "Guarda na biblioteca do escritório a ligação montada à mão: a chapa escolhida, com os parafusos, as soldas e as chapas presas nela.",
                 self.guardar_montada),
                ("posicao", "Posição", "posicao_perfil",               # MET.32
                 "Põe o perfil ao lado, acima ou abaixo da linha, gira, desloca, avança as pontas e encosta noutra peça.", self.abrir_posicao),
                ("curvar", "Curvar", "curvar_perfil",                  # AS.4c
                 "Curva a barra pela flecha ou pelo raio, com as pontas no lugar, e endireita de volta.", self.abrir_curva),
                ("conjuntos", "Peças e conjuntos", "pecas_conjuntos", "Marcas, quantidades e pesos do que sai da fábrica, e as soldas.", self.abrir_pecas_e_conjuntos),
                ("listas", "Listas e lotes", "listas_aco", "Busca por propriedade, peso e centro de gravidade, lote e fase, e a lista de material em planilha.",
                 self.abrir_listas_do_aco),            # AS.8
                ("conferir", "Conferir modelo", "conferir_modelo_aco", "Procura choques, peças repetidas ou soltas e parafusos que não se montam.",
                 self.abrir_conferencia),
                # MET.26
                ("selecionar_conjunto", "Selecionar conjunto", "selecionar_conjunto",
                 "Marca em vermelho todas as peças soldadas à escolhida, com os parafusos delas.", self.selecionar_conjunto),
                ("isolar_conjunto", "Isolar", "isolar", "Deixa só o conjunto da peça escolhida à vista.", self.isolar_conjunto),
                ("ocultar_conjunto", "Ocultar", "sel_ocultar", "Oculta o conjunto da peça escolhida.", self.ocultar_conjunto),
                ("reexibir_pecas", "Reexibir", "mostrar_tudo", "Traz de volta as peças ocultas ou isoladas.", self.reexibir_pecas)):
            self.acoes[nome] = acao_da_fita(self, texto, desenho, dica, funcao)

    def _mostrar_rotulos(self, ligado: bool) -> None:
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.mostrar_rotulos = ligado
            quadro.update()
        self.rotulosMudaram.emit(ligado)

    def _mostrar_unifilar(self, ligado: bool) -> None:
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.unifilar = ligado
        self.solda_escolhida = None
        self._mostrar(so_layers=True)                      # as ligações saem ou voltam
        self._mostrar_alcas()
        self.quadro.update()
        self.unifilarMudou.emit(ligado)

    def _campos_do_perfil(self) -> None:
        """A série, o perfil e os extremos das próximas peças, ao lado de «Lançar perfil»."""
        padrao = ba.PADRAO["modelagem.viga"]
        self.campos = {"familia": CampoEscolha([(f, f) for f in ba.familias(de_barra=True)], ba.familia_de(padrao)),
                       "perfil": CampoEscolha([(n, n) for n in ba.da_familia(ba.familia_de(padrao), padrao)], padrao),
                       "modo": CampoEscolha([("Automático", av.AUTOMATICO), ("Só barra", av.SO_BARRA)], av.AUTOMATICO),
                       "funcao": CampoEscolha([(f, f) for f in bm.FUNCOES], bm.FUNCOES[0]),
                       "extremos": CampoEscolha([("Engastados", 0), ("Articulados", 1), ("Só à tração (flexível)", SO_TRACAO)], 0),
                       "angulo": CampoNumerico("angulo", 0.0, casas=1)}
        ligar_familia(self.campos)
        self.campos["perfil"].setMinimumWidth(150)
        self.campos["angulo"].setFixedWidth(90)
        self.campos["modo"].setToolTip("Automático: o traço de prumo entre dois pavimentos vira pilar, o que corre na cota de um "
                                       "pavimento vira viga, e o resto vira barra. A dupla cantoneira, os dois U e o I de altura variável são sempre barra. Só barra: tudo vira barra.")
        self.campos["extremos"].setToolTip("Das barras. Vigas e pilares se articulam no modelador. Só à tração: articulada, e afrouxa quando "
                                           "seria comprimida; a função passa a Contraventamento. A barra redonda e o cabo de aço são sempre assim.")
        self.campos["angulo"].setToolTip("Giro da seção em torno do eixo. A terça lançada na água do telhado já nasce perpendicular a ela.")
        self.acao_medidas = QToolButton(text="Medidas…", toolTip="Alturas no início e no fim, mesa e espessuras do I de altura variável")      # AS.4b
        self.acao_medidas.clicked.connect(self.editar_medidas)
        self.campos["perfil"].escolhaAlterada.connect(self._mostrar_medidas)
        self.campos["perfil"].escolhaAlterada.connect(self._mostrar_extremos)
        self._antes_do_tirante: dict | None = None
        self._mostrar_medidas()
        self.botao_aplicar = QToolButton(text="Aplicar aos escolhidos", enabled=False,
                                         toolTip="Leva a série e o perfil acima aos elementos escolhidos; nas barras, também a "
                                                 "função, os extremos e o giro.")
        self.botao_aplicar.clicked.connect(self.aplicar_aos_escolhidos)
        def juntos(*campos) -> QWidget:
            caixa = QWidget()
            linha = QHBoxLayout(caixa)
            linha.setContentsMargins(0, 0, 0, 0)
            for campo in campos:
                linha.addWidget(campo)
            return caixa
        c = self.campos
        self.fita.por_campos("Lançar", "Perfil das próximas peças", ((("Série", c["familia"]), ("Função", c["funcao"])),
                                                                     (("Perfil", juntos(c["perfil"], self.acao_medidas)), ("Extremos", c["extremos"])),
                                                                     (("Criar", c["modo"]), ("Giro", juntos(c["angulo"], self.botao_aplicar)))))

    def _botoes_do_canto(self) -> None:
        self.acao_rotulos = QAction(icone("tag"), "Rótulos", self, checkable=True, checked=True,
                                    toolTip="Mostra ou oculta o nome e o perfil ao lado das peças. As propriedades da peça clicada aparecem no "
                                            "painel à direita.")            # MET.27
        self.acao_rotulos.toggled.connect(self._mostrar_rotulos)
        rotulos = QToolButton()
        rotulos.setDefaultAction(self.acao_rotulos)
        rotulos.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.acao_unifilar = QAction(icone("estilo_3d_unifilar"), "Unifilar", self, checkable=True,
                                     toolTip="Mostra cada barra só pela linha dela, na cor do layer, com os nós, as cargas e o tipo de apoio. As ligações não aparecem.")
        self.acao_unifilar.toggled.connect(self._mostrar_unifilar)
        unifilar = QToolButton()
        unifilar.setDefaultAction(self.acao_unifilar)
        unifilar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        from estructo_ui.edicao_especial_tela import EdicaoEspecial      # IU.TM2
        self.especial = EdicaoEspecial(self, lambda: self.edificio, lambda: sorted(self.selecao), self.executor, self.avisar)
        self.botao_editar = QToolButton(text="Editar peças", enabled=False, popupMode=QToolButton.ToolButtonPopupMode.InstantPopup,
                                        toolTip="Dividir, unir, ajustar a ponta e copiar para outros pavimentos")
        self.botao_editar.setMenu(self.especial.menu_das_barras(self.botao_editar))
        botoes = [self.botao_editar, unifilar, rotulos]
        for texto, desenho, funcao in (("Desfazer (Ctrl+Z)", "desfazer", lambda: self.desfazer()), ("Refazer (Ctrl+Y)", "refazer", lambda: self.refazer()),
                                       ("Enquadrar (F)", "enquadrar", lambda: self.quadro.enquadrar())):
            botoes.append(QToolButton(icon=icone(desenho), toolTip=texto))
            botoes[-1].clicked.connect(funcao)
        self.fita.por_no_canto(botoes)

    def _mostrar_medidas(self, _valor=None) -> None:
        com_medidas = self.campos["familia"].valor() in ba.COM_MEDIDAS
        self.acao_medidas.setVisible(com_medidas)
        self.campos["perfil"].setMinimumWidth(200 if com_medidas else 150)

    def editar_medidas(self) -> None:
        from estructo_ui.janelas.perfil_variavel import JanelaPerfilVariavel
        janela = JanelaPerfilVariavel(self.campos["perfil"].valor(), self)
        if janela.exec():
            self.definir_perfil(janela.nome())

    def definir_perfil(self, nome: str) -> None:
        """O perfil das próximas peças."""
        self._mostrar_perfil(nome)
        self.campos["perfil"].escolhaAlterada.emit(nome)

    def _mostrar_extremos(self, _nome=None) -> None:
        """MET.39: a barra redonda e o cabo só trabalham à tração; os extremos e a função dizem isso antes do lançamento."""
        flexivel = pf.flexivel(self.campos["perfil"].valor())
        if flexivel:
            self.campos["extremos"].definir_valor(SO_TRACAO)
            if self.campos["funcao"].valor() not in bm.FLEXIVEIS:
                self.campos["funcao"].definir_valor(bm.PASSAM[0])
        self.campos["extremos"].setEnabled(not flexivel)

    def _preparar_tirante(self) -> None:
        """Os campos do próximo lançamento passam aos do tirante; `_largar_tirante` devolve os de antes."""
        if not pf.flexivel(self.campos["perfil"].valor()):
            self._antes_do_tirante = {c: campo.valor() for c, campo in self.campos.items()}
            self._mostrar_perfil(ba.PADRAO_DO_TIRANTE)
            self.campos["angulo"].definir_valor(0.0)

    def _largar_tirante(self) -> None:
        antes, self._antes_do_tirante = self._antes_do_tirante, None
        if antes is not None and pf.flexivel(self.campos["perfil"].valor()):
            self._mostrar_perfil(antes["perfil"])
            for c in ("modo", "funcao", "extremos", "angulo"):
                self.campos[c].definir_valor(antes[c])

    def _mostrar_perfil(self, nome: str) -> None:
        familia = ba.familia_de(nome)
        self.campos["familia"].trocar_opcoes([(f, f) for f in ba.familias(familia, de_barra=True)], familia)
        self.campos["perfil"].trocar_opcoes([(n, n) for n in ba.opcoes_da_familia(familia, nome)], nome)
        self._mostrar_medidas()
        self._mostrar_extremos()

    def _botoes_da_vista(self) -> QHBoxLayout:
        linha = QHBoxLayout()
        self.botoes: dict[str, QToolButton] = {}
        for nome, desenho, dica, funcao in (("anterior", "seta_baixo", "Vista paralela mais para dentro (Page Down)", lambda: self.ir_para_vizinha(-1)),
                                            ("proxima", "seta_cima", "Vista paralela mais para fora (Page Up)", lambda: self.ir_para_vizinha(1)),
                                            ("paralela", "", "Cria a vista paralela a uma distância", self.criar_paralela),
                                            ("renomear", "", "Renomeia a vista criada", self.renomear_vista),
                                            ("apagar", "apagar", "Apaga a vista criada", self.apagar_vista)):
            botao = QToolButton(toolTip=dica)
            if desenho:
                botao.setIcon(icone(desenho))
            else:
                botao.setText({"paralela": "Paralela", "renomear": "Renomear"}[nome])
            botao.clicked.connect(funcao)
            linha.addWidget(botao)
            self.botoes[nome] = botao
        linha.addStretch(1)
        return linha

    def _linha_de_coordenada(self) -> QWidget:
        caixa = QWidget()
        linha = QHBoxLayout(caixa)
        linha.setContentsMargins(8, 4, 8, 4)
        self.rotulo_instrucao = QLabel("", wordWrap=True)
        self.rotulo_instrucao.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)      # instrução longa não alarga a janela
        self.coordenada = QLineEdit(placeholderText="x;y   ou   @dx;dy   ou   L<ângulo   ou   L", minimumWidth=210, maximumWidth=260)
        self.coordenada.setToolTip("Na vista, em metros: x;y (nas vistas de pé, y é a cota), @dx;dy a partir do último ponto, "
                                   "comprimento<ângulo, ou só o comprimento na direção do cursor. Três valores, x;y;z, são do edifício.")
        self.coordenada.returnPressed.connect(self._ponto_digitado)
        self.divisoes = QSpinBox(minimum=1, maximum=20, value=2, toolTip="Em quantas partes a captura divide cada barra")
        self.divisoes.valueChanged.connect(lambda _v: self._mostrar())
        self.caixa_fora = QCheckBox("Ver fora do plano", toolTip="Mostra também as peças que estão fora do plano da vista")
        self.caixa_fora.toggled.connect(self._mostrar_fora)
        linha.addWidget(self.rotulo_instrucao, 1)
        linha.addWidget(self.caixa_fora)
        self._presas: dict[str, bool] = {}                 # id da vista → a caixa ligada ou não
        self.caixa_no_plano = QCheckBox("Prender no plano")
        self.caixa_no_plano.setToolTip("O que se marca fica no plano da vista. Um nó um pouco fora dele vale pela projeção.")
        self.caixa_no_plano.toggled.connect(self._prender_no_plano)
        linha.addWidget(self.caixa_no_plano)
        self._dica_plana = (self.coordenada.placeholderText(), self.coordenada.toolTip())
        linha.addWidget(QLabel("Dividir em"))
        linha.addWidget(self.divisoes)
        linha.addWidget(QLabel("Coordenada (m)"))
        linha.addWidget(self.coordenada)
        return caixa

    # --- vistas ---------------------------------------------------------------------------------------------------
    def recarregar(self) -> None:
        """As vistas e o desenho pelo modelo de agora, lido por inteiro."""
        self._solidos.esquecer()
        self._pegas = None
        self._reler_o_tocado()

    def _reler_o_tocado(self) -> None:
        """O mesmo, com os sólidos só do que as diferenças tocaram (MT.1)."""
        self.quadro_3d.centro_de_gravidade = None
        if self.conferencia is not None and not self._por_diferenca:
            self.conferencia.edificio = self.edificio
            self.conferencia.velho.show()                  # a janela Edifício troca tudo, sem dizer o quê
        self._por_diferenca = False
        self.vistas = vt.prontas(self.edificio)
        atual = next((v for v in self.vistas if self.vista is not None and v.id == self.vista.id), None)
        self.arvore.clear()
        self.item_3d = QTreeWidgetItem(["Estrutura 3D"])
        self.item_3d.setData(0, PAPEL, m3.EM_3D)
        self.item_3d.setIcon(0, icone("vista_iso"))
        self.arvore.addTopLevelItem(self.item_3d)
        for grupo in vt.GRUPOS:
            do_grupo = [v for v in self.vistas if v.grupo == grupo]
            if not do_grupo:
                continue
            pai = QTreeWidgetItem([grupo])
            pai.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.arvore.addTopLevelItem(pai)
            for v in reversed(do_grupo) if grupo == vt.PLANTA else do_grupo:
                item = QTreeWidgetItem([v.nome])
                item.setData(0, PAPEL, v)
                pai.addChild(item)
            pai.setExpanded(True)
        if chapas := [c for c in self.edificio.conjuntos_metalicos if c.tipo in (*cj.SEM_BARRAS, *cj.DE_AGUA)]:       # AS.9a
            pai = QTreeWidgetItem(["Telhas e painéis"])
            pai.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.arvore.addTopLevelItem(pai)
            for c in chapas:
                item = QTreeWidgetItem([f"{c.nome}: {c.parametros.get('produto', c.tipo.lower())}"])
                item.setIcon(0, icone(mc.DESENHOS[c.tipo]))
                item.setToolTip(0, "Abre os valores desta macro")
                item.setData(0, PAPEL, c)
                pai.addChild(item)
            pai.setExpanded(True)
        if vaos := [c for c in self.edificio.conjuntos_metalicos if c.tipo == cj.VAZAR]:       # AS.9s: o vão sem barra não se escolhe no desenho
            pai = QTreeWidgetItem(["Vãos no piso"])
            pai.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.arvore.addTopLevelItem(pai)
            for c in vaos:
                item = QTreeWidgetItem([c.nome])
                item.setIcon(0, icone(mc.DESENHOS[c.tipo]))
                item.setToolTip(0, "Abre os valores desta macro")
                item.setData(0, PAPEL, c)
                pai.addChild(item)
            pai.setExpanded(True)
        if atual is not None:
            self.vista = atual
        elif self.vista is not None and self.vista.grupo != vt.PLANTA and self.vistas:
            self.vista = self.vistas[0]                    # a vista aberta deixou de existir
            self._caixa_da_vista()
        self._mostrar()
        depois, self._depois_do_comando = self._depois_do_comando, []
        for fazer in depois:
            self.quadro.depois_de_pintar(fazer)

    def _abrir_item(self, item) -> None:
        dado = item.data(0, PAPEL)
        if dado == m3.EM_3D:
            self.abrir_3d()
        elif isinstance(dado, cj.ConjuntoMetalico):
            self.abrir_macro(dado.id)
        elif dado is not None:
            self.abrir_vista(dado)

    def abrir_vista(self, vista) -> None:
        self.vista = vista
        if self.em_3d:
            self._trocar_quadro(False)
        self._caixa_da_vista()
        if self.macro is None and self.tipo_da_macro and not self.quadro.marcados and self.modelo is None:
            self.painel.guardados[self.tipo_da_macro] = self.painel.valores()
            if self.tipo_da_macro in mc.DE_ABERTURA:
                self.tipo_da_macro = au.da_vista(self.edificio, vista)
            self._sugerir_repeticao()
            self.painel.abrir(self.tipo_da_macro)
        self._mostrar(enquadrar=True)
        self._altura_da_escada()
        self._dizer_o_ponto()
        self._dizer_o_apoio()

    def _mostrar(self, enquadrar: bool = False, so_layers: bool = False) -> None:
        if not so_layers:
            self._lida = None
        das_macros = {i for c in self.edificio.conjuntos_metalicos if c.tipo in (cj.TESOURA, cj.PILAR, cj.CORRENTES, cj.FECHAMENTO, cj.MAOS, cj.ABERTURA, cj.ABRIR, cj.VAZAR,
                                                                                       cj.ESCADA, cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.GUARDA_CORPO, cj.MARINHEIRO,
                                                                                       cj.HELICOIDAL, cj.PISO)
                      for i in c.barras.values()}
        dos_vaos = {i for c in self.edificio.conjuntos_metalicos if c.tipo == cj.VAZAR for i in c.barras.values()}
        self.quadro_plano.sem_nome = self.quadro_3d.sem_nome = {b.id for b in self.edificio.barras_metalicas if b.id in das_macros and
                                                                (b.funcao in ("Montante", "Diagonal", bm.CORRENTE, bm.MAO, bm.OMBREIRA, bm.BARROTE,
                                                                             bm.TRAVESSA_DE_ESCADA, *bm.FORA_DO_PORTICO) or b.funcao == bm.REQUADRO and b.id in dos_vaos)}
        if not self.em_3d:
            self._pintar()
        self._retas = {}
        self._reler_simbolos()
        self._reler_ligacao()
        if self.em_3d:
            self._mostrar_3d(enquadrar)
            self._reler_a_macro()
            self._reler_ajuste()
            return
        if self.vista is None:
            return
        self.quadro_plano.apoios = self._apoios_no_plano()
        self.quadro.vaos = au.contornos(self.edificio, self.vista)
        self.quadro.definir_conteudo(av.conteudo(self.edificio, self.vista, self.divisoes.value(), mostra=self._mostra(),
                                                solidos=self._solidos.ler(self.edificio)), enquadrar)
        self.posicao.definir([p.peca for p in self.quadro.conteudo.pecas], self.vista)
        self._reler_a_macro()
        criada = self.vista.grupo == vt.SALVA
        self.botoes["renomear"].setEnabled(criada)
        self.botoes["apagar"].setEnabled(criada)
        for nome, passo in (("anterior", -1), ("proxima", 1)):
            self.botoes[nome].setEnabled(vt.vizinha(self.vistas, self.vista, passo) is not None)
        for i in range(self.arvore.topLevelItemCount()):
            pai = self.arvore.topLevelItem(i)
            for k in range(pai.childCount()):
                if pai.child(k).data(0, PAPEL).id == self.vista.id:
                    self.arvore.setCurrentItem(pai.child(k))
        self.definir_selecao(self.selecao)
        if self.modelo is not None and self.quadro.ferramenta == qd.MACRO_NAS_BARRAS:      # AS.11b3: a peça escolhida pode ter saído do modelo
            self._atualizar_previa()
        self._reler_ajuste()

    def _reler_a_macro(self) -> None:
        """A do painel, desfeita, refeita ou mudada noutra tela. A tesoura ainda não criada só refaz a prévia."""
        if self.macro is not None:
            macro = next((c for c in self.edificio.conjuntos_metalicos if c.id == self.macro.id), None)
            if macro is None or (macro.parametros, macro.pontos, macro.croqui) != self._mostrados:
                self._mostrar_macro(macro)
            else:
                self.macro = macro
        elif self.apoios:
            self._atualizar_previa()

    def _apoios_no_plano(self) -> list[tuple[tuple[float, float], str]]:
        """IU.EX3: os do unifilar que estão nesta vista."""
        if not self.quadro_plano.unifilar or self.layers is not None and not self.layers.ligado("nos"):
            return []
        e = e3.so_o_que_aparece(e3.estrutura(self.edificio, com_perfis=False), self._mostra())
        de_aco = {x.peca.id for x in e.pecas if x.peca.barra_de_aco}
        lugares = [(self.vista.no_plano(ponto), vinculo) for ponto, vinculo, pecas in un.apoios(e) if not pecas or pecas & de_aco]
        return [((x, y), vinculo) for (x, y, d), vinculo in lugares if abs(d) <= av.PROFUNDIDADE]

    def _mostrar_fora(self, ligado: bool) -> None:
        self.quadro_plano.mostrar_fora = ligado
        self.quadro_plano.update()

    def _prender_no_plano(self, ligado: bool) -> None:
        self.quadro_plano.preso_no_plano = ligado
        if self.vista is not None:
            self._presas[self.vista.id] = ligado

    def _caixa_da_vista(self) -> None:
        """AS.9z: ligada no plano que o usuário criou; nas vistas prontas vale o nó do pilar. A escolha feita numa vista fica com ela."""
        self.caixa_no_plano.setChecked(self._presas.get(self.vista.id, self.vista.grupo == vt.SALVA))

    def ir_para_vizinha(self, passo: int) -> None:
        v = vt.vizinha(self.vistas, self.vista, passo) if self.vista is not None and not self.em_3d else None
        if v is not None:
            self.abrir_vista(v)

    def _criar_vista(self, vista) -> None:
        usados = {v.nome.casefold() for v in self.edificio.vistas_trabalho}
        nome, k = vista.nome or "Plano 1", 1
        while nome.casefold() in usados:
            k += 1
            nome = f"{vista.nome or 'Plano'} ({k})" if vista.nome else f"Plano {k}"
        nova = replace(vista, nome=nome, grupo=vt.SALVA)
        if self.executor(cm.criar(self.edificio, nova)):
            self.recarregar()
            self.abrir_vista(next(v for v in self.vistas if v.id == nova.id))
            self.avisar(f"{nome} criado. A vista fica no projeto.")

    def criar_paralela(self) -> None:
        d, ok = QInputDialog.getDouble(self, "Vista paralela", "Distância (m), positiva para quem olha a vista:", 1.0, -1000.0, 1000.0, 3)
        if ok and abs(d) > 1e-6:
            self._criar_vista(replace(self.vista.paralela(d), nome=f"{self.vista.nome} {'+' if d > 0 else '−'} {formatar_numero(abs(d), 2)} m"))

    def renomear_vista(self) -> None:
        nome, ok = QInputDialog.getText(self, "Renomear vista", "Nome:", text=self.vista.nome)
        if ok and nome.strip() and nome.strip() != self.vista.nome:
            if any(v.nome.casefold() == nome.strip().casefold() for v in self.edificio.vistas_trabalho if v.id != self.vista.id):
                self.avisar(f"Já existe a vista {nome.strip()}.")
            elif self.executor(cm.alterar(self.edificio, self.vista.id, nome=nome.strip())):
                self.recarregar()

    def apagar_vista(self) -> None:
        if self.executor(cm.apagar(self.edificio, [self.vista.id])):
            self.recarregar()

    # --- ferramentas ----------------------------------------------------------------------------------------------
    def usar(self, ferramenta: str) -> None:
        """`ferramenta`: uma do quadro ou o tipo de uma macro. As que só valem no plano ou no 3D trocam de vista."""
        self._largar_soldar()
        self._largar_ligacao()
        self._largar_carga()
        if ferramenta == qd.TIRANTE:
            self._preparar_tirante()
            self._usar(qd.BARRA)
            self.acoes[qd.TIRANTE].setChecked(True)
            self.rotulo_instrucao.setText(INSTRUCAO[qd.TIRANTE])
            return
        if ferramenta == qd.BARRA:
            self._largar_tirante()
        self._usar(ferramenta)

    def _usar(self, ferramenta: str) -> None:
        self._largar_ajuste()
        self._largar_apoios()
        self._antes_dos_apoios = ()
        if self.em_3d and self.macro is not None:
            self.quadro_3d.previa = []
        if ferramenta in cg.DE_CARGA:
            self._usar_carga(ferramenta)
            return
        if ferramenta in (*aju.FERRAMENTAS, *ch.FERRAMENTAS):
            self._usar_ajuste(ferramenta)
            return
        if ferramenta in ct.POR_ID or ferramenta.startswith(ct.DO_USUARIO):       # MET.38
            self._usar_modelo(ferramenta)
            return
        if ferramenta in lgm.TIPOS:
            self._usar_ligacao(ferramenta)
            return
        macro, self._abertura = ferramenta in cj.TIPOS, ""
        if ferramenta in (cj.PISO, *cj.DE_AGUA) and self.vista is not None and self.vista.vertical:                 # só se marca na planta
            self._ir_para_a_planta()
        if ferramenta == lgr.LIGAR:
            self.ligar_pecas()
            return
        if ferramenta in m3.SO_3D and not self.em_3d:
            self.acoes[ferramenta].setChecked(True)
            self.abrir_3d()
            return
        if self.em_3d and (macro and ferramenta not in m3.MACROS or ferramenta in (qd.CHAPA, qd.CONTORNO)) and self.vista is not None:
            self.acoes[ferramenta].setChecked(True)
            self.abrir_vista(self.vista)
            if self.quadro.ferramenta == ferramenta or self.tipo_da_macro == ferramenta:
                return
        self.quadro.definir_ferramenta((qd.MACRO_NAS_BARRAS if ferramenta in cj.POR_BARRAS else qd.MACRO) if macro else ferramenta)
        self.quadro.marcados = []
        self.macro = None
        tipo = au.da_vista(self.edificio, self.vista) if ferramenta == cj.ABERTURA else ferramenta
        self.tipo_da_macro = tipo if macro else ""
        self.painel.setVisible(macro and not self.em_3d)         # no 3D, só depois dos dois apoios (MET.44)
        self.painel_pecas.setVisible(ferramenta in qd.DE_PECAS and (not self.em_3d or ferramenta == qd.PARAFUSOS))
        if ferramenta in qd.DE_PECAS:
            self.painel_pecas.abrir(ferramenta, self.em_3d)
        self._mostrar_ou_nao_propriedades()
        self._dica_da_coordenada(ferramenta)
        if self.em_3d:
            self.quadro.definir_ferramenta(qd.MACRO if macro else ferramenta)
            if macro:
                self.painel.abrir(tipo)
                self.quadro_3d.nos_escolhidos = []
                self.definir_selecao(())
            self.acoes[ferramenta].setChecked(True)
            self.rotulo_instrucao.setText(m3.INSTRUCAO[ferramenta])
            self._ao_mudar_as_pecas()
            self._direta_pela_selecao()
            return
        if macro:
            self._sugerir_repeticao()
            self.painel.abrir(tipo)
            self._das_aguas = frozenset()
            self.definir_selecao(self._barras_de_apoio(self.selecao) if ferramenta in cj.POR_BARRAS else ())
        self._atualizar_previa()
        self.acoes[ferramenta].setChecked(True)
        self.posicao.marcando = ferramenta in (qd.PLANO_2, qd.PLANO_3)
        self.posicao.marcados = self.quadro.marcados
        self.posicao.update()
        self.rotulo_instrucao.setText(INSTRUCAO[ferramenta])
        if ferramenta == qd.PARAFUSOS:
            self._ao_mudar_as_pecas()
        if ferramenta == cj.FECHAMENTO or tipo in mc.DE_ABERTURA:
            self._trocar_forma_da_parede()
        self._direta_pela_selecao()

    def _instrucao_de_escolher(self) -> str:
        return (m3.INSTRUCAO if self.em_3d else INSTRUCAO)[qd.SELECIONAR]

    # --- macros (MET.20d) -----------------------------------------------------------------------------------------
    def _nova_macro(self, pontos=()):
        """A macro dos valores do painel, nos pontos dados ou sobre as barras escolhidas."""
        tipo, v = self.tipo_da_macro, self.vista
        if self.em_3d and tipo == cj.TESOURA:
            return tp.macro(self.edificio, *pontos, self.painel.valores())
        if tipo == cj.FECHAMENTO:
            return el.pelo_plano(self.edificio, cj.ConjuntoMetalico(cj.proximo_nome(self.edificio, tipo), tipo, self._da_parede(pontos), v.u, v.normal, [], self.painel.valores()))
        if tipo in mc.DE_ABERTURA:
            return self._nova_abertura(tipo, pontos)
        if tipo in cj.POR_CANTOS and len(pontos) == 2:
            pontos = cj.painel_da_vista(v, *pontos)
        elif tipo == cj.TESOURA and len(pontos) == 2 and v.no_plano(pontos[0])[0] > v.no_plano(pontos[1])[0]:
            pontos = pontos[::-1] if self.painel.valores()["contorno"] != cj.UMA_AGUA else pontos          # a uma água sobe para o segundo
        valores = self.painel.valores()
        if tipo in (cj.MARINHEIRO, cj.HELICOIDAL, cj.ESCADA_LU) and len(pontos) == 2 and abs(pontos[1][2] - pontos[0][2]) < 0.01:
            valores["subida"] = cj.PELA_ALTURA                                     # e os pontos ficam na ordem: a face, ou o centro, e o lado de quem sobe; ou o pé e o rumo
        if tipo in (cj.ESCADA, cj.ESCADA_CENTRAL) and len(pontos) == 2:
            pontos = sorted(pontos, key=lambda p: round(p[2], 3))
            if pontos[1][2] - pontos[0][2] < 0.01:                                 # na planta a altura vem do painel
                valores["subida"] = cj.PELA_ALTURA
        base = sorted(self._das_aguas if tipo in cj.DE_AGUA else self.selecao) if tipo in cj.POR_BARRAS else []
        if tipo == cj.GUARDA_CORPO and (piso := self._piso_de(base)) is not None:
            base = [piso.id]
        return cj.ConjuntoMetalico(cj.proximo_nome(self.edificio, tipo), tipo, [tuple(p) for p in pontos], v.u, v.normal, base, valores)

    def _piso_de(self, ids):
        """AS.6d: o piso metálico de que uma das peças escolhidas faz parte, ou None. A barra do requadro conta como viga."""
        return next((c for c in self.edificio.conjuntos_metalicos if c.tipo == cj.PISO and set(ids).intersection(c.criadas.values())), None)

    def _sugerir_repeticao(self) -> None:
        """A tesoura vai para todos os pórticos iguais ao da vista; o contraventamento sai com o afastamento do alinhamento seguinte."""
        achado = cj.porticos_paralelos(self.vista, self.edificio.pilares) if self.vista is not None else None
        if achado is not None and self.tipo_da_macro not in (cj.AREA, cj.PISO) and self.tipo_da_macro in (cj.TESOURA, *cj.POR_CANTOS):
            guardados = self.painel.guardados[self.tipo_da_macro]
            guardados["afastamento"] = achado[1]
            if self.tipo_da_macro == cj.TESOURA:
                guardados["quantidade"] = achado[0]

    def _barras_de(self, conjunto):
        return cj.gerar(conjunto, self.edificio.barras_metalicas, **cj.entorno(self.edificio))

    def _previa_de(self, conjunto) -> list:
        try:
            if conjunto.tipo in cj.SEM_BARRAS:
                return self._linhas_das_chapas(fc.paginar(self.edificio, conjunto))[0]
            if conjunto.tipo == cj.VAZAR:
                return self._linhas_do_vao(conjunto, [(b.inicio, b.fim) for b in self._barras_de(conjunto).values()])
            return self._tracos(self._barras_de(conjunto))
        except cj.ConjuntoInvalido:
            return []

    def _linhas_das_chapas(self, p) -> tuple[list, list]:
        """Contornos das chapas: os do plano da vista e todos. A outra parede, ou o outro piso, não se mistura com a da vista."""
        linhas, no_plano = [], []
        for c in p.chapas:
            pts = [tuple(q) for q in p.faces[c.face].no_espaco(*zip(*c.contorno), [0.0] * len(c.contorno)).tolist()]
            lados = list(zip(pts, [*pts[1:], pts[0]]))
            linhas += lados
            distancias = [self.vista.no_plano(q)[2] for q in pts] if self.vista is not None else [0.0]
            if max(distancias) - min(distancias) > 0.01 or abs(distancias[0]) <= PERTO_DA_VISTA:
                no_plano += lados
        return no_plano, linhas

    @staticmethod
    def _tracos(feitas) -> list:
        """As pontas das barras (a curva, em trechos) ou, no piso, que não tem nenhuma, o contorno das peças dele."""
        if feitas.feito is None or feitas and not any(c.grade or c.xadrez for c in feitas.feito.chapas.values()):
            return [(b.inicio, b.fim) for b in cj.em_retas(feitas.values())]
        return [(c.ponto(*a), c.ponto(*b)) for c in feitas.feito.chapas.values() if c.grade or c.xadrez for a, b in zip(c.contorno, (*c.contorno[1:], c.contorno[0]))]

    def _previa_do_traco(self, a, b) -> list:
        if self._abertura:
            q = cj.circulo(a, b) if self._abertura == cj.CIRCULAR else cj.painel_da_vista(self.vista, a, b)
            return list(zip(q, (*q[1:], q[0])))
        if self.tipo_da_macro in mc.DE_ABERTURA:
            q = cj.painel_da_vista(self.vista, a, b)
            try:
                nova = self._nova_macro([a, b])
                previa = self._previa_de(nova) if nova.tipo != cj.PISO else []
            except cj.ConjuntoInvalido:
                previa = []
            return previa or list(zip(q, (*q[1:], q[0])))
        return self._previa_de(self._nova_macro([a, b]))

    @staticmethod
    def _linhas_do_vao(conjunto, barras) -> list:
        from estructo.modelo import aberturas_piso as ap
        from estructo.modelo import bordas_dos_vaos as bv
        return [*barras, *(lado for _r, _n, q in ap.cantos(conjunto) for lado in (*zip(q, [*q[1:], q[0]]), (q[0], q[2]), (q[1], q[3]), *bv.tracos(q, conjunto.parametros)))]

    def _na_borda_da_cobertura(self, conjunto) -> tuple[list, str]:
        """AS.9u5: (uma linha ao lado de cada borda com parede ou guarda-corpo, o que há nelas)."""
        from estructo.modelo import aberturas_cobertura as ac
        from estructo.modelo import bordas_dos_vaos as bv
        if not bv.tem(conjunto.parametros):
            return [], ""
        edificio = copy.copy(self.edificio)
        edificio.conjuntos_metalicos = [*(c for c in edificio.conjuntos_metalicos if c.id != conjunto.id), conjunto]
        vaos = [x for x in ac.do_edificio(edificio) if x.id == conjunto.id]
        return [t for x in vaos for t in bv.tracos(ac.cantos(x), x.v)], "\n" + bv.texto(bv.da_cobertura(vaos[0]), vaos[0].v) if vaos else ""

    def _atualizar_previa(self) -> None:
        """O que o painel vai criar ou como a macro vai ficar, com a conta de barras e a massa."""
        previa, todas, resumo, pode = [], None, "", False
        tipo = self.macro.tipo if self.macro is not None else self.tipo_da_macro
        self._aguas = ada.aguas(self.edificio) if self.macro is None and tipo in cj.DE_AGUA else []
        self.quadro.areas = [(ada.contorno(a), a.face.nome, a.tercas <= self._das_aguas) for a in self._aguas]
        if self.macro is not None or self.apoios or (self._das_aguas if tipo in cj.DE_AGUA else tipo in cj.POR_BARRAS and self.selecao):
            conjunto = replace(self.macro, parametros=self.painel.valores()) if self.macro is not None else self._nova_macro(self.apoios)
            try:
                if not self.painel.valido():
                    raise cj.ConjuntoInvalido("corrija os valores marcados")
                chapas = fc.paginar(self.edificio, conjunto) if tipo in cj.SEM_BARRAS else None
                da_agua = ada.pecas(self.edificio, conjunto) if tipo in cj.DE_AGUA else None
                feitas = self._barras_de(conjunto) if chapas is None else None
                barras = list(feitas.values()) if feitas is not None else []
                pode = self.macro is None or conjunto.parametros != self.macro.parametros
                previa = self._tracos(feitas) if pode and feitas is not None else []
                if da_agua is not None:
                    previa, resumo = [lado for x in da_agua for q in x.abas for lado in zip(q, (*q[1:], q[0]))], ada.resumo(da_agua)
                elif chapas is not None:
                    previa, todas = self._linhas_das_chapas(chapas)                 # também a que já existe: ela não está no desenho das barras
                    resumo = (f"{len(chapas.chapas)} chapas, {formatar_numero(chapas.area, 1)} m², {formatar_numero(chapas.massa, 0)} kg"
                              f" ({formatar_numero(chapas.peso, 3)} kN/m²)."
                              + (f" Concreto: {formatar_numero(chapas.concreto, 1)} m³." if chapas.concreto else "")
                              + "".join(f"\n{a}" for a in chapas.avisos))
                else:
                    if tipo == cj.VAZAR:                     # AS.9s: também o contorno do vão, que pode não ter barra
                        from estructo.modelo import aberturas_piso as ap
                        previa, todas, resumo = self._linhas_do_vao(conjunto, previa), None, ap.resumo(self.edificio, conjunto)
                    else:
                        criadas = list(feitas.feito.chapas.values()) if feitas.feito is not None else []
                        massa = sum(bm.massa(b) for b in barras) + sum(ps.massa(self.edificio, ps.CHAPA, c) for c in criadas)
                        resumo = " ".join([feitas.resumo, (f"{len(barras)} barra{'' if len(barras) == 1 else 's'}, " if barras else "") + (f"{len(criadas)} chapas, " if criadas else "") +
                                           f"{formatar_numero(massa, 0)} kg", *(a[:1].upper() + a[1:] for a in feitas.avisos)]).strip()
                        if tipo == cj.ABRIR:
                            from estructo.modelo import aberturas_cobertura as ac
                            tracos, na_borda = self._na_borda_da_cobertura(conjunto)
                            previa, resumo = previa + tracos, resumo + ("." if na_borda else "") + na_borda
                            resumo = "\n".join([resumo, *ac.ao_lancar(self.edificio, conjunto)])                      # D-4049
            except cj.ConjuntoInvalido as erro:
                resumo = str(erro)[:1].upper() + str(erro)[1:] + "."
        self.painel.resumo.setText(resumo)
        self.painel.botao_aplicar.setVisible(self.macro is not None or bool(self.apoios) or tipo in cj.POR_BARRAS)
        self.painel.botao_aplicar.setEnabled(pode)
        self.quadro.previa, self.posicao.previa = previa, previa if todas is None else todas
        self.quadro.update()
        self.posicao.update()
        self._dizer_o_apoio()

    def _lancar_macro(self, conjunto) -> bool:
        try:
            if not self.painel.valido():
                raise cm.ComandoRecusado("corrija os valores marcados")
            dif = cj.lancar(self.edificio, conjunto)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            self.recusado = f"{str(recusa)[:1].upper()}{str(recusa)[1:]}." if self.modelo is not None else ""
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        sem_carga = [e.objeto.nome for e in dif.apagados if e.tipo == "BarraMetalica" and conjunto.tipo == cj.VAZAR and (e.objeto.carga_permanente or e.objeto.carga_variavel)]
        modelo = self._largar_escada()
        if self.painel.tipo == conjunto.tipo and (modelo is None or not modelo.do_usuario):        # os valores de um padrão do usuário são só dele
            self.painel.guardados[conjunto.tipo] = self.painel.valores()
        self.tipo_da_macro, self.apoios, self._antes_dos_apoios = "", (), ()
        self.quadro.definir_ferramenta(qd.SELECIONAR)      # criada, a macro fica escolhida para ajustar
        self.acoes[qd.SELECIONAR].setChecked(True)
        self.rotulo_instrucao.setText(self._instrucao_de_escolher())
        self.recarregar()
        self._mostrar_macro(next(c for c in self.edificio.conjuntos_metalicos if c.id == conjunto.id), escolher=True)
        if conjunto.tipo == cj.VAZAR:
            self.avisar(f"{conjunto.nome}: {self.painel.resumo.text().partition(chr(10))[0]}"
                        + (f" Saíram com a carga posta à mão: {', '.join(sem_carga)}." if sem_carga else ""))
            return True
        self.avisar(f"{conjunto.nome}: " + (f"{len(fc.paginar(self.edificio, self.macro).chapas)} chapas." if conjunto.tipo in cj.SEM_BARRAS
                                            else f"{len(self.macro.barras)} barras." if self.macro.barras and self.macro.tipo != cj.PISO
                                            else self.painel.resumo.text())
                    + (f" Enter repete «{modelo.titulo}»." if modelo is not None else ""))
        if modelo is not None:
            self.quadro.setFocus()
        return True

    def aplicar_macro(self) -> bool:
        if self.macro is not None:
            return self._lancar_macro(replace(self.macro, parametros=self.painel.valores()))
        return self._lancar_macro(self._nova_macro(self.apoios))

    def abrir_croqui(self) -> bool:
        """MET.44b: a janela do croqui da treliça ou do pilar treliçado do painel; aceito, ela se refaz numa ação só."""
        if self.macro is None or self.macro.tipo not in (cj.TESOURA, cj.PILAR):
            return False
        from estructo_ui.vista_trabalho.croqui import JanelaCroqui
        conjunto = replace(self.macro, parametros=self.painel.valores())
        try:
            janela = JanelaCroqui(self.edificio, conjunto, self)
        except cj.ConjuntoInvalido as erro:
            self.avisar(f"Não feito: {erro}.")
            return False
        self._croqui = janela
        return janela.exec() == QDialog.DialogCode.Accepted and self._lancar_macro(janela.resultado())

    def largar_croqui(self) -> bool:
        return self.macro is not None and self._lancar_macro(replace(self.macro, parametros=self.painel.valores(), croqui={}))

    def abrir_macro(self, ident: str) -> None:
        """Os valores de uma macro do edifício, pela árvore ou pela seleção no 3D da janela principal."""
        c = next((c for c in self.edificio.conjuntos_metalicos if c.id == ident), None)
        if c is not None:
            if self.em_3d and self.vista is not None and c.tipo not in m3.MACROS:
                self.abrir_vista(self.vista)
            self.usar(qd.SELECIONAR)
            self._mostrar_macro(c, escolher=True)

    def listar_chapas(self) -> None:
        from estructo_ui.janelas.lista_chapas import ListaChapas
        ListaChapas(self.edificio, self).exec()

    def _mostrar_macro(self, conjunto, escolher: bool = False) -> None:
        if self._abertura and (conjunto is None or self.macro is None or conjunto.id != self.macro.id):
            self._fim_da_abertura()
        self.macro = conjunto
        self.painel.setVisible(conjunto is not None)
        self._mostrar_ou_nao_propriedades()
        if conjunto is not None:
            self._mostrados = dict(conjunto.parametros), list(conjunto.pontos), dict(conjunto.croqui)
            self.painel.abrir(conjunto.tipo, conjunto)
            if escolher:
                chapas = {c.id for c in self.edificio.chapas_metalicas}
                self.definir_selecao(conjunto.base if conjunto.tipo in (*cj.SEM_BARRAS, *cj.DE_AGUA) else
                                     {*conjunto.barras.values(), *(chapas.intersection(conjunto.criadas.values()) if conjunto.tipo == cj.PISO else ())})
        self._atualizar_previa()

    # --- aberturas do piso (AS.6) -----------------------------------------------------------------------------------------
    def marcar_abertura(self) -> None:
        if self.macro is None or self.vista is None:
            return
        if not self.vista.em_planta:
            self._ir_para_a_planta(self.macro.pontos[0][2])
        self._abertura = self.painel.forma_abertura.currentText()
        self.quadro.definir_ferramenta(qd.CONTORNO if self._abertura == cj.POLIGONAL else qd.MACRO)
        self.rotulo_instrucao.setText({cj.POLIGONAL: "Marque os vértices da abertura. Enter fecha, Esc desiste.",
                                       cj.CIRCULAR: "Marque o centro e um ponto da borda da abertura. Esc desiste."}
                                      .get(self._abertura, "Marque dois cantos opostos da abertura. Esc desiste."))

    # --- a parede de fechamento por retângulo ou poligonal (AS.9z2) ------------------------------------------------------
    def _da_parede(self, pontos) -> list:
        return cj.painel_da_vista(self.vista, *pontos) if len(pontos) == 2 else cdp.com_o_contorno(self.vista, pontos)

    def _nova_abertura(self, tipo: str, pontos):
        """AS.9z3: a macro que abre o que está embaixo do vão; no piso metálico, o piso com mais uma abertura."""
        from shapely.geometry import Polygon
        v, alvo = self.vista, au.procurar(self.edificio, self.vista, pontos)
        if alvo is not None and alvo.tipo == cj.PISO:
            novos = alvo.pontos[4:] or alvo.pontos
            if Polygon([q[:2] for q in novos]).area < 1e-4:
                raise cj.ConjuntoInvalido("marque a abertura em cima do piso, com os vértices em volta dela")
            return cj.com_aberturas(alvo.onde, [*alvo.onde.pontos[4:], *novos], [*cj.quantos_por_abertura(alvo.onde), len(novos)])
        if alvo is None and not v.vertical:
            raise cj.ConjuntoInvalido("não há cobertura, laje nem piso metálico embaixo do vão")
        tipo, cantos = (alvo.tipo, alvo.pontos) if alvo is not None else (cj.ABERTURA, self._da_parede(pontos))
        valores = self.painel.valores() if self.painel.tipo == tipo else dict(self.painel.guardados[tipo])
        return cj.ConjuntoMetalico(cj.proximo_nome(self.edificio, tipo), tipo, [tuple(q) for q in cantos], v.u, v.normal, [], valores)

    def _trocar_forma_da_parede(self) -> None:
        """A ferramenta de marcar segue a forma escolhida no painel; numa parede já criada, só depois de «Marcar de novo»."""
        do_vao = self.tipo_da_macro in mc.DE_ABERTURA and not self._abertura
        if self.tipo_da_macro != cj.FECHAMENTO and not do_vao and not self._abertura:
            return
        poligonal = self.painel.forma_parede.currentText() == cj.POLIGONAL
        if self._abertura:
            self._abertura = self.painel.forma_parede.currentText()
        self.quadro.definir_ferramenta(qd.CONTORNO if poligonal else qd.MACRO)
        self.quadro.marcados = []
        self.rotulo_instrucao.setText(f"Marque os vértices {'do vão' if do_vao else 'da parede'}. Enter, ou clicar no primeiro, fecha. Esc desiste." if poligonal else
                                      f"Marque dois cantos opostos {'do vão' if do_vao else 'da parede'}. Esc desiste.")

    def marcar_parede(self) -> None:
        if self.macro is None or self.vista is None:
            return
        if not self._na_vista_da_parede(self.vista) and (outra := next((v for v in self.vistas if self._na_vista_da_parede(v)), None)) is not None:
            self.abrir_vista(outra)
        if not self._na_vista_da_parede(self.vista):
            self.avisar("Abra uma vista no plano da parede para marcar de novo.")
            return
        self._abertura = self.painel.forma_parede.currentText()
        self._trocar_forma_da_parede()

    def _na_vista_da_parede(self, vista) -> bool:
        ds = [vista.no_plano(p)[2] for p in self.macro.pontos[:4]]
        return vista.vertical and max(ds) - min(ds) < 0.01 and abs(ds[0]) <= el.NO_PLANO_DA_VISTA

    def _refazer_parede(self, pontos) -> None:
        macro = self.macro
        try:
            nova = replace(macro, pontos=self._da_parede(pontos), u=self.vista.u, normal=self.vista.normal, fora="", parametros=self.painel.valores())
        except cj.ConjuntoInvalido as erro:
            self.avisar(f"Não feito: {erro}.")
            return
        self._fim_da_abertura()
        self._lancar_macro(el.pelo_plano(self.edificio, nova))

    def _ir_para_a_planta(self, z: float | None = None) -> None:
        """A de cima ou a mais perto da cota `z`."""
        plantas = [v for v in self.vistas if v.grupo == vt.PLANTA]
        if plantas:
            self.abrir_vista(max(plantas, key=lambda v: v.origem[2]) if z is None else min(plantas, key=lambda v: abs(v.origem[2] - z)))

    def _abrir_no_piso(self, pontos) -> None:
        from shapely.geometry import Polygon
        novos = [(*p[:2], self.macro.pontos[0][2]) for p in (cj.painel_da_vista(self.vista, *pontos) if self._abertura == cj.RETANGULAR else pontos)]
        piso, furo = (Polygon([p[:2] for p in q]) for q in (self.macro.pontos[:4], cj.circulo(*novos) if self._abertura == cj.CIRCULAR else novos))
        if not furo.is_valid:
            self.avisar("O contorno da abertura se cruza. Marque os vértices em volta dela.")
            return
        if furo.area < 1e-4 or piso.intersection(furo).area < 1e-4:
            self.avisar("Marque a abertura em cima do piso.")
            return
        self._fim_da_abertura()
        com = cj.com_aberturas(self.macro, [*self.macro.pontos[4:], *novos], [*cj.quantos_por_abertura(self.macro), len(novos)])
        self._lancar_macro(replace(com, parametros=self.painel.valores()))

    def _fim_da_abertura(self) -> None:
        self._abertura = ""
        self.quadro.definir_ferramenta(qd.SELECIONAR)
        self.rotulo_instrucao.setText(INSTRUCAO[qd.SELECIONAR])

    def tirar_abertura(self) -> None:
        if self.macro is not None and len(self.macro.pontos) > 4:
            *ficam, sai = cj.quantos_por_abertura(self.macro)
            self._lancar_macro(replace(cj.com_aberturas(self.macro, self.macro.pontos[4:-sai], ficam), parametros=self.painel.valores()))

    def soltar_macro(self) -> None:
        if self.macro is not None:
            nome, ident = self.macro.nome, self.macro.id
            if self.executor(replace(cm.apagar(self.edificio, [ident]), descricao=f"Soltar as barras de {nome}")):
                self._mostrar_macro(None)
                self.avisar(f"As barras de {nome} ficaram soltas.")

    def apagar_macro(self) -> None:
        if self.macro is not None:
            existem = {b.id for b in (*self.edificio.barras_metalicas, *self.edificio.chapas_metalicas, *self.edificio.parafusos_metalicos)}
            minhas = {**self.macro.barras, **(self.macro.criadas if self.macro.tipo == cj.PISO else {})}
            if self.executor(cm.apagar(self.edificio, [*(i for i in minhas.values() if i in existem), self.macro.id], propagar=True)):
                self._mostrar_macro(None)
                self.recarregar()

    def _barras_de_apoio(self, ids) -> set[str]:
        """Das escolhidas, as que recebem terça. Um banzo de tesoura traz os outros banzos superiores da mesma tesoura. Nas linhas de corrente,
        as terças, com as outras da macro delas."""
        ids, saida = set(ids), set()
        if self.tipo_da_macro == cj.REVESTIR:
            paredes = [set(c.barras.values()) for c in self.edificio.conjuntos_metalicos if c.tipo == cj.FECHAMENTO]
            return {b.id for b in self.edificio.barras_metalicas if b.funcao == bm.LONGARINA and any(b.id in p and p & ids for p in paredes)}
        if self.tipo_da_macro in cj.DE_AGUA:
            return set()
        if self.tipo_da_macro in (cj.CORRENTES, cj.COBRIR):
            tercas = {b.id for b in self.edificio.barras_metalicas if b.funcao == TERCA}
            for c in self.edificio.conjuntos_metalicos:
                if c.tipo == cj.TERCAS and ids.intersection(c.barras.values()):
                    ids |= set(c.barras.values())
            return ids & tercas
        if self.tipo_da_macro == cj.GUARDA_CORPO:
            if (piso := self._piso_de(ids)) is not None:                                                 # o piso inteiro fica marcado
                chapas = {q.id for q in self.edificio.chapas_metalicas}
                return {i for i in piso.criadas.values() if i in chapas}
            vigas = {v.id for p in self.edificio.pavimentos for v in p.vigas}
            barras = {b.id for b in self.edificio.barras_metalicas if b.funcao not in bm.FORA_DO_PORTICO and
                      math.dist(b.inicio[:2], b.fim[:2]) >= 0.7 * b.comprimento}
            return ids_dos_apoios(replace(self._nova_macro(), base=sorted(ids)), self.edificio.conjuntos_metalicos, self.edificio) & (vigas | barras)
        for b in self.edificio.barras_metalicas:
            if b.id not in ids or b.funcao not in cj.APOIAM:
                continue
            saida.add(b.id)
            c = cj.da_barra(self.edificio, b.id)
            if c is not None and c.tipo == cj.TESOURA:
                chave = next(k for k, i in c.barras.items() if i == b.id)
                saida |= {i for k, i in c.barras.items() if k.rpartition("|")[0] == chave.rpartition("|")[0] and k.rpartition("|")[2].startswith("BS")}
        return saida

    def _esc(self) -> None:
        if self._largar_escolha_de_fora() or self.quadro.largar_alca() or self._largar_alca() or self._largar_solda():    # MET.35c e MET.36
            return
        if self.quadro.largar_traco():
            pass
        elif self._largar_apoios():                        # MET.44
            pass
        elif self._abertura:
            self._fim_da_abertura()
        elif self.quadro.ferramenta != qd.SELECIONAR:
            self.usar(qd.SELECIONAR)
        else:
            self.quadro_3d.nos_escolhidos = []
            self._peca_clicada("", False)
        self.posicao.marcados = self.quadro.marcados
        self.posicao.update()

    def _no_marcado(self, ponto) -> None:
        self.quadro.marcar(ponto)
        self.posicao.marcados = self.quadro.marcados
        self.posicao.update()

    def _ponto_digitado(self) -> None:
        if self.em_3d:
            self._ponto_digitado_3d()
            return
        if self.quadro.ferramenta == qd.SELECIONAR and self.quadro.alca is None:
            self.usar(qd.BARRA)
        try:
            p = av.ponto_digitado(self.coordenada.text(), self.vista, self.quadro.ultimo_ponto, self.quadro.cursor_no_plano)
        except ValueError as erro:
            self.avisar(str(erro).capitalize() + ".")
            return
        self.coordenada.clear()
        if self.quadro.alca is not None:
            self.quadro.soltar_alca(self.vista.no_espaco(*p))
            return
        self.quadro.marcar(self.vista.no_espaco(*p))

    def _pontos_marcados(self, ferramenta: str, pontos) -> None:
        self.posicao.marcados = []
        if ferramenta == qd.BARRA:
            self.lancar(*pontos)
            return
        if self.ajuste:
            self._pontos_do_ajuste(pontos)
            return
        if ferramenta in (qd.MACRO, qd.CONTORNO) and self._abertura:
            (self._refazer_parede if self.macro.tipo == cj.FECHAMENTO else self._abrir_no_piso)(pontos)
            return
        if ferramenta == qd.MACRO or ferramenta == qd.CONTORNO and self.tipo_da_macro in (cj.FECHAMENTO, *mc.DE_ABERTURA):
            try:
                nova = self._nova_macro(pontos)
            except cj.ConjuntoInvalido as erro:
                self.avisar(f"Não feito: {erro}.")
                return
            self._lancar_macro(nova)
            return
        if ferramenta in qd.DE_PECAS:
            self.lancar_peca(ferramenta, [self.vista.no_plano(p)[:2] for p in pontos])
            return
        self._criar_plano(ferramenta, pontos)

    def _criar_plano(self, ferramenta: str, pontos) -> None:
        """AS.9z: o plano pelos pontos, ou pela face apontada no 3D, já aberto em 2D."""
        try:
            if ferramenta == qd.PLANO_FACE:
                if self.quadro_3d.face is None:
                    raise vt.PlanoInvalido("clique na face da chapa ou do perfil")
                vista = vt.pela_face(self.quadro_3d.face.vista, f"Face de {self.quadro_3d.face.nome}".rstrip())
            else:
                vista = (vt.por_dois_pontos if ferramenta == qd.PLANO_2 else vt.por_tres_pontos)(*pontos)
        except vt.PlanoInvalido as erro:
            self.avisar(str(erro).capitalize() + ".")
            return
        if ferramenta == qd.PLANO_2:
            vista = replace(vista, origem=(*vista.origem[:2], 0.0))        # de pé: a vertical da vista é a cota
        if (ja := next((v for v in self.edificio.vistas_trabalho if v.mesmo_plano(vista)), None)) is not None:
            self.abrir_vista(ja)
            self.avisar(f"{ja.nome} já é este plano.")
        else:
            self._criar_vista(vista)
        self.usar(qd.BARRA)

    # --- lançar e editar ------------------------------------------------------------------------------------------
    def _valores(self) -> dict:
        v = {c: campo.valor() for c, campo in self.campos.items()}
        if pf.flexivel(v["perfil"]):
            v["extremos"] = SO_TRACAO
        if v["extremos"] == SO_TRACAO and v["funcao"] not in bm.FLEXIVEIS:
            v["funcao"] = bm.PASSAM[0]
        return v

    def _rotulo_do_traco(self, a, b) -> str:
        v = self._valores()
        self._funcao_no_3d(a, b, v)
        tipo = av.tipo_do_traco(self.edificio, a, b, v["modo"], v["perfil"])
        if self.em_3d and tipo == "Barra" and v["funcao"] != bm.FUNCOES[0]:
            tipo = f"Barra ({v['funcao'].lower()})"
        return f"{tipo}  {formatar_numero(math.dist(a, b), 3)} m"

    def lancar(self, a, b) -> bool:
        v = self._valores()
        if not self.campos["angulo"].valido():
            self.avisar("Corrija o giro da seção.")
            return False
        giro = v["angulo"] or 0.0
        self._funcao_no_3d(a, b, v)
        if v["funcao"] == TERCA and not self.em_3d and not self.vista.vertical and av.tipo_do_traco(self.edificio, a, b, v["modo"], v["perfil"]) == "Barra":
            normal = self.vista.normal
            giro += bm.giro_para(a, b, normal if normal[2] > 0 else tuple(-c for c in normal))       # de pé sobre a água
        try:
            dif = av.lancar(self.edificio, a, b, v["perfil"], v["modo"], funcao=v["funcao"], angulo=giro,
                            articulada=bool(v["extremos"]), so_tracao=v["extremos"] == SO_TRACAO,
                            padroes=self.projeto.padroes_titulo)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não lançado: {recusa}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não lançado: o modelo recusou.")
            return False
        novo = dif.criados[0]
        rotulo = {"Pilar": "Pilar", "Viga": "Viga"}.get(novo.tipo, "Barra")
        funcao = f", função {v['funcao'].lower()}" if self.em_3d and rotulo == "Barra" and v["funcao"] != bm.FUNCOES[0] else ""
        self.avisar(f"{rotulo} {novo.objeto.nome} em {v['perfil']}{funcao}.")
        return True

    # --- chapas, parafusos e soldas (MET.25) ----------------------------------------------------------------------
    def _ao_mudar_as_pecas(self) -> None:
        """AS.7d: a distribuição escolhida no painel diz quantos pontos o quadro espera."""
        if self.quadro.ferramenta == qd.PARAFUSOS:
            v = self.painel_pecas.dos_parafusos()
            antes = self.quadro.pontos_do_grupo, self.quadro.grupo_em_circulo
            self.quadro.pontos_do_grupo, self.quadro.grupo_em_circulo = v.pontos, v.arranjo == lp.CIRCULAR
            if antes != (self.quadro.pontos_do_grupo, self.quadro.grupo_em_circulo):
                self.quadro.marcados = []
            self.rotulo_instrucao.setText(self.painel_pecas.instrucao())
        self.quadro.update()

    def _grade_de_parafusos(self, pontos):
        """Os lugares e o raio, em m, do que se vê antes do último clique; vazio enquanto falta ponto ou a distribuição não cabe."""
        from estructo.aco.fabricacao import PARAFUSOS
        painel = self.painel_pecas
        if not painel.valido() or len(pontos) < (v := painel.dos_parafusos()).pontos:
            return [], 0.0
        try:
            return lp.grade(pontos, v), (v.furo if v.objeto == lp.FUROS else PARAFUSOS[v.diametro][0]) / 2000.0
        except cm.ComandoRecusado:
            return [], 0.0

    def lancar_peca(self, ferramenta: str, pontos, vista=None) -> bool:
        """`pontos` no plano da vista: os cantos da chapa, os vértices do contorno ou os da distribuição dos furos e parafusos. `vista`: a da face, no 3D."""
        painel = self.painel_pecas
        if ferramenta == qd.PARAFUSOS and not painel.valido():
            self.avisar("Corrija as medidas do painel.")
            return False
        try:
            feito = lp.parafusos(self.edificio, vista or self.vista, pontos, painel.dos_parafusos()) if ferramenta == qd.PARAFUSOS else \
                lp.chapa(self.edificio, self.vista, lp.retangulo(*pontos) if ferramenta == qd.CHAPA else pontos, painel.da_chapa())
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não lançado: {recusa}.")
            return False
        if not self.executor(feito.diferenca):
            self.avisar(self.recusa() or "Não lançado: o modelo recusou.")
            return False
        self.avisar(feito.texto)
        return True

    def _soldaveis(self) -> list[str]:
        todas = ps.pecas(self.edificio)
        return [i for i in sorted(self.selecao) if i in todas]

    def _executar_e_avisar(self, dif) -> bool:
        ok = self.executor(dif)
        self.avisar(f"{dif.descricao}." if ok else self.recusa() or "Não feito: o modelo recusou.")
        return ok

    def abrir_posicao(self):
        """MET.32: a janela «Posição do perfil», que acompanha a seleção desta vista."""
        from estructo_ui.janelas.posicao_perfis import JanelaPosicao
        self.usar(qd.SELECIONAR)
        if self.janela_posicao is None:

            def voltar(ids) -> None:
                self.definir_selecao(ids)
                self.elementoClicado.emit("", True)
            self.janela_posicao = JanelaPosicao(self.edificio, self.selecao, self._executar_e_avisar, voltar, self)
            self.janela_posicao.finished.connect(lambda _r: setattr(self, "janela_posicao", None))
        self.janela_posicao.show()
        self.janela_posicao.raise_()
        return self.janela_posicao

    def abrir_curva(self):
        """AS.4c: a janela «Curvar perfil», que acompanha a seleção desta vista."""
        from estructo_ui.janelas.curvar_perfil import JanelaCurvar
        self.usar(qd.SELECIONAR)
        if self.janela_curva is None:
            self.janela_curva = JanelaCurvar(self.edificio, self.selecao, self._executar_e_avisar, self)
            self.janela_curva.finished.connect(lambda _r: setattr(self, "janela_curva", None))
        self.janela_curva.show()
        self.janela_curva.raise_()
        return self.janela_curva

    def separar_escolhidas(self) -> bool:
        try:
            return self._executar_e_avisar(ps.separar(self.edificio, self.selecao))
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não separado: {recusa}.")
            return False

    # --- o conjunto da peça (MET.26) ----------------------------------------------------------------------------------
    def _anexadas(self):
        if self._pegas is None:                       # MT.2e: ler as pegas do galpão custa mais que o resto do comando
            self._pegas = cp.pegas_dos_parafusos(self.edificio)
        achado = cp.anexadas(self.edificio, self.selecao, self._pegas)
        if not achado.ids:
            self.usar(qd.SELECIONAR)
            self.avisar("Escolha uma peça de aço e repita o comando.")
        return achado

    def selecionar_conjunto(self) -> bool:
        achado = self._anexadas()
        if not achado.ids:
            return False
        self.usar(qd.SELECIONAR)
        ids = frozenset(i for i in achado.ids if self.layers is None or self.layers.escolhivel(i))
        self.conjunto.ids = ids if len(ids) > 1 else frozenset()             # a peça sozinha não é conjunto
        self.quadro.clicando(self._escolher_conjunto, ids)
        fora = len(achado.ids) - len(ids)
        self.avisar(f"{achado.texto}." + (f" {fora} fora da seleção, em layer oculto ou bloqueado." if fora else ""))
        return True

    def _escolher_conjunto(self, ids) -> None:
        """MT.2f: dentro de `clicando`, o quadro com o conjunto sai antes da árvore, do painel e das outras telas."""
        self.definir_selecao(ids)
        self.conjuntoEscolhido.emit(ids)

    def ocultar_conjunto(self) -> bool:
        achado = self._anexadas()
        if not achado.ids or not self.mudar_layers("ocultar_pecas", achado.ids):
            return False
        self.definir_selecao(())
        self.elementoClicado.emit("", False)
        self.avisar(f"Oculto: {achado.texto}. «Reexibir» traz de volta.")
        return True

    def isolar_conjunto(self) -> bool:
        achado = self._anexadas()
        if not achado.ids:
            return False
        self.quadro.clicando(self.mudar_layers, "isolar_pecas", achado.ids)
        self.selecionar_conjunto()
        self.avisar(f"Isolado: {achado.texto}. «Reexibir» traz o resto de volta.")
        return True

    def reexibir_pecas(self) -> bool:
        if self.mudar_layers("reexibir_pecas"):
            return True
        self.avisar("Nenhuma peça oculta ou isolada.")
        return False

    def mudar_layers(self, acao: str, ids=None) -> bool:
        """Sem a janela principal, só esta vista muda; ela troca esta função pela que leva a todas as telas."""
        if self.layers is None:
            from estructo.modelo.layers_modelo import LayersDoEdificio
            proprios = LayersDoEdificio(self.edificio)
            self._layers_de = lambda _e: proprios
        self.layers.esquecer()
        funcao = getattr(self.layers.estado, acao)
        mudou = funcao() if ids is None else funcao(ids)
        if mudou:
            self.layers_mudaram()
        return mudou

    def abrir_pecas_e_conjuntos(self):
        from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
        janela = JanelaPecasEConjuntos(self.projeto, self.edificio, self._executar_e_avisar, self, self.selecao,
                                       depois_do_quadro=JanelaPecasEConjuntos.LISTA_DEPOIS_DO_QUADRO)
        if (marca := getattr(self, "marca_do_modelo", None)) is not None:
            janela.acompanhar(marca)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def escolher(ids) -> None:
            self.definir_selecao(ids)
            self.elementoClicado.emit("", True)
        janela.pecasEscolhidas.connect(escolher)
        janela.show()
        return janela

    def abrir_listas_do_aco(self):
        """AS.8: busca, peso, lote, fase e planilha das peças de aço."""
        from estructo_ui.janelas import listas_aco
        janela = listas_aco.abrir(self.projeto, self.edificio, self._executar_e_avisar, self, self.selecao, getattr(self, "marca_do_modelo", None))

        def escolher(ids) -> None:
            self.definir_selecao(ids)
            self.elementoClicado.emit("", True)
        janela.pecasEscolhidas.connect(escolher)
        janela.centroPedido.connect(self.mostrar_centro_de_gravidade)
        janela.coresPedidas.connect(self.colorir_por)                          # AS.8b
        return janela

    def mostrar_centro_de_gravidade(self, ponto, ids) -> None:
        """AS.8: as peças escolhidas no 3D, com o centro de gravidade; some quando a seleção ou o modelo muda."""
        if not self.em_3d:
            self.abrir_3d()
        self.definir_selecao(ids)
        self.quadro_3d.centro_de_gravidade = tuple(ponto)
        self.quadro_3d.update()
        self.raise_()
        self.activateWindow()

    def abrir_conferencia(self):
        """AS.1: os choques e erros do modelo de aço; clicar num caso mostra o lugar no 3D."""
        from estructo_ui.janelas.conferir_modelo_aco import JanelaConferirModelo
        if self.conferencia is not None:
            self.conferencia.raise_()
            self.conferencia.activateWindow()
            return self.conferencia
        janela = JanelaConferirModelo(self.edificio, self._executar_e_avisar, lambda: self.selecao, self)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        janela.casoEscolhido.connect(self.mostrar_caso)
        janela.finished.connect(lambda _r: self._sem_conferencia())
        self.conferencia = janela
        canto = self.mapToGlobal(self.rect().bottomRight())                    # no canto: o caso aparece no meio do 3D
        janela.move(max(0, canto.x() - janela.width() - 12), max(0, canto.y() - janela.height() - 44))
        janela.show()
        janela.conferir()
        return janela

    def _sem_conferencia(self) -> None:
        self.conferencia = None
        self.mostrar_caso(None)

    def mostrar_caso(self, caso) -> None:
        self.quadro_3d.destaque = (caso.linhas, caso.ponto) if caso is not None else None
        if caso is None:
            self.quadro_3d.update()
            return
        self.usar(qd.SELECIONAR)
        if not self.em_3d:
            self.abrir_3d()
        self.definir_selecao(caso.pecas)
        self.elementoClicado.emit("", True)
        pontas = [p for a, b in caso.linhas for p in (a, b)]
        if caso.tipo == cma.SOLTA:                       # a peça inteira à vista
            pontas = [q for x in (*self.quadro_3d.conteudo.pecas, *self.quadro_3d.conteudo.detalhes) if x.peca.id in caso.pecas
                      for q in (x.peca.a, x.peca.b)]
        self.quadro_3d.ir_ate(caso.ponto, max([0.6, *(1.3 * math.dist(caso.ponto, q) for q in pontas)]))

    def aplicar_aos_escolhidos(self) -> bool:
        v, alterados = self._valores(), []
        for ident in sorted(self.selecao):
            try:
                tipo, _pav, _i, obj = cm.localizar(self.edificio, ident)
                if tipo == "BarraMetalica":
                    dif = cm.alterar(self.edificio, ident, perfil=v["perfil"], funcao=v["funcao"], angulo=v["angulo"] or 0.0,
                                     articulada_inicio=bool(v["extremos"]), articulada_fim=bool(v["extremos"]),
                                     so_tracao=v["extremos"] == SO_TRACAO)
                elif tipo == "Viga":
                    dif = cm.alterar(self.edificio, ident, perfil=v["perfil"])
                elif tipo == "Pilar":
                    dif = cm.alterar(self.edificio, ident, lances=[_com_perfil(x, v["perfil"]) for x in obj.lances])
                else:
                    continue
            except cm.ComandoRecusado as recusa:
                self.avisar(f"Não aplicado: {recusa}.")
                return False
            alterados += dif.alterados
        if not alterados:
            return False
        ok = self.executor(cm.Diferenca(f"Perfil {v['perfil']} em {len(alterados)} elemento(s)", self.edificio.id, alterados=tuple(alterados)))
        if ok:
            self.avisar(f"{v['perfil']} em {len(alterados)} elemento(s).")
        return ok

    def apagar_escolhidos(self) -> bool:
        if self.ferramenta_de_carga:                       # MET.35: com a ferramenta de carga na mão, Delete não apaga a peça
            return self.apagar_carga()
        if self.em_3d and self.quadro_3d.nos_escolhidos:
            return self._fazer(lambda: nm.apagar_nos(self.edificio, self.quadro_3d.nos_escolhidos), "Nó apagado, com as barras ligadas a ele.")
        if not self.selecao:
            return False
        try:
            return self._apagar_simbolos() if self.selecao <= self._ids_dos_simbolos else self.executor(
                cm.apagar(self.edificio, sorted(self.selecao | set(sb.soldas_do_simbolo(self.edificio, self.selecao))), propagar=True))
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não apagado: {recusa}.")
            return False

    def _peca_clicada(self, ident: str, somando: bool) -> None:
        if self.vai_ao_grupo:
            self._por_no_grupo(ident)
            return
        if self.soldando:                                                    # MET.41
            self._pecas_da_solda({ident} if ident else set())
            return
        if self.modelo is not None and not self.modelo.da_estrutura and ident and not somando:
            self._clique_do_modelo(ident)
            return
        if self.tipo_da_ligacao:
            if somando or not ident or not self._por_no_ponto(ident):        # MET.36b: o enrijecedor vai onde se clicou
                self._pecas_da_ligacao({ident} if ident else (), True)
            return
        if self.ajuste:
            self._pecas_do_ajuste([ident])
            return
        if self.quadro.ferramenta == qd.MACRO_NAS_BARRAS and self.tipo_da_macro in cj.DE_AGUA:
            # AS.9z4: conta a água debaixo do cursor, com ou sem peça nela, e as terças valem mesmo escondidas na vista
            agua = ada.no_ponto(self._aguas, self.vista, *self.quadro.no_plano(self.quadro.onde_clicou))
            if agua is None:
                self.avisar(mc.ESCOLHA[self.tipo_da_macro])
            else:
                self._das_aguas ^= agua.tercas
            self._atualizar_previa()
            return
        if self.quadro.ferramenta == qd.MACRO_NAS_BARRAS:
            do_clique = self._barras_de_apoio({ident})
            self.recusado = ""
            if ident and not do_clique and self.modelo is not None:                                   # AS.11b3
                self.recusado = f"{self._nome_da_peca(ident)} não recebe guarda-corpo."
            elif ident and not do_clique:
                self.avisar(mc.ESCOLHA.get(self.tipo_da_macro, "Escolha banzos superiores ou vigas de cobertura."))
            antes = self.selecao
            if do_clique and self.tipo_da_macro == cj.GUARDA_CORPO and self._piso_de(do_clique) is not self._piso_de(antes):
                antes = frozenset()                        # o piso ou as vigas, nunca os dois
            self.definir_selecao(antes - do_clique if do_clique <= antes else antes | do_clique)
            self._atualizar_previa()
            return
        if ident and self.layers is not None and self.layers.bloqueado(ident):
            onde = self.layers.onde_travou(ident)
            self.avisar(f"A peça não se escolhe: {onde} está bloqueado; desbloqueie na caixa de {'grupos' if onde.startswith('o grupo') else 'layers'} do modelador.")
            return
        novo = (self.selecao ^ {ident} if ident else self.selecao) if somando else frozenset({ident} if ident else ())
        self.definir_selecao(novo)
        if ident in self._ids_dos_simbolos:                                  # MET.41
            self._simbolo_clicado(ident)
        elif len(novo) == 1:
            self._ler_do_escolhido(ident)
        if self.quadro.ferramenta == qd.SELECIONAR:
            da_barra = cj.da_barra(self.edificio, ident) if len(novo) == 1 and ident else None
            if not self.em_3d or da_barra is not None and da_barra.tipo in m3.MACROS:
                self._mostrar_macro(da_barra)
            else:
                self._fechar_a_tesoura()
        if self.quadro.ferramenta == qd.SELECIONAR:
            ligacao = lgm.da_peca(self.edificio, ident) if len(novo) == 1 and ident and ident not in self._ids_dos_simbolos else None
            self.solda_escolhida = None
            if ligacao is None:                                              # MET.36b: o clique na solda, em cima do perfil ou da chapa solta
                solda, ligacao = self._solda_do_clique(self._pecas_do_clique(ident) if len(novo) == 1 else ())
                if solda is not None:
                    self.solda_escolhida = solda.par if ligacao is not None else (solda.par[0], solda.id)
            self.chave_editada = al.chave_da_peca(ligacao, ident)        # MET.36: a que mostra as alças
            if ligacao is None and self.ligacao is None:
                self._mostrar_alcas()
            self._mostrar_ligacao(ligacao)
        self.elementoClicado.emit(ident, somando)

    def _ler_do_escolhido(self, ident: str) -> None:
        """A barra de cima passa a mostrar o perfil do elemento escolhido."""
        try:
            tipo, _pav, _i, obj = cm.localizar(self.edificio, ident)
        except cm.ComandoRecusado:
            return
        perfil = obj.lances[0].perfil if tipo == "Pilar" and obj.lances else getattr(obj, "perfil", "")
        if perfil:
            self._mostrar_perfil(perfil)
        if tipo == "BarraMetalica":
            self.campos["funcao"].definir_valor(obj.funcao)
            self.campos["extremos"].definir_valor(SO_TRACAO if obj.so_tracao else int(obj.articulada_inicio and obj.articulada_fim))
            self.campos["angulo"].definir_valor(obj.angulo)

    def definir_selecao(self, ids) -> None:
        em_conjunto = self.conjunto.e_a_selecao(ids := frozenset(ids))
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.em_conjunto = em_conjunto
        existentes = {p.peca.id for p in (*self.quadro.conteudo.pecas, *getattr(self.quadro.conteudo, "detalhes", ()))} | self._ids_dos_simbolos
        antes = self.selecao
        self.selecao = self.quadro_plano.selecao = self.quadro_3d.selecao = frozenset(
            i for i in ids if i in existentes and (self.layers is None or not self.layers.bloqueado(i)))
        if self.selecao != antes:
            self.quadro_3d.centro_de_gravidade = None
        self.botao_aplicar.setEnabled(bool(self.selecao))
        self.botao_editar.setEnabled(bool(self.selecao))
        self.quadro.update()
        self._mostrar_caixas()
        self._painel_pela_selecao()
        self._direta_pela_selecao()
        if self.quadro.no_clique:            # MT.1: o painel Propriedades entra junto com o do modelador, depois do quadro
            self.quadro.depois_de_pintar(lambda: self._reler.start(0))
        else:
            self._reler.start(0)
        if self.janela_posicao is not None:
            self.janela_posicao.definir_selecao(self.selecao)
        if self.janela_curva is not None:
            self.janela_curva.definir_selecao(self.selecao)

    # --- alças e cota da peça escolhida (IU.TM3) ----------------------------------------------------------------------
    def _ligar_alcas(self) -> None:
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.pontaMovida.connect(self.mover_ponta)
            quadro.cota_direta.aplicada.connect(self.mudar_comprimento)
            quadro.alcaPega.connect(lambda: self.rotulo_instrucao.setText(ALCA_3D if self.em_3d else ALCA_PLANA))
            quadro.alcaSolta.connect(lambda: self.rotulo_instrucao.setText((m3.INSTRUCAO if self.em_3d else INSTRUCAO)[qd.SELECIONAR]))
        self.quadro_plano.sem_a_peca = lambda ident: av.conteudo(self.edificio, self.vista, self.divisoes.value(), mostra=self._outras(ident),
                                                                     solidos=self._solidos.ler(self.edificio))
        self.quadro_3d.sem_a_peca = lambda ident: e3.estrutura(self.edificio, com_perfis=False, mostra=self._outras(ident))

    def _outras(self, ident: str):
        mostra = self._mostra()
        return lambda p: p.id != ident and (mostra is None or mostra(p))

    def _direta_pela_selecao(self) -> None:
        """Com uma viga ou barra solta escolhida, as alças e a cota dela. Nas vistas planas, só a peça que está no plano."""
        direta = None
        if self.quadro.ferramenta == qd.SELECIONAR and len(self.selecao) == 1:
            (ident,) = self.selecao
            trechos = [x.peca for x in self.quadro.conteudo.pecas if x.peca.id == ident and (self.em_3d or x.situacao == "no plano")]
            if not self.em_3d:
                trechos = [t for t in trechos if all(abs(self.vista.no_plano(q)[2]) <= av.TOL_NO_PLANO for q in (t.a, t.b))]
            curva = any(len(t.linha) > 2 for t in trechos)         # AS.4c: a corda não é o comprimento dela
            if cj.da_barra(self.edificio, ident) is None and not curva:          # a da macro só muda pelos valores da macro
                direta = Direta.das_pecas(trechos)
        self.quadro.definir_direta(direta)

    def mover_ponta(self, ident: str, ponta: int, origem, destino) -> bool:
        return self._editar_direto(ident, lambda: ee.mover_ponta(self.edificio, ident, ponta, destino, origem),
                                   "Ponta movida. As peças ligadas a ela ficaram no lugar.")

    def mudar_comprimento(self, ident: str, comprimento: float, do_inicio: bool) -> bool:
        return self._editar_direto(ident, lambda: ee.definir_comprimento(self.edificio, ident, comprimento, do_inicio),
                                   f"Comprimento: {formatar_numero(comprimento, 3)} m.")

    def _editar_direto(self, ident: str, comando, pronto: str) -> bool:
        """O comando, com a peça ainda escolhida depois dele, aqui e no modelador."""
        if not self._fazer(comando, pronto):
            return False
        self.recarregar()
        self.definir_selecao({ident})
        self.elementoClicado.emit(ident, False)
        return True

    # --- propriedades (MET.27) --------------------------------------------------------------------------------------------
    def ligar_propriedades(self, inspector) -> None:
        """`inspector`: o painel Propriedades do modelador, que esta janela repete enquanto houver peça escolhida aqui."""
        self._de_propriedades = inspector
        inspector.trocou.connect(self._reler.start)
        inspector.marca.mudou.connect(self._repetir_marca)                       # AS.2n: chega depois, da outra linha
        self.propriedades.conjuntosAlterados.connect(lambda c: (inspector.definir_conjuntos(c), inspector.conjuntosAlterados.emit(c)))      # IU.TM1
        self.propriedades.aviso.connect(inspector.aviso)

    def _repetir_marca(self) -> None:
        if self.selecao:
            self.propriedades.marca.repetir(self._de_propriedades.marca)

    def _ler_propriedades(self) -> None:
        if self._de_propriedades is None:
            return
        if self.selecao:
            self.propriedades.espelhar(self._de_propriedades)
        else:
            self.propriedades.limpar(dica="Clique num perfil ou numa peça para ver as propriedades.")
        self._mostrar_ou_nao_propriedades()

    def _mostrar_ou_nao_propriedades(self) -> None:
        """Fora enquanto o lado direito é de outra coisa: a macro ou a peça que vai ser criada, o nó escolhido e a ligação, que já tem as medidas
        da chapa escolhida."""
        criando = not self.painel.isHidden() and self.macro is None or not self.painel_pecas.isHidden() or \
            not self.painel_ligacao.isHidden() or not self.painel_ajuste.isHidden() or not self.painel_chapas.isHidden() or \
            not self.painel_cargas.isHidden()
        criando = criando or self.em_3d and self.macro is not None and len(self.selecao) > 1          # a tesoura inteira: só o painel dela
        self.propriedades.setVisible(not criando and not (self.em_3d and (self.quadro_3d.nos_escolhidos or not self.selecao)))
        self.painel_nos.setVisible(self.em_3d and self.painel_ligacao.isHidden() and self.painel_ajuste.isHidden() and self.painel_chapas.isHidden() and
                                   self.painel_cargas.isHidden() and self.painel_pecas.isHidden() and self.painel.isHidden())
        self.lado_direito.setStretchFactor(self.painel_nos, int(self.propriedades.isHidden()))      # com as propriedades, só a altura da cópia

    # --- layers (IU.LM1) --------------------------------------------------------------------------------------------------
    @property
    def layers(self):
        return self._layers_de(self.edificio) if self._layers_de is not None else None

    def _mostra(self):
        """Peca → aparece, pelos layers; None com todos ligados."""
        layers = self.layers
        pelos_layers = None if layers is None or not layers.estado.esconde else lambda p: layers.visivel(p.id, p.tipo)
        if not self.quadro.unifilar:
            return pelos_layers
        ficam = un.chapas_a_vista(self.edificio)
        return lambda p: (p.tipo not in av.DETALHES or p.id in ficam) and (pelos_layers is None or pelos_layers(p))

    def layers_mudaram(self) -> None:
        self._mostrar(so_layers=True)                      # MT.2: o modelo é o mesmo que está na tela

    def avisar(self, texto: str) -> None:
        self.statusBar().showMessage(texto, 8000)

    # --- a janela principal ---------------------------------------------------------------------------------------
    def aplicar(self, diferenca) -> None:
        """Uma diferença do modelo, desta janela ou de outra tela. Várias seguidas refazem o desenho uma vez."""
        if not diferenca.edificio_id or diferenca.edificio_id == self.edificio.id:
            self._lida = None
            self._solidos.mudou(diferenca)
            self._pegas = None
            self._por_diferenca = True
            self._refazer.start(0)
            if self.conferencia is not None:
                self.conferencia.modelo_mudou(diferenca)
            if self.janela_posicao is not None:
                self.janela_posicao.recarregar()
            if self.janela_curva is not None:
                self.janela_curva.recarregar()

    def depois_do_comando(self, fazer) -> None:
        """`fazer` depois do quadro com o resultado do comando (MT.1); sem mudança a mostrar, depois do próximo quadro."""
        if self._refazer.isActive():
            self._depois_do_comando.append(fazer)
        else:
            self.quadro.depois_de_pintar(fazer)

    def closeEvent(self, ev) -> None:  # noqa: N802
        self.fechada.emit(self)
        super().closeEvent(ev)


def _com_perfil(lance, perfil: str):
    from estructo.modelo.elementos import sincronizar_perfil
    novo = replace(lance, perfil=perfil)
    sincronizar_perfil(novo)
    return novo
