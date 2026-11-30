"""Janela «Editar ferro» do duplo clique no ferro (pedido do Eng. Rodrigo, 22/11/2026): o desenho real da barra na tela,
com a medida de cada trecho e as dobras, a bitola numa lista e o comprimento de cada trecho editável. A prévia se refaz
a cada campo; OK devolve os campos do comando `comandos_documento.editar_forma_ferro` (um desfazer só).

As contas (medidas externas, ganchos pela norma) são de `estructo.desenho.forma_ferro`; aqui só a tela. Cores da tela
dos editores (`desenho/cores_tela`, lição 22): fundo preto, ferro ciano, cotas verdes, textos dos ferros amarelos.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLocale, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import forma_ferro as ff
from estructo.desenho.ferros import BITOLAS, texto_bitola

LOCAL_BR = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
FUNDO, FERRO, COTA, TEXTO = QColor("#000000"), QColor("#00FFFF"), QColor("#00FF00"), QColor("#FFFF00")
PREVIA = QColor("#FF00FF")              # a dobra nova em prévia (magenta, a cor de «editado» da tela)
NIVEL = QColor("#808080")               # pisos de referência no ferro do pilar (cinza médio, discreto)


def _br(v: float, casas: int = 0) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


class DesenhoFerro(QWidget):
    """A barra em escala, com a cota de cada trecho por fora da dobra e o ângulo de cada dobra. Tamanho mínimo fixo: o
    desenho nunca dita o tamanho do layout (lição 23).

    Edição direto no desenho (pedido do Eng. Rodrigo, 22/11/2026):
    - mouse perto de uma ponta livre: o trecho novo aparece pontilhado na direção do cursor (de 45 em 45 graus) e o
      clique pede a dobra (`dobraPedida`: ponta, ângulo, medida em cm);
    - clique na cota de um trecho: `medidaClicada` (índice do trecho, caixa da cota) para a janela abrir o campo ali;
    - roda do mouse: zoom em torno do cursor; arrastar com o botão do meio (ou com o esquerdo fora da barra): desloca;
      `enquadrar()` volta a mostrar a barra inteira."""

    dobraPedida = Signal(str, float, float)
    medidaClicada = Signal(int, QRectF)
    passagemClicada = Signal(str, QRectF)          # «baixo» ou «cima»: a cota da passagem pelo piso (22/11/2026)
    RAIO_PONTA_PX = 45.0

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("desenhoFormaFerro")
        self.setMinimumSize(520, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.ferro = None
        self.titulo = ""
        self.zoom = 1.0
        self.desloc = QPointF(0.0, 0.0)
        self.previa_dobra = None          # (ponta, ângulo, medida_cm, ponto inicial e final na tela)
        # pedido do Eng. Rodrigo (24/11/2026): a dobra pelo mouse só com o botão «Criar dobra» ligado na janela
        self.criar_dobras = False
        self.editavel: set[int] = set()   # trechos cuja cota abre o campo (não os ganchos nem o estribo)
        self._arrasto = None
        # ferro longitudinal de pilar (pedido do Eng. Rodrigo, 22/11/2026): escala vertical reduzida (a altura vale
        # `fator_vertical` da horizontal) e os pisos de baixo e de cima como linhas de referência em cinza médio, com a
        # cota do quanto a ponta passa de cada um
        self.fator_vertical = 1.0
        self.niveis: list[tuple[float, str]] = []      # (cota em m, no referencial do ferro; nome)
        # «Enquadrar» no canto de cima à direita (pedido do Eng. Rodrigo, 22/11/2026); duplo clique na roda também
        self.botao_enquadrar = QToolButton(self)
        self.botao_enquadrar.setObjectName("enquadrarFormaFerro")
        self.botao_enquadrar.setText("Enquadrar")
        self.botao_enquadrar.setToolTip("Mostra a barra inteira (ou duplo clique na roda do mouse)")
        self.botao_enquadrar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.botao_enquadrar.clicked.connect(self.enquadrar)

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        b = self.botao_enquadrar
        b.adjustSize()
        b.move(self.width() - b.width() - 8, 8)

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()

    def mostrar(self, ferro, titulo: str) -> None:
        self.ferro, self.titulo = ferro, titulo
        self.update()

    def enquadrar(self) -> None:
        self.zoom, self.desloc = 1.0, QPointF(0.0, 0.0)
        self.update()

    def ampliar(self, fator: float, em: QPointF | None = None) -> None:
        """Zoom pelo fator em torno do ponto `em` da tela (o centro, sem ele): o ponto sob o cursor fica parado."""
        em = QPointF(self.width() / 2, self.height() / 2) if em is None else em
        novo = min(max(self.zoom * fator, 0.2), 40.0)
        f = novo / self.zoom
        centro = QPointF(self.width() / 2, self.height() / 2)
        self.desloc = (self.desloc + centro - em) * f - (centro - em)
        self.zoom = novo
        self.update()

    # --- transformação real (m) ↔ tela ------------------------------------------------------------------------------
    def _pontos_reais(self):
        f = self.ferro
        k = getattr(f, "ampliacao", 1.0) or 1.0
        return [(x / k, y / k) for x, y in f.pontos]

    def _transformacao(self):
        """(escala horizontal em px/m, centro real x e y, centro na tela); a vertical é `esc · fator_vertical`."""
        pts = self._pontos_reais()
        xs, ys = [x for x, _ in pts], [y for _, y in pts] + [c for c, _n in self.niveis]
        larg, alt = max(max(xs) - min(xs), 1e-3), max(max(ys) - min(ys), 1e-3)
        fv = self.fator_vertical
        margem = 70.0
        area = QRectF(margem, margem + 20, self.width() - 2 * margem, self.height() - 2 * margem - 20)
        esc = min(area.width() / larg, area.height() / (alt * fv)) * self.zoom
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        centro = area.center() + self.desloc
        return esc, cx, cy, centro

    def tela(self, q) -> QPointF:
        esc, cx, cy, centro = self._transformacao()
        return QPointF(centro.x() + (q[0] - cx) * esc, centro.y() - (q[1] - cy) * esc * self.fator_vertical)

    def real(self, p: QPointF) -> tuple[float, float]:
        esc, cx, cy, centro = self._transformacao()
        return (cx + (p.x() - centro.x()) / esc, cy - (p.y() - centro.y()) / (esc * self.fator_vertical))

    def mostrar_niveis(self, niveis, fator_vertical: float = 0.25) -> None:
        """Os pisos (cota, nome) mais perto de cada ponta do ferro, e a escala vertical reduzida."""
        self.fator_vertical = fator_vertical
        self.niveis = pisos_do_ferro(self._pontos_reais(), niveis) if self.ferro is not None else []
        self.update()

    def passagens(self) -> list[tuple[float, float, float]]:
        """(cota do piso, cota da ponta, medida em cm) de cada ponta que cruza o piso: quanto passa acima do de cima e
        abaixo do de baixo."""
        if self.ferro is None or not self.niveis:
            return []
        ys = [y for _x, y in self._pontos_reais()]
        saida = []
        baixo, cima = self.niveis[0][0], self.niveis[-1][0]
        if min(ys) < baixo - 0.005:
            saida.append((baixo, min(ys), round((baixo - min(ys)) * 100.0, 1)))
        if len(self.niveis) > 1 and max(ys) > cima + 0.005:
            saida.append((cima, max(ys), round((max(ys) - cima) * 100.0, 1)))
        return saida

    def _cotas(self):
        """(trecho, início e fim na tela, normal para fora, posição do texto, texto, caixa clicável) de cada cota."""
        f = self.ferro
        if f is None or len(f.pontos) < 2:
            return []
        if croqui_de_estribo(f):
            return self._cotas_do_croqui()
        pts = self._pontos_reais()
        _esc, _cx, _cy, centro = self._transformacao()
        fonte = QFont(self.font())
        fonte.setPointSizeF(10.0)
        metrica = QFontMetricsF(fonte)
        saida = []
        for t in ff.trechos(f):
            a, b = self.tela(pts[t.indice]), self.tela(pts[(t.indice + 1) % len(pts)])
            meio = (a + b) / 2
            dx, dy = b.x() - a.x(), b.y() - a.y()
            m = math.hypot(dx, dy) or 1.0
            n = QPointF(-dy / m, dx / m)
            if QPointF.dotProduct(n, meio - centro) < 0:
                n = -n
            pos = meio + n * 22
            texto = _br(t.medida_cm) + (" (gancho)" if t.gancho else "")
            largura = metrica.horizontalAdvance(texto) + 12
            saida.append((t, a, b, n, pos, texto, QRectF(pos.x() - largura / 2, pos.y() - 11, largura, 22)))
        return saida

    def _cotas_do_croqui(self):
        """Estribo como no croqui da prancha: só a altura (à esquerda) e a largura (embaixo), os lados do estribo."""
        pts = self._pontos_reais()
        b, h = lados_do_croqui(self.ferro)
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        x0, y0 = min(xs), min(ys)
        saida = []
        for (a, c), med in ((((x0, y0), (x0, y0 + h / 100.0)), h), (((x0, y0), (x0 + b / 100.0, y0)), b)):
            ta, tc = self.tela(a), self.tela(c)
            vertical = abs(ta.x() - tc.x()) < 1e-6
            n = QPointF(-1.0, 0.0) if vertical else QPointF(0.0, 1.0)
            pos = (ta + tc) / 2 + n * 22
            texto = _br(med)
            t = ff.Trecho(-1, med, False, None)
            saida.append((t, ta, tc, n, pos, texto, QRectF(pos.x() - 20, pos.y() - 11, 40, 22)))
        return saida

    @property
    def caixas_cotas(self) -> dict[int, QRectF]:
        return {t.indice: caixa for t, *_r, caixa in self._cotas()}

    # --- dobra nova pela ponta ------------------------------------------------------------------------------------
    def dobra_no_cursor(self, pos: QPointF):
        """(ponta, ângulo, medida_cm) da dobra que o clique em `pos` criaria, ou None (longe das pontas livres)."""
        f = self.ferro
        if f is None or len(f.pontos) < 2 or not self.criar_dobras:
            return None
        pts = self._pontos_reais()
        melhor = None
        for ponta, q in (("inicio", pts[0]), ("fim", pts[-1])):
            if not ff.ponta_livre(f, ponta):
                continue
            t = self.tela(q)
            dist = math.hypot(pos.x() - t.x(), pos.y() - t.y())
            if dist <= self.RAIO_PONTA_PX * 4 and (melhor is None or dist < melhor[0]):
                melhor = (dist, ponta, q, t)
        if melhor is None or melhor[0] < 6.0:
            return None
        _d, ponta, q, t = melhor
        # o trecho novo só nasce perto da ponta: o cursor dentro do raio, medido a partir do fim do trecho atual
        r = self.real(pos)
        ang = ff.angulo_arredondado(math.degrees(math.atan2(r[1] - q[1], r[0] - q[0])))
        u = ff.direcao_da_ponta(f, ponta)
        d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        cos = u[0] * d[0] + u[1] * d[1]
        if cos > 0.999 or cos < -0.999:                 # na direção da barra (grip) ou voltando sobre ela
            return None
        if _d > self.RAIO_PONTA_PX * 4:
            return None
        medida = max(5.0, round(((r[0] - q[0]) * d[0] + (r[1] - q[1]) * d[1]) * 100.0))
        return ponta, ang, float(medida)

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        pos = evento.position()
        if self._arrasto is not None:
            self.desloc += pos - self._arrasto
            self._arrasto = pos
            self.update()
            return
        self.previa_dobra = self.dobra_no_cursor(pos)
        sobre_cota = (any(c.contains(pos) for i, c in self.caixas_cotas.items() if i in self.editavel)
                      or any(c.contains(pos) for c in self.caixas_passagens().values()))
        self.setCursor(Qt.CursorShape.IBeamCursor if sobre_cota else
                       Qt.CursorShape.CrossCursor if self.previa_dobra else Qt.CursorShape.ArrowCursor)
        self.update()

    def leaveEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        self.previa_dobra = None
        self.update()

    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        pos = evento.position()
        if evento.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = pos
            return
        if evento.button() != Qt.MouseButton.LeftButton:
            return
        for i, caixa in self.caixas_cotas.items():
            if i in self.editavel and caixa.contains(pos):
                self.medidaClicada.emit(i, caixa)
                return
        for qual, caixa in self.caixas_passagens().items():
            if caixa.contains(pos):
                self.passagemClicada.emit(qual, caixa)
                return
        dobra = self.dobra_no_cursor(pos)
        if dobra is not None:
            self.previa_dobra = None
            self.dobraPedida.emit(*dobra)
            return
        self._arrasto = pos

    def mouseReleaseEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        self._arrasto = None

    def wheelEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        passos = evento.angleDelta().y() / 120.0
        if passos:
            self.ampliar(1.2 ** passos, evento.position())

    def caixas_passagens(self) -> dict[str, QRectF]:
        """{«baixo»/«cima»: caixa clicável do texto} das cotas de passagem pelos pisos."""
        if self.ferro is None or not self.niveis:
            return {}
        pts = self._pontos_reais()
        x_dir = max(self.tela(q).x() for q in pts) + 40
        saida = {}
        for piso, ponta, _medida in self.passagens():
            meio = (self.tela((0.0, piso)).y() + self.tela((0.0, ponta)).y()) / 2
            saida["baixo" if ponta < piso else "cima"] = QRectF(x_dir + 4, meio - 11, 70, 22)
        return saida

    def _pintar_niveis(self, p: QPainter, pts) -> None:
        """Os pisos em linha fina cinza médio, com o nome à esquerda, e a cota de quanto a ponta passa de cada um, à
        direita da barra."""
        if not self.niveis:
            return
        fonte = QFont(self.font())
        fonte.setPointSizeF(9.0)
        p.setFont(fonte)
        for cota, nome in self.niveis:
            y = self.tela((0.0, cota)).y()
            p.setPen(QPen(NIVEL, 1))
            p.drawLine(QPointF(8, y), QPointF(self.width() - 8, y))
            p.drawText(QRectF(10, y - 18, 200, 16), Qt.AlignmentFlag.AlignLeft, nome)
        x_dir = max(self.tela(q).x() for q in pts) + 40
        for piso, ponta, medida in self.passagens():
            a, b = QPointF(x_dir, self.tela((0.0, piso)).y()), QPointF(x_dir, self.tela((0.0, ponta)).y())
            p.setPen(QPen(COTA, 1))
            p.drawLine(a, b)
            for q in (a, b):
                p.drawLine(q + QPointF(-5, 5), q + QPointF(5, -5))
            meio = (a + b) / 2
            p.drawText(QRectF(meio.x() + 8, meio.y() - 9, 80, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       _br(medida))

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), FUNDO)
        f = self.ferro
        if f is None or len(f.pontos) < 2:
            return
        k = getattr(f, "ampliacao", 1.0) or 1.0
        pts = self._pontos_reais()
        esc, _cx, _cy, centro = self._transformacao()
        tela = self.tela
        # a barra: eixo com as dobras no raio real (arco tangente aos dois trechos), espessura da bitola na escala
        try:
            r = br.raio_eixo(fd.barra_de(f)) / k
        except ValueError:
            r = 0.0
        self._pintar_niveis(p, pts)
        caminho = _caminho_com_dobras([tela(q) for q in pts], r * esc, f.fechada)
        pena = QPen(FERRO, max(2.0, f.bitola / 1000.0 * esc))
        pena.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pena)
        p.drawPath(caminho)
        # cotas: a medida externa de cada trecho, do lado de fora da forma
        fonte = QFont(self.font())
        fonte.setPointSizeF(10.0)
        p.setFont(fonte)
        croqui = croqui_de_estribo(f)
        for t, a, b, n, pos, texto, caixa in self._cotas():
            p.setPen(COTA if not t.gancho else TEXTO)
            p.drawText(QRectF(pos.x() - 60, pos.y() - 10, 120, 20), Qt.AlignmentFlag.AlignCenter, texto)
            p.setPen(QPen(COTA, 1))
            p.drawLine(a + n * 10, b + n * 10)
        # ângulos das dobras (o croqui do estribo não leva, como na prancha)
        p.setPen(TEXTO)
        for t in ([] if croqui else ff.trechos(f)):
            if t.angulo_fim is None or t.angulo_fim < 1:
                continue
            # o texto vai por dentro da dobra, na bissetriz, além do arco e da espessura da barra (pedido do Eng.
            # Rodrigo, 22/11/2026: o ângulo ficava escondido sob o ferro)
            n = len(pts)
            iv = (t.indice + 1) % n
            q, qa, qc = tela(pts[iv]), tela(pts[iv - 1]), tela(pts[(iv + 1) % n])
            ua, uc = qa - q, qc - q
            la, lc = math.hypot(ua.x(), ua.y()) or 1.0, math.hypot(uc.x(), uc.y()) or 1.0
            bis = ua / la + uc / lc
            mb = math.hypot(bis.x(), bis.y())
            if mb < 1e-6:
                continue
            bis /= mb
            pos = q + bis * (pena.widthF() / 2 + r * esc + 26)
            p.drawText(QRectF(pos.x() - 30, pos.y() - 9, 60, 18), Qt.AlignmentFlag.AlignCenter,
                       f"{_br(180 - t.angulo_fim)}°")
        # a dobra nova em prévia: o trecho pontilhado e a medida que ele teria
        if self.previa_dobra is not None:
            ponta, ang, medida = self.previa_dobra
            q = pts[-1] if ponta == "fim" else pts[0]
            d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
            a = tela(q)
            b = tela((q[0] + d[0] * medida / 100.0, q[1] + d[1] * medida / 100.0))
            caneta = QPen(PREVIA, 2, Qt.PenStyle.DashLine)
            p.setPen(caneta)
            p.drawLine(a, b)
            p.setPen(PREVIA)
            p.drawText(QRectF(b.x() + 6, b.y() - 20, 140, 18), Qt.AlignmentFlag.AlignLeft,
                       f"{_br(medida)} · clique cria a dobra")
        fonte.setPointSizeF(12.0)
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(TEXTO)
        p.drawText(QRectF(10, 8, self.width() - 20, 24), Qt.AlignmentFlag.AlignLeft, self.titulo)


def croqui_de_estribo(f) -> bool:
    """Estribo da aplicação desenhado como croqui (ganchos representados, medidas pelos lados): o da viga."""
    return f is not None and f.tipo == "estribo" and getattr(f, "esquematico", False)


def lados_do_croqui(f) -> tuple[float, float]:
    """(largura, altura) em cm do croqui do estribo: o maior trecho horizontal e o maior vertical."""
    k = getattr(f, "ampliacao", 1.0) or 1.0
    pts = [(x / k, y / k) for x, y in f.pontos]
    hs = [abs(b[0] - a[0]) for a, b in zip(pts, pts[1:]) if abs(b[1] - a[1]) < 1e-9]
    vs = [abs(b[1] - a[1]) for a, b in zip(pts, pts[1:]) if abs(b[0] - a[0]) < 1e-9]
    return round(max(hs, default=0.0) * 100.0, 1), round(max(vs, default=0.0) * 100.0, 1)


def _caminho_com_dobras(pts, r: float, fechada: bool) -> QPainterPath:
    """Polilinha com cada canto trocado pelo arco de raio r tangente aos dois trechos (limitado à metade do menor)."""
    caminho = QPainterPath()
    n = len(pts)
    if n < 3 or r <= 0.5:
        caminho.moveTo(pts[0])
        for q in pts[1:]:
            caminho.lineTo(q)
        if fechada:
            caminho.closeSubpath()
        return caminho
    caminho.moveTo(pts[0])
    for i in range(1, n - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        u = b - a
        v = c - b
        lu, lv = math.hypot(u.x(), u.y()), math.hypot(v.x(), v.y())
        if lu < 1e-6 or lv < 1e-6:
            caminho.lineTo(b)
            continue
        ang = math.acos(max(-1.0, min(1.0, QPointF.dotProduct(u, v) / (lu * lv))))
        t = min(r * math.tan(ang / 2), lu / 2, lv / 2)
        p1 = b - u * (t / lu)
        p2 = b + v * (t / lv)
        caminho.lineTo(p1)
        caminho.quadTo(b, p2)
    caminho.lineTo(pts[-1])
    return caminho


def pisos_do_ferro(pts, niveis) -> list[tuple[float, str]]:
    """O piso mais perto da ponta de baixo e, acima dele, o mais perto da ponta de cima: [(cota, nome)], de baixo
    para cima (um só quando o ferro não chega a outro piso)."""
    lista = sorted((float(c), str(n)) for c, n in niveis)
    if not lista or not pts:
        return []
    ys = [y for _x, y in pts]
    baixo = min(lista, key=lambda c: abs(c[0] - min(ys)))
    acima = [c for c in lista if c[0] > baixo[0] + 1e-6]
    if not acima:
        return [baixo]
    return [baixo, min(acima, key=lambda c: abs(c[0] - max(ys)))]


class JanelaFormaFerro(QDialog):
    """`ferro`: o `ferro_desenho.Ferro` do duplo clique. `valores()` devolve os campos para `editar_forma_ferro`."""

    def __init__(self, ferro, parent=None, tipos_estribo=None, tipo_estribo: str | None = None,
                 niveis=None, laje: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("janelaFormaFerro")
        self.setWindowTitle(f"Editar ferro N{ferro.marca}" + ("  (importado do TQS)" if getattr(ferro, "origem", "")
                                                                == "tqs" else ""))        # T.7
        self.original = ferro
        self.atual = ferro
        self.desenho = DesenhoFerro()
        # barra
        self.aco = QComboBox()
        self.aco.setObjectName("acoFormaFerro")
        for a in BITOLAS:
            self.aco.addItem(f"CA-{a[:2]}", a)
        self.aco.setCurrentIndex(max(self.aco.findData(ferro.aco), 0))
        self.bitola = QComboBox()
        self.bitola.setObjectName("bitolaFormaFerro")
        self._bitolas(ferro.bitola)
        if getattr(ferro, "esquematico", False):
            for w in (self.aco, self.bitola):
                w.setEnabled(False)
                w.setToolTip("Croqui esquemático: a bitola muda na posição do desenho principal")
        # pino de dobra (pedido do Eng. Rodrigo, 22/11/2026): nunca abaixo do mínimo da NBR 6118:2023 (9.4.2.3,
        # Tabela 9.1; estribos 9.4.6.1); vazio de escolha = o mínimo, que acompanha a bitola
        self.pino = QDoubleSpinBox()
        self.pino.setObjectName("pinoFormaFerro")
        self.pino.setLocale(LOCAL_BR)
        self.pino.setDecimals(1)
        self.pino.setSuffix(" mm")
        self.pino.setRange(1.0, 2000.0)
        self.pino.setKeyboardTracking(False)
        self.pino_livre = ferro.pino is None           # sem pino próprio: segue o mínimo da norma
        self._limites_do_pino(ferro.pino)
        if getattr(ferro, "esquematico", False):
            self.pino.setEnabled(False)
        self.marca = QSpinBox()
        self.marca.setObjectName("marcaFormaFerro")
        self.marca.setRange(1, 999)
        self.marca.setValue(ferro.marca)
        self.quantidade = QSpinBox()
        self.quantidade.setObjectName("quantidadeFormaFerro")
        self.quantidade.setRange(1, 9999)
        self.quantidade.setValue(ferro.quantidade)
        self.espacamento = QDoubleSpinBox()
        self.espacamento.setObjectName("espacamentoFormaFerro")
        self.espacamento.setLocale(LOCAL_BR)
        self.espacamento.setRange(1.0, 100.0)
        self.espacamento.setDecimals(1)
        self.espacamento.setSuffix(" cm")
        if ferro.faixa is not None:
            self.espacamento.setValue(round(ferro.faixa[2] * 100, 1))
        # estribo: o tipo entre as opções do elemento (pedido do Eng. Rodrigo, 22/11/2026; na viga, D-413: Automático,
        # Normal, Fechado, Aberto, Em C). Trocar refaz o detalhe pelo cálculo com o tipo novo.
        self.tipo_estribo = None
        self._tipo_inicial = tipo_estribo
        if tipos_estribo and (ferro.tipo == "estribo" or ferro.uso == "estribo"):
            self.tipo_estribo = QComboBox()
            self.tipo_estribo.setObjectName("tipoEstriboFormaFerro")
            self.tipo_estribo.addItems(list(tipos_estribo))
            if tipo_estribo in tipos_estribo:
                self.tipo_estribo.setCurrentText(tipo_estribo)
            self.tipo_estribo.setToolTip("Trocar o tipo refaz o detalhe pelo cálculo com o estribo novo")
        form = QFormLayout()
        if self.tipo_estribo is not None:
            form.addRow("Tipo de estribo", self.tipo_estribo)
        form.addRow("Aço", self.aco)
        form.addRow("Bitola", self.bitola)
        # o pino não aparece (Eng. Rodrigo, 22/11/2026 20h05): o detalhamento assume o mínimo da norma; o campo fica
        # escondido só para levar o pino próprio que o ferro já tiver
        self.pino.setParent(self)
        self.pino.hide()
        form.addRow("Posição (N)", self.marca)
        if ferro.faixa is not None:
            form.addRow("Espaçamento", self.espacamento)
        else:
            form.addRow("Quantidade", self.quantidade)
        caixa_barra = QGroupBox("Barra")
        caixa_barra.setLayout(form)
        # trechos (a grade se refaz quando entra uma dobra nova)
        self.dobras: list[tuple[str, float, float]] = []
        self.grade = grade = QGridLayout()
        self.trechos: dict[int, QDoubleSpinBox] = {}
        self._montar_trechos(ferro, {})
        caixa_trechos = QGroupBox("Trechos e dobras")
        caixa_trechos.setLayout(grade)
        self.botao_dobra = QToolButton()
        self.botao_dobra.setObjectName("criarDobraFormaFerro")
        self.botao_dobra.setText("Criar dobra")
        self.botao_dobra.setCheckable(True)
        self.botao_dobra.setToolTip("Ligado: aproxime o mouse de uma ponta livre e clique para criar a dobra. "
                                    "Desliga sozinho depois da dobra criada.")
        self.botao_dobra.toggled.connect(self._ligar_dobra)
        self.tirar_dobra = QToolButton()
        self.tirar_dobra.setObjectName("tirarDobraFormaFerro")
        self.tirar_dobra.setText("Tirar a última dobra nova")
        self.tirar_dobra.setEnabled(False)
        self.tirar_dobra.clicked.connect(self.desfazer_dobra)
        self.dica = QLabel("«Criar dobra» e clique perto de uma ponta para criar uma dobra; clique numa cota para mudar "
                           "a medida "
                           "(Enter redesenha). Roda do mouse: zoom; botão do meio: arrastar.")
        self.dica.setObjectName("dicaFormaFerro")
        self.dica.setWordWrap(True)
        # o campo que abre sobre a cota clicada (edição direto no desenho)
        self.campo_cota = QDoubleSpinBox(self.desenho)
        self.campo_cota.setObjectName("campoCotaFormaFerro")
        self.campo_cota.setLocale(LOCAL_BR)
        self.campo_cota.setRange(1.0, 2000.0)
        self.campo_cota.setDecimals(1)
        self.campo_cota.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        # pedido do Eng. Rodrigo (24/11/2026: «o editor sempre aparece vazio»): com a folha de estilo do tema, a caixa de
        # texto do campo sem setas ficava com 1 px de largura; sem as setas na folha, o valor aparece inteiro
        self.campo_cota.setStyleSheet("QDoubleSpinBox#campoCotaFormaFerro { padding: 0px 4px; }"
                                      " QDoubleSpinBox#campoCotaFormaFerro::up-button,"
                                      " QDoubleSpinBox#campoCotaFormaFerro::down-button"
                                      " { subcontrol-origin: border; width: 0px; border: none; }")
        self.campo_cota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.campo_cota.setKeyboardTracking(False)
        self.campo_cota.hide()
        self.campo_cota.editingFinished.connect(self._aplicar_campo_cota)
        self._trecho_no_campo = None
        self.desenho.medidaClicada.connect(self.editar_cota)
        self.desenho.passagemClicada.connect(self.editar_passagem)
        self.desloc_y = 0.0                 # m reais: a ponta presa quando a passagem pelo piso muda (22/11/2026)
        self._ponta_presa = None            # («baixo» ou «cima», cota real da ponta que fica)
        self.desenho.dobraPedida.connect(self.criar_dobra)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoFormaFerro")
        self.resumo.setWordWrap(True)
        self.erro = QLabel()
        self.erro.setObjectName("erroFormaFerro")
        self.erro.setWordWrap(True)
        self.erro.setStyleSheet("color:#C62828;")
        lado = QVBoxLayout()
        lado.addWidget(caixa_barra)
        self.laje = None
        if laje:                                  # ferro de laje: os campos do TQS na mesma janela (22/11/2026)
            self.laje = CamposLaje(ferro, self.espacamento)
            lado.addWidget(self.laje)
        lado.addWidget(caixa_trechos)
        linha_dobra = QHBoxLayout()
        linha_dobra.addWidget(self.botao_dobra)
        linha_dobra.addWidget(self.tirar_dobra)
        linha_dobra.addStretch(1)
        lado.addLayout(linha_dobra)
        lado.addWidget(self.resumo)
        lado.addWidget(self.erro)
        lado.addStretch(1)
        lado.addWidget(self.dica)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        for b in self.botoes.buttons():          # Enter redesenha; não fecha a janela (pedido de 22/11/2026)
            b.setAutoDefault(False)
            b.setDefault(False)
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        lado.addWidget(self.botoes)
        corpo = QHBoxLayout(self)
        corpo.addWidget(self.desenho, 1)
        coluna = QWidget()
        coluna.setLayout(lado)
        coluna.setFixedWidth(330)
        corpo.addWidget(coluna)
        self.aco.currentIndexChanged.connect(lambda _k: (self._bitolas(self.bitola.currentData()), self._previa()))
        self.bitola.currentIndexChanged.connect(lambda _k: (self._limites_do_pino(None if self.pino_livre
                                                                                   else self.pino.value()),
                                                            self._previa()))
        self.pino.valueChanged.connect(self._pino_mudou)
        for w in (self.marca, self.quantidade):
            w.valueChanged.connect(self._previa)
        self.espacamento.valueChanged.connect(self._previa)
        self._previa()
        if niveis:                                        # ferro longitudinal de pilar: pisos e escala vertical reduzida
            self.desenho.mostrar_niveis(niveis)
        self.resize(1000, 560)

    def _bitolas(self, atual) -> None:
        self.bitola.blockSignals(True)
        self.bitola.clear()
        for b in BITOLAS[self.aco.currentData()]:
            self.bitola.addItem(f"ø {texto_bitola(b)}", b)
        k = next((i for i in range(self.bitola.count()) if atual is not None
                  and abs(self.bitola.itemData(i) - atual) < 1e-6), 0)
        self.bitola.setCurrentIndex(k)
        self.bitola.blockSignals(False)

    def pino_minimo(self) -> float | None:
        uso = "estribo" if self.original.uso == "estribo" else "longitudinal"
        return br.pino_minimo(self.bitola.currentData(), self.aco.currentData(), uso)

    def _limites_do_pino(self, valor) -> None:
        """O mínimo do campo é o da norma para a bitola e o aço; o valor fica o escolhido se ainda couber."""
        minimo = self.pino_minimo()
        self.pino.blockSignals(True)
        self.pino.setMinimum(minimo if minimo is not None else 1.0)
        self.pino.setValue(max(valor, minimo or 0.0) if valor is not None else (minimo or 1.0))
        self.pino.setToolTip(f"Mínimo da NBR 6118:2023 (9.4.2.3, Tabela 9.1): {_br(minimo or 0, 1)} mm"
                             if minimo is not None else "A norma não prevê o pino desta bitola: informe")
        self.pino.blockSignals(False)
        if valor is not None and minimo is not None and valor < minimo - 1e-9:
            self.pino_livre = True

    def _pino_mudou(self, *_args) -> None:
        minimo = self.pino_minimo()
        self.pino_livre = minimo is not None and abs(self.pino.value() - minimo) < 1e-6
        self._previa()

    def pino_escolhido(self):
        """None = o mínimo da norma (acompanha a bitola); senão o diâmetro do pino em mm."""
        return None if self.pino_livre else self.pino.value()

    def medidas(self) -> dict[int, float]:
        """Só os trechos que o engenheiro mudou (comparados com a barra depois da troca de bitola)."""
        base = {t.indice: t.medida_cm for t in ff.trechos(self._com_barra())}
        return {i: s.value() for i, s in self.trechos.items()
                if s.isEnabled() and abs(s.value() - round(base[i], 1)) > 0.049}

    def base(self):
        """O ferro original com as dobras novas (antes da bitola e das medidas, na ordem do comando)."""
        return ff.com_dobras(self.original, self.dobras)

    def _com_barra(self):
        return ff.com_barra(self.base(), self.bitola.currentData(), self.aco.currentData(),
                            self.pino_escolhido() if hasattr(self, "pino") else ...)

    def _montar_trechos(self, ferro, valores: dict[int, float]) -> None:
        """Uma linha por trecho do `ferro`, com os `valores` já digitados ({índice: cm}) por cima das medidas dele."""
        grade = self.grade
        while grade.count():
            w = grade.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        grade.addWidget(QLabel("<b>Trecho</b>"), 0, 0)
        grade.addWidget(QLabel("<b>Medida externa</b>"), 0, 1)
        self.trechos = {}
        if croqui_de_estribo(ferro):           # lados do estribo, como no croqui: seguem o elemento
            b, h = lados_do_croqui(ferro)
            for linha, (rot, v) in enumerate((("Largura", b), ("Altura", h)), start=1):
                grade.addWidget(QLabel(rot), linha, 0)
                rotulo = QLabel(f"{_br(v)} cm")
                rotulo.setObjectName(f"ladoEstribo{rot}")
                rotulo.setToolTip("Os lados do estribo seguem o elemento (seção menos os cobrimentos)")
                grade.addWidget(rotulo, linha, 1)
            self.desenho.editavel = set()
            return
        for linha, t in enumerate(ff.trechos(ferro), start=1):
            s = QDoubleSpinBox()
            s.setObjectName(f"trechoFormaFerro{t.indice + 1}")
            s.setLocale(LOCAL_BR)
            s.setRange(1.0, 2000.0)
            s.setDecimals(1)
            s.setSuffix(" cm")
            s.setKeyboardTracking(False)
            s.setValue(round(valores.get(t.indice, t.medida_cm), 1))
            if t.gancho or ferro.fechada or ferro.tipo == "estribo":
                s.setEnabled(False)
                s.setToolTip("Gancho: ponta mínima da norma (NBR 6118:2023, 9.4.2.3 e 9.4.6.1); muda com a bitola"
                             if t.gancho else "Estribo: os lados seguem o elemento; a bitola mantém as medidas externas")
            grade.addWidget(QLabel(f"{t.indice + 1}" + (" (gancho)" if t.gancho else "")), linha, 0)
            grade.addWidget(s, linha, 1)
            self.trechos[t.indice] = s
            s.valueChanged.connect(self._previa)
        self.desenho.editavel = {i for i, s in self.trechos.items() if s.isEnabled()}

    # --- edição direto no desenho (pedido do Eng. Rodrigo, 22/11/2026) ----------------------------------------------
    def _ligar_dobra(self, ligado: bool) -> None:
        self.desenho.criar_dobras = bool(ligado)
        if not ligado:
            self.desenho.previa_dobra = None
        self.desenho.update()

    def criar_dobra(self, ponta: str, angulo: float, medida: float) -> bool:
        """Dobra nova na ponta (clique perto dela); o campo da medida abre logo sobre a cota do trecho novo."""
        digitados = self.medidas()
        try:
            ff.com_dobra(self._com_barra(), ponta, angulo, medida)       # recusa antes de mexer na janela
        except ValueError as erro:
            self.erro.setText(str(erro))
            return False
        self.dobras.append((ponta, angulo, medida))
        self.desenho.previa_dobra = None
        self.botao_dobra.setChecked(False)          # uma dobra por vez: a prévia não persegue o mouse depois
        desloca = 1 if ponta == "inicio" else 0
        self._montar_trechos(self._com_barra(), {i + desloca: v for i, v in digitados.items()})
        self.tirar_dobra.setEnabled(True)
        self._previa()
        novo = 0 if ponta == "inicio" else max(self.trechos)
        caixa = self.desenho.caixas_cotas.get(novo)
        if caixa is not None:
            self.editar_cota(novo, caixa)
        return True

    def desfazer_dobra(self) -> None:
        if not self.dobras:
            return
        digitados_antes = self.medidas()
        ponta = self.dobras.pop()[0]
        desloca = 1 if ponta == "inicio" else 0
        ultimo = max(self.trechos)
        digitados = {i - desloca: v for i, v in digitados_antes.items()
                     if not (ponta == "inicio" and i == 0) and not (ponta == "fim" and i == ultimo)}
        self.campo_cota.hide()
        self._montar_trechos(self._com_barra(), digitados)
        self.tirar_dobra.setEnabled(bool(self.dobras))
        self._previa()

    def editar_cota(self, indice: int, caixa: QRectF) -> None:
        """Abre o campo sobre a cota; Enter aplica e o desenho se refaz, Esc fecha sem mudar."""
        s = self.trechos.get(indice)
        if s is None or not s.isEnabled():
            return
        self._trecho_no_campo = indice
        c = self.campo_cota
        c.blockSignals(True)
        c.setValue(s.value())
        c.blockSignals(False)
        c.setFixedWidth(max(70, int(caixa.width()) + 20))
        c.move(int(caixa.center().x() - c.width() / 2), int(caixa.center().y() - c.sizeHint().height() / 2))
        c.show()
        c.raise_()
        c.setFocus()
        c.selectAll()

    def editar_passagem(self, qual: str, caixa: QRectF) -> None:
        """Clique na cota da passagem pelo piso (pedido do Eng. Rodrigo, 22/11/2026): o campo abre ali com o valor."""
        atual = {("baixo" if ponta < piso else "cima"): m for piso, ponta, m in self.desenho.passagens()}
        if qual not in atual:
            return
        self._trecho_no_campo = ("passagem", qual)
        c = self.campo_cota
        c.blockSignals(True)
        c.setValue(atual[qual])
        c.blockSignals(False)
        c.setFixedWidth(max(70, int(caixa.width())))
        c.move(int(caixa.left()), int(caixa.center().y() - c.sizeHint().height() / 2))
        c.show()
        c.raise_()
        c.setFocus()
        c.selectAll()

    def definir_passagem(self, qual: str, cm: float) -> None:
        """A ponta passa `cm` além do piso («cima»: acima do piso de cima; «baixo»: abaixo do de baixo). O trecho reto
        mais vertical cresce ou encurta e a outra ponta fica onde está."""
        pts = self.desenho._pontos_reais()
        ys = [y for _x, y in pts]
        niveis = self.desenho.niveis
        if not niveis:
            return
        if qual == "cima":
            atual = (max(ys) - niveis[-1][0]) * 100.0
            self._ponta_presa = ("baixo", min(ys))
        else:
            atual = (niveis[0][0] - min(ys)) * 100.0
            self._ponta_presa = ("cima", max(ys))
        delta = cm - atual
        verticais = [t for t in ff.trechos(self.atual) if not t.gancho and t.indice in self.trechos
                     and self.trechos[t.indice].isEnabled()]
        if not verticais:
            return
        k = getattr(self.atual, "ampliacao", 1.0) or 1.0
        n = len(self.atual.pontos)

        def altura(t):
            a, b = self.atual.pontos[t.indice], self.atual.pontos[(t.indice + 1) % n]
            return abs(b[1] - a[1]) / k
        t = max(verticais, key=altura)
        s = self.trechos[t.indice]
        s.setValue(s.value() + delta)

    def _aplicar_campo_cota(self) -> None:
        i = self._trecho_no_campo
        if i is None or not self.campo_cota.isVisible():
            return
        self._trecho_no_campo = None
        self.campo_cota.hide()
        if isinstance(i, tuple):
            self.definir_passagem(i[1], self.campo_cota.value())
            self.desenho.setFocus()
            return
        s = self.trechos.get(i)
        if s is not None:
            s.setValue(self.campo_cota.value())
        self.desenho.setFocus()

    def keyPressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.campo_cota.isVisible():
                self._aplicar_campo_cota()
            return                               # Enter só redesenha: OK é pelo botão
        if evento.key() == Qt.Key.Key_Escape and self.campo_cota.isVisible():
            self._trecho_no_campo = None
            self.campo_cota.hide()
            return
        super().keyPressEvent(evento)

    def _previa(self, *_args) -> None:
        try:
            g = ff.com_medidas(self._com_barra(), self.medidas())
            erros = fd.validar_ferro(g)
            if erros:
                raise ValueError("; ".join(erros))
        except ValueError as erro:
            self.erro.setText(str(erro))
            self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            return
        if self._ponta_presa is not None:             # a ponta presa fica onde estava (cota da passagem pelo piso)
            k = getattr(g, "ampliacao", 1.0) or 1.0
            ys = [y / k for _x, y in g.pontos]
            qual, cota = self._ponta_presa
            self.desloc_y = cota - (min(ys) if qual == "baixo" else max(ys))      # g sai da barra original
            g.pontos = [(x, y + self.desloc_y * k) for x, y in g.pontos]
            self._ponta_presa = (qual, cota)
        self.erro.setText("")
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
        self.atual = g
        for t in ff.trechos(g):                           # ganchos e lados do estribo acompanham a bitola
            s = self.trechos.get(t.indice)
            if s is not None and not s.isEnabled():
                s.blockSignals(True)
                s.setValue(round(t.medida_cm, 1))
                s.blockSignals(False)
        c = fd.comprimento_cm(g)
        massa = br.massa(fd.barra_real(g)) if g.comprimento_cm is None else br.massa_linear(g.bitola) * c / 100
        qtd = fd.quantidade_total(g) if g.faixa is None else None
        self.resumo.setText(f"C = {c} cm · {_br(massa, 2)} kg por barra"
                            + (f" · {qtd} barras" if qtd and qtd > 1 else ""))
        titulo = f"N{self.marca.value()} ø {texto_bitola(g.bitola)} C={c}"
        self.desenho.mostrar(g, titulo)

    def valores(self) -> dict:
        v = {"bitola": self.bitola.currentData(), "aco": self.aco.currentData(), "medidas": self.medidas(),
             "marca": self.marca.value()}
        if self.dobras:
            v["dobras"] = [list(d) for d in self.dobras]
        if self.pino_escolhido() != self.original.pino:
            v["pino"] = self.pino_escolhido()
        if abs(self.desloc_y) > 1e-9:
            k = getattr(self.original, "ampliacao", 1.0) or 1.0
            v["deslocar"] = [0.0, self.desloc_y * k]
        if self.tipo_estribo is not None and self.tipo_estribo.currentText() != self._tipo_inicial:
            v["tipo_estribo"] = self.tipo_estribo.currentText()
        f = self.original
        if f.faixa is not None:
            esp = round(self.espacamento.value() / 100.0, 4)
            if abs(self.espacamento.value() - round(f.faixa[2] * 100, 1)) > 1e-9:    # só se o campo mudou
                v["faixa"] = [f.faixa[0], f.faixa[1], esp]
        elif self.quantidade.value() != f.quantidade:
            v["quantidade"] = self.quantidade.value()
        if self.laje is not None:
            v.update(self.laje.valores(f, round(self.espacamento.value() / 100.0, 4)))
        return v


class CamposLaje(QGroupBox):
    """Os campos do ferro de laje na barra lateral da janela do ferro (os da janela «Dados de armadura de flexão» do
    TQS, pedido do Eng. Rodrigo de 22/11/2026): quantidade × grupos da faixa com Recalcular, ferro em nervura, dobra de
    suspensão, cotar faixa e ponta, comprimento variável, fator de alternância e texto adicional
    (`estructo.lajes.ferro_laje`)."""

    def __init__(self, ferro, espacamento: QDoubleSpinBox, parent=None) -> None:
        from PySide6.QtWidgets import QCheckBox, QLineEdit, QPushButton
        from estructo.lajes import ferro_laje as fl
        super().__init__("Laje", parent)
        self.setObjectName("camposLajeFormaFerro")
        self.faixa, self.espacamento = ferro.faixa, espacamento
        d = fl.dados(ferro)
        form = QFormLayout(self)
        linha = QHBoxLayout()
        self.quantidade = QSpinBox()
        self.quantidade.setObjectName("quantidadeLaje")
        self.quantidade.setRange(1, 9999)
        self.quantidade.setValue(int(d.quantidade))
        self.grupos = QSpinBox()
        self.grupos.setObjectName("gruposLaje")
        self.grupos.setRange(1, 99)
        self.grupos.setValue(int(d.grupos))
        linha.addWidget(self.quantidade)
        linha.addWidget(QLabel("X"))
        linha.addWidget(self.grupos)
        form.addRow("Quantidade", linha)
        if ferro.faixa is not None:
            botoes = QHBoxLayout()
            self.recalc_qtd = QPushButton("Recalcular quantidade")
            self.recalc_qtd.setObjectName("recalcularQuantidade")
            self.recalc_s = QPushButton("Recalcular espaçamento")
            self.recalc_s.setObjectName("recalcularEspacamento")
            self.recalc_qtd.clicked.connect(self.recalcular_quantidade)
            self.recalc_s.clicked.connect(self.recalcular_espacamento)
            botoes.addWidget(self.recalc_qtd)
            botoes.addWidget(self.recalc_s)
            form.addRow(botoes)
        self.opcoes = {}
        for chave, rotulo, valor in (("nervura", "Ferro em nervura", d.nervura),
                                     ("dobra_suspensao", "Dobra de suspensão", d.dobra_suspensao),
                                     ("faixa_desenhada", "Cotar faixa de distribuição", d.cotar_faixa),
                                     ("cotar_ponta", "Cotar ponta do ferro", d.cotar_ponta),
                                     ("comprimento_variavel", "Comprimento variável", d.comprimento_variavel),
                                     ("faixa_inclinada", "Faixa inclinada", getattr(ferro, "faixa_inclinada", False))):
            c = QCheckBox(rotulo)
            c.setObjectName(f"{chave}Laje")
            c.setChecked(bool(valor))
            if chave == "cotar_ponta" and not valor:
                # como o TQS, a janela só desliga a cota da ponta; ligar é pela ferramenta «Cotar ponta» (D-516)
                c.setEnabled(False)
                c.setToolTip("Para cotar a ponta, use «Cotar ponta» no grupo Barras e clique a referência")
            form.addRow(c)
            self.opcoes[chave] = c
        self.alternancia = QDoubleSpinBox()
        self.alternancia.setObjectName("fatorAlternancia")
        self.alternancia.setDecimals(2)
        self.alternancia.setRange(0.0, 1.0)
        self.alternancia.setValue(d.alternancia)
        form.addRow("Fator de alternância", self.alternancia)
        self.texto = QLineEdit(d.texto_adicional)
        self.texto.setObjectName("textoAdicional")
        form.addRow("Texto adicional", self.texto)

    def recalcular_quantidade(self) -> None:
        from estructo.lajes import ferro_laje as fl
        self.quantidade.setValue(fl.quantidade_na_faixa(self.faixa, self.espacamento.value() / 100))

    def recalcular_espacamento(self) -> None:
        from estructo.lajes import ferro_laje as fl
        self.espacamento.setValue(fl.espacamento_na_faixa(self.faixa, self.quantidade.value()) * 100)

    def valores(self, f, s: float) -> dict:
        v = {k: c.isChecked() for k, c in self.opcoes.items() if c.isChecked() != bool(getattr(f, k))}
        if abs(self.alternancia.value() - float(f.alternancia)) > 1e-9:
            v["alternancia"] = self.alternancia.value()
        if self.texto.text().strip() != (f.texto_adicional or ""):
            v["texto_adicional"] = self.texto.text().strip()
        if self.grupos.value() != int(f.grupos or 1):
            v["grupos"] = self.grupos.value()
        if f.faixa is not None:
            n0 = int(f.faixa[3]) if len(f.faixa) > 3 else None
            if self.quantidade.value() != n0 or abs(s - float(f.faixa[2])) > 1e-9:
                v["faixa"] = [f.faixa[0], f.faixa[1], s, self.quantidade.value()]
        elif self.quantidade.value() != f.quantidade:
            v["quantidade"] = self.quantidade.value()
        return v
