"""Painel «Carga × flecha» do botão «Flechas» do visualizador de esforços (thread TQS × Estructo, 28/11/2026, D-729):
a curva da grelha não linear (`analitico.curva_carga_flecha`, L.6k do #728) ao lado da reta linear (Ecs·Ic) da mesma
carga, num nó do pavimento, com a fração da quase permanente em que a fissuração começa. Sem cálculo aqui: o gráfico e
a tabela só mostram a `CurvaCargaFlecha` do domínio.

Eixos como as curvas carga × deslocamento usuais (Ghali, Favre e Elbadry): flecha na horizontal (cm, para baixo
positiva), carga na vertical (fração da combinação quase permanente, 0 a 1).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


def _fmt(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def linhas_da_tabela(curva) -> list[list[str]]:
    """Fração | linear (cm) | não linear (cm) | não linear / linear, uma linha por etapa (a origem fica de fora)."""
    saida = []
    for p in curva.pontos[1:]:
        razao = p.flecha / p.flecha_linear if p.flecha_linear > 0 else 1.0
        saida.append([_fmt(p.fracao), _fmt(p.flecha_linear * 100, 3), _fmt(p.flecha * 100, 3), _fmt(razao)])
    return saida


def resumo(curva, nome_no: str = "") -> str:
    """O texto de cima: a combinação, o nó, a flecha final linear e não linear e o início da fissuração."""
    fim = curva.pontos[-1]
    fis = curva.fracao_fissuracao
    razao = fim.flecha / fim.flecha_linear if fim.flecha_linear > 0 else 1.0
    onde = f"laje {nome_no} (nó {curva.no})" if nome_no else f"maior flecha do pavimento (nó {curva.no})"
    return (f"{curva.combinacao} • {onde} • flecha imediata: linear {_fmt(fim.flecha_linear * 100)} cm, "
            f"não linear {_fmt(fim.flecha * 100)} cm ({_fmt(razao)}×) • "
            + (f"fissuração a partir de {_fmt(fis * 100, 0)} % da carga" if fis is not None
               else "sem fissuração na quase permanente"))


class GraficoCargaFlecha(QWidget):
    """O gráfico: reta linear tracejada cinza, curva não linear na cor primária com os pontos das etapas e o ponto do
    início da fissuração em vermelho."""

    MARGEM = (58, 18, 18, 42)                 # esquerda, topo, direita, base (px)

    def __init__(self, curva, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("graficoCargaFlecha")
        self.curva = curva
        self.setMinimumSize(520, 340)

    def _area(self) -> QRectF:
        e, t, d, b = self.MARGEM
        return QRectF(e, t, max(self.width() - e - d, 10), max(self.height() - t - b, 10))

    def escala_x(self) -> float:
        """A flecha máxima do eixo (cm), arredondada para cima num passo redondo."""
        m = max(max(p.flecha, p.flecha_linear) for p in self.curva.pontos) * 100
        return passo_redondo(m) * 5 if m > 0 else 1.0

    def paintEvent(self, _evento) -> None:  # noqa: N802 (Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_painel))
        a = self._area()
        xmax = self.escala_x()

        def ponto(flecha_m: float, fracao: float) -> QPointF:
            return QPointF(a.left() + flecha_m * 100 / xmax * a.width(), a.bottom() - fracao * a.height())

        fonte = QFont(self.font())
        fonte.setPointSizeF(9)
        p.setFont(fonte)
        grade = QPen(QColor(CORES.borda), 1)
        texto = QPen(QColor(CORES.texto_secundario))
        for k in range(6):                                   # grade e rótulos
            x = a.left() + k / 5 * a.width()
            y = a.bottom() - k / 5 * a.height()
            p.setPen(grade)
            p.drawLine(QPointF(x, a.top()), QPointF(x, a.bottom()))
            p.drawLine(QPointF(a.left(), y), QPointF(a.right(), y))
            p.setPen(texto)
            p.drawText(QRectF(x - 30, a.bottom() + 4, 60, 16), Qt.AlignmentFlag.AlignCenter, _fmt(xmax * k / 5))
            p.drawText(QRectF(a.left() - 52, y - 8, 46, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       _fmt(k / 5))
        p.drawText(QRectF(a.left(), a.bottom() + 22, a.width(), 16), Qt.AlignmentFlag.AlignCenter, "Flecha (cm)")
        p.save()
        p.translate(12, a.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-a.height() / 2, -8, a.height(), 16), Qt.AlignmentFlag.AlignCenter,
                   "Fração da quase permanente")
        p.restore()
        p.setPen(QPen(QColor(CORES.borda_forte), 1.2))
        p.drawRect(a)
        # linear: tracejada cinza
        pen = QPen(QColor(CORES.texto_secundario), 1.6, Qt.PenStyle.DashLine)
        p.setPen(pen)
        fim = self.curva.pontos[-1]
        p.drawLine(ponto(0.0, 0.0), ponto(fim.flecha_linear, fim.fracao))
        # não linear: cor primária, com as etapas
        cam = QPainterPath(ponto(0.0, 0.0))
        for q in self.curva.pontos[1:]:
            cam.lineTo(ponto(q.flecha, q.fracao))
        p.setPen(QPen(QColor(CORES.petroleo), 2.2))
        p.drawPath(cam)
        p.setBrush(QColor(CORES.petroleo))
        for q in self.curva.pontos[1:]:
            p.drawEllipse(ponto(q.flecha, q.fracao), 2.6, 2.6)
        fis = self.curva.fracao_fissuracao
        if fis is not None:
            q = next(q for q in self.curva.pontos if q.fracao == fis)
            c = ponto(q.flecha, q.fracao)
            p.setPen(QPen(QColor(CORES.vermelho), 1.5))
            p.setBrush(QColor(CORES.vermelho))
            p.drawEllipse(c, 4.0, 4.0)
            p.drawText(QRectF(c.x() + 8, c.y() - 18, 200, 16), Qt.AlignmentFlag.AlignLeft,
                       f"início da fissuração ({_fmt(fis * 100, 0)} %)")
        # legenda
        p.setBrush(Qt.BrushStyle.NoBrush)
        lx, ly = a.right() - 170, a.bottom() - 44
        p.setPen(QPen(QColor(CORES.petroleo), 2.2))
        p.drawLine(QPointF(lx, ly), QPointF(lx + 24, ly))
        p.setPen(QPen(QColor(CORES.texto_secundario), 1.6, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(lx, ly + 18), QPointF(lx + 24, ly + 18))
        p.setPen(QPen(QColor(CORES.texto)))
        p.drawText(QPointF(lx + 30, ly + 4), "não linear (Branson)")
        p.drawText(QPointF(lx + 30, ly + 22), "linear (Ecs·Ic)")
        p.end()


def passo_redondo(v: float) -> float:
    """O menor passo de 1, 2, 2,5 ou 5 × 10ⁿ com 5 passos ≥ `v`."""
    import math
    alvo = v / 5
    n = 10 ** math.floor(math.log10(alvo))
    for k in (1, 2, 2.5, 5, 10):
        if k * n >= alvo:
            return k * n
    return 10 * n


class JanelaCargaFlecha(QDialog):
    """A janela: o resumo em cima, o gráfico à esquerda e a tabela das etapas à direita."""

    def __init__(self, curva, nome_no: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaCargaFlecha")
        self.setWindowTitle("Carga × flecha (linear × não linear)")
        self.curva = curva
        lay = QVBoxLayout(self)
        self.resumo = QLabel(resumo(curva, nome_no))
        self.resumo.setObjectName("resumoCargaFlecha")
        self.resumo.setWordWrap(True)
        lay.addWidget(self.resumo)
        meio = QHBoxLayout()
        self.grafico = GraficoCargaFlecha(curva)
        meio.addWidget(self.grafico, 3)
        self.tabela = QTableWidget()
        self.tabela.setObjectName("tabelaCargaFlecha")
        cab = ["Fração", "Linear (cm)", "Não linear (cm)", "NL / linear"]
        linhas = linhas_da_tabela(curva)
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        self.tabela.setRowCount(len(linhas))
        fis = curva.fracao_fissuracao
        for r, (q, linha) in enumerate(zip(curva.pontos[1:], linhas)):
            for col, txt in enumerate(linha):
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if fis is not None and q.fracao >= fis:
                    it.setForeground(QColor(CORES.vermelho))
                self.tabela.setItem(r, col, it)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        meio.addWidget(self.tabela, 2)
        lay.addLayout(meio)
        # D-821 (incrementos de carga), D-825 e D-827 (aço real das vigas e das lajes)
        nota = QLabel("Grelha não linear por incrementos de carga com o aço real das vigas e das lajes. "
                      "Flecha imediata, sem a fluência. Em vermelho: as etapas já fissuradas.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color: {CORES.texto_secundario};")
        lay.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        lay.addWidget(botoes)
        self.resize(980, 480)


__all__ = ["JanelaCargaFlecha", "GraficoCargaFlecha", "linhas_da_tabela", "resumo", "passo_redondo"]
