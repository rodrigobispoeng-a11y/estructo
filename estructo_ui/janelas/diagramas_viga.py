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
(A aba Deslocamentos saiu em 18/11/2026: o w está na aba Diagramas, a tabela em Valores e a flecha no Resumo.)

O dado vem de `estructo.vigas.diagramas` (sem Qt); esta tela só desenha. Valores na unidade de apresentação do projeto
(tf, tf·m e cm no perfil TQS).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem, QPushButton, QRadioButton, QSlider, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.vigas import diagramas as dg
from estructo_ui.tema import CORES, tema_atual
from estructo_ui.tema.qt import pintar
from estructo.vigas.diagramas_dxf import unidade
from estructo.vigas.diagramas_dxf import na_unidade as na_tela
from estructo.vigas.diagramas_dxf import _fmt

PALETA_CLARO = ("#1F3FBF", "#C0392B", "#1E7F78", "#8E44AD", "#D98E04", "#2C3E50", "#16A085", "#7F8C8D")
PALETA_ESCURO = ("#6E9BFF", "#FF7A6B", "#2CC0AE", "#C99BF2", "#F5B041", "#C9D2DC", "#4FD8B0", "#A9B4BF")
# tons do desenho por tema (pedido de 18/11/2026: conferir o modo escuro); o resto vem dos tokens de CORES
TONS = {"claro": {"grade": "#E6E9EE", "auxiliar": "#A7ADB6", "esmaecido": "#C4C9D0", "face": "#B9BEC6",
                  "reacao": "#1E8E3E", "envoltoria": "#4A78F0", "caixa": (255, 255, 255, 240), "w": "#1E7F78"},
        "escuro": {"grade": "#253041", "auxiliar": "#5E6B7C", "esmaecido": "#4A5666", "face": "#5E6B7C",
                   "reacao": "#4CD07D", "envoltoria": "#6E9BFF", "caixa": (34, 45, 58, 240), "w": "#2CC0AE"}}


def _tom(nome: str):
    t = TONS.get(tema_atual(), TONS["claro"])[nome]
    return QColor(*t) if isinstance(t, tuple) else QColor(t)


def _paleta() -> tuple[str, ...]:
    return PALETA_ESCURO if tema_atual() == "escuro" else PALETA_CLARO
SINAL_PARA_BAIXO = {"M": True, "V": False, "N": False, "T": False, "w": True}   # M positivo traciona embaixo; w para baixo
MARGEM_ESQ, MARGEM_DIR, ALTURA_VIGA = 124, 70, 108
DIVISOES, DIVISOES_AUX = 12, 24              # por trecho: valores intermediários e linhas auxiliares (18/11/2026)
PX_POR_M, ALTURA_DIAGRAMA = 170.0, 150.0     # desenho sem enquadramento: escala do vão e altura de cada diagrama
ROTULO = {"M": "Mk", "V": "Vk", "N": "Nk", "T": "Tk", "w": "w"}
# viga protendida (W.8, 23/11/2026): elevação do cabo médio logo abaixo da viga; momento da protensão e tensões nas
# fibras depois dos diagramas da grelha
# viga protendida (pedidos de 23/11/2026, 14h55 Cuiabá): a elevação do cabo SEMPRE visível em cima; embaixo, UM diagrama
# de cada vez, com exagero vertical; as tensões divididas em quase permanente, frequente, ato da protensão e hiperestático
PROT_ANTES, PROT_DEPOIS = ("Cabo",), ("Mp", "σqp", "σfreq", "σato", "σhip")
NOME_PROT = {"Cabo": "Elevação do cabo médio", "Mp": "Momento da protensão (P∞)",
             "σqp": "Tensões: quase permanente", "σfreq": "Tensões: frequente", "σato": "Tensões: ato da protensão",
             "σhip": "Tensões: hiperestático"}
COMBO_DO_SIGMA = {"σqp": "qp", "σfreq": "freq", "σato": "ato"}
EXAGERO_PADRAO = 3.0                         # protendida: altura do diagrama escolhido / altura da elevação do cabo
CORES_COMBO = {"ato": "#8E44AD", "qp": "#1E7F78", "freq": "#D98E04", "rara": "#C0392B"}


def _tracejada(tipo: str) -> bool:
    return tipo != "ELU"


