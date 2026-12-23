"""P.12f: esquema em 3D cotado das calculadoras, no padrão do quadro do bloco de enchimento (CT.2, pedido do Eng. Rodrigo
de 23/12/2026: «adicione um esquema 3D com as dimensões, no mesmo padrão do que foi feito para o editor de blocos de
enchimentos de lajes» e «faça o mesmo para outras calculadoras»).

A cena (`Cena`) é uma lista de peças de trás para a frente, com as cotas em 3D; quem a monta para cada calculadora é
`cenas_calculadoras`. Vista isométrica fixa, em escala, sem conta de engenharia. Também mora aqui a cota do CT.2, que o
catálogo de enchimentos usa."""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

P2 = tuple[float, float]
P3 = tuple[float, float, float]

COS30, SEN30 = math.cos(math.radians(30)), 0.5
AFASTAMENTO = 18                 # px da aresta à linha de cota
MARGEM_X, MARGEM_Y = 66.0, 44.0  # px em volta do desenho para as cotas
PASSO_NIVEL = 34               # px entre a cota de dentro e a de fora
# claridade de cada direção de face, como no CT.2: em cima, de frente (y) e de ponta (x)
CLARO_Z, CLARO_Y, CLARO_X = 1.08, 1.0, 0.89


def projetar(x: float, y: float, z: float) -> P2:
    """Isométrica (y da tela para baixo): x para a direita e para baixo, y para a esquerda e para baixo, z para cima.
    O observador está em (1, 1, 1): vê o topo e as faces de +x e +y."""
    return (x - y) * COS30, (x + y) * SEN30 - z


def cota(p: QPainter, a: QPointF, b: QPointF, sentido: QPointF, texto: str, afastamento: float = AFASTAMENTO,
         fundo: str = "") -> None:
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
    caixa = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
    if fundo:                                         # a chamada da cota de fora não risca o texto
        p.fillRect(caixa.adjusted(0, 2, 0, -2), QColor(fundo))
    p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)


# --- a cena ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Face:
    contornos: tuple[tuple[P3, ...], ...]      # o de fora e os vazios
    cor: str                                   # campo de `CORES` ou «#rrggbb»
    claro: float = 1.0
    borda: bool = True


@dataclass(frozen=True)
class Cota3D:
    texto: str
    a: P3
    b: P3
    sentido: P3                                # para onde a linha se afasta da peça
    nivel: int = 1                             # 2 = por fora de outra cota do mesmo lado


@dataclass(frozen=True)
class Linha3D:
    a: P3
    b: P3
    cor: str
    tracejada: bool = False
    grossura: float = 1.6


@dataclass(frozen=True)
class Ponto3D:
    p: P3
    diametro: float
    cor: str


@dataclass(frozen=True)
class Texto3D:
    p: P3
    texto: str
    lado: int = 0                              # -1 à esquerda do ponto, 0 centrado, 1 à direita


@dataclass
class Cena:
    pecas: list[Face | Linha3D | Ponto3D] = field(default_factory=list)     # de trás para a frente
    cotas: list[Cota3D] = field(default_factory=list)
    textos: list[Texto3D] = field(default_factory=list)

    def pontos(self) -> list[P3]:
        saida: list[P3] = []
        for x in self.pecas:
            saida += [v for c in x.contornos for v in c] if isinstance(x, Face) else \
                [x.a, x.b] if isinstance(x, Linha3D) else [x.p]
        return saida


def _area(c: Sequence[P2]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, [*c[1:], c[0]], strict=True)) / 2


def redondo(c: Sequence[P2]) -> bool:
    """Contorno de um círculo (muitos lados, todos à mesma distância do centro): sem aresta entre as faces."""
    if len(c) < 24:
        return False
    cx, cy = sum(x for x, _ in c) / len(c), sum(y for _, y in c) / len(c)
    raios = [math.hypot(x - cx, y - cy) for x, y in c]
    return max(raios) - min(raios) < 1e-3 * max(raios)


def _claridade(n: P3) -> float:
    s = sum(v * v for v in n) or 1.0
    return (CLARO_X * n[0] ** 2 + CLARO_Y * n[1] ** 2 + CLARO_Z * n[2] ** 2) / s


def _de_tras_para_a_frente(lados: list[tuple[P2, P2]]) -> list[tuple[P2, P2]]:
    """Ordena os lados à vista de um contorno sem cruzamentos: quem está atrás, na direção (1, 1), sai antes. Compara
    dois a dois no trecho em que um esconde o outro (o centro da face engana com lados de comprimentos diferentes)."""
    def atras(m, n) -> bool:
        """`m` precisa sair antes de `n`."""
        wm, wn = sorted(u - v for u, v in m), sorted(u - v for u, v in n)
        i, s = max(wm[0], wn[0]), min(wm[1], wn[1])
        if s - i <= 1e-9:
            return False
        w = (i + s) / 2

        def fundo(lado) -> float:
            (u0, v0), (u1, v1) = lado
            t = (w - (u0 - v0)) / ((u1 - v1) - (u0 - v0))
            return u0 + v0 + t * (u1 + v1 - u0 - v0)
        return fundo(m) < fundo(n) - 1e-9
    resto, saida = list(lados), []
    while resto:
        k = next((k for k, n in enumerate(resto) if not any(atras(m, n) for m in resto if m is not n)), 0)
        saida.append(resto.pop(k))
    return saida


