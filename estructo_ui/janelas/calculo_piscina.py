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
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.piscinas import analise as an
from estructo.piscinas import processamento as pp

# escala sequencial (claro = pouca compressão, escuro = muita), sem depender do vermelho/verde; a tração no solo sai
# num laranja à parte, fora da escala
ESCALA = ("#F7FBB4", "#C7E9B4", "#7FCDBB", "#41B6C4", "#1D91C0", "#225EA8", "#0C2C84")
COR_TRACAO = "#E6550D"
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


class MapaSolo(QGraphicsView):
    """As cascas da base coloridas por σ, as paredes por cima e a legenda. y para cima (planta)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mapaSoloPiscina")
        self.setScene(QGraphicsScene(self))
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
        esq = QWidget()
        ce = QVBoxLayout(esq)
        ce.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Tensões no solo (base sobre laje elástica), combinação característica:"))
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
        divisor.addWidget(esq)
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
