"""Vista 3D em janela própria no layout do Trimble Connect (G.2 / VIS-05; thread «Visualizador 3D», 27/11/2026).

Pedido do Eng. Rodrigo (27/11/2026 18h38–18h40 Cuiabá): «reproduzir um visualizador 3D equivalente (idêntico) ao
Trimble Connect», com o mesmo padrão de qualidade, cores, sombras e cortes, mantendo o cubo de navegação padrão do
Estructo (#620). Referência: o Trimble Connect Web do Eng. Rodrigo (capturas e notas fora do repositório, em
`/mnt/project-files/estructo/visualizador-3d/trimble/`). Só o arranjo e o comportamento são reproduzidos; ícones e
textos são do Estructo.

Arranjo (como o do Trimble Connect):
- barra de ferramentas única no alto: câmera, seleção, medir, corte, vistas padrão, projeção, mostrar tudo, fantasma,
  visibilidade, transparência, «Reinicializar modelo», configurações e tela cheia;
- trilho de ícones à esquerda, cada um abre um painel (Modelos, Camadas, Vistas, Organizador);
- painel Propriedades à direita, aberto pela barra de seleção;
- barra escura embaixo, no meio da vista, só com seleção: «n selecionado(s)», propriedades, enquadrar, cor e
  transparência, ocultar, ocultar outros e «Alterar visibilidade»;
- seleção com a face em tom de areia e a silhueta amarelo-ouro por cima de tudo; fundo cinza #EEEEEE.

A janela segue a seleção do projeto e as diferenças do modelo como as outras vistas 3D; ocultar, isolar, transparência,
cor e corte são dela (D-27). Fecha sozinha quando o edifício sai do projeto.
"""
from __future__ import annotations

import weakref
from collections import defaultdict

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QSplitter,
                               QStackedWidget, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget, QWidgetAction)

from estructo.estilo3d import EXIBICOES, OPACO
from estructo_ui.comandos import ATALHOS_PADRAO
from estructo_ui.tema.qt import icone
from estructo_ui.vista3d.widget import DICA_PECAS_EXATAS, Vista3D

# fundo da vista quando o estilo do projeto deixa o fundo no Automático: o cinza claro padrão do Trimble Connect
# (#EEEEEE, amostrado das capturas); o escuro do tema continua o do Estructo
FUNDO_JANELA = (0.933, 0.933, 0.933)

# vistas padrão do menu «Vistas» (as sete do Trimble Connect): rótulo e direção de onde se olha (None = axonométrica)
VISTAS_PADRAO = (("axon", "Vista axonométrica", None),
                 ("cima", "Vista de cima", (0, 0, 1)),
                 ("frontal", "Vista frontal", (0, -1, 0)),
                 ("esquerda", "Vista da esquerda", (-1, 0, 0)),
                 ("traseira", "Vista traseira", (0, 1, 0)),
                 ("direita", "Vista da direita", (1, 0, 0)),
                 ("baixo", "Vista de baixo", (0, 0, -1)))

# nomes dos tipos no plural, na árvore de Modelos e em Camadas
PLURAIS = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Sapata": "Sapatas", "Bloco": "Blocos",
           "Estaca": "Estacas", "Tubulão": "Tubulões", "Escada": "Escadas", "Muro": "Muros", "Cubeta": "Cubetas", "Enchimento": "Enchimentos",
           "VigaAlavanca": "Vigas alavanca", "Parede": "Paredes", "Capa": "Capas moldadas no local", "Painel": "Painéis de laje",
           "Enchimento do cálice": "Enchimentos dos cálices", "Consolo": "Consolos", "Barra metálica": "Barras metálicas",
           "Chapa metálica": "Chapas metálicas", "Parafusos": "Parafusos", "Furos": "Furos",
           "Fechamento": "Telhas e painéis"}

MODOS_CAMERA = (
    ("rotacionar", "Rotacionar", "Ctrl+U", "Arrastar com o botão esquerdo orbita em volta do modelo"),
    ("panorama", "Panorama", "Ctrl+I", "Arrastar com o botão esquerdo desloca a vista"),
    ("olhar", "Olhar em volta", "Ctrl+P", "Arrastar gira a vista no lugar, como virar a cabeça"),
    ("caminhar", "Modo caminhada", "Ctrl+O", "À altura dos olhos sobre o piso: arrastar para cima anda, para os lados "
     "vira; W A S D ou setas andam"),
    ("percurso", "Navegação em percurso", "Ctrl+A", "Voo: segure o botão esquerdo; afastar o mouse para cima ou para "
     "baixo dá a velocidade, para os lados vira; Q e E descem e sobem"))
ICONE_MODO_CAMERA = {"rotacionar": "rodar", "panorama": "mao", "olhar": "olhar_em_volta", "caminhar": "caminhada",
                     "percurso": "percurso"}

# câmera das vistas do Trimble Connect, ajustada pela silhueta do mesmo edifício (IFC v3, 28/11/2026): o campo de
# visão sai da proporção largura/altura das vistas frontal, de cima e esquerda (35° dá 0,640 / 1,191 / 0,594 contra
# 0,640 / 1,193 / 0,592 medidos); a distância, da altura na tela (0,783 contra 0,784 na frontal); o azimute e a
# elevação da axonométrica, da sobreposição das silhuetas (busca em grade, IoU 0,92; antes −50°/23°/49° davam 0,71)
AXON_AZIMUTE = -41.0
AXON_ELEVACAO = 18.0
AXON_CAMPO = 35.0
AXON_DISTANCIA = 1.601


ESPERA_SOMBRA_MS = 250       # idem, para a sombra do Detalhe BIM
ESPERA_PAINEIS_MS = 800      # depois do último comando, para os painéis acompanharem o modelo


def _nomes_rasos(edificio) -> dict[str, str]:
    """ID → nome do que está nas listas do edifício e dos pavimentos: o bastante para quase todos, sem a busca funda de `nomes_dos_elementos`."""
    return {x.id: getattr(x, "nome", "") for dono in (edificio, *edificio.pavimentos) for lista in vars(dono).values()
            if isinstance(lista, list) for x in lista if hasattr(x, "id")}


def nomes_dos_elementos(edificio) -> dict[str, str]:
    """ID → nome (P1, V3, L2…) de todo objeto do edifício que tem `id` e `nome` (busca rasa nos atributos)."""
    nomes: dict[str, str] = {}
    vistos: set[int] = set()

    def visitar(obj, prof: int = 0) -> None:
        if prof > 6 or obj is None or id(obj) in vistos or isinstance(obj, (str, int, float, bool, bytes)):
            return
        vistos.add(id(obj))
        if isinstance(obj, dict):
            for v in obj.values():
                visitar(v, prof + 1)
            return
        if isinstance(obj, (list, tuple, set, frozenset)):
            for v in obj:
                visitar(v, prof + 1)
            return
        if not hasattr(obj, "__dict__"):
            return
        i, n = getattr(obj, "id", None), getattr(obj, "nome", None)
        if isinstance(i, str) and isinstance(n, str) and n and i not in nomes:
            nomes[i] = n
        for v in vars(obj).values():
            visitar(v, prof + 1)

    visitar(edificio)
    return nomes


def _botao(pai, chave: str, nome_icone: str, dica: str, menu: QMenu | None = None,
           marcavel: bool = False) -> QToolButton:
    b = QToolButton(pai)
    b.setObjectName(f"tc_{chave}")
    b.setIcon(icone(nome_icone))
    b.setIconSize(QSize(20, 20))
    b.setToolTip(dica)
    b.setAutoRaise(True)
    b.setCheckable(marcavel)
    if menu is not None:
        b.setMenu(menu)
        b.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    return b


class _DaJanela:
    """Painel da janela 3D: guarda a janela por referência fraca (a janela guarda o painel)."""

    @property
    def janela(self) -> "JanelaVista3D":
        return self._ref_janela()


class PainelModelos(_DaJanela, QFrame):
    """Painel «Modelos»: o edifício como modelo, por pavimento e tipo, com o olho de cada nível. O clique no nome
    seleciona tudo o que está abaixo dele nesta vista (cor e transparência passam a valer só para aquilo)."""
    COL_NOME, COL_OLHO = 0, 1

    def __init__(self, janela: "JanelaVista3D") -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_modelos")
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        titulo = QLabel("Modelos")
        titulo.setObjectName("tc_titulo_painel")
        col.addWidget(titulo)
        sub = QLabel("Modelos abertos nesta vista")
        sub.setObjectName("tc_subtitulo_painel")
        col.addWidget(sub)
        # IFC das disciplinas para a compatibilização (27/11/2026): cada um independente, mesma origem; adicionar,
        # renomear, estilo, substituir o arquivo, enquadrar e excluir (o modelo estrutural não se renomeia nem exclui)
        self.ferramentas = QToolBar()
        self.ferramentas.setObjectName("tc_ferramentas_modelos")
        self.ferramentas.setIconSize(QSize(18, 18))
        self.acoes_modelo: dict[str, QAction] = {}
        for chave, nome_icone, rotulo, dica, acao in (
                ("adicionar", "importar_ifc", "Adicionar IFC…", "Carrega o IFC de outra disciplina (arquitetura, "
                 "hidráulica, sanitário, elétrica…) nesta vista, na mesma origem da estrutura",
                 lambda: self.janela.pedir_ifc()),
                ("renomear", "renomear_ifc", "Renomear", "Troca o nome do IFC escolhido",
                 lambda: self._no_escolhido(self.janela.pedir_renomear_ifc)),
                ("estilo", "estilo_ifc", "Estilo…", "Cor, transparência, arestas e disciplina do IFC escolhido (dois "
                 "cliques também)", lambda: self._no_escolhido(self.janela.editar_estilo_ifc)),
                ("substituir", "substituir_ifc", "Substituir arquivo…", "Troca o arquivo do IFC escolhido pela revisão "
                 "nova, mantendo nome, disciplina e estilo", lambda: self._no_escolhido(self.janela.pedir_substituir_ifc)),
                ("enquadrar", "enquadrar", "Enquadrar", "Enquadra a vista no modelo escolhido",
                 lambda: self.janela.enquadrar_modelo(self._id_escolhido())),
                ("excluir", "apagar", "Excluir", "Tira o IFC escolhido desta vista e do projeto (o arquivo fica onde "
                 "está). O 3D da estrutura não se exclui", lambda: self._no_escolhido(self.janela.pedir_excluir_ifc))):
            a = self.ferramentas.addAction(icone(nome_icone), rotulo)
            a.setObjectName(f"tc_modelo_{chave}")
            a.setToolTip(f"{rotulo.rstrip('…')}: {dica}")
            a.triggered.connect(acao)
            self.acoes_modelo[chave] = a
        col.addWidget(self.ferramentas)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("tc_arvore_modelos")
        self.arvore.setColumnCount(2)
        self.arvore.setHeaderHidden(True)
        self.arvore.setRootIsDecorated(True)
        self.arvore.setFrameShape(QFrame.Shape.NoFrame)
        self.arvore.header().setStretchLastSection(False)
        self.arvore.setColumnWidth(self.COL_OLHO, 28)
        from PySide6.QtWidgets import QHeaderView
        self.arvore.header().setSectionResizeMode(self.COL_NOME, QHeaderView.ResizeMode.Stretch)
        self.arvore.itemClicked.connect(self._clicado)
        self.arvore.itemDoubleClicked.connect(lambda item, _c: self._editar(item))
        self.arvore.currentItemChanged.connect(lambda *_: self._atualizar_botoes())
        col.addWidget(self.arvore, 1)

    ID_IFC = Qt.ItemDataRole.UserRole + 1

    def itens_ifc(self) -> list[QTreeWidgetItem]:
        itens = [self.arvore.topLevelItem(k) for k in range(self.arvore.topLevelItemCount())]
        return [i for i in itens if i.data(0, self.ID_IFC)]

    def montar_ifc(self) -> None:
        """Uma linha por IFC carregado, depois do modelo estrutural: amostra da cor, nome, disciplina e o olho."""
        from estructo_ui.vista3d.painel_ifc import amostra
        for item in self.itens_ifc():
            self.arvore.takeTopLevelItem(self.arvore.indexOfTopLevelItem(item))
        janela = self.janela
        for m in janela.modelos_ifc:
            erro = janela.erros_ifc.get(m.id)
            item = QTreeWidgetItem([f"{m.disciplina}  ·  {m.nome}", ""])
            item.setData(0, self.ID_IFC, m.id)
            item.setIcon(0, amostra(m.cor))
            item.setIcon(self.COL_OLHO, icone("olho" if m.visivel else "ocultar"))
            item.setToolTip(self.COL_OLHO, "Ocultar" if m.visivel else "Mostrar")
            item.setToolTip(0, erro or f"{m.caminho}\nDois cliques: estilo (cor, transparência, arestas)")
            if erro:
                item.setForeground(0, QColor("#C62828"))
            self.arvore.addTopLevelItem(item)
        self._atualizar_botoes()

    def _id_escolhido(self) -> str | None:
        item = self.arvore.currentItem()
        return item.data(0, self.ID_IFC) if item is not None else None

    def _atualizar_botoes(self) -> None:
        escolhido = bool(self._id_escolhido())
        for chave in ("renomear", "estilo", "substituir", "excluir"):
            self.acoes_modelo[chave].setEnabled(escolhido)       # só IFC; a estrutura não se renomeia nem exclui
        self.acoes_modelo["enquadrar"].setEnabled(self.arvore.currentItem() is not None)

    def _no_escolhido(self, funcao) -> None:
        if self._id_escolhido():
            funcao(self._id_escolhido())

    def _editar(self, item: QTreeWidgetItem) -> None:
        if item.data(0, self.ID_IFC):
            self.janela.editar_estilo_ifc(item.data(0, self.ID_IFC))

    def montar(self) -> None:
        """Edifício → pavimentos (de cima para baixo) → tipos → elementos, pelos sólidos da cena."""
        cena = self.janela.vista.cena
        e = cena.edificio
        self.arvore.clear()
        if e is None:
            return
        nomes = _nomes_rasos(e)
        if not nomes.keys() >= cena.por_elemento.keys():
            nomes = nomes_dos_elementos(e)
        pavs = sorted(e.pavimentos, key=lambda p: getattr(p, "cota", 0.0), reverse=True)
        por_pav: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        for eid, prismas in cena.por_elemento.items():
            for p in prismas:
                por_pav[p.pavimento_id][p.tipo].add(eid)
        raiz = QTreeWidgetItem([e.nome or "Edifício", ""])
        raiz.setData(0, Qt.ItemDataRole.UserRole, frozenset(cena.por_elemento))
        raiz.setToolTip(0, "Modelo estrutural do Estructo (clique: seleciona o modelo inteiro)")
        self.arvore.addTopLevelItem(raiz)
        for pav in pavs:
            tipos = por_pav.get(pav.id)
            if not tipos:
                continue
            ids_pav = frozenset().union(*tipos.values())
            item_pav = QTreeWidgetItem([pav.nome, ""])
            item_pav.setData(0, Qt.ItemDataRole.UserRole, ids_pav)
            raiz.addChild(item_pav)
            for tipo in sorted(tipos):
                ids = frozenset(tipos[tipo])
                item_tipo = QTreeWidgetItem([f"{PLURAIS.get(tipo, tipo)} ({len(ids)})", ""])
                item_tipo.setData(0, Qt.ItemDataRole.UserRole, ids)
                item_pav.addChild(item_tipo)
                for eid in sorted(ids, key=lambda i: (nomes.get(i, "~"), i)):
                    item = QTreeWidgetItem([nomes.get(eid, tipo), ""])
                    item.setData(0, Qt.ItemDataRole.UserRole, frozenset({eid}))
                    item_tipo.addChild(item)
        raiz.setExpanded(True)
        self.atualizar_olhos()
        self.montar_ifc()

    def remontar(self) -> None:
        """Monta de novo com os mesmos níveis abertos e a rolagem de antes."""
        def abertos(item, caminho=()):
            for k in range(item.childCount()):
                filho = item.child(k)
                nome = (*caminho, filho.text(0).split(" (")[0])
                if filho.isExpanded():
                    yield nome
                yield from abertos(filho, nome)

        def abrir(item, caminho=()):
            for k in range(item.childCount()):
                filho = item.child(k)
                nome = (*caminho, filho.text(0).split(" (")[0])
                if nome in antes:
                    filho.setExpanded(True)
                abrir(filho, nome)
        raiz = self.arvore.invisibleRootItem()
        antes, rolagem = set(abertos(raiz)), self.arvore.verticalScrollBar().value()
        self.montar()
        abrir(raiz)
        self.arvore.verticalScrollBar().setValue(rolagem)

    def atualizar_olhos(self) -> None:
        escondidos = self.janela.vista.cena.escondidos()

        def olho(item: QTreeWidgetItem) -> None:
            ids = item.data(0, Qt.ItemDataRole.UserRole) or frozenset()
            oculto = bool(ids) and ids <= escondidos
            item.setIcon(self.COL_OLHO, icone("ocultar" if oculto else "olho"))
            item.setToolTip(self.COL_OLHO, "Mostrar" if oculto else "Ocultar")
            item.setData(self.COL_OLHO, Qt.ItemDataRole.UserRole, oculto)
            for k in range(item.childCount()):
                olho(item.child(k))

        for k in range(self.arvore.topLevelItemCount()):
            if not self.arvore.topLevelItem(k).data(0, self.ID_IFC):
                olho(self.arvore.topLevelItem(k))

    def _clicado(self, item: QTreeWidgetItem, coluna: int) -> None:
        mid = item.data(0, self.ID_IFC)
        if mid:
            m = next((x for x in self.janela.modelos_ifc if x.id == mid), None)
            if m is not None and coluna == self.COL_OLHO:
                self.janela.estilo_ifc(mid, visivel=not m.visivel)
            return
        ids = item.data(0, Qt.ItemDataRole.UserRole) or frozenset()
        vista = self.janela.vista
        if coluna == self.COL_OLHO:
            if item.data(self.COL_OLHO, Qt.ItemDataRole.UserRole):
                vista.cena.mostrar(ids)
            else:
                vista.cena.ocultar(ids)
            vista.desenhar()
            vista._avisar_mudancas()
            return
        vista.selecionar(ids)


