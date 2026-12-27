"""Figuras vivas das calculadoras (AB.3, pedido do Eng. Rodrigo em 06/12/2026, thread «APARÊNCIA E BOTÕES»: «nas
calculadoras, gostaria de figuras esquemáticas ou a própria geometria do elemento que está sendo dimensionado»).

`Croqui` é a base comum: enquadra um retângulo do mundo (em cm, y para cima) na área do widget, desenha concreto,
cotas e textos nas cores do tema. Cada calculadora tem a sua figura, que só desenha o que a entrada e o resultado do
núcleo de cálculo trazem (nenhuma conta nova aqui): redesenhada a cada recálculo.

07/12/2026 (Eng. Rodrigo, «para todas as calculadoras: ao se editar a geometria, os croquis com o esquema da geometria
devem se atualizar automaticamente, sem precisar clicar em calcular»): a geometria acompanha os campos na hora; o que
vem do resultado (barras, linha neutra, tensões) some até o Calcular, e `pendente` vira uma linha âmbar no rodapé.
"""
from __future__ import annotations

import itertools
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo.estilo3d import CORES_EXTRA
from estructo_ui import tema
from estructo_ui.janelas.esquema_3d import ComEsquema3D

COR_ACO = "#C0392B"          # barras: vermelho do aço, igual nos dois temas (como no editor de armaduras)


def _f(v: float, casas: int = 0) -> str:
    texto = f"{v:.{casas}f}".replace(".", ",")
    return texto


class Croqui(ComEsquema3D, QWidget):
    """Base: área de desenho com enquadramento automático e as ferramentas de desenho (concreto, cota, texto)."""

    margem = 46.0             # px nos quatro lados
    margem_direita = 46.0     # px: as figuras com chamadas à direita reservam mais
    margem_baixo: float | None = None   # px: cotas embaixo; None = a margem

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setMinimumSize(280, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.aviso = ""
        self.pendente = ""        # 07/12: geometria nova sem cálculo; texto âmbar no rodapé (vazio = em dia)

    def marcar_pendente(self, texto: str = "Resultado desatualizado: clique em Calcular (F5)") -> None:
        self.pendente = texto
        self.update()

    # --- a implementar -------------------------------------------------------------
    def caixa(self) -> QRectF | None:
        """Retângulo do mundo (cm; x0, y0, largura, altura com y para cima) a enquadrar, ou None sem dados."""
        return None

    def desenhar(self, p: QPainter) -> None:
        """Desenho no mundo, com `self.tela(x, y)` para converter."""

    def rodape(self) -> list[tuple[str, str]]:
        """Linhas de legenda (texto, cor) embaixo da figura, fora do desenho (não disputam espaço com as cotas)."""
        return []

    # --- base ------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:
        t = tema.tokens()
        self.t = t
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(t["fundo_campo"]))
        caixa = self.caixa()
        if caixa is None or caixa.width() <= 0 or caixa.height() <= 0:
            p.setPen(QColor(t["texto_secundario"]))
            p.drawText(self.rect().adjusted(12, 12, -12, -12), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.aviso or "Informe os dados para ver a figura")
            p.end()
            return
        m, md = self.margem, self.margem_direita
        linhas = self.rodape() + ([(self.pendente, "ambar")] if self.pendente else [])
        alto = self.height() - 18 * len(linhas)
        mb = m if self.margem_baixo is None else self.margem_baixo
        self.esc = min((self.width() - m - md) / caixa.width(), (alto - m - mb) / caixa.height())
        cx = (self.width() - md + m) / 2.0 - self.esc * (caixa.left() + caixa.width() / 2.0)
        cy = (alto - mb + m) / 2.0 + self.esc * (caixa.top() + caixa.height() / 2.0)
        self._origem = (cx, cy)
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(self.font().pointSizeF() - 0.5, 7.5))
        p.setFont(fonte)
        self.desenhar(p)
        for i, (texto, cor) in enumerate(linhas):
            p.setPen(self.cor(cor))
            p.drawText(QRectF(8, alto + 18 * i - 4, self.width() - 16, 18),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, texto)
        p.end()

    def tela(self, x: float, y: float) -> QPointF:
        cx, cy = self._origem
        return QPointF(cx + self.esc * x, cy - self.esc * y)

    def cor(self, nome: str) -> QColor:
        return QColor(self.t[nome]) if nome in self.t else QColor(nome)

    def concreto(self, p: QPainter, pontos: list[tuple[float, float]], hachura: bool = True) -> None:
        """Polígono de concreto: fundo claro, hachura leve (só em corte) e contorno no traço do texto."""
        poligono = QPolygonF([self.tela(x, y) for x, y in pontos])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self.cor("bloco_concreto")))
        p.drawPolygon(poligono)
        if hachura:
            p.setBrush(QBrush(self.cor("hachura_corte"), Qt.BrushStyle.BDiagPattern))
            p.drawPolygon(poligono)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self.cor("texto"), 1.6))
        p.drawPolygon(poligono)

    def barra(self, p: QPainter, x: float, y: float, phi_mm: float) -> None:
        raio = max(phi_mm / 20.0 * self.esc, 2.5)
        p.setPen(QPen(QColor(COR_ACO).darker(130), 1))
        p.setBrush(QBrush(QColor(COR_ACO)))
        p.drawEllipse(self.tela(x, y), raio, raio)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def cota(self, p: QPainter, a: tuple[float, float], b: tuple[float, float], texto: str,
             afastamento: float = 18.0) -> None:
        """Cota alinhada de a a b, afastada `afastamento` px para a esquerda do sentido a→b, com traços inclinados."""
        pa, pb = self.tela(*a), self.tela(*b)
        dx, dy = pb.x() - pa.x(), pb.y() - pa.y()
        comp = math.hypot(dx, dy) or 1.0
        nx, ny = dy / comp, -dx / comp            # normal (para fora, à esquerda de a→b na tela)
        off = QPointF(nx * afastamento, ny * afastamento)
        qa, qb = pa + off, pb + off
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        p.drawLine(pa + QPointF(nx * 4, ny * 4), qa + QPointF(nx * 4, ny * 4))
        p.drawLine(pb + QPointF(nx * 4, ny * 4), qb + QPointF(nx * 4, ny * 4))
        p.drawLine(qa, qb)
        for q in (qa, qb):
            p.drawLine(q + QPointF(-4, 4), q + QPointF(4, -4))
        sinal = 1.0 if afastamento >= 0 else -1.0
        meio = (qa + qb) / 2 + QPointF(nx * 11 * sinal, ny * 11 * sinal)
        angulo = math.degrees(math.atan2(dy, dx))
        if angulo > 90 or angulo <= -90:
            angulo += 180
        p.save()
        p.translate(meio)
        p.rotate(angulo)
        p.setPen(self.cor("texto"))
        largura = p.fontMetrics().horizontalAdvance(texto) + 6
        p.drawText(QRectF(-largura / 2, -9, largura, 18), Qt.AlignmentFlag.AlignCenter, texto)
        p.restore()

    def rotulo(self, p: QPainter, ponto: QPointF, texto: str, cor: str = "texto",
               alinhamento=Qt.AlignmentFlag.AlignLeft) -> None:
        p.setPen(self.cor(cor))
        largura = p.fontMetrics().horizontalAdvance(texto) + 4
        x = ponto.x() - (largura if alinhamento == Qt.AlignmentFlag.AlignRight else
                         largura / 2 if alinhamento == Qt.AlignmentFlag.AlignHCenter else 0)
        p.drawText(QRectF(x, ponto.y() - 9, largura, 18), Qt.AlignmentFlag.AlignVCenter | alinhamento, texto)

    def chamada(self, p: QPainter, de: QPointF, para: QPointF, texto: str, cor: str = "texto") -> None:
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        p.drawLine(de, para)
        p.drawEllipse(de, 1.5, 1.5)
        self.rotulo(p, para + QPointF(4, 0), texto, cor)


