"""Q.8a: planta 2D do bloco isolado (QPainter). Contorno do bloco, estacas com a reação da combinação, pilares e a
projeção das barras da treliça (vermelho comprimido, azul tracionado, espessura ∝ |F|), com a força nos tirantes.

Q.8b3: camada "aproveitamento": estaca pintada pelo R/adm da envoltória (`vista.cor_aproveitamento`), com a taxa e a
combinação crítica no rótulo e a legenda no canto.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo.fundacoes.blocos import vista as vb
from estructo_ui.tema import CORES

MARGEM = 46


def _cor(rgb, alfa=255) -> QColor:
    return QColor(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), alfa)


class PlantaBloco(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cena: vb.CenaBloco | None = None
        self.reacoes: dict[str, float] = {}
        self.sufixo_reacao = ""                   # " (c/ PP)" quando a reação inclui o peso próprio
        self.aproveitamento: dict[str, tuple[float | None, str]] = {}   # id -> (R/adm da envoltória, comb. crítica)
        self.camadas = {"bielas", "tirantes", "nodal", "rotulos", "aproveitamento"}
        self.destaque: str | None = None          # P.12d1: barra escolhida na tabela (BarraCena.nome)
        self.rotulos_so_destaque = False
        self.setMinimumSize(320, 260)

    def mostrar(self, cena: vb.CenaBloco | None, reacoes: dict[str, float] | None = None,
                aproveitamento: dict[str, tuple[float | None, str]] | None = None) -> None:
        self.cena = cena
        self.reacoes = reacoes or {}
        self.aproveitamento = aproveitamento or {}
        self.update()

    def cor_estaca(self, id_: str) -> QColor:
        """Preenchimento da estaca: pelo aproveitamento com a camada ligada, senão o neutro do Q.8a."""
        if "aproveitamento" in self.camadas and id_ in self.aproveitamento:
            return _cor(vb.cor_aproveitamento(self.aproveitamento[id_][0]), 170)
        return QColor(210, 200, 180, 120)

    def texto_estaca(self, id_: str) -> str:
        txt = id_ + (f"\n{un.formatar_grandeza(self.reacoes[id_], 'forca', com_unidade=True)}{self.sufixo_reacao}" if id_ in self.reacoes else "")
        if "aproveitamento" in self.camadas and id_ in self.aproveitamento:
            taxa, comb = self.aproveitamento[id_]
            txt += "\nR/adm sem admissível" if taxa is None else f"\nR/adm env. {taxa:.2f}".replace(".", ",") + f" ({comb})"
        return txt

    def _transformacao(self):
        c = self.cena
        xs = [x for p in c.prismas for x, _ in p.contorno] + [k.a[0] for k in c.cilindros]
        ys = [y for p in c.prismas for _, y in p.contorno] + [k.a[1] for k in c.cilindros]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        esc = min((self.width() - 2 * MARGEM) / w, (self.height() - 2 * MARGEM - 18) / h)
        ox = (self.width() - esc * w) / 2 - esc * x0
        oy = (self.height() + 18 + esc * h) / 2 + esc * y0
        return lambda x, y: QPointF(ox + esc * x, oy - esc * y), esc

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        pintor.setPen(QColor(CORES.texto_secundario))
        f = QFont(self.font())
        f.setBold(True)
        pintor.setFont(f)
        pintor.drawText(QRectF(10, 6, self.width() - 20, 18), Qt.AlignmentFlag.AlignLeft, "Planta")
        pintor.setFont(self.font())
        if self.cena is None:
            pintor.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem bloco")
            return
        T, esc = self._transformacao()
        c = self.cena
        for p in c.prismas:
            poli = QPolygonF([T(x, y) for x, y in p.contorno])
            if p.tipo == "bloco":
                pintor.setPen(QPen(QColor(CORES.texto), 1.6))
                pintor.setBrush(QColor(236, 238, 241))
            else:
                pintor.setPen(QPen(QColor(CORES.texto), 1.2))
                pintor.setBrush(QColor(150, 152, 156, 170))
            pintor.drawPolygon(poli)
        for k in c.cilindros:
            centro = T(k.a[0], k.a[1])
            r = k.raio * esc
            pintor.setPen(QPen(QColor(CORES.texto), 1.2, Qt.PenStyle.DashLine))
            pintor.setBrush(self.cor_estaca(k.id))
            pintor.drawEllipse(centro, r, r)
        tipos = {"biela": "bielas", "tirante": "tirantes", "superior": "tirantes", "arranque": "tirantes",
                 "suspensao": "tirantes", "nodal": "nodal"}
        larg_max = 7.0
        ordem = sorted(c.barras, key=lambda b: (b.tipo != "biela", abs(b.forca)))   # tirantes por cima
        for b in ordem:
            if tipos.get(b.tipo, "bielas") not in self.camadas or abs(b.forca) < 1e-6:
                continue
            a, d = T(b.a[0], b.a[1]), T(b.b[0], b.b[1])
            escolhida = self.destaque is not None and b.nome == self.destaque
            alfa = 200 if b.tipo == "biela" else 255
            if self.destaque is not None and not escolhida:
                alfa = 60                                  # P.12d1: as outras barras esmaecidas
            cor = _cor(vb.cor_forca(b.forca, c.fmax), alfa)
            pen = QPen(cor, max(1.0, larg_max * vb.espessura(b.forca, c.fmax)) * (1.6 if escolhida else 1.0))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            if b.tipo == "biela":
                pen.setStyle(Qt.PenStyle.DashLine)
            pintor.setPen(pen)
            if (a - d).manhattanLength() < 1.0:
                pintor.setBrush(cor)
                pintor.drawEllipse(a, 3.5, 3.5)
            else:
                pintor.drawLine(a, d)
            pelo_criterio = (b.tipo in ("tirante", "superior") and abs(b.forca) >= 0.05 * c.fmax
                             and not self.rotulos_so_destaque)
            if "rotulos" in self.camadas and (escolhida or pelo_criterio) and b.tipo != "nodal":
                self._rotulo(pintor, (a + d) / 2, un.formatar_grandeza(b.forca, "forca"), _cor(vb.cor_forca(b.forca, c.fmax)))
        for k in c.cilindros:                          # nome e reação da estaca
            centro = T(k.a[0], k.a[1])
            r = k.raio * esc
            txt = self.texto_estaca(k.id)
            pintor.setPen(QColor(CORES.texto))
            pintor.drawText(QRectF(centro.x() - 80, centro.y() + r + 2, 160, 46),
                            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, txt)
        for p in c.prismas:
            if p.tipo == "pilar":
                xs = [x for x, _ in p.contorno]
                ys = [y for _, y in p.contorno]
                q = T(sum(xs) / len(xs), max(ys))
                pintor.setPen(QColor(CORES.texto))
                pintor.drawText(QRectF(q.x() - 40, q.y() - 18, 80, 16), Qt.AlignmentFlag.AlignHCenter, p.id)
        if "aproveitamento" in self.camadas and self.aproveitamento:
            self._legenda(pintor)

    def _legenda(self, pintor: QPainter) -> None:
        """Escala de cor do aproveitamento no canto inferior esquerdo."""
        x0, y0, w, h = 10.0, self.height() - 34.0, 120.0, 10.0
        for k in range(int(w)):
            pintor.fillRect(QRectF(x0 + k, y0, 1.0, h), _cor(vb.cor_aproveitamento(k / (w - 1))))
        pintor.fillRect(QRectF(x0 + w + 4, y0, 14, h), _cor(vb.cor_aproveitamento(1.01)))
        pintor.setPen(QColor(CORES.texto_secundario))
        f = QFont(self.font())
        f.setPointSizeF(max(6.0, f.pointSizeF() - 1))
        pintor.setFont(f)
        pintor.drawText(QRectF(x0, y0 + h + 1, 30, 14), Qt.AlignmentFlag.AlignLeft, "0")
        pintor.drawText(QRectF(x0 + w - 30, y0 + h + 1, 30, 14), Qt.AlignmentFlag.AlignRight, "1,0")
        pintor.drawText(QRectF(x0 + w + 4, y0 + h + 1, 40, 14), Qt.AlignmentFlag.AlignLeft, "> 1")
        pintor.drawText(QRectF(x0, y0 - 15, 220, 14), Qt.AlignmentFlag.AlignLeft, "Aproveitamento R/adm (envoltória)")
        pintor.setFont(self.font())

    def _rotulo(self, pintor: QPainter, p: QPointF, texto: str, cor: QColor) -> None:
        fm = pintor.fontMetrics()
        w, h = fm.horizontalAdvance(texto) + 8, fm.height() + 2
        caixa = QRectF(p.x() - w / 2, p.y() - h / 2, w, h)
        caminho = QPainterPath()
        caminho.addRoundedRect(caixa, 3, 3)
        pintor.fillPath(caminho, QColor(255, 255, 255, 225))
        pintor.setPen(QPen(cor, 1))
        pintor.drawPath(caminho)
        pintor.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
