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

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QSplitter,
                               QStackedWidget, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget, QWidgetAction)

from estructo_ui.tema.qt import icone
from estructo_ui.vista3d.widget import Vista3D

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
           "Estaca": "Estacas", "Escada": "Escadas", "Muro": "Muros", "Cubeta": "Cubetas", "Enchimento": "Enchimentos",
           "VigaAlavanca": "Vigas alavanca"}

EM_CONSTRUCAO = "em construção"

# câmera das vistas do Trimble Connect, ajustada pela silhueta do mesmo edifício (IFC v3, 28/11/2026): o campo de
# visão sai da proporção largura/altura das vistas frontal, de cima e esquerda (35° dá 0,640 / 1,191 / 0,594 contra
# 0,640 / 1,193 / 0,592 medidos); a distância, da altura na tela (0,783 contra 0,784 na frontal); o azimute e a
# elevação da axonométrica, da sobreposição das silhuetas (busca em grade, IoU 0,92; antes −50°/23°/49° davam 0,71)
AXON_AZIMUTE = -41.0
AXON_ELEVACAO = 18.0
AXON_CAMPO = 35.0
AXON_DISTANCIA = 1.601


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


def _em_construcao(b: QToolButton | QAction, item: str) -> None:
    b.setEnabled(False)
    b.setToolTip(f"{b.toolTip()} ({EM_CONSTRUCAO}: {item})")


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
        col.addWidget(self.arvore, 1)

    def montar(self) -> None:
        """Edifício → pavimentos (de cima para baixo) → tipos → elementos, pelos sólidos da cena."""
        cena = self.janela.vista.cena
        e = cena.edificio
        self.arvore.clear()
        if e is None:
            return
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
            olho(self.arvore.topLevelItem(k))

    def _clicado(self, item: QTreeWidgetItem, coluna: int) -> None:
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


class PainelEmConstrucao(QFrame):
    def __init__(self, titulo: str, texto: str, pai=None) -> None:
        super().__init__(pai)
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        t = QLabel(titulo)
        t.setObjectName("tc_titulo_painel")
        col.addWidget(t)
        aviso = QLabel(texto)
        aviso.setWordWrap(True)
        aviso.setObjectName("tc_subtitulo_painel")
        col.addWidget(aviso)
        col.addStretch(1)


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
        prismas = [p for i in sorted(ids) for p in cena.por_elemento.get(i, ())]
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
            ident = [("Nome", nome), ("Tipo", p.tipo), ("Pavimento", pavs.get(p.pavimento_id, "")),
                     ("ID", p.elemento_id)]
            return [("Elemento", ident), ("Geometria", geo), ("Modelo", modelo)]
        tipos = defaultdict(int)
        for i in ids:
            ps = cena.por_elemento.get(i, ())
            if ps:
                tipos[ps[0].tipo] += 1
        resumo = [("Elementos", str(len(ids)))] + [(PLURAIS.get(t, t), str(n)) for t, n in sorted(tipos.items())]
        return [("Seleção", resumo), ("Geometria", geo), ("Modelo", modelo)]

    def mostrar(self, ids) -> None:
        self.arvore.clear()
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