class PainelDiagramas(QWidget):
    """A viga com os apoios e, embaixo, os diagramas ligados, todos na mesma escala horizontal."""

    def __init__(self, dados: dg.DiagramasViga, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("painelDiagramasViga")
        self.d = dados
        self.visiveis = ["Cabo", "M"] if dados.protensao is not None else list(self.ordem())
        self.exagero = EXAGERO_PADRAO if dados.protensao is not None else 1.0
        self.s_secao: float | None = None              # x da verificação da seção (clique), viga protendida
        self.ao_editar_cabo = None                     # (s, y em cm) → None: a janela recalcula a protensão
        self.ao_escolher_secao = None                  # s → None
        self._cabo_puxado: tuple[float, float] | None = None
        self._clique: QPointF | None = None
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
        self._limites: dict[str, float] | None = None # as escalas da pintura em curso (`_limite`)
        self.setMouseTracking(True)
        self.setMinimumHeight(520)

    def ordem(self) -> tuple[str, ...]:
        if self.d.protensao is None:
            return dg.ORDEM
        return PROT_ANTES + dg.ORDEM + PROT_DEPOIS

    # --- geometria ----------------------------------------------------------------------------------------------
    def cor(self, combinacao: str) -> QColor:
        nomes = [n for n, _ in self.d.combinacoes]
        return QColor(_paleta()[nomes.index(combinacao) % len(_paleta())] if combinacao in nomes else "#333333")

    def _x(self, s: float) -> float:
        largura = max(self._lw() - MARGEM_ESQ - MARGEM_DIR, 10)
        return MARGEM_ESQ + largura * s / max(self.d.comprimento, 1e-9)

    def _s(self, x: float) -> float:
        largura = max(self._lw() - MARGEM_ESQ - MARGEM_DIR, 10)
        return min(max((x - MARGEM_ESQ) / largura * self.d.comprimento, 0.0), self.d.comprimento)

    def paineis(self) -> list[tuple[str, QRectF]]:
        """(grandeza, retângulo do diagrama) dos diagramas ligados, de cima para baixo, abaixo da viga."""
        ks = [k for k in self.ordem() if k in self.visiveis]
        if not ks:
            return []
        pesos = [self._peso(k) for k in ks]
        u = (self._lh() - ALTURA_VIGA - 10) / sum(pesos)
        out, y = [], ALTURA_VIGA
        for k, w in zip(ks, pesos):
            out.append((k, QRectF(0, y, self._lw(), u * w)))
            y += u * w
        return out

    def _peso(self, chave: str) -> float:
        """Altura relativa do painel: na protendida, o diagrama escolhido tem o exagero vertical sobre a elevação."""
        return 1.0 if (self.d.protensao is None or chave == "Cabo") else max(float(self.exagero), 0.25)

    def curvas(self, chave: str) -> list[dg.Curva]:
        g = self.d.grandezas[chave]
        nomes = [self.comb_w] if chave == "w" else self.selecionadas
        return [c for c in g.curvas if c.combinacao in nomes]

    def limite(self, chave: str) -> float:
        """Meia altura da escala, na unidade de apresentação: a fixa ou o maior |valor| das curvas (automática)."""
        fixa = self.escala_fixa.get(chave)
        if fixa:
            return abs(fixa)
        curvas = self.d.grandezas[chave].curvas if self.envoltoria and chave != "w" else self.curvas(chave)
        series = [c.valores for c in curvas if c.valores] + ([m] if chave == "M" and (m := self.momento_do_cabo()[1]) else [])
        m = abs(na_tela(chave, max((max(max(v), -min(v)) for v in series), default=0.0)))
        return m if m > 1e-9 else 1.0

    def _limite(self, chave: str) -> float:
        """`limite`, calculado uma vez por pintura: `_y` o pede a cada ponto das curvas."""
        if self._limites is None:
            return self.limite(chave)
        if chave not in self._limites:
            self._limites[chave] = self.limite(chave)
        return self._limites[chave]

    def _envoltoria(self, chave: str) -> tuple:
        return self.d.grandezas[chave].envoltoria()

    def momento_do_cabo(self) -> tuple[tuple, tuple]:
        """Protendida: (s, −Mp) em kN·m, o momento da protensão (P∞) invertido para o mesmo sentido do momento
        solicitante (pedido de 23/11/2026): sobreposto ao Mk, mostra quanto da solicitação o cabo equilibra."""
        d = self.d.protensao
        if d is None:
            return (), ()
        return d.s, tuple(-v for v in d.mp)

    def _y(self, chave: str, r: QRectF, valor_tela: float) -> float:
        """y do valor (na unidade de apresentação) no retângulo do diagrama."""
        topo, base = r.top() + 30, r.bottom() - 26
        if chave == "w":
            meio, meia = topo + 4, base - topo - 8
        else:
            meia = (base - topo) / 2 - 4
            meio = (topo + base) / 2
        sinal = 1.0 if SINAL_PARA_BAIXO[chave] else -1.0
        return meio + sinal * valor_tela / self._limite(chave) * meia

    def _pontos(self, chave: str, r: QRectF, s, valores) -> list[QPointF]:
        """Os pontos de uma curva (valores internos): `_x` e `_y` são lineares, e a reta de cada um sai de dois pontos."""
        x0, y0 = self._x(0.0), self._y(chave, r, 0.0)
        mx, my = self._x(1.0) - x0, self._y(chave, r, na_tela(chave, 1.0)) - y0
        return [QPointF(x0 + mx * a, y0 + my * b) for a, b in zip(s, valores)]

    # --- desenho ------------------------------------------------------------------------------------------------
    # --- vista: tamanho lógico, zoom e deslocamento ------------------------------------------------------------
    def _lw(self) -> float:
        return self.base[0] if self.base else float(QWidget.width(self))

    def _lh(self) -> float:
        return self.base[1] if self.base else float(QWidget.height(self))

    def tamanho_natural(self) -> tuple[float, float]:
        """Desenho sem enquadramento (como o TQS): x em escala própria do vão (PX_POR_M) e altura fixa por diagrama,
        sem esticar para a largura da janela."""
        n = max(sum(self._peso(k) for k in self.ordem() if k in self.visiveis), 1.0)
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
        self._limites = {}
        try:
            self._pintar()
        finally:
            self._limites = None

    def _pintar(self) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        p.translate(self.desloc)
        p.scale(self.zoom, self.zoom)
        self._viga(p)
        if self.linhas_auxiliares:
            self._auxiliares(p)
        for chave, r in self.paineis():
            if chave in PROT_ANTES + PROT_DEPOIS:
                self._protensao(p, chave, r)
            else:
                self._diagrama(p, chave, r)
        self._ponteiro(p)
        p.end()

    def _viga(self, p: QPainter) -> None:
        """Esquema da viga no modelo do escritório (18/11/2026): linha da viga entre as faces dos apoios, nome à esquerda,
        seção b/h (cm) e vão (m, eixo a eixo dos apoios) sobre cada trecho, triângulo e nome de cada apoio e as linhas das
        faces; tudo no mesmo x dos diagramas."""
        y = 60.0                                                 # cota da linha da viga
        cinza = _tom("face")
        apoios = sorted(self.d.apoios, key=lambda a: a.centro)
        p.setFont(QFont(self.font().family(), 11))
        p.setPen(QPen(QColor(CORES.texto), 1))
        x_ini = self._x(apoios[0].centro if apoios else 0.0)
        p.drawText(QPointF(x_ini + 4, 18), self.d.nome)
        secao = f"{_fmt(self.d.b * 100, 0)}/{_fmt(self.d.h * 100, 0)}"
        # trechos entre apoios consecutivos (sem apoios: a viga toda)
        for s0, s1, vao in dg.trechos_do_esquema(self.d):           # vãos e balanços (balanço explícito, 18/11/2026)
            xa, xb = self._x(s0), self._x(s1)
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
        p.setPen(QPen(_tom("esmaecido"), 1.2))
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
        caneta = QPen(_tom("auxiliar"), 0.6, Qt.PenStyle.DashLine)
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
        verde = _tom("reacao")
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
        lim = self._limite(chave)
        # quadriculado cinza claro (pedido de 18/11/2026): verticais nas divisões de x, horizontais a cada quarto da escala
        p.setPen(QPen(_tom("grade"), 1))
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
            s, vmax, vmin = self._envoltoria(chave)
            if s:
                pol = QPolygonF(self._pontos(chave, r, s, vmax) + self._pontos(chave, r, s, vmin)[::-1])
                cor = _tom("envoltoria")
                cor.setAlphaF(self.opacidade)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(cor)
                p.drawPolygon(pol)
        # curvas
        for c in curvas:
            cor = _tom("w") if chave == "w" else self.cor(c.combinacao)
            caminho = QPainterPath()
            pts = self._pontos(chave, r, c.s, c.valores)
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
        # protendida: o momento do cabo (−Mp, P∞) sobreposto, mesma escala e mesmo sentido do solicitante
        s_c, m_c = self.momento_do_cabo() if chave == "M" else ((), ())
        if s_c:
            p.setPen(QPen(QColor(CORES_COMBO["rara"]), 2.2, Qt.PenStyle.DashDotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF([QPointF(self._x(a), self._y(chave, r, na_tela(chave, b))) for a, b in zip(s_c, m_c)]))
            k = max(range(len(m_c)), key=lambda i: abs(m_c[i]))
            p.setFont(QFont(self.font().family(), 9, QFont.Weight.Bold))
            p.setPen(QPen(QColor(CORES_COMBO["rara"]), 1))
            q = QPointF(self._x(s_c[k]), self._y(chave, r, na_tela(chave, m_c[k])))
            p.drawText(QRectF(q.x() + 8, q.y() - 18, 160, 14), Qt.AlignmentFlag.AlignLeft,
                       f"cabo {_fmt(na_tela(chave, m_c[k]))}")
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
            cor = _tom("w") if chave == "w" else self.cor(c.combinacao)
            yy = r.top() + 30 + 14 * i
            p.setPen(QPen(cor, 2, Qt.PenStyle.DashLine if _tracejada(c.tipo) else Qt.PenStyle.SolidLine))
            p.drawLine(QPointF(xl, yy), QPointF(xl + 14, yy))
            p.setPen(QPen(QColor(CORES.texto), 1))
            p.drawText(QPointF(xl + 17, yy + 4), c.combinacao.split(" (")[0])
        if s_c:
            yy = r.top() + 30 + 14 * len(curvas[:6])
            p.setPen(QPen(QColor(CORES_COMBO["rara"]), 2, Qt.PenStyle.DashDotLine))
            p.drawLine(QPointF(xl, yy), QPointF(xl + 14, yy))
            p.setPen(QPen(QColor(CORES.texto), 1))
            p.drawText(QPointF(xl + 17, yy + 4), "cabo (−Mp)")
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
            cor = QColor(_tom("w") if chave == "w" else self.cor(c.combinacao))
            cor.setAlphaF(0.75)
            for s in self.d.pontos_divisao(DIVISOES):
                v = na_tela(chave, c.valor(s))
                q = QPointF(self._x(s), self._y(chave, r, v))
                p.setPen(QPen(cor, 1))
                p.drawLine(QPointF(q.x(), y0), q)                     # ordenada, como no TQS
                if round(s, 6) not in nos_extremos:
                    self._texto_no_ponto(p, r, q, _fmt(v))

    # --- viga protendida (W.8) --------------------------------------------------------------------------------------
    def _y_cabo(self, r: QRectF, y_cm: float) -> float:
        """Elevação do cabo: a altura da viga ocupa o painel (escala vertical própria, exagerada como no VigaCalc)."""
        topo, base = r.top() + 28, r.bottom() - 18
        return base - (base - topo) * y_cm / max(self.d.protensao.h, 1e-9)

    def _y_cabo_inv(self, r: QRectF, y_tela: float) -> float:
        topo, base = r.top() + 28, r.bottom() - 18
        return (base - y_tela) / max(base - topo, 1e-9) * self.d.protensao.h

    def _protensao(self, p: QPainter, chave: str, r: QRectF) -> None:
        d = self.d.protensao
        p.setPen(QPen(QColor(CORES.texto), 1))
        p.setFont(QFont(self.font().family(), 12))
        rot, u = {"Cabo": ("y", "cm"), "Mp": ("Mp", un.unidade_de_apresentacao("momento"))}.get(chave, ("σ", "MPa"))
        p.drawText(QRectF(6, r.center().y() - 20, 50, 20), Qt.AlignmentFlag.AlignLeft, rot)
        p.drawText(QRectF(6, r.center().y(), 70, 20), Qt.AlignmentFlag.AlignLeft, f"({u})")
        p.setFont(QFont(self.font().family(), 9))
        p.drawText(QPointF(self._x(0.0), r.top() + 18), NOME_PROT[chave] + (
            f" — {d.n} cordoalhas" + ("" if d.ok_servico else ", serviço NÃO atende") if chave == "Cabo" else ""))
        x0, x1 = self._x(0.0), self._x(self.d.comprimento)
        if chave == "Cabo":
            self._cabo(p, r)
        elif chave == "Mp":
            vals = [un.de_interna(v, "momento", u) for v in d.mp]
            lim = max((abs(v) for v in vals), default=1.0) or 1.0
            meio, meia = r.center().y() + 4, (r.height() - 56) / 2

            def y(v):
                return meio + v / lim * meia            # positivo para baixo, como M
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.drawLine(QPointF(x0, meio), QPointF(x1, meio))
            cor = QColor(CORES.petroleo)
            p.setPen(QPen(cor, 2))
            p.drawPolyline(QPolygonF([QPointF(self._x(s), y(v)) for s, v in zip(d.s, vals)]))
            k = min(range(len(vals)), key=lambda i: vals[i]) if vals else None
            if k is not None:
                p.setFont(QFont(self.font().family(), 9, QFont.Weight.Bold))
                self._texto_no_ponto(p, r, QPointF(self._x(d.s[k]), y(vals[k])), _fmt(vals[k]))
        else:
            self._tensoes(p, chave, r)
        if self.s_secao is not None:                 # a seção verificada
            xs = self._x(self.s_secao)
            p.setPen(QPen(QColor(CORES.ambar), 1.5))
            p.drawLine(QPointF(xs, r.top() + 22), QPointF(xs, r.bottom() - 6))

    def series_sigma(self, chave: str) -> tuple[list, dict | None, str]:
        """(séries (valores, inf?, rótulo), limites (tração inf, tração sup, compressão, critério) ou None, cor) do
        diagrama de tensões `chave`: uma combinação (máx e mín das fibras) ou o hiperestático."""
        d = self.d.protensao
        if chave == "σhip":
            si, ss = d.hip
            return [(si, True, "inf"), (ss, False, "sup")], None, CORES.petroleo
        c = COMBO_DO_SIGMA[chave]
        if c not in d.tensoes:
            return [], None, "#333333"
        si, ss, ci, cs = d.tensoes[c]
        return ([(si, True, "inf máx"), (ci, True, "inf mín"), (ss, False, "sup máx"), (cs, False, "sup mín")],
                d.limites.get(c), CORES_COMBO.get(c, "#333333"))

    def _tensoes(self, p: QPainter, chave: str, r: QRectF) -> None:
        """Uma combinação (ou o hiperestático) por diagrama: fibra inferior contínua, superior tracejada, limites do
        nível de protensão pontilhados (tração para cima)."""
        x0, x1 = self._x(0.0), self._x(self.d.comprimento)
        series, lim_c, cor_hex = self.series_sigma(chave)
        # escala pelas tensões e pelos limites de tração; o de compressão (bem maior) só se couber, para o diagrama
        # não ficar achatado
        todos = [abs(v) for a, _i, _r in series for v in a]
        if lim_c is not None:
            todos += [abs(v) for v in lim_c[:2] if v is not None]
        lim = 1.10 * (max(todos, default=0.0) or 1.0)
        topo, base = r.top() + 30, r.bottom() - 26
        meio, meia = (topo + base) / 2, (base - topo) / 2

        def y(v):
            return meio - v / lim * meia            # tração para cima
        p.setPen(QPen(QColor(CORES.texto_secundario), 1))
        p.drawLine(QPointF(x0, meio), QPointF(x1, meio))
        cor = QColor(cor_hex)
        for a, inf, _rot in series:
            if not a:
                continue
            p.setPen(QPen(cor, 1.6, Qt.PenStyle.SolidLine if inf else Qt.PenStyle.DashLine))
            p.drawPolyline(QPolygonF([QPointF(self._x(s), y(v)) for s, v in zip(self.d.protensao.s, a)]))
        p.setFont(QFont(self.font().family(), 8))
        if lim_c is not None:
            lt_i, lt_s, lc, crit = lim_c
            rotulos: dict[float, list[str]] = {}
            for v, nome in ((lt_i, "tração inf"), (lt_s, "tração sup"), (lc, "compressão")):
                if v is not None and abs(v) <= lim:
                    rotulos.setdefault(round(v, 3), []).append(nome)
            for v, nomes in rotulos.items():
                p.setPen(QPen(QColor(CORES.vermelho), 0.9, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(x0, y(v)), QPointF(x1, y(v)))
                p.setPen(QPen(QColor(CORES.vermelho), 1))
                p.drawText(QPointF(x0 + 4, y(v) - 4), f"limite de {'tração (inf e sup)' if len(nomes) == 2 else nomes[0]}: {_fmt(v)} MPa")
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.drawText(QPointF(x0, r.bottom() - 8), f"limites: {crit}")
        elif chave == "σhip" and not any(abs(v) > 1e-9 for a, _i, _r in series for v in a):
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.drawText(QPointF(x0, r.bottom() - 8), "viga isostática: o hiperestático de protensão é nulo")
        p.setPen(QPen(QColor(CORES.texto), 1))
        p.drawText(QPointF(r.right() - MARGEM_DIR + 6, r.top() + 30), "— inf")
        p.drawText(QPointF(r.right() - MARGEM_DIR + 6, r.top() + 44), "-- sup")
        for frac in (-1.0, 0.0, 1.0):
            p.drawText(QRectF(60, y(frac * lim) - 8, MARGEM_ESQ - 66, 16),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, _fmt(frac * lim))

    def _cabo(self, p: QPainter, r: QRectF) -> None:
        d = self.d.protensao
        x0, x1 = self._x(0.0), self._x(self.d.comprimento)
        p.setPen(QPen(QColor(CORES.texto_secundario), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(QPointF(x0, self._y_cabo(r, d.h)), QPointF(x1, self._y_cabo(r, 0.0))))
        p.setPen(QPen(_tom("auxiliar"), 0.8, Qt.PenStyle.DashDotLine))           # centro de gravidade
        p.drawLine(QPointF(x0, self._y_cabo(r, d.yb)), QPointF(x1, self._y_cabo(r, d.yb)))
        p.setPen(QPen(_tom("esmaecido"), 0.8, Qt.PenStyle.DotLine))              # faixa permitida do cabo
        for v in d.limites_cabo:
            p.drawLine(QPointF(x0, self._y_cabo(r, v)), QPointF(x1, self._y_cabo(r, v)))
        pts = list(zip(d.s, d.y))
        if self._cabo_puxado is not None:            # prévia: o ponto puxado, concordando com os vizinhos
            sp_, yp = self._cabo_puxado
            p.setPen(QPen(QColor(CORES.ambar), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._x(sp_), self._y_cabo(r, d.y_em(sp_))), QPointF(self._x(sp_), self._y_cabo(r, yp)))
            p.drawEllipse(QPointF(self._x(sp_), self._y_cabo(r, yp)), 4, 4)
        p.setPen(QPen(QColor(CORES_COMBO["rara"]), 2.2))
        p.drawPolyline(QPolygonF([QPointF(self._x(s), self._y_cabo(r, y)) for s, y in pts]))
        p.setBrush(QColor(CORES.ambar))
        p.setPen(Qt.PenStyle.NoPen)
        for e in d.edicoes:                           # pontos e trechos editados
            for xm in (e[1:2] if e[0] == "ponto" else e[1:3] if e[0] == "trecho" else ()):
                s = float(xm) + d.s_origem
                p.drawRect(QRectF(self._x(s) - 3.5, self._y_cabo(r, d.y_em(s)) - 3.5, 7, 7))
        if self.intermediarios:                       # ordenadas a cada 1/12 do vão, como no detalhe
            p.setFont(QFont(self.font().family(), 7))
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            for s in self.d.pontos_divisao(DIVISOES):
                q = QPointF(self._x(s), self._y_cabo(r, d.y_em(s)))
                p.drawText(QRectF(q.x() - 20, q.y() + 3, 40, 12), Qt.AlignmentFlag.AlignCenter, _fmt(d.y_em(s), 1))

    def _linhas_protensao(self, chave: str, s: float) -> list[str]:
        import numpy as np
        d = self.d.protensao
        if chave == "Cabo":
            return [f"cabo médio: {_fmt(d.y_em(s), 1)} cm do fundo", "arraste o cabo para editar; clique: seção"]
        if chave == "Mp":
            u = un.unidade_de_apresentacao("momento")
            return [f"Mp = {_fmt(un.de_interna(float(np.interp(s, d.s, d.mp)), 'momento', u))} {u}"]
        series, _lim, _cor = self.series_sigma(chave)
        return [f"σ {rot} = {_fmt(float(np.interp(s, d.s, a)))} MPa" for a, _i, rot in series if a]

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
        if alvo is not None and alvo[0] not in PROT_ANTES + PROT_DEPOIS:
            k, r = alvo
            for c in self.curvas(k):
                p.setBrush(_tom("w") if k == "w" else self.cor(c.combinacao))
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
        p.setBrush(_tom("caixa"))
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
        if alvo in PROT_ANTES + PROT_DEPOIS:
            return linhas + self._linhas_protensao(alvo, s)
        if alvo is not None:
            linhas += [f"{c.combinacao.split(' (')[0]}: {ROTULO[alvo]} = {_fmt(na_tela(alvo, c.valor(s)))} {unidade(alvo)}"
                       for c in self.curvas(alvo)]
            s_c, m_c = self.momento_do_cabo() if alvo == "M" else ((), ())
            if s_c:
                import numpy as np
                linhas.append(f"cabo (−Mp, P∞) = {_fmt(na_tela('M', float(np.interp(s, s_c, m_c))))} {unidade('M')}")
        return linhas

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self._cabo_puxado is not None:          # puxando o cabo médio (viga protendida)
            self.mouse = self.para_logico(evento.position())
            r = dict(self.paineis()).get("Cabo")
            if r is not None:
                self._cabo_puxado = (self._cabo_puxado[0], self._y_cabo_inv(r, self.mouse.y()))
            self.update()
            return
        if self._arrasto is not None:
            self.desloc += evento.position() - self._arrasto
            self._arrasto = evento.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.mouse = self.para_logico(evento.position())
        self.update()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        self._clique = evento.position()
        if evento.button() == Qt.MouseButton.LeftButton and self.d.protensao is not None:
            q = self.para_logico(evento.position())
            r = dict(self.paineis()).get("Cabo")
            if r is not None and r.contains(q) and self.ao_editar_cabo is not None:
                s = self._s(q.x())
                if abs(self._y_cabo(r, self.d.protensao.y_em(s)) - q.y()) <= 10:   # pegou o cabo: puxa na vertical
                    self._cabo_puxado = (s, self.d.protensao.y_em(s))
                    self.setCursor(Qt.CursorShape.SizeVerCursor)
                    return
        if not self.enquadrar_sempre and evento.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._arrasto = evento.position()

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        puxado, self._cabo_puxado = self._cabo_puxado, None
        clique = self._clique is not None and (evento.position() - self._clique).manhattanLength() <= 3
        self._arrasto = None
        self.unsetCursor()
        if puxado is not None:
            if not clique and self.ao_editar_cabo is not None:
                self.ao_editar_cabo(*self.soltar_cabo(*puxado))
            return
        if clique and self.d.protensao is not None:      # clique sem arrastar: a seção em x
            self.escolher_secao(self._s(self.para_logico(evento.position()).x()))

    def soltar_cabo(self, s: float, y: float) -> tuple[float, float]:
        """Ponto puxado: preso à faixa permitida do cabo (a_inf a h − a_sup) e arredondado a 0,5 cm."""
        lo, hi = self.d.protensao.limites_cabo
        return round(s, 2), round(min(max(y, lo), hi) * 2) / 2

    def escolher_secao(self, s: float) -> None:
        self.s_secao = s
        if self.ao_escolher_secao is not None:
            self.ao_escolher_secao(s)
        self.update()

    def mouseDoubleClickEvent(self, _evento) -> None:  # noqa: N802
        self.enquadrar()

    def wheelEvent(self, evento) -> None:  # noqa: N802
        passos = evento.angleDelta().y() / 120.0
        if passos and not self.enquadrar_sempre:
            self.ampliar(1.15 ** passos, evento.position())

    def leaveEvent(self, _evento) -> None:  # noqa: N802
        self.mouse = None
        self.update()


class JanelaDiagramasViga(QDialog):
    def __init__(self, dados: dg.DiagramasViga, nome_pavimento: str = "", parent=None, protensao=None) -> None:
        """`protensao` (viga protendida, W.8): {"prot": ProtensaoDaViga, "edicoes": [...], "recalcular": edicoes →
        ProtensaoDaViga, "gravar": edicoes → bool}; sem ele, a tela aprovada em 18/11 como era."""
        super().__init__(parent)
        self.prot = dict(protensao) if protensao else None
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
        aviso = QLabel("Esforços e deslocamentos da grelha do pavimento (solver do Estructo), ainda não validados "
                       "(K.7, CT-D4). Sem 2ª ordem e sem estabilidade global.")
        pintar(aviso, lambda: f"color:{CORES.ambar}")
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
        if self.prot is None:
            col.addWidget(self.governante)
        else:                  # viga protendida: a verificação da seção no x clicado ao lado do caso governante
            baixo = QHBoxLayout()
            baixo.addWidget(self.governante, 3)
            self.secao = QTableWidget(0, 2)
            self.secao.setObjectName("secaoProtendida")
            self.secao.setHorizontalHeaderLabels(("Seção em x", "Valor"))
            self.secao.verticalHeader().setVisible(False)
            self.secao.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            self.secao.setMaximumHeight(150)
            baixo.addWidget(self.secao, 4)
            col.addLayout(baixo)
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
        protendida = dados.protensao is not None
        if protendida:                     # um de cada vez, com a elevação do cabo sempre em cima (23/11/2026)
            fixo = QLabel("Elevação do cabo: sempre visível em cima")
            pintar(fixo, lambda: f"color:{CORES.texto_secundario}")
            c2.addWidget(fixo)
            self.grupo_diagramas = QButtonGroup(self)
            self.grupo_diagramas.setExclusive(True)
        for k in self.painel.ordem():
            if protendida and k in PROT_ANTES:
                continue
            nome = NOME_PROT[k] if k in NOME_PROT else dg.GRANDEZAS[k][0]
            rotulo = nome if k in NOME_PROT else f"{nome} ({k})"
            self.marcas[k] = QRadioButton(rotulo) if protendida else QCheckBox(rotulo)
            if protendida:
                self.grupo_diagramas.addButton(self.marcas[k])
            self.marcas[k].setChecked(k in self.painel.visiveis)
            self.marcas[k].toggled.connect(self._diagramas)
            c2.addWidget(self.marcas[k])
        if protendida:
            linha = QGridLayout()
            linha.addWidget(QLabel("Exagero vertical:"), 0, 0)
            self.exagero = QDoubleSpinBox()
            self.exagero.setObjectName("exageroVertical")
            self.exagero.setRange(0.5, 10.0)
            self.exagero.setSingleStep(0.5)
            self.exagero.setDecimals(1)
            self.exagero.setSuffix(" ×")
            self.exagero.setValue(self.painel.exagero)
            self.exagero.setToolTip("Altura do diagrama escolhido em relação à elevação do cabo.")
            self.exagero.valueChanged.connect(self._exagero)
            linha.addWidget(self.exagero, 0, 1)
            c2.addLayout(linha)
        lado.addWidget(g2)
        if self.prot is not None:
            g6 = QGroupBox("Protensão")
            c6 = QVBoxLayout(g6)
            self.estado_prot = QLabel()
            self.estado_prot.setObjectName("estadoProtensao")
            self.estado_prot.setWordWrap(True)
            c6.addWidget(self.estado_prot)
            ajuda = QLabel("Arraste o cabo médio na elevação para editar; clique em qualquer diagrama para verificar a "
                           "seção naquele x.")
            ajuda.setWordWrap(True)
            pintar(ajuda, lambda: f"color:{CORES.texto_secundario}")
            c6.addWidget(ajuda)
            self.bt_desfazer_cabo = QPushButton("Desfazer última edição")
            self.bt_desfazer_cabo.clicked.connect(self.desfazer_cabo)
            self.bt_restaurar_cabo = QPushButton("Restaurar cabo calculado")
            self.bt_restaurar_cabo.clicked.connect(lambda: self.editar_cabo_lista([]))
            self.bt_gravar_cabo = QPushButton("Gravar cabo na viga")
            self.bt_gravar_cabo.setObjectName("gravarCabo")
            self.bt_gravar_cabo.clicked.connect(self.gravar_cabo)
            for b in (self.bt_desfazer_cabo, self.bt_restaurar_cabo, self.bt_gravar_cabo):
                c6.addWidget(b)
            lado.addWidget(g6)
            self.painel.ao_editar_cabo = self.editar_cabo
            self.painel.ao_escolher_secao = self.mostrar_secao
            self.edicoes_gravadas = [list(e) for e in self.prot.get("edicoes", [])]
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
        self._escala_escolhida()
        self._combinacoes()
        if self.prot is not None:
            self._estado_protensao()
            meio = self.prot["prot"].s_origem + float(self.prot["prot"].dimensionamento.x[-1]) / 2
            self.painel.escolher_secao(meio)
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
        fixos = list(PROT_ANTES) if self.d.protensao is not None else []
        self.painel.visiveis = fixos + [k for k in self.painel.ordem() if k in self.marcas and self.marcas[k].isChecked()]
        self.painel.enquadrar()

    def mostrar_diagrama(self, chave: str) -> None:
        """Protendida: o diagrama `chave` embaixo da elevação do cabo (um de cada vez)."""
        self.marcas[chave].setChecked(True)

    def _exagero(self, valor: float) -> None:
        self.painel.exagero = float(valor)
        self.painel.enquadrar()

    # --- viga protendida (W.8, 23/11/2026) --------------------------------------------------------------------------
    def editar_cabo(self, s: float, y: float) -> bool:
        """O cabo puxado em `s` até `y` (cm): uma edição «ponto» a mais, a protensão se recalcula e os diagramas se
        refazem (sem gravar: «Gravar cabo na viga»)."""
        x = round(s - self.prot["prot"].s_origem, 3)
        return self.editar_cabo_lista([*self.d.protensao.edicoes, ["ponto", x, float(y)]])

    def editar_cabo_lista(self, edicoes) -> bool:
        from estructo.protensao import diagramas as pdg
        try:
            novo = self.prot["recalcular"](edicoes)
        except Exception as erro:                             # noqa: BLE001 (cálculo recusado: o cabo fica)
            self.estado_prot.setText(f"<span style='color:{CORES.vermelho}'>Edição recusada: {erro}</span>")
            return False
        self.prot["prot"] = novo
        self.d.protensao = pdg.montar(novo, edicoes)
        self._estado_protensao()
        if self.painel.s_secao is not None:
            self.mostrar_secao(self.painel.s_secao)
        self.painel.update()
        return True

    def desfazer_cabo(self) -> bool:
        return bool(self.d.protensao.edicoes) and self.editar_cabo_lista(self.d.protensao.edicoes[:-1])

    def cabo_por_gravar(self) -> bool:
        """Cabo puxado e ainda não gravado na viga: fechar a janela perderia a edição."""
        return self.prot is not None and self.d.protensao.edicoes != self.edicoes_gravadas

    def gravar_cabo(self) -> bool:
        ok = bool(self.prot["gravar"](self.d.protensao.edicoes))
        if ok:
            self.edicoes_gravadas = [list(e) for e in self.d.protensao.edicoes]
            self._estado_protensao()
        return ok

    def _estado_protensao(self) -> None:
        d = self.d.protensao
        r = self.prot["prot"].dimensionamento
        sit = ("atende" if d.ok_servico else "<b>não atende</b>")
        ato = ("atende" if d.ok_ato else "<b>não atende</b> (passiva no ato)")
        pend = "" if d.edicoes == self.edicoes_gravadas else "<br><i>Cabo editado, ainda não gravado na viga.</i>"
        self.estado_prot.setText(f"{d.n} cordoalhas, fck {_fmt(self.prot['prot'].fck, 0)} MPa, nível "
                                 f"{r.par.nivel}<br>Serviço: {sit}; ato: {ato}<br>Edições do cabo: {len(d.edicoes)}"
                                 + pend)

    def mostrar_secao(self, s: float) -> None:
        from estructo.protensao import diagramas as pdg
        linhas = pdg.secao_em(self.prot["prot"], s)
        self.secao.setRowCount(0)
        self.secao.setHorizontalHeaderLabels((f"Seção em x = {_fmt(s)} m", "Valor"))
        for g, v, ok in linhas:
            i = self.secao.rowCount()
            self.secao.insertRow(i)
            a, b = QTableWidgetItem(g), QTableWidgetItem(v)
            if ok is False:
                b.setForeground(QColor(CORES.vermelho))
            self.secao.setItem(i, 0, a)
            self.secao.setItem(i, 1, b)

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
