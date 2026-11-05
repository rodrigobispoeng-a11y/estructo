"""Mapa do Brasil com as UFs e as isopletas do arquivo do escritório (C.12.3b). Só desenho e interação.

Projeção de TELA (não é cálculo de engenharia): equirretangular simples, x = (λ − λc)·k·cos φref,
y = −(φ − φc)·k, com φref = latitude média do contorno das UFs (fixa, para o desenho não deformar
ao arrastar) e k em px por grau (zoom). Referência: J. P. Snyder, "Map Projections — A Working Manual",
USGS PP 1395 (1987), cap. 12. A consulta ponto → V0 mede distâncias no domínio
(`estructo.cargas.isopletas`), não nesta projeção: aqui só se converte o pixel clicado em (lon, lat).

Interação: roda do mouse = zoom no ponto do cursor; arrastar com o botão esquerdo = mover; clique
sem arrastar = `pontoClicado(lon, lat)`; passar o mouse = `cursorMovido(lon, lat)`.
Cores só pelos tokens de `estructo_ui.tema`; isopletas são LINHAS com o valor escrito em rótulo
(estado nunca só por cor).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo_ui.tema import CORES, TIPOGRAFIA

ZOOM_MINIMO = 0.5      # px por grau
ZOOM_MAXIMO = 20000.0
PASSO_ZOOM = 1.25
LIMIAR_ARRASTE_PX = 4
MARGEM_ENQUADRAR = 0.06


def texto_v0(v0: float) -> str:
    """Rótulo da isopleta (m/s, como no arquivo; só formatação)."""
    return f"{v0:g}".replace(".", ",") + " m/s"


def _centroide(anel) -> tuple[float, float]:
    """Centroide de área do anel (fórmula do polígono simples), só para posicionar a sigla da UF."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(anel, anel[1:]):
        f = x0 * y1 - x1 * y0
        a += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    if abs(a) < 1e-12:
        xs, ys = [p[0] for p in anel], [p[1] for p in anel]
        return (sum(xs) / len(xs), sum(ys) / len(ys))
    return (cx / (3 * a), cy / (3 * a))


def _area(anel) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(anel, anel[1:]))) / 2