class PainelCamadas(_DaJanela, QFrame):
    """Painel «Camadas»: um olho por tipo de elemento (todas as plantas)."""

    def __init__(self, janela: "JanelaVista3D") -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_camadas")
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        titulo = QLabel("Camadas")
        titulo.setObjectName("tc_titulo_painel")
        col.addWidget(titulo)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("tc_arvore_camadas")
        self.arvore.setColumnCount(2)
        self.arvore.setHeaderHidden(True)
        self.arvore.setRootIsDecorated(False)
        self.arvore.setFrameShape(QFrame.Shape.NoFrame)
        from PySide6.QtWidgets import QHeaderView
        self.arvore.header().setStretchLastSection(False)
        self.arvore.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.arvore.setColumnWidth(1, 28)
        self.arvore.itemClicked.connect(self._clicado)
        col.addWidget(self.arvore, 1)

    def montar(self) -> None:
        cena = self.janela.vista.cena
        por_tipo: dict[str, set[str]] = defaultdict(set)
        for eid, prismas in cena.por_elemento.items():
            for p in prismas:
                por_tipo[p.tipo].add(eid)
        self.arvore.clear()
        for tipo in sorted(por_tipo):
            item = QTreeWidgetItem([PLURAIS.get(tipo, tipo), ""])
            item.setData(0, Qt.ItemDataRole.UserRole, frozenset(por_tipo[tipo]))
            self.arvore.addTopLevelItem(item)
        self.atualizar_olhos()

    def atualizar_olhos(self) -> None:
        escondidos = self.janela.vista.cena.escondidos()
        for k in range(self.arvore.topLevelItemCount()):
            item = self.arvore.topLevelItem(k)
            ids = item.data(0, Qt.ItemDataRole.UserRole)
            oculto = ids <= escondidos
            item.setIcon(1, icone("ocultar" if oculto else "olho"))
            item.setData(1, Qt.ItemDataRole.UserRole, oculto)

    def _clicado(self, item: QTreeWidgetItem, coluna: int) -> None:
        ids = item.data(0, Qt.ItemDataRole.UserRole)
        vista = self.janela.vista
        if coluna == 1:
            (vista.cena.mostrar if item.data(1, Qt.ItemDataRole.UserRole) else vista.cena.ocultar)(ids)
            vista.desenhar()
            vista._avisar_mudancas()
        else:
            vista.selecionar(ids)


class PainelPropriedades(_DaJanela, QFrame):
    """Painel «Propriedades» (à direita): grupos recolhíveis com os dados do que está selecionado nesta vista. Só
    geometria e identificação (nenhum resultado de engenharia, lição 14)."""
    fechar = Signal()

    def __init__(self, janela: "JanelaVista3D") -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_propriedades")
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        topo = QHBoxLayout()
        titulo = QLabel("Propriedades")
        titulo.setObjectName("tc_titulo_painel")
        topo.addWidget(titulo, 1)
        x = QToolButton()
        x.setObjectName("tc_fechar_propriedades")
        x.setIcon(icone("fechar"))
        x.setAutoRaise(True)
        x.setToolTip("Fechar o painel Propriedades")
        x.clicked.connect(self.fechar)
        topo.addWidget(x)
        col.addLayout(topo)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("tc_arvore_propriedades")
        self.arvore.setColumnCount(2)
        self.arvore.setHeaderHidden(True)
        self.arvore.setFrameShape(QFrame.Shape.NoFrame)
        self.arvore.setColumnWidth(0, 130)
        col.addWidget(self.arvore, 1)
        self.vazio = QLabel("Faça uma seleção para ver suas propriedades.")
        self.vazio.setObjectName("tc_subtitulo_painel")
        self.vazio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vazio.setWordWrap(True)
        col.addWidget(self.vazio, 1)

    def grupos(self, ids) -> list[tuple[str, list[tuple[str, str]]]]:
        """(grupo, [(rótulo, valor)]) dos elementos selecionados."""
        cena = self.janela.vista.cena
        e = cena.edificio
        prismas = [p for i in sorted(ids) for p in cena.prismas_de(i)]
        if not prismas:
            return []
        pavs = {pav.id: pav.nome for pav in (e.pavimentos if e is not None else ())}
        volume = sum(p.volume for p in prismas)
        z0, z1 = min(p.z0 for p in prismas), max(p.z1 for p in prismas)
        geo = [("Volume", f"{volume:.3f} m³".replace(".", ",")),
               ("Cota inferior", f"{z0:.2f} m".replace(".", ",")),
               ("Cota superior", f"{z1:.2f} m".replace(".", ",")),
               ("Sólidos", str(len(prismas)))]
        modelo = [("Modelo", (e.nome if e is not None else "") or "Edifício"), ("Formato", "Estructo")]
        if len(ids) == 1:
            p = prismas[0]
            nome = nomes_dos_elementos(e).get(p.elemento_id, p.tipo) if e is not None else p.tipo
            pav = pavs.get(p.pavimento_id, "")
            if len(cena.pecas_de(p.elemento_id)) > 1 and next(iter(ids)) != p.elemento_id:
                pav = f"{pav} ({p.ocorrencia}ª repetição)"           # a peça: uma ocorrência do elemento
            ident = [("Nome", nome), ("Tipo", p.tipo), ("Pavimento", pav), ("ID", p.elemento_id)]
            return [("Elemento", ident), ("Geometria", geo), ("Modelo", modelo)]
        tipos = defaultdict(int)
        for i in ids:
            ps = cena.prismas_de(i)
            if ps:
                tipos[ps[0].tipo] += 1
        resumo = [("Elementos", str(len(ids)))] + [(PLURAIS.get(t, t), str(n)) for t, n in sorted(tipos.items())]
        return [("Seleção", resumo), ("Geometria", geo), ("Modelo", modelo)]

    def mostrar(self, ids) -> None:
        self.arvore.clear()
        if not ids and self.janela.selecao_ifc is not None:     # elemento de IFC das disciplinas (27/11/2026)
            grupos = self.janela.grupos_ifc()
        else:
            grupos = self.grupos(ids) if ids else []
        self.arvore.setVisible(bool(grupos))
        self.vazio.setVisible(not grupos)
        for grupo, linhas in grupos:
            g = QTreeWidgetItem([grupo, ""])
            f = g.font(0)
            f.setBold(True)
            g.setFont(0, f)
            g.setFirstColumnSpanned(True)
            self.arvore.addTopLevelItem(g)
            for rotulo, valor in linhas:
                filho = QTreeWidgetItem([rotulo, valor])
                filho.setToolTip(1, valor)
                g.addChild(filho)
            g.setExpanded(True)


# barra flutuante da seleção e menu de cores no Trimble Connect (medidos na página do Trimble do Eng. Rodrigo em
# 28/11/2026, pedido «faça o menu flutuante igual ao do Trimble»): barra #363545, 4 px de folga, botões de 40 × 40 com
# canto de 3 px e ícone de 24, 16 px acima do pé da vista, centrada; menu branco de 260 px, canto de 2 px, 4 px acima
# da barra e alinhado ao botão; rótulos de 12 px #6A6976; bolinhas de 24 px em casas de 40; régua de 6 px #E6E6E6
# com preenchimento #005F9E e pegador branco de 20 px; linha #D0D0D7; «Restaurar» #E2E2E7, texto #474655 de 12 px
COR_BARRA_SELECAO = "#363545"
COR_ROTULO_MENU = "#6A6976"
ESTILO_BARRA_SELECAO = f"""
QFrame#tc_barra_selecao {{ background: {COR_BARRA_SELECAO}; border: none; }}
QFrame#tc_barra_selecao QLabel#tc_contagem_selecao {{ color: #FFFFFF; font-size: 14px; padding: 0 8px 0 6px; }}
QFrame#tc_barra_selecao QToolButton {{ background: transparent; border: none; border-radius: 3px; color: #FFFFFF;
    min-width: 40px; max-width: 40px; min-height: 40px; max-height: 40px; padding: 0; }}
QFrame#tc_barra_selecao QToolButton:hover {{ background: rgba(255, 255, 255, 0.16); }}
QFrame#tc_barra_selecao QToolButton:checked, QFrame#tc_barra_selecao QToolButton:pressed,
QFrame#tc_barra_selecao QToolButton[aberto="true"] {{ background: rgba(255, 255, 255, 0.40); }}
QFrame#tc_barra_selecao QToolButton#tc_sel_alterar_visibilidade {{ min-width: 0; max-width: 400px; padding: 0 10px 0 14px;
    font-size: 14px; font-weight: 600; }}
QFrame#tc_barra_selecao QToolButton::menu-indicator {{ image: none; width: 0; }}
QFrame#tc_separador_selecao {{ background: rgba(255, 255, 255, 0.35); border: none; min-width: 1px; max-width: 1px;
    min-height: 32px; max-height: 32px; margin: 0 4px; }}
"""
ESTILO_MENU_SELECAO = f"""
QMenu#tc_menu_cor, QMenu#tc_menu_visibilidade {{ background: #FFFFFF; border: none; border-radius: 2px; padding: 0; }}
QMenu#tc_menu_cor QWidget#tc_corpo_menu_cor {{ background: #FFFFFF; }}
QMenu#tc_menu_cor QLabel {{ color: {COR_ROTULO_MENU}; font-size: 12px; background: transparent; }}
QMenu#tc_menu_cor QToolButton {{ border: none; background: transparent; padding: 0; }}
QMenu#tc_menu_cor QSlider::groove:horizontal {{ height: 6px; background: #E6E6E6; border: none; }}
QMenu#tc_menu_cor QSlider::sub-page:horizontal {{ background: #005F9E; height: 6px; }}
QMenu#tc_menu_cor QSlider::handle:horizontal {{ background: #FFFFFF; border: 1px solid #CCCCCC; width: 18px;
    height: 18px; margin: -7px 0; border-radius: 10px; }}
QMenu#tc_menu_cor QFrame#tc_linha_menu_cor {{ background: #D0D0D7; border: none; min-height: 1px; max-height: 1px; }}
QMenu#tc_menu_cor QPushButton#tc_restaurar_cor {{ background: #E2E2E7; color: #474655; border: none; border-radius: 2px;
    font-size: 12px; font-weight: 600; min-height: 32px; max-height: 32px; }}
QMenu#tc_menu_cor QPushButton#tc_restaurar_cor:hover {{ background: #D0D0D7; }}
QMenu#tc_menu_visibilidade::item {{ color: #363545; font-size: 14px; padding: 10px 16px; min-height: 20px; }}
QMenu#tc_menu_visibilidade::item:selected {{ background: #F1F1F6; }}
QMenu#tc_menu_visibilidade::separator {{ height: 1px; background: #D0D0D7; margin: 0; }}
"""


def icone_da_barra(nome: str):
    """Ícone branco para a barra escura da seleção (o detalhe interno, quando há, na cor da barra)."""
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    from estructo_ui.tema import caminho_icone
    texto = caminho_icone(nome).read_text(encoding="utf-8")
    texto = texto.replace("#FFFFFE", COR_BARRA_SELECAO).replace("#1E2633", "#FFFFFF")
    imagem = QPixmap(96, 96)
    imagem.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagem)
    QSvgRenderer(QByteArray(texto.encode("utf-8"))).render(pintor)
    pintor.end()
    return QIcon(imagem)


