"""Ribbon do Conceito A: abas, grupos, comandos grandes e pequenos (até 3 por coluna).

O Qt não tem ribbon nativo (ADR-0002); este widget é montado a partir de uma descrição
declarativa (`ABAS`). Na B.4 os comandos passam a vir do registro central de comandos.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from estructo.criterios import TIPOS_ELEMENTO_CRITERIO
from estructo_ui.tema.qt import icone

GRANDE, PEQUENO = "grande", "pequeno"


@dataclass(frozen=True)
class ItemRibbon:
    id: str
    rotulo: str
    icone: str
    tamanho: str = PEQUENO


@dataclass(frozen=True)
class GrupoRibbon:
    nome: str
    itens: tuple[ItemRibbon, ...]


@dataclass(frozen=True)
class AbaRibbon:
    nome: str
    grupos: tuple[GrupoRibbon, ...] = field(default_factory=tuple)


def _g(id_, rotulo, ic):
    return ItemRibbon(id_, rotulo, ic, GRANDE)


def _p(id_, rotulo, ic):
    return ItemRibbon(id_, rotulo, ic, PEQUENO)


# Aba Critérios (C.10.2): um comando por tipo de elemento abre a janela de critérios já na seção do
# tipo. A aba Critérios de Dados do edifício usa os mesmos ids. Os tipos vêm do domínio
# (estructo.criterios.TIPOS_ELEMENTO_CRITERIO).
COMANDO_CRITERIOS = "criterios.abrir"
COMANDO_CRITERIOS_POR_TIPO: dict[str, str] = {
    "Gerais": "criterios.gerais", "Estabilidade global": "criterios.estabilidade_global",
    "Vigas": "criterios.vigas", "Pilares": "criterios.pilares", "Lajes": "criterios.lajes",
    "Fundações": "criterios.fundacoes", "Reservatórios": "criterios.reservatorios",
    "Muros de arrimo": "criterios.muros_de_arrimo",
}
ICONE_TIPO_CRITERIO: dict[str, str] = {
    "Gerais": "criterios", "Estabilidade global": "edificio", "Vigas": "viga", "Pilares": "pilar",
    "Lajes": "laje", "Fundações": "fundacoes", "Reservatórios": "abertura", "Muros de arrimo": "camadas",
}
assert tuple(COMANDO_CRITERIOS_POR_TIPO) == TIPOS_ELEMENTO_CRITERIO == tuple(ICONE_TIPO_CRITERIO)

# C.11: atalho de uma aba de elemento para os critérios do seu tipo. Id próprio (o registro não aceita
# id repetido e cada botão do ribbon tem um id); a ação é a mesma de COMANDO_CRITERIOS_POR_TIPO[tipo].
ATALHO_CRITERIOS_DA_ABA: dict[str, str] = {
    "reservatorios.criterios": "Reservatórios",
    "muros.criterios": "Muros de arrimo",
}
assert set(ATALHO_CRITERIOS_DA_ABA.values()) <= set(TIPOS_ELEMENTO_CRITERIO)

COMANDO_CAMADAS_CAD = "detalhamento.camadas_cad"

# C.14.1: entra no ambiente Modelador (área de desenho maximizada, ribbon própria de inserção)
COMANDO_ABRIR_MODELADOR = "modelagem.abrir_modelador"

# Ordem das abas: PLANEJAMENTO 3 e design/conceitos/README.md (Critérios logo depois de Projeto,
# decisão do Eng. Rodrigo em 05/11/2026; Reservatórios e Muros de arrimo depois de Fundações, C.11)
ABAS: tuple[AbaRibbon, ...] = (
    AbaRibbon("Projeto", (
        GrupoRibbon("Arquivo", (_g("projeto.novo", "Novo", "novo"), _g("projeto.abrir", "Abrir", "abrir"),
                                _g("projeto.salvar", "Salvar", "salvar"))),
        GrupoRibbon("Dados", (_g("projeto.edificio", "Edifício", "edificio"),
                              _p("projeto.novo_edificio", "Novo edifício", "novo"),
                              _p("projeto.pavimentos", "Pavimentos", "pavimentos"),
                              _p("projeto.materiais", "Materiais", "materiais"),
                              _p("projeto.secoes", "Seções", "viga"))),
        GrupoRibbon("Critérios", (_g("projeto.criterios", "Critérios", "criterios"),
                                  _p("projeto.durabilidade", "Durabilidade", "info"),
                                  _p("projeto.incendio", "Incêndio", "aviso"))),
        GrupoRibbon("Biblioteca", (_p("projeto.biblioteca_aplicar", "Aplicar biblioteca", "abrir"),
                                   _p("projeto.biblioteca_salvar", "Salvar como biblioteca", "salvar"))),
        GrupoRibbon("Programa", (_g("programa.configuracoes", "Configurações", "menu"),
                                 _p("janela.paineis", "Painéis", "camadas"),
                                 _p("janela.restaurar_layout", "Restaurar layout padrão", "enquadrar"))),
    )),
    AbaRibbon("Critérios", (
        GrupoRibbon("Critérios", (_g(COMANDO_CRITERIOS, "Critérios do projeto", "criterios"),)),
        GrupoRibbon("Por tipo de elemento", tuple(_p(COMANDO_CRITERIOS_POR_TIPO[t], t, ICONE_TIPO_CRITERIO[t])
                                                  for t in TIPOS_ELEMENTO_CRITERIO)),
    )),
    AbaRibbon("Modelagem", (
        GrupoRibbon("Ambiente", (_g(COMANDO_ABRIR_MODELADOR, "Abrir Modelador", "planta"),)),
        GrupoRibbon("Elementos", (_g("modelagem.pilar", "Pilar", "pilar"), _g("modelagem.viga", "Viga", "viga"),
                                  _g("modelagem.laje", "Laje", "laje"), _g("modelagem.abertura", "Abertura", "abertura"))),
        GrupoRibbon("Eixos", (_g("modelagem.eixos", "Eixos", "eixos"), _p("modelagem.inserir_eixo", "Inserir eixo", "eixos"),
                              _p("modelagem.editar_eixos", "Editar eixos", "eixos"),
                              _p("modelagem.numeracao", "Numeração", "menu"))),
        GrupoRibbon("Cargas", (_g("modelagem.cargas", "Cargas", "cargas"), _p("modelagem.carga_pontual", "Carga pontual", "cargas"),
                               _p("modelagem.carga_distribuida", "Carga distribuída", "cargas"),
                               _p("modelagem.combinacoes", "Combinações", "criterios"))),
        GrupoRibbon("Capturas", (_g("modelagem.capturas", "Capturas", "capturas"),)),
        GrupoRibbon("Verificar", (_g("modelagem.verificar", "Verificar", "verificar"),
                                  _p("modelagem.consistencia", "Consistência do modelo", "verificar"),
                                  _p("modelagem.conectividade", "Conectividade", "eixos"))),
    )),
    AbaRibbon("Vigas", (GrupoRibbon("Vigas", (_g("vigas.lancar", "Lançar viga", "viga"),
                                              _p("vigas.editar", "Editar", "viga"), _p("vigas.apoios", "Apoios", "pilar"))),)),
    AbaRibbon("Pilares", (GrupoRibbon("Pilares", (_g("pilares.lancar", "Lançar pilar", "pilar"),
                                                  _p("pilares.editar", "Editar", "pilar"),
                                                  _p("pilares.nascer_morrer", "Nasce / morre", "pavimentos"))),)),
    AbaRibbon("Lajes", (GrupoRibbon("Lajes", (_g("lajes.lancar", "Lançar laje", "laje"),
                                              _p("lajes.editar", "Editar", "laje"), _p("lajes.aberturas", "Aberturas", "abertura"))),)),
    AbaRibbon("Fundações", (GrupoRibbon("Fundações", (_g("fundacoes.lancar", "Fundações", "fundacoes"),)),)),
    # C.11: lançamento ainda sem ação (o registro informa "em construção"); nenhum cálculo de
    # reservatório ou muro existe. O atalho de critérios abre a seção do tipo na janela de critérios.
    AbaRibbon("Reservatórios", (
        GrupoRibbon("Reservatórios", (_g("reservatorios.lancar", "Lançar reservatório", ICONE_TIPO_CRITERIO["Reservatórios"]),
                                      _p("reservatorios.editar", "Editar", ICONE_TIPO_CRITERIO["Reservatórios"]))),
        GrupoRibbon("Critérios", (_g("reservatorios.criterios", "Critérios de reservatórios", "criterios"),)),
    )),
    AbaRibbon("Muros de arrimo", (
        GrupoRibbon("Muros de arrimo", (_g("muros.lancar", "Lançar muro", ICONE_TIPO_CRITERIO["Muros de arrimo"]),
                                        _p("muros.editar", "Editar", ICONE_TIPO_CRITERIO["Muros de arrimo"]))),
        GrupoRibbon("Critérios", (_g("muros.criterios", "Critérios de muros de arrimo", "criterios"),)),
    )),
    AbaRibbon("Protensão", (GrupoRibbon("Protensão", (_g("protensao.cabos", "Cabos", "viga"),)),)),
    AbaRibbon("Análise", (GrupoRibbon("Análise", (_g("analise.processar", "Processar", "resultados"),
                                                  _p("analise.modelo_analitico", "Modelo analítico", "eixos"),
                                                  _p("analise.acoes", "Ações", "cargas"))),)),
    # D.2.2: tabelas de conversão de camadas para a exportação CAD (uma por tipo de desenho, 13.5)
    AbaRibbon("Detalhamento", (GrupoRibbon("Detalhamento", (_g("detalhamento.armaduras", "Armaduras", "viga"),
                                                            _g("detalhamento.pranchas", "Pranchas", "pranchas"))),
                               GrupoRibbon("Exportação CAD", (_g(COMANDO_CAMADAS_CAD, "Camadas CAD (exportação)",
                                                                 "camadas"),)))),
    AbaRibbon("BIM", (GrupoRibbon("BIM", (_g("bim.exportar_ifc", "Exportar IFC", "vista3d"),)),)),
)


def separador_vertical() -> QFrame:
    """Linha vertical entre grupos; a cor vem do tema (QSS `QFrame.separadorRibbon`, token `borda`)."""
    separador = QFrame()
    separador.setFrameShape(QFrame.Shape.VLine)
    separador.setProperty("class", "separadorRibbon")
    return separador


class _Grupo(QWidget):
    def __init__(self, grupo: GrupoRibbon, ao_acionar, icone_grande: int = 32, largura_minima: int = 56) -> None:
        super().__init__()
        self.setObjectName(f"grupoRibbon_{grupo.nome}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(4, 2, 4, 2)
        coluna.setSpacing(2)
        linha = QHBoxLayout()
        linha.setSpacing(2)
        pequenos: QGridLayout | None = None
        n_pequenos = 0
        self.botoes: dict[str, QToolButton] = {}
        for item in grupo.itens:
            botao = QToolButton()
            botao.setObjectName(item.id)
            botao.setText(item.rotulo)
            botao.setIcon(icone(item.icone))
            botao.setToolTip(item.rotulo)
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda _=False, i=item.id: ao_acionar(i))
            if item.tamanho == GRANDE:
                botao.setIconSize(QSize(icone_grande, icone_grande))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                botao.setMinimumWidth(largura_minima)
                linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignTop)
                pequenos = None
            else:
                botao.setIconSize(QSize(16, 16))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                if pequenos is None or n_pequenos == 3:
                    container = QWidget()
                    pequenos = QGridLayout(container)
                    pequenos.setContentsMargins(0, 0, 0, 0)
                    pequenos.setSpacing(0)
                    linha.addWidget(container, 0, Qt.AlignmentFlag.AlignTop)
                    n_pequenos = 0
                pequenos.addWidget(botao, n_pequenos, 0, Qt.AlignmentFlag.AlignLeft)
                n_pequenos += 1
            self.botoes[item.id] = botao
        coluna.addLayout(linha, 1)
        rotulo = QLabel(grupo.nome)
        rotulo.setProperty("class", "rotuloGrupoRibbon")
        rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coluna.addWidget(rotulo)


class Ribbon(QTabWidget):
    comandoAcionado = Signal(str)

    def __init__(self, abas: tuple[AbaRibbon, ...] = ABAS) -> None:
        super().__init__()
        self.setObjectName("ribbon")
        self.setDocumentMode(True)
        self.botoes: dict[str, QToolButton] = {}
        for aba in abas:
            pagina = QWidget()
            pagina.setObjectName("paginaRibbon")
            pagina.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            linha = QHBoxLayout(pagina)
            linha.setContentsMargins(4, 4, 4, 2)
            linha.setSpacing(4)
            for i, grupo in enumerate(aba.grupos):
                if i:
                    linha.addWidget(separador_vertical())
                widget = _Grupo(grupo, self.comandoAcionado.emit)
                self.botoes.update(widget.botoes)
                linha.addWidget(widget)
            linha.addStretch(1)
            self.addTab(pagina, aba.nome)
        self.setFixedHeight(122)

    def nomes_das_abas(self) -> list[str]:
        return [self.tabText(i) for i in range(self.count())]