class MapaIsopletasWidget(QWidget):
    """Desenha UFs, isopletas e o marcador do ponto escolhido."""

    pontoClicado = Signal(float, float)    # lon, lat (graus WGS84)
    cursorMovido = Signal(float, float)
    cursorSaiu = Signal()

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("mapaIsopletas")
        self.setMouseTracking(True)
        self.setMinimumSize(320, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip("Clique para consultar V0 no ponto. Roda do mouse: zoom; arrastar: mover.")
        self._ufs_path = QPainterPath()
        self._siglas: list[tuple[str, float, float]] = []
        self._isopletas: list[tuple[float, QPainterPath, list[tuple[float, float]]]] = []
        self._limites_contorno: tuple[float, float, float, float] | None = None
        self._limites_isopletas: tuple[float, float, float, float] | None = None
        self.lat_ref = 0.0
        self.centro = (0.0, 0.0)
        self.escala = 10.0                  # px por grau de latitude
        self.marcador: tuple[float, float] | None = None
        self._pressionado: QPointF | None = None
        self._arrastou = False
        self._enquadrado = False

    # --- dados ------------------------------------------------------------------------
    def definir_contorno(self, contorno) -> None:
        """`contorno`: `estructo.geografia.ContornoUfs`."""
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.OddEvenFill)
        self._siglas = []
        for uf in contorno.ufs:
            maior = None
            for poligono in uf.poligonos:
                for anel in poligono:
                    path.moveTo(*anel[0])
                    for p in anel[1:]:
                        path.lineTo(*p)
                    path.closeSubpath()
                if maior is None or _area(poligono[0]) > _area(maior):
                    maior = poligono[0]
            if maior is not None:
                self._siglas.append((uf.sigla, *_centroide(maior)))
        self._ufs_path = path
        self._limites_contorno = contorno.limites
        self.lat_ref = (contorno.limites[1] + contorno.limites[3]) / 2
        self.enquadrar(contorno.limites)

    def definir_isopletas(self, mapa) -> None:
        """`mapa`: `estructo.cargas.isopletas.MapaIsopletas` ou None (sem arquivo)."""
        self._isopletas = []
        self._limites_isopletas = None
        if mapa is not None:
            for iso in mapa.isopletas:
                for parte in iso.partes:
                    path = QPainterPath()
                    path.moveTo(*parte[0])
                    for p in parte[1:]:
                        path.lineTo(*p)
                    self._isopletas.append((iso.v0, path, list(parte)))
            self._limites_isopletas = mapa.limites
        self.update()

    def definir_marcador(self, ponto: tuple[float, float] | None) -> None:
        self.marcador = ponto
        self.update()

    def tem_isopletas(self) -> bool:
        return bool(self._isopletas)

    # --- vista ------------------------------------------------------------------------
    def _cos(self) -> float:
        return max(math.cos(math.radians(self.lat_ref)), 0.05)

    def transformacao(self) -> QTransform:
        k, c = self.escala, self._cos()
        return QTransform(k * c, 0.0, 0.0, -k, self.width() / 2 - self.centro[0] * k * c,
                          self.height() / 2 + self.centro[1] * k)

    def tela_de(self, lon: float, lat: float) -> QPointF:
        return self.transformacao().map(QPointF(lon, lat))

    def geo_de(self, ponto: QPointF) -> tuple[float, float]:
        k, c = self.escala, self._cos()
        lon = self.centro[0] + (ponto.x() - self.width() / 2) / (k * c)
        lat = self.centro[1] - (ponto.y() - self.height() / 2) / k
        return lon, lat

    def enquadrar(self, limites: tuple[float, float, float, float] | None) -> None:
        if limites is None:
            return
        x0, y0, x1, y1 = limites
        largura = max((x1 - x0) * self._cos(), 1e-6)
        altura = max(y1 - y0, 1e-6)
        w, h = max(self.width(), 50), max(self.height(), 50)
        k = min(w / largura, h / altura) * (1 - 2 * MARGEM_ENQUADRAR)
        self.escala = min(max(k, ZOOM_MINIMO), ZOOM_MAXIMO)
        self.centro = ((x0 + x1) / 2, (y0 + y1) / 2)
        self.update()

    def enquadrar_brasil(self) -> None:
        self.enquadrar(self._limites_contorno)

    def enquadrar_isopletas(self) -> None:
        self.enquadrar(self._limites_isopletas or self._limites_contorno)

    def enquadrar_tudo(self) -> None:
        lims = [l for l in (self._limites_contorno, self._limites_isopletas) if l is not None]
        if lims:
            self.enquadrar((min(l[0] for l in lims), min(l[1] for l in lims),
                            max(l[2] for l in lims), max(l[3] for l in lims)))

    def zoom(self, fator: float, ancora: QPointF | None = None) -> None:
        ancora = ancora if ancora is not None else QPointF(self.width() / 2, self.height() / 2)
        lon, lat = self.geo_de(ancora)
        self.escala = min(max(self.escala * fator, ZOOM_MINIMO), ZOOM_MAXIMO)
        # mantém o ponto geográfico sob a âncora
        k, c = self.escala, self._cos()
        self.centro = (lon - (ancora.x() - self.width() / 2) / (k * c),
                       lat + (ancora.y() - self.height() / 2) / k)
        self.update()

    def zoom_mais(self) -> None:
        self.zoom(PASSO_ZOOM)

    def zoom_menos(self) -> None:
        self.zoom(1 / PASSO_ZOOM)

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().showEvent(evento)
        if not self._enquadrado and self._limites_contorno is not None:
            self._enquadrado = True
            self.enquadrar_brasil()

    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        if not self._enquadrado and self.isVisible() and self._limites_contorno is not None:
            self._enquadrado = True
            self.enquadrar_brasil()

    # --- mouse ------------------------------------------------------------------------
    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            self._pressionado = evento.position()
            self._arrastou = False
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        pos = evento.position()
        if self._pressionado is not None and evento.buttons() & Qt.MouseButton.LeftButton:
            d = pos - self._pressionado
            if self._arrastou or abs(d.x()) + abs(d.y()) > LIMIAR_ARRASTE_PX:
                self._arrastou = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                k, c = self.escala, self._cos()
                self.centro = (self.centro[0] - d.x() / (k * c), self.centro[1] + d.y() / k)
                self._pressionado = pos
                self.update()
        self.cursorMovido.emit(*self.geo_de(pos))
        super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton and self._pressionado is not None:
            if not self._arrastou:
                self.pontoClicado.emit(*self.geo_de(evento.position()))
            self._pressionado = None
            self._arrastou = False
            self.setCursor(Qt.CursorShape.CrossCursor)
        super().mouseReleaseEvent(evento)

    def wheelEvent(self, evento) -> None:  # noqa: N802
        passos = evento.angleDelta().y() / 120
        if passos:
            self.zoom(PASSO_ZOOM ** passos, evento.position())
        evento.accept()

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.cursorSaiu.emit()
        super().leaveEvent(evento)

    # --- desenho ----------------------------------------------------------------------
    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        t = self.transformacao()
        # UFs: preenchimento claro e divisas (traço cosmético: espessura fixa em px)
        p.save()
        p.setTransform(t)
        caneta = QPen(QColor(CORES.borda_forte), 1.0)
        caneta.setCosmetic(True)
        p.setPen(caneta)
        p.setBrush(QBrush(QColor(CORES.fundo_painel)))
        p.drawPath(self._ufs_path)
        # isopletas: linhas (o valor vai em rótulo abaixo)
        caneta = QPen(QColor(CORES.petroleo), 1.8)
        caneta.setCosmetic(True)
        p.setPen(caneta)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for _, path, _ in self._isopletas:
            p.drawPath(path)
        p.restore()

        fonte = QFont(TIPOGRAFIA.familia)
        fonte.setPointSizeF(TIPOGRAFIA.tamanho_base_pt - 1)
        p.setFont(fonte)
        fm = QFontMetricsF(fonte)
        ocupados: list[QRectF] = []
        # siglas das UFs (só com espaço: zoom pequeno não amontoa)
        if self.escala >= 8:
            p.setPen(QColor(CORES.texto_secundario))
            for sigla, lon, lat in self._siglas:
                q = t.map(QPointF(lon, lat))
                r = fm.boundingRect(sigla)
                r.moveCenter(q)
                if self.rect().intersects(r.toRect()):
                    p.drawText(r, Qt.AlignmentFlag.AlignCenter, sigla)
                    ocupados.append(r)
        # rótulos das isopletas: valor no meio de cada linha, com fundo
        fonte_b = QFont(fonte)
        fonte_b.setBold(True)
        p.setFont(fonte_b)
        fmb = QFontMetricsF(fonte_b)
        for v0, _, pontos in self._isopletas:
            texto = texto_v0(v0)
            meio = pontos[len(pontos) // 2] if len(pontos) > 2 else (
                (pontos[0][0] + pontos[-1][0]) / 2, (pontos[0][1] + pontos[-1][1]) / 2)
            q = t.map(QPointF(*meio))
            r = fmb.boundingRect(texto).adjusted(-3, -1, 3, 1)
            r.moveCenter(q)
            if not self.rect().intersects(r.toRect()) or any(r.intersects(o) for o in ocupados):
                continue
            ocupados.append(r)
            p.setPen(QPen(QColor(CORES.petroleo), 1.0))
            p.setBrush(QColor(CORES.fundo_vista))
            p.drawRoundedRect(r, 2, 2)
            p.setPen(QColor(CORES.petroleo_escuro))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
        # marcador do ponto escolhido: círculo + cruz + texto
        if self.marcador is not None:
            q = t.map(QPointF(*self.marcador))
            p.setPen(QPen(QColor(CORES.marinho), 2.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(q, 7, 7)
            p.drawLine(q + QPointF(-11, 0), q + QPointF(11, 0))
            p.drawLine(q + QPointF(0, -11), q + QPointF(0, 11))
            p.setFont(fonte_b)
            p.drawText(q + QPointF(10, -10), "ponto escolhido")
        p.end()


__all__ = ["MapaIsopletasWidget", "texto_v0"]
