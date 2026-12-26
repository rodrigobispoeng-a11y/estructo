"""SE.7: a estaca em elevação, com o perfil do solo, e os diagramas ao longo do fuste (normal, cortante, momento, deslocamento e recalque), na
unidade de apresentação do projeto. Só desenha: os valores são os de `estructo.fundacoes.interacao.modelo_conjunto`."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo_ui.janelas.grafico_furo import cor_da_camada
from estructo_ui.tema import CORES, tema_atual

TOPO, BASE, SOLO, VAO = 62, 26, 200, 16   # px: títulos, rodapé, a coluna da estaca e o espaço entre os diagramas
CURVA = {"claro": "#2B6CB0", "escuro": "#6CB2F0"}
MILIMETROS = 1000.0


@dataclass(frozen=True)
class Diagrama:
    titulo: str
    grandeza: str                         # de `unidades`; "" para deslocamento, em mm
    campos: tuple[str, str]               # o campo no plano X e no plano Y
    casas: int

    @property
    def unidade(self) -> str:
        return un.unidade_de_apresentacao(self.grandeza) if self.grandeza else "mm"

    def valor(self, v):
        return v * un.em_apresentacao(1.0, self.grandeza) if self.grandeza else v * MILIMETROS


DIAGRAMAS = (Diagrama("Normal", "forca", ("n", "n"), 2), Diagrama("Cortante", "forca", ("vx", "vy"), 2),
             Diagrama("Momento", "momento", ("mx", "my"), 2), Diagrama("Desloc. horizontal", "", ("ux", "uy"), 2),
             Diagrama("Recalque", "", ("recalque", "recalque"), 1))


class FiguraFuste(QWidget):
    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.setObjectName("figuraFuste")
        self.setMinimumSize(620, 380)
        self.elemento = None

    vazia = "Escolha uma fundação processada para ver o fuste."

    def limpar(self, motivo: str = "") -> None:
        self.elemento, self.vazia = None, motivo or type(self).vazia
        self.update()

    def mostrar(self, elemento, z, valores: dict, plano: int) -> None:
        """`valores`: {campo: (mínimo, máximo)}, por nó ou por trecho (um a menos); iguais numa combinação só. `plano`: 0 X, 1 Y."""
        self.elemento, self.z, self.valores, self.plano = elemento, np.asarray(z, dtype=float), valores, plano
        self.update()

    def extremos(self, d: Diagrama) -> tuple[float, float]:
        """(menor, maior) do diagrama, na unidade da tela."""
        a, b = self.valores[d.campos[self.plano]]
        return float(d.valor(a).min()), float(d.valor(b).max())

    # --- desenho --------------------------------------------------------------------------------------------------
    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_campo))
        if self.elemento is None:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.vazia)
            return
        e = self.elemento
        self._acima = max(e.boca - e.cota, 0.0) + 0.3            # m de desenho acima da cabeça
        self._esc = (self.height() - TOPO - BASE) / (self._acima + float(self.z[-1]) + 1.0)
        self._estaca(p)
        largura = (self.width() - SOLO - VAO * (len(DIAGRAMAS) + 1)) / len(DIAGRAMAS)
        for i, d in enumerate(DIAGRAMAS):
            self._diagrama(p, d, QRectF(SOLO + VAO + i * (largura + VAO), TOPO, largura, self.height() - TOPO - BASE))

    def _y(self, z: float) -> float:
        """A tela da profundidade `z` (m) abaixo da cabeça."""
        return TOPO + (z + self._acima) * self._esc

    def _estaca(self, p: QPainter) -> None:
        e, fim = self.elemento, float(self.z[-1])
        esq, dir_, eixo = 44.0, SOLO - 8.0, 150.0
        d = e.boca - e.cota                                       # m do terreno à cabeça
        limite = self.height() - BASE
        for c in e.camadas:
            y0, y1 = self._y(c.topo - d), min(self._y(c.base - d), limite)
            if y0 >= limite:
                break
            cor = QColor(cor_da_camada(c.solo))
            cor.setAlpha(70)
            p.fillRect(QRectF(esq, y0, dir_ - esq, y1 - y0), cor)
            p.setPen(QPen(QColor(CORES.borda_forte), 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(esq, y0), QPointF(dir_, y0))
            if y1 - y0 > 13.0:
                p.setPen(QColor(CORES.texto))
                p.drawText(QRectF(esq + 4, y0, (dir_ - 96 if getattr(e, "geometria", None) else eixo - 18) - esq, y1 - y0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                           | Qt.TextFlag.TextWordWrap, str(c.solo))
        p.setPen(QPen(QColor(CORES.texto), 1.6))
        p.drawLine(QPointF(esq, self._y(-d)), QPointF(dir_, self._y(-d)))
        if e.nivel_agua is not None and self._y(e.nivel_agua - d) < limite:
            y = self._y(e.nivel_agua - d)
            p.setPen(QPen(QColor(CURVA[tema_atual()]), 1.2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(esq, y), QPointF(dir_, y))
            p.drawText(QRectF(dir_ - 30, y - 15, 28, 14), Qt.AlignmentFlag.AlignRight, "NA")
        meia = max(4.0, e.diametro * self._esc / 2.0)
        tubulao = getattr(e, "geometria", None)                   # SE.6b2
        if tubulao is not None:                                   # a base cabe entre o nome do solo e a borda
            eixo, meia = dir_ - 48.0, min(meia, 42.0 * tubulao.fuste / tubulao.base)
        p.setPen(QPen(QColor(CORES.texto), 1.2))
        p.setBrush(QBrush(QColor(CORES.bloco_estaca)))
        if tubulao is not None:
            from estructo.modelo.tubuloes import perfil
            lados = [(r * 2 * meia / tubulao.fuste, self._y(fim - h)) for r, h in perfil(tubulao)]
            p.drawPolygon(QPolygonF([QPointF(eixo + r, y) for r, y in lados] + [QPointF(eixo - r, y) for r, y in reversed(lados)]))
        else:
            p.drawRect(QRectF(eixo - meia, self._y(0.0), 2 * meia, fim * self._esc))
            p.setBrush(QBrush(QColor(CORES.bloco_concreto)))
            p.drawRect(QRectF(eixo - 3.2 * meia, self._y(0.0) - 7, 6.4 * meia, 7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        medida = f"ø{un.formatar_numero(100 * e.diametro, 0)}" + (f" / ø{un.formatar_numero(100 * tubulao.base, 0)}" if tubulao is not None else "")
        self._titulo(p, QRectF(esq, 4, dir_ - esq, TOPO - 8), "Estaca e solo" if tubulao is None else "Tubulão e solo", f"{medida} cm" + (", cota em m" if tubulao is None else ""))
        passo = next(s for s in (1, 2, 5, 10, 20) if s * self._esc >= 26 or s == 20)
        p.setPen(QColor(CORES.texto_secundario))
        for k in range(0, int(fim) + 1, passo):
            if fim - k < 0.6 * passo and fim - k > 1e-6:
                continue
            self._cota(p, k, e.cota)
        self._cota(p, fim, e.cota)

    def _cota(self, p: QPainter, z: float, cabeca: float) -> None:
        y = self._y(z)
        p.drawLine(QPointF(40, y), QPointF(44, y))
        p.drawText(QRectF(0, y - 8, 38, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, un.formatar_numero(cabeca - z, 2))

    def _titulo(self, p: QPainter, caixa: QRectF, titulo: str, unidade: str) -> None:
        fonte = p.font()
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(QColor(CORES.texto))
        p.drawText(caixa, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter, titulo)
        fonte.setBold(False)
        p.setFont(fonte)
        p.setPen(QColor(CORES.texto_secundario))
        p.drawText(caixa.adjusted(0, 17, 0, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter, unidade)

    def _pontos(self, v: np.ndarray) -> list[tuple[float, float]]:
        """(z, valor); o que é por trecho sai em degraus."""
        if len(v) == len(self.z):
            return list(zip(self.z, v))
        return [q for a, b, w in zip(self.z, self.z[1:], v) for q in ((a, w), (b, w))]

    def _diagrama(self, p: QPainter, d: Diagrama, r: QRectF) -> None:
        menor, maior = (d.valor(np.asarray(v, dtype=float)) for v in self.valores[d.campos[self.plano]])
        a, b = min(float(menor.min()), 0.0), max(float(maior.max()), 0.0)
        folga = 26.0                                              # px para os números nas pontas
        esc = (r.width() - 2 * folga) / max(b - a, 1e-9)
        nulo = max(b, -a) < 0.5 * 10 ** -d.casas
        x0 = r.center().x() if nulo else r.left() + folga - a * esc
        self._titulo(p, QRectF(r.left() - VAO / 2, 4, r.width() + VAO, TOPO - 8), d.titulo, d.unidade)
        p.setPen(QPen(QColor(CORES.borda), 1))
        p.drawRect(r)
        p.setPen(QPen(QColor(CORES.borda_forte), 1))
        p.drawLine(QPointF(x0, self._y(0.0)), QPointF(x0, self._y(float(self.z[-1]))))
        if nulo:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "zero")
            return
        uma = np.allclose(menor, maior)
        linhas = [[QPointF(x0 + v * esc, self._y(z)) for z, v in self._pontos(w)] for w in ((maior,) if uma else (menor, maior))]
        eixo = [QPointF(x0, self._y(float(self.z[-1]))), QPointF(x0, self._y(0.0))]
        cor = QColor(CURVA[tema_atual()])
        cor.setAlpha(45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(cor))
        p.drawPolygon(QPolygonF(linhas[0] + (eixo if uma else linhas[1][::-1])))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(CURVA[tema_atual()]), 1.8))
        for linha in linhas:
            p.drawPolyline(QPolygonF(linha))
        self._valores(p, d, r, x0, esc, menor, maior)

    def _valores(self, p: QPainter, d: Diagrama, r: QRectF, x0: float, esc: float, menor, maior) -> None:
        """O maior e o menor valor escritos no ponto deles; o que se lê como zero não sai."""
        ocupados: list[QRectF] = []
        for v, lado in ((maior, 1), (menor, -1)):
            i = int(np.argmax(v) if lado > 0 else np.argmin(v))
            valor = float(v[i])
            if abs(valor) < 0.5 * 10 ** -d.casas or (ocupados and math.isclose(valor, float(maior.max()), rel_tol=1e-6)):
                continue
            z = float(self.z[i]) if len(v) == len(self.z) else float(self.z[i] + self.z[i + 1]) / 2.0
            ponto = QPointF(x0 + valor * esc, self._y(z))
            texto = un.formatar_numero(valor, d.casas)
            larg = p.fontMetrics().horizontalAdvance(texto) + 6.0
            x = min(max(ponto.x() - larg / 2, r.left() + 2), r.right() - larg - 2)
            caixa = QRectF(x, max(ponto.y() - 19, r.top() + 2), larg, 15)
            if any(caixa.intersects(o) for o in ocupados):
                caixa.moveTop(ocupados[-1].bottom() + 3)
            ocupados.append(caixa)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(CURVA[tema_atual()])))
            p.drawEllipse(ponto, 3.0, 3.0)
            fundo = QColor(CORES.fundo_campo)
            fundo.setAlpha(225)
            p.fillRect(caixa, fundo)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QColor(CORES.texto))
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