def _abrir_acima(botao: QToolButton, menu: QMenu, alinhar_direita_em=None) -> None:
    """Menu aberto acima do botão, como no Trimble: 8 px acima do botão (4 acima da barra), alinhado à esquerda do
    botão ou, com `alinhar_direita_em`, à direita desse widget (a própria barra)."""
    from PySide6.QtCore import QPoint
    menu.adjustSize()
    tam = menu.sizeHint()
    topo = botao.mapToGlobal(QPoint(0, 0))
    x = topo.x()
    if alinhar_direita_em is not None:
        x = alinhar_direita_em.mapToGlobal(QPoint(alinhar_direita_em.width(), 0)).x() - tam.width()
    botao.setProperty("aberto", True)
    botao.style().unpolish(botao)
    botao.style().polish(botao)

    def fechou():
        botao.setProperty("aberto", False)
        botao.style().unpolish(botao)
        botao.style().polish(botao)
        menu.aboutToHide.disconnect(fechou)
    menu.aboutToHide.connect(fechou)
    menu.popup(QPoint(x, topo.y() - 8 - tam.height()))


RECUO_CAIXA_TRIMBLE = 0.001     # m: a caixa na seleção fica 1 mm para dentro da seleção


class BarraSelecao(_DaJanela, QFrame):
    """Barra escura embaixo, no meio da vista, só quando há seleção, igual à do Trimble Connect: contagem,
    propriedades, anexo, zoom na seleção, caixa de corte, cores e transparência, ocultar, exibir só a seleção e o
    menu «Alterar visibilidade»."""

    MARGEM = 16

    def __init__(self, janela: "JanelaVista3D") -> None:
        super().__init__(janela.vista)
        self.setObjectName("tc_barra_selecao")
        # janela nativa própria: fica por cima da área do VTK (OpenGL), como a barra flutuante da Vista3D
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(ESTILO_BARRA_SELECAO)
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        vista = janela.vista
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 4, 4, 4)
        linha.setSpacing(3)
        self.contagem = QLabel("")
        self.contagem.setObjectName("tc_contagem_selecao")
        linha.addWidget(self.contagem)
        self.botoes: dict[str, QToolButton] = {}

        def botao(chave, nome_icone, dica, acao, marcavel=False):
            b = QToolButton(self)
            b.setObjectName(f"tc_sel_{chave}")
            b.setIcon(icone_da_barra(nome_icone))
            b.setIconSize(QSize(24, 24))
            b.setToolTip(dica)
            b.setCheckable(marcavel)
            if acao is not None:
                b.clicked.connect(acao)
            linha.addWidget(b)
            self.botoes[chave] = b
            return b

        botao("propriedades", "sel_info", "Visualizar painel de propriedades", janela.alternar_propriedades,
              marcavel=True)
        botao("anexo", "sel_anexo", "Adicionar anexo: liga arquivos (PDF, imagem, DWG…) a um item da compatibilização "
              "ou a um item novo feito com esta vista", lambda: janela.anexoPedido.emit())
        botao("enquadrar", "sel_enquadrar", "Zoom na seleção (Espaço)", janela.enquadrar_selecao)
        botao("caixa_corte", "sel_caixa_corte", "Caixa de corte em volta da seleção", self.caixa_na_selecao)
        cor = botao("cor", "sel_cor", "Configurações de cores e transparência", None)
        self.menu_cor = MenuCorTransparencia(janela, cor)
        cor.clicked.connect(lambda: _abrir_acima(cor, self.menu_cor))
        botao("ocultar", "sel_ocultar", "Ocultar seleção (Backspace)", vista.ocultar_selecao)
        botao("ocultar_outros", "sel_ocultar_outros", "Exibir somente objetos selecionados (Shift+Backspace)",
              vista.isolar_selecao)
        sep = QFrame(self)
        sep.setObjectName("tc_separador_selecao")
        linha.addWidget(sep)
        alterar = QToolButton(self)
        alterar.setObjectName("tc_sel_alterar_visibilidade")
        alterar.setText("Alterar visibilidade")
        alterar.setIcon(icone_da_barra("sel_seta_cima"))
        alterar.setIconSize(QSize(24, 24))
        alterar.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # texto e a seta depois, como no Trimble
        alterar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        alterar.setToolTip("Alterar visibilidade")
        menu = QMenu(alterar)
        menu.setObjectName("tc_menu_visibilidade")
        menu.setStyleSheet(ESTILO_MENU_SELECAO)
        menu.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        menu.addAction("Exibir todos os objetos ocultos", vista.mostrar_tudo)
        menu.addSeparator()
        menu.addAction("Isolar camadas", self.isolar_camadas)
        menu.addAction("Desisolar todas as camadas", self.desisolar_camadas)
        self.menu_visibilidade = menu
        alterar.clicked.connect(lambda: _abrir_acima(alterar, menu, alinhar_direita_em=self))
        linha.addWidget(alterar)
        self.botoes["alterar_visibilidade"] = alterar
        self._camadas_isoladas: frozenset[str] = frozenset()
        self.hide()

    def caixa_na_selecao(self) -> None:
        """Caixa de corte justa em volta da seleção, com a folga da caixa de corte (como a «Caixa de fixação»)."""
        from estructo_ui.vista3d.widget import FOLGA_CAIXA
        vista = self.janela.vista
        cena = vista.cena
        prismas = [p for i in cena.selecao for p in cena.prismas_de(i)]
        caixa = cena.caixa(prismas)
        if caixa is None:
            return
        if getattr(vista.renderer, "aparencia_trimble", False):
            # como a «Caixa de fixação» do Trimble: justa na seleção, 1 mm para dentro, para que as faces que encostam
            # na caixa saiam cortadas e com o contorno verde (pedido do Eng. Rodrigo, 28/11/2026)
            folga = [-RECUO_CAIXA_TRIMBLE] * 3
        else:
            folga = [max((caixa[i + 3] - caixa[i]) * FOLGA_CAIXA, 0.05) for i in range(3)]
        vista.ajustar_caixa_corte(tuple(caixa[i] - folga[i] for i in range(3)),
                                  tuple(caixa[i + 3] + folga[i] for i in range(3)))

    def isolar_camadas(self) -> None:
        """Só as camadas (tipos de elemento) da seleção ficam à mostra."""
        vista = self.janela.vista
        cena = vista.cena
        # elemento inteiro: a camada dele (o bloco, sem as estacas que ele carrega); peça escolhida: o tipo da peça
        tipos = {p.tipo for i in cena.selecao
                 for p in (cena.prismas_de(i)[:1] if i in cena.por_elemento else cena.prismas_de(i))}
        if not tipos:
            return
        outros = frozenset(i for i, ps in cena.por_elemento.items() if ps and not any(p.tipo in tipos for p in ps))
        novas = outros - cena.escondidos()
        self._camadas_isoladas = (self._camadas_isoladas & cena.ocultos) | novas      # a isolação de antes continua valendo
        cena.ocultar(novas)
        vista.desenhar()
        vista._avisar_mudancas()

    def desisolar_camadas(self) -> None:
        vista = self.janela.vista
        if self._camadas_isoladas:
            vista.cena.mostrar(self._camadas_isoladas)
            self._camadas_isoladas = frozenset()
            vista.desenhar()
            vista._avisar_mudancas()

    def mostrar(self, n: int) -> None:
        if n <= 0:
            self.hide()
            return
        self.contagem.setText(f"{n} selecionado(s)")
        self.adjustSize()
        self.posicionar()
        self.show()
        self.raise_()

    def posicionar(self) -> None:
        v = self.parentWidget()
        self.adjustSize()
        self.move(max(0, (v.width() - self.width()) // 2), max(0, v.height() - self.height() - self.MARGEM))


class MenuCorTransparencia(_DaJanela, QMenu):
    """«Configurações de cores e transparência» da seleção, igual ao do Trimble Connect: a paleta (6 × 5 bolinhas),
    «Personalizado», «Transparência» e «Restaurar». Com o modelo inteiro selecionado (painel Modelos), vale só para ele
    (pedido do Eng. Rodrigo, 27/11/2026 18h51)."""

    LARGURA = 260

    def __init__(self, janela: "JanelaVista3D", pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("tc_menu_cor")
        self.setStyleSheet(ESTILO_MENU_SELECAO)
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        from estructo.estilo3d import PALETA
        corpo = QWidget(self)
        corpo.setObjectName("tc_corpo_menu_cor")
        corpo.setFixedWidth(self.LARGURA)
        col = QVBoxLayout(corpo)
        col.setContentsMargins(0, 8, 0, 16)
        col.setSpacing(0)

        def rotulo(texto, esquerda, altura):
            r = QLabel(texto, corpo)
            r.setContentsMargins(esquerda, 0, 0, 0)
            r.setFixedHeight(altura)
            col.addWidget(r)
            return r

        rotulo("Cor", 16, 32)
        grade = QGridLayout()
        grade.setContentsMargins(8, 0, 8, 0)
        grade.setSpacing(0)
        self.botoes_cor: list[QToolButton] = []
        for k, c in enumerate(PALETA):
            b = self._bolinha(corpo, c)
            b.setObjectName(f"tc_cor_{k}")
            b.clicked.connect(lambda _c=False, cor=c: self.aplicar_cor(cor))
            grade.addWidget(b, k // 6, k % 6)
            self.botoes_cor.append(b)
        col.addLayout(grade)
        col.addSpacing(8)
        rotulo("Personalizado", 16, 20)
        linha_mais = QHBoxLayout()
        linha_mais.setContentsMargins(8, 0, 8, 0)
        mais = QToolButton(corpo)
        mais.setObjectName("tc_cor_personalizada")
        mais.setIcon(icone("sel_mais_circulo"))
        mais.setIconSize(QSize(24, 24))
        mais.setFixedSize(40, 40)
        mais.setToolTip("Cor personalizada…")
        mais.clicked.connect(self._personalizada)
        linha_mais.addWidget(mais)
        linha_mais.addStretch(1)
        col.addLayout(linha_mais)
        col.addSpacing(32)
        rotulo("Transparência", 16, 17)
        self.transparencia = QSlider(Qt.Orientation.Horizontal, corpo)
        self.transparencia.setObjectName("tc_transparencia_selecao")
        self.transparencia.setRange(0, 95)
        self.transparencia.setFixedHeight(40)
        self.transparencia.setToolTip("Transparência da seleção, de 0 % (opaco) a 95 %")
        self.transparencia.valueChanged.connect(self.aplicar_transparencia)
        linha_regua = QHBoxLayout()
        linha_regua.setContentsMargins(16, 0, 16, 0)
        linha_regua.addWidget(self.transparencia)
        col.addLayout(linha_regua)
        col.addSpacing(16)
        linha = QFrame(corpo)
        linha.setObjectName("tc_linha_menu_cor")
        col.addWidget(linha)
        col.addSpacing(16)
        restaurar = QPushButton("Restaurar", corpo)
        restaurar.setObjectName("tc_restaurar_cor")
        restaurar.clicked.connect(self.restaurar)
        linha_botao = QHBoxLayout()
        linha_botao.setContentsMargins(16, 0, 16, 0)
        linha_botao.addWidget(restaurar)
        col.addLayout(linha_botao)
        acao = QWidgetAction(self)
        acao.setDefaultWidget(corpo)
        self.addAction(acao)
        self.aboutToShow.connect(self._sincronizar)

    @staticmethod
    def _bolinha(pai, cor) -> QToolButton:
        """Casa de 40 × 40 com a bolinha de 24 px da cor (o branco com contorno leve, para aparecer no menu)."""
        from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
        b = QToolButton(pai)
        b.setFixedSize(40, 40)
        imagem = QPixmap(96, 96)
        imagem.fill(Qt.GlobalColor.transparent)
        pintor = QPainter(imagem)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        qc = QColor.fromRgbF(*cor)
        pintor.setBrush(qc)
        pintor.setPen(QColor(208, 208, 215) if qc.lightness() > 235 else Qt.PenStyle.NoPen)
        pintor.drawEllipse(2, 2, 92, 92)
        pintor.end()
        b.setIcon(QIcon(imagem))
        b.setIconSize(QSize(24, 24))
        return b

    def _sincronizar(self) -> None:
        cena = self.janela.vista.cena
        sel = cena.selecao
        op = min((cena.opacidade(i) for i in sel if i in cena.transparentes), default=1.0)
        self.transparencia.blockSignals(True)
        self.transparencia.setValue(round((1.0 - op) * 100) if sel & cena.transparentes else 0)
        self.transparencia.blockSignals(False)

    def aplicar_cor(self, cor) -> None:
        self.janela.vista.definir_cor_selecao(cor)

    def _personalizada(self) -> None:
        self.close()
        self.janela.vista.escolher_cor()

    def aplicar_transparencia(self, percentual: int) -> None:
        """0 % tira a transparência; acima, a opacidade é 1 − percentual."""
        vista = self.janela.vista
        sel = vista.cena.selecao
        if not sel:
            return
        if percentual <= 0:
            vista.cena.definir_transparencia(sel, False)
        else:
            from estructo.cena3d import OPACIDADE_MINIMA
            vista.cena.definir_transparencia(sel, True, max(OPACIDADE_MINIMA, 1.0 - percentual / 100.0))
        vista.desenhar()
        vista.visibilidadeMudou.emit()

    def restaurar(self) -> None:
        vista = self.janela.vista
        sel = vista.cena.selecao
        if not sel:
            return
        vista.cena.definir_cor(sel, None)
        vista.cena.definir_transparencia(sel, False)
        self.transparencia.blockSignals(True)
        self.transparencia.setValue(0)
        self.transparencia.blockSignals(False)
        vista.desenhar()
        vista.visibilidadeMudou.emit()


class MenuTransparenciaModelos(_DaJanela, QMenu):
    """«Ajustar transparência» do Trimble Connect (tc-14): a régua «Modelos» com a porcentagem à direita, de 5 % a
    100 % (100 % = opacos). Vale para a estrutura e para os IFC das disciplinas (fatia 2, 28/11/2026)."""

    LARGURA = 236

    def __init__(self, janela: "JanelaVista3D", pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("tc_menu_transparencia")
        self.setStyleSheet(ESTILO_MENU_SELECAO)
        self._ref_janela = weakref.ref(janela)
        corpo = QWidget(self)
        corpo.setFixedWidth(self.LARGURA)
        col = QVBoxLayout(corpo)
        col.setContentsMargins(14, 10, 14, 12)
        col.setSpacing(4)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Modelos", corpo))
        topo.addStretch(1)
        self.valor = QLabel("100%", corpo)
        self.valor.setObjectName("tc_valor_transparencia_modelos")
        topo.addWidget(self.valor)
        col.addLayout(topo)
        self.regua = QSlider(Qt.Orientation.Horizontal, corpo)
        self.regua.setObjectName("tc_regua_transparencia_modelos")
        self.regua.setRange(5, 100)
        self.regua.setValue(100)
        self.regua.setFixedHeight(32)
        self.regua.setToolTip("Opacidade de todos os modelos (estrutura e IFC das disciplinas): 100 % = opacos")
        self.regua.valueChanged.connect(self._mudou)
        col.addWidget(self.regua)
        acao = QWidgetAction(self)
        acao.setDefaultWidget(corpo)
        self.addAction(acao)
        self.aboutToShow.connect(self.sincronizar)

    def sincronizar(self) -> None:
        k = round(self.janela.vista.cena.opacidade_modelos * 100)
        self.regua.blockSignals(True)
        self.regua.setValue(k)
        self.regua.blockSignals(False)
        self.valor.setText(f"{k}%")

    def _mudou(self, k: int) -> None:
        self.valor.setText(f"{k}%")
        self.janela.definir_opacidade_modelos(k / 100)


class JanelaVista3D(QWidget):
    fechada = Signal(object)
    # marcação capturada (27/11/2026): a anotação nova e a imagem da vista; quem abriu a janela grava no projeto
    anotacaoCriada = Signal(object, object)
    # IFC das disciplinas (27/11/2026): a lista nova de ModeloIFC; quem abriu a janela grava no projeto
    modelosIfcAlterados = Signal(object)
    anexoPedido = Signal()                      # anexos (28/11/2026): a janela principal escolhe arquivo e item
    gruposAlterados = Signal(object)            # organizador (28/11/2026): lista de GrupoOrganizador (cópia)
    vistasSalvasAlteradas = Signal(object)      # lista de VistaSalva (cópia; o projeto aplica com desfazer)
    caixasCorteAlteradas = Signal(object)       # lista de CaixaSalva (cópia; o projeto aplica com desfazer)

    # janela 3D única (Eng. Rodrigo, 01/12/2026: «a mesma janela que abre o 3D no modelador é a janela que abre na
    # compatibilização BIM e que abre a armadura 3D; dependendo do contexto, algumas opções não estarão disponíveis»)
    CONTEXTOS = ("modelo", "compatibilizacao", "armaduras")
    # o que só existe com o edifício (painéis do trilho e botões da barra): fora dele, escondidos
    SO_COM_EDIFICIO = ("modelos", "camadas", "vistas", "organizador", "caixas")
    BOTOES_SO_COM_EDIFICIO = ("marcacao", "ifc_disciplinas", "configuracoes")

    def __init__(self, edificio, pavimento_id: str | None = None, fundo_escuro: bool = False,
                 selecao_propria: bool = False, contexto: str = "modelo", parent=None) -> None:
        """`selecao_propria`: o clique no 3D seleciona nesta janela (sem a janela principal, que normalmente recebe
        o clique e devolve a seleção do projeto). `contexto`: modelo, compatibilizacao ou armaduras (sem edifício:
        os ferros em 3D põem os sólidos e os painéis deles)."""
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("janelaVista3d")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.edificio = edificio
        self.contexto = contexto
        self.setWindowTitle(f"Estructo • 3D • {edificio.nome}" if edificio is not None else "Estructo • 3D")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)

        self.vista = Vista3D(self, fundo_escuro)
        v = self.vista
        v.acao_em_janela.setVisible(False)     # já está numa janela própria
        v.separador_em_janela.setVisible(False)
        v.acao_menu_em_janela.setVisible(False)
        v.barra_flutuante.hide()                # as ferramentas vão para a barra do alto, como no Trimble Connect
        v.barra_flutuante.setParent(None)
        v.barra_flutuante = None
        v.botoes_rapidos = {}
        v.renderer.selecao_contorno = True
        v.renderer.definir_aparencia_trimble(True)
        v.renderer.fundos_do_tema = (FUNDO_JANELA, v.renderer.fundos_do_tema[1])
        v.renderer.definir_fundo_escuro(fundo_escuro)

        self.barra = self._montar_barra_superior()
        coluna.addWidget(self.barra)
        from estructo_ui.vista3d.barra_marcacao import BarraMarcacao
        self.barra_marcacao = BarraMarcacao(v, self)
        self.barra_marcacao.capturar.connect(self.capturar_anotacao)
        self.barra_marcacao.concluida.connect(lambda: self.marcar(False))
        self.barra_marcacao.hide()
        coluna.addWidget(self.barra_marcacao)
        self.esc_marcacao = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)   # Esc conclui; só ligado marcando
        self.esc_marcacao.setContext(Qt.ShortcutContext.WindowShortcut)
        # 04/12/2026: com uma marcação escolhida, o Esc primeiro solta a escolha; o seguinte conclui
        self.esc_marcacao.activated.connect(lambda: self.vista.desselecionar_marcacao() or self.marcar(False))
        self.esc_marcacao.setEnabled(False)
        self.autor_anotacao = ""
        self.disciplina_anotacao = ""
        self.modelos_ifc: list = []             # ModeloIFC desta vista (cópias; o projeto recebe pelo sinal)
        self.erros_ifc: dict[str, str] = {}     # id → por que não abriu
        self.pasta_base: str | None = None      # pasta do projeto (caminho relativo de IFC)
        self.camada_ifc = None
        self.selecao_ifc = None                 # (id do modelo, índice da malha, ponto) do elemento de IFC escolhido
        self.vistas_salvas: list = []           # VistaSalva do edifício (cópias; o projeto recebe pelo sinal)
        self.grupos_3d: list = []               # GrupoOrganizador do edifício (cópias; o projeto recebe pelo sinal)
        self.caixas_corte: list = []            # CaixaSalva do edifício (cópias; o projeto recebe pelo sinal)
        self._salvar_caixa_criada = False       # «Nova caixa livre»: a caixa dos 2 cliques entra na lista

        corpo = QHBoxLayout()
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(0)
        self.trilho = QToolBar()
        self.trilho.setObjectName("tc_trilho")
        self.trilho.setOrientation(Qt.Orientation.Vertical)
        self.trilho.setIconSize(QSize(20, 20))
        self.trilho.setMovable(False)
        corpo.addWidget(self.trilho)

        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        self.divisor.setObjectName("tc_divisor")
        self.divisor.setChildrenCollapsible(False)
        self.paineis = QStackedWidget()
        self.paineis.setObjectName("tc_paineis")
        self.paineis.setMinimumWidth(220)
        self.modelos = PainelModelos(self)
        self.camadas = PainelCamadas(self)
        self.paineis.addWidget(self.modelos)
        self.paineis.addWidget(self.camadas)
        from estructo_ui.vista3d.painel_vistas import PainelVistas
        self.vistas = PainelVistas(self)
        self.paineis.addWidget(self.vistas)
        from estructo_ui.vista3d.painel_organizador import PainelOrganizador
        self.organizador = PainelOrganizador(self)
        self.paineis.addWidget(self.organizador)
        from estructo_ui.vista3d.painel_caixas import PainelCaixas
        self.caixas = PainelCaixas(self)
        self.paineis.addWidget(self.caixas)
        v.caixaLivreCriada.connect(self._caixa_livre_criada)
        v.caixa_livre.triggered.connect(self._caixa_livre_sem_salvar)
        self.indices_paineis = {chave: k for k, chave in enumerate(self.SO_COM_EDIFICIO)}
        self.divisor.addWidget(self.paineis)
        self.divisor.addWidget(v)
        self.propriedades = PainelPropriedades(self)
        self.propriedades.setMinimumWidth(240)
        self.propriedades.fechar.connect(lambda: self.mostrar_propriedades(False))
        self.divisor.addWidget(self.propriedades)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([270, 900, 270])
        corpo.addWidget(self.divisor, 1)
        coluna.addLayout(corpo, 1)

        grupo_trilho = QActionGroup(self)
        grupo_trilho.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.acoes_trilho: dict[str, QAction] = {}
        for k, (chave, nome_icone, dica) in enumerate((
                ("modelos", "edificio", "Modelos: o edifício por pavimento e tipo, com o olho de cada nível"),
                ("camadas", "camadas", "Camadas: mostrar ou ocultar cada tipo de elemento"),
                ("vistas", "vistas_salvas", "Vistas salvas: câmera, corte, visibilidade, IFC e marcações, para voltar "
                 "com um clique"),
                ("organizador", "organizador", "Organizador: grupos de objetos, manuais ou por regra, com cor e olho "
                 "próprios"),
                ("caixas", "caixa_corte", "Caixas de corte: caixas salvas com nome, livres, para ligar com um clique "
                 "e levar à folha de perspectivas"))):
            acao = self.trilho.addAction(icone(nome_icone), dica)
            acao.setObjectName(f"tc_trilho_{chave}")
            acao.setCheckable(True)
            acao.triggered.connect(lambda marcado, i=k: self._abrir_painel(i, marcado))
            grupo_trilho.addAction(acao)
            self.acoes_trilho[chave] = acao
        self.grupo_trilho = grupo_trilho
        self.acoes_trilho["modelos"].setChecked(True)

        self.barra_selecao = BarraSelecao(self)
        v.selecaoMudou.connect(self._selecao_mudou)
        v.visibilidadeMudou.connect(self._visibilidade_mudou)
        v.modeloRecarregado.connect(self.aplicar_grupos)
        # os painéis acompanham o modelo pouco depois do último comando, para não pesar nele
        self._paineis_velhos, self._assinatura_paineis = False, None
        self._relogio_paineis = QTimer(self)
        self._relogio_paineis.setSingleShot(True)
        self._relogio_paineis.setInterval(ESPERA_PAINEIS_MS)
        self._relogio_paineis.timeout.connect(self.paineis_em_dia)
        v.modeloRecarregado.connect(self._modelo_mudou)
        self._relogio_sombra = QTimer(self)
        self._relogio_sombra.setSingleShot(True)
        self._relogio_sombra.setInterval(ESPERA_SOMBRA_MS)
        self._relogio_sombra.timeout.connect(self._sombra_em_dia)
        for sinal in (v.modeloRecarregado, v.visibilidadeMudou, v.escopoMudou):
            sinal.connect(self._sombra_envelheceu)
        if selecao_propria:
            v.elementoClicado.connect(self._clique_proprio)
            v.areaEscolhida.connect(self._area_propria)
        self._atalhos()

        if edificio is not None:
            v.carregar(edificio, pavimento_id, modo="edificio")
            self.modelos.montar()
            self.camadas.montar()
            self._assinatura_paineis = self._conteudo_dos_paineis()
        else:                                     # sem edifício: os painéis e botões dele saem
            for chave in self.SO_COM_EDIFICIO:
                self.acoes_trilho[chave].setVisible(False)
                self.acoes_trilho[chave].setChecked(False)
            for chave in self.BOTOES_SO_COM_EDIFICIO:
                if chave in self.acoes_barra:
                    self.acoes_barra[chave].setVisible(False)
            self.paineis.setVisible(False)
        # 01/12/2026: painel Detalhe BIM (escala, texto, fundo, sombra, travar vista, tags, cotas, títulos, salvar)
        from estructo_ui.vista3d.editor_detalhe_bim import EditorDetalheBIM
        self.editor_bim = EditorDetalheBIM(self)
        v.modeloRecarregado.connect(self.editor_bim.atualizar_tags_vivas)   # tag viva no 3D (fila CD, 05/12/2026)
        self.adicionar_painel("detalhe_bim", "chamada_detalhe", "Detalhe BIM: escala, textos, fundo e sombra; trave a "
                              "vista e insira tags, cotas, título e descrição; salve no modelo", self.editor_bim)
        self.mostrar_propriedades(False)
        self.resize(1400, 860)

    # --- painéis do contexto (01/12/2026) ------------------------------------------------------------------------
    def adicionar_painel(self, chave: str, nome_icone: str, dica: str, widget) -> QAction:
        """Painel a mais no trilho da esquerda (os ferros em 3D põem Visualização e Avisos de colisão)."""
        k = self.paineis.addWidget(widget)
        self.indices_paineis[chave] = k
        acao = self.trilho.addAction(icone(nome_icone), dica)
        acao.setObjectName(f"tc_trilho_{chave}")
        acao.setCheckable(True)
        acao.triggered.connect(lambda marcado, i=k: self._abrir_painel(i, marcado))
        self.grupo_trilho.addAction(acao)
        self.acoes_trilho[chave] = acao
        return acao

    def abrir_painel(self, chave: str) -> None:
        self.acoes_trilho[chave].setChecked(True)
        self._abrir_painel(self.indices_paineis[chave], True)

    # --- estilo «Detalhe BIM» em todas as janelas 3D (01/12/2026) ------------------------------------------------
    def detalhe_bim(self) -> bool:
        return self.botoes["detalhe_bim"].isChecked()

    def definir_detalhe_bim(self, ligado: bool) -> None:
        """Liga ou desliga o estilo (fundo branco, sol, cores vivas, sombra no chão); volta ao estilo de antes."""
        b = self.botoes["detalhe_bim"]
        if b.isChecked() != bool(ligado):
            b.blockSignals(True)
            b.setChecked(bool(ligado))
            b.blockSignals(False)
        self._aplicar_detalhe_bim(bool(ligado))

    def _aplicar_detalhe_bim(self, ligado: bool) -> None:
        """Modelo e compatibilização: o estilo do renderer e a sombra dos sólidos mostrados (as janelas com sólidos
        próprios, como os ferros em 3D, trocam esta parte)."""
        self._projecao_do_detalhe_bim(ligado)
        r = self.vista.renderer
        if hasattr(r, "definir_detalhe_bim"):
            if ligado:
                if self._escuro_antes_do_bim is None:
                    self._escuro_antes_do_bim = r.escuro
                r.definir_fundo_escuro(False)
            r.definir_detalhe_bim(ligado)
            if not ligado and self._escuro_antes_do_bim is not None:
                r.definir_fundo_escuro(self._escuro_antes_do_bim)
                self._escuro_antes_do_bim = None
        self.atualizar_sombra_bim()
        self._editor_bim_estilo(ligado)

    def _editor_bim_estilo(self, ligado: bool) -> None:
        editor = getattr(self, "editor_bim", None)
        if editor is not None:
            editor.estilo_ligado(ligado)
        else:
            self.vista.desenhar()

    def definir_fundo_do_tema(self, escuro: bool | None = None) -> None:
        """O tema mudou (as cores) ou a preferência de fundo (`escuro`). No Detalhe BIM o fundo continua o do estilo, e o novo
        aparece quando ele sai."""
        if self._escuro_antes_do_bim is not None:
            if escuro is not None:
                self._escuro_antes_do_bim = escuro
            escuro = None
        self.vista.definir_fundo_escuro(self.vista.renderer.escuro if escuro is None else escuro)

    sombra_bim = True          # caixa «Sombra no chão» do painel Detalhe BIM
    _escuro_antes_do_bim: bool | None = None       # o fundo a devolver quando o estilo Detalhe BIM sair

    def _sombra_envelheceu(self) -> None:
        """O modelo ou o que está à mostra mudou: a sombra do Detalhe BIM se refaz pouco depois do último comando."""
        if self.detalhe_bim() and self.sombra_bim:
            self._relogio_sombra.start()

    def _sombra_em_dia(self) -> None:
        if not self.vista.fechada and self.detalhe_bim():
            self.atualizar_sombra_bim()

    def atualizar_sombra_bim(self) -> None:
        from estructo_ui.vista3d import estilo_bim as eb
        r = self.vista.renderer
        if hasattr(r, "definir_sombra"):
            r.definir_sombra(eb.camadas_da_sombra(self.vista.cena.mostrados() + self.vista.cena.soltas_a_vista())
                             if self.detalhe_bim() and self.sombra_bim else ())
        self.vista.desenhar()

    # --- ganchos das tags do Detalhe BIM (os ferros em 3D trocam: a descrição da posição) ------------------------
    salvar_detalhe_bim = None  # (documento, id do salvo que ele refaz ou None) → aviso; quem abre a janela liga

    def texto_da_tag(self, ident: str) -> str:
        """Texto sugerido para a tag da peça clicada (o usuário pode trocar por texto livre): a descrição do elemento,
        como a tag inteligente do 2D (CD.2, 05/12/2026: «comum a todos os editores»), «V2 15/50»; sem elemento, o id."""
        from estructo.desenho import tag_inteligente as ti
        try:
            return ti.descricao_do_solido(getattr(self, "edificio", None), ident) or ident
        except Exception:  # noqa: BLE001 (a tag continua com o texto livre)
            return ident

    def ancora_da_tag(self, ident: str):
        """Ponto 3D da ponta da tag na peça `ident`; None = o ponto clicado."""
        return None

    def vinculo_da_tag(self, ident: str) -> str:
        """Tag viva (fila CD, 05/12/2026): o vínculo do elemento do sólido `ident`; "" = texto fixo."""
        from estructo.desenho import tag_inteligente as ti
        try:
            return ti.vinculo_do_solido(getattr(self, "edificio", None), ident)
        except Exception:  # noqa: BLE001 (a tag fica com o texto fixo)
            return ""

    def pedir_texto(self, sugerido: str) -> str | None:
        """O texto da tag (descrição sugerida ou texto livre); os testes trocam por uma função."""
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getText(self, "Tag", "Texto da tag (descrição do ferro ou texto livre):",
                                         text=sugerido)
        return texto.strip() if ok and texto.strip() else None

    _projecao_antes_bim = None

    def _projecao_do_detalhe_bim(self, ligado: bool) -> None:
        """O Detalhe BIM abre em projeção ortogonal por padrão (Eng. Rodrigo, 01/12/2026); o botão Projeção ainda
        volta à perspectiva, e desligar o estilo devolve a projeção que havia antes."""
        proj = self.botoes["projecao"]
        if ligado:
            if self._projecao_antes_bim is None:
                self._projecao_antes_bim = proj.isChecked()
            proj.setChecked(True)
        elif self._projecao_antes_bim is not None:
            proj.setChecked(self._projecao_antes_bim)
            self._projecao_antes_bim = None

    # --- enviar à prancha da emissão (01/12/2026) ----------------------------------------------------------------
    enviar_prancha = None      # (jpeg, largura px, altura px, largura da vista m, nome) → aviso; quem abre a janela liga
    camada_bim = None          # chamadas e cotas do Detalhe BIM (ferros em 3D)

    # reabrir o detalhe 3D da prancha (05/12/2026): quem reabre liga `alvo_prancha` (o documento da folha que o envio
    # atualiza no lugar) e `atualizar_prancha(alvo, jpeg, largura px, altura px, largura m, nome, **opções)` → aviso
    alvo_prancha: str | None = None
    refaz_salvo = False                      # reaberto de um detalhe salvo no modelo: o envio refaz o salvo e as cópias
    atualizar_prancha = None
    documento_origem: str | None = None      # nos ferros: o detalhe 2D de onde a janela abriu (para reabrir)

    def estado_da_janela(self) -> dict:
        """O que a janela mostra além da câmera (corte, visibilidade, transparência), para reabrir o detalhe 3D."""
        try:
            return self.vista.estado_3d(self.ifc_ocultos())
        except Exception:                          # vista sem cena de edifício (ferros): só a câmera
            return {}

    def aplicar_estado_da_janela(self, estado: dict) -> None:
        if estado and self.contexto != "armaduras":
            self.aplicar_estado({}, estado)

    def definir_alvo_prancha(self, alvo: str | None, salvo: bool = False) -> None:
        """O envio passa a refazer o detalhe que está na prancha (o botão diz «Atualizar na prancha")."""
        self.alvo_prancha = alvo
        self.refaz_salvo = bool(salvo)
        b = self.botoes.get("enviar_prancha")
        if b is not None:
            atualiza = bool(alvo or salvo)
            b.setText("Atualizar na prancha" if atualiza else "Enviar à prancha")
            b.setToolTip("Refaz o detalhe 3D reaberto, no mesmo lugar da prancha (um passo do desfazer)" if atualiza
                         else "Leva a vista, em alta resolução, à prancha da emissão, com título e escala gráfica")

    def enviar_a_prancha(self) -> str | None:
        """A vista em alta resolução vai para a prancha (no modelo, a folha de perspectivas; nos ferros, ao lado do
        detalhe 2D), com título e escala gráfica, num passo do desfazer. Reaberto da prancha (05/12/2026): refaz o
        mesmo detalhe no lugar (o salvo no modelo e as cópias dele nas folhas, ou o enviado)."""
        from estructo_ui.vista3d import estilo_bim as eb
        ed = self.editor_bim
        if ed.salvo_id is not None and self.refaz_salvo:
            doc = ed.salvar()                     # o salvo e todas as cópias nas folhas
            return self.ultimo_aviso if doc is not None else None
        alvo = self.alvo_prancha if self.atualizar_prancha is not None else None
        if self.enviar_prancha is None and alvo is None:
            self.aviso("Enviar à prancha: abra esta vista pelo projeto (modelador ou editor do detalhe).")
            return None
        ed.garantir_camada()
        escala = ed.escala_atual() if self.detalhe_bim() else None
        img, largura_m, anotacoes = eb.imagem_alta(self.vista, self.camada_bim, escala=escala)
        nome = ed.titulo.text().strip() or self.windowTitle().split(" • ")[-1]
        opcoes = {"escala": escala, "anotacoes": anotacoes, "subtitulo": ed.subtitulo.text(),
                  "descricao": ed.descricao.toPlainText(), "altura_texto_mm": ed.altura_mm(),
                  "titulo": ed.titulo.text().strip() or None, "estado_janela": ed.estado()}
        try:
            if alvo is not None:
                aviso = self.atualizar_prancha(alvo, eb.jpeg(img), img.width(), img.height(), largura_m, nome,
                                               **opcoes)
            else:
                aviso = self.enviar_prancha(eb.jpeg(img), img.width(), img.height(), largura_m, nome, **opcoes)
        except ValueError as erro:
            aviso = f"{'Atualizar na' if alvo else 'Enviar à'} prancha: {erro}"
        self.aviso(aviso)
        return aviso

    def aviso(self, texto: str) -> None:
        self.setToolTip(texto)
        self.ultimo_aviso = texto

    # --- barra do alto ------------------------------------------------------------------------------------------
    def renderizar(self):
        """Abre a janela «Renderizar» com o que está visível e a câmera atual (ray tracing, 30/11/2026)."""
        from estructo_ui.vista3d.renderizar import DialogoRenderizar
        # render na folha de perspectivas (01/12/2026): `enviar_render(jpeg, largura, altura)` é posto por quem abriu a
        # janela (grava no projeto com desfazer e devolve o aviso, ou levanta ValueError)
        # com a caixa (ou o plano) de corte ligado, o render recorta as peças como a vista (01/12/2026)
        d = DialogoRenderizar(self, self.vista.cena.desenhados(), self.vista.renderer.camera(),
                              enviar=getattr(self, "enviar_render", None),
                              corte=getattr(self.vista.renderer, "corte", None),
                              nervuras=getattr(self.vista.renderer, "nervuras", None))
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        d.show()
        self.dialogo_render = d
        return d

    def _montar_barra_superior(self) -> QToolBar:
        v = self.vista
        barra = QToolBar()
        barra.setObjectName("tc_barra")
        barra.setIconSize(QSize(20, 20))
        barra.setMovable(False)
        self.botoes: dict[str, QToolButton] = {}

        self.acoes_barra: dict[str, QAction] = {}       # a ação de cada botão (esconder no contexto, 01/12/2026)

        def add(b: QToolButton) -> QToolButton:
            self.acoes_barra[b.objectName()[3:]] = barra.addWidget(b)
            self.botoes[b.objectName()[3:]] = b
            return b

        # câmera: o botão esquerdo orbita, arrasta, olha em volta, caminha ou voa (Ctrl+U, I, P, O, A, como o Trimble;
        # 28/11/2026) e o giro contínuo (pedido do Eng. Rodrigo) faz o edifício girar sozinho em torno do eixo vertical
        menu_cam = QMenu(barra)
        menu_cam.setToolTipsVisible(True)
        grupo = QActionGroup(menu_cam)
        self.acoes_camera: dict[str, QAction] = {}
        for chave, rotulo, atalho, dica in MODOS_CAMERA:
            a = menu_cam.addAction(icone(ICONE_MODO_CAMERA[chave]), f"{rotulo}\t{atalho}")
            a.setObjectName(f"tc_camera_{chave}")
            a.setToolTip(dica)
            a.setCheckable(True)
            a.triggered.connect(lambda _c=False, m=chave: self.definir_modo_camera(m))
            grupo.addAction(a)
            self.acoes_camera[chave] = a
        menu_cam.addSeparator()
        giro = menu_cam.addAction(icone("giro_continuo"), "Giro contínuo")
        giro.setObjectName("tc_camera_giro")
        giro.setCheckable(True)
        giro.setToolTip("Giro contínuo: o edifício gira sozinho em torno do eixo vertical do meio dele (uma volta em "
                        "24 s) até desligar; segurar um botão do mouse pausa o giro")
        giro.toggled.connect(lambda ligado: self.vista.definir_giro_continuo(ligado))
        self.acao_giro = giro
        self.acoes_camera["rotacionar"].setChecked(True)
        cam = add(_botao(barra, "camera", "rodar", "Controles de câmera: rotacionar (Ctrl+U), panorama (Ctrl+I), olhar em "
                         "volta (Ctrl+P), caminhada (Ctrl+O), percurso (Ctrl+A) e giro contínuo; roda = zoom no "
                         "cursor; botão do meio = panorama", menu_cam))
        cam.clicked.connect(lambda: self.definir_modo_camera(
            "panorama" if self.modo_camera == "rotacionar" else "rotacionar"))
        barra.addSeparator()
        sel = add(_botao(barra, "selecao", "selecionar", "Seleção de um objeto (Ctrl soma à seleção)", marcavel=True))
        sel.setChecked(True)
        sel.clicked.connect(lambda: self.definir_selecao_area(False))
        area = add(_botao(barra, "selecao_area", "selecao_area", "Seleção por área: arraste da esquerda para a "
                          "direita para pegar só o que fica inteiro dentro (azul) ou da direita para a esquerda para "
                          "pegar o que toca (verde); Ctrl soma à seleção, Shift gira a vista", marcavel=True))
        area.clicked.connect(lambda marcado: self.definir_selecao_area(marcado))
        barra.addSeparator()
        add(_botao(barra, "medir", "medir", "Medir: distância, ponto único, ângulo e inclinação (Esc conclui)",
                   v.medir.menu())).clicked.connect(lambda: v.modos_medicao["Distância"].setChecked(True))
        add(_botao(barra, "corte", "plano_corte", "Plano de corte: clique numa face e arraste (na lista: "
                   "planos X, Y e Z, livre e caixa de corte)", v.corte.menu())).clicked.connect(
            lambda: v.acao_corte_face.setChecked(not v.corte_pela_face))
        add(_botao(barra, "marcacao", "marcacao", "Marcação: nuvem de revisão, seta, linha, texto com chamada e "
                   "desenho; a captura vira anotação na aba BIM / Compatibilização")).clicked.connect(
            lambda: self.marcar(True))
        add(_botao(barra, "renderizar", "renderizar", "Renderizar: imagem foto-realista da vista atual por ray tracing "
                   "(luz e sombras reais), com presets de estilo; grava em PNG")).clicked.connect(self.renderizar)
        # 01/12/2026: estilo Detalhe BIM e envio à prancha em todas as janelas 3D (modelo, compatibilização, ferros)
        bim = QToolButton(barra)
        bim.setObjectName("tc_detalhe_bim")
        bim.setText("Detalhe BIM")
        bim.setCheckable(True)
        bim.setToolTip("Estilo Detalhe BIM: fundo branco, cores vivas, peças translúcidas ou opacas e sombra pelo sol; "
                       "desmarcado volta ao estilo de antes")
        bim.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        bim.setAutoRaise(True)
        bim.toggled.connect(self._aplicar_detalhe_bim)
        add(bim)
        prancha = QToolButton(barra)
        prancha.setObjectName("tc_enviar_prancha")
        prancha.setText("Enviar à prancha")
        prancha.setToolTip("Leva a vista, em alta resolução, à prancha da emissão, com título e escala gráfica")
        prancha.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        prancha.setAutoRaise(True)
        prancha.clicked.connect(self.enviar_a_prancha)
        add(prancha)
        barra.addSeparator()
        menu_vistas = QMenu(barra)
        for chave, rotulo, direcao in VISTAS_PADRAO:
            a = menu_vistas.addAction(rotulo)
            a.setObjectName(f"tc_vista_{chave}")
            a.triggered.connect(lambda _c=False, d=direcao: self.vista_padrao(d))
        add(_botao(barra, "vistas", "vista_iso", "Vistas padrão (clique: axonométrica)", menu_vistas)).clicked.connect(
            lambda: self.vista_padrao(None))
        v.botao_mapa = add(_botao(barra, "mapa", "escala_cores", "Aproveitamento: colorir os elementos pelo aproveitamento ou "
                                  "pela situação do último processamento, ou as peças de aço pelo lote ou pela fase", marcavel=True))       # R.12
        self.acoes_barra["mapa"].setVisible(False)
        v.botao_exatas = add(_botao(barra, "pecas_exatas", "parafusos", DICA_PECAS_EXATAS, v.menu_pecas_exatas()))
        v.botao_exatas.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.acoes_barra["pecas_exatas"].setVisible(False)
        v.mostrar_botao_das_exatas = lambda mostrar: self.acoes_barra["pecas_exatas"].setVisible(mostrar)
        v.mostrar_botao_do_mapa = lambda: self.acoes_barra["mapa"].setVisible(True)
        proj = add(_botao(barra, "projecao", "ortogonal", "Projeção ortogonal (desmarcado: perspectiva)",
                          marcavel=True))
        proj.setChecked(v.ortogonal.isChecked())
        proj.toggled.connect(v.ortogonal.setChecked)
        v.ortogonal.toggled.connect(lambda m: (proj.blockSignals(True), proj.setChecked(m), proj.blockSignals(False)))
        barra.addSeparator()
        add(_botao(barra, "mostrar_tudo", "mostrar_tudo", "Mostrar todos os objetos ocultos")).clicked.connect(
            v.mostrar_tudo)
        fantasma = add(_botao(barra, "fantasma", "fantasma", "Modo fantasma: o que está oculto ou fora do isolamento "
                              "aparece quase transparente, como referência, sem ser escolhido pelo clique",
                              marcavel=True))
        fantasma.toggled.connect(self.definir_fantasma)
        add(_botao(barra, "visibilidade", "visibilidade", "Visibilidade: ocultar, isolar, mostrar tudo, "
                   "transparência e cor", v.visibilidade.menu())).clicked.connect(v.ocultar_selecao)
        estilo = add(_botao(barra, "exibicao", "estilo_3d_opaco", "Estilo: faces opacas, transparente, raio X, wireframe, só as "
                            "ligações opacas ou unifilar", v.menu_exibicao()))
        estilo.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        v.exibicaoMudou.connect(self._mudou_exibicao)
        # pedido de 27/11/2026: controle de visualização dos IFC das disciplinas (ocultar o que não se quer ver agora)
        self.menu_ifc = QMenu(barra)
        self.menu_ifc.setObjectName("tc_menu_ifc")
        self.menu_ifc.aboutToShow.connect(self._montar_menu_ifc)
        add(_botao(barra, "ifc_disciplinas", "ifc_visibilidade", "IFC das disciplinas: mostrar ou ocultar cada um "
                   "(clique: mostra ou oculta todos)", self.menu_ifc)).clicked.connect(self.alternar_todos_ifc)
        self.menu_transparencia = MenuTransparenciaModelos(self, barra)
        transp = add(_botao(barra, "transparencia", "transparencia", "Ajustar transparência: opacidade de todos os "
                            "modelos (estrutura e IFC das disciplinas), de 5 % a 100 %", self.menu_transparencia))
        transp.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        reiniciar = QToolButton(barra)
        reiniciar.setObjectName("tc_reinicializar")
        reiniciar.setText("Reinicializar modelo")
        reiniciar.setToolTip("Mostra tudo, tira cores, transparências e cortes e volta à vista axonométrica")
        reiniciar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        reiniciar.setAutoRaise(True)
        reiniciar.clicked.connect(self.reinicializar)
        add(reiniciar)
        espaco = QWidget()
        from PySide6.QtWidgets import QSizePolicy
        espaco.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        barra.addWidget(espaco)
        add(_botao(barra, "configuracoes", "parametros_visualizacao", "Configurações: estilos de visualização "
                   "(cores por tipo, fundo, seção cortada e destaque da borda)")).clicked.connect(
            lambda: v.pedirEstilos.emit(v))
        add(_botao(barra, "tela_cheia", "tela_cheia", "Tela cheia (F11)", marcavel=True)).toggled.connect(
            self.tela_cheia)
        return barra

    modo_camera = "rotacionar"

    def definir_modo_camera(self, modo: str) -> None:
        """Botão esquerdo arrastando: órbita («rotacionar») ou panorama, como os controles de câmera do Trimble."""
        self.modo_camera = modo
        self.vista.modo_esquerdo = modo
        if "selecao_area" in self.botoes:            # câmera escolhida: volta à seleção de um objeto
            self.botoes["selecao_area"].setChecked(False)
            self.botoes["selecao"].setChecked(True)
        self.acoes_camera[modo].setChecked(True)
        self.botoes["camera"].setIcon(icone(ICONE_MODO_CAMERA[modo]))
        if modo in ("olhar", "caminhar", "percurso"):
            self.vista.entrar_navegacao(modo)

    def definir_selecao_area(self, ligada: bool) -> None:
        """Fatia 4: o botão esquerdo arrastando desenha a área de seleção (ligada) ou move a câmera (desligada)."""
        self.botoes["selecao_area"].setChecked(bool(ligada))
        self.botoes["selecao"].setChecked(not ligada)
        self.vista.modo_esquerdo = "area" if ligada else self.modo_camera

    def _area_propria(self, chaves, aditivo: bool) -> None:
        """Área escolhida na janela que seleciona sozinha: Ctrl soma, sem Ctrl troca."""
        self.vista.selecionar((self.vista.cena.selecao | chaves) if aditivo else frozenset(chaves))

    def vista_padrao(self, direcao) -> None:
        """As sete vistas do Trimble Connect: todas em perspectiva, enquadrando o modelo; a axonométrica com a câmera
        medida nas capturas do mesmo edifício (AXON_*)."""
        import math

        from estructo.cena3d import Camera
        v = self.vista
        if direcao is None:
            az, el = math.radians(AXON_AZIMUTE), math.radians(AXON_ELEVACAO)
            direcao = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
        caixa = v.cena.caixa(v.cena.mostrados() + v.cena.soltas_a_vista())
        if caixa is None:
            return
        x0, y0, z0, x1, y1, z1 = caixa
        alvo = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        diagonal = math.dist((x0, y0, z0), (x1, y1, z1)) or 1.0
        n = math.sqrt(sum(c * c for c in direcao)) or 1.0
        so_z = abs(direcao[0]) < 1e-9 and abs(direcao[1]) < 1e-9
        cima = (0.0, 1.0, 0.0) if so_z else (0.0, 0.0, 1.0)
        posicao = tuple(alvo[i] + direcao[i] / n * AXON_DISTANCIA * diagonal for i in range(3))
        v.cena.camera = Camera(alvo, posicao, cima, False, math.radians(AXON_CAMPO), 1.1 * diagonal)
        v.renderer.definir_camera(v.cena.camera)
        v.ortogonal.blockSignals(True)
        v.ortogonal.setChecked(False)
        v.ortogonal.blockSignals(False)
        v.desenhar()
        v._camera_mudou()

    # --- fantasma e transparência dos modelos (fatia 2, 28/11/2026) ----------------------------------------------
    def definir_fantasma(self, ligado: bool) -> None:
        v = self.vista
        v.cena.definir_fantasma(ligado)
        b = self.botoes["fantasma"]
        if b.isChecked() != bool(ligado):
            b.blockSignals(True)
            b.setChecked(bool(ligado))
            b.blockSignals(False)
        v.desenhar()

    def _mudou_exibicao(self, chave: str) -> None:
        self.botoes["exibicao"].setIcon(icone(f"estilo_3d_{chave}"))
        if self.camada_ifc is not None:
            self.camada_ifc.definir_exibicao(chave)

    def definir_opacidade_modelos(self, opacidade: float) -> None:
        v = self.vista
        o = v.cena.definir_opacidade_modelos(opacidade)
        if self.camada_ifc is not None:
            self.camada_ifc.definir_fator(o)
        b = self.botoes["transparencia"]
        b.setCheckable(o < 1.0)                  # afundado enquanto os modelos estão transparentes
        b.setChecked(o < 1.0)
        v.desenhar()

    def reinicializar(self) -> None:
        v = self.vista
        self.definir_fantasma(False)
        self.definir_opacidade_modelos(1.0)
        v.definir_exibicao(OPACO)
        v.cena.definir_transparencia(list(v.cena.transparentes), False)
        v.cena.definir_cor(list(v.cena.cores), None)
        for acao in v.planos.values():
            acao.setChecked(False)
        if v.corte_pela_face:
            v.definir_corte_pela_face(False)
        if v.planos_da_vista:
            v.definir_planos([])
        v.caixa_corte.setChecked(False)
        v.mostrar_tudo()
        self.vista_padrao(None)

    # --- marcação (27/11/2026, como no Trimble Connect) ------------------------------------------------------------
    def marcar(self, ligar: bool) -> None:
        """Entra na marcação (a barra de marcação toma o lugar da barra do alto) ou sai dela."""
        self.barra.setVisible(not ligar)
        self.barra_marcacao.setVisible(ligar)
        self.esc_marcacao.setEnabled(ligar)
        if ligar:
            self.barra_marcacao.escolher(self.vista.modo_marcacao or "Nuvem")
        else:
            self.vista.definir_modo_marcacao(None)

    def pedir_anotacao(self, marcacoes, camera):
        """Pede título e área da anotação (os testes trocam por uma função)."""
        from estructo_ui.vista3d.barra_marcacao import DialogoNovaAnotacao
        dialogo = DialogoNovaAnotacao(self.autor_anotacao, self.disciplina_anotacao, self)
        return dialogo.anotacao(marcacoes, camera) if dialogo.exec() else None

    def capturar_anotacao(self):
        """Captura a vista com as marcações e cria a anotação (título e área pedidos); as marcações saem da vista e
        ficam na anotação. Devolve a anotação, ou None se cancelou."""
        from estructo_ui.vista3d.marcacoes import camera_da_vista, imagem_da_vista
        v = self.vista
        marcacoes = list(v.marcacoes().marcacoes)
        imagem = imagem_da_vista(v.renderer)
        anotacao = self.pedir_anotacao(marcacoes, camera_da_vista(v.renderer))
        if anotacao is None:
            return None
        anotacao.estado = v.estado_3d(self.ifc_ocultos())   # corte, visibilidade e IFC (Vistas salvas, 28/11/2026)
        self.disciplina_anotacao = anotacao.disciplina
        v.limpar_marcacoes(registrar=False)
        self.anotacaoCriada.emit(anotacao, imagem)
        return anotacao

    # --- vistas salvas (28/11/2026, como as do Trimble Connect) -------------------------------------------------
    def ifc_ocultos(self) -> list[str]:
        return [m.id for m in self.modelos_ifc if not m.visivel]

    def estado_atual(self) -> tuple[dict, dict]:
        """(câmera, estado) da vista agora, para a vista salva e para a anotação."""
        from estructo_ui.vista3d.marcacoes import camera_da_vista
        return camera_da_vista(self.vista.renderer), self.vista.estado_3d(self.ifc_ocultos())

    def _miniatura(self) -> str:
        from estructo_ui.vista3d.marcacoes import imagem_da_vista
        from estructo_ui.vista3d.painel_vistas import miniatura_png
        self.vista.desenhar_agora()
        try:
            return miniatura_png(imagem_da_vista(self.vista.renderer))
        except Exception:                                # noqa: BLE001 — sem imagem (sem GPU): cartão cinza
            return ""

    def definir_vistas_salvas(self, vistas) -> None:
        import copy
        self.vistas_salvas = copy.deepcopy(list(vistas))
        self.vistas.montar()

    def _vista(self, vista_id: str):
        return next((v for v in self.vistas_salvas if v.id == vista_id), None)

    def _mudou_vistas(self, escolher: str | None = None) -> None:
        import copy
        self.vistas.montar(escolher)
        self.vistasSalvasAlteradas.emit(copy.deepcopy(self.vistas_salvas))

    def salvar_vista(self, nome: str | None = None):
        """Salva a vista atual com o próximo nome livre («Vista n») ou o nome dado. Devolve a VistaSalva."""
        import copy
        import datetime

        from estructo.modelo.vistas_salvas import VistaSalva, nome_livre
        camera, estado = self.estado_atual()
        v = VistaSalva(nome=(nome or "").strip() or nome_livre(self.vistas_salvas), camera=camera, estado=estado,
                       marcacoes=copy.deepcopy(list(self.vista.marcacoes().marcacoes)), miniatura=self._miniatura(),
                       autor=self.autor_anotacao, data=datetime.date.today().strftime("%d/%m/%Y"))
        self.vistas_salvas.append(v)
        self._mudou_vistas(v.id)
        return v

    def atualizar_vista(self, vista_id: str) -> bool:
        """A vista escolhida passa a guardar a vista como está agora (o nome fica)."""
        import copy
        v = self._vista(vista_id)
        if v is None:
            return False
        v.camera, v.estado = self.estado_atual()
        v.marcacoes = copy.deepcopy(list(self.vista.marcacoes().marcacoes))
        v.miniatura = self._miniatura()
        self._mudou_vistas(vista_id)
        return True

    def aplicar_vista(self, vista_id: str) -> bool:
        """Volta à vista salva: câmera, corte, visibilidade, olho dos IFC e marcações."""
        import copy
        v = self._vista(vista_id)
        if v is None:
            return False
        self.aplicar_estado(v.camera, v.estado)
        lista = self.vistas.lista                       # a vista aplicada fica escolhida no painel
        for k in range(lista.count()):
            if lista.item(k).data(self.vistas.ID) == vista_id and lista.currentRow() != k:
                lista.setCurrentRow(k)
        self.vista.marcacoes().carregar(copy.deepcopy(v.marcacoes))
        self.vista.desenhar_agora()
        return True

    def aplicar_estado(self, camera: dict, estado: dict) -> None:
        """Câmera e estado guardados (vista salva ou item da compatibilização), com o olho de cada IFC."""
        if estado:
            ocultos = set(estado.get("ifc_ocultos", []))
            mudou = False
            for m in self.modelos_ifc:
                visivel = m.id not in ocultos
                if m.visivel != visivel:
                    m.visivel, mudou = visivel, True
            if mudou:
                self._mudou_ifc()
            self.vista.aplicar_estado_3d(estado, camera or None)
            from estructo.modelo.estado_vista import completar
            e = completar(estado)
            self.definir_fantasma(e["fantasma"])
            self.definir_opacidade_modelos(e["opacidade_modelos"])
        elif camera:
            self.vista.aplicar_camera(camera)
            self.vista.desenhar()
        self.modelos.atualizar_olhos()
        self.camadas.montar()

    def renomear_vista(self, vista_id: str, nome: str) -> bool:
        """Falso com nome vazio ou já usado por outra vista (sem diferenciar maiúsculas)."""
        v, nome = self._vista(vista_id), (nome or "").strip()
        if v is None or not nome or any(o.id != vista_id and o.nome.strip().casefold() == nome.casefold()
                                        for o in self.vistas_salvas):
            return False
        if nome != v.nome:
            v.nome = nome
            self._mudou_vistas(vista_id)
        return True

    def pedir_renomear_vista(self, vista_id: str) -> None:
        v = self._vista(vista_id)
        if v is None:
            return
        novo = self.pedir_texto_ifc("Renomear vista", "Nome", v.nome)
        if novo is not None and not self.renomear_vista(vista_id, novo) and novo.strip() != v.nome:
            self.vista.setToolTip(f"Já existe uma vista com o nome {novo.strip()}." if novo.strip() else "")

    def mover_vista(self, vista_id: str, passo: int) -> bool:
        from estructo.modelo.vistas_salvas import mover
        if mover(self.vistas_salvas, vista_id, passo):
            self._mudou_vistas(vista_id)
            return True
        return False

    def excluir_vista(self, vista_id: str) -> bool:
        v = self._vista(vista_id)
        if v is None:
            return False
        self.vistas_salvas.remove(v)
        self._mudou_vistas()
        return True

    def pedir_excluir_vista(self, vista_id: str) -> None:
        v = self._vista(vista_id)
        if v is not None and self.confirmar_ifc(f"Excluir a vista salva «{v.nome}»?"):
            self.excluir_vista(vista_id)

    # --- caixas de corte salvas (28/11/2026) ---------------------------------------------------------------------
    def definir_caixas_corte(self, caixas) -> None:
        import copy
        self.caixas_corte = copy.deepcopy(list(caixas))
        self.caixas.montar()

    def _caixa(self, caixa_id: str):
        return next((c for c in self.caixas_corte if c.id == caixa_id), None)

    def _mudou_caixas(self, escolher: str | None = None) -> None:
        import copy
        self.caixas.montar(escolher)
        self.caixasCorteAlteradas.emit(copy.deepcopy(self.caixas_corte))

    def _corte_da_caixa_atual(self) -> dict | None:
        from estructo.cena3d import CaixaCorte
        from estructo.modelo.estado_vista import corte_para_dados
        corte = self.vista.cena.corte
        return corte_para_dados(corte) if isinstance(corte, CaixaCorte) else None

    def nova_caixa_livre(self) -> None:
        """Os dois próximos cliques no modelo criam uma caixa livre, que entra na lista com o próximo nome."""
        self._salvar_caixa_criada = True
        self.vista.iniciar_caixa_livre()

    def _caixa_livre_sem_salvar(self) -> None:
        """A do menu não entra na lista, nem depois de uma «Nova caixa livre» cancelada no meio."""
        self._salvar_caixa_criada = False

    def _caixa_livre_criada(self) -> None:
        if self._salvar_caixa_criada:
            self._salvar_caixa_criada = False
            self.salvar_caixa()

    def salvar_caixa(self, nome: str | None = None):
        """Salva a caixa de corte ligada na vista com o próximo nome livre («Caixa n») ou o nome dado. Devolve a
        CaixaSalva (None sem caixa ligada)."""
        from estructo.modelo.caixas_corte import NOME_BASE, CaixaSalva
        from estructo.modelo.vistas_salvas import nome_livre
        corte = self._corte_da_caixa_atual()
        if corte is None:
            self.vista.setToolTip("Ligue uma caixa de corte antes de salvar.")
            return None
        c = CaixaSalva(nome=(nome or "").strip() or nome_livre(self.caixas_corte, NOME_BASE), corte=corte)
        self.caixas_corte.append(c)
        self._mudou_caixas(c.id)
        return c

    def atualizar_caixa(self, caixa_id: str) -> bool:
        c, corte = self._caixa(caixa_id), self._corte_da_caixa_atual()
        if c is None or corte is None:
            return False
        c.corte = corte
        self._mudou_caixas(caixa_id)
        return True

    def ligar_caixa(self, caixa_id: str) -> bool:
        """Liga a caixa salva na vista, com o manipulador para editar (a livre gira)."""
        from estructo.modelo.estado_vista import corte_de_dados
        c = self._caixa(caixa_id)
        if c is None:
            return False
        caixa = corte_de_dados(c.corte)
        self.vista.ajustar_caixa_corte(caixa.minimo, caixa.maximo, livre=caixa.livre, eixos=caixa.eixos)
        return True

    def marcar_na_prancha(self, caixa_id: str, marcado: bool) -> bool:
        c = self._caixa(caixa_id)
        if c is None or c.na_prancha == bool(marcado):
            return False
        c.na_prancha = bool(marcado)
        self._mudou_caixas(caixa_id)
        return True

    def renomear_caixa(self, caixa_id: str, nome: str) -> bool:
        """Falso com nome vazio ou já usado por outra caixa (sem diferenciar maiúsculas)."""
        c, nome = self._caixa(caixa_id), (nome or "").strip()
        if c is None or not nome or any(o.id != caixa_id and o.nome.strip().casefold() == nome.casefold()
                                        for o in self.caixas_corte):
            return False
        if nome != c.nome:
            c.nome = nome
            self._mudou_caixas(caixa_id)
        return True

    def pedir_renomear_caixa(self, caixa_id: str) -> None:
        c = self._caixa(caixa_id)
        if c is None:
            return
        novo = self.pedir_texto_ifc("Renomear caixa de corte", "Nome", c.nome)
        if novo is not None and not self.renomear_caixa(caixa_id, novo) and novo.strip() != c.nome:
            self.vista.setToolTip(f"Já existe uma caixa com o nome {novo.strip()}." if novo.strip() else "")

    def excluir_caixa(self, caixa_id: str) -> bool:
        c = self._caixa(caixa_id)
        if c is None:
            return False
        self.caixas_corte.remove(c)
        self._mudou_caixas()
        return True

    def pedir_excluir_caixa(self, caixa_id: str) -> None:
        c = self._caixa(caixa_id)
        if c is not None and self.confirmar_ifc(f"Excluir a caixa de corte «{c.nome}»?"):
            self.excluir_caixa(caixa_id)

    # --- organizador (28/11/2026) ---------------------------------------------------------------------------------
    def definir_grupos_3d(self, grupos) -> None:
        import copy
        self.grupos_3d = copy.deepcopy(list(grupos))
        self.aplicar_grupos()

    def _grupo(self, grupo_id: str):
        return next((g for g in self.grupos_3d if g.id == grupo_id), None)

    def _nomes_elementos(self) -> dict[str, str]:
        from estructo.bim.dxf_3d import nomes_dos_elementos
        return nomes_dos_elementos(self.edificio)

    def membros_grupo(self, grupo_id: str) -> frozenset[str]:
        from estructo.modelo.organizador import membros
        g = self._grupo(grupo_id)
        return membros(g, self.vista.cena.prismas(), self._nomes_elementos()) if g else frozenset()

    def aplicar_grupos(self) -> None:
        """Cor e olho dos grupos na cena (também quando o modelo muda: os grupos por regra acompanham)."""
        from estructo.modelo.organizador import cores_dos_grupos, escondidos_dos_grupos
        prismas, nomes = self.vista.cena.prismas(), self._nomes_elementos()
        self.vista.cena.definir_grupos(cores_dos_grupos(self.grupos_3d, prismas, nomes),
                                       escondidos_dos_grupos(self.grupos_3d, prismas, nomes))
        self.organizador.montar()
        self.vista.desenhar()
        self._sombra_envelheceu()

    def _mudou_grupos(self, escolher: str | None = None) -> None:
        import copy
        self.aplicar_grupos()
        self.organizador.montar(escolher)
        self.gruposAlterados.emit(copy.deepcopy(self.grupos_3d))

    def _nome_grupo(self, nome: str | None, base: str = "Grupo") -> str:
        from estructo.modelo.organizador import nome_livre
        nome = (nome or "").strip()
        usados = {g.nome.strip().casefold() for g in self.grupos_3d}
        return nome if nome and nome.casefold() not in usados else nome_livre(self.grupos_3d, nome or base)

    def novo_grupo_da_selecao(self, nome: str | None = None, cor=None):
        """Grupo manual com a seleção da vista. Sem seleção, nada (devolve None)."""
        from estructo.modelo.organizador import GrupoOrganizador
        chaves = sorted(self.vista.cena.selecao)
        if not chaves:
            return None
        g = GrupoOrganizador(self._nome_grupo(nome), chaves=chaves, cor=cor)
        self.grupos_3d.append(g)
        self._mudou_grupos(g.id)
        return g

    def novo_grupo_por_regra(self, nome: str | None = None, tipos=(), pavimentos=(), texto: str = "", cor=None):
        from estructo.modelo.organizador import GrupoOrganizador
        g = GrupoOrganizador(self._nome_grupo(nome), tipos=list(tipos), pavimentos=list(pavimentos), texto=texto,
                             cor=cor)
        if not g.por_regra:
            return None
        self.grupos_3d.append(g)
        self._mudou_grupos(g.id)
        return g

    def grupos_por_tipo(self) -> list:
        """Um grupo por tipo de elemento presente no edifício, com a cor do tipo; o tipo que já tem grupo de regra só
        com ele fica como está."""
        from estructo.modelo.organizador import GrupoOrganizador
        from estructo_ui.vista3d.painel_organizador import CORES_POR_TIPO, ROTULO_TIPO, TIPOS_ORGANIZADOR
        presentes = {p.tipo for p in self.vista.cena.prismas()}
        ja = {tuple(g.tipos) for g in self.grupos_3d if g.por_regra and not g.pavimentos and not g.texto.strip()}
        novos = []
        for t in TIPOS_ORGANIZADOR:
            if t in presentes and (t,) not in ja:
                g = GrupoOrganizador(self._nome_grupo(ROTULO_TIPO[t]), tipos=[t], cor=CORES_POR_TIPO[t])
                self.grupos_3d.append(g)
                novos.append(g)
        if novos:
            self._mudou_grupos(novos[0].id)
        return novos

    def editar_grupo(self, grupo_id: str, nome: str | None = None, **regra) -> bool:
        """Nome e, no grupo por regra, tipos, pavimentos e texto. Falso com nome já usado por outro grupo."""
        g = self._grupo(grupo_id)
        if g is None:
            return False
        if nome is not None:
            nome = nome.strip()
            if not nome or any(o is not g and o.nome.strip().casefold() == nome.casefold() for o in self.grupos_3d):
                return False
            g.nome = nome
        if not g.chaves:
            for campo in ("tipos", "pavimentos"):
                if campo in regra:
                    setattr(g, campo, list(regra[campo]))
            if "texto" in regra:
                g.texto = regra["texto"]
        self._mudou_grupos(grupo_id)
        return True

    def definir_cor_grupo(self, grupo_id: str, cor) -> None:
        g = self._grupo(grupo_id)
        if g is not None:
            g.cor = None if cor is None else tuple(float(c) for c in cor)
            self._mudou_grupos(grupo_id)

    def mostrar_grupo(self, grupo_id: str, visivel: bool) -> None:
        g = self._grupo(grupo_id)
        if g is not None and g.visivel != visivel:
            g.visivel = visivel
            self._mudou_grupos(grupo_id)

    def excluir_grupo(self, grupo_id: str) -> bool:
        g = self._grupo(grupo_id)
        if g is None:
            return False
        self.grupos_3d.remove(g)
        self._mudou_grupos()
        return True

    def selecionar_grupo(self, grupo_id: str) -> frozenset[str]:
        """As peças do grupo viram a seleção (pela mesma via da seleção por área)."""
        chaves = self.membros_grupo(grupo_id)
        if chaves:
            self.vista.areaEscolhida.emit(frozenset(chaves), False)
        return chaves

    def pedir_grupo_por_regra(self):
        from estructo_ui.vista3d.painel_organizador import DialogoRegraGrupo
        d = DialogoRegraGrupo([(p.id, p.nome) for p in self.edificio.pavimentos], None, self)
        if not d.exec():
            return None
        r = d.regra()
        return self.novo_grupo_por_regra(r["nome"], r["tipos"], r["pavimentos"], r["texto"])

    def pedir_editar_grupo(self, grupo_id: str) -> None:
        g = self._grupo(grupo_id)
        if g is None:
            return
        if g.chaves:
            nome = self.pedir_texto_ifc("Renomear grupo", "Nome", g.nome)
            if nome is not None:
                self.editar_grupo(grupo_id, nome)
            return
        from estructo_ui.vista3d.painel_organizador import DialogoRegraGrupo
        d = DialogoRegraGrupo([(p.id, p.nome) for p in self.edificio.pavimentos], g, self)
        if d.exec():
            r = d.regra()
            self.editar_grupo(grupo_id, r.pop("nome") or g.nome, **r)

    def pedir_cor_grupo(self, grupo_id: str) -> None:
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog
        g = self._grupo(grupo_id)
        if g is None:
            return
        cor = QColorDialog.getColor(QColor.fromRgbF(*(g.cor or (0.75, 0.75, 0.73))), self, f"Cor de {g.nome}")
        if cor.isValid():
            self.definir_cor_grupo(grupo_id, (cor.redF(), cor.greenF(), cor.blueF()))

    # --- IFC das disciplinas (compatibilização, 27/11/2026) -----------------------------------------------------
    def _caminho_ifc(self, m) -> str:
        import os
        return m.caminho if os.path.isabs(m.caminho) or not self.pasta_base else os.path.join(self.pasta_base,
                                                                                                m.caminho)

    def definir_modelos_ifc(self, modelos) -> None:
        """Os IFC desta vista (lidos do disco; os que falham ficam na lista em vermelho, com o motivo)."""
        import copy
        self.modelos_ifc = copy.deepcopy(list(modelos))
        self._refazer_ifc()

    _ifc_lidos: dict = {}      # id do modelo → (assinatura do arquivo, malhas); trocado inteiro, nunca alterado aqui

    def _refazer_ifc(self) -> None:
        import os

        from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc
        from estructo_ui.vista3d.modelos_ifc import CamadaIFC
        if self.camada_ifc is None:
            self.camada_ifc = CamadaIFC(self.vista.renderer)
            self.camada_ifc.fator = self.vista.cena.opacidade_modelos
            self.camada_ifc.exibicao = self.vista.cena.exibicao
            self.vista.escolha_ifc = self.camada_ifc.escolher
            self.vista.face_ifc = self.camada_ifc.face
            self.vista.aplicar_escolha_ifc = self.selecionar_ifc
        self.erros_ifc = {}
        geo = getattr(self, "georreferencia", None)

        def assinatura(caminho):               # o que obriga a ler de novo: outro arquivo, regravado ou outra origem
            try:
                st = os.stat(caminho)
            except OSError:
                return None
            return os.path.abspath(caminho), st.st_mtime_ns, st.st_size, geo
        antes, self._ifc_lidos, pedidos = self._ifc_lidos, {}, []
        for m in self.modelos_ifc:
            caminho = self._caminho_ifc(m)
            sinal = assinatura(caminho)
            if sinal is not None and m.id in antes and antes[m.id][0] == sinal:
                self._ifc_lidos[m.id] = antes[m.id]
            else:
                pedidos.append((m, caminho, sinal))

        def ler_todos():                       # fluidez (11/12/2026): o IFC grande levava até 35 s na linha da tela
            saida = []
            for m, caminho, sinal in pedidos:
                try:
                    saida.append((m, sinal, ler_ifc(caminho, geo), None))
                except ErroLeituraIFC as erro:
                    saida.append((m, sinal, None, str(erro)))
            return saida
        lidos = _em_segundo_plano(ler_todos, "Lendo os modelos IFC…", self) if pedidos else []
        for m, sinal, malhas, erro in lidos:
            if erro is None:
                self._ifc_lidos[m.id] = (sinal, malhas)
            else:
                self.erros_ifc[m.id] = erro
        self.camada_ifc.definir([(m, self._ifc_lidos[m.id][1]) for m in self.modelos_ifc if m.id in self._ifc_lidos])
        if self.selecao_ifc is not None and self.camada_ifc.destaque is None:
            self.selecionar_ifc(None)          # a peça escolhida saiu com o arquivo de antes
        self.modelos.montar_ifc()
        self.vista.desenhar()

    def selecionar_ifc(self, escolha) -> None:
        """Elemento de IFC escolhido no clique (None limpa): destaque, barra flutuante e Propriedades."""
        if escolha is not None and self.camada_ifc is not None and self.camada_ifc.malha(escolha) is None:
            escolha = None
        if escolha is None and self.selecao_ifc is None:
            return
        self.selecao_ifc = escolha
        if self.camada_ifc is not None:
            self.camada_ifc.destacar(escolha)
        if escolha is not None:
            self.barra_selecao.mostrar(1)
            if self.propriedades.isVisible():
                self.propriedades.mostrar(frozenset())
        elif not self.vista.cena.selecao:
            self.barra_selecao.mostrar(0)
            if self.propriedades.isVisible():
                self.propriedades.mostrar(frozenset())
        self.vista.desenhar()

    def grupos_ifc(self) -> list:
        """Propriedades do elemento de IFC escolhido, com o modelo (disciplina, nome e arquivo) por último."""
        from estructo.bim.leitura_ifc import propriedades
        if self.selecao_ifc is None or self.camada_ifc is None:
            return []
        m = self._modelo(self.selecao_ifc[0])
        malha = self.camada_ifc.malha(self.selecao_ifc)
        if m is None or malha is None:
            return []
        import os
        grupos = propriedades(self._caminho_ifc(m), malha)
        return grupos + [("Modelo", [("Disciplina", m.disciplina), ("Modelo", m.nome),
                                     ("Arquivo", os.path.basename(m.caminho)), ("Formato", "IFC")])]

    def _mudou_ifc(self) -> None:
        import copy
        self._refazer_ifc()
        self.modelosIfcAlterados.emit(copy.deepcopy(self.modelos_ifc))

    def carregar_ifc(self, caminho: str, disciplina: str):
        """Acrescenta o IFC (estilo padrão da disciplina). Devolve o ModeloIFC, ou None se não abriu."""
        import os

        from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc
        from estructo.modelo.modelos_ifc import novo_modelo
        try:
            geo = getattr(self, "georreferencia", None)
            _em_segundo_plano(lambda: ler_ifc(caminho, geo), "Lendo o modelo IFC…", self)
        except ErroLeituraIFC as erro:
            self.vista.setToolTip(str(erro))
            self.ultimo_erro_ifc = str(erro)
            return None
        m = novo_modelo(caminho, disciplina, os.path.splitext(os.path.basename(caminho))[0])
        self.modelos_ifc.append(m)
        self._mudou_ifc()
        return m

    def estilo_ifc(self, modelo_id: str, **campos) -> None:
        m = next((x for x in self.modelos_ifc if x.id == modelo_id), None)
        if m is None:
            return
        for nome, valor in campos.items():
            setattr(m, nome, valor)
        self._mudou_ifc()

    def remover_ifc(self, modelo_id: str) -> None:
        self.modelos_ifc = [m for m in self.modelos_ifc if m.id != modelo_id]
        self._mudou_ifc()

    def mostrar_ifc(self, ids, visivel: bool) -> None:
        """Mostra ou oculta os IFC `ids` (None = todos) de uma vez, numa alteração só."""
        mudou = False
        for m in self.modelos_ifc:
            if (ids is None or m.id in ids) and m.visivel != visivel:
                m.visivel = visivel
                mudou = True
        if mudou:
            self._mudou_ifc()

    def alternar_todos_ifc(self) -> None:
        """Clique no botão da barra: algum visível → oculta todos; senão mostra todos."""
        if self.modelos_ifc:
            self.mostrar_ifc(None, not any(m.visivel for m in self.modelos_ifc))

    def _montar_menu_ifc(self) -> None:
        menu = self.menu_ifc
        menu.clear()
        if not self.modelos_ifc:
            a = menu.addAction("Nenhum IFC carregado")
            a.setEnabled(False)
        for m in self.modelos_ifc:
            a = menu.addAction(f"{m.disciplina}  ·  {m.nome}")       # sem ícone: a marca de visível aparece
            a.setObjectName(f"tc_ifc_{m.id}")
            a.setCheckable(True)
            a.setChecked(m.visivel)
            if m.id in self.erros_ifc:
                a.setEnabled(False)
                a.setToolTip(self.erros_ifc[m.id])
            a.toggled.connect(lambda marcado, i=m.id: self.mostrar_ifc({i}, marcado))
        menu.addSeparator()
        todos = menu.addAction("Mostrar todos")
        todos.setObjectName("tc_ifc_mostrar_todos")
        todos.triggered.connect(lambda: self.mostrar_ifc(None, True))
        nenhum = menu.addAction("Ocultar todos")
        nenhum.setObjectName("tc_ifc_ocultar_todos")
        nenhum.triggered.connect(lambda: self.mostrar_ifc(None, False))
        menu.addSeparator()
        carregar = menu.addAction(icone("importar_ifc"), "Carregar IFC…")
        carregar.triggered.connect(lambda: self.pedir_ifc())

    def escolher_arquivo_ifc(self) -> str:
        """Arquivo IFC escolhido (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _f = QFileDialog.getOpenFileName(self, "Carregar IFC da disciplina", self.pasta_base or "",
                                                  "IFC (*.ifc)")
        return caminho

    def escolher_disciplina_ifc(self, caminho: str) -> str | None:
        import os

        from estructo_ui.vista3d.painel_ifc import DialogoDisciplinaIFC
        d = DialogoDisciplinaIFC(os.path.basename(caminho), self)
        return d.disciplina.currentData() if d.exec() else None

    def pedir_ifc(self):
        from PySide6.QtWidgets import QApplication, QMessageBox
        caminho = self.escolher_arquivo_ifc()
        if not caminho:
            return None
        disciplina = self.escolher_disciplina_ifc(caminho)
        if not disciplina:
            return None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            m = self.carregar_ifc(caminho, disciplina)
        finally:
            QApplication.restoreOverrideCursor()
        if m is None:
            QMessageBox.warning(self, "Carregar IFC", getattr(self, "ultimo_erro_ifc", "IFC não abriu."))
        return m

    def _modelo(self, modelo_id: str):
        return next((x for x in self.modelos_ifc if x.id == modelo_id), None)

    def pedir_texto_ifc(self, titulo: str, rotulo: str, texto: str) -> str | None:
        """Texto pedido ao usuário (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QInputDialog
        novo, ok = QInputDialog.getText(self, titulo, rotulo, text=texto)
        return novo if ok else None

    def confirmar_ifc(self, pergunta: str) -> bool:
        """Confirmação (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self, "IFC das disciplinas", pergunta) == QMessageBox.StandardButton.Yes

    def pedir_renomear_ifc(self, modelo_id: str) -> None:
        m = self._modelo(modelo_id)
        if m is None:
            return
        novo = self.pedir_texto_ifc("Renomear IFC", "Nome", m.nome)
        if novo is not None and novo.strip() and novo.strip() != m.nome:
            self.estilo_ifc(modelo_id, nome=novo.strip())

    def pedir_excluir_ifc(self, modelo_id: str) -> None:
        m = self._modelo(modelo_id)
        if m is not None and self.confirmar_ifc(f"Excluir «{m.nome}» desta vista e do projeto? O arquivo IFC não é "
                                                "apagado do disco."):
            self.remover_ifc(modelo_id)

    def substituir_ifc(self, modelo_id: str, caminho: str) -> bool:
        """Troca o arquivo (revisão nova do projeto da disciplina), mantendo nome, disciplina e estilo."""
        from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc
        m = self._modelo(modelo_id)
        if m is None:
            return False
        try:
            geo = getattr(self, "georreferencia", None)
            _em_segundo_plano(lambda: ler_ifc(caminho, geo), "Lendo o modelo IFC…", self)
        except ErroLeituraIFC as erro:
            self.ultimo_erro_ifc = str(erro)
            return False
        self.estilo_ifc(modelo_id, caminho=caminho)
        return True

    def pedir_substituir_ifc(self, modelo_id: str) -> None:
        from PySide6.QtWidgets import QMessageBox
        caminho = self.escolher_arquivo_ifc()
        if caminho and not self.substituir_ifc(modelo_id, caminho):
            QMessageBox.warning(self, "Substituir IFC", getattr(self, "ultimo_erro_ifc", "IFC não abriu."))

    def enquadrar_modelo(self, modelo_id: str | None) -> None:
        """Enquadra o IFC escolhido (pela caixa dele) ou, sem IFC, a estrutura."""
        from estructo.bim.leitura_ifc import ErroLeituraIFC, limites, ler_ifc
        if self.editor_bim.travada:
            return
        m = self._modelo(modelo_id) if modelo_id else None
        if m is None:
            self.vista.enquadrar(None)
            return
        try:
            caixa = limites(ler_ifc(self._caminho_ifc(m), getattr(self, "georreferencia", None)))
        except ErroLeituraIFC:
            return
        if caixa is not None:
            (x0, y0, z0), (x1, y1, z1) = caixa
            self.vista.renderer.ren.ResetCamera(x0, x1, y0, y1, z0, z1)
            self.vista.cena.camera = self.vista.renderer.camera()
            self.vista.desenhar()

    def editar_estilo_ifc(self, modelo_id: str) -> None:
        from estructo_ui.vista3d.painel_ifc import DialogoEstiloIFC
        m = next((x for x in self.modelos_ifc if x.id == modelo_id), None)
        if m is not None:
            d = DialogoEstiloIFC(m, self)
            if d.exec():
                self.estilo_ifc(modelo_id, **d.campos())

    def tela_cheia(self, ligada: bool) -> None:
        self.showFullScreen() if ligada else self.showNormal()

    # --- painéis -------------------------------------------------------------------------------------------------
    def _abrir_painel(self, indice: int, marcado: bool) -> None:
        self.paineis.setVisible(marcado)
        if marcado:
            self.paineis.setCurrentIndex(indice)
            if self._paineis_velhos:
                self.paineis_em_dia()

    # --- os painéis acompanham o modelo (26/12/2026) -------------------------------------------------------------
    def _modelo_mudou(self) -> None:
        if self.vista.cena.edificio is not None:
            self._paineis_velhos = True
            self._relogio_paineis.start()

    def _conteudo_dos_paineis(self) -> tuple:
        """O que as árvores Modelos e Camadas mostram: elementos, tipos, pavimentos e nomes."""
        cena = self.vista.cena
        e = cena.edificio
        return (id(e), e.nome, tuple((p.id, p.nome, p.cota) for p in e.pavimentos), _nomes_rasos(e),
                {i: frozenset((p.pavimento_id, p.tipo) for p in ps) for i, ps in cena.por_elemento.items()})

    def paineis_em_dia(self) -> None:
        """O volume e as cotas de Propriedades e as árvores Modelos e Camadas como o modelo está agora: eram os da abertura da
        janela ou os de quando o elemento foi escolhido."""
        if self.vista.fechada or self.vista.cena.edificio is None:
            return
        if self.propriedades.isVisible() and self.selecao_ifc is None:
            self.propriedades.mostrar(self.vista.cena.selecao)
        if not self.paineis.isVisible():
            return                                    # refeitas quando o painel abrir
        self._paineis_velhos = False
        conteudo = self._conteudo_dos_paineis()
        if conteudo != self._assinatura_paineis:
            self._assinatura_paineis = conteudo
            self.modelos.remontar()
            self.camadas.montar()

    def mostrar_propriedades(self, mostrar: bool) -> None:
        self.propriedades.setVisible(mostrar)
        b = self.barra_selecao.botoes["propriedades"]
        b.blockSignals(True)
        b.setChecked(mostrar)
        b.blockSignals(False)
        if mostrar:
            self.propriedades.mostrar(self.vista.cena.selecao)

    def alternar_propriedades(self) -> None:
        self.mostrar_propriedades(not self.propriedades.isVisible())

    def _selecao_mudou(self, ids) -> None:
        if self.edificio is None:                       # ferros em 3D: a seleção é das barras (painel próprio)
            return
        if ids and self.selecao_ifc is not None:       # escolher a estrutura tira a escolha do IFC
            self.selecao_ifc = None
            if self.camada_ifc is not None:
                self.camada_ifc.destacar(None)
        self.barra_selecao.mostrar(len(ids) or (1 if self.selecao_ifc is not None else 0))
        if self.propriedades.isVisible():
            self.propriedades.mostrar(ids)

    def _visibilidade_mudou(self) -> None:
        if self.edificio is None:
            return
        self.modelos.atualizar_olhos()
        self.camadas.atualizar_olhos()

    def _clique_proprio(self, elemento: str, aditivo: bool) -> None:
        atual = self.vista.cena.selecao
        if not elemento:
            novos = atual if aditivo else frozenset()
        elif aditivo:
            novos = atual - {elemento} if elemento in atual else atual | {elemento}
        else:
            novos = frozenset({elemento})
        self.vista.selecionar(novos)

    def enquadrar_selecao(self) -> None:
        """Zoom na seleção (sem seleção, em tudo); com a vista do Detalhe BIM travada, a câmera fica parada."""
        if not self.editor_bim.travada:
            self.vista.enquadrar(self.vista.cena.selecao or None)

    def _atalhos(self) -> None:
        v = self.vista
        for tecla, acao in (("Space", self.enquadrar_selecao),
                            ("Backspace", v.ocultar_selecao),
                            ("Shift+Backspace", v.isolar_selecao),
                            ("F11", lambda: self.botoes["tela_cheia"].toggle()),
                            ("Ctrl+U", lambda: self.definir_modo_camera("rotacionar")),
                            ("Ctrl+I", lambda: self.definir_modo_camera("panorama")),
                            ("Ctrl+P", lambda: self.definir_modo_camera("olhar")),
                            ("Ctrl+O", lambda: self.definir_modo_camera("caminhar")),
                            ("Ctrl+A", lambda: self.definir_modo_camera("percurso"))):
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.ShortcutContext.WindowShortcut)
            atalho.activated.connect(acao)
        self.atalhos_exibicao: dict[str, QShortcut] = {}
        for chave in EXIBICOES:
            atalho = QShortcut(QKeySequence(ATALHOS_PADRAO[f"ver.exibicao_{chave}"]), self)
            atalho.activated.connect(lambda k=chave: v.definir_exibicao(k))
            self.atalhos_exibicao[chave] = atalho

    def definir_atalhos_da_exibicao(self, teclas: dict[str, str]) -> None:
        """As teclas que o usuário escolheu em Preferências."""
        for chave, atalho in self.atalhos_exibicao.items():
            atalho.setKey(QKeySequence(teclas.get(chave, "")))
        self.vista.mostrar_atalhos_da_exibicao(teclas)

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        barra = getattr(self, "barra_selecao", None)    # o Windows manda o resize antes de a barra existir
        if barra is not None and barra.isVisible():
            barra.posicionar()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self.camada_ifc is not None:
            self.camada_ifc.remover()
            self.camada_ifc = None
        self.acao_giro.setChecked(False)            # o relógio do giro para antes de a vista fechar
        self.vista.fechar()
        self.fechada.emit(self)
        super().closeEvent(evento)


def _em_segundo_plano(funcao, texto: str, pai):
    """A leitura do IFC (só domínio, guardada em `leitura_ifc`) numa linha de cálculo, com a janela de andamento."""
    from estructo_ui.janelas import em_segundo_plano
    return em_segundo_plano.executar(funcao, texto, pai, titulo="Ler IFC")
