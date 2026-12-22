"""CT.2: quadro do bloco no catálogo de enchimentos (pedido do Eng. Rodrigo, 22/12/2026: «mostre um quadro com um esquema
3D do bloco com as dimensões igual ao TQS»). A vista em 3D é desenho próprio; as medidas e as letras são as das telas.

Em cima, o bloco (ou a cubeta) em perspectiva isométrica, em escala e cotado; embaixo, a seção da laje com as letras das
telas de laje: ES, EI, TM, HN e CP na nervurada; bl, tl, H, hf, A e B na treliçada. As medidas vêm de
`enchimentos.esquema_do_item`; aqui só o desenho. Medidas em cm."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from estructo.modelo import enchimentos as en
from estructo_ui.tema import CORES

LARGURA = 380
COS30, SEN30 = math.cos(math.radians(30)), 0.5
MARGEM = 50                      # px em volta do desenho para as cotas
AFASTAMENTO = 18                 # px da aresta à linha de cota
SEM_ESQUEMA = "Sem esquema: as medidas do catálogo são incoerentes."


def _cm(v: float) -> str:
    return f"{v * 100:.4g}".replace(".", ",")


def projetar(x: float, y: float, z: float) -> tuple[float, float]:
    """Isométrica (y da tela para baixo): x para a direita e para baixo, y para a esquerda e para baixo, z para cima."""
    return (x - y) * COS30, (x + y) * SEN30 - z


def faces_do_bloco(q: en.EsquemaDoItem) -> list[tuple[str, list[tuple[float, float, float]]]]:
    """Faces à vista, de trás para a frente: (tom, vértices). Bloco centrado na origem, apoiado em z = 0."""
    xi, xs, yi, ys, h, a = q.x_inferior / 2, q.x_superior / 2, q.y_inferior / 2, q.y_superior / 2, q.altura, q.encaixe
    if q.calha > 0:              # CT.3: em cima das abas das duas pontas passa a nervura transversal
        a = q.altura_aba
        abas = [("topo", [(s * xs, -yi, a), (s * xi, -yi, a), (s * xi, yi, a), (s * xs, yi, a)]) for s in (-1, 1)]
        return [*abas, ("lado", [(-xi, yi, 0), (xi, yi, 0), (xi, yi, a), (-xi, yi, a)]),
                ("ponta", [(xi, -yi, 0), (xi, yi, 0), (xi, yi, a), (xi, -yi, a)]),
                ("topo", [(-xs, -ys, h), (xs, -ys, h), (xs, ys, h), (-xs, ys, h)]),
                ("lado", [(-xs, ys, a), (xs, ys, a), (xs, ys, h), (-xs, ys, h)]),
                ("ponta", [(xs, -ys, a), (xs, ys, a), (xs, ys, h), (xs, -ys, h)])]
    topo = ("topo", [(-xs, -ys, h), (xs, -ys, h), (xs, ys, h), (-xs, ys, h)])
    if a > 0:                    # encaixe: a parte de baixo, mais estreita, fica atrás da de cima
        lados = [("lado", [(-xi, yi, 0), (xi, yi, 0), (xi, yi, a), (-xi, yi, a)]),
                 ("lado", [(-xs, ys, a), (xs, ys, a), (xs, ys, h), (-xs, ys, h)])]
        ponta = [(xi, -yi, 0), (xi, yi, 0), (xi, yi, a), (xi, ys, a), (xi, ys, h), (xi, -ys, h), (xi, -ys, a),
                 (xi, -yi, a)]
    else:
        lados = [("lado", [(-xi, yi, 0), (xi, yi, 0), (xs, ys, h), (-xs, ys, h)])]
        ponta = [(xi, -yi, 0), (xi, yi, 0), (xs, ys, h), (xs, -ys, h)]
    # as faces de trás só aparecem na fôrma muito inclinada
    atras = [] if a > 0 else [("lado", [(-xi, -yi, 0), (xi, -yi, 0), (xs, -ys, h), (-xs, -ys, h)]),
                              ("ponta", [(-xi, -yi, 0), (-xi, yi, 0), (-xs, ys, h), (-xs, -ys, h)])]
    return [*atras, topo, *lados, ("ponta", ponta)]


def cotas_do_bloco(q: en.EsquemaDoItem) -> list[tuple]:
    """(valor em m, ponto 1, ponto 2, sentido do afastamento), pontos e sentido em 3D. Embaixo, à frente; em cima, atrás,
    só na direção em que a medida de cima é outra."""
    xi, xs, yi, ys, h = q.x_inferior / 2, q.x_superior / 2, q.y_inferior / 2, q.y_superior / 2, q.altura
    frente_y, frente_x = max(yi, ys), max(xi, xs)
    cotas = [(q.x_inferior, (-xi, frente_y, 0), (xi, frente_y, 0), (0, 1, 0)),
             (q.y_inferior, (frente_x, yi, 0), (frente_x, -yi, 0), (1, 0, 0)),
             (q.altura, (-frente_x, frente_y, 0), (-frente_x, frente_y, h), (-1, 1, 0))]
    if abs(xs - xi) > en.TOL:
        cotas.append((q.x_superior, (-xs, -ys, h), (xs, -ys, h), (0, -1, 0)))
    if abs(ys - yi) > en.TOL:
        cotas.append((q.y_superior, (-xs, ys, h), (-xs, -ys, h), (-1, 0, 0)))
    if q.calha > 0:
        cotas.append((q.calha, (xs, -yi, q.altura_aba), (xi, -yi, q.altura_aba), (0, -1, 0)))
    return cotas


def _cota(p: QPainter, a: QPointF, b: QPointF, sentido: QPointF, texto: str, afastamento: float = AFASTAMENTO) -> None:
    """Cota de `a` a `b` afastada em `sentido` (unitário, px): linhas de chamada, linha com traços e o texto por fora."""
    d = sentido * afastamento
    p.setPen(QPen(QColor(CORES.petroleo), 1.0))
    a1, b1 = a + d, b + d
    for i, j in ((a, a1), (b, b1)):
        p.drawLine(i + sentido * 3, j + sentido * 4)
    p.drawLine(a1, b1)
    for c in (a1, b1):
        p.drawLine(c + QPointF(-3, 3), c + QPointF(3, -3))
    p.setPen(QColor(CORES.texto))
    m = p.fontMetrics()
    w, h = m.horizontalAdvance(texto) + 2, m.height()
    # o texto encosta por fora da linha: metade da caixa na direção do afastamento
    folga = 6 + abs(sentido.x()) * w / 2 + abs(sentido.y()) * h / 2
    c = (a1 + b1) / 2 + sentido * folga
    p.drawText(QRectF(c.x() - w / 2, c.y() - h / 2, w, h), Qt.AlignmentFlag.AlignCenter, texto)


class _Desenho(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.q: en.EsquemaDoItem | None = None
        self.capa = 0.0
        self.trelicada = False
        self.altura_vigota = 0.0

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        if self.q is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        meio = self.height() * 0.60
        self._bloco(p, QRectF(0, 0, self.width(), meio))
        self._secao(p, QRectF(0, meio, self.width(), self.height() - meio))
        p.end()

    # --- bloco em 3D -----------------------------------------------------------------------------------------------
    def _bloco(self, p: QPainter, area: QRectF) -> None:
        q = self.q
        faces = faces_do_bloco(q)
        planos = [projetar(*v) for _t, f in faces for v in f]
        x0, x1 = min(x for x, _ in planos), max(x for x, _ in planos)
        y0, y1 = min(y for _, y in planos), max(y for _, y in planos)
        util = area.adjusted(MARGEM, MARGEM * 0.8, -MARGEM, -MARGEM * 0.8)
        k = max(min(util.width() / (x1 - x0), util.height() / (y1 - y0)), 0.0)
        cx, cy = util.center().x() - k * (x0 + x1) / 2, util.center().y() - k * (y0 + y1) / 2

        def tela(v) -> QPointF:
            x, y = projetar(*v)
            return QPointF(cx + k * x, cy + k * y)
        base = QColor(CORES.no_corte)
        tons = {"topo": base.lighter(108), "lado": base, "ponta": base.darker(112)}
        for tom, vertices in faces:
            p.setPen(QPen(QColor(CORES.texto), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.setBrush(tons[tom])
            p.drawPolygon(QPolygonF([tela(v) for v in vertices]))
        for valor, a, b, sentido in cotas_do_bloco(q):
            dx, dy = projetar(*sentido)
            n = math.hypot(dx, dy)
            _cota(p, tela(a), tela(b), QPointF(dx / n, dy / n), _cm(valor))

    # --- seção da laje ---------------------------------------------------------------------------------------------
    def _secao(self, p: QPainter, area: QRectF) -> None:
        """Um bloco entre duas nervuras, em escala, com a capa em cima."""
        d, h, capa = self.q.horizontal, self.q.altura, self.capa
        meia = d.intereixo * 0.78                               # meia largura desenhada, a partir do eixo do bloco
        util = area.adjusted(72, MARGEM * 0.8, -72, -MARGEM * 0.8)      # 72 px: «HN 32,5»
        k = max(min(util.width() / (2 * meia), util.height() / (h + capa)), 0.0)
        cx, y0 = util.center().x(), util.center().y() + k * (h + capa) / 2

        def t(x: float, z: float) -> QPointF:
            return QPointF(cx + k * x, y0 - k * z)
        texto = QColor(CORES.texto)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CORES.no_corte))
        p.drawRect(QRectF(t(-meia, h + capa), t(meia, 0)))
        # os vazios: o do meio inteiro e o começo dos vizinhos
        p.save()
        p.setClipRect(QRectF(t(-meia, h + capa), t(meia, 0)).adjusted(-1, -1, 1, 1))
        i, s, a = (d.intereixo - d.inferior) / 2, (d.intereixo - d.superior) / 2, self.q.encaixe
        perfil = [(-i, 0), (i, 0), (i, a), (s, a), (s, h), (-s, h), (-s, a), (-i, a)] if a > 0 else \
            [(-i, 0), (i, 0), (s, h), (-s, h)]
        for e in (-d.intereixo, 0.0, d.intereixo):
            pol = QPolygonF([t(e + x, z) for x, z in perfil])
            p.setPen(QPen(texto, 1.4))
            p.setBrush(QColor(CORES.fundo_vista))
            p.drawPolygon(pol)
            if self.trelicada:
                p.setBrush(QBrush(QColor(CORES.texto_secundario), Qt.BrushStyle.BDiagPattern))
                p.drawPolygon(pol)
        base = d.inferior                                       # treliçada: a base da vigota (B)
        if self.trelicada and self.altura_vigota > 0:
            p.setBrush(QColor(CORES.texto_secundario))
            for e in (-d.intereixo / 2, d.intereixo / 2):
                p.drawRect(QRectF(t(e - base / 2, min(self.altura_vigota, h)), t(e + base / 2, 0)))
        p.restore()
        p.setPen(QPen(texto, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(t(-meia, h + capa), t(meia, h + capa))
        cima, baixo, esq, dir_ = QPointF(0, -1), QPointF(0, 1), QPointF(-1, 0), QPointF(1, 0)
        e, topo = d.intereixo / 2, h + capa
        if self.trelicada:
            _cota(p, t(-s, topo), t(s, topo), cima, f"tl {_cm(2 * s)}", 10)
            _cota(p, t(e - d.superior / 2, topo), t(e + d.superior / 2, topo), cima, f"bl {_cm(d.superior)}", 10)
            _cota(p, t(e - base / 2, 0), t(e + base / 2, 0), baixo, f"B {_cm(base)}", 10)
            _cota(p, t(-meia, 0), t(-meia, topo), esq, f"H {_cm(topo)}", 8)
            if 0 < self.altura_vigota <= h:
                _cota(p, t(meia, 0), t(meia, self.altura_vigota), dir_, f"A {_cm(self.altura_vigota)}", 8)
        else:
            _cota(p, t(-e - d.superior / 2, topo), t(-e + d.superior / 2, topo), cima, f"ES {_cm(d.superior)}", 10)
            _cota(p, t(-e - d.inferior / 2, 0), t(-e + d.inferior / 2, 0), baixo, f"EI {_cm(d.inferior)}", 10)
            m = d.medio / 2
            _cota(p, t(-m, h / 2), t(m, h / 2), cima, "", 0)
            rotulo, c, fm = f"TM {_cm(d.medio)}", t(0, h / 2), p.fontMetrics()
            w, alto = fm.horizontalAdvance(rotulo) + 8, fm.capHeight() + 4      # sobre a linha: na fôrma baixa não
            caixa = QRectF(c.x() - w / 2, c.y() - alto / 2, w, alto)            # cabe acima dela
            p.fillRect(caixa, QColor(CORES.fundo_vista))
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, rotulo)
            _cota(p, t(-meia, 0), t(-meia, h), esq, f"HN {_cm(h)}", 8)
        if capa > 0:
            _cota(p, t(meia, h), t(meia, topo), dir_, f"{'hf' if self.trelicada else 'CP'} {_cm(capa)}", 8)


class QuadroEnchimento(QWidget):
    """O quadro ao lado da lista: título, desenho e a tabela das medidas por direção."""

    def __init__(self, altura_vigota: float = 0.03, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("quadroEnchimento")
        self.setFixedWidth(LARGURA)
        self.altura_vigota = altura_vigota
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(8, 0, 0, 0)
        self.titulo = QLabel("")
        self.titulo.setStyleSheet("font-weight: 600;")
        self.titulo.setWordWrap(True)
        self.desenho = _Desenho()
        self.medidas = QLabel("")
        self.medidas.setWordWrap(True)
        caixa.addWidget(self.titulo)
        caixa.addWidget(self.desenho, 1)
        caixa.addWidget(self.medidas)

    def mostrar(self, item: en.ItemEnchimento | None, capa: float) -> None:
        q = en.esquema_do_item(item, self.altura_vigota) if item is not None else None
        d = self.desenho
        d.q, d.capa, d.altura_vigota = q, capa, self.altura_vigota
        d.trelicada = item is not None and item.tipo_laje == "Treliçada"
        nome = "" if item is None else item.nome
        if item is not None and not nome.casefold().startswith(item.fabricante.casefold()):
            nome = f"{item.fabricante} {nome}"                  # «Atex 600…» já diz o fabricante
        self.titulo.setText(f"{nome} (medidas em cm)" if nome else "")
        self.medidas.setText("" if item is None else SEM_ESQUEMA if q is None else self._texto(q, d.trelicada))
        d.update()

    @staticmethod
    def _texto(q: en.EsquemaDoItem, trelicada: bool) -> str:
        h, v = q.horizontal, q.vertical
        if trelicada:
            texto = f"Intereixo das vigotas {_cm(h.intereixo)} cm; comprimento do bloco {_cm(q.x_superior)} cm."
            if q.calha > 0:
                texto += (f" Calha transversal de {_cm(q.calha)} cm em cada ponta: nervura transversal de "
                          f"{_cm(2 * q.calha)} cm a cada {_cm(q.x_inferior)} cm.")
            return texto
        linhas = "".join(
            f"<tr><td>{nome}</td><td align='right'>{_cm(getattr(h, c))}</td>"
            f"<td align='right'>{_cm(getattr(v, c)) if v else ''}</td></tr>"
            for nome, c in (("TM, tamanho médio", "medio"), ("ES, espaçamento superior", "superior"),
                            ("EI, espaçamento inferior", "inferior"), ("Intereixo", "intereixo")))
        return ("<table cellspacing='0' cellpadding='2'><tr><td>Medidas (cm)</td><td align='right'>Horizontal</td>"
                f"<td align='right'>&nbsp;&nbsp;Vertical</td></tr>{linhas}</table>")
