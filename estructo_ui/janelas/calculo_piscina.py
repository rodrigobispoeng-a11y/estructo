"""PS.4: calcular a piscina lançada no modelo (Geotecnia › Piscinas › Calcular piscina).

Pedido do Eng. Rodrigo (28/11/2026): «Mostre as tensões na base apoiadas no solo (grelha sobre laje elástica)». A
janela calcula ao abrir (`estructo.piscinas.processamento.calcular`, com os critérios da Central) e mostra:

- a faixa de veredito (tensão no solo × σadm, tração no solo, flutuação, flexão, fissuras, cortante);
- o mapa das tensões no solo em planta, por combinação característica (σ = kv·w no centro de cada casca da base),
  com a escala de cores, o máximo e o mínimo, e as paredes por cima;
- a tabela das armaduras por superfície, direção e face (As ELU, mínimos, retração, barra, wk e o limite).

A tela não calcula nem converte além da borda: o domínio dá kPa, cm²/m e mm.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo.piscinas import analise as an
from estructo.piscinas import processamento as pp

# mapa das tensões no solo igual ao «Pressões» da sapata (SapataCalc, `sapcalc/presentation.py`, pedido do Eng. Rodrigo
# em 28/11/2026): papel branco, escala contínua azul → ciano → verde → amarelo → vermelho de 0+ ao máximo da
# combinação, cinza onde não há compressão, base com contorno discreto e paredes no verde dos pilares
PARADAS_SOLO = ((35, 86, 181), (22, 165, 211), (66, 188, 117), (242, 212, 66), (200, 67, 54))
PAPEL, TEXTO, FRACO = "#FFFFFF", "#242E2D", "#65706C"
CONTORNO, PILAR, VERDE, EIXO = "#81958A", "#D6E0D5", "#28604D", "#A7B2AA"
SEM_CONTATO = "#D5D7D9"
# escala divergente dos esforços (azul = negativo, branco = zero, vermelho = positivo), simétrica em torno de 0
DIVERGENTE = ("#2166AC", "#67A9CF", "#D1E5F0", "#F7F7F7", "#FDDBC7", "#EF8A62", "#B2182B")
NOMES_GRANDEZAS = {
    "ma": "ma (kN·m/m), flexão ao longo de a", "mb": "mb (kN·m/m), flexão ao longo de b",
    "mab": "mab (kN·m/m), torção", "na": "na (kN/m), normal ao longo de a", "nb": "nb (kN/m), normal ao longo de b",
    "nab": "nab (kN/m), cisalhamento no plano", "qa": "qa (kN/m), cortante na seção de a",
    "qb": "qb (kN/m), cortante na seção de b"}
CABECALHO_VEREDITO = ("Verificação", "Valor", "Limite", "Situação")
CABECALHO_ARMADURAS = ("Superfície", "Direção", "Face", "As ELU", "As mín", "As retração", "Barra", "As adotada",
                       "wk (mm)", "wk lim (mm)")
ATENDE, NAO_ATENDE = "Atende", "Não atende"


def _n(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def cor_da_tensao(s: float, smax: float) -> str:
    """Cor da casca como na sapata: cinza sem compressão (σ ≤ 0, tração na mola bilateral), escala de 0+ a σmáx."""
    if s <= 1e-8:
        return SEM_CONTATO
    t = max(0.0, min(1.0, s / max(smax, 1e-8))) * 4
    i = min(3, int(t))
    u = t - i
    a, b = PARADAS_SOLO[i], PARADAS_SOLO[i + 1]
    return "#" + "".join(f"{round(a[k] + (b[k] - a[k]) * u):02X}" for k in range(3))


def cor_do_esforco(v: float, vmax_abs: float) -> str:
    """Cor divergente: o centro da escala é o zero, as pontas são ±|v|máx da superfície na combinação."""
    if vmax_abs <= 1e-12:
        return DIVERGENTE[len(DIVERGENTE) // 2]
    t = 0.5 + 0.5 * v / vmax_abs
    return DIVERGENTE[min(len(DIVERGENTE) - 1, max(0, round(t * (len(DIVERGENTE) - 1))))]


class MapaEsforcos(QGraphicsView):
    """As cascas de uma superfície no seu plano (u ao longo de a, v ao longo de b), coloridas pelo esforço."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mapaEsforcosPiscina")
        self.setScene(QGraphicsScene(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.scale(1, -1)
        self.valores: list[float] = []

    def mostrar(self, mapa: list[tuple[tuple, float]]) -> float:
        cena = self.scene()
        cena.clear()
        self.valores = [v for _p, v in mapa]
        vmax = max((abs(v) for v in self.valores), default=0.0)
        for poligono, v in mapa:
            cor = QColor(cor_do_esforco(v, vmax))
            item = cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in poligono]), QPen(QColor("#9A9A9A"), 0),
                                   QBrush(cor))
            item.setToolTip(_n(v, 2))
        cena.setSceneRect(cena.itemsBoundingRect().adjusted(-0.2, -0.2, 0.2, 0.2))
        self.enquadrar()
        return vmax

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self.enquadrar()

    def showEvent(self, evento) -> None:
        super().showEvent(evento)              # numa aba escondida o tamanho só vale quando ela aparece
        self.enquadrar()

    def enquadrar(self) -> None:
        if self.scene().items():
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)