class CroquiSecaoViga(Croqui):
    """Seção da viga como o núcleo a dimensionou: concreto (retangular ou T), estribo, barras tracionadas e
    comprimidas do arranjo, pele, e a linha neutra da verificação (x medido da face comprimida)."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiSecaoViga")
        self.margem_direita = 170.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def _dim(self):
        d = self.dados
        bw, h = d.bw * 100, d.h * 100
        bf = (d.bf or 0) * 100 if d.bf and d.hf else bw
        hf = (d.hf or 0) * 100 if d.bf and d.hf else 0
        return bw, h, max(bf, bw), hf

    def caixa(self) -> QRectF | None:
        if self.dados is None:
            return None
        bw, h, bf, _hf = self._dim()
        return QRectF(-(bf - bw) / 2 - 4, -4, bf + 8, h + 8)

    def desenhar(self, p: QPainter) -> None:
        d, r = self.dados, self.resultado
        bw, h, bf, hf = self._dim()
        positivo = d.md >= 0
        if hf > 0:
            e = (bf - bw) / 2
            # mesa em cima com Md positivo (comprimida); com Md negativo a mesa também fica em cima (geometria)
            pts = [(0, 0), (bw, 0), (bw, h - hf), (bw + e, h - hf), (bw + e, h), (-e, h), (-e, h - hf), (0, h - hf)]
        else:
            pts = [(0, 0), (bw, 0), (bw, h), (0, h)]
        self.concreto(p, pts)
        c = d.cobrimento * 100
        phi_t = d.phi_estribo / 10
        # estribo: retângulo de cantos arredondados no eixo do estribo
        p.setPen(QPen(self.cor("petroleo"), max(phi_t * self.esc, 1.6)))
        caminho = QPainterPath()
        ret = QRectF(self.tela(c + phi_t / 2, h - c - phi_t / 2), self.tela(bw - c - phi_t / 2, c + phi_t / 2))
        raio = max(2.0 * phi_t * self.esc, 3)
        caminho.addRoundedRect(ret, raio, raio)
        p.drawPath(caminho)
        if r is not None:
            for arr, de_cima in ((r.arranjo, not positivo), (r.arranjo_comp, positivo)):
                if arr is None:
                    continue
                for b in arr.barras:
                    y = h - b.prof if de_cima else b.prof
                    self.barra(p, b.x, y, b.phi)
            if r.pele is not None:
                for b in r.pele.barras:
                    self.barra(p, b.x, h - b.prof, b.phi)
            v = r.verificacao
            if v is not None and 0 < v.x < h:
                y_ln = h - v.x if positivo else v.x
                pa, pb = self.tela(-(bf - bw) / 2 - 4, y_ln), self.tela(bw + (bf - bw) / 2 + 4, y_ln)
                p.setPen(QPen(self.cor("ambar"), 1.4, Qt.PenStyle.DashLine))
                p.drawLine(pa, pb)
                self.rotulo(p, QPointF(self.tela(bw + (bf - bw) / 2, 0).x() + 32, pb.y()), f"LN  x = {_f(v.x, 1)} cm",
                            "ambar")
            # chamadas das barras
            direita = self.tela(bw + (bf - bw) / 2, 0).x() + 28
            ocupados: list[float] = []

            def livre(y: float) -> float:          # chamadas sem se sobrepor (18 px entre linhas)
                while any(abs(y - o) < 18 for o in ocupados):
                    y -= 18
                ocupados.append(y)
                return y
            if r.verificacao is not None and 0 < r.verificacao.x < h:
                ocupados.append(self.tela(0, h - r.verificacao.x if positivo else r.verificacao.x).y())
            for arr, embaixo in ((r.arranjo, positivo), (r.arranjo_comp, not positivo)):
                if arr is None:
                    continue
                b = max(arr.barras, key=lambda x: (x.x, -x.prof))      # a da direita, na camada externa
                de = self.tela(b.x, b.prof if embaixo else h - b.prof)
                self.chamada(p, de, QPointF(direita, livre(de.y())), arr.texto())
            meio = self.tela(bw - c - phi_t / 2, h * 0.62)
            self.chamada(p, meio, QPointF(direita, livre(meio.y())), r.estribos.texto(), "petroleo")
        # cotas
        esq = -(bf - bw) / 2
        self.cota(p, (0, 0), (bw, 0), f"bw = {_f(bw)}", afastamento=-20)
        self.cota(p, (esq, 0), (esq, h), f"h = {_f(h)}", afastamento=22)
        if hf > 0:
            self.cota(p, (-(bf - bw) / 2, h), (bw + (bf - bw) / 2, h), f"bf = {_f(bf)}", afastamento=18)


class CroquiLaje(Croqui):
    """Planta da laje isolada: vãos entre eixos, vigas de bordo e a condição de cada lado (borda simples, laje
    vizinha igual ou engaste perfeito), como o núcleo monta a grelha. Atualiza a cada campo, antes do Calcular."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiLaje")
        self.setMinimumHeight(300)
        self.margem = self.margem_direita = 34.0
        self.lx = self.ly = 0.0
        self.b_viga = self.h_viga = 0.0
        self.h = 0.0
        self.lados: dict[str, str] = {}
        self.nome = ""

    def definir(self, nome: str, lx: float, ly: float, h: float, b_viga: float, lados: dict[str, str],
                h_viga: float = 0.0) -> None:
        self.nome, self.lx, self.ly, self.h, self.b_viga, self.lados = nome, lx * 100, ly * 100, h * 100, \
            b_viga * 100, dict(lados)
        self.h_viga = h_viga * 100                # só no esquema em 3D
        self.update()

    def caixa(self) -> QRectF | None:
        if self.lx <= 0 or self.ly <= 0:
            return None
        f = max(self.lx, self.ly) * 0.20          # faixa da vizinha / engaste
        return QRectF(-f, -f, self.lx + 2 * f, self.ly + 2 * f)

    def desenhar(self, p: QPainter) -> None:
        lx, ly, b = self.lx, self.ly, self.b_viga
        f = max(lx, ly) * 0.20
        lados = {"x0": ((0, 0), (0, ly), (-1, 0)), "x1": ((lx, 0), (lx, ly), (1, 0)),
                 "y0": ((0, 0), (lx, 0), (0, -1)), "y1": ((0, ly), (lx, ly), (0, 1))}
        for lado, ((xa, ya), (xb, yb), (nx, ny)) in lados.items():
            tipo = self.lados.get(lado, "simples")
            if tipo == "vizinha":                   # laje vizinha igual: faixa clara tracejada
                pts = [(xa, ya), (xb, yb), (xb + nx * f, yb + ny * f), (xa + nx * f, ya + ny * f)]
                p.setPen(QPen(self.cor("texto_secundario"), 1, Qt.PenStyle.DashLine))
                p.setBrush(QBrush(self.cor("hachura_corte_fundo")))
                p.drawPolygon(QPolygonF([self.tela(x, y) for x, y in pts]))
                meio = self.tela((xa + xb) / 2 + nx * f / 2, (ya + yb) / 2 + ny * f / 2)
                p.save()
                p.translate(meio)
                if nx:
                    p.rotate(-90)
                p.setPen(self.cor("texto_secundario"))
                p.drawText(QRectF(-60, -9, 120, 18), Qt.AlignmentFlag.AlignCenter, "laje vizinha igual")
                p.restore()
        # laje e vigas de bordo
        self.concreto(p, [(0, 0), (lx, 0), (lx, ly), (0, ly)])
        p.setPen(QPen(self.cor("texto"), 1))
        p.setBrush(QBrush(self.cor("no_corte")))
        for (xa, ya), (xb, yb), (nx, ny) in lados.values():
            meia = b / 2
            ret = QRectF(self.tela(min(xa, xb) - meia * abs(ny or 1) * (1 if nx else 0) - (meia if ny else 0),
                                   max(ya, yb) + (meia if nx else 0) + meia * (1 if ny else 0)),
                         self.tela(max(xa, xb) + (meia if nx else 0) + (meia if ny else 0),
                                   min(ya, yb) - (meia if nx else 0) - meia * (1 if ny else 0)))
            p.drawRect(ret.normalized())
        p.setBrush(Qt.BrushStyle.NoBrush)
        for lado, ((xa, ya), (xb, yb), (nx, ny)) in lados.items():
            if self.lados.get(lado) != "engaste":
                continue
            # engaste perfeito: traço grosso e hachura curta por fora (símbolo de engaste)
            pa, pb = self.tela(xa + nx * b / 2, ya + ny * b / 2), self.tela(xb + nx * b / 2, yb + ny * b / 2)
            p.setPen(QPen(self.cor("texto"), 2.4))
            p.drawLine(pa, pb)
            p.setPen(QPen(self.cor("texto"), 1))
            n = 14
            for k in range(n + 1):
                q = pa + (pb - pa) * (k / n)
                p.drawLine(q, q + QPointF(nx * 9 + ny * 6, -ny * 9 + nx * 6))
        centro = self.tela(lx / 2, ly / 2)
        p.setPen(self.cor("texto"))
        fonte = QFont(p.font())
        fonte.setBold(True)
        p.save()
        p.setFont(fonte)
        p.drawText(QRectF(centro.x() - 80, centro.y() - 22, 160, 20), Qt.AlignmentFlag.AlignCenter, self.nome or "L1")
        p.restore()
        p.drawText(QRectF(centro.x() - 80, centro.y(), 160, 20), Qt.AlignmentFlag.AlignCenter, f"h = {_f(self.h)} cm")
        self.cota(p, (0, 0), (lx, 0), f"lx = {_f(lx / 100, 2)} m", afastamento=-(f * self.esc + 14))
        self.cota(p, (0, 0), (0, ly), f"ly = {_f(ly / 100, 2)} m", afastamento=f * self.esc + 14)


