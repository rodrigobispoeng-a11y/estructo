"""Faixas de esforços das lajes sobre a planta do pavimento, como o editor de lajes do TQS (fatia 4 de lajes,
22/11/2026; pedidos do Eng. Rodrigo: «faixas como o TQS», «a edição da faixa deve ser sobre a planta do pavimento
correspondente» e a janela de propriedades da faixa com os esforços resistentes).

Planta com vigas (contorno branco) e pilares (contorno vermelho), faixas em magenta com o rótulo do TQS em verde
(«M A B100 d ø c/s»), cota da largura da faixa nos positivos e do alcance do negativo de cada lado da viga.
Momentos positivos ou negativos (M+ / M−) e direção das barras (→ / ↑), como os botões do TQS. Clique com o botão
direito numa faixa: propriedades. O dado vem de `estructo.lajes.planta_faixas` (sem Qt); esta tela só pinta.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.lajes import faixas as fx
from estructo.lajes import planta_faixas as pf

FUNDO, BRANCO, VERMELHO = QColor("#000000"), QColor("#FFFFFF"), QColor("#FF3030")
MAGENTA, VERDE, AMARELO = QColor("#FF00FF"), QColor("#00FF3C"), QColor("#F2D95A")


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

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("plantaFaixas")
        self.setMinimumSize(300, 300)
        self.cena: pf.CenaFaixas | None = None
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
        pt.setPen(QPen(MAGENTA, 1.6 if r.zona != "demais" else 1.0))
        pt.drawRect(ret)
        pt.setPen(QPen(MAGENTA, 0.8))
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
        pt.setPen(VERDE)
        f = QFont("Romans", 8)
        f.setStyleHint(QFont.StyleHint.SansSerif)
        pt.setFont(f)
        pt.drawText(QRectF(-260, -9, 520, 18), Qt.AlignmentFlag.AlignCenter, texto_da_faixa(r))
        pt.restore()

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if self.cena is None or self._t is None or e.button() != Qt.MouseButton.RightButton:
            return
        r = pf.faixa_no_ponto(self.cena, *self._planta(e.position()))
        if r is not None:
            self.faixaPedida.emit(r)


class DialogoPropriedadesFaixa(QDialog):
    """Propriedades da faixa de esforços (modelo da janela do TQS): elemento, seção, esforços, armadura e a lista
    de esforços resistentes por bitola e espaçamento, com as que resistem ao Md em destaque."""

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
                "negativo": "negativo"}[r.zona]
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
            ("Momento ponderado", "sim (M̄ das faixas, D-444)" if r.zona == "demais" else "não (pico)"),
            ("Pico da grelha", f"{_n(sinal * _m(pk.m), 3)} {um}/m" if pk else "—"),
            ("Barra / ponto", f"{pk.barra_id} ({_n(pk.ponto[0])}; {_n(pk.ponto[1])}) m" if pk else "—"),
            ("Combinação", r.combinacao or "—")])
        armadura = grupo("Armadura", [("As calculada", f"{_n(r.as_calc)} cm²/m"),
                                      ("As mínima", f"{_n(r.as_min)} cm²/m"),
                                      ("Regra da mínima", r.regra_min),
                                      ("As necessária", f"{_n(r.as_)} cm²/m"),
                                      ("Adotada", f"ø{r.bitola:g} c/{_n(r.espacamento * 100, 1)}: "
                                                  f"{_n(r.as_efetiva)} cm²/m"),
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
        resist = QGroupBox("Esforços resistentes (em cinza: não atende Md, As necessária ou s máximo; negrito: "
                           "adotada)")
        QVBoxLayout(resist).addWidget(self.tabela)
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
                      "de bitolas dos critérios (NBR 6118:2023 17.2). Trocar a armadura pela lista fica para a "
                      "próxima etapa.")
        nota.setWordWrap(True)
        col.addWidget(nota)
        col.addWidget(botoes)
        self.resize(1250, 520)


class JanelaFaixas(QWidget):
    """Faixas de esforços das lajes do pavimento, sobre a planta."""

    def __init__(self, projeto, edificio, pavimento_id: str | None = None, proc=None, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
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
        topo.addStretch(1)
        self.area = PlantaFaixas()
        self.rodape = QLabel("Botão direito numa faixa: propriedades. M em "
                             f"{_um()}/m, As em cm²/m, B100 = por metro de largura, d em cm, cotas em cm.")
        col = QVBoxLayout(self)
        col.addLayout(topo)
        col.addWidget(self.area, 1)
        col.addWidget(self.rodape)
        self.pavimento.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.tipo.buttonClicked.connect(lambda _b: self.redesenhar())
        self.direcao.buttonClicked.connect(lambda _b: self.redesenhar())
        self.area.faixaPedida.connect(self.propriedades)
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
            if pid not in self._proc:
                self._proc[pid] = vp.resolver_grelha(self.projeto, self.edificio, pid)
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
        self.area.update()

    def propriedades(self, r) -> DialogoPropriedadesFaixa:
        from estructo.lajes import processamento as lp
        pav = self._pav()
        par = lp.parametros(self.projeto, self.edificio, pav)
        self.dialogo = DialogoPropriedadesFaixa(r, par.fck, par.fyk, par.bitolas, self)
        self.dialogo.show()
        return self.dialogo