def prisma(contorno: Sequence[P2], t0: float, t1: float, eixo: str = "z", cor: str = "no_corte",
           furos: Sequence[Sequence[P2]] = ()) -> list[Face]:
    """Faces à vista do contorno levado de `t0` a `t1` ao longo do `eixo`. O contorno está nos outros dois eixos, na
    ordem x, y, z: (x, y) no eixo z, (x, z) no y e (y, z) no x."""
    def em3d(p: P2, t: float) -> P3:
        u, v = p
        return (u, v, t) if eixo == "z" else (u, t, v) if eixo == "y" else (t, u, v)
    fora = list(contorno) if _area(contorno) > 0 else list(contorno)[::-1]
    dentro = [list(f) if _area(f) < 0 else list(f)[::-1] for f in furos]
    lados = []
    lisos: list[Face] = []
    for c in (fora, *dentro):
        a_vista = [(a, b) for a, b in zip(c, [*c[1:], c[0]], strict=True) if (b[1] - a[1]) - (b[0] - a[0]) > 1e-9]
        if c is fora and redondo(c):                       # a metade à vista é uma face só
            i = next(i for i, lado in enumerate(a_vista) if a_vista[i - 1][1] != lado[0])
            arco = [a_vista[i][0], *(b for _a, b in a_vista[i:] + a_vista[:i])]
            lisos.append(Face((tuple(em3d(q, t0) for q in arco) + tuple(em3d(q, t1) for q in arco[::-1]),), cor, 0.95))
        else:
            lados += a_vista
    faces = lisos
    for a, b in _de_tras_para_a_frente(lados):
        claro = _claridade(em3d((b[1] - a[1], a[0] - b[0]), 0.0))
        faces.append(Face(((em3d(a, t0), em3d(b, t0), em3d(b, t1), em3d(a, t1)),), cor, claro))
    tampa = _claridade(tuple(em3d((0.0, 0.0), 1.0)))
    faces.append(Face(tuple(tuple(em3d(q, t1) for q in c) for c in (fora, *dentro)), cor, tampa))
    return faces


def tronco(base: tuple[float, float], topo: tuple[float, float], z0: float, z1: float, cor: str = "no_corte") -> list[Face]:
    """Tronco de pirâmide retangular centrado na origem: as quatro faces inclinadas à vista e o topo."""
    (a, b), (c, d) = (base[0] / 2, base[1] / 2), (topo[0] / 2, topo[1] / 2)
    h = z1 - z0
    faces = []
    for sx, sy in ((-1, 0), (0, -1), (0, 1), (1, 0)):                       # as de trás antes
        n = (sx * h, 0.0, a - c) if sx else (0.0, sy * h, b - d)
        if sum(n) <= 1e-9:
            continue
        v = [(sx * a, -b, z0), (sx * a, b, z0), (sx * c, d, z1), (sx * c, -d, z1)] if sx else \
            [(-a, sy * b, z0), (a, sy * b, z0), (c, sy * d, z1), (-c, sy * d, z1)]
        faces.append(Face((tuple(v),), cor, _claridade(n)))
    faces.append(Face((((-c, -d, z1), (c, -d, z1), (c, d, z1), (-c, d, z1)),), cor, CLARO_Z))
    return faces


def circulo(x: float, y: float, r: float, n: int = 48) -> list[P2]:
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


class ComEsquema3D:
    """Figura plana que avisa o esquema em 3D quando se redesenha: os campos mudam uma vez, as duas acompanham."""

    espelho: QWidget | None = None

    def update(self, *args) -> None:
        super().update(*args)
        if self.espelho is not None:
            self.espelho.update()


