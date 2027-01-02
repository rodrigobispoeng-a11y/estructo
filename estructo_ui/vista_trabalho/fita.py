"""Ribbon da vista de trabalho (IU.RM2, pedido do Eng. Rodrigo de 26/12/2026: «Organize as ferramentas da ribbon»): as ferramentas em abas e
grupos, com o mesmo desenho da ribbon do programa, no lugar das linhas de botões que passavam da largura da janela.

A ferramenta continua a ser uma `QAction` de `JanelaVistaTrabalho.acoes`, criada por `acao_da_fita`; aqui se diz só onde ela aparece. A que não está no
`ARRANJO` cai em «Outras ferramentas», para nenhuma sumir; id ainda não criado é ignorado, porque as frentes chegam à main em qualquer ordem.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.ribbon import Ribbon
from estructo_ui.ribbon_dados import GRANDE, PEQUENO, AbaRibbon, Etapa, GrupoRibbon, ItemRibbon
from estructo_ui.tema.qt import icone

ESTRUTURA, CARGAS, FECHAMENTOS, PECAS, LIGACOES, CONJUNTOS = "Estrutura", "Cargas", "Fechamentos e escadas", "Peças e ajuste", "Ligações", "Conjuntos e listas"
OUTRAS = "Outras ferramentas"
SEM_BOTAO = (cj.ABRIR, cj.VAZAR)                                # AS.9z3: o comando «Abertura» acha o que está embaixo do vão
_SELECIONAR = {"Escolher": ("*selecionar",)}                    # em todas as abas: volta dela não custa trocar de aba

# aba → grupo → ids na ordem da tela; «*» marca o botão grande
ARRANJO: dict[str, dict[str, tuple[str, ...]]] = {
    ESTRUTURA: {
        **_SELECIONAR,
        "Lançar": ("*barra", "tirante", "no", "mover_no", "tabela_nos"),
        "Plano de trabalho": ("*plano_face", "plano2", "plano3"),
        "Cobertura": (f"*{cj.TESOURA}", cj.TERCAS, cj.CORRENTES, cj.MAOS, cj.COBERTURA),
        "Pilares e paredes": (cj.PILAR, cj.VERTICAL, cj.FECHAMENTO),
    },
    CARGAS: {                                                   # MET.35
        **_SELECIONAR,
        "Lançar": ("*carga_no", "*carga_barra", "*carga_plano"),
        "Conferir e mudar": ("*editar_carga", "*tabela_de_cargas"),
    },
    FECHAMENTOS: {
        **_SELECIONAR,
        "Telhas, painéis e pisos": (f"*{cj.COBRIR}", f"*{cj.REVESTIR}", f"*{cj.AREA}", f"*{cj.PISO}"),
        "Calhas e rufos": (f"*{cj.CALHAR}", f"*{cj.RUFAR}"),
        "Vãos": (f"*{cj.ABERTURA}",),
        "Escadas": (f"*{cj.ESCADA}", cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.GUARDA_CORPO, cj.MARINHEIRO, cj.HELICOIDAL),
    },
    PECAS: {
        **_SELECIONAR,
        "Chapas e parafusos": ("*chapa", "chapa_contorno", "parafusos"),
        "Soldas": ("soldar", "separar"),
        "Perfil": ("posicao", "curvar"),
        "Ajuste": ("*aj_estender", "aj_dividir", "aj_unir", "aj_enrijecer", "aj_copiar", "aj_com_ajuste", "aj_espelhar", "aj_girar"),   # MET.34
        "Recortar perfil": (lgm.ENCONTRO, lgm.NA_PONTA, lgm.ABERTURA, "aj_scu", "aj_cortar"),                                                  # MET.42
        "Trabalho em chapas": ("ch_dividir", "ch_juntar", "ch_recortar", "ch_encontro", "ch_dobrar", "ch_chanfrar", "ch_furar", "ch_oblongo", "ch_escarear", "ch_contorno"),                       # AS.7
    },
    LIGACOES: {
        **_SELECIONAR,
        "Ligar": ("*ligar_pecas", "*categorias"),
        "Bases e apoios": (lgm.BASE, lgm.ASSENTO, lgm.SOBRE, lgm.SUPORTE, lgm.SUPORTE_DA_LONGARINA),
        "Vigas, pórticos e emendas": (lgm.TOPO, lgm.VIGA_SOLDADA, lgm.MESAS, lgm.SIMPLES, lgm.DUAS, lgm.CANTONEIRAS, lgm.CANTONEIRA, lgm.JOELHO, lgm.CUMEEIRA, lgm.TALAS, lgm.EMENDA_TOPO, lgm.TRAVEJAMENTO),
        "Nós e reforços": (lgm.NO, lgm.CRUZAMENTO, lgm.EM_VOLTA, lgm.ENRIJECEDORES, lgm.REFORCO, lgm.TAMPA),
        "Copiar": ("copiar_ligacao", "copiar_varias"),
        "Projeto": ("ligacoes_projeto", "importar_ligacoes"),
        "Biblioteca do escritório": ("biblioteca_ligacoes", lgm.MONTADA, "guardar_montada"),
    },
    CONJUNTOS: {
        **_SELECIONAR,
        "Conjunto": ("*selecionar_conjunto", "isolar_conjunto", "ocultar_conjunto", "reexibir_pecas"),
        "Verificar": ("*conferir",),
        "Fabricação": ("*conjuntos", "*listas"),
    },
}


def acao_da_fita(pai, texto: str, desenho: str, dica: str, funcao, grupo=None) -> QAction:
    """A ferramenta com o nome do ícone guardado, que a ribbon usa. Com `grupo`, ela fica marcada enquanto está em uso."""
    acao = QAction(icone(desenho), texto, pai, checkable=grupo is not None, toolTip=dica)
    acao.setData(desenho)
    acao.triggered.connect(lambda _=False: funcao())
    if grupo is not None:
        grupo.addAction(acao)
    return acao


def abas(acoes: dict[str, QAction]) -> tuple[AbaRibbon, ...]:
    """As abas do `ARRANJO` com as ferramentas que existem."""
    def item(entrada: str) -> ItemRibbon:
        acao = acoes[entrada.lstrip("*")]
        return ItemRibbon(entrada.lstrip("*"), acao.text(), acao.data(), GRANDE if entrada.startswith("*") else PEQUENO)
    prontas, postas = [], set()
    for nome, arranjo in ARRANJO.items():
        grupos = []
        for grupo, entradas in arranjo.items():
            if itens := tuple(item(x) for x in entradas if x.lstrip("*") in acoes):
                grupos.append(GrupoRibbon(grupo, itens))
        ids = {i.id for g in grupos for i in g.itens}
        prontas.append((nome, grupos, ids & postas))
        postas |= ids
    if faltam := [x for x in acoes if x not in postas and x not in SEM_BOTAO]:
        prontas[-1][1].append(GrupoRibbon(OUTRAS, tuple(item(x) for x in faltam)))
    return tuple(AbaRibbon(nome, tuple(grupos), copias=frozenset(copias)) for nome, grupos, copias in prontas)


class FitaVistaTrabalho(Ribbon):
    """A ribbon ligada às ações da janela: o botão dispara a ação e acompanha a marca, a visibilidade e o estado dela."""

    def __init__(self, acoes: dict[str, QAction]) -> None:
        self._acoes = acoes
        *primeiras, ultima = abas(acoes)
        super().__init__((Etapa(1, "Vista de trabalho", "", tuple(primeiras)),), ultima, ())
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # o Enter e as setas são do desenho
        self.tabBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabBar().setDrawBase(False)
        self.comandoAcionado.connect(self._acionar)
        self._copias: dict[str, list[QToolButton]] = {}
        for grupo in self._grupos:
            for id_, botao in grupo.botoes.items():
                self._copias.setdefault(id_, []).append(botao)
        for id_, acao in acoes.items():
            if id_ in SEM_BOTAO:
                continue
            for botao in self._copias[id_]:
                botao.setToolTip(acao.toolTip())
                botao.setCheckable(acao.isCheckable())
            acao.changed.connect(lambda i=id_: self._acompanhar(i))
            acao.toggled.connect(lambda sim, i=id_: sim and self.mostrar_ferramenta(i))
            self._acompanhar(id_)

    def _acionar(self, id_: str) -> None:
        self._acoes[id_].trigger()
        self._acompanhar(id_)                              # o clique na ferramenta já marcada desmarca só o botão

    def _acompanhar(self, id_: str) -> None:
        acao, mudou = self._acoes[id_], False
        for botao in self._copias[id_]:
            botao.setChecked(acao.isChecked())
            botao.setEnabled(acao.isEnabled())
            mudou |= botao.isHidden() == acao.isVisible()
            botao.setVisible(acao.isVisible())
        if mudou:
            self.ajustar_grupos()

    def mostrar_ferramenta(self, id_: str) -> None:
        """Traz a aba da ferramenta que entrou em uso por outro caminho (menu, biblioteca, ribbon do programa)."""
        paginas = [self.widget(k) for k in range(self.count())]
        donas = [p for p in paginas if any(p.isAncestorOf(b) for b in self._copias[id_])]
        if donas and self.currentWidget() not in donas:
            self.setCurrentWidget(donas[0])

    def por_campos(self, depois_de: str, nome: str, linhas) -> None:
        """Um grupo de campos logo depois do grupo `depois_de`. `linhas`: por linha, os pares (rótulo, widget)."""
        caixa = QWidget()
        coluna = QVBoxLayout(caixa)
        coluna.setContentsMargins(4, 2, 4, 2)
        coluna.setSpacing(2)
        grade = QGridLayout()
        grade.setHorizontalSpacing(6)
        grade.setVerticalSpacing(2)
        for y, linha in enumerate(linhas):
            for x, (texto, campo) in enumerate(linha):
                grade.addWidget(QLabel(texto), y, 2 * x)
                grade.addWidget(campo, y, 2 * x + 1)
        coluna.addLayout(grade, 1)
        rotulo = QLabel(nome, alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        rotulo.setProperty("class", "rotuloGrupoRibbon")
        coluna.addWidget(rotulo)
        grupo = next(g for g in self._grupos if g.objectName() == f"grupoRibbon_{depois_de}")
        linha = grupo.parentWidget().layout()
        onde = linha.indexOf(grupo) + 1
        separador = QFrame()
        separador.setFrameShape(QFrame.Shape.VLine)
        separador.setObjectName("separadorGrupoRibbon")
        linha.insertWidget(onde, separador)
        linha.insertWidget(onde + 1, caixa)

    def por_no_canto(self, botoes) -> None:
        """Os botões que valem em todas as abas, à direita dos nomes delas."""
        canto = QWidget(objectName="cantoRibbon")
        canto.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        canto.setFixedHeight(self.tabBar().sizeHint().height())
        linha = QHBoxLayout(canto)
        linha.setContentsMargins(0, 0, 6, 0)
        linha.setSpacing(2)
        for botao in botoes:
            botao.setAutoRaise(True)
            linha.addWidget(botao)
        self.setCornerWidget(canto, Qt.Corner.TopRightCorner)
