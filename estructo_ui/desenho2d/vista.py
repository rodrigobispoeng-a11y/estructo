"""Vista 2D comum do editor gráfico (P.1a, ADR-0007).

Separada de `estructo_ui/planta/vista.py` sem mudar o comportamento da planta: a cena Qt fica em metros do modelo e a
vista inverte o y (y para cima, como no TQS e no CAD).

- Roda do mouse: zoom no cursor; o ponto do modelo sob o cursor fica parado (c' = p + (c − p)·e/e').
- Botão do meio: arrastar o desenho. Duplo clique do meio: Enquadrar.
- Escala 1:N da vista: é a do desenho impresso, não o zoom. Só textos e símbolos mudam de tamanho (altura no papel em
  mm × N); a geometria fica como está.
- Grade com o passo pelo zoom e os eixos da origem (x vermelho, y verde); some no modo de plotagem.

Uma aplicação herda `VistaDesenho2D`, cria `self.cena` e `self.canvas` (um `CanvasDesenho2D` ou derivado) e
sobrescreve os ganchos: `_caixa_total` (o que Enquadrar mostra), `redesenhar` (refaz as anotações na escala nova),
`limpar_linhas_temporarias` (o zoom apaga as linhas de construção), `cores` e `fundo_pintado`.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QTransform
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QGraphicsItem, QGraphicsView, QWidget

from estructo import planta as pl
from estructo.modelo.elementos import FONTE_PADRAO
from estructo_ui.desenho2d.anotacoes import AnotacoesNucleo
from estructo_ui.desenho2d.captura import CapturaNucleo
from estructo_ui.desenho2d.estilos import EstilosNucleo
from estructo_ui.desenho2d.grips import GripsNucleo
from estructo_ui.desenho2d.selecao import SelecaoNucleo
from estructo_ui.desenho2d.temporarias import TemporariasNucleo
from estructo_ui.desenho2d import texto_romans
from estructo_ui.desenho2d.texto_romans import armar_pintura_da_tela

ESCALA_MIN, ESCALA_MAX = 0.5, 20000.0      # px por metro
ESCALA_INICIAL = 40.0                       # px por metro até o primeiro Enquadrar
# cores de apoio da tela (claro, escuro): grade, grade a cada cinco passos e eixos da origem
CORES_APOIO = {
    False: {"grade": "#EEF1F0", "grade_forte": "#DDE3E1", "x": "#C0504D", "y": "#4E9A57", "marcador": "#D98E04"},
    True: {"grade": "#1C2229", "grade_forte": "#252D36", "x": "#D06A66", "y": "#68B070", "marcador": "#F0A92B"},
}
FUNDO = {False: "#FFFFFF", True: "#15191E"}


class CanvasDesenho2D(QGraphicsView):
    """O `QGraphicsView` da vista: zoom na roda, arrasto no botão do meio, fundo e grade pela dona."""

    # IU.F138: os textos pintados na tela passam a ser pintados pelo C++ (`texto_romans.TracosDoTexto`); só a planta
    textos_no_cpp = False

    def __init__(self, dona: "VistaDesenho2D") -> None:
        super().__init__(dona)
        self.dona = dona
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._arrasto = None

    def wheelEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        passos = evento.angleDelta().y() / 120.0
        if passos:
            self.dona.zoom_em(evento.position(), 1.2 ** passos)
        evento.accept()

    # botão do meio (a planta sobrescreve os três eventos e chama os mesmos passos)
    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.comecar_arrasto(evento.position())
        evento.accept()

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self._arrasto is not None:
            self.continuar_arrasto(evento.position())
        evento.accept()

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.terminar_arrasto()
        evento.accept()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.dona.enquadrar()
        evento.accept()

    def comecar_arrasto(self, posicao) -> None:
        self._arrasto = posicao
        self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)

    def continuar_arrasto(self, posicao) -> None:
        delta = posicao - self._arrasto
        self._arrasto = posicao
        self.dona.arrastar(delta.x(), delta.y())

    def terminar_arrasto(self) -> None:
        self._arrasto = None
        self.viewport().unsetCursor()

    def drawBackground(self, painter: QPainter, retangulo: QRectF) -> None:  # noqa: N802
        painter.fillRect(retangulo, self.dona.fundo_pintado())
        self.dona.desenhar_grade(painter, retangulo)

    def paintEvent(self, evento) -> None:  # noqa: N802
        # M1c (ADR-0018, protótipo desligado por padrão): com a placa ligada, ela pinta a cena guardada e o Qt só a
        # camada transitória por cima (estructo_ui/desenho2d/placa.py)
        pintor = getattr(self, "_pintor_placa", None)
        if pintor is None:
            # IU.F134: os textos já pintados vão direto à caneta e ao caminho deles (suavizado, motor raster)
            armar_pintura_da_tela(bool(self.renderHints() & QPainter.RenderHint.Antialiasing)
                                  and not isinstance(self.viewport(), QOpenGLWidget))
            texto_romans.armar_textos_ao_cpp(self.textos_no_cpp)
            try:
                super().paintEvent(evento)
            finally:
                armar_pintura_da_tela(False)
                texto_romans.armar_textos_ao_cpp(False)
        else:
            pintor.pintar(evento)


class VistaDesenho2D(SelecaoNucleo, CapturaNucleo, GripsNucleo, TemporariasNucleo, AnotacoesNucleo,
                     EstilosNucleo, QWidget):
    """Zoom, arrasto, Enquadrar, escala 1:N, fator das anotações, grade, seleção (`SelecaoNucleo`), capturas
    (`CapturaNucleo`), grips (`GripsNucleo`), linhas temporárias (`TemporariasNucleo`), anotações
    (`AnotacoesNucleo`) e estilos e penas (`EstilosNucleo`). Sem documento: a aplicação desenha."""
    _escala = ESCALA_INICIAL                   # px por metro
    escala_vista = pl.ESCALA_VISTA_PADRAO      # N de 1:N (hipótese D-32)
    grade_ligada = True
    fundo_escuro = False
    _enquadrar_pendente = True                 # até o primeiro zoom ou arrasto, cada novo tamanho enquadra
    combo_escala = None                        # caixa 1:N do rodapé, quando a aplicação tem
    _resto_do_arrasto = (0.0, 0.0)             # fração de pixel que o último passo do arrasto não rolou
    referencias = None                         # referências de snap da aplicação (sn.Referencias)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._iniciar_temporarias()            # zoom e Enquadrar apagam as linhas temporárias (P.1d2)

    # --- ganchos da aplicação --------------------------------------------------------------------------------------
    @property
    def cores(self) -> dict:
        return dict(CORES_APOIO[self.fundo_escuro])

    def fundo_pintado(self) -> QColor:
        return QColor("#FFFFFF" if self.modo_plotagem else FUNDO[self.fundo_escuro])

    def _caixa_total(self) -> tuple[float, float, float, float]:
        """O que o Enquadrar mostra (m): os itens da cena; vazia, um quadro de 10 m."""
        cena = self.canvas.scene()
        r = cena.itemsBoundingRect() if cena is not None else QRectF()
        if r.isNull() or r.isEmpty():
            return (0.0, 0.0, 10.0, 10.0)
        return (r.left(), r.top(), r.right(), r.bottom())

    def redesenhar(self) -> None:
        """Refaz o desenho (a escala 1:N mudou)."""

    # --- tamanho ----------------------------------------------------------------------------------------------------
    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        if self._enquadrar_pendente:
            self.enquadrar()
            self._enquadrar_pendente = True

    # --- grade ----------------------------------------------------------------------------------------------------
    def _definir_grade(self, ligada: bool) -> None:
        self.grade_ligada = ligada
        self.canvas.viewport().update()

    def passo_da_grade(self) -> float:
        return pl.passo_grade(1.0 / self._escala)

    def cores_da_grade(self) -> dict:
        """As cores que a grade e os eixos da origem leem (chaves grade, grade_forte, x, y)."""
        return self.cores

    def desenhar_grade(self, painter: QPainter, retangulo: QRectF) -> None:
        cores = self.cores_da_grade()
        if self.modo_plotagem:                  # papel: sem grade e sem os eixos da origem
            return
        if self.grade_ligada:
            passo = self.passo_da_grade()
            forte = passo * 5
            x0, x1 = retangulo.left(), retangulo.right()
            y0, y1 = retangulo.top(), retangulo.bottom()
            for cor, p in ((cores["grade"], passo), (cores["grade_forte"], forte)):
                caneta = QPen(QColor(cor), 0)
                painter.setPen(caneta)
                # uma linha a mais de cada lado: a suavização de uma linha logo fora da região pintada entra nela
                # (M1a: a repintura de um pedaço fica igual à do quadro inteiro)
                i0, i1 = math.floor(x0 / p) - 1, math.ceil(x1 / p) + 1
                j0, j1 = math.floor(y0 / p) - 1, math.ceil(y1 / p) + 1
                if (i1 - i0) + (j1 - j0) > 2000:
                    continue
                # IU.F133: todas numa chamada (antes, uma por linha); as mesmas linhas, na mesma ordem
                painter.drawLines([QLineF(i * p, y0, i * p, y1) for i in range(i0, i1 + 1)]
                                  + [QLineF(x0, j * p, x1, j * p) for j in range(j0, j1 + 1)])
        # eixos da origem: x em vermelho, y em verde (como no CAD); o editor de armaduras os desliga (23/11/2026)
        if not getattr(self, "eixos_ligados", True):
            return
        for cor, a, b in ((cores["x"], QPointF(retangulo.left(), 0.0), QPointF(retangulo.right(), 0.0)),
                          (cores["y"], QPointF(0.0, retangulo.top()), QPointF(0.0, retangulo.bottom()))):
            caneta = QPen(QColor(cor), 1.2)
            caneta.setCosmetic(True)
            painter.setPen(caneta)
            painter.drawLine(a, b)

    # --- zoom, arrasto e enquadrar --------------------------------------------------------------------------------
    def escala(self) -> float:
        """Pixels por metro."""
        return self._escala

    def _mover_centro(self, cx: float, cy: float) -> None:
        self.canvas.centerOn(cx, cy)

    def _centro(self) -> tuple[float, float]:
        c = self.canvas.mapToScene(self.canvas.viewport().rect().center())
        return c.x(), c.y()

    def _aplicar_escala(self, escala: float) -> None:
        self._escala = min(max(escala, ESCALA_MIN), ESCALA_MAX)
        self.canvas.setTransform(self.canvas.transform().fromScale(self._escala, -self._escala))

    def zoom_em(self, pos, fator: float) -> None:
        """Zoom com o ponto do modelo sob `pos` (pixels do viewport) parado. As linhas temporárias somem."""
        ao_mexer = getattr(self, "_ao_mexer_na_tela", None)   # IU.F87: a planta adiada se refaz inteira
        if ao_mexer is not None:
            ao_mexer()
        self._enquadrar_pendente = False
        self.limpar_linhas_temporarias()
        nova = min(max(self._escala * fator, ESCALA_MIN), ESCALA_MAX)
        if nova == self._escala:
            return
        px, py = float(pos.x()), float(pos.y())
        antes = self._modelo_no_pixel(px, py)
        cx, cy = self._centro()
        f = self._escala / nova
        # o centro novo mantém `antes` no mesmo pixel: c' = p + (c − p)·(escala antiga / nova)
        self._aplicar_escala(nova)
        self._mover_centro(antes[0] + (cx - antes[0]) * f, antes[1] + (cy - antes[1]) * f)
        self._textos_ao_cpp()
        self.canvas.viewport().update()

    def _textos_ao_cpp(self) -> None:
        """IU.F138: a tela vai ser pintada inteira (zoom, Enquadrar): os textos que as pinturas anteriores da planta
        deixaram prontos passam ao C++ agora (até `texto_romans.LIMITE_POR_QUADRO` por vez). A mudança da cena entra
        na mesma pintura inteira; feita sozinha, pediria outra pintura de cada texto (mesmos pixels, tempo à toa)."""
        if self.canvas.textos_no_cpp and texto_romans.ha_prontos():
            texto_romans.passar_prontos_ao_cpp(self.canvas.scene())

    def _modelo_no_pixel(self, px: float, py: float) -> tuple[float, float]:
        """Ponto do modelo num pixel do viewport, sem arredondar o pixel (o mapToScene do Qt pede inteiros)."""
        centro_px = QPointF(self.canvas.viewport().rect().center())
        cx, cy = self._centro()
        return cx + (px - centro_px.x()) / self._escala, cy - (py - centro_px.y()) / self._escala

    def arrastar(self, dx: float, dy: float) -> None:
        ao_mexer = getattr(self, "_ao_mexer_na_tela", None)   # IU.F87: a planta adiada se refaz inteira
        if ao_mexer is not None:
            ao_mexer()
        self._enquadrar_pendente = False
        # IU.F167: a tela rola o que o mouse andou, em pixels inteiros; a fração fica para o próximo passo. Pelo centro
        # (`_centro` + `centerOn`), o arredondamento do Qt somava até 1 px por passo e o desenho escorregava do mouse
        resto = []
        for barra, d, sobra in zip((self.canvas.horizontalScrollBar(), self.canvas.verticalScrollBar()), (dx, dy),
                                   self._resto_do_arrasto):
            inteiro = round(d + sobra)
            barra.setValue(barra.value() - inteiro)
            resto.append(d + sobra - inteiro)
        self._resto_do_arrasto = tuple(resto)
        if not getattr(self.canvas, "imagem_ligada", False):
            self.canvas.viewport().update()
        # M1a: com a imagem guardada, o Qt rola a tela e pede só as faixas descobertas (a imagem anda junto)

    def estado_da_vista(self) -> tuple[float, tuple[float, float]]:
        """Zoom e centro (para o desenho refeito continuar onde estava)."""
        c = self.canvas.mapToScene(self.canvas.viewport().rect().center())
        return self._escala, (c.x(), c.y())

    def restaurar_vista(self, estado) -> None:
        escala, (cx, cy) = estado
        self._aplicar_escala(escala)
        self._mover_centro(cx, cy)
        self._enquadrar_pendente = False
        self._textos_ao_cpp()
        self.canvas.viewport().update()

    def enquadrar(self, margem: float = 0.08, caixa=None) -> None:
        """Enquadra o desenho todo ou a `caixa` (x0, y0, x1, y1, m do modelo), como o lance do pilar no editor."""
        ao_mexer = getattr(self, "_ao_mexer_na_tela", None)   # IU.F87: a planta adiada se refaz inteira
        if ao_mexer is not None:
            ao_mexer()
        self.limpar_linhas_temporarias()             # zoom (enquadrar também): as linhas de construção somem
        caixa = self._caixa_total() if caixa is None else caixa
        largura = max(caixa[2] - caixa[0], 1.0)
        altura = max(caixa[3] - caixa[1], 1.0)
        vp = self.canvas.viewport().rect()
        self._aplicar_escala(min(vp.width() / largura, vp.height() / altura) * (1 - 2 * margem))
        self._mover_centro((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2)
        self._textos_ao_cpp()
        self.canvas.viewport().update()
        if self.isVisible() or caixa is not None:
            self._enquadrar_pendente = False

    # --- escala 1:N -----------------------------------------------------------------------------------------------
    def denominador(self) -> float:
        """N da escala da vista 1:N."""
        return self.escala_vista

    def definir_escala(self, denominador: float) -> None:
        """Escala da vista 1:N: refaz as anotações no tamanho do papel × N; o zoom e a geometria não mudam."""
        if not denominador > 0:
            return
        self.escala_vista = float(denominador)
        self._mostrar_escala()
        self.redesenhar()

    def fator_anotacao(self) -> float:
        """Metros do modelo por unidade local das anotações. As anotações são montadas em "pixels de texto" da fonte
        base; a altura das maiúsculas dessa fonte (como a altura de texto do CAD) vale ALTURA_TEXTO_MM no papel, então
        no modelo vale ALTURA_TEXTO_MM·N/1000 m. Títulos e níveis usam fontes proporcionais (ALTURAS_TEXTO_MM)."""
        return pl.altura_no_modelo(pl.ALTURA_TEXTO_MM, self.escala_vista) / QFontMetricsF(self._fonte_base()).capHeight()

    def _fonte_base(self) -> QFont:
        fonte = QFont(FONTE_PADRAO)                    # Romans desde 16/11/2026 (antes GOST, pedido de 11/11 21h22)
        fonte.setPointSizeF(7.5)
        return fonte

    def _anotacao(self, item: QGraphicsItem, altura_mm: float | None = None, fonte: QFont | None = None) -> float:
        """Anotação em tamanho de papel: unidades locais × fator, com o y de volta para baixo (texto legível). Com
        `altura_mm` e `fonte`, o fator faz as maiúsculas dessa fonte medirem exatamente essa altura no papel (o tamanho
        em pontos das fontes arredonda as métricas). Devolve o fator."""
        if altura_mm is None:
            k = self.fator_anotacao()
        else:
            k = pl.altura_no_modelo(altura_mm, self.escala_vista) / QFontMetricsF(fonte).capHeight()
        item.setTransform(item.transform() * QTransform.fromScale(k, -k))
        return k

    def _escala_digitada(self) -> None:
        n = pl.ler_escala(self.combo_escala.currentText())
        if n is None:
            self._mostrar_escala()               # texto inválido: volta a mostrar a escala atual
        else:
            self.definir_escala(n)

    def _mostrar_escala(self) -> None:
        if self.combo_escala is None:
            return
        self.combo_escala.blockSignals(True)
        self.combo_escala.setCurrentIndex(-1)
        self.combo_escala.setEditText(pl.texto_da_escala(self.denominador()))
        self.combo_escala.blockSignals(False)
