"""Faixas de esforços das lajes sobre a planta do pavimento, como o editor de lajes do TQS (fatia 4 de lajes,
22/11/2026; pedidos do Eng. Rodrigo: «faixas como o TQS», «a edição da faixa deve ser sobre a planta do pavimento
correspondente» e a janela de propriedades da faixa com os esforços resistentes).

Planta com vigas (contorno branco) e pilares (contorno vermelho); faixas geradas no processamento em verde e faixas
editadas em azul (pedido do Eng. Rodrigo, 22/11/2026; azul em vez de magenta desde 06/12/2026, igual à RPU editada), cada uma com o rótulo do TQS na sua cor («M A B100 d ø c/s»), cota da largura da faixa nos positivos e do alcance do negativo de cada lado da viga.
Momentos positivos ou negativos (M+ / M−) e direção das barras (→ / ↑), como os botões do TQS. Clique com o botão
direito numa faixa: propriedades. Edição (pedido de 22/11): clique escolhe a faixa (Shift soma), «Explodir»,
«Juntar», «Cortar» (clique onde cortar) e grips nas quatro bordas da faixa escolhida para aumentar ou diminuir o
comprimento e a largura; tudo pelo comando de domínio (`lajes.edicao_faixas`), com desfazer. O dado vem de `estructo.lajes.planta_faixas` (sem Qt); esta tela só pinta.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.lajes import faixas as fx
from estructo.lajes import planta_faixas as pf
from estructo.lajes.visualizar import COR_FAIXA_EDITADA

FUNDO, BRANCO, VERMELHO = QColor("#000000"), QColor("#FFFFFF"), QColor("#FF3030")
CIANO = QColor("#00E5FF")
GRIP_PX = 5.0
AZUL, VERDE, AMARELO = QColor(COR_FAIXA_EDITADA), QColor("#00FF3C"), QColor("#F2D95A")


def cor_da_faixa(r) -> QColor:
    """Azul: faixa editada pelo engenheiro; verde: faixa gerada no processamento (como a RPU das protendidas)."""
    return AZUL if r.editada else VERDE


def _n(v: float, casas: int = 2) -> str:
    return un.formatar_numero(round(v, casas) + 0.0, casas)


def _um() -> str:
    return un.unidade_de_apresentacao("momento")


def _m(v_kn: float) -> float:
    return un.de_interna(v_kn, "momento", _um())


def texto_da_faixa(r: fx.FaixaDesenho) -> str:
    return fx.rotulo(r, _m, _um())


class PlantaFaixas(QWidget):
    """A planta com as faixas; botão direito numa faixa pede as propriedades dela."""
    faixaPedida = Signal(object)
    selecaoMudou = Signal()
    cortePedido = Signal(object, float)            # faixa, coordenada transversal
    gripSolto = Signal(object, str, float)         # faixa, borda, valor

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("plantaFaixas")
        self.setMinimumSize(300, 300)
        self.setMouseTracking(True)
        self.cena: pf.CenaFaixas | None = None
        self.selecionadas: list = []
        self.modo = ""                              # "" ou "cortar"
        self._arrasto = None                        # (faixa, borda, valor)
        self._t = None

    def _transformacao(self):
        x0, y0, x1, y1 = self.cena.limites()
        w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
        margem = 70.0
        k = min((self.width() - 2 * margem) / w, (self.height() - 2 * margem) / h)
        return k, (x0 + x1) / 2, (y0 + y1) / 2

    def _p(self, x: float, y: float) -> QPointF:
        k, cx, cy = self._t
        return QPointF(self.width() / 2 + (x - cx) * k, self.height() / 2 - (y - cy) * k)

    def _planta(self, q: QPointF) -> tuple[float, float]:
        k, cx, cy = self._t
        return cx + (q.x() - self.width() / 2) / k, cy - (q.y() - self.height() / 2) / k

    def paintEvent(self, _e) -> None:  # noqa: N802
        pt = QPainter(self)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        pt.fillRect(self.rect(), FUNDO)
        if self.cena is None:
            return
        self._t = self._transformacao()
        pt.setBrush(Qt.BrushStyle.NoBrush)
        pt.setPen(QPen(BRANCO, 1.0))
        for _nome, poli in self.cena.vigas:
            pt.drawPolygon(QPolygonF([self._p(*q) for q in poli]))
        pt.setPen(QPen(VERMELHO, 1.0))
        for _nome, poli in self.cena.pilares:
            pt.drawPolygon(QPolygonF([self._p(*q) for q in poli]))
        pt.setPen(AMARELO)
        pt.setFont(QFont("Segoe UI", 10))
        for nome, c, _id in self.cena.lajes:
            pt.drawText(self._p(*c) + QPointF(-10, -6), nome)
        ordem = {n: k for k, n in enumerate(sorted(n for n, _c, _i in self.cena.lajes))}
        for r in self.selecionadas:
            x0, y0, x1, y1 = r.retangulo
            pt.setPen(QPen(CIANO, 3.0))
            pt.setBrush(Qt.BrushStyle.NoBrush)
            pt.drawRect(QRectF(self._p(x0, y1), self._p(x1, y0)).normalized())
        if len(self.selecionadas) == 1:
            pt.setPen(QPen(CIANO, 1.0))
            pt.setBrush(CIANO)
            for _b, q in self.grips(self.selecionadas[0]).items():
                pt.drawRect(QRectF(q.x() - GRIP_PX, q.y() - GRIP_PX, 2 * GRIP_PX, 2 * GRIP_PX))
            pt.setBrush(Qt.BrushStyle.NoBrush)
        if self._arrasto is not None:
            r, borda, valor = self._arrasto
            (a0, a1), (t0, t1) = r.intervalos
            v = {"a0": a0, "a1": a1, "t0": t0, "t1": t1, borda: valor}
            ret = fx._ret(r.direcao, (v["a0"], v["a1"]), (v["t0"], v["t1"]))
            pt.setPen(QPen(CIANO, 1.2, Qt.PenStyle.DashLine))
            pt.drawRect(QRectF(self._p(ret[0], ret[3]), self._p(ret[2], ret[1])).normalized())
        for i, r in enumerate(self.cena.faixas):
            if r.negativo:          # faixas estreitas lado a lado: o rótulo alterna ao longo delas
                self._faixa(pt, r, (0.5, 0.35, 0.65)[i % 3])
            else:                   # lajes vizinhas: um rótulo acima e o outro abaixo do meio da faixa
                self._faixa(pt, r, 0.5, 9 if ordem.get(r.lajes[0], 0) % 2 else -9)

    def _seta(self, pt: QPainter, a: QPointF, b: QPointF, texto: str) -> None:
        """Linha de cota com setas nas duas pontas e o valor (cm) junto da ponta inicial, como o TQS."""
        pt.drawLine(a, b)
        dx, dy = b.x() - a.x(), b.y() - a.y()
        L = math.hypot(dx, dy) or 1.0
        u = QPointF(dx / L, dy / L)
        n = QPointF(-u.y(), u.x())
        for p, s in ((a, 1), (b, -1)):
            pt.drawLine(p, p + u * (7 * s) + n * 3)
            pt.drawLine(p, p + u * (7 * s) - n * 3)
        pt.save()
        pt.translate(a + u * 4 + n * 4)
        pt.setFont(QFont("Segoe UI", 7))
        pt.drawText(QPointF(0, 0), texto)
        pt.restore()

    def _faixa(self, pt: QPainter, r: fx.FaixaDesenho, frac: float = 0.5, desloc: float = 0.0) -> None:
        """`frac`: posição do rótulo na direção transversal às barras (alterna entre faixas vizinhas para os textos,
        mais longos que a laje, não se sobreporem)."""
        x0, y0, x1, y1 = r.retangulo
        ret = QRectF(self._p(x0, y1), self._p(x1, y0)).normalized()
        cor = cor_da_faixa(r)
        pt.setPen(QPen(cor, 1.0 if r.separada else 1.6))
        pt.drawRect(ret)
        pt.setPen(QPen(cor, 0.8))
        if not r.negativo:          # largura da faixa, transversal às barras, a um terço do comprimento
            if r.direcao == "x":
                xm = x0 + (x1 - x0) / 3
                self._seta(pt, self._p(xm, y0), self._p(xm, y1), f"{_n(r.b * 100, 1)}")
            else:
                ym = y0 + (y1 - y0) / 3
                self._seta(pt, self._p(x0, ym), self._p(x1, ym), f"{_n(r.b * 100, 1)}")
        else:                       # alcance do negativo de cada lado do eixo da viga
            for (a, b), cm in r.cotas:
                if r.direcao == "x":
                    yc = y0 + (y1 - y0) / 3
                    self._seta(pt, self._p(a, yc), self._p(b, yc), _n(cm, 1))
                else:
                    xc = x0 + (x1 - x0) / 3
                    self._seta(pt, self._p(xc, a), self._p(xc, b), _n(cm, 1))
        pt.save()
        if r.direcao == "x":
            pt.translate(QPointF(ret.center().x(), ret.bottom() - frac * ret.height()))
        else:
            pt.translate(QPointF(ret.left() + frac * ret.width(), ret.center().y()))
        if r.direcao == "y":        # texto paralelo às barras
            pt.rotate(-90)
        pt.translate(0, desloc)
        pt.setPen(cor)
        f = QFont("Romans", 8)
        f.setStyleHint(QFont.StyleHint.SansSerif)
        pt.setFont(f)
        pt.drawText(QRectF(-260, -9, 520, 18), Qt.AlignmentFlag.AlignCenter, texto_da_faixa(r))
        pt.restore()

    def grips(self, r) -> dict:
        """Os quatro grips da faixa, no meio de cada borda (tela)."""
        (a0, a1), (t0, t1) = r.intervalos
        am, tm = (a0 + a1) / 2, (t0 + t1) / 2
        pts = {"a0": (a0, tm), "a1": (a1, tm), "t0": (am, t0), "t1": (am, t1)}
        return {b: self._p(*(p if r.direcao == "x" else (p[1], p[0]))) for b, p in pts.items()}

    def _coord(self, r, borda: str, pos: QPointF) -> float:
        x, y = self._planta(pos)
        ao_longo = borda.startswith("a")
        return (x if ao_longo else y) if r.direcao == "x" else (y if ao_longo else x)

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if self.cena is None or self._t is None:
            return
        pos = e.position()
        if e.button() == Qt.MouseButton.RightButton:
            r = pf.faixa_no_ponto(self.cena, *self._planta(pos))
            if r is not None:
                self.faixaPedida.emit(r)
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.modo == "cortar" and len(self.selecionadas) == 1:
            r = self.selecionadas[0]
            self.cortePedido.emit(r, self._coord(r, "t0", pos))
            return
        if len(self.selecionadas) == 1:
            for borda, q in self.grips(self.selecionadas[0]).items():
                if abs(q.x() - pos.x()) <= GRIP_PX + 2 and abs(q.y() - pos.y()) <= GRIP_PX + 2:
                    r = self.selecionadas[0]
                    self._arrasto = (r, borda, self._coord(r, borda, pos))
                    return
        r = pf.faixa_no_ponto(self.cena, *self._planta(pos))
        if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            if r is not None:
                if any(x is r for x in self.selecionadas):
                    self.selecionadas = [x for x in self.selecionadas if x is not r]
                else:
                    self.selecionadas.append(r)
        else:
            self.selecionadas = [r] if r is not None else []
        self.selecaoMudou.emit()
        self.update()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._arrasto is not None:
            r, borda, _v = self._arrasto
            self._arrasto = (r, borda, self._coord(r, borda, e.position()))
            self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if self._arrasto is not None and e.button() == Qt.MouseButton.LeftButton:
            r, borda, valor = self._arrasto
            self._arrasto = None
            self.gripSolto.emit(r, borda, round(valor, 2))      # grip em centímetros inteiros
            self.update()


class DialogoPropriedadesFaixa(QDialog):
    """Propriedades da faixa de esforços (modelo da janela do TQS): elemento, seção, esforços, armadura e a lista
    de esforços resistentes por bitola e espaçamento, com as que resistem ao Md em destaque."""

    armaduraEscolhida = Signal(object, float, float)     # faixa, bitola mm, espaçamento m

    def __init__(self, r: fx.FaixaDesenho, fck: float, fyk: float, bitolas, parent=None):
        super().__init__(parent)
        self.setObjectName("propriedadesFaixa")
        self.setWindowTitle("Propriedades da faixa de esforços")
        self.faixa = r
        um = _um()

        def grupo(titulo, linhas):
            g = QGroupBox(titulo)
            f = QFormLayout(g)
            for rotulo, valor in linhas:
                lb = QLabel(valor)
                lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                f.addRow(rotulo, lb)
            return g

        esq = r.lajes[0] if r.lajes else ""
        dir_ = r.lajes[1] if len(r.lajes) > 1 else esq
        tipo = {"máximo": "positivo, zona do máximo", "demais": "positivo, demais faixas",
                "negativo": "negativo", fx.NEGATIVO_LADO: "negativo, faixa lateral do apoio", "editada": "positivo, faixa editada"}.get(r.zona, r.zona)
        pk = r.pico
        elemento = grupo("Elemento", [("Laje à esquerda / abaixo", esq), ("Laje à direita / acima", dir_),
                                      ("Agrupa faixas da grelha", str(len(r.alinhamentos))),
                                      ("Tipo", f"Maciça, {tipo}"), ("Barras em", r.direcao)])
        secao = grupo("Seção retangular", [("Largura da região", f"{_n(r.b * 100, 1)} cm"),
                                           ("Altura", f"{_n(r.h * 100, 1)} cm"),
                                           ("Altura útil d", f"{_n(r.d * 100, 1)} cm"),
                                           ("Cobrimento", f"{_n(r.cobrimento * 100, 1)} cm")])
        sinal = -1 if r.negativo else 1
        esforcos = grupo("Esforços (ELU)", [
            ("Momento fletor Md", f"{_n(sinal * _m(r.md), 3)} {um}/m"),
            ("Md / 1,4 (como o TQS mostra)", f"{_n(sinal * _m(r.md) / 1.4, 3)} {um}/m"),
            ("Momento ponderado", "sim (M̄ das faixas)" if r.separada or (pk and r.md < pk.m - 1e-6) else "não (pico)"),
            ("Pico da grelha", f"{_n(sinal * _m(pk.m), 3)} {um}/m" if pk else "—"),
            ("Barra / ponto", f"{pk.barra_id} ({_n(pk.ponto[0])}; {_n(pk.ponto[1])}) m" if pk else "—"),
            ("Combinação", r.combinacao or "—")])
        armadura = grupo("Armadura", [("As calculada", f"{_n(r.as_calc)} cm²/m"),
                                      ("As mínima", f"{_n(r.as_min)} cm²/m"),
                                      ("Regra da mínima", r.regra_min),
                                      ("As necessária", f"{_n(r.as_)} cm²/m"),
                                      ("Adotada", f"ø{r.bitola:g} c/{_n(r.espacamento * 100, 1)}: "
                                                  f"{_n(r.as_efetiva)} cm²/m"
                                                  + (" (escolhida)" if r.armadura_fixa else " (automática)")),
                                      ("s máximo", f"{_n(r.s_max * 100, 0)} cm")])
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("esforcosResistentes")
        self.tabela.setHorizontalHeaderLabels(["ø (mm)", "c/ (cm)", "As (cm²/m)", f"MRd ({um}/m)"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.resistentes = fx.esforcos_resistentes(r.h, r.d, fck, fyk, bitolas, positivo=not r.negativo)
        self.tabela.setRowCount(len(self.resistentes))
        for i, (b, s, a, mrd) in enumerate(self.resistentes):
            resiste = mrd >= r.md - 1e-9 and a >= r.as_ - 1e-9 and s <= r.s_max + 1e-9
            adotada = abs(b - r.bitola) < 1e-9 and abs(s - r.espacamento) < 1e-9
            for j, t in enumerate((f"{b:g}", _n(s * 100, 1), _n(a), _n(sinal * _m(mrd), 2))):
                it = QTableWidgetItem(t)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if adotada:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                if not resiste:
                    it.setForeground(QColor("#9AA3AD"))
                self.tabela.setItem(i, j, it)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.cellDoubleClicked.connect(lambda i, _j: self.usar(i))
        adot = next((i for i, (b, s, _a, _m) in enumerate(self.resistentes)
                     if abs(b - r.bitola) < 1e-9 and abs(s - r.espacamento) < 1e-9), None)
        if adot is not None:                           # abre na linha adotada
            self.tabela.selectRow(adot)
            self.tabela.scrollToItem(self.tabela.item(adot, 0), QTableWidget.ScrollHint.PositionAtCenter)
        resist = QGroupBox("Esforços resistentes (em cinza: não atende Md, As necessária ou s máximo; negrito: "
                           "adotada)")
        lr = QVBoxLayout(resist)
        lr.addWidget(self.tabela)
        self.botao_usar = QPushButton("Usar")
        self.botao_usar.setObjectName("usarArmadura")
        self.botao_usar.setToolTip("Adota na faixa a bitola e o espaçamento da linha escolhida (duplo clique também)")
        self.botao_usar.clicked.connect(lambda: self.usar(self.tabela.currentRow()))
        self.aviso = QLabel("")
        self.aviso.setObjectName("avisoUsar")
        self.aviso.setStyleSheet("color: #C0392B")
        self.aviso.setWordWrap(True)
        lu = QHBoxLayout()
        lu.addWidget(self.aviso, 1)
        lu.addWidget(self.botao_usar)
        lr.addLayout(lu)
        col1, col2 = QVBoxLayout(), QVBoxLayout()
        col1.addWidget(elemento)
        col1.addWidget(secao)
        col1.addStretch(1)
        col2.addWidget(esforcos)
        col2.addWidget(armadura)
        col2.addStretch(1)
        linha = QHBoxLayout()
        linha.addLayout(col1)
        linha.addLayout(col2)
        linha.addWidget(resist, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        col.addLayout(linha, 1)
        nota = QLabel("Dados da faixa escolhida e os momentos que ela resiste com cada bitola e espaçamento da lista "
                      "de bitolas dos critérios (NBR 6118:2023 17.2). «Usar» troca a armadura da faixa pela linha "
                      "escolhida; «Restaurar» na janela volta às automáticas.")
        nota.setWordWrap(True)
        col.addWidget(nota)
        col.addWidget(botoes)
        self.resize(1250, 520)

    def usar(self, linha: int) -> None:
        if not 0 <= linha < len(self.resistentes):
            self.aviso.setText("Escolha uma linha da tabela.")
            return
        b, s, _a, _m = self.resistentes[linha]
        self.armaduraEscolhida.emit(self.faixa, b, s)


class JanelaFaixas(QWidget):
    """Faixas de esforços das lajes do pavimento, sobre a planta."""

    def __init__(self, projeto, edificio, pavimento_id: str | None = None, proc=None, parent=None, executar=None):
        super().__init__(parent, Qt.WindowType.Window)
        self._executar = executar
        self.setObjectName("janelaFaixas")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Estructo • Faixas de esforços das lajes • {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self._proc = {}          # pavimento → grelha resolvida
        self._lajes = {}         # pavimento → ProcessamentoLajes
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("pavimentoFaixas")
        for pav in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            if pav.lajes:
                self.pavimento.addItem(pav.nome, pav.id)
        if pavimento_id:
            self.pavimento.setCurrentIndex(max(0, self.pavimento.findData(pavimento_id)))
            if proc is not None:
                self._proc[pavimento_id] = proc
        self.tipo, self.direcao = QButtonGroup(self), QButtonGroup(self)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Pavimento"))
        topo.addWidget(self.pavimento)
        topo.addSpacing(16)
        for grupo, opcoes in ((self.tipo, (("Momentos positivos", pf.POSITIVOS), ("Momentos negativos", pf.NEGATIVOS))),
                              (self.direcao, (("→ barras em x", "x"), ("↑ barras em y", "y")))):
            for i, (rotulo, chave) in enumerate(opcoes):
                b = QPushButton(rotulo)
                b.setCheckable(True)
                b.setChecked(i == 0)
                b.setProperty("chave", chave)
                grupo.addButton(b)
                topo.addWidget(b)
            topo.addSpacing(12)
        self.botoes_edicao = {}
        for rotulo, nome, acao in (("Explodir", "explodirFaixa", self.explodir), ("Juntar", "juntarFaixas", self.juntar),
                                   ("Cortar", "cortarFaixa", self.iniciar_corte),
                                   ("Restaurar automáticas", "restaurarFaixas", self.restaurar)):
            b = QPushButton(rotulo)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            topo.addWidget(b)
            self.botoes_edicao[nome] = b
        topo.addStretch(1)
        self.area = PlantaFaixas()
        self.rodape = QLabel("Clique escolhe a faixa (Shift soma); grips nas bordas mudam comprimento e largura; botão "
                             f"direito: propriedades. M em {_um()}/m, As em cm²/m, B100 = por metro de largura, d e "
                             "cotas em cm. Verde: faixa do processamento; azul: faixa editada.")
        col = QVBoxLayout(self)
        col.addLayout(topo)
        col.addWidget(self.area, 1)
        col.addWidget(self.rodape)
        self.pavimento.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.tipo.buttonClicked.connect(lambda _b: self.redesenhar())
        self.direcao.buttonClicked.connect(lambda _b: self.redesenhar())
        self.area.faixaPedida.connect(self.propriedades)
        self.area.cortePedido.connect(self.cortar)
        self.area.gripSolto.connect(self.esticar)
        self.area.selecaoMudou.connect(self._botoes)
        self._historico = None
        for tecla, acao in ((QKeySequence.StandardKey.Undo, self.desfazer), (QKeySequence.StandardKey.Redo, self.refazer),
                            (QKeySequence(Qt.Key.Key_Escape), self.cancelar)):
            QShortcut(tecla, self, activated=acao)
        self.dialogo = None
        self.resize(1500, 950)
        self.redesenhar()

    def _pav(self):
        pid = self.pavimento.currentData()
        return next((p for p in self.edificio.pavimentos if p.id == pid), None)

    def processamento(self):
        from estructo.lajes import processamento as lp
        from estructo.vigas import processamento as vp
        pid = self.pavimento.currentData()
        if pid not in self._lajes:
            if pid not in self._proc:      # RR.10: a do último global, com o modelo igual; senão resolve
                from estructo_ui import resultado_do_global as rg
                self._proc[pid] = (rg.grelha_do_global(self.projeto, self.edificio, pid, self)
                                   or vp.resolver_grelha(self.projeto, self.edificio, pid))
            self._lajes[pid] = lp.processar_pavimento(self.projeto, self.edificio, pid, proc=self._proc[pid])
        return self._lajes[pid]

    def escolher(self, tipo: str, direcao: str) -> None:
        for grupo, chave in ((self.tipo, tipo), (self.direcao, direcao)):
            for b in grupo.buttons():
                b.setChecked(b.property("chave") == chave)
        self.redesenhar()

    def redesenhar(self) -> None:
        from estructo.lajes import processamento as lp
        pav = self._pav()
        if pav is None:
            return
        res = self.processamento()
        malha = float(lp._crit(self.projeto, self.edificio, "grelha_espacamento_macica", pav.id))
        self.area.cena = pf.cena(self.edificio, pav, res, self.tipo.checkedButton().property("chave"),
                                 self.direcao.checkedButton().property("chave"), malha)
        self.area.selecionadas, self.area.modo = [], ""
        self._botoes()
        self.area.update()

    # --- edição (comandos de domínio)
    def _botoes(self) -> None:
        n = len(self.area.selecionadas)
        self.botoes_edicao["explodirFaixa"].setEnabled(n == 1)
        self.botoes_edicao["cortarFaixa"].setEnabled(n == 1)
        self.botoes_edicao["juntarFaixas"].setEnabled(n >= 2)
        self.botoes_edicao["restaurarFaixas"].setEnabled(n >= 1 and any(r.editada for r in self.area.selecionadas))

    def _executar_dif(self, dif) -> bool:
        """Pela janela principal (pilha de desfazer do projeto) quando há; senão por um histórico desta janela."""
        from estructo.modelo.comandos import ComandoRecusado, Historico
        if self._executar is None:
            w = self.parent()
            while w is not None and not hasattr(w, "_executar_dominio"):
                w = w.parent()
            if w is not None:
                self._executar = w._executar_dominio
        try:
            if self._executar is not None:
                ok = self._executar(dif)
            else:
                if self._historico is None:
                    self._historico = Historico(self.projeto)
                self._historico.executar(dif)
                ok = True
        except ComandoRecusado as recusa:
            self.rodape.setText(f"Não foi possível: {recusa}")
            return False
        if ok is not False:
            self.rodape.setText(dif.descricao)
        self.redesenhar()
        return ok is not False

    def _laje(self, r):
        return next(la for la in self._pav().lajes if la.id == r.laje_id)

    def _aplicar(self, r, operacao, descricao: str) -> bool:
        from estructo.lajes import edicao_faixas as ef
        try:
            edicoes = operacao()
        except ef.EdicaoRecusada as recusa:
            self.rodape.setText(f"Não foi possível: {recusa}")
            return False
        return self._executar_dif(ef.comando(self.edificio, self._laje(r), r.chave, edicoes, descricao))

    def explodir(self) -> bool:
        from estructo.lajes import edicao_faixas as ef
        if len(self.area.selecionadas) != 1:
            return False
        r = self.area.selecionadas[0]
        return self._aplicar(r, lambda: ef.explodir(self.area.cena.faixas, r), f"Explodir faixa de {r.lajes[0]}")

    def juntar(self) -> bool:
        from estructo.lajes import edicao_faixas as ef
        sel = list(self.area.selecionadas)
        if len(sel) < 2:
            return False
        return self._aplicar(sel[0], lambda: ef.juntar(self.area.cena.faixas, sel), f"Juntar {len(sel)} faixas")

    def iniciar_corte(self) -> None:
        if len(self.area.selecionadas) == 1:
            self.area.modo = "cortar"
            self.rodape.setText("Cortar: clique na faixa onde cortar (Esc cancela)")

    def cortar(self, r, t: float) -> bool:
        from estructo.lajes import edicao_faixas as ef
        self.area.modo = ""
        return self._aplicar(r, lambda: ef.cortar(self.area.cena.faixas, r, round(t, 2)),
                             f"Cortar faixa de {r.lajes[0]}")

    def esticar(self, r, borda: str, valor: float) -> bool:
        from estructo.lajes import edicao_faixas as ef
        return self._aplicar(r, lambda: ef.esticar(self.area.cena.faixas, r, borda, valor),
                             f"Grip da faixa de {r.lajes[0]}")

    def usar(self, r, bitola: float, s: float) -> bool:
        """Fixa ø`bitola` c/`s` na faixa `r` (botão «Usar» das propriedades)."""
        from estructo.lajes import edicao_faixas as ef
        return self._aplicar(r, lambda: ef.usar(self.area.cena.faixas, r, bitola, s),
                             f"Armadura ø{bitola:g} c/{s * 100:.1f} na faixa de {r.lajes[0]}")

    def _usar_do_dialogo(self, r, bitola: float, s: float) -> None:
        from estructo.lajes import edicao_faixas as ef
        try:
            regs = ef.usar(self.area.cena.faixas, r, bitola, s)
        except ef.EdicaoRecusada as erro:
            self.dialogo.aviso.setText(str(erro))
            return
        self._executar_dif(ef.comando(self.edificio, self._laje(r), r.chave, regs,
                                      f"Armadura ø{bitola:g} c/{s * 100:.1f} na faixa de {r.lajes[0]}"))
        nova = next((x for x in self.area.cena.faixas if x.chave == r.chave and x.laje_id == r.laje_id
                     and x.armadura_fixa and abs(x.bitola - bitola) < 1e-9 and abs(x.espacamento - s) < 1e-6), None)
        self.dialogo.close()
        if nova is not None:
            self.propriedades(nova)

    def restaurar(self) -> bool:
        from estructo.lajes import edicao_faixas as ef
        sel = [r for r in self.area.selecionadas if r.editada]
        if not sel:
            return False
        r = sel[0]
        return self._executar_dif(ef.comando(self.edificio, self._laje(r), r.chave, None,
                                             f"Restaurar as faixas automáticas de {r.lajes[0]}"))

    def cancelar(self) -> None:
        self.area.modo = ""
        self.area._arrasto = None
        self.area.update()

    def desfazer(self) -> None:
        if self._historico is not None and self._historico.pode_desfazer:
            self._historico.desfazer()
            self.redesenhar()

    def refazer(self) -> None:
        if self._historico is not None and self._historico.pode_refazer:
            self._historico.refazer()
            self.redesenhar()

    def propriedades(self, r) -> DialogoPropriedadesFaixa:
        from estructo.lajes import processamento as lp
        pav = self._pav()
        par = lp.parametros(self.projeto, self.edificio, pav)
        self.dialogo = DialogoPropriedadesFaixa(r, par.fck, par.fyk, par.bitolas, self)
        self.dialogo.armaduraEscolhida.connect(self._usar_do_dialogo)
        self.dialogo.show()
        return self.dialogo
