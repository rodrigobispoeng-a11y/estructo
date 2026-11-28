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

# escala sequencial (claro = pouca compressão, escuro = muita), sem depender do vermelho/verde; a tração no solo sai
# num laranja à parte, fora da escala
ESCALA = ("#F7FBB4", "#C7E9B4", "#7FCDBB", "#41B6C4", "#1D91C0", "#225EA8", "#0C2C84")
COR_TRACAO = "#E6550D"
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


def cor_da_tensao(s: float, smin: float, smax: float) -> str:
    """Cor da casca: tração (σ < 0) em laranja; compressão na escala sequencial entre 0 (ou o mínimo) e o máximo."""
    if s < -1e-9:
        return COR_TRACAO
    lo = max(smin, 0.0)
    t = 0.0 if smax - lo <= 1e-12 else (s - lo) / (smax - lo)
    return ESCALA[min(len(ESCALA) - 1, max(0, round(t * (len(ESCALA) - 1))))]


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
    """As cascas da base coloridas por σ, as paredes por cima e a legenda. y para cima (planta)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mapaSoloPiscina")
        self.setScene(QGraphicsScene(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.scale(1, -1)
        self.valores: list[float] = []

    def mostrar(self, calc: pp.CalculoPiscina, comb: an.Combinacao) -> tuple[float, float]:
        cena = self.scene()
        cena.clear()
        mapa = calc.mapa_solo(comb)
        self.valores = [s for _p, s in mapa]
        smin, smax = min(self.valores), max(self.valores)
        for poligono, s in mapa:
            cor = QColor(cor_da_tensao(s, smin, smax))
            borda = QPen(cor, 0)                       # a borda da cor da casca: sem frestas entre as cascas
            item = cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in poligono]), borda, QBrush(cor))
            item.setToolTip(f"σ = {_n(s)} kPa")
        caneta = QPen(QColor("#202020"), 0)
        for p in calc.entrada.paredes:
            dx, dy = p.p1[0] - p.p0[0], p.p1[1] - p.p0[1]
            L = (dx * dx + dy * dy) ** 0.5
            nx, ny = -dy / L * p.espessura / 2, dx / L * p.espessura / 2
            pts = [(p.p0[0] + nx, p.p0[1] + ny), (p.p1[0] + nx, p.p1[1] + ny), (p.p1[0] - nx, p.p1[1] - ny),
                   (p.p0[0] - nx, p.p0[1] - ny)]
            cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]), caneta, QBrush(QColor(255, 255, 255, 90)))
        self.fitInView(cena.itemsBoundingRect().adjusted(-0.3, -0.3, 0.3, 0.3), Qt.AspectRatioMode.KeepAspectRatio)
        return smin, smax

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        if self.scene().items():
            self.fitInView(self.scene().itemsBoundingRect().adjusted(-0.3, -0.3, 0.3, 0.3),
                           Qt.AspectRatioMode.KeepAspectRatio)


class LegendaSolo(QWidget):
    """Barra da escala com o mínimo e o máximo (kPa) e a amostra da tração."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(46)
        self.faixa = (0.0, 0.0)
        self.tracao = False

    def definir(self, smin: float, smax: float) -> None:
        self.faixa, self.tracao = (smin, smax), smin < -1e-9
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        w = self.width() - 20
        n = len(ESCALA)
        for i, cor in enumerate(ESCALA):
            p.fillRect(QRectF(10 + i * w / n, 4, w / n + 1, 14), QColor(cor))
        p.setPen(self.palette().windowText().color())
        f = QFont(self.font())
        p.setFont(f)
        lo, hi = max(self.faixa[0], 0.0), self.faixa[1]
        p.drawText(QRectF(10, 20, w / 2, 20), Qt.AlignmentFlag.AlignLeft, f"{_n(lo)} kPa")
        p.drawText(QRectF(10 + w / 2, 20, w / 2, 20), Qt.AlignmentFlag.AlignRight, f"{_n(hi)} kPa")
        if self.tracao:
            p.fillRect(QRectF(10 + w / 2 - 60, 22, 12, 12), QColor(COR_TRACAO))
            p.drawText(QRectF(10 + w / 2 - 44, 20, 120, 20), Qt.AlignmentFlag.AlignLeft,
                       f"tração (mín {_n(self.faixa[0])})")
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

    def __init__(self, projeto, edificio, pavimento, piscina, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaCalculoPiscina")
        self.setWindowTitle(f"Piscina {piscina.nome} — cálculo")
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
        self.mapa = MapaSolo()
        ce.addWidget(self.mapa, 1)
        self.legenda = LegendaSolo()
        ce.addWidget(self.legenda)
        self.texto_mapa = QLabel()
        self.texto_mapa.setObjectName("textoSecundario")
        ce.addWidget(self.texto_mapa)
        self.abas.addTab(esq, "Tensões no solo")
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
        nota = QLabel("Os dados vêm da piscina e das paredes (painel de propriedades) e dos critérios «Piscinas» da "
                      "Central (γf, cobrimentos, wk, malha). Mude-os lá e clique em Recalcular.")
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
            f"{_n(e.nivel_agua, 2)} m, fck {_n(e.fck, 0)} MPa, malha {_n(100 * e.malha, 0)} cm ({n_el} cascas), "
            f"kv = {_n(e.solo.kv, 0)} kN/m³. Situação: {ATENDE if c.atende else NAO_ATENDE}.")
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
        smax_nome = c.pico_solo()[1]
        self.combinacao.setCurrentIndex(max(0, self.combinacao.findText(smax_nome)))
        self.combinacao.blockSignals(False)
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
        self.legenda.definir(smin, smax)
        self.texto_mapa.setText(f"{comb.nome}: σ máx = {_n(smax)} kPa, σ mín = {_n(smin)} kPa, "
                                f"σadm = {_n(self.calculo.tensao_admissivel)} kPa (σ = kv·w no centro de cada casca).")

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
