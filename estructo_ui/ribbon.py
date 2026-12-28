"""Ribbon por etapa (ADR-0003): 10 etapas (rev. 3), abas de cada etapa com a aba Ver comum, grupos em
ordem fixa, comandos grandes e pequenos (até 3 por coluna).

O Qt não tem ribbon nativo (ADR-0002); este widget é montado a partir de uma descrição
declarativa (`ETAPAS`, `ABA_VER`, `CONTEXTUAIS`). O registro de comandos (B.4) lê a mesma
declaração. Limites de crescimento em ACESSO-FERRAMENTAS seção 5 (`LIMITES`, conferidos em teste).
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QSizePolicy, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from estructo_ui import expandir_ao_passar

# I2 (revisão do código, 10/12/2026): a declaração sem Qt fica em `ribbon_dados` e as etapas em `ribbon_etapas/`, um
# arquivo por etapa; os nomes continuam importáveis daqui
from estructo_ui.ribbon_dados import (  # noqa: F401 (reexportados)
    ABA_VER, COEFICIENTES, COMANDOS_EM_VARIAS_ABAS, GRANDE, GRUPO_INTERFACE, ITENS_ABA_ESPACOSA, LIMITES, PEQUENO,
    RIGIDEZ, AbaContextual, AbaRibbon, Etapa, GrupoRibbon, ItemRibbon, _dimensionamento, _g, _grupo_editar_elementos,
    _l, _p, tamanhos_na_tela,
)
from estructo_ui.ribbon_etapas import ETAPAS
from estructo_ui.tema import CORES, ESPACOS, TIPOGRAFIA
from estructo_ui.tema.qt import icone

COMANDO_MODIFICAR = "comando.modificar"   # comum às abas "Colocar": encerra o comando ativo

# IU.1 (28/11/2026): seleção destes tipos na árvore mostra a aba contextual sem trazê-la à frente; a aba da etapa,
# com os comandos de trabalho, continua ativa (o edifício fica selecionado quase sempre depois de abrir o projeto)
CONTEXTO_SEM_FRENTE = frozenset({"edificio", "pavimento", "material", "secao"})

# Comandos de elemento: só na aba contextual (3.5); o mecanismo entra na D.2B.3.
CONTEXTUAIS: tuple[AbaContextual, ...] = (
    AbaContextual("edificio", "Edifício", (GrupoRibbon("Edifício", (_g("edificio.editar", "Editar edifício",
                                                                         "editar_edificio"),)),)),
    AbaContextual("pavimento", "Pavimento", (
        GrupoRibbon("Pavimento", (_g("pavimento.editar", "Editar pavimentos", "editar_pavimentos"),)),
        GrupoRibbon("Trabalho", (_g("pavimento.tornar_atual", "Pavimento de trabalho", "pavimento",
                                    palavras=("atual", "ativar")),)),
    )),
    AbaContextual("material", "Material", (GrupoRibbon("Material", (_g("material.editar", "Editar materiais",
                                                                       "materiais"),)),)),
    AbaContextual("secao", "Seção", (GrupoRibbon("Seção", (_g("secao.editar", "Editar seções", "editar_secoes"),)),)),
    AbaContextual("viga", "Viga", (GrupoRibbon("Tipo", (_g("vigas.editar", "Editar viga", "editar_viga"),)),
                                   GrupoRibbon("Apoios", (_g("vigas.apoios", "Apoios", "apoios_viga"),)))),
    AbaContextual("pilar", "Pilar", (GrupoRibbon("Tipo", (_g("pilares.editar", "Editar pilar", "editar_pilar"),)),
                                     GrupoRibbon("Pavimentos", (_g("pilares.nascer_morrer", "Nasce / morre",
                                                                   "nasce_morre"),)))),
    AbaContextual("laje", "Laje", (GrupoRibbon("Tipo", (_g("lajes.editar", "Editar laje", "editar_laje"),)),
                                   GrupoRibbon("Aberturas", (_g("lajes.aberturas", "Aberturas", "abertura"),)))),
    # Comando de criação ativo (D.2R, pedido de 07/11/2026, como o "Modificar | Colocar" do Revit): ao clicar em
    # Pilar, Viga ou Laje o ribbon mostra só as ferramentas daquele comando; Modificar (ou Esc) encerra e volta.
    # Os modos de desenho são lançamento gráfico (G05A): por ora "em construção".
    *(AbaContextual(f"colocar_{tipo}", f"Colocar {tipo}", (
        GrupoRibbon("Selecionar", (_g(COMANDO_MODIFICAR, "Modificar", "selecionar", palavras=("encerrar", "esc")),)),
        GrupoRibbon("Desenhar", modos),
    )) for tipo, modos in (
        ("pilar", (_g("colocar.pilar.ponto", "Ponto", "pilar_ponto"),
                   # o mesmo comando da aba Pilares › Criar (caminho derivado, regra 3.1.1)
                   _p("pilares.inserir_em_eixos", "Pilares nos cruzamentos de eixos", "pilares_em_eixos"),
                   _p("colocar.pilar.janela", "Vários em janela", "pilares_janela"))),
        ("viga", (_g("colocar.viga.linha", "Linha", "viga_linha"),
                  _p("colocar.viga.cadeia", "Em cadeia", "viga_cadeia"),
                  _p("colocar.viga.entre_pilares", "Entre pilares", "viga_entre_pilares"))),
        ("laje", (_g("colocar.laje.contorno", "Contorno", "laje_contorno"),
                  _p("colocar.laje.ponto_interno", "Ponto interno", "laje_ponto_interno"),
                  _p("colocar.laje.retangulo", "Retângulo", "laje_retangulo"))),
    )),
)
# Comando de criação → aba "Modificar | Colocar <tipo>"
CONTEXTO_DO_COMANDO = {"modelagem.pilar": "colocar_pilar", "modelagem.viga": "colocar_viga",
                       "modelagem.laje": "colocar_laje"}

# Todas as abas fixas, sem repetição: as das etapas e a Ver no fim.
ABAS: tuple[AbaRibbon, ...] = tuple(aba for etapa in ETAPAS for aba in etapa.abas) + (ABA_VER,)


def etapa(numero: int) -> Etapa:
    for e in ETAPAS:
        if e.numero == numero:
            return e
    raise KeyError(f"etapa inexistente: {numero}")


def quebrar_rotulo(rotulo: str, limite: int = 10) -> str:
    """Rótulo de botão grande em até duas linhas (D.2R): quebra no espaço mais perto do meio, para o
    ribbon caber sem cortar o texto ("Pavi…tual"). Rótulos curtos ficam numa linha."""
    if len(rotulo) <= limite or " " not in rotulo:
        return rotulo
    meio = len(rotulo) / 2
    espacos = [i for i, ch in enumerate(rotulo) if ch == " "]
    i = min(espacos, key=lambda k: abs(k - meio))
    return rotulo[:i] + "\n" + rotulo[i + 1:]


def _capacidades_pequenos(tamanhos: list[str]) -> list[int]:
    """AB.1 (06/12/2026): quantos botões pequenos cabem na coluna de cada botão. Uma sequência de n pequenos ocupa
    ceil(n/3) colunas com as alturas repartidas por igual (4 → 2 + 2, 5 → 3 + 2, 7 → 3 + 2 + 2), em vez de 3 + 1,
    que deixava um botão sozinho no alto da última coluna."""
    capacidade = [0] * len(tamanhos)
    i = 0
    while i < len(tamanhos):
        if tamanhos[i] == GRANDE:
            i += 1
            continue
        j = i
        while j < len(tamanhos) and tamanhos[j] != GRANDE:
            j += 1
        n = j - i
        colunas = -(-n // 3)
        alturas = [n // colunas + (1 if c < n % colunas else 0) for c in range(colunas)]
        k = i
        for altura in alturas:
            for _ in range(altura):
                capacidade[k] = altura
                k += 1
        i = j
    return capacidade


class _Grupo(QWidget):
    """Grupo da ribbon em três tamanhos (R.13, 24/12/2026), do maior ao menor: inteiro; compacto, com os botões
    pequenos só no ícone (o nome fica na dica, e o comando continua a um clique); recolhido num botão com menu."""

    def __init__(self, grupo: GrupoRibbon, ao_acionar, ao_pedir_criterios=None, tamanhos=None) -> None:
        super().__init__()
        tamanhos = tamanhos or [i.tamanho for i in grupo.itens]
        self.lancador: QToolButton | None = None
        self.setObjectName(f"grupoRibbon_{grupo.nome}")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)   # o grupo não é espremido
        externo = QHBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)
        # Grupo recolhido (como no Revit e no Office): sem largura para todos os grupos, os da direita viram um botão
        # com o nome do grupo e um menu com os comandos; assim nenhum rótulo é cortado ("Pav…to atual").
        self.recolhido_botao = QToolButton()
        self.recolhido_botao.setObjectName(f"grupoRecolhido_{grupo.nome}")
        self.recolhido_botao.setText(quebrar_rotulo(grupo.nome))
        self.recolhido_botao.setIcon(icone(grupo.itens[0].icone))
        self.recolhido_botao.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
        self.recolhido_botao.setProperty("grande", True)
        self.recolhido_botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.recolhido_botao.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.recolhido_botao.setAutoRaise(True)
        self.recolhido_botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.recolhido_botao.setToolTip(f"{grupo.nome}: comandos do grupo")
        self.menu_recolhido = QMenu(self.recolhido_botao)
        self.menu_recolhido.aboutToShow.connect(self._montar_menu)
        self.recolhido_botao.setMenu(self.menu_recolhido)
        expandir_ao_passar.ligar(self.recolhido_botao)  # J.25: o grupo recolhido também abre ao parar o mouse
        self.recolhido_botao.hide()
        externo.addWidget(self.recolhido_botao, 0, Qt.AlignmentFlag.AlignTop)
        self.conteudo = QWidget()
        externo.addWidget(self.conteudo)
        coluna = QVBoxLayout(self.conteudo)
        coluna.setContentsMargins(4, 2, 4, 2)
        coluna.setSpacing(2)
        linha = self._linha = QHBoxLayout()
        linha.setSpacing(2)
        pequenos: QGridLayout | None = None
        n_pequenos = 0
        self.botoes: dict[str, QToolButton] = {}
        self.listas: dict[str, QMenu] = {}
        self.rotulos = {item.id: item.rotulo for item in grupo.itens}
        self.dica_original: dict[str, str] = {}
        self.compacto = False
        self._pequenos: list[QToolButton] = []
        self.ocultos: set[str] = set()       # cópias escondidas das opções de lista (só para busca e atalhos)
        self.separador: QFrame | None = None  # linha à esquerda do grupo na página (some com o grupo)
        capacidade = _capacidades_pequenos([t for i, t in zip(grupo.itens, tamanhos) if not i.lista_de])
        k_item = -1
        cap_coluna = 3
        for item, tamanho in zip(grupo.itens, tamanhos):
            if item.lista_de:                  # entra no menu do botão dono (montado abaixo)
                continue
            k_item += 1
            botao = QToolButton()
            botao.setObjectName(item.id)
            botao.setText(item.rotulo)
            botao.setIcon(icone(item.icone))
            botao.setToolTip("Modificar: encerra o comando (Esc)" if item.id == COMANDO_MODIFICAR else item.rotulo)
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda _=False, i=item.id: ao_acionar(i))
            botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)   # nunca encolhe nem corta o rótulo
            if tamanho == GRANDE:
                botao.setText(quebrar_rotulo(item.rotulo))   # D.2R: duas linhas, como no Revit
                botao.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                botao.setProperty("grande", True)     # AB.1: a seta da lista fica embaixo, centrada (QSS)
                botao.setMinimumWidth(60)
                linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignTop)
                pequenos = None
            else:
                botao.setIconSize(QSize(ESPACOS.icone_pequeno_px, ESPACOS.icone_pequeno_px))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                if pequenos is None or n_pequenos == cap_coluna:
                    cap_coluna = capacidade[k_item]
                    container = QWidget()
                    pequenos = QGridLayout(container)
                    pequenos.setContentsMargins(0, 0, 0, 0)
                    pequenos.setSpacing(0)
                    linha.addWidget(container, 0, Qt.AlignmentFlag.AlignTop)
                    n_pequenos = 0
                pequenos.addWidget(botao, n_pequenos, 0, Qt.AlignmentFlag.AlignLeft)
                self._pequenos.append(botao)
                n_pequenos += 1
            self.botoes[item.id] = botao
        for item in grupo.itens:
            if not item.lista_de or item.lista_de not in self.botoes:
                continue
            dono = self.botoes[item.lista_de]
            menu = self.listas.get(item.lista_de)
            if menu is None:                   # o próprio dono é a primeira opção da lista
                menu = self.listas[item.lista_de] = QMenu(dono)
                menu.setObjectName(f"lista_{item.lista_de}")
                acao = menu.addAction(dono.icon(), dono.text().replace("\n", " "))
                acao.setData(item.lista_de)
                acao.triggered.connect(lambda _=False, i=item.lista_de: ao_acionar(i))
                dono.setMenu(menu)
                dono.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
                expandir_ao_passar.ligar(dono)          # J.25: a lista abre ao parar o mouse no botão
            acao = menu.addAction(icone(item.icone), item.rotulo)
            acao.setData(item.id)
            acao.triggered.connect(lambda _=False, i=item.id: ao_acionar(i))
            oculto = QToolButton(self)         # para a busca, os atalhos e o recolhimento acharem o comando
            oculto.setObjectName(item.id)
            oculto.setText(item.rotulo)
            oculto.setIcon(icone(item.icone))
            oculto.clicked.connect(lambda _=False, i=item.id: ao_acionar(i))
            oculto.hide()
            self.ocultos.add(item.id)
            self.botoes[item.id] = oculto
        coluna.addLayout(linha, 1)
        rodape = QHBoxLayout()
        rodape.setSpacing(0)
        rotulo = QLabel(grupo.nome)
        rotulo.setProperty("class", "rotuloGrupoRibbon")
        rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rodape.addWidget(rotulo, 1)
        if grupo.criterios and ao_pedir_criterios is not None:
            # ⚙ no canto do grupo (3.1.2): abre a Central filtrada nos critérios deste grupo
            self.lancador = QToolButton()
            self.lancador.setObjectName("lancadorCriterios")
            self.lancador.setIcon(icone("lancador"))     # canto com seta, como o lançador de caixa do Office
            self.lancador.setIconSize(QSize(10, 10))
            self.lancador.setAutoRaise(True)
            self.lancador.setToolTip(f"Critérios de {grupo.nome}")
            self.lancador.clicked.connect(lambda _=False: ao_pedir_criterios(grupo.nome, grupo.criterios))
            rodape.addWidget(self.lancador, 0, Qt.AlignmentFlag.AlignRight)
        coluna.addLayout(rodape)

    @property
    def recolhido(self) -> bool:
        return self.conteudo.isHidden()

    def recolher(self, sim: bool) -> None:
        self.conteudo.setVisible(not sim)
        self.recolhido_botao.setVisible(sim)

    def compactar(self, sim: bool) -> None:
        if sim == self.compacto:
            return
        self.compacto = sim
        estilo = Qt.ToolButtonStyle.ToolButtonIconOnly if sim else Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        for botao in self._pequenos:
            botao.setToolButtonStyle(estilo)
        self._refazer_medidas()

    def _refazer_medidas(self) -> None:
        # a medida do grupo só se refaria no próximo ciclo de layout; aqui ela é lida logo em seguida, e o Qt não
        # invalida os layouts de dentro para fora
        for coluna in {b.parentWidget() for b in self._pequenos}:
            coluna.layout().invalidate()
            coluna.updateGeometry()
        self._linha.invalidate()
        self.conteudo.layout().invalidate()
        self.conteudo.updateGeometry()
        self.layout().invalidate()
        self.updateGeometry()

    def larguras(self) -> tuple[int, int, int]:
        """Larguras do grupo inteiro, compacto e recolhido."""
        self._refazer_medidas()                  # na 1ª visita à aba, a guardada é a de antes da folha de estilo
        antes, medidas = self.compacto, []
        for sim in (False, True):
            self.compactar(sim)
            medidas.append(self.conteudo.sizeHint().width())
        self.compactar(antes)
        return medidas[0], medidas[1], self.recolhido_botao.sizeHint().width()

    def _da_lista(self, botao) -> bool:
        return any(a.data() == botao.objectName() for m in self.listas.values() for a in m.actions())

    def _montar_menu(self) -> None:
        self.menu_recolhido.clear()
        for botao in self.botoes.values():
            if botao.isHidden() and not self._da_lista(botao):   # comando de funcionalidade desligada
                continue
            acao = self.menu_recolhido.addAction(botao.icon(), botao.text().replace("\n", " "))
            acao.setEnabled(botao.isEnabled())
            acao.setCheckable(botao.isCheckable())
            acao.setChecked(botao.isChecked())
            acao.setToolTip(botao.toolTip())
            acao.triggered.connect(botao.click)

    def marcar_em_construcao(self, implementado: Callable[[str], bool], ocultar: bool = False,
                             disponivel: Callable[[str], bool] = lambda _i: True) -> None:
        """P.10: bloqueia os botões e as opções de lista cujo comando ainda não tem ação. Com `ocultar` (preferência
        «Ocultar comandos em construção», D-640 lote 4), eles somem do ribbon e o grupo sem nenhum some junto."""
        for id_, botao in self.botoes.items():
            dica = self.dica_original.setdefault(id_, botao.toolTip())
            pronto = implementado(id_)
            menu = self.listas.get(id_)
            if menu is not None:
                for acao in menu.actions():
                    ok = implementado(acao.data())
                    acao.setEnabled(ok)
                    texto = acao.text().removesuffix(" (em construção)")
                    acao.setText(texto if ok else f"{texto} (em construção)")
                pronto = pronto or any(implementado(a.data()) for a in menu.actions())
            botao.setEnabled(pronto)
            rotulo = self.rotulos.get(id_, dica)
            botao.setToolTip(dica if pronto else f"<b>{rotulo}</b><br>Comando ainda em construção")
            if id_ not in self.ocultos:
                botao.setVisible(disponivel(id_) and (pronto or not ocultar))
            if menu is not None and ocultar:
                for acao in menu.actions():
                    acao.setVisible(implementado(acao.data()))
            elif menu is not None:
                for acao in menu.actions():
                    acao.setVisible(True)
        algum = any(not b.isHidden() for i, b in self.botoes.items() if i not in self.ocultos)
        self.setVisible(algum)


class _LinhaSemAperto(QHBoxLayout):
    """Linha da página do ribbon que nunca espreme os grupos abaixo do mínimo: em tela estreita demais até para os
    grupos recolhidos, o que sobra fica além da borda direita, sem cortar rótulos."""

    def setGeometry(self, retangulo) -> None:  # noqa: N802 (nome do Qt)
        retangulo = QRect(retangulo)
        retangulo.setWidth(max(retangulo.width(), self.minimumSize().width()))
        super().setGeometry(retangulo)


ALTURA_RIBBON = 140   # D.2R: rótulos grandes em duas linhas (texto de 9 pt); AB.1: 130 → 140 com ícones de 32 px


def altura_ribbon() -> int:
    """IU.3: a altura cresce com o tamanho do texto das Configurações (rótulo em duas linhas, três botões pequenos
    empilhados e o nome do grupo); 9 pt é a altura de antes."""
    return ALTURA_RIBBON + 9 * max(TIPOGRAFIA.tamanho_base_pt - 9, 0)


class Ribbon(QTabWidget):
    """Abas da etapa atual mais a Ver (3.4). As páginas são montadas uma vez; trocar de etapa
    só troca quais estão à vista, de modo que `botoes` tem todos os comandos do ribbon."""
    comandoAcionado = Signal(str)
    criteriosPedidos = Signal(str, tuple)   # assunto (nome do grupo), chaves de critério

    def __init__(self, etapas: tuple[Etapa, ...] = ETAPAS, ver: AbaRibbon = ABA_VER,
                 contextuais: tuple[AbaContextual, ...] = CONTEXTUAIS) -> None:
        super().__init__()
        self.setObjectName("ribbon")
        self.setDocumentMode(True)
        self.botoes: dict[str, QToolButton] = {}
        self._grupos: list[_Grupo] = []      # todos os grupos montados, com as cópias das abas contextuais
        self.implementado: Callable[[str], bool] = lambda _i: True   # P.10: troca a janela pelo registro
        self.ocultar_em_construcao = False      # D-640, lote 4: preferência do usuário
        self.lancadores: dict[tuple[str, str], QToolButton] = {}   # (aba, grupo) → ⚙
        self._etapas = {e.numero: e for e in etapas}
        # chave pela própria aba: nomes podem repetir em etapas diferentes (Pilares no Modelo e no
        # Dimensionamento, D.2L)
        self._paginas: dict[AbaRibbon, QWidget] = {}
        for aba in [a for e in etapas for a in e.abas] + [ver]:
            self._paginas[aba] = self._pagina(aba)
        self._contextuais = {c.tipo: (c, self._pagina(AbaRibbon(c.nome, c.grupos))) for c in contextuais}
        self._ver = ver
        self.etapa_atual = 0
        self.contexto_atual: str | None = None
        self._aba_antes_do_contexto = 0
        self.ligadas: set[str] | None = None   # None: sem projeto, tudo à vista
        self.fora_do_tipo: frozenset[str] = frozenset()   # MET.20a: comandos fora do tipo de estrutura
        self._funcionalidade_do_botao = {i.id: i.funcionalidade for e in etapas for a in e.abas
                                         for g in a.grupos for i in g.itens if i.funcionalidade}
        self.setFixedHeight(altura_ribbon())
        # Ribbon minimizado (D.2R): só a linha de abas; duplo clique numa aba (ou Ctrl+F1) alterna.
        # Uma aba contextual abre o painel enquanto estiver à vista, como no Revit.
        self.minimizado = False
        self.tabBarDoubleClicked.connect(lambda _i: self.minimizar(not self.minimizado))
        self.currentChanged.connect(lambda _i: self.ajustar_grupos())
        self.mostrar_etapa(etapas[0].numero)

    def ancora(self, chave: str) -> QToolButton:
        """Botão à vista para posicionar o menu de um comando: o próprio botão ou, com o grupo recolhido, o botão do
        grupo."""
        botao = self.botoes[chave]
        grupo = botao.parent()
        while grupo is not None and not isinstance(grupo, _Grupo):
            grupo = grupo.parent()
        return grupo.recolhido_botao if grupo is not None and grupo.recolhido else botao

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        # só a largura decide o recolhimento (a altura é fixa); um resize sem mudança de largura, vindo do próprio
        # recolhimento, não pode disparar outro ajuste (evita ciclo de layout)
        if evento.size().width() != evento.oldSize().width():
            self.ajustar_grupos()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().showEvent(evento)
        # IU.6 (28/11/2026): o ajuste feito antes de a janela aparecer mede o layout ainda sem tamanho e recolhia
        # todos os grupos na tela inicial; ao aparecer, mede de novo com a largura real
        QTimer.singleShot(0, self.ajustar_grupos)

    def ajustar_grupos(self, largura: int | None = None) -> None:
        """Faz a aba atual caber na largura, sem cortar rótulo (R.13): da direita para a esquerda, primeiro os botões
        pequenos ficam só no ícone; se ainda falta, o grupo vira um botão com menu; a sobra volta para os da esquerda."""
        pagina = self.currentWidget()
        if pagina is None or getattr(self, "_ajustando", False):
            return
        self._ajustando = True
        try:
            self._ajustar_grupos(pagina, self.width() if largura is None else largura)
        finally:
            self._ajustando = False

    def _ajustar_grupos(self, pagina: QWidget, largura: int) -> None:
        grupos = [g for g in pagina.findChildren(_Grupo) if not g.isHidden()]
        # largura somada à mão: o sizeHint da página só se atualiza depois do próximo ciclo de layout
        for w in pagina.findChildren(QWidget):   # o que nunca apareceu ainda não tem a fonte da folha de estilo
            w.ensurePolished()
        larguras = {g: g.larguras() for g in grupos}
        layout = pagina.layout()
        margens = layout.contentsMargins()
        itens = [layout.itemAt(k) for k in range(layout.count())]
        widgets = [i.widget() for i in itens if i.widget() is not None and not i.widget().isHidden()]
        fixo = (margens.left() + margens.right() + layout.spacing() * max(len(widgets) - 1, 0)
                + sum(w.sizeHint().width() for w in widgets if not isinstance(w, _Grupo)))
        tamanho = dict.fromkeys(grupos, 0)       # 0 inteiro, 1 compacto, 2 recolhido

        def total() -> int:
            return fixo + sum(larguras[g][t] for g, t in tamanho.items())
        for menor in (1, 2):
            for g in reversed(grupos):
                if total() <= largura:
                    break
                if larguras[g][menor] < larguras[g][tamanho[g]]:
                    tamanho[g] = menor
        for g in grupos:                         # recolher um grupo largo pode deixar sobra para outro
            for maior in range(tamanho[g]):
                if total() - larguras[g][tamanho[g]] + larguras[g][maior] <= largura:
                    tamanho[g] = maior
                    break
        for g in grupos:
            g.recolher(tamanho[g] == 2)
            g.compactar(tamanho[g] == 1)
            g._refazer_medidas()
        # conferência com o layout de verdade (fontes e estilos da plataforma): se ainda não cabe, recolhe mais um
        for g in reversed(grupos):
            layout.invalidate()
            layout.activate()
            if pagina.sizeHint().width() <= largura:
                break
            if not g.recolhido:
                g.recolher(True)
                g._refazer_medidas()

    def minimizar(self, sim: bool) -> None:
        self.minimizado = bool(sim)
        self._ajustar_altura()

    def _ajustar_altura(self) -> None:
        recolhido = self.minimizado and self.contexto_atual is None
        self.setFixedHeight(self.tabBar().sizeHint().height() if recolhido else altura_ribbon())

    def _pagina(self, aba: AbaRibbon) -> QWidget:
        pagina = QWidget()
        pagina.setObjectName("paginaRibbon")
        # a página não impõe largura mínima à janela: os grupos é que recolhem quando falta espaço
        pagina.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        pagina.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = _LinhaSemAperto(pagina)
        linha.setContentsMargins(4, 4, 4, 2)
        linha.setSpacing(4)
        tamanhos = tamanhos_na_tela(aba)
        for i, grupo in enumerate(aba.grupos):
            if i:
                separador = QFrame()
                separador.setFrameShape(QFrame.Shape.VLine)
                separador.setObjectName("separadorGrupoRibbon")    # cor pelo tema (QSS), também no escuro
                separador.setProperty("grupo_seguinte", grupo.nome)
                linha.addWidget(separador)
            widget = _Grupo(grupo, self.comandoAcionado.emit, self.criteriosPedidos.emit, tamanhos[i])
            widget.separador = separador if i else None
            self._grupos.append(widget)
            for id_, botao in widget.botoes.items():
                # o botão da aba fixa vale como "o" botão do comando; as cópias das abas contextuais são caminhos
                if id_ not in aba.copias:
                    self.botoes.setdefault(id_, botao)
            if widget.lancador is not None:
                self.lancadores[(aba.nome, grupo.nome)] = widget.lancador
            linha.addWidget(widget)
        linha.addStretch(1)
        return pagina

    def disponivel(self, funcionalidade: str) -> bool:
        return not funcionalidade or self.ligadas is None or funcionalidade in self.ligadas

    def marcar_em_construcao(self, implementado: Callable[[str], bool] | None = None) -> None:
        """P.10 (pedido do Eng. Rodrigo, 13/11/2026): botão de comando ainda em construção fica bloqueado para clique,
        com a dica «em construção». Vale para os botões, as opções das listas e as cópias das abas contextuais. Um
        botão dono de lista fica clicável se alguma opção da lista já funciona; a opção dele, no menu, é que bloqueia."""
        if implementado is not None:
            self.implementado = implementado
        disponivel = lambda id_: (id_ not in self.fora_do_tipo                    # noqa: E731
                                  and self.disponivel(self._funcionalidade_do_botao.get(id_, "")))
        for grupo in self._grupos:
            grupo.marcar_em_construcao(self.implementado, self.ocultar_em_construcao, disponivel)
            if grupo.separador is not None:
                grupo.separador.setVisible(not grupo.isHidden())
        self._marcar_abas_sem_comando()

    def _marcar_abas_sem_comando(self) -> None:
        """R.13: a aba em que nenhum comando está pronto tem o nome em cinza, como os botões dela, e a dica diz por
        quê; não é preciso entrar nela para descobrir."""
        for i in range(self.count()):
            pagina = self.widget(i)
            aba = next((a for a, p in self._paginas.items() if p is pagina), None)
            if aba is None:                     # a contextual tem cor própria
                continue
            pronta = any(self.implementado(item.id) for g in aba.grupos for item in g.itens)
            self.tabBar().setTabTextColor(i, QColor() if pronta else QColor(CORES.texto_desabilitado))
            self.setTabToolTip(i, "" if pronta else "Comandos desta aba ainda em construção")

    def definir_ocultar_em_construcao(self, sim: bool) -> None:
        self.ocultar_em_construcao = bool(sim)
        self.marcar_em_construcao()
        self.ajustar_grupos()

    def definir_dicas(self, dicas: dict[str, str]) -> None:
        """Dicas ricas dos botões e das opções das listas (nome, atalho, o que faz, onde mora), por id de comando."""
        for grupo in self._grupos:
            for id_ in grupo.botoes:
                if id_ in dicas:
                    grupo.dica_original[id_] = dicas[id_]
            for menu in grupo.listas.values():
                menu.setToolTipsVisible(True)
                for acao in menu.actions():
                    if acao.data() in dicas:
                        acao.setToolTip(dicas[acao.data()])
        self.marcar_em_construcao()

    def aplicar_funcionalidades(self, ligadas: set[str] | None) -> None:
        """Esconde abas e botões de funcionalidades desligadas (3.12); None mostra tudo."""
        self.ligadas = None if ligadas is None else set(ligadas)
        self._refazer_abas()

    def definir_fora_do_tipo(self, ids: frozenset[str]) -> None:
        """MET.20a: esconde os comandos `ids`, que não servem ao tipo de estrutura do edifício de trabalho, e as abas em
        que não sobra nenhum."""
        if ids == self.fora_do_tipo:
            return
        self.fora_do_tipo = frozenset(ids)
        self._refazer_abas()

    def aba_a_vista(self, aba: AbaRibbon) -> bool:
        return self.disponivel(aba.funcionalidade) and any(
            i.id not in self.fora_do_tipo and i.id not in COMANDOS_EM_VARIAS_ABAS and i.id not in aba.copias for g in aba.grupos for i in g.itens)

    def etapa_a_vista(self, numero: int) -> bool:
        return not self.fora_do_tipo or any(self.aba_a_vista(a) for a in self._etapas[numero].abas)

    def _refazer_abas(self) -> None:
        for id_, funcionalidade in self._funcionalidade_do_botao.items():
            self.botoes[id_].setVisible(self.disponivel(funcionalidade) and id_ not in self.fora_do_tipo)
        self.marcar_em_construcao()             # grupos sem botão à vista somem; em construção segue a preferência
        if self.etapa_atual:
            aba = self.tabText(self.currentIndex())
            numero, self.etapa_atual = self.etapa_atual, 0
            self.mostrar_etapa(numero)
            nomes = self.nomes_das_abas()
            if aba in nomes:
                self.setCurrentIndex(nomes.index(aba))

    def mostrar_etapa(self, numero: int) -> None:
        if numero == self.etapa_atual:
            return
        etapa_ = self._etapas[numero]
        self.blockSignals(True)
        while self.count():
            self.removeTab(0)   # a página continua viva; só sai de vista
        for aba in etapa_.abas + (self._ver,):
            if self.aba_a_vista(aba):
                self.addTab(self._paginas[aba], aba.nome)
        self._marcar_abas_sem_comando()
        self.setCurrentIndex(0)
        self.etapa_atual = numero
        contexto, self.contexto_atual = self.contexto_atual, None
        self._aba_antes_do_contexto = 0
        # a seleção continua e a aba contextual também, mas a etapa abre na primeira aba dela (IU.1, 28/11/2026):
        # antes, com o edifício selecionado, toda etapa abria em «Modificar | Edifício», escondendo os comandos
        self.mostrar_contexto(contexto, ativar=False)
        self.blockSignals(False)
        self.currentChanged.emit(self.currentIndex())

    # --- aba contextual (3.5) --------------------------------------------------------------
    @staticmethod
    def rotulo_contextual(nome: str) -> str:
        return f"Modificar | {nome}"

    def mostrar_contexto(self, tipo: str | None, ativar: bool | None = None) -> None:
        """Mostra a aba `Modificar | <tipo>` à direita; `None` tira a aba e volta à aba em que o usuário estava.

        A aba vai à frente só com `ativar` (padrão: os tipos fora de `CONTEXTO_SEM_FRENTE`: elementos e comandos de
        colocar). Edifício, pavimento, material e seção aparecem à direita sem tirar a aba da etapa (IU.1)."""
        if tipo is not None and tipo not in self._contextuais:
            tipo = None
        if tipo == self.contexto_atual:
            return
        if self.contexto_atual is not None:
            self.removeTab(self.count() - 1)
            self.setCurrentIndex(min(self._aba_antes_do_contexto, self.count() - 1))
        self.contexto_atual = tipo
        self._ajustar_altura()
        if tipo is None:
            return
        contextual, pagina = self._contextuais[tipo]
        self._aba_antes_do_contexto = self.currentIndex()
        indice = self.addTab(pagina, self.rotulo_contextual(contextual.nome))
        # IU.6: petroleo_aba (o tom do sublinhado da aba ativa), que no tema escuro é claro o bastante para ler
        self.tabBar().setTabTextColor(indice, QColor(CORES.petroleo_aba))
        if ativar is None:
            ativar = tipo not in CONTEXTO_SEM_FRENTE
        if ativar:
            self.setCurrentIndex(indice)

    def nomes_das_abas(self) -> list[str]:
        return [self.tabText(i) for i in range(self.count())]
