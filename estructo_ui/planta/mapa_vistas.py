"""MET.22g: a planta da estrutura com a caixa de escopo e a câmera da vista, na janela «Vistas da prancha». A caixa se arrasta pelo meio, as
bordas mudam a largura e a profundidade e a câmera muda o lado de onde se olha."""
from __future__ import annotations

import math
from dataclasses import replace
from itertools import pairwise

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.modelo import vistas_desenho as vd
from estructo.modelo.barras_metalicas import linha
from estructo.modelo.vistas_trabalho import escalar
from estructo_ui.tema import CORES

PEGA = 9                                # pixels em volta da borda ou da câmera
MINIMO = 0.10                           # m: menor lado da caixa
PASSO = 0.05                            # m: o arrasto anda de 5 em 5 cm
MEIO, CAMERA, ESQUERDA, DIREITA, FRENTE, FUNDO = "meio", "camera", "esquerda", "direita", "frente", "fundo"


class MapaDaVista(QWidget):
    vistaMudou = Signal(object)          # a VistaDesenho nova, ao soltar o mouse
    regiaoMarcada = Signal(tuple, tuple)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("mapaDaVista")
        self.setMinimumSize(300, 220)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.linhas: list = []            # (a, b, eixo?) em planta, m
        self.pilares: list = []
        self.vista: vd.VistaDesenho | None = None
        self.marcando = False
        self._zoom, self._centro = 1.0, None
        self._arrasto = None              # (o que se pegou, ponto do modelo, vista ao apertar)
        self._regiao = None

    # --- o que se vê --------------------------------------------------------------------------------------------------
    def definir_edificio(self, edificio) -> None:
        self.linhas = [(a, b, True) for x in edificio.eixos for a, b in zip(x.pontos, x.pontos[1:])]
        self.linhas += [(a, b, False) for p in edificio.pavimentos for v in p.vigas for a, b in zip(v.pontos, v.pontos[1:])]
        self.linhas += [(p[:2], q[:2], False) for b in edificio.barras_metalicas for p, q in pairwise(linha(b))]
        self.pilares = [(p.x, p.y) for p in edificio.pilares]
        self.update()

    def definir_vista(self, vista) -> None:
        self.vista = vista
        self.update()

    def marcar_regiao(self, ligado: bool) -> None:
        self.marcando = ligado
        self.setCursor(Qt.CursorShape.CrossCursor if ligado else Qt.CursorShape.ArrowCursor)
        self._regiao = None
        self.update()

    def enquadrar(self) -> None:
        self._zoom, self._centro = 1.0, None
        self.update()

    def _limites(self) -> tuple[float, float, float, float]:
        pontos = [q for a, b, _e in self.linhas for q in (a, b)] + self.pilares or [(0.0, 0.0), (10.0, 10.0)]
        if self.vista is not None and self.vista.tipo != vd.LIGACAO and self._arrasto is None:
            pontos = pontos + [c[:2] for c in self.vista.caixa]
        xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
        return min(xs), min(ys), max(xs), max(ys)

    def _escala(self) -> tuple[float, float, float]:
        """(pixels por metro, x e y do modelo no meio da tela)."""
        if self._arrasto is not None or self._regiao is not None:       # o desenho não anda enquanto se arrasta
            return self._parada
        x0, y0, x1, y1 = self._limites()
        k = self._zoom * min((self.width() - 70) / max(x1 - x0, 1.0), (self.height() - 70) / max(y1 - y0, 1.0))
        cx, cy = self._centro or ((x0 + x1) / 2, (y0 + y1) / 2)
        self._parada = k, cx, cy
        return self._parada

    def na_tela(self, p) -> QPointF:
        k, cx, cy = self._escala()
        return QPointF(self.width() / 2 + (p[0] - cx) * k, self.height() / 2 - (p[1] - cy) * k)

    def no_modelo(self, q) -> tuple[float, float]:
        k, cx, cy = self._escala()
        return cx + (q.x() - self.width() / 2) / k, cy - (q.y() - self.height() / 2) / k

    # --- a caixa em planta --------------------------------------------------------------------------------------------
    @staticmethod
    def _lados(v: vd.VistaDesenho):
        """(eixo da largura, eixo do outro lado, largura, outro lado): a profundidade na vista de pé, a altura na planta."""
        return (v.u[:2], v.v[:2], v.largura, v.altura) if v.tipo == vd.PLANTA else (v.u[:2], v.normal[:2], v.largura, v.profundidade)

    def _cantos(self, v) -> list:
        a, b, la, lb = self._lados(v)
        return [(v.centro[0] + i * la / 2 * a[0] + j * lb / 2 * b[0], v.centro[1] + i * la / 2 * a[1] + j * lb / 2 * b[1])
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    def _direcao(self, v) -> tuple[float, float]:
        """Do centro da vista para quem olha."""
        if v.tipo in (vd.PERSPECTIVA, vd.LIGACAO):
            a = math.radians(v.azimute)
            return math.cos(a), math.sin(a)
        return v.normal[:2]

    def camera(self) -> QPointF | None:
        """Onde a câmera aparece; a planta olha de cima e não tem."""
        v = self.vista
        if v is None or v.tipo == vd.PLANTA:
            return None
        d, meio = self._direcao(v), self.na_tela(v.centro)
        if v.tipo == vd.LIGACAO:
            raio = 40.0
        else:
            a, b, la, lb = self._lados(v)
            raio = 24.0 + self._escala()[0] * min(la / 2 / max(abs(d[0] * a[0] + d[1] * a[1]), 1e-9), lb / 2 / max(abs(d[0] * b[0] + d[1] * b[1]), 1e-9))
        return QPointF(meio.x() + d[0] * raio, meio.y() - d[1] * raio)

    def pega_em(self, q) -> str:
        v = self.vista
        if v is None:
            return ""
        c = self.camera()
        if c is not None and math.hypot(c.x() - q.x(), c.y() - q.y()) <= PEGA + 5:
            return CAMERA
        if v.tipo == vd.LIGACAO:
            return ""
        k, p = self._escala()[0], self.no_modelo(q)
        a, b, la, lb = self._lados(v)
        x, y = (escalar((p[0] - v.centro[0], p[1] - v.centro[1]), e) for e in (a, b))
        folga = PEGA / k
        if abs(x) > la / 2 + folga or abs(y) > lb / 2 + folga:
            return ""
        bordas = [(abs(x + la / 2), ESQUERDA), (abs(x - la / 2), DIREITA), (abs(y + lb / 2), FUNDO), (abs(y - lb / 2), FRENTE)]
        d, qual = min(bordas)
        return qual if d <= folga else MEIO

    def arrastada(self, v: vd.VistaDesenho, qual: str, de, ate) -> vd.VistaDesenho:
        """A vista com a parte `qual` levada de `de` até `ate` (m, em planta)."""
        if qual == CAMERA:
            d = (ate[0] - v.centro[0], ate[1] - v.centro[1])
            if v.tipo in (vd.PERSPECTIVA, vd.LIGACAO):
                return replace(v, azimute=float(round(math.degrees(math.atan2(d[1], d[0])) / 5) * 5))
            lados = [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)]
            n = max((w for w in (v.normal[:2], v.u[:2], *([(-v.normal[0], -v.normal[1]), (-v.u[0], -v.u[1])]))), key=lambda w: escalar(w, d))
            perto = next((w for w in lados if escalar(w, n) > 1 - 1e-9), n)
            return vd.virada(v, (-perto[1] + 0.0, perto[0] + 0.0, 0.0))
        a, b, la, lb = self._lados(v)
        dx, dy = (round(escalar((ate[0] - de[0], ate[1] - de[1]), e) / PASSO) * PASSO for e in (a, b))
        if qual == MEIO:
            anda = (dx * a[0] + dy * b[0], dx * a[1] + dy * b[1])
        else:
            eixo, sinal, d, lado = {ESQUERDA: (a, -1, -dx, la), DIREITA: (a, 1, dx, la), FUNDO: (b, -1, -dy, lb), FRENTE: (b, 1, dy, lb)}[qual]
            novo = max(lado + d, MINIMO)
            anda = tuple((novo - lado) / 2 * sinal * e for e in eixo)
            campo = "largura" if eixo is a else "altura" if v.tipo == vd.PLANTA else "profundidade"
            v = replace(v, **{campo: round(novo, 4)})
        return replace(v, acompanha=False, centro=(round(v.centro[0] + anda[0], 4), round(v.centro[1] + anda[1], 4), v.centro[2]))

    # --- mouse --------------------------------------------------------------------------------------------------------
    def mousePressEvent(self, ev) -> None:  # noqa: N802
        q = ev.position()
        self._escala()
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = ("pan", self.no_modelo(q), self.vista)
        elif ev.button() == Qt.MouseButton.LeftButton and self.marcando:
            self._regiao = (self.no_modelo(q), self.no_modelo(q))
        elif ev.button() == Qt.MouseButton.LeftButton and (qual := self.pega_em(q)):
            self._arrasto = (qual, self.no_modelo(q), self.vista)

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        p = self.no_modelo(ev.position())
        if self._regiao is not None:
            self._regiao = (self._regiao[0], p)
        elif self._arrasto is None:
            if not self.marcando:
                formas = {"": Qt.CursorShape.ArrowCursor, MEIO: Qt.CursorShape.SizeAllCursor, CAMERA: Qt.CursorShape.PointingHandCursor}
                self.setCursor(formas.get(self.pega_em(ev.position()), Qt.CursorShape.SplitHCursor))
            return
        elif self._arrasto[0] == "pan":
            k, cx, cy = self._parada
            de = self._arrasto[1]
            self._centro = (cx + de[0] - p[0], cy + de[1] - p[1])
            self._parada = (k, *self._centro)
        else:
            self.vista = self.arrastada(self._arrasto[2], self._arrasto[0], self._arrasto[1], p)
        self.update()

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        regiao, arrasto, self._regiao, self._arrasto = self._regiao, self._arrasto, None, None
        if regiao is not None:
            if min(abs(regiao[0][k] - regiao[1][k]) for k in (0, 1)) >= MINIMO:
                self.regiaoMarcada.emit(*regiao)
        elif arrasto is not None and arrasto[0] != "pan" and self.vista != arrasto[2]:
            self.vistaMudou.emit(self.vista)
        self.update()

    def wheelEvent(self, ev) -> None:  # noqa: N802
        antes = self.no_modelo(ev.position())
        if self._centro is None:
            self._centro = self._parada[1:]
        self._zoom = min(max(self._zoom * (1.2 if ev.angleDelta().y() > 0 else 1 / 1.2), 0.2), 40.0)
        depois = self.no_modelo(ev.position())
        self._centro = (self._centro[0] + antes[0] - depois[0], self._centro[1] + antes[1] - depois[1])
        self.update()

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if not self.pega_em(ev.position()):
            self.enquadrar()

    # --- desenho ------------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_painel))
        p.setPen(QPen(QColor(CORES.borda), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        apagado, estrutura = QColor(CORES.texto_desabilitado), QColor(CORES.texto_secundario)
        for a, b, eixo in self.linhas:
            p.setPen(QPen(apagado, 1, Qt.PenStyle.DashDotLine) if eixo else QPen(estrutura, 1.2))
            p.drawLine(self.na_tela(a), self.na_tela(b))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(estrutura)
        for x in self.pilares:
            q = self.na_tela(x)
            p.drawRect(QRectF(q.x() - 3, q.y() - 3, 6, 6))
        if self._regiao is not None:
            self._retangulo(p, [self._regiao[0], (self._regiao[1][0], self._regiao[0][1]), self._regiao[1], (self._regiao[0][0], self._regiao[1][1])])
        elif self.vista is not None:
            self._pintar_vista(p)
        p.end()

    def _retangulo(self, p, cantos) -> None:
        cor = QColor(CORES.petroleo)
        p.setPen(QPen(cor, 2))
        cor.setAlpha(36)
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([self.na_tela(c) for c in cantos]))

    def _pintar_vista(self, p) -> None:
        v, cor = self.vista, QColor(CORES.petroleo)
        if v.tipo == vd.LIGACAO:
            p.setPen(QPen(cor, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(self.na_tela(v.centro), 13, 13)
        else:
            self._retangulo(p, self._cantos(v))
        c = self.camera()
        if c is None:
            return
        d = self._direcao(v)
        meio = self.na_tela(v.centro)
        p.setPen(QPen(cor, 1.5, Qt.PenStyle.DashLine))
        p.drawLine(c, QPointF((c.x() + meio.x()) / 2, (c.y() + meio.y()) / 2))
        # a câmera: o corpo e o cone virado para a caixa
        frente, lado = (-d[0], d[1]), (d[1], d[0])
        p.setPen(QPen(cor, 1.5))
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([QPointF(c.x() + frente[0] * f + lado[0] * s, c.y() + frente[1] * f + lado[1] * s) for f, s in ((0, 0), (12, -7), (12, 7))]))
        p.drawEllipse(c, 6, 6)
