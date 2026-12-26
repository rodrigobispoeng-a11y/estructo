"""P.12b9a: seção transversal esquemática e cotada do muro na calculadora (pedido do Eng. Rodrigo de 29/11/2026, RV-845:
«uma seção transversal do muro esquemática, para facilitar a inserção de dados»).

Redesenha a cada dado digitado (`definir`) e destaca a cota ou o elemento do campo em edição (`destacar`). Só pinta o
`fundacoes.muros.esquema.Esquema`, sem cálculo. Cores pelos tokens do tema; cotas em traço oblíquo (NBR 10126).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo.fundacoes.muros.esquema import Esquema
from estructo_ui.janelas.esquema_3d import ComEsquema3D

PASSO_COTA = 17.0          # px entre as linhas de cota
MARGEM = 12.0
SETA_Q = 13.0              # px, comprimento das setas da sobrecarga


class SecaoEsquematicaMuro(ComEsquema3D, QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("secaoEsquematicaMuro")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(360)
        self.esquema: Esquema | None = None
        self.aviso = ""
        self.destaque: str | None = None

    def definir(self, esquema: Esquema | None, aviso: str = "") -> None:
        self.esquema, self.aviso = esquema, aviso
        self.update()

    def destacar(self, chave: str | None) -> None:
        if chave != self.destaque:
            self.destaque = chave
            self.update()

    # ------------------------------------------------------------------------------------------------------ pintura
    def _transformacao(self, e: Esquema):
        x0, y0, x1, y1 = e.caixa
        abaixo = max((c.afastamento for c in e.cotas if c.lado == "abaixo"), default=0.0)
        esq = max((c.afastamento for c in e.cotas if c.lado == "esquerda"), default=0.0)
        acima = max((c.afastamento for c in e.cotas if c.lado == "acima"), default=0.0)
        m_esq, m_dir = MARGEM + esq * PASSO_COTA + 6, MARGEM + 4
        m_sup, m_inf = MARGEM + max(acima * PASSO_COTA, SETA_Q + 14) + 6, MARGEM + abaixo * PASSO_COTA + 8
        w, h = self.width() - m_esq - m_dir, self.height() - m_sup - m_inf
        esc = max(1e-6, min(w / max(x1 - x0, 1e-9), h / max(y1 - y0, 1e-9)))
        ox = m_esq + (w - esc * (x1 - x0)) / 2.0 - esc * x0
        oy = m_sup + (h - esc * (y1 - y0)) / 2.0 + esc * y1
        return lambda x, y: QPointF(ox + esc * x, oy - esc * y)

    def paintEvent(self, _ev) -> None:                     # noqa: N802 (Qt)
        from estructo_ui import tema
        t = tema.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(t["fundo_campo"]))
        p.setPen(QPen(QColor(t["borda"]), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        e = self.esquema
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(7.5, fonte.pointSizeF() - 1.0))
        p.setFont(fonte)
        if e is None:
            p.setPen(QColor(t["texto_secundario"]))
            p.drawText(self.rect().adjusted(8, 8, -8, -8), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.aviso or "Seção indisponível")
            return
        tela = self._transformacao(e)
        poli = lambda pts: QPolygonF([tela(x, y) for x, y in pts])      # noqa: E731
        texto, secundario = QColor(t["texto"]), QColor(t["texto_secundario"])
        realce = QColor(t["petroleo"])
        on = lambda chave: self.destaque == chave                        # noqa: E731

        # solo: aterro e solo à frente, hachura leve sem contorno
        solo = QBrush(QColor(t["texto_desabilitado"]), Qt.BrushStyle.BDiagPattern)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(solo)
        p.drawPolygon(poli(e.aterro))
        if e.frente:
            p.setBrush(QBrush(realce if on("frente") else QColor(t["texto_desabilitado"]), Qt.BrushStyle.BDiagPattern))
            p.drawPolygon(poli(e.frente))
            p.setPen(QPen(realce if on("frente") else secundario, 1.2))
            p.drawLine(tela(*e.frente[-1]), tela(*e.frente[-2]))
        # estacas (cortadas, com a linha de interrupção em zigue-zague)
        for x0, y0, x1, y1 in e.estacas:
            p.setPen(QPen(realce if on("estacas") else texto, 2.0 if on("estacas") else 1.3))
            p.setBrush(QBrush(QColor(t["bloco_estaca"])))
            meio, dz = (x0 + x1) / 2.0, (x1 - x0) * 0.25
            corpo = [(x0, y1), (x0, y0 + dz), (meio - dz, y0), (meio, y0 + dz), (meio + dz, y0), (x1, y0 + dz),
                     (x1, y1)]
            p.drawPolygon(poli(corpo))
        if e.estacas:
            x1e, y0e = e.estacas[-1][2], e.estacas[-1][1]
            p.setPen(realce if on("estacas") else texto)
            q = tela(x1e, y0e / 2.0)
            self._rotulo(p, QRectF(q.x() + 6.0, q.y() - 8.0, 400.0, 16.0), Qt.AlignmentFlag.AlignLeft,
                         e.texto_estacas, t)
        # concreto
        p.setPen(QPen(texto, 1.6))
        p.setBrush(QBrush(QColor(t["bloco_concreto"])))
        p.drawPolygon(poli(e.concreto))
        # terrapleno e sobrecarga
        p.setPen(QPen(realce if on("superficie") else texto, 1.4))
        p.drawLine(tela(*e.superficie[0]), tela(*e.superficie[1]))
        if e.sobrecarga:
            cor = realce if on("q") else QColor(t["ambar"])
            p.setPen(QPen(cor, 1.4))
            p.setBrush(QBrush(cor))
            for x, y in e.sobrecarga:
                b = tela(x, y)
                a = b - QPointF(0.0, SETA_Q)
                p.drawLine(a, b)
                p.drawPolygon(QPolygonF([b, b + QPointF(-3.5, -6.0), b + QPointF(3.5, -6.0)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            fim = tela(*e.sobrecarga[-1]) - QPointF(0.0, SETA_Q + 3.0)
            self._rotulo(p, QRectF(fim.x() - 200.0, fim.y() - 16.0, 206.0, 15.0), Qt.AlignmentFlag.AlignRight,
                         e.texto_q, t)
        # nível d'água
        if e.na:
            cor = realce if on("na") else QColor(t["selecao_vista"])
            p.setPen(QPen(cor, 1.4, Qt.PenStyle.DashLine))
            a, b = tela(*e.na[0]), tela(*e.na[1])
            p.drawLine(a, b)
            m = QPointF(b.x() - 30.0, a.y())
            p.setPen(QPen(cor, 1.2))
            p.drawPolygon(QPolygonF([m, m + QPointF(-5.0, -8.0), m + QPointF(5.0, -8.0)]))
            self._rotulo(p, QRectF(m.x() + 7.0, m.y() - 15.0, 24.0, 14.0), Qt.AlignmentFlag.AlignLeft, "NA", t)
        # cotas
        p.setBrush(Qt.BrushStyle.NoBrush)
        fm = QFontMetricsF(fonte)
        primeiros, ultimo = {}, {}
        for c in e.cotas:                     # a primeira cota de cada linha da corrente pode pôr o texto por fora
            primeiros.setdefault((c.lado, c.afastamento), c)
        for c in e.cotas:
            cor = realce if on(c.chave) else secundario
            largura = 2.0 if on(c.chave) else 1.0
            a, b = tela(*c.a), tela(*c.b)
            if c.lado in ("abaixo", "acima"):
                s = 1.0 if c.lado == "abaixo" else -1.0
                d = QPointF(0.0, s * PASSO_COTA * c.afastamento)
            else:
                s = -1.0 if c.lado == "esquerda" else 1.0
                d = QPointF(s * PASSO_COTA * c.afastamento, 0.0)
            la, lb = a + d, b + d
            p.setPen(QPen(cor, 0.8))
            if c.afastamento > 0:
                ext = QPointF(math.copysign(3.0, d.x()) if d.x() else 0.0, math.copysign(3.0, d.y()) if d.y() else 0.0)
                p.drawLine(a + ext * 0.7, la + ext)
                p.drawLine(b + ext * 0.7, lb + ext)
            p.setPen(QPen(cor, largura))
            p.drawLine(la, lb)
            for q in (la, lb):                                         # traço oblíquo a 45°
                p.drawLine(q + QPointF(-3.0, 3.0), q + QPointF(3.0, -3.0))
            p.setPen(cor)
            if on(c.chave):
                f2 = QFont(fonte)
                f2.setBold(True)
                p.setFont(f2)
            meio = (la + lb) / 2.0
            tw = fm.horizontalAdvance(c.texto)
            if c.lado in ("abaixo", "acima"):
                caixa = QRectF(meio.x() - tw / 2 - 2, meio.y() - fm.height() - 3, tw + 4, fm.height())
                if tw + 6 > abs(lb.x() - la.x()) and c.lado == "acima" and primeiros[(c.lado, c.afastamento)] is c:
                    caixa.moveRight(min(la.x(), lb.x()) - 4.0)     # cota isolada em cima: o texto por fora
                anterior = ultimo.get((c.lado, c.afastamento))
                if anterior is not None and caixa.left() < anterior + 4.0:
                    caixa.moveLeft(anterior + 4.0)             # na corrente, um texto nunca encosta no anterior
                ultimo[(c.lado, c.afastamento)] = caixa.right()
                self._rotulo(p, caixa, Qt.AlignmentFlag.AlignCenter, c.texto, t, cor)
            else:
                p.save()
                p.translate(meio)
                p.rotate(-90.0)
                self._rotulo(p, QRectF(-tw / 2 - 2, -fm.height() - 3, tw + 4, fm.height()),
                             Qt.AlignmentFlag.AlignCenter, c.texto, t, cor)
                p.restore()
            p.setFont(fonte)

    @staticmethod
    def _rotulo(p: QPainter, caixa: QRectF, alinhamento, texto: str, t: dict, cor: QColor | None = None) -> None:
        """Texto com fundo da cor do campo: nunca colado sobre a hachura ou uma linha (regra do escritório)."""
        fm = QFontMetricsF(p.font())
        tw = fm.horizontalAdvance(texto) + 4.0
        r = QRectF(caixa)
        if alinhamento & Qt.AlignmentFlag.AlignRight:
            r.setLeft(r.right() - tw)
        elif alinhamento & Qt.AlignmentFlag.AlignLeft:
            r.setWidth(tw)
        else:
            r = QRectF(caixa.center().x() - tw / 2.0, caixa.top(), tw, caixa.height())
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t["fundo_campo"]))
        p.drawRect(r)
        p.restore()
        if cor is not None:
            p.setPen(cor)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
