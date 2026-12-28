"""O desenho das cargas nas barras e em planos sobre a estrutura 3D (MET.35): blocos com setas, setas, giros e painéis, na cor do caso."""
from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPolygonF

from estructo.aplicacoes import cargas_em_3d as c3d
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho import quadro as qd

ALTURA_PX = 34.0                 # do maior bloco à vista
MENOR_PX = 9.0
SETA_PX = 40.0
MUITOS_PESOS = 120               # daí em diante o bloco do peso próprio só tem as setas das pontas, para a tela seguir a mão
PASSO_PX = 24.0                  # entre as setas do bloco
DE_TOPO = 0.15                   # a carga quase na linha de visada não tem seta: sai só o valor
PESO_PROPRIO, PERMANENTE, VARIAVEL = "#546E7A", "#6A4C93", "#C62828"
DO_USUARIO = ("#1565C0", "#B25E00", "#2E7D32", "#AD1457", "#00838F")


def cor_do_caso(chave: str, ordem) -> QColor:
    """`ordem`: as chaves dos casos do usuário, que tomam as cores na ordem em que foram criados."""
    if chave in ordem:
        return QColor(DO_USUARIO[ordem.index(chave) % len(DO_USUARIO)])
    if chave == c3d.CASO_PP[1]:
        return QColor(PESO_PROPRIO)
    return QColor(PERMANENTE if chave.startswith("Permanente") else VARIAVEL)


