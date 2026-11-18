"""Diagramas da viga (18/11/2026): esforços e deslocamentos de uma viga, no esquema visual da proposta 06 aprovada
pelo Eng. Rodrigo, com os ajustes que ele pediu:
- a barra da viga e os apoios ficam no alto, alinhados em x com os diagramas;
- escala vertical automática, com opção de escala fixa por diagrama;
- o valor aparece no ponteiro do mouse;
- M, V, T e w podem ser ligados e desligados;
- cada curva mostra a combinação que a originou.

Abas:
- Diagramas: viga, M, V, T e w alinhados, e a tabela do caso governante;
- Valores: estações por combinação;
- Resumo: governantes de cada grandeza e a flecha verificada;
- Deslocamentos: deformada ampliada, consulta em x e verificação de serviço.

O dado vem de `estructo.vigas.diagramas` (sem Qt); esta tela só desenha. Valores na unidade de apresentação do projeto
(tf, tf·m e cm no perfil TQS).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem, QPushButton, QRadioButton, QSlider, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.vigas import diagramas as dg
from estructo_ui.tema import CORES

PALETA = ("#1F3FBF", "#C0392B", "#1E7F78", "#8E44AD", "#D98E04", "#2C3E50", "#16A085", "#7F8C8D")
COR_W = QColor("#1E7F78")
SINAL_PARA_BAIXO = {"M": True, "V": False, "N": False, "T": False, "w": True}   # M positivo traciona embaixo; w para baixo
MARGEM_ESQ, MARGEM_DIR, ALTURA_VIGA = 124, 70, 108
DIVISOES, DIVISOES_AUX = 12, 24              # por trecho: valores intermediários e linhas auxiliares (18/11/2026)
PX_POR_M, ALTURA_DIAGRAMA = 170.0, 150.0     # desenho sem enquadramento: escala do vão e altura de cada diagrama
ROTULO = {"M": "Mk", "V": "Vk", "N": "Nk", "T": "Tk", "w": "w"}


def _fmt(v: float, casas: int = 2) -> str:
    v = round(v, casas)
    return un.formatar_numero(v if v != 0 else 0.0, casas)


def unidade(chave: str) -> str:
    tipo = dg.GRANDEZAS[chave][1]
    return "cm" if tipo == "comprimento" else un.unidade_de_apresentacao(tipo)


def na_tela(chave: str, valor: float) -> float:
    """Valor interno (kN, kN·m, m) na unidade de apresentação (w em cm, como o TQS)."""
    tipo = dg.GRANDEZAS[chave][1]
    return valor * 100.0 if tipo == "comprimento" else un.de_interna(valor, tipo, un.unidade_de_apresentacao(tipo))


def _tracejada(tipo: str) -> bool:
    return tipo != "ELU"


class PainelDiagramas(QWidget):
    """A viga com os apoios e, embaixo, os diagramas ligados, todos na mesma escala horizontal."""

    def __init__(self, dados: dg.DiagramasViga, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("painelDiagramasViga")
        self.d = dados
        self.visiveis = list(dg.ORDEM)
        self.selecionadas: list[str] = [dados.combinacoes[0][0]] if dados.combinacoes else []
        self.comb_w = next((n for n, t in dados.combinacoes if t == "ELS-QP"), self.selecionadas[0] if
                           self.selecionadas else "")
        self.envoltoria = False
        self.intermediarios = True                      # valores em 1/12 de cada trecho, além dos extremos (padrão)
        self.linhas_auxiliares = False                  # tracejadas cinza a cada 1/24 de cada trecho
        self.mostrar_reacoes = False                    # reação de cada apoio (máx / mín das combinações escolhidas)
        self.opacidade = 0.30
        self.escala_fixa: dict[str, float | None] = {k: None for k in dg.ORDEM}
        self.mouse: QPointF | None = None             # posição do mouse no desenho (coordenadas lógicas)
        # vista móvel (pedido de 18/11/2026): o desenho não se reenquadra sozinho; roda do mouse = zoom no ponteiro,
        # arrastar = mover, duplo clique (ou «Enquadrar») = enquadrar de novo
        self.zoom = 1.0
        self.desloc = QPointF(0.0, 0.0)
        self.base: tuple[float, float] | None = None  # tamanho lógico do desenho, fixado no enquadramento
        self._arrasto: QPointF | None = None
        self.enquadrar_sempre = False                 # opção: acompanhar o tamanho da janela (sem zoom nem movimento)
        self.setMouseTracking(True)
        self.setMinimumHeight(520)

    # --- geometria ----------------------------------------------------------------------------------------------
    def cor(self, combinacao: str) -> QColor:
        nomes = [n for n, _ in self.d.combinacoes]
        return QColor(PALETA[nomes.index(combinacao) % len(PALETA)] if combinacao in nomes else "#333333")

    def _x(self, s: float) -> float:
        largura = max(self._lw() - MARGEM_ESQ - MARGEM_DIR, 10)
        return MARGEM_ESQ + largura * s / max(self.d.comprimento, 1e-9)

    def _s(self, x: float) -> float:
        largura = max(self._lw() - MARGEM_ESQ - MARGEM_DIR, 10)
        return min(max((x - MARGEM_ESQ) / largura * self.d.comprimento, 0.0), self.d.comprimento)

    def paineis(self) -> list[tuple[str, QRectF]]:
        """(grandeza, retângulo do diagrama) dos diagramas ligados, de cima para baixo, abaixo da viga."""
        ks = [k for k in dg.ORDEM if k in self.visiveis]
        if not ks:
            return []
        h = (self._lh() - ALTURA_VIGA - 10) / len(ks)
        return [(k, QRectF(0, ALTURA_VIGA + i * h, self._lw(), h)) for i, k in enumerate(ks)]

    def curvas(self, chave: str) -> list[dg.Curva]:
        g = self.d.grandezas[chave]
        nomes = [self.comb_w] if chave == "w" else self.selecionadas
        return [c for c in g.curvas if c.combinacao in nomes]

    def limite(self, chave: str) -> float:
        """Meia altura da escala, na unidade de apresentação: a fixa ou o maior |valor| das curvas (automática)."""
        fixa = self.escala_fixa.get(chave)
        if fixa:
            return abs(fixa)
        vals = [abs(na_tela(chave, v)) for c in self.curvas(chave) for v in c.valores]
        if self.envoltoria and chave != "w":
            vals += [abs(na_tela(chave, v)) for c in self.d.grandezas[chave].curvas for v in c.valores]
        m = max(vals, default=0.0)
        return m if m > 1e-9 else 1.0

    def _y(self, chave: str, r: QRectF, valor_tela: float) -> float:
        """y do valor (na unidade de apresentação) no retângulo do diagrama."""
        topo, base = r.top() + 30, r.bottom() - 26
        if chave == "w":
            meio, meia = topo + 4, base - topo - 8
        else:
            meia = (base - topo) / 2 - 4
            meio = (topo + base) / 2
        sinal = 1.0 if SINAL_PARA_BAIXO[chave] else -1.0
        return meio + sinal * valor_tela / self.limite(chave) * meia

    # --- desenho ------------------------------------------------------------------------------------------------
    # --- vista: tamanho lógico, zoom e deslocamento ------------------------------------------------------------
    def _lw(self) -> float:
        return self.base[0] if self.base else float(QWidget.width(self))

    def _lh(self) -> float:
        return self.base[1] if self.base else float(QWidget.height(self))

    def tamanho_natural(self) -> tuple[float, float]:
        """Desenho sem enquadramento (como o TQS): x em escala própria do vão (PX_POR_M) e altura fixa por diagrama,
        sem esticar para a largura da janela."""
        n = max(len([k for k in dg.ORDEM if k in self.visiveis]), 1)
        return (MARGEM_ESQ + MARGEM_DIR + PX_POR_M * self.d.comprimento, ALTURA_VIGA + 10 + ALTURA_DIAGRAMA * n)

    def enquadrar(self) -> None:
        """Desenho inteiro na janela. Com «Enquadrar na janela» ligado, ele estica para o tamanho da janela; desligado,
        mantém as proporções naturais e só ajusta o zoom (uniforme) e o centro."""
        larg, alt = float(QWidget.width(self)), float(QWidget.height(self))
        if self.enquadrar_sempre:
            self.base = (larg, alt)
            self.zoom, self.desloc = 1.0, QPointF(0.0, 0.0)
        else:
            self.base = self.tamanho_natural()
            self.zoom = max(min(larg / self.base[0], alt / self.base[1]), 0.05)
            self.desloc = QPointF((larg - self.base[0] * self.zoom) / 2, (alt - self.base[1] * self.zoom) / 2)
        self.update()

    def para_logico(self, ponto: QPointF) -> QPointF:
        return QPointF((ponto.x() - self.desloc.x()) / self.zoom, (ponto.y() - self.desloc.y()) / self.zoom)

    def para_tela(self, ponto: QPointF) -> QPointF:
        return QPointF(ponto.x() * self.zoom + self.desloc.x(), ponto.y() * self.zoom + self.desloc.y())

    def ampliar(self, fator: float, centro: QPointF) -> None:
        """Zoom mantendo parado o ponto da tela `centro`."""
        antes = self.para_logico(centro)
        self.zoom = min(max(self.zoom * fator, 0.2), 20.0)
        self.desloc = QPointF(centro.x() - antes.x() * self.zoom, centro.y() - antes.y() * self.zoom)
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        if self.base is None or self.enquadrar_sempre:
            self.enquadrar()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        p.translate(self.desloc)
        p.scale(self.zoom, self.zoom)
        self._viga(p)
        if self.linhas_auxiliares:
            self._auxiliares(p)
        for chave, r in self.paineis():
            self._diagrama(p, chave, r)
        self._ponteiro(p)
        p.end()

    def _viga(self, p: QPainter) -> None:
        """Esquema da viga no modelo do escritório (18/11/2026): linha da viga entre as faces dos apoios, nome à esquerda,
        seção b/h (cm) e vão (m, eixo a eixo dos apoios) sobre cada trecho, triângulo e nome de cada apoio e as linhas das
        faces; tudo no mesmo x dos diagramas."""
        y = 60.0                                                 # cota da linha da viga
        cinza = QColor("#B9BEC6")
        apoios = sorted(self.d.apoios, key=lambda a: a.centro)
        p.setFont(QFont(self.font().family(), 11))
        p.setPen(QPen(QColor(CORES.texto), 1))
        x_ini = self._x(apoios[0].centro if apoios else 0.0)
        p.drawText(QPointF(x_ini + 4, 18), self.d.nome)
        secao = f"{_fmt(self.d.b * 100, 0)}/{_fmt(self.d.h * 100, 0)}"
        # trechos entre apoios consecutivos (sem apoios: a viga toda)
        trechos = ([(apoios[k], apoios[k + 1]) for k in range(len(apoios) - 1)] if len(apoios) > 1 else [(None, None)])
        for a, b in trechos:
            s0 = a.s1 if a else 0.0
            s1 = b.s0 if b else self.d.comprimento
            xa, xb = self._x(max(s0, 0.0)), self._x(min(s1, self.d.comprimento))
            vao = (b.centro - a.centro) if a and b else self.d.comprimento
            p.setPen(QPen(QColor(CORES.texto), 1.2))
            p.drawLine(QPointF(xa, y), QPointF(xb, y))
            p.setFont(QFont(self.font().family(), 11))
            p.drawText(QRectF(xa, 20, xb - xa, 18), Qt.AlignmentFlag.AlignCenter, secao)
            p.setFont(QFont(self.font().family(), 9))
            p.drawText(QRectF(xa, y - 18, xb - xa, 16), Qt.AlignmentFlag.AlignCenter, f"{_fmt(vao)}m")
            p.setPen(QPen(cinza, 1))                             # linhas das faces dos apoios
            for xf in (xa, xb):
                p.drawLine(QPointF(xf, y), QPointF(xf, y + 22))
        # a barra vai até o eixo do apoio; o trecho dentro do pilar fica esmaecido (pedido de 18/11/2026)
        p.setPen(QPen(QColor("#C4C9D0"), 1.2))
        for a in apoios:
            for lado in (a.s0, a.s1):
                xa_, xb_ = sorted((max(min(a.centro, self.d.comprimento), 0.0), max(min(lado, self.d.comprimento), 0.0)))
                if xb_ - xa_ > 1e-6:
                    p.drawLine(QPointF(self._x(xa_), y), QPointF(self._x(xb_), y))
        p.setFont(QFont(self.font().family(), 11))
        for a in apoios:
            xc = self._x(a.centro)
            p.setPen(QPen(QColor(CORES.texto), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([QPointF(xc, y + 1), QPointF(xc - 7, y + 13), QPointF(xc + 7, y + 13)]))
            p.drawText(QRectF(xc - 30, y - 24, 60, 18), Qt.AlignmentFlag.AlignCenter, a.nome)
        if self.mostrar_reacoes:
            self._reacoes(p, y)
        p.setPen(QPen(QColor(CORES.borda_forte), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(0, ALTURA_VIGA - 2), QPointF(self._lw(), ALTURA_VIGA - 2))

    def _auxiliares(self, p: QPainter) -> None:
        """Linhas verticais tracejadas, cinza e finas, a cada 1/24 de cada trecho, da viga até o último diagrama."""
        caneta = QPen(QColor("#A7ADB6"), 0.6, Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        p.setPen(caneta)
        for sg in self.d.pontos_divisao(DIVISOES_AUX, internos=False):
            xg = self._x(sg)
            p.drawLine(QPointF(xg, 40), QPointF(xg, self._lh() - 4))

    def texto_reacao(self, apoio_nome: str) -> str:
        """«máx / mín» da reação do apoio entre as combinações escolhidas (um valor só quando coincidem), em tf."""
        u = un.unidade_de_apresentacao("forca")
        for a, mx, mn in self.d.reacoes(self.selecionadas):
            if a.nome == apoio_nome and mx is not None:
                vmx, vmn = (un.de_interna(e.valor, "forca", u) for e in (mx, mn))
                return f"{_fmt(vmx)}{u}" if abs(vmx - vmn) < 0.005 else f"{_fmt(vmx)}{u} / {_fmt(vmn)}{u}"
        return ""

    def _reacoes(self, p: QPainter, y: float) -> None:
        """Seta para cima sob o apoio e a reação (máx / mín) à esquerda, como no TQS (pedido de 18/11/2026)."""
        verde = QColor("#1E8E3E")
        p.setFont(QFont(self.font().family(), 10))
        for a in self.d.apoios:
            xc = self._x(a.centro)
            p.setPen(QPen(verde, 1.2))
            p.drawLine(QPointF(xc, y + 34), QPointF(xc, y + 16))
            p.drawLine(QPointF(xc, y + 16), QPointF(xc - 3, y + 22))
            p.drawLine(QPointF(xc, y + 16), QPointF(xc + 3, y + 22))
            t = self.texto_reacao(a.nome)
            larg = p.fontMetrics().horizontalAdvance(t)
            xt = xc - 6 - larg if xc - 6 - larg > 2 else xc + 6
            p.drawText(QPointF(xt, y + 33), t)

    def _diagrama(self, p: QPainter, chave: str, r: QRectF) -> None:
        g = self.d.grandezas[chave]
        u = unidade(chave)
        curvas = self.curvas(chave)
        nomes = ", ".join(c.combinacao for c in curvas) or "nenhuma combinação"
        p.setPen(QPen(QColor(CORES.texto), 1))
        # rótulo curto à esquerda, como no TQS (pedido de 18/11/2026): «Mk» e a unidade embaixo
        p.setFont(QFont(self.font().family(), 12))
        p.drawText(QRectF(6, r.center().y() - 20, 50, 20), Qt.AlignmentFlag.AlignLeft, ROTULO[chave])
        p.drawText(QRectF(6, r.center().y(), 60, 20), Qt.AlignmentFlag.AlignLeft, f"({u})")
        # a combinação que originou o diagrama, sobre ele
        p.setFont(QFont(self.font().family(), 9))
        origem = "envoltória das combinações" if self.envoltoria and chave != "w" else nomes
        p.drawText(QPointF(self._x(0.0), r.top() + 18), origem)
        x0, x1 = self._x(0.0), self._x(self.d.comprimento)
        y0 = self._y(chave, r, 0.0)
        lim = self.limite(chave)
        # quadriculado cinza claro (pedido de 18/11/2026): verticais nas divisões de x, horizontais a cada quarto da escala
        p.setPen(QPen(QColor("#E6E9EE"), 1))
        topo_g, base_g = self._y(chave, r, -lim if chave != "w" else 0.0), self._y(chave, r, lim)
        topo_g, base_g = min(topo_g, base_g), max(topo_g, base_g)
        for sg in self.d.pontos_divisao(DIVISOES, internos=False):
            xg = self._x(sg)
            p.drawLine(QPointF(xg, topo_g), QPointF(xg, base_g))
        for i in range(0 if chave == "w" else -4, 5):
            yg = self._y(chave, r, lim * i / 4)
            p.drawLine(QPointF(x0, yg), QPointF(x1, yg))
        p.setPen(QPen(QColor(CORES.texto_secundario), 1))
        p.drawLine(QPointF(x0, y0), QPointF(x1, y0))
        p.setFont(QFont(self.font().family(), 8))
        for frac in ((0.0, 1.0) if chave == "w" else (-1.0, 0.0, 1.0)):
            v = frac * lim
            yy = self._y(chave, r, v)
            p.drawText(QRectF(60, yy - 8, MARGEM_ESQ - 66, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       _fmt(v))
        escala = "fixa" if self.escala_fixa.get(chave) else "automática"
        p.drawText(QRectF(r.right() - MARGEM_DIR - 200, r.top() + 6, 200 + MARGEM_DIR - 8, 14),
                   Qt.AlignmentFlag.AlignRight, f"escala {escala}: ±{_fmt(lim)} {u}")
        # envoltória (preenchida)
        if self.envoltoria and chave != "w":
            s, vmax, vmin = g.envoltoria()
            if s:
                pol = QPolygonF([QPointF(self._x(a), self._y(chave, r, na_tela(chave, b))) for a, b in zip(s, vmax)]
                                + [QPointF(self._x(a), self._y(chave, r, na_tela(chave, b)))
                                   for a, b in zip(reversed(s), reversed(vmin))])
                cor = QColor("#4A78F0")
                cor.setAlphaF(self.opacidade)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(cor)
                p.drawPolygon(pol)
        # curvas
        for c in curvas:
            cor = COR_W if chave == "w" else self.cor(c.combinacao)
            caminho = QPainterPath()
            pts = [QPointF(self._x(s), self._y(chave, r, na_tela(chave, v))) for s, v in zip(c.s, c.valores)]
            if not pts:
                continue
            preench = QPainterPath(QPointF(pts[0].x(), y0))
            for q in pts:
                preench.lineTo(q)
            preench.lineTo(QPointF(pts[-1].x(), y0))
            fundo = QColor(cor)
            fundo.setAlphaF(0.10)
            p.fillPath(preench, fundo)
            caminho.moveTo(pts[0])
            for q in pts[1:]:
                caminho.lineTo(q)
            p.setPen(QPen(cor, 2, Qt.PenStyle.DashLine if _tracejada(c.tipo) else Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(caminho)
        # extremos com a combinação que os origina
        nomes_sel = [c.combinacao for c in curvas]
        mx, mn = g.extremos(nomes_sel) if nomes_sel else (None, None)
        feitos = set()
        for e, rot in ((mx, "máx."), (mn, "mín.")):
            if e is None or abs(na_tela(chave, e.valor)) < 0.005 or (round(e.s, 3), round(e.valor, 6)) in feitos:
                continue
            feitos.add((round(e.s, 3), round(e.valor, 6)))
            self._rotulo(p, chave, r, e, rot, u)
        if self.intermediarios:
            self._intermediarios(p, chave, r, curvas)
        # legenda das combinações
        p.setFont(QFont(self.font().family(), 8))
        xl = r.right() - MARGEM_DIR + 6
        for i, c in enumerate(curvas[:6]):
            cor = COR_W if chave == "w" else self.cor(c.combinacao)
            yy = r.top() + 30 + 14 * i
            p.setPen(QPen(cor, 2, Qt.PenStyle.DashLine if _tracejada(c.tipo) else Qt.PenStyle.SolidLine))
            p.drawLine(QPointF(xl, yy), QPointF(xl + 14, yy))
            p.setPen(QPen(QColor(CORES.texto), 1))
            p.drawText(QPointF(xl + 17, yy + 4), c.combinacao.split(" (")[0])
        # sem os números do eixo x (pedido de 18/11/2026: confundiam com os valores); x aparece no ponteiro do mouse

    def _rotulo(self, p: QPainter, chave: str, r: QRectF, e: dg.Extremo, rot: str, u: str) -> None:
        """Máximo ou mínimo: o ponto e só o valor (pedido de 18/11/2026); a combinação e o x ficam no caso governante
        e no ponteiro do mouse."""
        v = na_tela(chave, e.valor)
        q = QPointF(self._x(e.s), self._y(chave, r, v))
        p.setBrush(QColor(CORES.texto))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(q, 3.5, 3.5)
        p.setFont(QFont(self.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QPen(QColor(CORES.texto), 1))
        self._texto_no_ponto(p, r, q, _fmt(v))

    def _texto_no_ponto(self, p: QPainter, r: QRectF, q: QPointF, texto: str) -> None:
        """Texto centrado em x no ponto, do lado de fora do diagrama (acima se o ponto está na metade de cima)."""
        fm = p.fontMetrics()
        w = fm.horizontalAdvance(texto) + 4
        acima = q.y() <= r.center().y()
        x = min(max(q.x() - w / 2, MARGEM_ESQ - 2), self._lw() - MARGEM_DIR - w)
        caixa = QRectF(x, q.y() - 17 if acima else q.y() + 3, w, 14)
        p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)

    def _intermediarios(self, p: QPainter, chave: str, r: QRectF, curvas) -> None:
        """Ordenadas e valores nos pontos que dividem cada trecho em DIVISOES partes iguais (padrão ligado, 18/11/2026),
        em letra menor e cor mais clara que os extremos, na cor da combinação."""
        y0 = self._y(chave, r, 0.0)
        mx, mn = self.d.grandezas[chave].extremos([c.combinacao for c in curvas]) if curvas else (None, None)
        nos_extremos = {round(e.s, 6) for e in (mx, mn) if e is not None}   # lá já vai o valor em destaque
        p.setFont(QFont(self.font().family(), 7))
        for c in curvas:
            cor = QColor(COR_W if chave == "w" else self.cor(c.combinacao))
            cor.setAlphaF(0.75)
            for s in self.d.pontos_divisao(DIVISOES):
                v = na_tela(chave, c.valor(s))
                q = QPointF(self._x(s), self._y(chave, r, v))
                p.setPen(QPen(cor, 1))
                p.drawLine(QPointF(q.x(), y0), q)                     # ordenada, como no TQS
                if round(s, 6) not in nos_extremos:
                    self._texto_no_ponto(p, r, q, _fmt(v))

    def _ponteiro(self, p: QPainter) -> None:
        """Linha vertical em todos os diagramas e, no diagrama sob o mouse, o valor de cada combinação em x."""
        if self.mouse is None or not (MARGEM_ESQ <= self.mouse.x() <= self._lw() - MARGEM_DIR):
            return
        s = self._s(self.mouse.x())
        x = self._x(s)
        p.setPen(QPen(QColor(CORES.petroleo), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, 22), QPointF(x, self._lh()))
        alvo = next(((k, r) for k, r in self.paineis() if r.contains(self.mouse)), None)
        linhas = self.linhas_ponteiro()
        if alvo is not None:
            k, r = alvo
            for c in self.curvas(k):
                p.setBrush(COR_W if k == "w" else self.cor(c.combinacao))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x, self._y(k, r, na_tela(k, c.valor(s)))), 3, 3)
        p.resetTransform()                          # a caixa do valor fica no tamanho da tela, com qualquer zoom
        m = self.para_tela(self.mouse)
        p.setFont(QFont(self.font().family(), 9))
        fm = p.fontMetrics()
        w = max(fm.horizontalAdvance(t) for t in linhas) + 14
        h = 16 * len(linhas) + 8
        bx = m.x() + 14 if m.x() + 14 + w < QWidget.width(self) else m.x() - 14 - w
        by = min(m.y() + 12, QWidget.height(self) - h - 2)
        caixa = QRectF(bx, by, w, h)
        p.setBrush(QColor(255, 255, 255, 240))
        p.setPen(QPen(QColor(CORES.petroleo), 1))
        p.drawRoundedRect(caixa, 4, 4)
        p.setPen(QPen(QColor(CORES.texto), 1))
        for i, t in enumerate(linhas):
            p.drawText(QPointF(bx + 7, by + 18 + 16 * i), t)

    def linhas_ponteiro(self) -> list[str]:
        """O texto mostrado no ponteiro: a estação e o valor de cada combinação do diagrama sob o mouse."""
        if self.mouse is None:
            return []
        s = self._s(self.mouse.x())
        linhas = [f"x = {_fmt(s)} m"]
        alvo = next((k for k, r in self.paineis() if r.contains(self.mouse)), None)
        if alvo is not None:
            linhas += [f"{c.combinacao.split(' (')[0]}: {ROTULO[alvo]} = {_fmt(na_tela(alvo, c.valor(s)))} {unidade(alvo)}"
                       for c in self.curvas(alvo)]
        return linhas

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self._arrasto is not None:
            self.desloc += evento.position() - self._arrasto
            self._arrasto = evento.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.mouse = self.para_logico(evento.position())
        self.update()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if not self.enquadrar_sempre and evento.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._arrasto = evento.position()

    def mouseReleaseEvent(self, _evento) -> None:  # noqa: N802
        self._arrasto = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, _evento) -> None:  # noqa: N802
        self.enquadrar()

    def wheelEvent(self, evento) -> None:  # noqa: N802
        passos = evento.angleDelta().y() / 120.0
        if passos and not self.enquadrar_sempre:
            self.ampliar(1.15 ** passos, evento.position())

    def leaveEvent(self, _evento) -> None:  # noqa: N802
        self.mouse = None
        self.update()


class PainelDeformada(QWidget):
    """A deformada ampliada (só para ver) sobre o eixo original, com os apoios e a consulta em x."""

    def __init__(self, dados: dg.DiagramasViga, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("painelDeformada")
        self.d = dados
        self.comb = ""
        self.x_consulta = dados.comprimento / 2
        self.amplificacao = 1.0               # multiplica a escala automática
        self.setMinimumHeight(220)

    def curva(self) -> dg.Curva | None:
        return self.d.grandezas["w"].curva(self.comb)

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        x0, x1 = 70.0, self.width() - 70.0
        y = 60.0

        def X(s):  # noqa: N802
            return x0 + (x1 - x0) * s / self.d.comprimento
        p.setPen(QPen(QColor("#9AA3AF"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        p.setFont(QFont(self.font().family(), 9))
        for a in self.d.apoios:
            xc = X(a.centro)
            p.setPen(QPen(QColor(CORES.texto), 1.2))
            p.setBrush(QColor(CORES.fundo_vista))
            p.drawPolygon(QPolygonF([QPointF(xc, y), QPointF(xc - 9, y + 16), QPointF(xc + 9, y + 16)]))
            p.drawText(QRectF(xc - 30, y + 18, 60, 16), Qt.AlignmentFlag.AlignCenter, a.nome)
        c = self.curva()
        if c is not None and c.valores:
            wmax = max(abs(v) for v in c.valores) or 1.0
            k = 70.0 / wmax * self.amplificacao
            pts = [QPointF(X(s), y + v * k) for s, v in zip(c.s, c.valores)]
            cam = QPainterPath(pts[0])
            for q in pts[1:]:
                cam.lineTo(q)
            p.setPen(QPen(COR_W, 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(cam)
            xq, wq = X(self.x_consulta), c.valor(self.x_consulta)
            p.setPen(QPen(COR_W, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(xq, y - 22), QPointF(xq, y + wq * k))
            p.setBrush(COR_W)
            p.drawEllipse(QPointF(xq, y + wq * k), 4.5, 4.5)
            p.setPen(QPen(QColor(CORES.texto), 1))
            p.setFont(QFont(self.font().family(), 9, QFont.Weight.DemiBold))
            p.drawText(QRectF(xq - 140, y - 44, 280, 18), Qt.AlignmentFlag.AlignCenter,
                       f"x = {_fmt(self.x_consulta)} m   |w| = {_fmt(abs(wq) * 100, 3)} cm   ({self.comb})")
            p.setFont(QFont(self.font().family(), 8))
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.drawText(QRectF(8, 8, self.width() - 16, 16), Qt.AlignmentFlag.AlignLeft,
                       "Deformada ampliada só para visualização; o valor físico é o da consulta e da tabela.")
        yc = self.height() - 26.0
        p.setPen(QPen(QColor(CORES.texto), 1))
        p.drawLine(QPointF(x0, yc), QPointF(x1, yc))
        for xx in (x0, x1):
            p.drawLine(QPointF(xx, yc - 6), QPointF(xx, yc + 6))
        p.setFont(QFont(self.font().family(), 9, QFont.Weight.DemiBold))
        p.drawText(QRectF((x0 + x1) / 2 - 60, yc + 2, 120, 18), Qt.AlignmentFlag.AlignCenter,
                   f"{_fmt(self.d.comprimento)} m")
        p.end()


class JanelaDiagramasViga(QDialog):
    def __init__(self, dados: dg.DiagramasViga, nome_pavimento: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("diagramasViga")
        self.d = dados
        self.setWindowTitle(f"Diagramas da viga • {dados.nome}" + (f" • {nome_pavimento}" if nome_pavimento else ""))
        principal = QHBoxLayout(self)
        esquerda = QVBoxLayout()
        cab = QLabel(f"<b style='font-size:15px'>{dados.nome}</b> &nbsp; Seção: {_fmt(dados.b * 100, 0)} × "
                     f"{_fmt(dados.h * 100, 0)} cm &nbsp;&nbsp; Comprimento: {_fmt(dados.comprimento)} m &nbsp;&nbsp; "
                     f"Apoios: {' – '.join(a.nome for a in dados.apoios)}"
                     + (f" &nbsp;&nbsp; Pavimento: {nome_pavimento}" if nome_pavimento else ""))
        esquerda.addWidget(cab)
        aviso = QLabel("Esforços e deslocamentos da grelha do pavimento (solver do Estructo), ainda não comparados "
                       "com o TQS (K.7, CT-D4). Sem 2ª ordem e sem estabilidade global.")
        aviso.setStyleSheet(f"color:{CORES.ambar}")
        aviso.setWordWrap(True)
        esquerda.addWidget(aviso)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasDiagramasViga")
        esquerda.addWidget(self.abas, 1)
        principal.addLayout(esquerda, 1)
        # --- aba Diagramas
        aba = QWidget()
        col = QVBoxLayout(aba)
        self.painel = PainelDiagramas(dados)
        col.addWidget(self.painel, 1)
        self.governante = QTableWidget(0, 6)
        self.governante.setObjectName("casoGovernante")
        self.governante.setHorizontalHeaderLabels(("Grandeza", "Máximo", "x (m)", "Combinação", "Mínimo",
                                                   "x (m) / Combinação"))
        self.governante.verticalHeader().setVisible(False)
        self.governante.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.governante.setMaximumHeight(150)
        col.addWidget(QLabel("<b>Caso governante</b> (entre as combinações escolhidas)"))
        col.addWidget(self.governante)
        self.abas.addTab(aba, "Diagramas")
        # --- aba Valores
        self.valores = QTableWidget()
        self.valores.setObjectName("valoresDiagramasViga")
        self.valores.verticalHeader().setVisible(False)
        self.abas.addTab(self.valores, "Valores")
        # --- aba Resumo
        self.resumo = QTableWidget(0, 7)
        self.resumo.setObjectName("resumoDiagramasViga")
        self.resumo.setHorizontalHeaderLabels(("Grandeza", "Máximo", "x (m)", "Combinação", "Mínimo", "x (m)",
                                               "Combinação"))
        self.resumo.verticalHeader().setVisible(False)
        self.resumo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        aba_r = QWidget()
        cr = QVBoxLayout(aba_r)
        cr.addWidget(QLabel("<b>Extremos de cada grandeza entre TODAS as combinações (w só nas de serviço)</b>"))
        cr.addWidget(self.resumo)
        self.texto_flechas = QLabel()
        self.texto_flechas.setWordWrap(True)
        cr.addWidget(self.texto_flechas)
        cr.addStretch(1)
        self.abas.addTab(aba_r, "Resumo")
        # --- aba Deslocamentos
        aba_d = QWidget()
        cd = QGridLayout(aba_d)
        self.comb_desloc = QComboBox()
        self.comb_desloc.setObjectName("combinacaoDeslocamentos")
        for n, t in dados.combinacoes:
            self.comb_desloc.addItem(f"{n} ({t})", n)
        cd.addWidget(QLabel("Combinação:"), 0, 0)
        cd.addWidget(self.comb_desloc, 0, 1)
        self.consulta_x = QDoubleSpinBox()
        self.consulta_x.setObjectName("consultaX")
        self.consulta_x.setRange(0.0, dados.comprimento)
        self.consulta_x.setDecimals(2)
        self.consulta_x.setSingleStep(0.25)
        self.consulta_x.setSuffix(" m")
        self.consulta_x.setValue(dados.comprimento / 2)
        cd.addWidget(QLabel("Consulta em x:"), 0, 2)
        cd.addWidget(self.consulta_x, 0, 3)
        self.amplia = QSlider(Qt.Orientation.Horizontal)
        self.amplia.setRange(20, 300)
        self.amplia.setValue(100)
        cd.addWidget(QLabel("Amplificação visual:"), 0, 4)
        cd.addWidget(self.amplia, 0, 5)
        self.deformada = PainelDeformada(dados)
        cd.addWidget(self.deformada, 1, 0, 1, 6)
        self.tabela_w = QTableWidget(0, 2)
        self.tabela_w.setObjectName("deslocamentosPorEstacao")
        self.tabela_w.setHorizontalHeaderLabels(("x (m)", "|w| (cm)"))
        self.tabela_w.verticalHeader().setVisible(False)
        self.tabela_w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        cd.addWidget(self.tabela_w, 2, 0, 1, 3)
        self.verificacao = QLabel()
        self.verificacao.setObjectName("verificacaoServico")
        self.verificacao.setWordWrap(True)
        self.verificacao.setAlignment(Qt.AlignmentFlag.AlignTop)
        cd.addWidget(self.verificacao, 2, 3, 1, 3)
        self.abas.addTab(aba_d, "Deslocamentos")
        # --- painel da direita
        lado = QVBoxLayout()
        g1 = QGroupBox("Combinações")
        c1 = QVBoxLayout(g1)
        self.lista = QListWidget()
        self.lista.setObjectName("listaCombinacoes")
        for n, t in dados.combinacoes:
            it = QListWidgetItem(f"{n}  [{t}]")
            it.setData(Qt.ItemDataRole.UserRole, n)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if n in self.painel.selecionadas else Qt.CheckState.Unchecked)
            it.setForeground(self.painel.cor(n))
            self.lista.addItem(it)
        c1.addWidget(self.lista)
        self.envoltoria = QCheckBox("Envoltória (todas as combinações)")
        self.envoltoria.setObjectName("envoltoria")
        c1.addWidget(self.envoltoria)
        self.valores_intermediarios = QCheckBox("Valores intermediários (1/12)")
        self.valores_intermediarios.setObjectName("valoresIntermediarios")
        self.valores_intermediarios.setChecked(True)
        c1.addWidget(self.valores_intermediarios)
        self.auxiliares = QCheckBox("Linhas auxiliares (1/24)")
        self.auxiliares.setObjectName("linhasAuxiliares")
        c1.addWidget(self.auxiliares)
        self.reacoes = QCheckBox("Reações de apoio (máx / mín)")
        self.reacoes.setObjectName("reacoesApoio")
        c1.addWidget(self.reacoes)
        c1.addWidget(QLabel("Opacidade da envoltória"))
        self.opacidade = QSlider(Qt.Orientation.Horizontal)
        self.opacidade.setRange(5, 90)
        self.opacidade.setValue(30)
        c1.addWidget(self.opacidade)
        c1.addWidget(QLabel("Deslocamento (w) da combinação:"))
        self.comb_w = QComboBox()
        self.comb_w.setObjectName("combinacaoW")
        for n, t in dados.combinacoes:
            self.comb_w.addItem(f"{n} ({t})", n)
        self.comb_w.setCurrentIndex(max(self.comb_w.findData(self.painel.comb_w), 0))
        c1.addWidget(self.comb_w)
        lado.addWidget(g1)
        g2 = QGroupBox("Diagramas")
        c2 = QVBoxLayout(g2)
        self.marcas = {}
        for k in dg.ORDEM:
            self.marcas[k] = QCheckBox(f"{dg.GRANDEZAS[k][0]} ({k})")
            self.marcas[k].setChecked(True)
            self.marcas[k].toggled.connect(self._diagramas)
            c2.addWidget(self.marcas[k])
        lado.addWidget(g2)
        g3 = QGroupBox("Escala vertical")
        c3 = QGridLayout(g3)
        self.auto = QRadioButton("Automática")
        self.fixa = QRadioButton("Fixa:")
        self.auto.setChecked(True)
        grupo = QButtonGroup(self)
        grupo.addButton(self.auto)
        grupo.addButton(self.fixa)
        self.escala_de = QComboBox()
        for k in dg.ORDEM:
            self.escala_de.addItem(k, k)
        self.valor_fixo = QDoubleSpinBox()
        self.valor_fixo.setObjectName("escalaFixa")
        self.valor_fixo.setRange(0.001, 1e6)
        self.valor_fixo.setDecimals(3)
        self.unidade_fixa = QLabel()
        c3.addWidget(self.auto, 0, 0, 1, 3)
        c3.addWidget(self.fixa, 1, 0)
        c3.addWidget(self.escala_de, 1, 1)
        c3.addWidget(self.valor_fixo, 2, 0, 1, 2)
        c3.addWidget(self.unidade_fixa, 2, 2)
        lado.addWidget(g3)
        g5 = QGroupBox("Vista")
        c5 = QVBoxLayout(g5)
        self.enquadrar_sempre = QCheckBox("Enquadrar na janela (sempre)")
        self.enquadrar_sempre.setObjectName("enquadrarSempre")
        self.enquadrar_sempre.setToolTip("Ligado: o desenho acompanha o tamanho da janela. Desligado: roda do mouse dá "
                                         "zoom, arrastar move e duplo clique enquadra.")
        self.enquadrar_sempre.toggled.connect(self._enquadrar_sempre)
        bt_enq = QPushButton("Enquadrar agora")
        bt_enq.clicked.connect(self.painel.enquadrar)
        c5.addWidget(self.enquadrar_sempre)
        c5.addWidget(bt_enq)
        lado.addWidget(g5)
        g4 = QGroupBox("Ações")
        c4 = QVBoxLayout(g4)
        copiar = QPushButton("Copiar valores")
        copiar.clicked.connect(self.copiar_valores)
        exportar = QPushButton("Exportar imagem…")
        exportar.clicked.connect(lambda: self.exportar_imagem())
        dxf = QPushButton("Exportar DXF…")
        dxf.setObjectName("exportarDxf")
        dxf.clicked.connect(lambda: self.exportar_dxf())
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        for b in (copiar, exportar, dxf, fechar):
            c4.addWidget(b)
        lado.addWidget(g4)
        lado.addStretch(1)
        moldura = QFrame()
        moldura.setLayout(lado)
        moldura.setFixedWidth(290)
        principal.addWidget(moldura)
        # ligações
        self.lista.itemChanged.connect(self._combinacoes)
        self.envoltoria.toggled.connect(self._combinacoes)
        self.valores_intermediarios.toggled.connect(self._combinacoes)
        self.reacoes.toggled.connect(self._combinacoes)
        self.auxiliares.toggled.connect(self._combinacoes)
        self.opacidade.valueChanged.connect(self._combinacoes)
        self.comb_w.currentIndexChanged.connect(self._combinacoes)
        self.auto.toggled.connect(self._escala)
        self.escala_de.currentIndexChanged.connect(self._escala_escolhida)
        self.valor_fixo.valueChanged.connect(self._escala)
        self.comb_desloc.currentIndexChanged.connect(self._deslocamentos)
        self.consulta_x.valueChanged.connect(self._deslocamentos)
        self.amplia.valueChanged.connect(self._deslocamentos)
        self.comb_desloc.setCurrentIndex(max(self.comb_desloc.findData(self.painel.comb_w), 0))
        self._escala_escolhida()
        self._combinacoes()
        self._deslocamentos()
        self.resize(1500, 950)

    # --- reações aos controles --------------------------------------------------------------------------------------
    def selecionadas(self) -> list[str]:
        return [self.lista.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.CheckState.Checked]

    def _combinacoes(self, *_):
        self.painel.selecionadas = self.selecionadas()
        self.painel.envoltoria = self.envoltoria.isChecked()
        self.painel.intermediarios = self.valores_intermediarios.isChecked()
        self.painel.mostrar_reacoes = self.reacoes.isChecked()
        self.painel.linhas_auxiliares = self.auxiliares.isChecked()
        self.painel.opacidade = self.opacidade.value() / 100.0
        self.painel.comb_w = self.comb_w.currentData() or ""
        self.painel.update()
        self._governante()
        self._valores()
        self._resumo()

    def _diagramas(self, *_):
        self.painel.visiveis = [k for k in dg.ORDEM if self.marcas[k].isChecked()]
        self.painel.update()

    def _escala_escolhida(self, *_):
        k = self.escala_de.currentData()
        self.unidade_fixa.setText(unidade(k))
        self.valor_fixo.blockSignals(True)
        self.valor_fixo.setValue(self.painel.escala_fixa.get(k) or round(self.painel.limite(k), 3))
        self.valor_fixo.blockSignals(False)
        self.fixa.setChecked(bool(self.painel.escala_fixa.get(k)))
        self.auto.setChecked(not self.painel.escala_fixa.get(k))

    def _escala(self, *_):
        k = self.escala_de.currentData()
        self.painel.escala_fixa[k] = None if self.auto.isChecked() else self.valor_fixo.value()
        self.painel.update()

    def _enquadrar_sempre(self, ligado: bool) -> None:
        self.painel.enquadrar_sempre = ligado
        if ligado:
            self.painel.enquadrar()

    def definir_escala_fixa(self, chave: str, valor: float | None) -> None:
        """Escala fixa (meia altura do diagrama, na unidade de apresentação) ou automática com None."""
        self.escala_de.setCurrentIndex(self.escala_de.findData(chave))
        if valor is None:
            self.auto.setChecked(True)
        else:
            self.fixa.setChecked(True)
            self.valor_fixo.setValue(valor)
        self._escala()

    def _governante(self):
        linhas = self.d.governantes(self.painel.selecionadas)
        self.governante.setRowCount(0)
        for k, mx, mn in linhas:
            if k == "w":
                mx, mn = self.d.grandezas["w"].extremos([self.painel.comb_w])
            u = unidade(k)
            r = self.governante.rowCount()
            self.governante.insertRow(r)
            vals = (f"{dg.GRANDEZAS[k][0]} ({k})",
                    f"{_fmt(na_tela(k, mx.valor))} {u}" if mx else "–", _fmt(mx.s) if mx else "–",
                    mx.combinacao if mx else "–",
                    f"{_fmt(na_tela(k, mn.valor))} {u}" if mn else "–",
                    f"{_fmt(mn.s)} / {mn.combinacao}" if mn else "–")
            for j, t in enumerate(vals):
                self.governante.setItem(r, j, QTableWidgetItem(t))

    def _valores(self):
        """Valores nos pontos que dividem cada trecho em 12 partes (os do diagrama, pontas incluídas); w só nas
        combinações de serviço (18/11/2026)."""
        nomes = self.painel.selecionadas
        def chaves(n):
            return [k for k in dg.ORDEM if k != "w" or self.d.tipo_da(n).startswith("ELS")]
        cab = ["x (m)"]
        for n in nomes:
            cab += [f"{ROTULO[k]} ({unidade(k)}) {n.split(' (')[0]}" for k in chaves(n)]
        g = self.d.grandezas
        xs = self.d.pontos_divisao(DIVISOES, internos=False)
        self.valores.clear()
        self.valores.setColumnCount(len(cab))
        self.valores.setHorizontalHeaderLabels(cab)
        self.valores.setRowCount(len(xs))
        for i, s in enumerate(xs):
            self.valores.setItem(i, 0, QTableWidgetItem(_fmt(s)))
            j = 1
            for n in nomes:
                for k in chaves(n):
                    c = g[k].curva(n)
                    casas = 3 if k == "w" else 2
                    self.valores.setItem(i, j, QTableWidgetItem(_fmt(na_tela(k, c.valor(s)), casas) if c else "–"))
                    j += 1

    def _resumo(self):
        self.resumo.setRowCount(0)
        els = [n for n, t in self.d.combinacoes if t.startswith("ELS")]
        for k, mx, mn in self.d.governantes():
            if k == "w" and els:                     # deslocamento só faz sentido em serviço
                mx, mn = self.d.grandezas["w"].extremos(els)
            u = unidade(k)
            r = self.resumo.rowCount()
            self.resumo.insertRow(r)
            vals = (f"{dg.GRANDEZAS[k][0]} ({k})", f"{_fmt(na_tela(k, mx.valor))} {u}" if mx else "–",
                    _fmt(mx.s) if mx else "–", mx.combinacao if mx else "–",
                    f"{_fmt(na_tela(k, mn.valor))} {u}" if mn else "–", _fmt(mn.s) if mn else "–",
                    mn.combinacao if mn else "–")
            for j, t in enumerate(vals):
                self.resumo.setItem(r, j, QTableWidgetItem(t))
        self.texto_flechas.setText(self._texto_flechas())

    def _texto_flechas(self) -> str:
        if not self.d.flechas:
            return "Flecha verificada: sem verificação de serviço (rode Dimensionamento › Vigas)."
        partes = []
        for f in self.d.flechas:
            sit = "OK" if f.ok else "excede o limite"
            partes.append(f"Vão {f.indice}: flecha verificada {_fmt(f.a_verif * 100)} cm, limite {_fmt(f.lim * 100)} cm "
                          f"(NBR 6118, 13.3, Tabela 13.3): <b>{sit}</b>")
        return ("<b>Flecha verificada</b> (grelha não linear com as armaduras, D-287; difere do w elástico dos "
                "diagramas):<br>" + "<br>".join(partes))

    def _deslocamentos(self, *_):
        dfm = self.deformada
        dfm.comb = self.comb_desloc.currentData() or ""
        dfm.x_consulta = self.consulta_x.value()
        dfm.amplificacao = self.amplia.value() / 100.0
        dfm.update()
        c = dfm.curva()
        xs = self.d.pontos_divisao(DIVISOES, internos=False) + [self.consulta_x.value()]   # 1/12 de cada trecho
        xs = sorted(set(round(x, 6) for x in xs))
        self.tabela_w.setRowCount(len(xs))
        for i, x in enumerate(xs):
            self.tabela_w.setItem(i, 0, QTableWidgetItem(_fmt(x)))
            self.tabela_w.setItem(i, 1, QTableWidgetItem(_fmt(abs(c.valor(x)) * 100, 3) if c else "–"))
        self.verificacao.setText("<b>Verificação de serviço</b><br>" + self._texto_flechas())

    # --- ações --------------------------------------------------------------------------------------------------
    def copiar_valores(self) -> str:
        t = self.valores
        linhas = ["\t".join(t.horizontalHeaderItem(j).text() for j in range(t.columnCount()))]
        for i in range(t.rowCount()):
            linhas.append("\t".join((t.item(i, j).text() if t.item(i, j) else "") for j in range(t.columnCount())))
        texto = "\n".join(linhas)
        QGuiApplication.clipboard().setText(texto)
        return texto

    def exportar_dxf(self, caminho: str | None = None) -> str | None:
        """Os diagramas ligados, com as combinações, a escala e os valores intermediários da tela, em DXF."""
        from estructo.vigas import diagramas_dxf as ddx
        if caminho is None:
            caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", f"Diagramas {self.d.nome}.dxf", "DXF (*.dxf)")
            if not caminho:
                return None
        p = self.painel
        return ddx.exportar_dxf(self.d, caminho, chaves=p.visiveis, combinacoes=p.selecionadas, comb_w=p.comb_w,
                                intermediarios=p.intermediarios, escala_fixa=dict(p.escala_fixa),
                                reacoes=p.mostrar_reacoes, auxiliares=p.linhas_auxiliares)

    def exportar_imagem(self, caminho: str | None = None) -> str | None:
        if caminho is None:
            caminho, _ = QFileDialog.getSaveFileName(self, "Exportar imagem", f"Diagramas {self.d.nome}.png",
                                                     "PNG (*.png)")
            if not caminho:
                return None
        self.painel.grab().save(caminho)
        return caminho
