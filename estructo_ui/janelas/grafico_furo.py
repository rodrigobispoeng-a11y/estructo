"""P.17f (pedido do Eng. Rodrigo, 22/11/2026 9h40, com referência): entrada gráfica e interativa do boletim do furo.

O gráfico fica ao lado das tabelas em «Dados do furo…» e mostra, como na referência, de cima para baixo a partir da boca:
- colunas de cota (m), profundidade no furo (m) e NSPT (golpes nos 30 cm finais) metro a metro;
- a coluna do solo com as camadas (cor pela família do tipo), o fuste do furo em blocos de 1 m numerados e o fundo;
- a curva do NSPT (pontos laranja) com a escala horizontal em cima, a linha do NA e a cota da profundidade total.

Interação (o gráfico só pede; quem muda as tabelas é a janela, e o OK aplica pelo comando de domínio):
- arrastar um ponto da curva na horizontal muda o N daquele metro (inteiro); clicar na faixa da curva numa profundidade
  sem leitura cria a leitura; botão direito sobre o ponto apaga a leitura;
- arrastar uma fronteira entre camadas, ou a base da última, muda topo e base das camadas vizinhas (passo de 0,05 m);
- arrastar a linha do NA muda a profundidade do NA (passo de 0,05 m).

Desenho do NSPT como na referência: o ponto da curva fica na profundidade z da leitura e o número na linha do metro que
termina nela ([z − 1, z]). Só o desenho: o dado continua na convenção do FundaCalc (`modelo/sondagens.py`).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

# --- geometria do desenho (px da cena; 1 m de profundidade = ESCALA px) ------------------------------------------------
ESCALA = 36.0
X_COTA, X_FURO, X_NSPT0, X_NSPT1 = 58.0, 96.0, 112.0, 160.0
X_SOLO0, X_SOLO1 = 172.0, 462.0
X_FUSTE0, X_FUSTE1 = 192.0, 222.0
X_CURVA0, X_CURVA1 = 250.0, 440.0
X_COTA_L = 492.0
PASSO_FRONTEIRA = 0.05
TOLERANCIA_PX = 7.0

# --- cores (fundo escuro, como a referência) --------------------------------------------------------------------------
FUNDO = "#18202C"
TEXTO = "#C9D1DC"
TEXTO_FRACO = "#8C97A6"
GRADE = "#2C3747"
LARANJA = "#F28C28"
AZUL = "#4A90E2"
CORES_FAMILIA = {"Areia": "#7A6633", "Silte": "#5E5240", "Argila": "#5B3E2B", "Rocha": "#4D535C"}
COR_SEM_TIPO = "#3B4250"


def cor_da_camada(tipo: str | None) -> str:
    for familia, cor in CORES_FAMILIA.items():
        if tipo and tipo.startswith(familia):
            return cor
    return COR_SEM_TIPO


def _br(v: float, casas: int = 2) -> str:
    return f"{v:+.{casas}f}".replace(".", ",") if casas else f"{v:g}".replace(".", ",")


def escala_maxima(valores) -> int:
    """Fim da escala horizontal da curva: 20 golpes ou o maior N arredondado para cima de 10 em 10."""
    maior = max((n for n in valores if n is not None), default=0)
    return max(20, int(math.ceil(maior / 10.0)) * 10)


class GraficoFuro(QGraphicsView):
    """`desenhar(campos, cota_boca)` refaz a cena; os sinais levam o pedido de mudança à janela."""

    nsptDefinido = Signal(float, float)       # z (m), N
    nsptRemovido = Signal(float)              # z (m)
    fronteiraMovida = Signal(int, float)      # k (1 = base da 1ª camada…), profundidade (m)
    naMovido = Signal(float)                  # profundidade (m)

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("graficoFuro")
        self.cena = QGraphicsScene(self)
        self.setScene(self.cena)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QBrush(QColor(FUNDO)))
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.setMouseTracking(True)
        self.setMinimumWidth(560)
        self._pontos: list[tuple[float, float, float]] = []      # (x, y, z) de cada leitura com N
        self._fronteiras: list[tuple[float, int]] = []           # (y, k) das fronteiras arrastáveis
        self._y_na: float | None = None
        self._n_max = 20
        self._arrasto: tuple | None = None
        self._fonte = QFont("Romans")
        self._fonte.setPointSizeF(8.5)
        self._fonte_titulo = QFont("Romans")
        self._fonte_titulo.setPointSizeF(10.5)
        self._fonte_titulo.setBold(True)

    # --- conversões -------------------------------------------------------------------------------------------
    @staticmethod
    def y_de(prof: float) -> float:
        return prof * ESCALA

    @staticmethod
    def prof_de(y: float) -> float:
        return y / ESCALA

    def x_de_n(self, n: float) -> float:
        return X_CURVA0 + (X_CURVA1 - X_CURVA0) * n / self._n_max

    def n_de_x(self, x: float) -> float:
        n = (x - X_CURVA0) / (X_CURVA1 - X_CURVA0) * self._n_max
        return float(min(max(round(n), 0), 99))

    # --- desenho ----------------------------------------------------------------------------------------------
    def _texto(self, texto: str, x: float, y: float, cor: str = TEXTO, alinhar: str = "esq", fonte=None,
               marca: str = "texto"):
        item = self.cena.addSimpleText(texto, fonte or self._fonte)
        item.setBrush(QBrush(QColor(cor)))
        r = item.boundingRect()
        dx = {"esq": 0.0, "centro": -r.width() / 2, "dir": -r.width()}[alinhar]
        item.setPos(x + dx, y - r.height() / 2)
        item.setData(0, marca)
        return item

    def desenhar(self, campos: dict | None, cota_boca: float) -> None:
        rolagem = (self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        self._desenhar(campos, cota_boca)
        self.horizontalScrollBar().setValue(rolagem[0])       # a vista não pula enquanto arrasta
        self.verticalScrollBar().setValue(rolagem[1])

    def _desenhar(self, campos: dict | None, cota_boca: float) -> None:
        self.cena.clear()
        self._pontos, self._fronteiras, self._y_na = [], [], None
        if campos is None:
            self._texto("Corrija os números nas tabelas para ver o furo.", X_SOLO0, 20, TEXTO_FRACO)
            return
        nspt = sorted(((z, n) for z, n in campos["nspt"] if z is not None), key=lambda t: t[0])
        camadas = [c for c in campos["camadas"] if c.topo is not None and c.base is not None]
        na, seco = campos.get("nivel_agua"), campos.get("seco")
        n_max = escala_maxima(n for _z, n in nspt)
        self._n_max = max(n_max, self._n_max) if self._arrasto else n_max   # a escala não foge do cursor no arrasto
        fundo = max([c.base for c in camadas] + [z + 1.0 for z, _n in nspt] + [1.0])
        metros = int(math.ceil(fundo - 1e-9))
        y_fim = self.y_de(metros)
        fino = QPen(QColor(GRADE), 1.0)
        traco = QPen(QColor(TEXTO_FRACO), 1.0)

        # cabeçalho
        y_cab = -62.0
        for texto, x in (("Cota", X_COTA - 22), ("Furo", X_FURO - 6), ("NSPT", (X_NSPT0 + X_NSPT1) / 2),
                         ("Solo", (X_SOLO0 + X_FUSTE0) / 2 + 4), ("Curva NSPT", (X_CURVA0 + X_CURVA1) / 2)):
            self._texto(texto, x, y_cab, TEXTO, "centro")
        for texto, x, dy in (("(m)", X_COTA - 22, 14), ("(m)", X_FURO - 6, 14), ("golpes", (X_NSPT0 + X_NSPT1) / 2, 14),
                             ("30 cm", (X_NSPT0 + X_NSPT1) / 2, 26)):
            self._texto(texto, x, y_cab + dy, TEXTO_FRACO, "centro")
        y_eixo = -12.0
        self.cena.addLine(X_CURVA0, y_eixo, X_CURVA1, y_eixo, traco)
        for k in range(3):
            n = self._n_max * k / 2
            x = self.x_de_n(n)
            self.cena.addLine(x, y_eixo - 3, x, y_eixo + 3, traco)
            self._texto(f"{n:g}", x, y_eixo - 10, TEXTO, "centro")

        # grade metro a metro: cota, profundidade e linhas finas
        self.cena.addLine(X_NSPT0, 0, X_NSPT0, y_fim, fino)
        self.cena.addLine(X_NSPT1, 0, X_NSPT1, y_fim, fino)
        for m in range(metros + 1):
            y = self.y_de(m)
            self._texto(_br(cota_boca - m), X_COTA, y, TEXTO, "dir", marca="cota")
            self.cena.addLine(X_COTA + 4, y, X_FURO - 14, y, traco)
            self._texto(f"{m}", X_FURO, y, TEXTO, "dir", marca="profundidade")
            self.cena.addLine(X_FURO + 2, y, X_NSPT0, y, traco)

        # camadas do solo
        for i, c in enumerate(camadas):
            ret = self.cena.addRect(QRectF(X_SOLO0, self.y_de(c.topo), X_SOLO1 - X_SOLO0,
                                           self.y_de(c.base - c.topo)), QPen(Qt.PenStyle.NoPen),
                                    QBrush(QColor(cor_da_camada(c.tipo))))
            ret.setData(0, "camada")
            ret.setData(2, i)
            ret.setToolTip(" — ".join(t for t in (c.descricao, c.tipo or "não classificado") if t)
                           + f"\n{c.topo:.2f} a {c.base:.2f} m".replace(".", ","))
            ret.setZValue(-2)
        for m in range(1, metros):                                 # linhas de metro sobre o solo, como na referência
            y = self.y_de(m)
            self.cena.addLine(X_SOLO0, y, X_SOLO1, y, QPen(QColor(0, 0, 0, 60), 1.0)).setZValue(-1)
        borda = QPen(QColor("#0E141C"), 1.6)
        for k, c in enumerate(camadas, start=1):                   # fronteiras (arrastáveis)
            y = self.y_de(c.base)
            linha = self.cena.addLine(X_SOLO0, y, X_SOLO1, y, borda)
            linha.setData(0, "fronteira")
            self._fronteiras.append((y, k))

        # boca do furo
        tracejada = QPen(QColor(TEXTO), 1.0, Qt.PenStyle.DashLine)
        self.cena.addLine(X_SOLO0, 0, X_SOLO1 + 16, 0, tracejada)
        self._texto(f"Boca {_br(cota_boca)}", X_SOLO1 + 20, 0, TEXTO, marca="boca")

        # fuste do furo: blocos de 1 m alternados, numerados, contorno azul e o fundo
        prof = fundo
        for m in range(metros):
            topo, base = m, min(m + 1.0, prof)
            if base <= topo:
                break
            claro = m % 2 == 1
            bloco = self.cena.addRect(QRectF(X_FUSTE0, self.y_de(topo), X_FUSTE1 - X_FUSTE0, self.y_de(base - topo)),
                                      QPen(Qt.PenStyle.NoPen), QBrush(QColor("#F4F4F4" if claro else "#0B0B0B")))
            bloco.setData(0, "fuste")
            if base - topo > 0.45:
                self._texto(f"{m + 1}", (X_FUSTE0 + X_FUSTE1) / 2, self.y_de((topo + base) / 2),
                            "#111111" if claro else "#F4F4F4", "centro", marca="metro_fuste")
        contorno = self.cena.addRect(QRectF(X_FUSTE0, 0, X_FUSTE1 - X_FUSTE0, self.y_de(prof)), QPen(QColor(AZUL), 2.0))
        contorno.setData(0, "contorno_fuste")
        r = 6.0
        self.cena.addEllipse(QRectF((X_FUSTE0 + X_FUSTE1) / 2 - r, self.y_de(prof) - r, 2 * r, 2 * r),
                             QPen(QColor("#FFFFFF"), 1.0), QBrush(QColor(AZUL))).setData(0, "fundo_furo")

        # NA
        if na is not None:
            y = self.y_de(na)
            linha = self.cena.addLine(X_SOLO0, y, X_SOLO1 + 16, y, QPen(QColor(AZUL), 2.0, Qt.PenStyle.DashLine))
            linha.setData(0, "na")
            self._texto(f"NA {na:.2f} m".replace(".", ","), X_SOLO1 + 20, y + 10, AZUL, marca="rotulo_na")
            self._y_na = y
        elif seco:
            self._texto("Furo seco", X_SOLO1 + 20, 14, AZUL, marca="rotulo_na")

        # NSPT: número na linha do metro que termina na leitura (como na referência) e a curva
        caminho = QPainterPath()
        primeiro = True
        for z, n in nspt:
            if n is None:
                self._texto("—", (X_NSPT0 + X_NSPT1) / 2, self.y_de(z - 0.5), TEXTO_FRACO, "centro", marca="nspt")
                primeiro = True
                continue
            self._texto(f"{n:g}", (X_NSPT0 + X_NSPT1) / 2, self.y_de(z - 0.5), TEXTO, "centro", marca="nspt")
            p = QPointF(self.x_de_n(n), self.y_de(z))
            if primeiro:
                caminho.moveTo(p)
                primeiro = False
            else:
                caminho.lineTo(p)
            self._pontos.append((p.x(), p.y(), z))
        curva = self.cena.addPath(caminho, QPen(QColor(LARANJA), 2.0))
        curva.setData(0, "curva")
        for x, y, z in self._pontos:
            ponto = self.cena.addEllipse(QRectF(x - 4, y - 4, 8, 8), QPen(QColor(LARANJA), 1.0),
                                         QBrush(QColor(LARANJA)))
            ponto.setData(0, "ponto_nspt")
            ponto.setToolTip(f"z = {z:g} m".replace(".", ","))
            ponto.setZValue(2)

        # profundidade total
        self.cena.addLine(X_COTA_L, 0, X_COTA_L, self.y_de(prof), traco)
        for y in (0.0, self.y_de(prof)):
            self.cena.addLine(X_COTA_L - 8, y, X_COTA_L + 8, y, traco)
        cota = self._texto(f"L = {prof:.2f} m".replace(".", ","), 0, 0, TEXTO, "centro", self._fonte_titulo,
                           marca="profundidade_total")
        cota.setRotation(-90)
        cota.setPos(X_COTA_L + 6, self.y_de(prof) / 2 + cota.boundingRect().width() / 2)
        self._texto(f"Sondagem: {prof:.2f} m a partir da boca".replace(".", ","), (X_SOLO0 + X_SOLO1) / 2,
                    y_fim + 18, TEXTO_FRACO, "centro", marca="legenda")
        familias = sorted({next((f for f in CORES_FAMILIA if c.tipo and c.tipo.startswith(f)), "Não classificado")
                           for c in camadas})
        x = X_SOLO0
        for f in familias:
            self.cena.addRect(QRectF(x, y_fim + 34, 12, 12), QPen(QColor(TEXTO_FRACO), 0.8),
                              QBrush(QColor(CORES_FAMILIA.get(f, COR_SEM_TIPO))))
            item = self._texto(f, x + 16, y_fim + 40, TEXTO_FRACO, marca="legenda")
            x += 26 + item.boundingRect().width()
        self.cena.setSceneRect(self.cena.itemsBoundingRect().adjusted(-12, -12, 12, 12))

    # --- interação --------------------------------------------------------------------------------------------
    def alvo_em(self, p: QPointF) -> tuple | None:
        """O que está sob o ponto da cena: ("ponto", z), ("fronteira", k), ("na",) ou ("curva", z) (faixa sem
        ponto, onde o clique cria a leitura do metro)."""
        for x, y, z in self._pontos:
            if math.hypot(p.x() - x, p.y() - y) <= TOLERANCIA_PX:
                return ("ponto", z)
        if X_SOLO0 <= p.x() <= X_SOLO1 + 16:
            if self._y_na is not None and abs(p.y() - self._y_na) <= TOLERANCIA_PX / 1.5:
                return ("na",)
            for y, k in self._fronteiras:
                if abs(p.y() - y) <= TOLERANCIA_PX / 1.5:
                    return ("fronteira", k)
        if X_CURVA0 - 6 <= p.x() <= X_CURVA1 + 6 and p.y() >= 0:
            return ("curva", float(max(round(self.prof_de(p.y())), 1)))
        return None

    def _passo(self, y: float) -> float:
        return max(round(self.prof_de(y) / PASSO_FRONTEIRA) * PASSO_FRONTEIRA, 0.0)

    def pressionar(self, p: QPointF, direito: bool = False) -> None:
        alvo = self.alvo_em(p)
        if alvo is None:
            return
        if direito:
            if alvo[0] == "ponto":
                self.nsptRemovido.emit(alvo[1])
            return
        if alvo[0] == "curva":
            self.nsptDefinido.emit(alvo[1], self.n_de_x(p.x()))
            alvo = ("ponto", alvo[1])
        self._arrasto = alvo

    def mover(self, p: QPointF) -> None:
        if self._arrasto is None:
            alvo = self.alvo_em(p)
            forma = {"ponto": Qt.CursorShape.SizeHorCursor, "curva": Qt.CursorShape.CrossCursor,
                     "fronteira": Qt.CursorShape.SizeVerCursor, "na": Qt.CursorShape.SizeVerCursor}
            self.viewport().setCursor(forma.get(alvo[0], Qt.CursorShape.ArrowCursor) if alvo
                                      else Qt.CursorShape.ArrowCursor)
            return
        tipo = self._arrasto[0]
        if tipo == "ponto":
            self.nsptDefinido.emit(self._arrasto[1], self.n_de_x(p.x()))
        elif tipo == "fronteira":
            self.fronteiraMovida.emit(self._arrasto[1], self._passo(p.y()))
        elif tipo == "na":
            self.naMovido.emit(self._passo(p.y()))

    def soltar(self) -> None:
        self._arrasto = None

    def mousePressEvent(self, evento) -> None:
        self.pressionar(self.mapToScene(evento.position().toPoint()),
                        evento.button() == Qt.MouseButton.RightButton)

    def mouseMoveEvent(self, evento) -> None:
        self.mover(self.mapToScene(evento.position().toPoint()))

    def mouseReleaseEvent(self, evento) -> None:
        self.soltar()