class LegendaEsforcos(QWidget):
    """Barra divergente com −|v|máx, 0 e +|v|máx."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(46)
        self.vmax, self.unidade = 0.0, ""

    def definir(self, vmax: float, unidade: str) -> None:
        self.vmax, self.unidade = vmax, unidade
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        w = self.width() - 20
        n = len(DIVERGENTE)
        for i, cor in enumerate(DIVERGENTE):
            p.fillRect(QRectF(10 + i * w / n, 4, w / n + 1, 14), QColor(cor))
        p.setPen(self.palette().windowText().color())
        p.drawText(QRectF(10, 20, w / 3, 20), Qt.AlignmentFlag.AlignLeft, f"−{_n(self.vmax, 2)} {self.unidade}")
        p.drawText(QRectF(10 + w / 3, 20, w / 3, 20), Qt.AlignmentFlag.AlignHCenter, "0")
        p.drawText(QRectF(10 + 2 * w / 3, 20, w / 3, 20), Qt.AlignmentFlag.AlignRight,
                   f"+{_n(self.vmax, 2)} {self.unidade}")
        p.end()


class MapaSolo(QGraphicsView):
    """Planta da base em papel branco: as cascas apoiadas coloridas por σ, o contorno da base, as paredes no verde
    dos pilares com o nome e os eixos tracejados pelo centro. y para cima."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mapaSoloPiscina")
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QBrush(QColor(PAPEL)))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scale(1, -1)
        self.valores: list[float] = []

    def mostrar(self, calc: pp.CalculoPiscina, comb: an.Combinacao) -> tuple[float, float]:
        cena = self.scene()
        cena.clear()
        mapa = calc.mapa_solo(comb)
        self.valores = [s for _p, s in mapa]
        smin, smax = min(self.valores), max(self.valores)
        for poligono, s in mapa:
            cor = QColor(cor_da_tensao(s, smax))
            item = cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in poligono]), QPen(cor, 0), QBrush(cor))
            item.setToolTip(f"σ = {_n(s, 2)} kPa")
        caneta = QPen(QColor(CONTORNO), 1.5)
        caneta.setCosmetic(True)
        for laje in calc.entrada.lajes:
            if laje.apoiada_no_solo:
                cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in laje.contorno]), caneta)
        caixa = cena.itemsBoundingRect()
        eixo = QPen(QColor(EIXO), 1, Qt.PenStyle.DashLine)
        eixo.setCosmetic(True)
        c, folga = caixa.center(), 0.3
        cena.addLine(caixa.left() - folga, c.y(), caixa.right() + folga, c.y(), eixo).setZValue(-1)
        cena.addLine(c.x(), caixa.top() - folga, c.x(), caixa.bottom() + folga, eixo).setZValue(-1)
        borda = QPen(QColor(VERDE), 1.5)
        borda.setCosmetic(True)
        fundo = QColor(PILAR)
        fundo.setAlphaF(0.92)
        fonte = QFont(self.font())
        fonte.setPointSize(9)
        fonte.setWeight(QFont.Weight.DemiBold)
        nomes = []
        for p in calc.entrada.paredes:
            dx, dy = p.p1[0] - p.p0[0], p.p1[1] - p.p0[1]
            L = (dx * dx + dy * dy) ** 0.5
            ux, uy = -dy / L, dx / L
            nx, ny = ux * p.espessura / 2, uy * p.espessura / 2
            pts = [(p.p0[0] + nx, p.p0[1] + ny), (p.p1[0] + nx, p.p1[1] + ny), (p.p1[0] - nx, p.p1[1] - ny),
                   (p.p0[0] - nx, p.p0[1] - ny)]
            cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]), borda, QBrush(fundo))
            meio = ((p.p0[0] + p.p1[0]) / 2, (p.p0[1] + p.p1[1]) / 2)
            if (meio[0] - c.x()) * ux + (meio[1] - c.y()) * uy < 0:      # o nome fica do lado de fora da piscina
                ux, uy = -ux, -uy
            nomes.append((p.nome, meio[0] + ux * (p.espessura / 2 + 0.6), meio[1] + uy * (p.espessura / 2 + 0.6)))
        # a caixa antes dos nomes: texto que ignora a escala mediria em pixels como se fossem metros
        cena.setSceneRect(cena.itemsBoundingRect().adjusted(-0.9, -0.9, 0.9, 0.9))
        # como na sapata: «x» e «y» na ponta dos eixos e as dimensões da base embaixo
        base = [lj for lj in calc.entrada.lajes if lj.apoiada_no_solo]
        xs = [x for lj in base for x, _y in lj.contorno]
        ys = [y for lj in base for _x, y in lj.contorno]
        h = max((lj.espessura for lj in base), default=0.0)
        nomes += [("x", caixa.right() + folga + 0.15, c.y()), ("y", c.x(), caixa.bottom() + folga + 0.15),
                  (f"Base {_n(max(xs) - min(xs), 2)} × {_n(max(ys) - min(ys), 2)} m · h = {_n(h, 2)} m",
                   c.x(), caixa.top() - folga - 0.35)]
        for texto_nome, x, y in nomes:
            nome = cena.addSimpleText(texto_nome, fonte)
            nome.setBrush(QBrush(QColor(FRACO if texto_nome in ("x", "y") else TEXTO)))
            nome.setFlag(nome.GraphicsItemFlag.ItemIgnoresTransformations)
            r = nome.boundingRect()
            nome.setPos(x, y)
            nome.setTransform(nome.transform().translate(-r.width() / 2, -r.height() / 2))
        self.enquadrar()
        return smin, smax

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self.enquadrar()

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self.enquadrar()

    def enquadrar(self) -> None:
        if self.scene().items():
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)