class BarraSelecao(_DaJanela, QFrame):
    """Barra escura embaixo, no meio da vista, só quando há seleção (como a do Trimble Connect)."""

    def __init__(self, janela: "JanelaVista3D") -> None:
        super().__init__(janela.vista)
        self.setObjectName("tc_barra_selecao")
        # janela nativa própria: fica por cima da área do VTK (OpenGL), como a barra flutuante da Vista3D
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        vista = janela.vista
        linha = QHBoxLayout(self)
        linha.setContentsMargins(10, 4, 6, 4)
        linha.setSpacing(2)
        self.contagem = QLabel("")
        self.contagem.setObjectName("tc_contagem_selecao")
        linha.addWidget(self.contagem)
        linha.addSpacing(6)
        self.botoes: dict[str, QToolButton] = {}

        def botao(chave, nome_icone, dica, acao, marcavel=False):
            b = QToolButton(self)
            b.setObjectName(f"tc_sel_{chave}")
            from estructo_ui.tema.qt import icone_claro
            b.setIcon(icone_claro(nome_icone))
            b.setIconSize(QSize(20, 20))
            b.setToolTip(dica)
            b.setAutoRaise(True)
            b.setCheckable(marcavel)
            if acao is not None:
                b.clicked.connect(acao)
            linha.addWidget(b)
            self.botoes[chave] = b
            return b

        botao("propriedades", "info", "Propriedades da seleção", janela.alternar_propriedades, marcavel=True)
        botao("enquadrar", "enquadrar", "Enquadrar a seleção (Espaço)", lambda: vista.enquadrar(vista.cena.selecao))
        cor = botao("cor", "cor", "Cores e transparência da seleção", None)
        cor.setMenu(MenuCorTransparencia(janela, cor))
        cor.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        botao("ocultar", "ocultar", "Ocultar a seleção (Backspace)", vista.ocultar_selecao)
        botao("ocultar_outros", "ocultar_outros", "Ocultar os outros: mostra só a seleção (Shift+Backspace)",
              vista.isolar_selecao)
        sep = QFrame(self)
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setObjectName("tc_separador_selecao")
        linha.addWidget(sep)
        alterar = QToolButton(self)
        alterar.setObjectName("tc_sel_alterar_visibilidade")
        alterar.setText("Alterar visibilidade")
        alterar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        alterar.setAutoRaise(True)
        menu = QMenu(alterar)
        menu.addAction("Ocultar", vista.ocultar_selecao)
        menu.addAction("Ocultar os outros", vista.isolar_selecao)
        menu.addAction("Mostrar tudo", vista.mostrar_tudo)
        menu.addAction("Transparência (liga ou desliga)", vista.alternar_transparencia)
        alterar.setMenu(menu)
        alterar.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        linha.addWidget(alterar)
        self.botoes["alterar_visibilidade"] = alterar
        self.hide()

    MARGEM = 14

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
    """«Cores e transparência» da seleção: a paleta (6 × 5), cor personalizada, transparência e «Restaurar». Com o
    modelo inteiro selecionado (painel Modelos), vale só para ele (pedido do Eng. Rodrigo, 27/11/2026 18h51)."""

    def __init__(self, janela: "JanelaVista3D", pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("tc_menu_cor")
        self._ref_janela = weakref.ref(janela)     # sem ciclo: a janela fechada sai da memória na hora
        from estructo.estilo3d import PALETA
        corpo = QWidget(self)
        col = QVBoxLayout(corpo)
        col.setContentsMargins(12, 8, 12, 8)
        col.addWidget(QLabel("Cor"))
        grade = QGridLayout()
        grade.setSpacing(6)
        self.botoes_cor: list[QToolButton] = []
        for k, c in enumerate(PALETA):
            b = QToolButton(corpo)
            b.setObjectName(f"tc_cor_{k}")
            r, g, bb = (round(x * 255) for x in c)
            b.setStyleSheet(f"QToolButton{{background:rgb({r},{g},{bb});border-radius:10px;border:1px solid "
                            f"rgba(0,0,0,40);min-width:20px;max-width:20px;min-height:20px;max-height:20px;}}")
            b.clicked.connect(lambda _c=False, cor=c: self.aplicar_cor(cor))
            grade.addWidget(b, k // 6, k % 6)
            self.botoes_cor.append(b)
        col.addLayout(grade)
        col.addWidget(QLabel("Personalizado"))
        mais = QToolButton(corpo)
        mais.setObjectName("tc_cor_personalizada")
        mais.setText("+")
        mais.setToolTip("Cor personalizada…")
        mais.clicked.connect(self._personalizada)
        col.addWidget(mais)
        col.addWidget(QLabel("Transparência"))
        self.transparencia = QSlider(Qt.Orientation.Horizontal, corpo)
        self.transparencia.setObjectName("tc_transparencia_selecao")
        self.transparencia.setRange(0, 95)
        self.transparencia.setToolTip("Transparência da seleção, de 0 % (opaco) a 95 %")
        self.transparencia.valueChanged.connect(self.aplicar_transparencia)
        col.addWidget(self.transparencia)
        restaurar = QPushButton("Restaurar", corpo)
        restaurar.setObjectName("tc_restaurar_cor")
        restaurar.clicked.connect(self.restaurar)
        col.addWidget(restaurar)
        acao = QWidgetAction(self)
        acao.setDefaultWidget(corpo)
        self.addAction(acao)
        self.aboutToShow.connect(self._sincronizar)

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


class JanelaVista3D(QWidget):
    fechada = Signal(object)

    def __init__(self, edificio, pavimento_id: str | None = None, fundo_escuro: bool = False,
                 selecao_propria: bool = False) -> None:
        """`selecao_propria`: o clique no 3D seleciona nesta janela (sem a janela principal, que normalmente recebe
        o clique e devolve a seleção do projeto)."""
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("janelaVista3d")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.edificio = edificio
        self.setWindowTitle(f"Estructo • 3D • {edificio.nome}")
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
        self.paineis.addWidget(PainelEmConstrucao("Vistas", "Vistas salvas com câmera, cortes, visibilidade e "
                                                  f"marcações ({EM_CONSTRUCAO})."))
        self.paineis.addWidget(PainelEmConstrucao("Organizador", "Grupos de objetos, manuais ou por regra, com cor "
                                                  f"própria ({EM_CONSTRUCAO})."))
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
                ("vistas", "captura", "Vistas salvas"),
                ("organizador", "filtro", "Organizador: grupos de objetos"))):
            acao = self.trilho.addAction(icone(nome_icone), dica)
            acao.setObjectName(f"tc_trilho_{chave}")
            acao.setCheckable(True)
            acao.triggered.connect(lambda marcado, i=k: self._abrir_painel(i, marcado))
            grupo_trilho.addAction(acao)
            self.acoes_trilho[chave] = acao
        self.acoes_trilho["modelos"].setChecked(True)

        self.barra_selecao = BarraSelecao(self)
        v.selecaoMudou.connect(self._selecao_mudou)
        v.visibilidadeMudou.connect(self._visibilidade_mudou)
        if selecao_propria:
            v.elementoClicado.connect(self._clique_proprio)
        self._atalhos()

        v.carregar(edificio, pavimento_id, modo="edificio")
        self.modelos.montar()
        self.camadas.montar()
        self.mostrar_propriedades(False)
        self.resize(1400, 860)

    # --- barra do alto ------------------------------------------------------------------------------------------
    def _montar_barra_superior(self) -> QToolBar:
        v = self.vista
        barra = QToolBar()
        barra.setObjectName("tc_barra")
        barra.setIconSize(QSize(20, 20))
        barra.setMovable(False)
        self.botoes: dict[str, QToolButton] = {}

        def add(b: QToolButton) -> QToolButton:
            barra.addWidget(b)
            self.botoes[b.objectName()[3:]] = b
            return b

        # câmera: rotacionar e panorama com o botão esquerdo (Ctrl+U, Ctrl+I); os outros modos ficam para depois
        menu_cam = QMenu(barra)
        grupo = QActionGroup(menu_cam)
        self.acoes_camera: dict[str, QAction] = {}
        for chave, rotulo, atalho in (("rotacionar", "Rotacionar", "Ctrl+U"), ("panorama", "Panorama", "Ctrl+I")):
            a = menu_cam.addAction(icone("rodar" if chave == "rotacionar" else "mao"), f"{rotulo}\t{atalho}")
            a.setObjectName(f"tc_camera_{chave}")
            a.setCheckable(True)
            a.triggered.connect(lambda _c=False, m=chave: self.definir_modo_camera(m))
            grupo.addAction(a)
            self.acoes_camera[chave] = a
        for rotulo, atalho in (("Olhar em volta", "Ctrl+P"), ("Modo caminhada", "Ctrl+O"),
                               ("Navegação em percurso", "Ctrl+A")):
            a = menu_cam.addAction(f"{rotulo}\t{atalho}")
            a.setEnabled(False)
            a.setToolTip(EM_CONSTRUCAO)
        self.acoes_camera["rotacionar"].setChecked(True)
        cam = add(_botao(barra, "camera", "rodar", "Controles de câmera: rotacionar (Ctrl+U) ou panorama (Ctrl+I) "
                         "com o botão esquerdo; roda = zoom no cursor; botão do meio = panorama", menu_cam))
        cam.clicked.connect(lambda: self.definir_modo_camera(
            "panorama" if self.modo_camera == "rotacionar" else "rotacionar"))
        barra.addSeparator()
        sel = add(_botao(barra, "selecao", "selecionar", "Seleção de um objeto (Ctrl soma à seleção)", marcavel=True))
        sel.setChecked(True)
        area = add(_botao(barra, "selecao_area", "selecao_area", "Seleção por área"))
        _em_construcao(area, "fatia 4")
        barra.addSeparator()
        add(_botao(barra, "medir", "medir", "Medir: distância, ponto único, ângulo e inclinação (Esc conclui)",
                   v.medir.menu())).clicked.connect(lambda: v.modos_medicao["Distância"].setChecked(True))
        add(_botao(barra, "corte", "plano_corte", "Planos de corte e caixa de corte", v.corte.menu())).clicked.connect(
            lambda: v.planos["Z"].setChecked(True))
        barra.addSeparator()
        menu_vistas = QMenu(barra)
        for chave, rotulo, direcao in VISTAS_PADRAO:
            a = menu_vistas.addAction(rotulo)
            a.setObjectName(f"tc_vista_{chave}")
            a.triggered.connect(lambda _c=False, d=direcao: self.vista_padrao(d))
        add(_botao(barra, "vistas", "vista_iso", "Vistas padrão (clique: axonométrica)", menu_vistas)).clicked.connect(
            lambda: self.vista_padrao(None))
        proj = add(_botao(barra, "projecao", "ortogonal", "Projeção ortogonal (desmarcado: perspectiva)",
                          marcavel=True))
        proj.setChecked(v.ortogonal.isChecked())
        proj.toggled.connect(v.ortogonal.setChecked)
        v.ortogonal.toggled.connect(lambda m: (proj.blockSignals(True), proj.setChecked(m), proj.blockSignals(False)))
        barra.addSeparator()
        add(_botao(barra, "mostrar_tudo", "mostrar_tudo", "Mostrar todos os objetos ocultos")).clicked.connect(
            v.mostrar_tudo)
        fantasma = add(_botao(barra, "fantasma", "fantasma", "Modo fantasma: ocultos em transparência alta",
                              marcavel=True))
        _em_construcao(fantasma, "fatia 2")
        add(_botao(barra, "visibilidade", "visibilidade", "Visibilidade: ocultar, isolar, mostrar tudo, "
                   "transparência e cor", v.visibilidade.menu())).clicked.connect(v.ocultar_selecao)
        transp = add(_botao(barra, "transparencia", "transparencia", "Ajustar a transparência de todos os modelos"))
        _em_construcao(transp, "fatia 2")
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
        self.acoes_camera[modo].setChecked(True)
        self.botoes["camera"].setIcon(icone("rodar" if modo == "rotacionar" else "mao"))

    def vista_padrao(self, direcao) -> None:
        """As sete vistas do Trimble Connect: todas em perspectiva, enquadrando o modelo; a axonométrica com a câmera
        medida nas capturas do mesmo edifício (AXON_*)."""
        import math

        from estructo.cena3d import Camera
        v = self.vista
        if direcao is None:
            az, el = math.radians(AXON_AZIMUTE), math.radians(AXON_ELEVACAO)
            direcao = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
        caixa = v.cena.caixa(v.cena.mostrados())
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

    def reinicializar(self) -> None:
        v = self.vista
        v.cena.definir_transparencia(list(v.cena.transparentes), False)
        v.cena.definir_cor(list(v.cena.cores), None)
        for acao in v.planos.values():
            acao.setChecked(False)
        v.caixa_corte.setChecked(False)
        v.mostrar_tudo()
        self.vista_padrao(None)

    def tela_cheia(self, ligada: bool) -> None:
        self.showFullScreen() if ligada else self.showNormal()

    # --- painéis -------------------------------------------------------------------------------------------------
    def _abrir_painel(self, indice: int, marcado: bool) -> None:
        self.paineis.setVisible(marcado)
        if marcado:
            self.paineis.setCurrentIndex(indice)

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
        self.barra_selecao.mostrar(len(ids))
        if self.propriedades.isVisible():
            self.propriedades.mostrar(ids)

    def _visibilidade_mudou(self) -> None:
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

    def _atalhos(self) -> None:
        v = self.vista
        for tecla, acao in (("Space", lambda: v.enquadrar(v.cena.selecao or None)),
                            ("Backspace", v.ocultar_selecao),
                            ("Shift+Backspace", v.isolar_selecao),
                            ("F11", lambda: self.botoes["tela_cheia"].toggle()),
                            ("Ctrl+U", lambda: self.definir_modo_camera("rotacionar")),
                            ("Ctrl+I", lambda: self.definir_modo_camera("panorama"))):
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.ShortcutContext.WindowShortcut)
            atalho.activated.connect(acao)

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        if self.barra_selecao.isVisible():
            self.barra_selecao.posicionar()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        self.fechada.emit(self)
        super().closeEvent(evento)