# --- a tela ------------------------------------------------------------------------------------------------------------
class Esquema3D(QWidget):
    """A vista em 3D. `montar` devolve a cena dos campos atuais (None = sem figura); é chamada a cada pintura, então
    acompanha a digitação sem esperar o Calcular."""

    def __init__(self, montar: Callable[[], Cena | None], pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("esquema3D")
        self.setMinimumSize(280, 250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.montar = montar

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_campo))
        cena = self.montar()
        if cena is None or not cena.pecas:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect().adjusted(12, 12, -12, -12), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       "Informe os dados para ver a figura")
            p.end()
            return
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(self.font().pointSizeF() - 0.5, 7.5))
        p.setFont(fonte)
        planos = [projetar(*v) for v in cena.pontos()]
        x0, x1 = min(x for x, _ in planos), max(x for x, _ in planos)
        y0, y1 = min(y for _, y in planos), max(y for _, y in planos)
        nivel = max((c.nivel for c in cena.cotas), default=1) - 1
        folga = 0.6 * PASSO_NIVEL * nivel
        util = QRectF(self.rect()).adjusted(MARGEM_X + folga, MARGEM_Y + folga, -MARGEM_X - folga, -MARGEM_Y - folga)
        k = max(min(util.width() / max(x1 - x0, 1e-9), util.height() / max(y1 - y0, 1e-9)), 1e-6)
        cx, cy = util.center().x() - k * (x0 + x1) / 2, util.center().y() - k * (y0 + y1) / 2

        def tela(v: P3) -> QPointF:
            x, y = projetar(*v)
            return QPointF(cx + k * x, cy + k * y)
        for peca in cena.pecas:
            self._peca(p, peca, tela, k)
        for c in cena.cotas:
            dx, dy = projetar(*c.sentido)
            n = math.hypot(dx, dy)
            cota(p, tela(c.a), tela(c.b), QPointF(dx / n, dy / n), c.texto, AFASTAMENTO + PASSO_NIVEL * (c.nivel - 1),
                 CORES.fundo_campo)
        p.setPen(QColor(CORES.texto))
        for t in cena.textos:
            q, w = tela(t.p), p.fontMetrics().horizontalAdvance(t.texto) + 4
            x = q.x() + (6 if t.lado > 0 else -w - 6 if t.lado < 0 else -w / 2)
            p.drawText(QRectF(x, q.y() - 9, w, 18), Qt.AlignmentFlag.AlignCenter, t.texto)
        p.end()

    @staticmethod
    def _cor(nome: str, claro: float = 1.0) -> QColor:
        c = QColor(nome if nome.startswith("#") else getattr(CORES, nome))
        return QColor(*(min(round(v * claro), 255) for v in (c.red(), c.green(), c.blue())))

    def _peca(self, p: QPainter, x, tela, k: float) -> None:
        redonda = (Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        if isinstance(x, Linha3D):
            estilo = Qt.PenStyle.DashLine if x.tracejada else Qt.PenStyle.SolidLine
            p.setPen(QPen(self._cor(x.cor), x.grossura, estilo, *redonda))
            p.drawLine(tela(x.a), tela(x.b))
            return
        if isinstance(x, Ponto3D):
            r = max(x.diametro * k / 2, 2.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._cor(x.cor))
            p.drawEllipse(tela(x.p), r, r)
            return
        caminho = QPainterPath()                           # par ou ímpar: os vazios ficam abertos
        for c in x.contornos:
            caminho.addPolygon(QPolygonF([tela(v) for v in c]))
            caminho.closeSubpath()
        p.setPen(QPen(QColor(CORES.texto), 1.4, Qt.PenStyle.SolidLine, *redonda) if x.borda else Qt.PenStyle.NoPen)
        p.setBrush(self._cor(x.cor, x.claro))
        p.drawPath(caminho)


def _estilo_dos_botoes() -> str:
    return (f"QPushButton#botaoEsquema {{ background: {CORES.fundo_campo}; color: {CORES.texto}; padding: 4px 14px; "
            f"border: 1px solid {CORES.borda_forte}; border-radius: 4px; }}"
            f"QPushButton#botaoEsquema:hover {{ border-color: {CORES.petroleo}; }}"
            f"QPushButton#botaoEsquema:checked {{ background: {CORES.petroleo}; color: #FFFFFF; "
            f"border-color: {CORES.petroleo}; }}")


class QuadroEsquema(QWidget):
    """O esquema em 3D e a figura plana (`plana`) da calculadora. `juntos`: o 3D em cima e a plana embaixo, como no
    CT.2, onde há altura; senão, dois botões trocam de uma para a outra (na coluna dos campos, as duas empilhadas
    empurrariam os dados para fora da tela). A plana é um `ComEsquema3D`: o 3D se redesenha com ela."""

    def __init__(self, plana: QWidget, montar: Callable[[], Cena | None], nome_plana: str, juntos: bool = False,
                 abrir_3d: bool = True) -> None:
        super().__init__()
        self.setObjectName("quadroEsquema")
        self.plana = plana
        self.esquema = Esquema3D(montar)
        plana.espelho = self.esquema
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(4)
        self.pilha: QStackedWidget | None = None
        self.botoes: tuple[QPushButton, ...] = ()
        if juntos:
            caixa.addWidget(self.esquema, 1)
            caixa.addWidget(plana, 1)
            return
        linha = QHBoxLayout()
        linha.setSpacing(6)
        self.grupo = QButtonGroup(self)
        pintar(self, _estilo_dos_botoes)
        self.botoes = (QPushButton("3D"), QPushButton(nome_plana))
        for k, b in enumerate(self.botoes):
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.setObjectName("botaoEsquema")
            self.grupo.addButton(b, k)
            linha.addWidget(b)
        linha.addStretch(1)
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.esquema)
        self.pilha.addWidget(plana)
        self.grupo.idToggled.connect(lambda k, ligado: self.pilha.setCurrentIndex(k) if ligado else None)
        self.botoes[0 if abrir_3d else 1].setChecked(True)
        caixa.addLayout(linha)
        caixa.addWidget(self.pilha, 1)
