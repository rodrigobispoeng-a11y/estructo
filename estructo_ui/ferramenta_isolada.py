"""P.12d0: componentes comuns das ferramentas isoladas de dimensionamento (bloco, pilar, sapata).

Proposta de interface de 14/11/2026 (design/propostas-ferramentas-isoladas/): uma lateral de entrada redimensionável
com seções recolhíveis, uma barra compacta de contexto acima das vistas, camadas num menu recolhível (sem uma segunda
lateral fixa) e uma faixa com o estado real do resultado. Só apresentação: nada aqui calcula nem muda o modelo.

- `SecaoRecolhivel`: título clicável com seta e conteúdo que abre e fecha; o valor dos campos ocultos não muda.
- `FaixaEstado`: "Sem resultado", "Atualizado", "Desatualizado", "Calculando" e "Falha", sempre com ícone e texto
  (estado nunca só por cor, Conceito A).
- `FaixaAviso`: aviso permanente em âmbar (ex.: resultado ainda não comparado com o TQS).
- `BarraContexto`: pares rótulo + controle numa linha, com separadores.
- `BotaoCamadas`: botão com um menu de caixas de marcar que fica aberto enquanto se marca.
- `CabecalhoFerramenta`: título, subtítulo (caráter isolado, convenções) e as ações à direita.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
    QWidgetAction)

from estructo_ui.tema import CORES

SEM_RESULTADO = "sem_resultado"
ATUALIZADO = "atualizado"
DESATUALIZADO = "desatualizado"
CALCULANDO = "calculando"
FALHA = "falha"

# estado → (símbolo, título, propriedade "aviso" do QFrame na folha de estilo)
ESTADOS = {
    SEM_RESULTADO: ("○", "Sem resultado", "info"),
    ATUALIZADO: ("✓", "Atualizado", "ok"),
    DESATUALIZADO: ("⚠", "Desatualizado", "ambar"),
    CALCULANDO: ("…", "Calculando", "info"),
    FALHA: ("✕", "Falha", "erro"),
}


class SecaoRecolhivel(QWidget):
    """Seção com título clicável (seta ▾/▸) e conteúdo recolhível. `layout_conteudo` recebe os campos."""

    alternada = Signal(bool)

    def __init__(self, titulo: str, aberta: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("secaoRecolhivel")
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.botao = QToolButton()
        self.botao.setObjectName("tituloSecao")
        self.botao.setText(titulo)
        self.botao.setCheckable(True)
        self.botao.setChecked(aberta)
        self.botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.botao.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.botao.toggled.connect(self._alternar)
        self.conteudo = QFrame()
        self.conteudo.setObjectName("conteudoSecao")
        self.layout_conteudo = QVBoxLayout(self.conteudo)
        self.layout_conteudo.setContentsMargins(10, 6, 8, 8)
        col.addWidget(self.botao)
        col.addWidget(self.conteudo)
        self._alternar(aberta)

    @property
    def titulo(self) -> str:
        return self.botao.text()

    def aberta(self) -> bool:
        return self.botao.isChecked()

    def definir_aberta(self, aberta: bool) -> None:
        self.botao.setChecked(aberta)

    def _alternar(self, aberta: bool) -> None:
        self.botao.setArrowType(Qt.ArrowType.DownArrow if aberta else Qt.ArrowType.RightArrow)
        self.conteudo.setVisible(aberta)
        self.alternada.emit(aberta)


class FaixaEstado(QFrame):
    """Faixa com o estado real do resultado (ícone + título + explicação)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaEstado")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 4, 8, 4)
        self.simbolo = QLabel()
        self.simbolo.setObjectName("simboloEstado")
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloEstado")
        self.texto = QLabel()
        self.texto.setWordWrap(True)
        self.texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        linha.addWidget(self.simbolo)
        linha.addWidget(self.titulo)
        linha.addWidget(self.texto, 1)
        self.estado = ""
        self.definir(SEM_RESULTADO)

    def definir(self, estado: str, texto: str = "") -> None:
        simbolo, titulo, aviso = ESTADOS[estado]
        self.estado = estado
        self.simbolo.setText(simbolo)
        self.titulo.setText(f"<b>{titulo}</b>")
        self.texto.setText(texto)
        self.setProperty("aviso", aviso)
        cor = {"ok": CORES.verde_ok, "ambar": CORES.ambar, "erro": CORES.vermelho}.get(aviso, CORES.petroleo)
        self.simbolo.setStyleSheet(f"color:{cor}; font-weight:700;")
        self.style().unpolish(self)
        self.style().polish(self)