class Pintor:
    """Uma pintura das cargas; guarda em `alvos` o que o clique pega: [(contorno, de, id, índice)]."""

    def __init__(self, quadro, p, figuras, casos_do_usuario=(), escolhida=None, rotulos: bool = True) -> None:
        self.quadro, self.p, self.figuras, self.ordem, self.escolhida, self.rotulos = quadro, p, figuras, tuple(casos_do_usuario), escolhida, rotulos
        self.alvos, self.textos, self.pesos = [], [], []
        self.so_pesos = all(f.indice == c3d.PESO_PROPRIO for f in figuras)             # à vista sozinho, o valor ganha do nome da peça
        self.leve = sum(f.indice == c3d.PESO_PROPRIO for f in figuras) > MUITOS_PESOS
        self.pilha: dict[tuple, list] = {}                # reta e sentido → [(início, fim, altura em px)] dos blocos já postos
        self.direita, self.cima, _longe = quadro.camera.base()
        self.maior = max((abs(w) for f in figuras if f.forma == c3d.BLOCO for _q, w in f.linha), default=1.0) or 1.0

    def pintar(self) -> list:
        ordem = {c3d.PAINEL: 0, c3d.BLOCO: 1, c3d.SETA: 2, c3d.GIRO: 3}
        for f in sorted(self.figuras, key=lambda f: (ordem[f.forma], f.indice != c3d.PESO_PROPRIO)):         # o peso próprio, junto da peça
            escolhida = (f.de, f.id) == self.escolhida and f.indice != c3d.PESO_PROPRIO
            cor = QColor(CORES.selecao_vista) if escolhida else cor_do_caso(f.caso, self.ordem)
            {c3d.PAINEL: self._painel, c3d.BLOCO: self._bloco, c3d.SETA: self._seta, c3d.GIRO: self._giro}[f.forma](f, cor, escolhida)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        self._escrever(sorted(self.textos, key=lambda x: not x[3]))                                # por cima de todos os blocos
        return self.alvos

    def escrever_pesos(self) -> None:
        """Depois dos nomes das peças: o valor do peso próprio só ocupa o lugar que sobra."""
        self._escrever(self.pesos)

    def _escrever(self, textos) -> None:
        for lugares, texto, cor, sempre in textos:
            for k, onde in enumerate(lugares):
                if self.quadro._texto(self.p, onde, texto, cor, True, sempre=sempre and k == len(lugares) - 1):  # noqa: SLF001
                    break

    # --- peças do desenho ---------------------------------------------------------------------------------------------
    def _na_tela(self, direcao) -> tuple[float, float]:
        return sum(a * b for a, b in zip(direcao, self.direita)), -sum(a * b for a, b in zip(direcao, self.cima))

    def _texto(self, lugares, texto: str, cor: QColor, escolhida: bool, sempre: bool | None = None) -> None:
        """`lugares`: um ponto, ou vários em ordem de preferência. `sempre`: escreve mesmo sobre outro texto."""
        if texto and (escolhida or self.rotulos):
            escura = QColor(CORES.petroleo) if escolhida else cor
            self.textos.append(([lugares] if isinstance(lugares, QPointF) else lugares, texto, escura, escolhida if sempre is None else sempre))

    def _ponta(self, a: QPointF, b: QPointF, cor: QColor, tamanho: float) -> None:
        n = math.hypot(b.x() - a.x(), b.y() - a.y()) or 1.0
        ux, uy = (b.x() - a.x()) / n, (b.y() - a.y()) / n
        self.p.setPen(qd._caneta(cor, 1.4 if tamanho < 7 else 1.9))  # noqa: SLF001
        self.p.drawLine(a, b)
        self.p.setBrush(cor)
        t, s = tamanho, 0.42 * tamanho
        self.p.drawPolygon(QPolygonF([b, QPointF(b.x() - t * ux - s * uy, b.y() - t * uy + s * ux), QPointF(b.x() - t * ux + s * uy, b.y() - t * uy - s * ux)]))
        self.p.setBrush(Qt.BrushStyle.NoBrush)

    def _bloco(self, f, cor: QColor, escolhida: bool) -> None:
        """A altura é a do valor, na escala do maior bloco à vista; o valor negativo fica do outro lado da peça."""
        ux, uy = self._na_tela(f.direcao)
        base = [self.quadro._t(q) for q, _w in f.linha]  # noqa: SLF001
        maior = max(range(len(f.linha)), key=lambda k: abs(f.linha[k][1]))
        meio = (base[0] + base[-1]) / 2
        if math.hypot(ux, uy) < DE_TOPO:
            self.p.setPen(qd._caneta(cor, 4.0))  # noqa: SLF001
            self.p.drawPolyline(QPolygonF(base))
            self.alvos.append((self._faixa(base), f.de, f.id, f.indice))
            self._texto(meio + QPointF(0, -14), f.texto, cor, escolhida)
            return

        def altura(w: float) -> float:
            return math.copysign(max(MENOR_PX, ALTURA_PX * abs(w) / self.maior), w) if abs(w) > 1e-9 else 0.0
        sentido = math.copysign(1.0, f.linha[maior][1])
        degrau = sentido * self._degrau(f, sentido, abs(altura(f.linha[maior][1])))
        base = [QPointF(b.x() - degrau * ux, b.y() - degrau * uy) for b in base]
        topo = [QPointF(b.x() - altura(w) * ux, b.y() - altura(w) * uy) for b, (_q, w) in zip(base, f.linha)]
        contorno = QPolygonF([*base, *topo[::-1]])
        fundo = QColor(cor)
        fundo.setAlpha(60 if escolhida else 28)
        peso = f.indice == c3d.PESO_PROPRIO
        leve = peso and self.leve
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing, not leve)
        self.p.setPen(qd._caneta(cor, 1.0 if leve else 1.8 if escolhida else 1.2))  # noqa: SLF001
        self.p.setBrush(fundo)
        self.p.drawPolygon(contorno)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing)
        caminho = QPainterPath()
        caminho.addPolygon(contorno)
        caminho.closeSubpath()
        self.alvos.append((caminho if peso else caminho.united(self._faixa(base)), f.de, f.id, f.indice))
        hastes, pontas = [], QPainterPath()                # todas as setas do bloco numa pintura só
        pontas.setFillRule(Qt.FillRule.WindingFill)
        for a, b, c, d in zip(base, base[1:], topo, topo[1:]):
            n = math.hypot(b.x() - a.x(), b.y() - a.y())
            quantas = 1 if leve else min(60, max(1, round(n / PASSO_PX)))
            for i in range(quantas + 1):
                t = i / quantas
                pe, alto = a + (b - a) * t, c + (d - c) * t
                h = math.hypot(alto.x() - pe.x(), alto.y() - pe.y())
                if h > 5.0:
                    vx, vy, t, s = (pe.x() - alto.x()) / h, (pe.y() - alto.y()) / h, min(6.0, 0.6 * h), 0.42 * min(6.0, 0.6 * h)
                    hastes.append(QLineF(alto, pe))
                    pontas.addPolygon(QPolygonF([pe, QPointF(pe.x() - t * vx - s * vy, pe.y() - t * vy + s * vx),
                                                 QPointF(pe.x() - t * vx + s * vy, pe.y() - t * vy - s * vx), pe]))
        self.p.setPen(qd._caneta(cor, 1.4))  # noqa: SLF001
        self.p.drawLines(hastes)
        self.p.fillPath(pontas, cor)
        lado = math.copysign(11.0, f.linha[maior][1])
        uniforme = abs(f.linha[0][1] - f.linha[-1][1]) < 1e-9 and len(f.linha) == 2
        ondes = [topo[0] + (topo[-1] - topo[0]) * k for k in (0.5, 0.25, 0.75, 0.38, 0.62)] if uniforme else [topo[maior]]
        lugares = [QPointF(q.x() - lado * ux, q.y() - lado * uy) for q in ondes]
        if peso and self.rotulos and not self.so_pesos:
            self.pesos.append((lugares, f.texto, cor, False))
        else:
            self._texto(lugares, f.texto, cor, escolhida, escolhida and f.de == c3d.BARRA)

    def _degrau(self, f, sentido: float, altura: float) -> float:
        """Os blocos da mesma reta e do mesmo lado se empilham, em vez de um cobrir o outro: quanto este sobe, em px."""
        a, b = f.linha[0][0], f.linha[-1][0]
        n = math.dist(a, b) or 1.0
        eixo = [(q - p) / n for p, q in zip(a, b)]
        if next((c for c in eixo if abs(c) > 1e-6), 1.0) < 0.0:
            eixo = [-c for c in eixo]
        s0, s1 = sorted(sum(p * c for p, c in zip(q, eixo)) for q in (a, b))
        pe = [p - s0 * c for p, c in zip(min((a, b), key=lambda q: sum(p * c for p, c in zip(q, eixo))), eixo)]
        chave = tuple(round(v, 2) + 0.0 for v in (*pe, *eixo, *(sentido * c for c in f.direcao)))
        postos = self.pilha.setdefault(chave, [])
        subida = max((h for i, j, h in postos if i < s1 - 1e-6 and j > s0 + 1e-6), default=0.0)
        postos.append((s0, s1, subida + altura))
        return subida

    def _faixa(self, base) -> QPainterPath:
        """Uma tira em volta da linha, para o clique."""
        from PySide6.QtGui import QPainterPathStroker
        linha = QPainterPath(base[0])
        for q in base[1:]:
            linha.lineTo(q)
        largo = QPainterPathStroker()
        largo.setWidth(9.0)
        return largo.createStroke(linha)

    def _seta(self, f, cor: QColor, escolhida: bool) -> None:
        (ponto, valor), = f.linha
        q, (ux, uy) = self.quadro._t(ponto), self._na_tela([math.copysign(1.0, valor) * c for c in f.direcao])  # noqa: SLF001
        caixa = QPainterPath()
        if math.hypot(ux, uy) < DE_TOPO:                 # de topo: o ponto com o anel
            self.p.setPen(qd._caneta(cor, 2.0))  # noqa: SLF001
            self.p.drawEllipse(q, 7, 7)
            self.p.drawEllipse(q, 1.5, 1.5)
            caixa.addEllipse(q, 10, 10)
            onde = q + QPointF(0, -18)
        else:
            a, b = QPointF(q.x() - SETA_PX * ux, q.y() - SETA_PX * uy), QPointF(q.x() - 3 * ux, q.y() - 3 * uy)
            self._ponta(a, b, cor, 9.0)
            caixa = self._faixa([a, b])
            onde = QPointF(a.x() - 9 * ux, a.y() - 9 * uy)
        self.alvos.append((caixa, f.de, f.id, f.indice))
        self._texto(onde, f.texto, cor, escolhida)

    def _giro(self, f, cor: QColor, escolhida: bool) -> None:
        """Um arco de 270° em volta do eixo do momento, com a ponta no sentido da mão direita."""
        (ponto, valor), = f.linha
        eixo = f.direcao
        a = (0.0, 0.0, 1.0) if abs(eixo[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = (a[1] * eixo[2] - a[2] * eixo[1], a[2] * eixo[0] - a[0] * eixo[2], a[0] * eixo[1] - a[1] * eixo[0])
        n = math.sqrt(sum(c * c for c in u))
        u = [c / n for c in u]
        v = [eixo[1] * u[2] - eixo[2] * u[1], eixo[2] * u[0] - eixo[0] * u[2], eixo[0] * u[1] - eixo[1] * u[0]]
        r, sinal = 17.0 / self.quadro.camera.escala, math.copysign(1.0, valor)
        arco = [self.quadro._t([p + r * (math.cos(t) * x + sinal * math.sin(t) * y) for p, x, y in zip(ponto, u, v)])  # noqa: SLF001
                for t in (math.radians(270.0 * i / 24) for i in range(25))]
        self.p.setPen(qd._caneta(cor, 2.0))  # noqa: SLF001
        self.p.drawPolyline(QPolygonF(arco))
        self._ponta(arco[-4], arco[-1], cor, 8.0)
        self.alvos.append((self._faixa(arco), f.de, f.id, f.indice))
        self._texto(QPointF(self.quadro._t(ponto).x(), min(q.y() for q in arco) - 11), f.texto, cor, escolhida)  # noqa: SLF001

    def _painel(self, f, cor: QColor, escolhida: bool) -> None:
        contorno = [self.quadro._t(q) for q in f.pontos]  # noqa: SLF001
        fundo = QColor(cor)
        fundo.setAlpha(46 if escolhida else 24)
        self.p.setBrush(fundo)
        self.p.setPen(qd._caneta(cor, 2.0 if escolhida else 1.2, Qt.PenStyle.DashLine))  # noqa: SLF001
        self.p.drawPolygon(QPolygonF(contorno))
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF(contorno))
        caminho.closeSubpath()
        self.alvos.append((caminho, f.de, f.id, f.indice))
        meio = [sum(c) / len(f.pontos) for c in zip(*f.pontos)]
        ux, uy = self._na_tela(f.direcao)
        for q in ([m + 0.55 * (c - m) for m, c in zip(meio, canto)] for canto in f.pontos) if math.hypot(ux, uy) >= DE_TOPO and not escolhida else ():
            pe = self.quadro._t(q)  # noqa: SLF001
            self._ponta(QPointF(pe.x() - 0.6 * SETA_PX * ux, pe.y() - 0.6 * SETA_PX * uy), pe, cor, 7.0)
        lugares = [meio, *([m + 0.4 * (c - m) for m, c in zip(meio, canto)] for canto in f.pontos), meio]
        self._texto([self.quadro._t(q) for q in lugares], f.texto, cor, escolhida)  # noqa: SLF001


def alvo_no_ponto(alvos, q: QPointF):
    """(de, id, índice) da carga sob o cursor. A carga de peça ganha do painel, o peso próprio só vale onde não há outra, e entre painéis ganha o menor."""
    achados = [(caminho.boundingRect(), a) for caminho, *a in alvos if caminho.contains(q)]
    if not achados:
        return None

    def tamanho(r: QRectF) -> float:
        return r.width() * r.height()
    return tuple(min(achados, key=lambda x: (x[1][2] == c3d.PESO_PROPRIO, x[1][0] == c3d.PLANO, tamanho(x[0])))[1])