def _apoio(croqui: Croqui, p: QPainter, ponto: QPointF, vinculo: str, lado: int) -> None:
    """Símbolo do vínculo na ponta: triângulo (apoiada) ou parede hachurada (engastada, `lado` = -1 à esquerda)."""
    p.setPen(QPen(croqui.cor("texto"), 1.2))
    if vinculo == "engastado":
        p.setPen(QPen(croqui.cor("texto"), 2.4))
        p.drawLine(ponto + QPointF(0, -16), ponto + QPointF(0, 16))
        p.setPen(QPen(croqui.cor("texto"), 1))
        for k in range(5):
            y = -14 + 7 * k
            p.drawLine(ponto + QPointF(0, y), ponto + QPointF(lado * 7, y + 6))
        return
    tri = QPolygonF([ponto, ponto + QPointF(-8, 13), ponto + QPointF(8, 13)])
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPolygon(tri)
    p.drawLine(ponto + QPointF(-12, 16), ponto + QPointF(12, 16))


class CroquiEscada(Croqui):
    """Perfil do lance como o núcleo o arma: degraus (espelho e piso), laje de espessura h na perpendicular à rampa,
    patamar no topo ou no pé, vínculo de cada ponta e, depois do Calcular, a armadura principal na face inferior."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiEscada")
        self.setMinimumHeight(250)
        self.margem = 30.0
        self.margem_direita = 64.0
        self.margem_baixo = 60.0
        self.dados = None
        self.principal = ""             # texto da armadura principal (só com o cálculo em dia)

    def definir(self, dados, principal: str = "") -> None:
        self.dados, self.principal = dados, principal
        self.update()

    def _geometria(self):
        d = self.dados
        L, e, pp = d.vao * 100, d.espelho * 100, d.piso * 100
        n = max(1, round(L / pp))
        H = L * e / pp
        alfa = math.atan2(H, L)
        t = d.h * 100 / math.cos(alfa)            # espessura na vertical
        lp = d.patamar * 100
        return L, H, n, alfa, t, lp, d.h * 100

    def caixa(self) -> QRectF | None:
        d = self.dados
        if d is None or not (d.vao > 0 and d.espelho > 0 and d.piso > 0 and d.h > 0):
            return None
        L, H, _n, _a, t, lp, _h = self._geometria()
        x0 = -lp if lp > 0 and d.lado_patamar == "pé" else 0.0
        x1 = L + (lp if lp > 0 and d.lado_patamar == "topo" else 0.0)
        return QRectF(x0 - 10, -t - 10, x1 - x0 + 20, H + t + 20)

    def perfil(self) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
        """As linhas de cima e de baixo do perfil do lance (cm), a de baixo do topo para o pé."""
        d = self.dados
        L, H, n, alfa, t, lp, h = self._geometria()
        tana = math.tan(alfa)
        pe = lp > 0 and d.lado_patamar == "pé"
        topo = lp > 0 and d.lado_patamar == "topo"
        dx, dy = L / n, H / n
        cima: list[tuple[float, float]] = [(-lp, 0.0)] if pe else []
        for i in range(n):
            cima += [(i * dx, i * dy), (i * dx, (i + 1) * dy)]
        cima.append((L, H))
        if topo:
            cima.append((L + lp, H))
        baixo: list[tuple[float, float]] = []
        if topo:
            xi = (H - h + t) / tana
            baixo += [(L + lp, H - h), (min(xi, L + lp), H - h)]
        else:
            baixo.append((L, H - t))
        if pe:
            xi = (t - h) / tana
            baixo += [(max(xi, -lp), -h), (-lp, -h)]
        else:
            baixo.append((0.0, -t))
        return cima, baixo

    def desenhar(self, p: QPainter) -> None:
        d = self.dados
        L, H, _n, _alfa, t, lp, h = self._geometria()
        pe = lp > 0 and d.lado_patamar == "pé"
        topo = lp > 0 and d.lado_patamar == "topo"
        cima, baixo = self.perfil()
        self.concreto(p, cima + baixo)
        # armadura principal na face inferior (com o cálculo em dia)
        c = d.cobrimento * 100
        if self.principal:
            pts = [(x, y + c) for x, y in baixo[::-1]]
            p.setPen(QPen(QColor(COR_ACO), 2.0))
            for a, b in itertools.pairwise(pts):
                p.drawLine(self.tela(*a), self.tela(*b))
        # vínculos nas pontas
        xe = -lp if pe else 0.0
        xd = L + lp if topo else L
        ye = -h if pe else -t
        yd = H - h if topo else H - t
        _apoio(self, p, self.tela(xe, ye), d.vinculo_pe, -1)
        _apoio(self, p, self.tela(xd, yd), d.vinculo_topo, 1)
        # cotas e textos
        self.cota(p, (0, ye), (L, ye), f"ℓ = {_f(L / 100, 2)} m", afastamento=-30)
        if lp > 0:
            a, b = ((-lp, ye), (0, ye)) if pe else ((L, ye), (L + lp, ye))
            self.cota(p, a, b, f"{_f(lp / 100, 2)} m", afastamento=-30)
        self.cota(p, (xd, 0), (xd, H), f"{_f(H / 100, 2)} m", afastamento=-24)

    def rodape(self) -> list[tuple[str, str]]:
        d = self.dados
        if d is None or not (d.vao > 0 and d.espelho > 0 and d.piso > 0 and d.h > 0):
            return []
        _L, _H, n, alfa, _t, _lp, h = self._geometria()
        geometria = (f"{n} degraus de {_f(d.espelho * 100, 1)} × {_f(d.piso * 100, 1)} cm · h = {_f(h)} cm · "
                     f"α = {_f(math.degrees(alfa), 1)}°")
        linhas = [(geometria, "texto")]
        if self.principal:
            linhas.append((f"━ armadura principal {self.principal}", "vermelho"))
        return linhas


# cores das camadas de solo pelo nome (a primeira palavra), translúcidas para servir aos dois temas
_CORES_SOLO = {"Areia": (226, 190, 105), "Silte": (150, 170, 120), "Argila": (176, 112, 74), "Rocha": (130, 130, 140)}
COR_AGUA = "#2E86C1"


class CroquiEstaca(Croqui):
    """Perfil da sondagem com a estaca: camadas de solo (cor pelo tipo), NSPT de cada metro em barras, nível d'água,
    estaca do topo (arrasamento) à ponta, com o diâmetro e o comprimento. Profundidade para baixo, em m."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiEstaca")
        self.setMinimumHeight(340)
        self.margem = 30.0
        self.margem_direita = 30.0
        self.dados = None

    def definir(self, dados) -> None:
        self.dados = dados
        self.update()

    def _fundo(self) -> float:
        d = self.dados
        zs = [c.base for c in d.camadas] + [z for z, _n in d.spt] + [d.ponta + 1.0]
        return max(zs)

    def caixa(self) -> QRectF | None:
        if self.dados is None or not self.dados.camadas:
            return None
        z = self._fundo()
        self._largura = max(z * 1.25, 5.0)
        return QRectF(0, -z - 0.3, self._largura, z + 0.9)

    def desenhar(self, p: QPainter) -> None:
        d = self.dados
        W = self._largura
        xc = W * 0.50                                   # eixo da estaca
        # camadas
        for c in d.camadas:
            rgb = _CORES_SOLO.get(c.solo.split()[0], (160, 160, 160))
            ret = QRectF(self.tela(0, -c.topo), self.tela(W, -c.base))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*rgb, 70))
            p.drawRect(ret)
            p.setPen(QPen(self.cor("texto_secundario"), 1, Qt.PenStyle.DashLine))
            p.drawLine(ret.bottomLeft(), ret.bottomRight())
            if ret.height() > 16:
                self.rotulo(p, QPointF(ret.right() - 4, ret.top() + 11), c.solo, "texto", Qt.AlignmentFlag.AlignRight)
        # terreno
        p.setPen(QPen(self.cor("texto"), 2))
        p.drawLine(self.tela(0, 0), self.tela(W, 0))
        # NSPT: barra horizontal de cada leitura (o metro acima dela)
        nmax = max([n for _z, n in d.spt] + [1.0])
        x0, larg = W * 0.02, W * 0.30
        z_ant = 0.0
        barra = QColor(self.cor("petroleo"))
        barra.setAlpha(170)
        for z, n in sorted(d.spt):
            r = QRectF(self.tela(x0, -z_ant - 0.1), self.tela(x0 + larg * min(n, nmax) / nmax, -z + 0.1)).normalized()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(barra)
            p.drawRect(r)
            self.rotulo(p, QPointF(r.right() + 2, r.center().y()), _f(n), "texto")
            z_ant = z
        self.rotulo(p, self.tela(x0, 0) + QPointF(0, -10), "NSPT", "texto_secundario")
        # nível d'água
        if d.nivel_agua is not None:
            a = self.tela(W * 0.36, -d.nivel_agua)
            fim = self.tela(W, -d.nivel_agua)
            p.setPen(QPen(QColor(COR_AGUA), 1.4))
            p.drawLine(a, fim)
            p.setBrush(QColor(COR_AGUA))
            q = fim + QPointF(-14, 0)
            p.drawPolygon(QPolygonF([q + QPointF(-6, -9), q + QPointF(6, -9), q + QPointF(0, -1)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            self.rotulo(p, q + QPointF(-10, -8), f"NA {_f(d.nivel_agua, 2)} m", "texto", Qt.AlignmentFlag.AlignRight)
        # estaca (largura em escala, com um mínimo para ser vista)
        meia = max(d.diametro / 2, 6.0 / self.esc)
        ret = QRectF(self.tela(xc - meia, -d.topo), self.tela(xc + meia, -d.ponta))
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(self.cor("bloco_estaca"))
        p.drawRect(ret)
        p.setBrush(Qt.BrushStyle.NoBrush)
        self.rotulo(p, QPointF(ret.center().x(), ret.top() - 10), f"{d.nome} · Ø {_f(d.diametro * 100)} cm", "texto",
                    Qt.AlignmentFlag.AlignHCenter)
        self.cota(p, (xc + meia, -d.topo), (xc + meia, -d.ponta), f"{_f(d.ponta - d.topo, 2)} m", afastamento=16)
        self.rotulo(p, QPointF(ret.right() + 40, ret.bottom()), f"ponta {_f(d.ponta, 2)} m", "texto")

    def rodape(self) -> list[tuple[str, str]]:
        d = self.dados
        if d is None or not d.camadas:
            return []
        fim = max([c.base for c in d.camadas] + [z for z, _n in d.spt])
        return [(f"Profundidades a partir do terreno · fim da sondagem {_f(fim, 2)} m", "texto_secundario")]


class CroquiSapata(Croqui):
    """Sapata isolada em planta (B × L com o pilar bx × by centrado) e em corte ao longo de x (h1 no centro, h0 na
    borda, plataforma da folga junto ao pilar e, com Df, o terreno e o reaterro). Viva com os campos."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiSapata")
        self.setMinimumHeight(380)
        self.margem = 34.0
        self.margem_direita = 34.0
        self.dados = None
        self.folga = 0.0

    def definir(self, dados, folga: float = 0.0) -> None:
        self.dados, self.folga = dados, folga * 100
        self.update()

    def _medidas(self):
        d = self.dados
        return d.B * 100, d.L * 100, d.h1 * 100, d.h0 * 100, d.bx * 100, d.by * 100

    def _alturas(self):
        _B, L, h1, _h0, _bx, _by = self._medidas()
        topo_corte = h1 + max(0.45 * h1, 30.0)                # pilar acima da sapata no corte
        if self.dados.profundidade is not None:
            topo_corte = max(topo_corte, self.dados.profundidade * 100 + 10)
        vao = max(0.25 * L, 50.0)                              # entre o corte e a planta (cotas)
        return topo_corte, vao

    def caixa(self) -> QRectF | None:
        d = self.dados
        if d is None or not (d.B > d.bx > 0 and d.L > d.by > 0 and d.h1 > 0):
            return None
        B, L, *_ = self._medidas()
        topo, vao = self._alturas()
        return QRectF(-B / 2 - 10, -30, B + 20, topo + vao + L + 40)

    def desenhar(self, p: QPainter) -> None:
        d = self.dados
        B, L, h1, h0, bx, by = self._medidas()
        topo, vao = self._alturas()
        # corte ao longo de x (base no zero)
        if d.profundidade is not None:
            df = d.profundidade * 100
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*_CORES_SOLO["Areia"], 45))
            p.drawRect(QRectF(self.tela(-B / 2 - 10, df), self.tela(B / 2 + 10, 0)))
            p.setPen(QPen(self.cor("texto"), 1.6))
            p.drawLine(self.tela(-B / 2 - 10, df), self.tela(B / 2 + 10, df))
            self.rotulo(p, self.tela(B / 2 + 10, df) + QPointF(-2, -10), "terreno", "texto_secundario",
                        Qt.AlignmentFlag.AlignRight)
        a = bx / 2 + self.folga
        pts = [(-B / 2, 0), (B / 2, 0), (B / 2, h0), (a, h1), (-a, h1), (-B / 2, h0)]
        if self.folga <= 0 and h0 >= h1:
            pts = [(-B / 2, 0), (B / 2, 0), (B / 2, h1), (-B / 2, h1)]
        self.concreto(p, pts)
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(self.cor("bloco_pilar"))
        p.drawRect(QRectF(self.tela(-bx / 2, topo), self.tela(bx / 2, h1)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        self.cota(p, (-B / 2, 0), (B / 2, 0), f"B = {_f(B)}", afastamento=-18)
        self.cota(p, (B / 2, 0), (B / 2, h1), f"h1 = {_f(h1)}", afastamento=-22)
        if h0 < h1:
            self.cota(p, (-B / 2, h0), (-B / 2, 0), f"h0 = {_f(h0)}", afastamento=-20)
        self.rotulo(p, self.tela(-B / 2, topo) + QPointF(0, -10), "CORTE", "texto_secundario")
        # planta acima do corte
        y0 = topo + vao
        self.concreto(p, [(-B / 2, y0), (B / 2, y0), (B / 2, y0 + L), (-B / 2, y0 + L)], hachura=False)
        if h0 < h1:                                            # arestas do chanfro
            p.setPen(QPen(self.cor("texto_secundario"), 1))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p.drawLine(self.tela(sx * B / 2, y0 + L / 2 + sy * L / 2),
                               self.tela(sx * (bx / 2 + self.folga), y0 + L / 2 + sy * (by / 2 + self.folga)))
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(self.cor("bloco_pilar"))
        p.drawRect(QRectF(self.tela(-bx / 2, y0 + L / 2 + by / 2), self.tela(bx / 2, y0 + L / 2 - by / 2)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        self.cota(p, (-B / 2, y0 + L), (-B / 2, y0), f"L = {_f(L)}", afastamento=-20)
        self.rotulo(p, self.tela(-B / 2, y0 + L) + QPointF(0, -12), "PLANTA", "texto_secundario")

    def rodape(self) -> list[tuple[str, str]]:
        d = self.dados
        if d is None:
            return []
        return [(f"{d.nome} · pilar {_f(d.bx * 100)} × {_f(d.by * 100)} cm · medidas em cm"
                 + (f" · Df = {_f(d.profundidade, 2)} m" if d.profundidade is not None else ""), "texto")]


class FiguraElemento(Croqui):
    """AB.6c (06/12/2026): figura viva do elemento no alto do painel Propriedades, com os valores DA TELA (antes do
    Aplicar). Pilar: a seção em planta (b em x, h em y; circular com Ø = b). Viga: a seção transversal (b × h)."""

    TIPOS = ("pilar", "viga")
    CAMPOS = ("b", "h", "forma", "perfil_familia", "perfil", "moldada_no_local", "secao_peca", "peca_alma", "peca_bs", "peca_hs", "peca_ms", "peca_bi",
              "peca_hi", "peca_mi", "peca_macico", "peca_lado", "capa_h", "capa_b", "capa_alma_h", "capa_alma_b")

    def __init__(self, tipo: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("figuraElemento")
        self.tipo = tipo
        self.setMinimumSize(200, 150)
        self.setMaximumHeight(170)
        self.margem = self.margem_direita = 34.0
        self.valores: dict = {}

    def definir(self, valores: dict) -> None:
        self.valores = dict(valores)
        self.update()

    def _perfil(self):
        """MET.20b: o perfil de aço escolhido na tela; None no concreto."""
        from estructo.modelo.perfis_metalicos import catalogo
        nome = self.valores.get("perfil")
        return catalogo().get(nome) if self.valores.get("perfil_familia") and isinstance(nome, str) else None

    def _medidas(self):
        if (perfil := self._perfil()) is not None:
            return perfil.b / 10, perfil.h / 10
        b, h = self.valores.get("b"), self.valores.get("h")
        if not isinstance(b, (int, float)) or not isinstance(h, (int, float)) or b <= 0 or h <= 0:
            return None
        return b * 100, h * 100

    def caixa(self) -> QRectF | None:
        m = self._medidas()
        if m is None:
            self.aviso = "Seção sem medidas (vários valores ou forma livre)"
            return None
        b, h = m
        if self._perfil() is not None:
            return QRectF(0, 0, b, h)
        if self.tipo == "pilar" and self.valores.get("forma") == "Circular":
            h = b
        x = [u for poligono in self._capa(b, h) for u, _v in poligono]
        y = [v for poligono in self._capa(b, h) for _u, v in poligono]
        esquerda, direita = min([0.0, *x]), max([b, *x])
        return QRectF(esquerda, 0, direita - esquerda, max([h, *y]))

    def desenhar(self, p: QPainter) -> None:
        b, h = self._medidas()
        if (perfil := self._perfil()) is not None:
            from estructo.geometria.solidos import COR_ACO
            from estructo.modelo.perfis_metalicos import contorno, vazio
            caminho = QPainterPath()
            for anel in (contorno(perfil), vazio(perfil)):
                if anel:
                    caminho.addPolygon(QPolygonF([self.tela(b / 2 + u * 100, h / 2 + v * 100) for u, v in [*anel, anel[0]]]))
            p.setPen(QPen(self.cor("texto"), 1.2))
            p.setBrush(QColor.fromRgbF(*COR_ACO))
            p.drawPath(caminho)
            p.setBrush(Qt.BrushStyle.NoBrush)
            self.cota(p, (0, 0), (b, 0), f"{perfil.b:g} mm".replace(".", ","), afastamento=-16)
            self.cota(p, (0, 0), (0, h), f"{perfil.h:g} mm".replace(".", ","), afastamento=18)
            return
        if self.tipo == "pilar" and self.valores.get("forma") == "Circular":
            p.setPen(QPen(self.cor("texto"), 1.6))
            p.setBrush(QBrush(self.cor("bloco_pilar")))
            centro = self.tela(b / 2, b / 2)
            p.drawEllipse(centro, b / 2 * self.esc, b / 2 * self.esc)
            self.cota(p, (0, 0), (b, 0), f"Ø {_f(b)}", afastamento=-16)
            return
        if self.tipo == "pilar":
            p.setPen(QPen(self.cor("texto"), 1.6))
            p.setBrush(QBrush(self.cor("bloco_pilar")))
            p.drawRect(QRectF(self.tela(0, h), self.tela(b, 0)))
            p.setPen(QPen(self.cor("texto_secundario"), 1, Qt.PenStyle.DashDotLine))
            p.drawLine(self.tela(b / 2, -h * 0.15), self.tela(b / 2, h * 1.15))
            p.drawLine(self.tela(-b * 0.15, h / 2), self.tela(b * 1.15, h / 2))
        else:
            self.concreto(p, self._secao_da_viga(b, h))
            p.setPen(QPen(self.cor("texto"), 1.2))
            p.setBrush(QColor.fromRgbF(*CORES_EXTRA["Capa"]))
            for poligono in self._capa(b, h):
                p.drawPolygon(QPolygonF([self.tela(*q) for q in poligono]))
            p.setBrush(Qt.BrushStyle.NoBrush)
        self.cota(p, (0, 0), (b, 0), f"b = {_f(b)}", afastamento=-16)
        self.cota(p, (0, 0), (0, h), f"h = {_f(h)}", afastamento=18)


    def _capa(self, b: float, h: float) -> list[list[tuple[float, float]]]:
        """PRE.4c: o concreto moldado no local sobre a peça, com as cores do 3D."""
        v = {c: self.valores.get(c) for c in ("capa_h", "capa_b", "capa_alma_h", "capa_alma_b")}
        if self.tipo != "viga" or self.valores.get("moldada_no_local") is True or any(
                x is not None and not isinstance(x, (int, float)) for x in v.values()):
            return []
        us = [x for x, y in self._secao_da_viga(b, h) if y > h - 1e-6]
        mesa = max((v["capa_h"] or 0.0) * 100, 0.0)
        total, centro, face = max((v["capa_alma_h"] or 0.0) * 100, mesa), (min(us) + max(us)) / 2, max(us) - min(us)
        saida = []
        for largura, y0, y1 in ((v["capa_alma_b"], h, h + total - mesa), (v["capa_b"], h + total - mesa, h + total)):
            meia = (face if largura is None else largura * 100) / 2
            if y1 - y0 > 1e-6 and meia > 0:
                saida.append([(centro - meia, y0), (centro + meia, y0), (centro + meia, y1), (centro - meia, y1)])
        return saida

    def _secao_da_viga(self, b: float, h: float) -> list[tuple[float, float]]:
        """PRE.4b: a seção da peça pré-moldada, vista do início para o fim da viga; retangular enquanto não couber."""
        from estructo.geometria import secoes_pecas as sp
        v = self.valores
        medidas = {c.removeprefix("peca_"): v[c] for c in self.CAMPOS if c.startswith("peca_") and c in v}
        if v.get("moldada_no_local") is not True and v.get("secao_peca") in sp.FORMAS:
            try:
                pontos = sp.contorno(sp.SecaoPeca(v["secao_peca"], **medidas), b / 100, h / 100)
                return [(b - x * 100, y * 100) for x, y in pontos]
            except (sp.SecaoInvalida, TypeError):          # medida em branco, inválida ou com vários valores
                pass
        return [(0, 0), (b, 0), (b, h), (0, h)]


class CroquiChumbamento(Croqui):
    """FR.8: a viga chegando no elemento de concreto existente. À esquerda, o corte longitudinal: elemento hachurado, furos com resina
    (âmbar) e as barras embutidas hef; à direita, a seção da viga na face do elemento, com o estribo e as barras na
    posição do cálculo, as cotas de bw, h e do afastamento. Sem resultado em dia: uma barra só no meio da altura, em
    cinza, e a seção sem barras. Só desenha a entrada e o resultado do núcleo (`concreto.chumbamento`)."""

    COMPRIMENTO_VIGA = 55.0       # cm de viga desenhados no corte (a viga continua: linha de interrupção)
    VAO = 34.0                    # cm entre o corte e a seção

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiChumbamento")
        self.setMinimumHeight(300)
        self.margem = 30.0
        self.margem_direita = 40.0
        self.margem_baixo = 56.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado=None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def _valido(self) -> bool:
        d = self.dados
        return d is not None and d.bw > 0 and d.h > 0 and d.hef > 0 and d.phi > 0

    def _medidas(self):
        d = self.dados
        bw, h, hef = d.bw * 100, d.h * 100, d.hef * 100
        espessura = max(hef + 12.0, 30.0)               # elemento desenhado (a espessura real não entra no cálculo)
        return bw, h, hef, espessura

    def caixa(self) -> QRectF | None:
        if not self._valido():
            return None
        bw, h, _hef, esp = self._medidas()
        x1 = self.COMPRIMENTO_VIGA + self.VAO + bw
        return QRectF(-esp - 4, -14, x1 + esp + 8, h + 28)

    def desenhar(self, p: QPainter) -> None:
        d, r = self.dados, self.resultado
        bw, h, hef, esp = self._medidas()
        lv = self.COMPRIMENTO_VIGA
        # elemento existente (corte), um pouco acima e abaixo da viga
        self.concreto(p, [(-esp, -12), (0, -12), (0, h + 12), (-esp, h + 12)])
        # viga (vista lateral, sem hachura), com a linha de interrupção na ponta direita
        p.setPen(QPen(self.cor("texto"), 1.6))
        p.setBrush(QBrush(self.cor("bloco_concreto")))
        p.drawPolygon(QPolygonF([self.tela(0, 0), self.tela(lv, 0), self.tela(lv, h), self.tela(0, h)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self.cor("fundo_campo"), 3))
        p.drawLine(self.tela(lv, -1), self.tela(lv, h + 1))
        p.setPen(QPen(self.cor("texto"), 1.2))
        zz = [(lv, -2), (lv, h * 0.42), (lv - 2.5, h * 0.47), (lv + 2.5, h * 0.53), (lv, h * 0.58), (lv, h + 2)]
        for a, b in itertools.pairwise(zz):
            p.drawLine(self.tela(*a), self.tela(*b))
        # linhas das barras (com o resultado em dia: as do cálculo; sem: uma, cinza, no meio)
        if r is not None:
            alturas = sorted({round(y * 100, 3) for _x, y in r.posicoes})
            cor_barra = QColor(COR_ACO)
        else:
            alturas = [h / 2]
            cor_barra = self.cor("texto_secundario")
        furo = d.furo / 10.0                             # cm
        for y in alturas:
            # furo com resina (âmbar), da face até hef
            meia = max(furo * self.esc, 7.0) / 2.0        # px: o furo real (2 cm) sumiria na escala da figura
            a, b = self.tela(-hef, y), self.tela(0, y)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(self.cor("ambar")))
            p.drawRect(QRectF(a.x(), a.y() - meia, b.x() - a.x(), 2 * meia))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(cor_barra, 2.2))
            p.drawLine(self.tela(-hef + 0.6, y), self.tela(lv - 5, y))
        # cotas do corte
        self.cota(p, (-hef, -12), (0, -12), f"hef = {_f(hef * 10)} mm", afastamento=-16)
        self.rotulo(p, self.tela(-esp, h + 12) + QPointF(0, -10), "CONCRETO EXISTENTE", "texto_secundario")
        self.rotulo(p, self.tela(0, h) + QPointF(6, -10), "VIGA", "texto_secundario")
        # seção na face do elemento
        x0 = lv + self.VAO
        self.concreto(p, [(x0, 0), (x0 + bw, 0), (x0 + bw, h), (x0, h)])
        c = d.cobrimento * 100
        t = d.phi_estribo / 10.0
        p.setPen(QPen(self.cor("texto_secundario"), 1.2))
        p.drawRoundedRect(QRectF(self.tela(x0 + c + t / 2, h - c - t / 2), self.tela(x0 + bw - c - t / 2, c + t / 2)),
                          3, 3)
        if r is not None:
            for x, y in r.posicoes:
                self.barra(p, x0 + x * 100, y * 100, d.phi)
            if r.colunas == 2:                           # afastamento eixo a eixo, junto da linha de cima, por dentro
                xs = sorted({x * 100 for x, _y in r.posicoes})
                ycima = max(y for _x, y in r.posicoes) * 100
                self.cota(p, (x0 + xs[0], ycima), (x0 + xs[-1], ycima), f"{_f(r.afastamento * 100)}",
                          afastamento=-12)
        self.cota(p, (x0, 0), (x0 + bw, 0), f"bw = {_f(bw)}", afastamento=-16)
        self.cota(p, (x0 + bw, 0), (x0 + bw, h), f"h = {_f(h)}", afastamento=-20)
        self.rotulo(p, self.tela(x0, h) + QPointF(0, -10), "SEÇÃO", "texto_secundario")

    def rodape(self) -> list[tuple[str, str]]:
        if not self._valido():
            return []
        d, r = self.dados, self.resultado
        linhas = [(f"{d.nome} · furo ø{_f(d.furo, 1)} mm com resina · existente C{_f(d.fck)} · cotas em cm", "texto")]
        if r is not None:
            linhas.append((f"━ {r.descricao} chumbadas, s = {_f(r.afastamento * 100)} cm, hef {_f(d.hef * 1000)} mm",
                           "vermelho"))
        return linhas


class CroquiConsolo(Croqui):
    """P.12e1: o corte do consolo saindo do pilar, com a almofada, as reações, as cotas e, com o resultado em dia, as
    armaduras (tirante, costura e estribos). Só desenha a entrada e o resultado de `concreto.consolo`."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiConsolo")
        self.setMinimumHeight(300)
        self.margem = 34.0
        self.margem_direita = 60.0
        self.margem_baixo = 44.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado=None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def valido(self) -> bool:
        d = self.dados
        return d is not None and min(d.b, d.comprimento, d.h_ponta, d.pilar) > 0 and 0 < d.a < d.comprimento

    def caixa(self) -> QRectF | None:
        if not self.valido():
            return None
        d = self.dados
        h, p = d.h * 100, d.pilar * 100
        acima = max(1.6 * h, h + d.pino.altura * 100 if d.pino else 0.0)
        return QRectF(-p, -0.35 * h, p + d.comprimento * 100, acima + 0.35 * h)

    def desenhar(self, p: QPainter) -> None:
        d, r = self.dados, self.resultado
        h, hp, comp, lado, a = (v * 100 for v in (d.h, d.h_ponta, d.comprimento, d.pilar, d.a))
        y0, y1 = -0.35 * h, 1.6 * h
        self.concreto(p, [(-lado, y0), (0, y0), (0, 0), (comp, h - hp), (comp, h), (0, h), (0, y1), (-lado, y1)])
        topo = h
        if d.almofada is not None:
            pa, topo = d.almofada.a * 50, h + max(d.almofada.altura * 100, 4.0 / self.esc)       # visível em qualquer escala
            p.setPen(QPen(self.cor("texto"), 1.2))
            p.setBrush(QBrush(self.cor("texto_secundario")))
            p.drawRect(QRectF(self.tela(a - pa, topo), self.tela(a + pa, h)))
            p.setBrush(Qt.BrushStyle.NoBrush)
        if r is not None:
            self._armaduras(p, d, r)
        if d.pino is not None:
            x, alto, m = d.pino.x * 100, h + d.pino.altura * 100, d.pino.phi / 20
            p.setPen(QPen(self.cor("texto_secundario"), 1.2))
            p.drawPolyline([self.tela(x - m, h), self.tela(x - m, alto), self.tela(x + m, alto), self.tela(x + m, h)])
        # reações: a vertical e a horizontal para fora do pilar
        base, ponta = self.tela(a, topo), self.tela(a, topo + 0.32 * h)
        p.setPen(QPen(self.cor("petroleo"), 2.0))
        p.drawLine(ponta, base)
        p.drawLine(ponta, ponta + QPointF(34, 0))
        for q, dx, dy in ((base, 4, -7), (ponta + QPointF(34, 0), -7, 4)):
            p.drawLine(q, q + QPointF(dx, dy))
            p.drawLine(q, q + (QPointF(-dx, dy) if dy < 0 else QPointF(dx, -dy)))
        self.rotulo(p, ponta + QPointF(-6, -4), "Fk", alinhamento=Qt.AlignmentFlag.AlignRight)
        self.rotulo(p, ponta + QPointF(38, 0), "Hk")
        self.cota(p, (0, h), (a, h), f"a {_f(a, 1)}", afastamento=(topo + 0.42 * h - h) * self.esc)
        self.cota(p, (0, 0), (comp, 0), f"{_f(comp, 1)}", afastamento=-14)
        self.cota(p, (comp, h - hp), (comp, h), f"{_f(hp, 1)}", afastamento=-16)
        self.cota(p, (comp, 0), (comp, h), f"h = {_f(h, 1)}", afastamento=-44)
        self.cota(p, (-lado, y0), (0, y0), f"{_f(lado, 1)}", afastamento=-14)

    def _armaduras(self, p: QPainter, d, r) -> None:
        c, h, comp, lado = (v * 100 for v in (d.cobrimento, d.h, d.comprimento, d.pilar))

        def fundo(x: float) -> float:
            return d.h_misula * 100 * x / comp
        p.setPen(QPen(self.cor("petroleo"), 1.2))
        for x in r.x_estribos:
            p.drawLine(self.tela(x * 100, h - c), self.tela(x * 100, fundo(x * 100) + c))
        p.setPen(QPen(self.cor("ambar"), 1.4))
        for y in r.y_costura:
            fim = r.fim_costura(y) * 100
            p.drawLine(self.tela(-lado + c, y * 100), self.tela(fim, y * 100))
        y = h - c - r.phi / 20
        p.setPen(QPen(QColor(COR_ACO), 2.4))
        p.drawPolyline([self.tela(-lado + c, y - 0.7 * h), self.tela(-lado + c, y), self.tela(comp - c, y)])
        p.setBrush(QBrush(QColor(COR_ACO)))
        p.drawEllipse(self.tela(comp - c - 1, y - 1.5), 2.5, 2.5)               # a barra soldada na ponta
        p.setBrush(Qt.BrushStyle.NoBrush)

    def rodape(self) -> list[tuple[str, str]]:
        if not self.valido():
            return []
        linhas = [(f"{self.dados.nome} · largura {_f(self.dados.b * 100, 1)} · cotas em cm", "texto")]
        if self.resultado is not None:
            linhas.append(("━ " + " · ".join(self.resultado.descricao), "vermelho"))
        return linhas


class CroquiLigacao(Croqui):
    """PRE.6c: a ponta da viga no consolo do pilar, com a armadura de cima que o atravessa, o centro de giro, La, h e d. Só desenha os
    dados de `concreto.ligacao_viga_pilar`; o consolo é ilustrativo."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiLigacao")
        self.setMinimumHeight(280)
        self.margem = 34.0
        self.margem_direita = 74.0
        self.margem_baixo = 40.0
        self.dados = None

    def definir(self, dados) -> None:
        self.dados = dados
        self.update()

    def valido(self) -> bool:
        d = self.dados
        return d is not None and min(d.b, d.h, d.vao, d.lef) > 0 and 0 < d.d_linha < d.h

    def medidas(self) -> tuple[float, float, float, float]:
        """(lado do pilar, La, comprimento do consolo, trecho desenhado da viga) em cm. O lado do pilar sai de L, Lef e La."""
        d = self.dados
        lado = 100 * ((d.vao - d.lef) - 2 * d.la)
        la = d.la * 100
        return (lado if 15 <= lado <= 200 else 40.0), la, max(1.6 * la, 15.0), max(1.6 * d.h * 100, 2.6 * la)

    @property
    def metalico(self) -> bool:
        return self.dados.tipologia == 6

    def caixa(self) -> QRectF | None:
        if not self.valido():
            return None
        lado, _la, _cons, trecho = self.medidas()
        h = self.dados.h * 100
        return QRectF(-lado - 0.45 * trecho, -0.85 * h, lado + 1.45 * trecho, 2.1 * h)

    def desenhar(self, p: QPainter) -> None:
        d = self.dados
        lado, la, cons, trecho = self.medidas()
        h, dl = d.h * 100, d.d_linha * 100
        y0, y1, folga = -0.7 * h, 1.2 * h, 2.0
        for s, x0 in ((1, 0.0), (-1, -lado)):
            fim = trecho if s > 0 else 0.4 * trecho
            self.concreto(p, [(x0 + s * folga, 0), (x0 + s * fim, 0), (x0 + s * fim, h), (x0 + s * folga, h)], hachura=False)
        pilar = [(-lado, y0), (0, y0), (0, y1), (-lado, y1)]
        if not self.metalico:
            pilar = [(-lado, y0), (0, y0), (0, -0.5 * h), (cons, -0.28 * h), (cons, -1.5), (0, -1.5), (0, y1), (-lado, y1),
                     (-lado, -1.5), (-lado - cons, -1.5), (-lado - cons, -0.28 * h), (-lado, -0.5 * h)]
        self.concreto(p, pilar)
        p.setPen(QPen(self.cor("texto"), 1.2))
        p.setBrush(QBrush(self.cor("texto_secundario")))
        if self.metalico:
            p.drawRect(QRectF(self.tela(-lado - cons, 0.42 * h), self.tela(cons, 0.27 * h)))
        else:
            for x in (la, -lado - la):
                p.drawRect(QRectF(self.tela(x - 0.18 * cons, 0.0), self.tela(x + 0.18 * cons, -1.5)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        y = h - dl
        p.setPen(QPen(QColor(COR_ACO), 2.6))
        p.drawLine(self.tela(-lado - 0.4 * trecho, y), self.tela(0.75 * trecho, y))
        giro = self.tela(la, 0.0 if not self.metalico else 0.345 * h)
        p.setPen(QPen(self.cor("petroleo"), 2.0))
        p.drawEllipse(giro, 5.0, 5.0)
        # o momento negativo na ponta da viga
        arco = QRectF(self.tela(0.36 * trecho, 0.78 * h), self.tela(0.36 * trecho + 0.42 * h, 0.36 * h))
        p.drawArc(arco, -60 * 16, 220 * 16)
        ponta = arco.center() + QPointF(arco.width() / 2 * math.cos(math.radians(160)), -arco.height() / 2 * math.sin(math.radians(160)))
        p.drawLine(ponta, ponta + QPointF(-3, -8))
        p.drawLine(ponta, ponta + QPointF(8, -4))
        self.rotulo(p, arco.center(), "M", alinhamento=Qt.AlignmentFlag.AlignHCenter)
        if la > 0:
            self.cota(p, (0, -0.28 * h), (la, -0.28 * h), f"La {_f(la, 1)}", afastamento=-(0.55 * h * self.esc))
        self.cota(p, (trecho, 0), (trecho, h), f"h = {_f(h, 1)}", afastamento=-44)
        self.cota(p, (trecho, 0), (trecho, y), f"d = {_f(h - dl, 1)}", afastamento=-14)

    def rodape(self) -> list[tuple[str, str]]:
        if not self.valido():
            return []
        d = self.dados
        barras = (f"━ {d.n_dentro} ø{d.phi_dentro:g} pelo pilar" + (f" + {d.n_fora} ø{d.phi_fora:g} ao lado" if d.n_fora else "")).replace(".", ",")
        return [("○ centro de giro · cotas em cm · consolo ilustrativo", "texto"), (barras, "vermelho")]


class CroquiBloco(Croqui):
    """07/12/2026 (Eng. Rodrigo): bloco sobre estacas da calculadora, vivo com os campos de geometria (sem calcular).
    Corte ao longo de x (bloco h, estacas abaixo com o embutimento, pilar acima) e planta acima (contorno, estacas
    tracejadas numeradas, pilar). Só desenha o `Bloco` que `arranjos.bloco_padrao` monta dos campos."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiBloco")
        self.setMinimumHeight(330)
        self.margem = 30.0
        self.margem_direita = 30.0
        self.bloco = None

    def definir(self, bloco) -> None:
        self.bloco = bloco
        self.update()

    def _medidas(self):
        b = self.bloco
        xs = [x * 100 for x, _ in b.contorno]
        ys = [y * 100 for _, y in b.contorno]
        h = b.altura * 100
        trecho = max(0.6 * h, 40.0)                          # estaca visível abaixo do bloco no corte
        topo = h + max(0.4 * h, 30.0)                        # pilar acima do bloco no corte
        vao = max(0.2 * (max(ys) - min(ys)), 50.0)           # entre o corte e a planta (cotas)
        return min(xs), max(xs), min(ys), max(ys), h, trecho, topo, vao

    def caixa(self) -> QRectF | None:
        if self.bloco is None:
            return None
        x0, x1, y0, y1, _h, trecho, topo, vao = self._medidas()
        return QRectF(x0 - 10, -trecho - 10, x1 - x0 + 20, trecho + topo + vao + (y1 - y0) + 40)

    def desenhar(self, p: QPainter) -> None:
        b = self.bloco
        x0, x1, y0, y1, h, trecho, topo, vao = self._medidas()
        emb = b.embutimento * 100
        # corte ao longo de x: estacas (as de y mais próximo do eixo), bloco e pilar
        vistas = sorted({round(e.x * 100, 3): e for e in sorted(b.estacas, key=lambda e: -abs(e.y))}.values(),
                        key=lambda e: e.x)
        for e in vistas:
            r = e.diametro * 50
            self.concreto(p, [(e.x * 100 - r, -trecho), (e.x * 100 + r, -trecho), (e.x * 100 + r, emb),
                              (e.x * 100 - r, emb)], hachura=False)
        self.concreto(p, [(x0, 0), (x1, 0), (x1, h), (x0, h)])
        pil = b.pilares[0].contorno()
        px = [x * 100 for x, _ in pil]
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(self.cor("bloco_pilar"))
        p.drawRect(QRectF(self.tela(min(px), topo), self.tela(max(px), h)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        self.cota(p, (x1, 0), (x1, h), f"h = {_f(h)}", afastamento=-22)
        self.rotulo(p, self.tela(x0, topo) + QPointF(0, -10), "CORTE", "texto_secundario")
        # planta acima do corte (origem do bloco no centro do estaqueamento)
        dy = topo + vao - y0
        self.concreto(p, [(x * 100, y * 100 + dy) for x, y in b.contorno], hachura=False)
        for k, e in enumerate(b.estacas, 1):
            c = self.tela(e.x * 100, e.y * 100 + dy)
            r = e.diametro * 50 * self.esc
            p.setPen(QPen(self.cor("texto_secundario"), 1.2, Qt.PenStyle.DashLine))
            p.drawEllipse(c, r, r)
            p.setPen(self.cor("texto_secundario"))
            p.drawText(QRectF(c.x() - 20, c.y() - 9, 40, 18), Qt.AlignmentFlag.AlignCenter, f"E{k}")
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(self.cor("bloco_pilar"))
        p.drawPolygon(QPolygonF([self.tela(x * 100, y * 100 + dy) for x, y in pil]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        self.cota(p, (x0, y1 + dy), (x1, y1 + dy), f"{_f(x1 - x0)}", afastamento=18)
        self.cota(p, (x0, y1 + dy), (x0, y0 + dy), f"{_f(y1 - y0)}", afastamento=-20)
        self.rotulo(p, self.tela(x0, y1 + dy) + QPointF(0, -48), "PLANTA", "texto_secundario")

    def rodape(self) -> list[tuple[str, str]]:
        if self.bloco is None:
            return []
        n = len(self.bloco.estacas)
        return [(f"{n} estacas Ø {_f(self.bloco.estacas[0].diametro * 100)} cm · medidas em cm", "texto_secundario")]


class CroquiDente(Croqui):
    """PRE.12: a elevação da ponta da viga, com o dente ou o apoio sem recorte, as cotas e, com o resultado em dia, os laços e os estribos. Só
    desenha a entrada e o resultado de `concreto.dente_gerber`."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiDente")
        self.setMinimumHeight(300)
        self.margem = 64.0
        self.margem_direita = 30.0
        self.margem_baixo = 44.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado=None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def valido(self) -> bool:
        d = self.dados
        return d is not None and min(d.b, d.h) > 0 and (d.dente is None or (d.dente[0] > 0 and 0 < d.dente[1] < d.h))

    def trecho(self) -> float:
        """m de viga mostrados."""
        d, r = self.dados, self.resultado
        minimo = (d.dente[0] if d.dente else 0.0) + 1.1 * d.h
        return max(minimo, r.ponta.alcance + 0.10) if r is not None else minimo

    def caixa(self) -> QRectF | None:
        return QRectF(0, 0, self.trecho() * 100, self.dados.h * 100) if self.valido() else None

    def desenhar(self, p: QPainter) -> None:
        d, r = self.dados, self.resultado
        L, h, v = self.trecho() * 100, d.h * 100, d.rebaixo * 100
        c = d.dente[0] * 100 if d.dente else 0.0
        self.concreto(p, [(L, 0), (c, 0), (c, v), (0, v), (0, h), (L, h)] if d.dente else [(L, 0), (0, 0), (0, h), (L, h)])
        if r is not None:
            self._armaduras(p, r)
        # a reação sob a ponta
        ponta = self.tela(c / 2 if d.dente else 8.0, v)
        p.setPen(QPen(self.cor("petroleo"), 2.0))
        p.drawLine(ponta + QPointF(0, 30), ponta)
        p.drawLine(ponta, ponta + QPointF(-5, 8))
        p.drawLine(ponta, ponta + QPointF(5, 8))
        self.rotulo(p, ponta + QPointF(7, 24), "Vd")
        if d.dente:
            self.cota(p, (0, v), (0, h), _f(h - v, 1), afastamento=16)
            self.cota(p, (c, 0), (c, v), _f(v, 1), afastamento=c * self.esc + 16)
            self.cota(p, (0, h), (c, h), _f(c, 1), afastamento=12)
        self.cota(p, (0, 0), (0, h), _f(h, 1), afastamento=38 if d.dente else 16)

    def _armaduras(self, p: QPainter, r) -> None:
        from estructo.aplicacoes.viga_pre_moldada_desenho import lugares_dos_verticais
        d = r.dados
        cob, h = d.cobrimento * 100, d.h * 100
        p.setPen(QPen(self.cor("petroleo"), 1.3))
        for peca, xs in lugares_dos_verticais(r.ponta).items():
            pe = cob + (d.rebaixo * 100 if peca == "estribos" else 0.0)
            for x in xs:
                p.drawLine(self.tela(x * 100, pe), self.tela(x * 100, h - cob))
        for peca, cor, largo in (("costura", self.cor("ambar"), 1.6), ("adicionais", self.cor("ambar"), 1.6), ("tirante", QColor(COR_ACO), 2.6)):
            x = r.pecas.get(peca)
            if x is None:
                continue
            x0 = cob + (d.dente[0] * 100 if d.dente and peca == "adicionais" else 0.0)
            p.setPen(QPen(cor, largo))
            for y in x.y:
                p.drawLine(self.tela(x0, y * 100), self.tela(x0 + x.perna_cm, y * 100))

    def rodape(self) -> list[tuple[str, str]]:
        if not self.valido():
            return []
        d = self.dados
        return [(f"{d.nome} · {'dente Gerber' if d.dente else 'apoio sem recorte'} · largura {_f(d.b * 100, 1)} · cotas em cm", "texto")]


class CroquiCalice(Croqui):
    """PRE.14: o corte do cálice no plano x, com o pilar, o enchimento, as cotas e, com o resultado em dia, os laços, as barras de canto, os
    grampos e a suspensão. Só desenha a entrada e o resultado de `concreto.calice`."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiCalice")
        self.setMinimumHeight(300)
        self.margem = 58.0
        self.margem_direita = 74.0
        self.margem_baixo = 40.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado=None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def valido(self) -> bool:
        d = self.dados
        return d is not None and min(d.hx, d.hy, d.lemb, d.altura) > 0 and d.fundo > 0 and d.colarinho <= d.furo

    def bordas(self) -> tuple[float, float]:
        """cm, do eixo do pilar à borda da base em x e em y (nunca por dentro do colarinho)."""
        d = self.dados
        return max(d.lado_x, d.ext_x) * 50, max(d.lado_y, d.ext_y) * 50

    def caixa(self) -> QRectF | None:
        if not self.valido():
            return None
        d, (bx, _by) = self.dados, self.bordas()
        topo = (d.altura + d.colarinho) * 100
        return QRectF(-bx, 0, 2 * bx, topo + 0.5 * d.hx * 100 + 10)

    def desenhar(self, p: QPainter) -> None:
        d, r = self.dados, self.resultado
        (bx, _by), h, col = self.bordas(), d.altura * 100, d.colarinho * 100
        topo, fundo, furo, ext, hx = h + col, d.fundo * 100, d.furo_x * 50, d.ext_x * 50, d.hx * 50
        base = topo - d.lemb * 100
        fora = [(-bx, 0), (bx, 0), (bx, h), (ext, h), (ext, topo)] if col > 0 else [(-bx, 0), (bx, 0), (bx, h)]
        self.concreto(p, fora + [(furo, topo), (furo, fundo), (-furo, fundo), (-furo, topo)] + [(-x, y) for x, y in fora[:1:-1]])
        # enchimento e pilar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self.cor("texto_secundario"), Qt.BrushStyle.Dense5Pattern))
        p.drawRect(QRectF(self.tela(-furo, topo), self.tela(furo, fundo)))
        alto = topo + 0.5 * d.hx * 100 + 10
        p.setBrush(QBrush(self.cor("bloco_pilar")))
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.drawRect(QRectF(self.tela(-hx, alto), self.tela(hx, base)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if r is not None:
            self._armaduras(p, r)
        eixo = self.tela(0, alto)
        p.setPen(QPen(self.cor("petroleo"), 2.0))
        p.drawLine(eixo + QPointF(0, -30), eixo)
        p.drawLine(eixo, eixo + QPointF(-5, -8))
        p.drawLine(eixo, eixo + QPointF(5, -8))
        self.rotulo(p, eixo + QPointF(8, -22), "Nd, Md, Vd")
        self.cota(p, (-hx, base), (-hx, topo), f"embut. {_f(d.lemb * 100, 1)}", afastamento=(bx - hx) * self.esc + 14)
        self.cota(p, (bx, 0), (bx, h), f"{_f(h, 1)}", afastamento=-16)
        if col > 0:
            self.cota(p, (ext, h), (ext, topo), f"{_f(col, 1)}", afastamento=-(bx - ext) * self.esc - 16)
        self.cota(p, (furo, topo), (ext, topo), f"{_f(d.hc * 100, 1)}", afastamento=12)
        self.cota(p, (-ext, topo), (-furo, topo), f"{_f(d.hc * 100, 1)}", afastamento=12)
        self.cota(p, (-hx, alto), (hx, alto), f"{_f(d.hx * 100, 1)}", afastamento=-8 if self.esc * hx > 20 else 8)
        self.cota(p, (0, 0), (0, fundo), f"{_f(fundo, 1)}", afastamento=0)
        self.cota(p, (-bx, 0), (bx, 0), f"{_f(2 * bx, 1)}", afastamento=-14)

    def _armaduras(self, p: QPainter, r) -> None:
        from estructo.aplicacoes import calice_desenho as cd
        d = r.dados
        c, ci, topo = d.cobrimento * 100, d.cobrimento_int * 100, (d.altura + d.colarinho) * 100
        a, b = d.furo_x * 50 + ci, d.ext_x * 50 - c
        p.setPen(QPen(self.cor("petroleo"), 1.3))
        perna = topo - c - cd.perna_do_grampo(r) * 100
        for s in (-1, 1):
            p.drawPolyline([self.tela(s * x, y) for x, y in ((a, perna), (a, topo - c), (b, topo - c), (b, perna))])
        p.setPen(QPen(QColor(COR_ACO), 2.4))
        pe, dobra = d.cobrimento_fundo * 100, r.pe_canto * (-100 if cd.pe_para_dentro(r) else 100)
        for s in (-1, 1):
            p.drawPolyline([self.tela(s * (b - 1 + dobra), pe), self.tela(s * (b - 1), pe), self.tela(s * (b - 1), topo - c)])
        if r.n_susp:
            base, alt = (v * 100 for v in cd.suspensao(r, "x"))
            y = (d.fundo - cd.suspensao_abaixo(r)) * 100
            p.setPen(QPen(self.cor("ambar"), 1.6))
            p.drawPolyline([self.tela(x, z) for x, z in ((-base / 2, y + alt), (-base / 2, y), (base / 2, y), (base / 2, y + alt))])
        for phi, niveis in ((r.phi_h, r.niveis[0]), (r.phi_h2, r.niveis[1])):
            for prof in niveis:
                for x in (a + 0.5, b - 0.5):
                    self.barra(p, x, topo - prof * 100, phi)
                    self.barra(p, -x, topo - prof * 100, phi)

    def rodape(self) -> list[tuple[str, str]]:
        if not self.valido():
            return []
        linhas = [(f"{self.dados.nome} · corte no plano x · interface {self.dados.interface.lower()} · cotas em cm", "texto")]
        if self.resultado is not None:
            linhas.append(("━ " + " · ".join(self.resultado.descricao), "vermelho"))
        return linhas