class FaixaAviso(QFrame):
    """Aviso permanente em âmbar (ícone + texto)."""

    def __init__(self, texto: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaAviso")
        self.setProperty("aviso", "ambar")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 4, 8, 4)
        simbolo = QLabel("⚠")
        simbolo.setStyleSheet(f"color:{CORES.ambar}; font-weight:700;")
        self.texto = QLabel(texto)
        self.texto.setWordWrap(True)
        linha.addWidget(simbolo)
        linha.addWidget(self.texto, 1)


class BarraContexto(QFrame):
    """Linha compacta acima das vistas: pares rótulo + controle, separados por um traço vertical."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraContexto")
        self.linha = QHBoxLayout(self)
        self.linha.setContentsMargins(8, 4, 8, 4)
        self.linha.setSpacing(6)
        self._itens = 0

    def adicionar(self, rotulo: str, controle: QWidget, esticar: int = 0) -> None:
        if self._itens:
            sep = QFrame()
            sep.setFrameShape(QFrame.Shape.VLine)
            sep.setObjectName("separadorContexto")
            self.linha.addWidget(sep)
        if rotulo:
            r = QLabel(rotulo)
            r.setBuddy(controle)
            self.linha.addWidget(r)
        self.linha.addWidget(controle, esticar)
        self._itens += 1

    def fim(self) -> None:
        self.linha.addStretch(1)


class BotaoCamadas(QToolButton):
    """Botão "Camadas ▾" com um menu de caixas de marcar (fica aberto enquanto se marca; recolhível por natureza)."""

    def __init__(self, texto: str = "Camadas", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("botaoCamadas")
        self.setText(texto)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_camadas = QMenu(self)
        self.setMenu(self.menu_camadas)
        self.caixas: dict[str, QCheckBox] = {}

    def adicionar(self, chave: str, rotulo: str, marcada: bool = True) -> QCheckBox:
        caixa = QCheckBox(rotulo)
        caixa.setChecked(marcada)
        acao = QWidgetAction(self.menu_camadas)
        envoltorio = QWidget()
        lay = QHBoxLayout(envoltorio)
        lay.setContentsMargins(10, 3, 10, 3)
        lay.addWidget(caixa)
        acao.setDefaultWidget(envoltorio)
        self.menu_camadas.addAction(acao)
        self.caixas[chave] = caixa
        return caixa

    def adicionar_widget(self, w: QWidget) -> None:
        acao = QWidgetAction(self.menu_camadas)
        envoltorio = QWidget()
        lay = QHBoxLayout(envoltorio)
        lay.setContentsMargins(10, 3, 10, 3)
        lay.addWidget(w)
        acao.setDefaultWidget(envoltorio)
        self.menu_camadas.addAction(acao)

    def separador(self) -> None:
        self.menu_camadas.addSeparator()


class CabecalhoFerramenta(QFrame):
    """Faixa do topo da ferramenta: título e subtítulo à esquerda, ações à direita (a principal por último)."""

    def __init__(self, titulo: str, subtitulo: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("topoFerramenta")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(12, 6, 12, 6)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.titulo = QLabel(titulo)
        self.titulo.setObjectName("tituloFerramenta")
        self.subtitulo = QLabel(subtitulo)
        self.subtitulo.setObjectName("subtituloFerramenta")
        self.subtitulo.setWordWrap(True)
        self.subtitulo.setVisible(bool(subtitulo))
        col.addWidget(self.titulo)
        col.addWidget(self.subtitulo)
        linha.addLayout(col, 1)
        self.acoes = QHBoxLayout()
        self.acoes.setSpacing(6)
        linha.addLayout(self.acoes)

    def adicionar_acao(self, botao: QWidget) -> QWidget:
        self.acoes.addWidget(botao)
        return botao


def botao_principal(texto: str) -> QPushButton:
    b = QPushButton(texto)
    b.setProperty("papel", "principal")
    return b
