"""Q.8a: planta 2D do bloco isolado (QPainter). Contorno do bloco, estacas com a reação da combinação, pilares e a
projeção das barras da treliça (vermelho comprimido, azul tracionado, espessura ∝ |F|), com a força nos tirantes.

Q.8b3: camada "aproveitamento": estaca pintada pelo R/adm da envoltória (`vista.cor_aproveitamento`), com a taxa e a
combinação crítica no rótulo e a legenda no canto.

Q.8b6: cortes 2D. A mesma vista desenha a planta (x, y) ou um corte vertical, x–z ou y–z, com a projeção de todas
as barras da treliça no plano do corte (bloco de 0 a h, arranque dos pilares, estacas com o fuste desenhado) e as
cotas da largura e da altura do bloco.

Q.8b8: camada "cotas" (planta e cortes): na planta, cotas em cadeia das estacas e total do bloco em x (acima) e em y
(à esquerda); troca do rótulo das estacas entre a reação da combinação e a envoltória (máx e mín, com a combinação de
cada uma).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo.fundacoes.blocos import vista as vb
from estructo_ui.tema import CORES

MARGEM = 46
# vista: (título, eixo horizontal, eixo vertical) — 0 = x, 1 = y, 2 = z
VISTAS = {"planta": ("Planta", 0, 1), "corte_xz": ("Corte x–z (todas as barras projetadas)", 0, 2),
          "corte_yz": ("Corte y–z (todas as barras projetadas)", 1, 2)}


def _token(hexa: str, alfa: int = 255) -> QColor:
    """Cor do tema (Q.8b9: tokens em `estructo_ui.tema.Cores`) com transparência."""
    c = QColor(hexa)
    c.setAlpha(alfa)
    return c


def _cor(rgb, alfa=255) -> QColor:
    return QColor(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), alfa)


def juntar_rotulos(rotulos: list[tuple[QPointF, str, QColor]], tol: float = 6.0) -> list[tuple[QPointF, str, QColor]]:
    """Rótulos no mesmo lugar (barras que se sobrepõem na projeção do corte) viram um só, com os valores
    diferentes separados por « / » (ex.: os dois tirantes de y no corte x–z, 28,9 e 40,9)."""
    grupos: list[list] = []
    for q, txt, cor in rotulos:
        for g in grupos:
            if abs(g[0].x() - q.x()) <= tol and abs(g[0].y() - q.y()) <= tol:
                if txt not in g[1]:
                    g[1].append(txt)
                break
        else:
            grupos.append([q, [txt], cor])
    return [(q, " / ".join(txts), cor) for q, txts, cor in grupos]


class PlantaBloco(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cena: vb.CenaBloco | None = None
        self.reacoes: dict[str, float] = {}
        self.sufixo_reacao = ""                   # " (c/ PP)" quando a reação inclui o peso próprio
        self.aproveitamento: dict[str, tuple[float | None, str]] = {}   # id -> (R/adm da envoltória, comb. crítica)
        self.camadas = {"bielas", "tirantes", "nodal", "rotulos", "aproveitamento", "cotas"}
        self.envoltoria: dict[str, tuple[float, str, float, str]] = {}   # id -> (R máx, comb., R mín, comb.), kN
        self.reacoes_da_envoltoria = False        # Q.8b8: rótulo das estacas com a envoltória em vez da combinação
        self.destaque: str | None = None          # P.12d1: barra escolhida na tabela (BarraCena.nome)
        self.rotulos_so_destaque = False
        self.vista = "planta"                     # Q.8b6: "planta", "corte_xz" ou "corte_yz"
        self.setMinimumSize(320, 260)

    def mudar_vista(self, vista: str) -> None:
        if vista not in VISTAS:
            raise ValueError(f"vista desconhecida: {vista}")
        self.vista = vista
        self.update()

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
        return _token(CORES.bloco_estaca, 120)

    def mostrar_envoltoria(self, ligar: bool) -> None:
        self.reacoes_da_envoltoria = ligar
        self.update()

    def texto_estaca(self, id_: str) -> str:
        if self.reacoes_da_envoltoria and id_ in self.envoltoria:
            rmax, cmax, rmin, cmin = self.envoltoria[id_]
            f = lambda v: un.formatar_grandeza(v, "forca", com_unidade=True)
            curto = lambda nome: nome.split(" (")[0]       # «ELU8 (permanentes favoráveis)» → «ELU8»
            return f"{id_}\nmáx {f(rmax)} ({curto(cmax)})\nmín {f(rmin)} ({curto(cmin)})"
        txt = id_ + (f"\n{un.formatar_grandeza(self.reacoes[id_], 'forca', com_unidade=True)}{self.sufixo_reacao}" if id_ in self.reacoes else "")
        if "aproveitamento" in self.camadas and id_ in self.aproveitamento:
            taxa, comb = self.aproveitamento[id_]
            txt += "\nR/adm sem admissível" if taxa is None else f"\nR/adm env. {taxa:.2f}".replace(".", ",") + f" ({comb})"
        return txt

    def _transformacao(self):
        c = self.cena
        _, iu, iv = VISTAS[self.vista]
        if iv == 1:                                          # planta
            us = [x for p in c.prismas for x, _ in p.contorno] + [k.a[0] for k in c.cilindros]
            vs = [y for p in c.prismas for _, y in p.contorno] + [k.a[1] for k in c.cilindros]
        else:                                                # corte: bloco, arranque e fuste das estacas
            us = [q[iu] for p in c.prismas for q in p.contorno]
            us += [k.a[iu] + s * k.raio for k in c.cilindros for s in (-1, 1)]
            vs = [p.z0 for p in c.prismas] + [p.z1 for p in c.prismas] + [k.b[2] for k in c.cilindros]
        x0, x1, y0, y1 = min(us), max(us), min(vs), max(vs)
        w, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        m = MARGEM + (14 if "cotas" in self.camadas else 0)          # espaço das duas linhas de cota
        esc = min((self.width() - 2 * m) / w, (self.height() - 2 * m - 18) / h)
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
        pintor.drawText(QRectF(10, 6, self.width() - 20, 18), Qt.AlignmentFlag.AlignLeft, VISTAS[self.vista][0])
        pintor.setFont(self.font())
        if self.cena is None:
            pintor.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem bloco")
            return
        if self.vista != "planta":
            self._corte(pintor)
            return
        T, esc = self._transformacao()
        c = self.cena
        for p in c.prismas:
            poli = QPolygonF([T(x, y) for x, y in p.contorno])
            if p.tipo == "bloco":
                pintor.setPen(QPen(QColor(CORES.texto), 1.6))
                pintor.setBrush(QColor(CORES.bloco_concreto))
            else:
                pintor.setPen(QPen(QColor(CORES.texto), 1.2))
                pintor.setBrush(_token(CORES.bloco_pilar, 170))
            pintor.drawPolygon(poli)
        for k in c.cilindros:
            centro = T(k.a[0], k.a[1])
            r = k.raio * esc
            pintor.setPen(QPen(QColor(CORES.texto), 1.2, Qt.PenStyle.DashLine))
            pintor.setBrush(self.cor_estaca(k.id))
            pintor.drawEllipse(centro, r, r)
        for q, txt, cor in self._barras(pintor, T, 0, 1):
            self._rotulo(pintor, q, txt, cor)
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
        if "cotas" in self.camadas:
            self._cotas_planta(pintor, T)
        if "aproveitamento" in self.camadas and self.aproveitamento:
            self._legenda(pintor)

    def _barras(self, pintor: QPainter, T, iu: int, iv: int) -> list[tuple[QPointF, str, QColor]]:
        """Desenha as barras das camadas ligadas; devolve os rótulos (ponto, texto, cor) a pôr por cima."""
        c = self.cena
        tipos = {"biela": "bielas", "tirante": "tirantes", "superior": "tirantes", "arranque": "tirantes",
                 "suspensao": "tirantes", "nodal": "nodal"}
        larg_max = 7.0
        rotulos = []
        ordem = sorted(c.barras, key=lambda b: (b.tipo != "biela", abs(b.forca)))   # tirantes por cima
        for b in ordem:
            if tipos.get(b.tipo, "bielas") not in self.camadas or abs(b.forca) < 1e-6:
                continue
            a, d = T(b.a[iu], b.a[iv]), T(b.b[iu], b.b[iv])
            escolhida = self.destaque is not None and b.nome == self.destaque
            alfa = 200 if b.tipo == "biela" else 255
            if self.destaque is not None and not escolhida:
                alfa = 60
            cor = _cor(vb.cor_forca(b.forca, c.fmax), alfa)
            pen = QPen(cor, max(1.0, larg_max * vb.espessura(b.forca, c.fmax)) * (1.6 if escolhida else 1.0))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            if b.tipo == "biela":
                pen.setStyle(Qt.PenStyle.DashLine)
            pintor.setPen(pen)
            ponto = (a - d).manhattanLength() < 1.0
            if ponto:
                pintor.setBrush(cor)
                pintor.drawEllipse(a, 3.5, 3.5)
            else:
                pintor.drawLine(a, d)
            # no corte, a barra perpendicular ao plano vira ponto: a força dela aparece no outro corte
            pelo_criterio = (b.tipo in ("tirante", "superior") and abs(b.forca) >= 0.05 * c.fmax
                             and not self.rotulos_so_destaque and not (ponto and iv == 2))
            if "rotulos" in self.camadas and (escolhida or pelo_criterio) and b.tipo != "nodal":
                rotulos.append(((a + d) / 2, un.formatar_grandeza(b.forca, "forca"), _cor(vb.cor_forca(b.forca, c.fmax))))
        return rotulos

    def _corte(self, pintor: QPainter) -> None:
        """Q.8b6: corte vertical com a projeção de todas as barras no plano (x–z ou y–z)."""
        T, esc = self._transformacao()
        c = self.cena
        _, iu, _ = VISTAS[self.vista]
        bloco = next(p for p in c.prismas if p.tipo == "bloco")
        u0 = min(q[iu] for q in bloco.contorno)
        u1 = max(q[iu] for q in bloco.contorno)
        for k in c.cilindros:                                    # estacas atrás do bloco: fuste tracejado
            pintor.setPen(QPen(QColor(CORES.texto), 1.2, Qt.PenStyle.DashLine))
            pintor.setBrush(self.cor_estaca(k.id))
            r = k.raio
            pintor.drawPolygon(QPolygonF([T(k.a[iu] - r, k.a[2]), T(k.a[iu] + r, k.a[2]),
                                          T(k.b[iu] + r, k.b[2]), T(k.b[iu] - r, k.b[2])]))
        pintor.setPen(QPen(QColor(CORES.texto), 1.6))
        pintor.setBrush(QColor(CORES.bloco_concreto))
        pintor.drawPolygon(QPolygonF([T(u0, bloco.z0), T(u1, bloco.z0), T(u1, bloco.z1), T(u0, bloco.z1)]))
        for p in c.prismas:
            if p.tipo != "pilar":
                continue
            a0, a1 = min(q[iu] for q in p.contorno), max(q[iu] for q in p.contorno)
            pintor.setPen(QPen(QColor(CORES.texto), 1.2))
            pintor.setBrush(_token(CORES.bloco_pilar, 170))
            pintor.drawPolygon(QPolygonF([T(a0, p.z0), T(a1, p.z0), T(a1, p.z1), T(a0, p.z1)]))
        rotulos = self._barras(pintor, T, iu, 2)
        for q, txt, cor in juntar_rotulos(rotulos):        # barras sobrepostas na projeção: um rótulo só
            self._rotulo(pintor, q, txt, cor)
        pintor.setPen(QColor(CORES.texto))
        for p in c.prismas:
            if p.tipo == "pilar":
                q = T(sum(q[iu] for q in p.contorno) / len(p.contorno), (p.z0 + p.z1) / 2)   # dentro do arranque
                pintor.drawText(QRectF(q.x() - 40, q.y() - 8, 80, 16), Qt.AlignmentFlag.AlignCenter, p.id)
        nomes: dict[int, list[str]] = {}                       # estacas na mesma prumada: nomes juntos
        for k in c.cilindros:
            nomes.setdefault(round(k.b[iu] * 1000), []).append(k.id)
        for chave, ids in nomes.items():
            q = T(chave / 1000, min(k.b[2] for k in c.cilindros if k.id in ids))
            pintor.drawText(QRectF(q.x() - 60, q.y() + 2, 120, 16), Qt.AlignmentFlag.AlignHCenter, ", ".join(ids))
        topo = max(p.z1 for p in c.prismas)
        if "cotas" in self.camadas:
            self._cotas(pintor, T, u0, u1, bloco.z0, bloco.z1, topo)

    def cadeias(self) -> tuple[list[float], list[float]]:
        """Pontos das cotas em cadeia da planta: borda do bloco, eixos das estacas (sem repetir) e a outra borda, em x
        e em y (m)."""
        c = self.cena
        bloco = next(p for p in c.prismas if p.tipo == "bloco")
        saida = []
        for k in (0, 1):
            b0 = min(q[k] for q in bloco.contorno)
            b1 = max(q[k] for q in bloco.contorno)
            eixos = sorted({round(e.a[k], 4) for e in c.cilindros if b0 < e.a[k] < b1})
            saida.append([b0] + eixos + [b1])
        return saida[0], saida[1]

    def _cotas_planta(self, pintor: QPainter, T) -> None:
        xs, ys = self.cadeias()
        pintor.setPen(QPen(QColor(CORES.texto_secundario), 1))
        f = QFont(self.font())
        f.setPointSizeF(max(6.0, f.pointSizeF() - 1))
        pintor.setFont(f)
        topo = T(xs[0], ys[-1]).y()
        esq = T(xs[0], ys[0]).x()
        med = lambda v: un.formatar_grandeza(v, "comprimento", casas=2)
        total = lambda v: un.formatar_grandeza(v, "comprimento", casas=2, com_unidade=True)
        # x, acima do bloco: cadeia (mais perto) e total
        for y, pontos, rot in ((topo - 12, xs, med), (topo - 28, [xs[0], xs[-1]], total)):
            px = [T(x, ys[-1]).x() for x in pontos]
            pintor.drawLine(QPointF(px[0], y), QPointF(px[-1], y))
            for x in px:
                pintor.drawLine(QPointF(x, y - 4), QPointF(x, topo - 2))
                pintor.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))
            for a, b, va, vb_ in zip(px, px[1:], pontos, pontos[1:]):
                pintor.drawText(QRectF(a, y - 14, b - a, 13), Qt.AlignmentFlag.AlignHCenter, rot(vb_ - va))
        # y, à esquerda do bloco
        for x, pontos, rot in ((esq - 12, ys, med), (esq - 28, [ys[0], ys[-1]], total)):
            py = [T(xs[0], y).y() for y in pontos]
            pintor.drawLine(QPointF(x, py[0]), QPointF(x, py[-1]))
            for y in py:
                pintor.drawLine(QPointF(x - 4, y), QPointF(esq - 2, y))
                pintor.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))
            for a, b, va, vb_ in zip(py, py[1:], pontos, pontos[1:]):
                pintor.save()
                pintor.translate(x - 2, (a + b) / 2)
                pintor.rotate(-90)
                pintor.drawText(QRectF(-abs(a - b) / 2, -13, abs(a - b), 13), Qt.AlignmentFlag.AlignHCenter,
                                rot(vb_ - va))
                pintor.restore()
        pintor.setFont(self.font())

    def _cotas(self, pintor: QPainter, T, u0: float, u1: float, z0: float, z1: float, topo: float) -> None:
        """Largura do bloco (acima do arranque, fora do desenho) e altura (à direita) no corte (m)."""
        pintor.setPen(QPen(QColor(CORES.texto_secundario), 1))
        a, b = T(u0, z1), T(u1, z1)
        y = T(u0, topo).y() - 10
        pintor.drawLine(QPointF(a.x(), y), QPointF(b.x(), y))
        for x in (a.x(), b.x()):
            pintor.drawLine(QPointF(x, y - 4), QPointF(x, a.y() - 4))
            pintor.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))
        largura = un.formatar_grandeza(u1 - u0, "comprimento", casas=2, com_unidade=True)
        pintor.drawText(QRectF(a.x(), y - 16, b.x() - a.x(), 14), Qt.AlignmentFlag.AlignHCenter, largura)
        c, d = T(u1, z0), T(u1, z1)
        x = c.x() + 18
        pintor.drawLine(QPointF(x, c.y()), QPointF(x, d.y()))
        for yy in (c.y(), d.y()):
            pintor.drawLine(QPointF(c.x() + 4, yy), QPointF(x + 4, yy))
            pintor.drawLine(QPointF(x - 3, yy + 3), QPointF(x + 3, yy - 3))
        pintor.save()
        pintor.translate(x + 4, (c.y() + d.y()) / 2)
        pintor.rotate(-90)
        pintor.drawText(QRectF(-60, 0, 120, 14), Qt.AlignmentFlag.AlignHCenter,
                        "h = " + un.formatar_grandeza(z1 - z0, "comprimento", casas=2, com_unidade=True))
        pintor.restore()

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
        pintor.fillPath(caminho, _token(CORES.bloco_rotulo_fundo, 225))
        pintor.setPen(QPen(cor, 1))
        pintor.setBrush(Qt.BrushStyle.NoBrush)              # sem herdar o preenchimento da última barra
        pintor.drawPath(caminho)
        pintor.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
