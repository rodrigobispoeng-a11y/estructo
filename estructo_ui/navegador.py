"""Navegador de edifícios e vista principal (pedido do Eng. Rodrigo em 07/11/2026, ADR-0003 rev. 1).

- Lateral esquerda: árvore de edifícios (Projeto › Edifício › Pavimento › Formas, Pilares, Vigas,
  Lajes) e, numa coluna ao lado, os itens da pasta selecionada em lista vertical (miniatura e
  nome em cada linha), como o Gerenciador do TQS.
- Centro: uma vista principal única, que mostra o item selecionado (3D da estrutura, do
  pavimento, planta de formas ou o grupo de elementos). Clicar nela abre o modelador (estrutura,
  pavimento e formas) ou o editor gráfico do elemento.

Nada aqui desenha modelo nem resultado: o desenho 3D entra depois do ADR do renderer (G02); as
miniaturas são esquemas fixos por tipo de item, não o modelo do usuário.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QLabel, QListView, QListWidget, QListWidgetItem, QToolBar, QVBoxLayout, QWidget

from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

# Grupos de elementos de cada pavimento, na ordem da árvore: (chave, rótulo, ícone)
GRUPOS_DO_PAVIMENTO = (
    ("formas", "Formas", "planta"),
    ("pilares", "Pilares", "pilar"),
    ("vigas", "Vigas", "viga"),
    ("lajes", "Lajes", "laje"),
)
ROTULO_GRUPO = {chave: rotulo for chave, rotulo, _ in GRUPOS_DO_PAVIMENTO}
TAMANHO_MINIATURA = 52


@dataclass(frozen=True)
class Alvo:
    """O que a vista principal mostra e o que o clique nela abre."""
    titulo: str          # ex.: "Estrutura 3D", "Planta de formas"
    local: str           # ex.: "Torre › Tipo (×8)"
    editor: str          # "modelador" ou "editor"
    etapa: int           # etapa em que o editor trabalha (ACESSO-FERRAMENTAS 3.3)
    miniatura: str       # tipo de miniatura

    @property
    def nome_do_editor(self) -> str:
        if self.editor == "modelador":
            return "Modelador estrutural"
        return f"Editor gráfico de {self.titulo.lower()}"


def alvo_do_item(dado, rotulos: dict[str, str]) -> Alvo | None:
    """Alvo da vista principal para um nó da árvore; None se o nó não é parte da estrutura.

    `dado` é o `data()` do nó; `rotulos` dá os nomes de edifícios e pavimentos por id."""
    if not isinstance(dado, tuple) or not dado:
        return None
    if dado[0] == "edificios":
        return Alvo("Estrutura 3D", rotulos.get("", "Todos os edifícios"), "modelador", 2, "edificio")
    if dado[0] == "edificio":
        return Alvo("Estrutura 3D", rotulos.get(dado[1], "(sem nome)"), "modelador", 2, "edificio")
    local = f"{rotulos.get(dado[1], '(sem nome)')} › {rotulos.get(dado[2], '(sem nome)')}" if len(dado) > 2 else ""
    if dado[0] == "pavimento":
        return Alvo("Pavimento 3D", local, "modelador", 2, "pavimento")
    if dado[0] == "grupo":
        chave = dado[3]
        if chave == "formas":
            return Alvo("Planta de formas", local, "modelador", 2, "formas")
        return Alvo(ROTULO_GRUPO[chave], local, "editor", 6, chave)
    return None


# --- miniaturas ----------------------------------------------------------------------------
def miniatura(tipo: str, tamanho: int = TAMANHO_MINIATURA) -> QPixmap:
    """Esquema fixo do tipo de item (não é o modelo): traço fino, cores do tema."""
    imagem = QPixmap(tamanho * 2, tamanho * 2)   # 2× para telas de alta densidade
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(CORES.fundo_vista))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    t = float(tamanho)
    p.setPen(QPen(QColor(CORES.borda), 1))
    p.drawRect(QRectF(0.5, 0.5, t - 1, t - 1))
    traco = QPen(QColor(CORES.texto_secundario), 1.2)
    destaque = QPen(QColor(CORES.petroleo), 1.6)
    p.setPen(traco)
    m = t * 0.18
    if tipo in ("edificio", "pavimento"):
        andares = 4 if tipo == "edificio" else 1
        altura = (t - 2 * m) / (andares + 0.6)
        dx, dy = t * 0.16, t * 0.10       # isométrico simples
        base = t - m
        for k in range(andares + 1):
            y = base - k * altura
            p.setPen(destaque if (tipo == "pavimento" or k == andares) else traco)
            p.drawPolygon(QPolygonF([QPointF(m, y), QPointF(t - m - dx, y), QPointF(t - m, y - dy),
                                     QPointF(m + dx, y - dy)]))
        p.setPen(traco)
        topo = base - andares * altura
        for x, desloc in ((m, 0.0), (t - m - dx, 0.0), (t - m, dy), (m + dx, dy)):
            p.drawLine(QPointF(x, base - desloc), QPointF(x, topo - desloc))
    elif tipo == "formas":
        # planta: contorno, quatro pilares e vigas entre eles
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        p.setPen(destaque)
        for x in (m, t - m):
            for y in (m, t - m):
                p.drawRect(QRectF(x - 3, y - 3, 6, 6))
        p.setPen(traco)
        p.drawLine(QPointF(t / 2, m), QPointF(t / 2, t - m))
    elif tipo == "pilares":
        p.setPen(destaque)
        for k in range(3):
            x = m + k * (t - 2 * m) / 2
            p.drawRect(QRectF(x - 4, m, 8, t - 2 * m))
    elif tipo == "vigas":
        p.setPen(destaque)
        p.drawRect(QRectF(m, t * 0.40, t - 2 * m, t * 0.18))
        p.setPen(traco)
        for x in (m, t - m):
            p.drawRect(QRectF(x - 4, t * 0.58, 8, t * 0.24))
    elif tipo == "lajes":
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        p.setPen(QPen(QColor(CORES.petroleo), 0.8))
        passo = t / 9
        for k in range(1, 12):
            d = k * passo
            p.drawLine(QPointF(max(m, m + d - (t - 2 * m)), min(t - m, m + d)),
                       QPointF(min(t - m, m + d), max(m, m + d - (t - 2 * m))))
    else:
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
    p.end()
    return imagem


class PainelMiniaturas(QListWidget):
    """Itens da subpasta selecionada na árvore: uma linha por item, miniatura à esquerda e nome
    ao lado, de cima para baixo (como a coluna de desenhos do Gerenciador do TQS)."""
    itemEscolhido = Signal(object)    # dado do nó escolhido
    itemAberto = Signal(object)       # duplo clique: abrir o editor

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("miniaturas")
        self.setViewMode(QListView.ViewMode.ListMode)
        self.setFlow(QListView.Flow.TopToBottom)
        self.setIconSize(QSize(TAMANHO_MINIATURA, TAMANHO_MINIATURA))
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSpacing(0)
        self.setMinimumWidth(170)
        self.itemClicked.connect(lambda item: self.itemEscolhido.emit(item.data(Qt.ItemDataRole.UserRole)))
        self.itemDoubleClicked.connect(lambda item: self.itemAberto.emit(item.data(Qt.ItemDataRole.UserRole)))

    def mostrar(self, itens: list[tuple[str, str, object]], atual=None) -> None:
        """`itens` = (rótulo, tipo de miniatura, dado do nó)."""
        self.blockSignals(True)
        self.clear()
        for rotulo, tipo, dado in itens:
            item = QListWidgetItem(QIcon(miniatura(tipo)), rotulo)
            item.setData(Qt.ItemDataRole.UserRole, dado)
            item.setToolTip(rotulo)
            item.setSizeHint(QSize(0, TAMANHO_MINIATURA + 10))
            self.addItem(item)
            if dado == atual:
                self.setCurrentItem(item)
        self.blockSignals(False)

    def rotulos(self) -> list[str]:
        return [self.item(i).text() for i in range(self.count())]


class VistaPrincipal(QWidget):
    """Vista única do centro: mostra o alvo selecionado; clicar abre o editor dele."""
    abrirEditor = Signal(object)    # Alvo

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("vistaPrincipal")
        self.alvo: Alvo | None = None
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(18, 18))
        for nome in ("selecionar", "vista3d", "mao", "zoom_mais", "zoom_menos", "enquadrar", "camadas"):
            acao = barra.addAction(icone(nome), nome)
            acao.setEnabled(nome == "selecionar")
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloVista")
        barra.addSeparator()
        barra.addWidget(self.titulo)
        coluna.addWidget(barra)
        self.corpo = QWidget()
        self.corpo.setObjectName("corpoVista")
        self.corpo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.corpo.setStyleSheet(f"QWidget#corpoVista {{ background:{CORES.fundo_vista}; }}")
        caixa = QVBoxLayout(self.corpo)
        caixa.addStretch(1)
        self.figura = QLabel()
        self.figura.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caixa.addWidget(self.figura, 0, Qt.AlignmentFlag.AlignCenter)
        self.dica = QLabel()
        self.dica.setObjectName("dicaVista")
        self.dica.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caixa.addWidget(self.dica, 0, Qt.AlignmentFlag.AlignCenter)
        self.aviso = faixa_aviso("Vista 3D em construção • o desenho entra depois do ADR do renderer (G02)")
        self.aviso.setObjectName("avisoConstrucao_3d")
        caixa.addWidget(self.aviso, 0, Qt.AlignmentFlag.AlignCenter)
        caixa.addStretch(1)
        coluna.addWidget(self.corpo, 1)
        self.corpo.mouseReleaseEvent = self._ao_clicar   # clique em qualquer ponto da vista
        self.mostrar(None)

    def mostrar(self, alvo: Alvo | None) -> None:
        self.alvo = alvo
        if alvo is None:
            self.titulo.setText("  Estrutura 3D")
            self.figura.setPixmap(miniatura("edificio", 140))
            self.dica.setText("Abra um projeto e escolha um edifício na árvore")
            return
        self.titulo.setText(f"  {alvo.titulo} • {alvo.local}" if alvo.local else f"  {alvo.titulo}")
        self.figura.setPixmap(miniatura(alvo.miniatura, 140))
        self.dica.setText(f"Clique na vista para abrir o {alvo.nome_do_editor[0].lower()}{alvo.nome_do_editor[1:]}")

    def _ao_clicar(self, evento) -> None:
        if evento.button() == Qt.MouseButton.LeftButton and self.alvo is not None:
            self.abrirEditor.emit(self.alvo)


__all__ = ["Alvo", "GRUPOS_DO_PAVIMENTO", "PainelMiniaturas", "VistaPrincipal", "alvo_do_item", "miniatura"]