class LegendaSolo(QWidget):
    """Legenda à direita do mapa, como na sapata: título, σ mín/máx, «Compressão (kPa)» com a barra de σmáx a 0+,
    o meio e a amostra cinza «Sem compressão (σ ≤ 0)». Papel branco nos dois temas."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("legendaSoloPiscina")
        self.setFixedWidth(190)
        self.titulo, self.faixa, self.sigma_adm = "", (0.0, 0.0), None

    def definir(self, titulo: str, smin: float, smax: float, sigma_adm: float | None = None) -> None:
        self.titulo, self.faixa, self.sigma_adm = titulo, (smin, smax), sigma_adm
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PAPEL))
        f = QFont(self.font())
        f.setPointSize(9)
        smin, smax = self.faixa
        x, y = 8, 14

        def texto(t: str, yy: float, cor: str = FRACO, negrito: bool = False, xx: float = x) -> None:
            f.setWeight(QFont.Weight.DemiBold if negrito else QFont.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor(cor))
            p.drawText(QRectF(xx, yy - 12, self.width() - xx - 4, 18), Qt.AlignmentFlag.AlignLeft, t)

        linhas = [f"σ mín. {_n(smin, 2)} kPa", f"σ máx. {_n(smax, 2)} kPa"]
        if self.sigma_adm is not None:
            linhas.append(f"σadm {_n(self.sigma_adm, 1)} kPa")
        texto(self.titulo, y, TEXTO, True)
        for k, t in enumerate(linhas):
            texto(t, y + 20 * (k + 1))
        y_esc = y + 20 * (len(linhas) + 1) + 14
        texto("Compressão (kPa)", y_esc)
        n, passo = 64, 2.2
        topo = y_esc + 10
        for j in range(n):
            cor = cor_da_tensao((1 - j / n) * smax, smax) if smax > 1e-8 else SEM_CONTATO
            p.fillRect(QRectF(x, topo + j * passo, 16, passo + 0.4), QColor(cor))
        fim = topo + n * passo
        texto(_n(max(smax, 0.0), 2), topo + 10, xx=x + 24)
        texto(_n(max(smax, 0.0) / 2, 2), (topo + fim) / 2 + 5, xx=x + 24)
        texto("0+", fim, xx=x + 24)
        p.fillRect(QRectF(x, fim + 18, 16, 12), QColor(SEM_CONTATO))
        texto("Sem compressão", fim + 28, xx=x + 24)
        texto("(σ ≤ 0, tração)", fim + 44, xx=x + 24)
        p.end()


def _tabela(cabecalho, nome: str) -> QTableWidget:
    t = QTableWidget(0, len(cabecalho))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(cabecalho)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    return t


class JanelaCalculoPiscina(QWidget):
    """Cálculo da piscina do modelo. `calculado(CalculoPiscina)` sai a cada cálculo."""
    calculado = Signal(object)

    def __init__(self, projeto, edificio, pavimento, piscina, parent: QWidget | None = None,
                 nota: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("janelaCalculoPiscina")
        self.setWindowTitle(f"{getattr(piscina, 'uso', 'Piscina')} {piscina.nome} — cálculo")
        self.resize(1400, 860)
        self.projeto, self.edificio, self.pavimento, self.piscina = projeto, edificio, pavimento, piscina
        self.calculo: pp.CalculoPiscina | None = None
        col = QVBoxLayout(self)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoCalculoPiscina")
        self.resumo.setWordWrap(True)
        col.addWidget(self.resumo)
        self.veredito = _tabela(CABECALHO_VEREDITO, "vereditoPiscina")
        self.veredito.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        col.addWidget(self.veredito)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasCalculoPiscina")
        esq = QWidget()
        ce = QVBoxLayout(esq)
        ce.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Combinação característica:"))
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoSoloPiscina")
        self.combinacao.currentIndexChanged.connect(lambda _i: self._mostrar_mapa())
        linha.addWidget(self.combinacao, 1)
        ce.addLayout(linha)
        papel = QWidget()
        papel.setObjectName("papelMapaSolo")
        papel.setStyleSheet(f"#papelMapaSolo {{ background: {PAPEL}; border: 1px solid {CONTORNO}; }}")
        cp = QHBoxLayout(papel)
        cp.setContentsMargins(8, 8, 8, 8)
        self.mapa = MapaSolo()
        cp.addWidget(self.mapa, 1)
        self.legenda = LegendaSolo()
        cp.addWidget(self.legenda)
        ce.addWidget(papel, 1)
        self.texto_mapa = QLabel()
        self.texto_mapa.setObjectName("textoSecundario")
        self.texto_mapa.setWordWrap(True)
        ce.addWidget(self.texto_mapa)
        self.abas.addTab(esq, "Tensões no solo")
        self.reacoes = _tabela(("Apoio", "Reação (kN), cheia, característica"), "reacoesPiscina")
        self.reacoes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.abas.addTab(self._aba_esforcos(), "Esforços")
        self.memoria = QPlainTextEdit()
        self.memoria.setObjectName("memoriaPiscina")
        self.memoria.setReadOnly(True)
        self.abas.addTab(self.memoria, "Memória")
        divisor.addWidget(self.abas)
        dir_ = QWidget()
        cd = QVBoxLayout(dir_)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.addWidget(QLabel("Armaduras por face (cm²/m)"))
        self.armaduras = _tabela(CABECALHO_ARMADURAS, "armadurasPiscina")
        cd.addWidget(self.armaduras, 3)
        cd.addWidget(QLabel("Avisos"))
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosCalculoPiscina")
        self.avisos.setWordWrap(True)
        cd.addWidget(self.avisos, 1)
        divisor.addWidget(dir_)
        divisor.setSizes([620, 780])
        col.addWidget(divisor, 1)
        baixo = QHBoxLayout()
        nota = QLabel(nota or "Os dados vêm da piscina e das paredes (painel de propriedades) e dos critérios «Piscinas» "
                      "da Central (γf, cobrimentos, wk, malha). Mude-os lá e clique em Recalcular.")
        nota.setObjectName("textoSecundario")
        nota.setWordWrap(True)
        baixo.addWidget(nota, 1)
        self.recalcular_bt = QPushButton("Recalcular")
        self.recalcular_bt.setObjectName("recalcularPiscina")
        self.recalcular_bt.clicked.connect(lambda *_: self.calcular())
        baixo.addWidget(self.recalcular_bt)
        col.addLayout(baixo)
        self.calcular()

    def _aba_esforcos(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        self.superficie = QComboBox()
        self.superficie.setObjectName("superficieEsforcosPiscina")
        self.grandeza = QComboBox()
        self.grandeza.setObjectName("grandezaEsforcosPiscina")
        for g in an.GRANDEZAS:
            self.grandeza.addItem(NOMES_GRANDEZAS[g], g)
        self.combinacao_esf = QComboBox()
        self.combinacao_esf.setObjectName("combinacaoEsforcosPiscina")
        for rotulo, combo in (("Superfície:", self.superficie), ("Esforço:", self.grandeza),
                              ("Combinação:", self.combinacao_esf)):
            linha.addWidget(QLabel(rotulo))
            linha.addWidget(combo, 1)
            combo.currentIndexChanged.connect(lambda _i: self._mostrar_esforcos())
        c.addLayout(linha)
        self.mapa_esf = MapaEsforcos()
        c.addWidget(self.mapa_esf, 1)
        self.legenda_esf = LegendaEsforcos()
        c.addWidget(self.legenda_esf)
        self.texto_esf = QLabel()
        self.texto_esf.setObjectName("textoSecundario")
        self.texto_esf.setWordWrap(True)
        c.addWidget(self.texto_esf)
        return w

    def calcular(self) -> pp.CalculoPiscina | None:
        try:
            c = pp.calcular(self.projeto, self.edificio, self.pavimento, self.piscina)
        except an.PiscinaInvalida as erro:
            self.calculo = None
            self.resumo.setText(f"Não foi possível calcular: {erro}")
            return None
        self.calculo = c
        self._mostrar(c)
        self.calculado.emit(c)
        return c

    def _mostrar(self, c: pp.CalculoPiscina) -> None:
        from estructo_ui import tema
        ruim = QColor(tema.tokens()["vermelho"])
        e = c.entrada
        n_el = len(c.resultado.malha.cascas)
        self.resumo.setText(
            f"{c.nome}: {len(e.paredes)} trechos de parede, {len(e.lajes)} laje(s) de fundo, água a "
            f"{_n(e.nivel_agua, 2)} m, fck {_n(e.fck, 0)} MPa, malha {_n(100 * e.malha, 0)} cm ({n_el} cascas)"
            f"{'' if e.elevada else f', kv = {_n(e.solo.kv, 0)} kN/m³'}. Situação: {ATENDE if c.atende else NAO_ATENDE}.")
        vs = c.verificacoes()
        self.veredito.setRowCount(len(vs))
        for i, v in enumerate(vs):
            for j, texto in enumerate((v.item, v.valor, v.limite, ATENDE if v.atende else NAO_ATENDE)):
                cel = QTableWidgetItem(texto)
                cel.setToolTip(v.dica)
                if j == 3 and not v.atende:
                    cel.setForeground(ruim)
                self.veredito.setItem(i, j, cel)
        self.veredito.resizeRowsToContents()
        altura = self.veredito.horizontalHeader().height() + sum(self.veredito.rowHeight(i) for i in range(len(vs)))
        self.veredito.setFixedHeight(altura + 2 * self.veredito.frameWidth())
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        for comb in c.resultado.combinacoes:
            if comb.tipo == "ELS-CAR":
                self.combinacao.addItem(comb.nome, comb)
        com_solo = bool(c.elementos_da_base())          # a suspensa não tem solo: a aba dela é a das reações (D-834)
        self.abas.setTabVisible(0, com_solo)
        if not com_solo and self.abas.indexOf(self.reacoes) < 0:
            self.abas.insertTab(1, self.reacoes, "Reações")
        if com_solo:
            self.combinacao.setCurrentIndex(max(0, self.combinacao.findText(c.pico_solo()[1])))
        else:
            r = c.resultado.reacoes_por_apoio(c.combinacao("Cheia"))
            self.reacoes.setRowCount(len(r))
            for i, (nome, v) in enumerate(r.items()):
                self.reacoes.setItem(i, 0, QTableWidgetItem(nome))
                self.reacoes.setItem(i, 1, QTableWidgetItem(_n(v)))
        self.combinacao.blockSignals(False)
        if com_solo:
            self._mostrar_mapa()
        for combo in (self.superficie, self.combinacao_esf):
            combo.blockSignals(True)
            combo.clear()
        for i, sup in enumerate(c.resultado.malha.superficies):
            self.superficie.addItem(f"{sup.nome} ({sup.tipo}, {_n(100 * sup.espessura, 0)} cm)", i)
        for comb in c.resultado.combinacoes:
            self.combinacao_esf.addItem(f"{comb.tipo} {comb.nome}", comb)
        for combo in (self.superficie, self.combinacao_esf):
            combo.blockSignals(False)
        self._mostrar_esforcos()
        self.memoria.setPlainText("\n".join(pp.memoria(c)))
        arm = c.dimensionamento.armaduras
        self.armaduras.setRowCount(len(arm))
        for i, a in enumerate(arm):
            textos = (a.superficie, a.direcao, a.rotulo, _n(a.as_elu, 2), _n(a.as_min, 2), _n(a.as_retracao, 2),
                      str(a.barra) if a.barra else "—", _n(a.barra.area, 2) if a.barra else "—", _n(a.wk, 3),
                      _n(a.wk_limite, 3))
            for j, texto in enumerate(textos):
                cel = QTableWidgetItem(texto)
                if (j == 6 and a.barra is None) or (j == 8 and a.wk > a.wk_limite + 1e-9):
                    cel.setForeground(ruim)
                if a.pico_elu:
                    cel.setToolTip(f"ELU: {a.pico_elu.get('combinacao', '')}")
                self.armaduras.setItem(i, j, cel)
        self.avisos.clear()
        for x in c.avisos or [f"Sem avisos para {c.nome}."]:
            self.avisos.addItem(x)

    def _mostrar_mapa(self) -> None:
        if self.calculo is None or self.combinacao.currentData() is None:
            return
        comb = self.combinacao.currentData()
        smin, smax = self.mapa.mostrar(self.calculo, comb)
        self.legenda.definir(comb.nome, smin, smax, self.calculo.tensao_admissivel)
        self.texto_mapa.setText(f"{comb.nome}: σ máx = {_n(smax)} kPa, σ mín = {_n(smin)} kPa, "
                                f"σadm = {_n(self.calculo.tensao_admissivel)} kPa. σ = kv·w no centro de cada casca da base (grelha "
                                f"sobre laje elástica); azul: menor compressão, vermelho: maior; cinza: sem compressão. Escala "
                                f"de 0+ a σ máx. desta combinação, como na sapata.")

    def _mostrar_esforcos(self) -> None:
        if self.calculo is None or self.superficie.currentData() is None or self.combinacao_esf.currentData() is None:
            return
        k, g, comb = self.superficie.currentData(), self.grandeza.currentData(), self.combinacao_esf.currentData()
        sup = self.calculo.resultado.malha.superficies[k]
        unidade = "kN·m/m" if g.startswith("m") else "kN/m"
        vmax = self.mapa_esf.mostrar(self.calculo.mapa_esforcos(k, comb, g))
        self.legenda_esf.definir(vmax, unidade)
        vs = self.mapa_esf.valores
        sinal = (f"m > 0 traciona a face {sup.face_mais}" if g.startswith("m")
                 else "n > 0 é tração" if g.startswith("n") else "cortante transversal")
        self.texto_esf.setText(f"{sup.nome}, {comb.tipo} {comb.nome}: máx {_n(max(vs), 2)}, mín {_n(min(vs), 2)} "
                               f"{unidade} ({sinal}). Plano da superfície: u ao longo de a, v ao longo de b.")
