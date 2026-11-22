"""Janela «Editar ferro» do duplo clique no ferro (pedido do Eng. Rodrigo, 22/11/2026): o desenho real da barra na tela,
com a medida de cada trecho e as dobras, a bitola numa lista e o comprimento de cada trecho editável. A prévia se refaz
a cada campo; OK devolve os campos do comando `comandos_documento.editar_forma_ferro` (um desfazer só).

As contas (medidas externas, ganchos pela norma) são de `estructo.desenho.forma_ferro`; aqui só a tela. Cores da tela
dos editores (`desenho/cores_tela`, lição 22): fundo preto, ferro ciano, cotas verdes, textos dos ferros amarelos.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import forma_ferro as ff
from estructo.desenho.ferros import BITOLAS, texto_bitola

LOCAL_BR = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
FUNDO, FERRO, COTA, TEXTO = QColor("#000000"), QColor("#00FFFF"), QColor("#00FF00"), QColor("#FFFF00")


def _br(v: float, casas: int = 0) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


class DesenhoFerro(QWidget):
    """A barra em escala, centrada, com a cota de cada trecho por fora da dobra e o ângulo de cada dobra. Tamanho
    mínimo fixo: o desenho nunca dita o tamanho do layout (lição 23)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("desenhoFormaFerro")
        self.setMinimumSize(520, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.ferro = None
        self.titulo = ""

    def mostrar(self, ferro, titulo: str) -> None:
        self.ferro, self.titulo = ferro, titulo
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), FUNDO)
        f = self.ferro
        if f is None or len(f.pontos) < 2:
            return
        k = getattr(f, "ampliacao", 1.0) or 1.0
        pts = [(x / k, y / k) for x, y in f.pontos]
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        larg, alt = max(max(xs) - min(xs), 1e-3), max(max(ys) - min(ys), 1e-3)
        margem = 70.0
        area = QRectF(margem, margem + 20, self.width() - 2 * margem, self.height() - 2 * margem - 20)
        esc = min(area.width() / larg, area.height() / alt)
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

        def tela(q):
            return QPointF(area.center().x() + (q[0] - cx) * esc, area.center().y() - (q[1] - cy) * esc)
        # a barra: eixo com as dobras no raio real (arco tangente aos dois trechos), espessura da bitola na escala
        try:
            r = br.raio_eixo(fd.barra_de(f)) / k
        except ValueError:
            r = 0.0
        caminho = _caminho_com_dobras([tela(q) for q in pts], r * esc, f.fechada)
        pena = QPen(FERRO, max(2.0, f.bitola / 1000.0 * esc))
        pena.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pena)
        p.drawPath(caminho)
        # cotas: a medida externa de cada trecho, do lado de fora da forma
        fonte = QFont(self.font())
        fonte.setPointSizeF(10.0)
        p.setFont(fonte)
        centro = QPointF(area.center())
        for t in ff.trechos(f):
            a, b = tela(pts[t.indice]), tela(pts[(t.indice + 1) % len(pts)])
            meio = (a + b) / 2
            dx, dy = b.x() - a.x(), b.y() - a.y()
            m = math.hypot(dx, dy) or 1.0
            n = QPointF(-dy / m, dx / m)
            if QPointF.dotProduct(n, meio - centro) < 0:
                n = -n
            pos = meio + n * 22
            p.setPen(COTA if not t.gancho else TEXTO)
            texto = _br(t.medida_cm) + (" (gancho)" if t.gancho else "")
            caixa = QRectF(pos.x() - 60, pos.y() - 10, 120, 20)
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
            p.setPen(QPen(COTA, 1))
            p.drawLine(a + n * 10, b + n * 10)
        # ângulos das dobras
        p.setPen(TEXTO)
        for t in ff.trechos(f):
            if t.angulo_fim is None or t.angulo_fim < 1:
                continue
            q = tela(pts[(t.indice + 1) % len(pts)])
            v = q - centro
            m = math.hypot(v.x(), v.y()) or 1.0
            pos = q - QPointF(v.x() / m, v.y() / m) * 22
            p.drawText(QRectF(pos.x() - 30, pos.y() - 9, 60, 18), Qt.AlignmentFlag.AlignCenter,
                       f"{_br(180 - t.angulo_fim)}°")
        fonte.setPointSizeF(12.0)
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(TEXTO)
        p.drawText(QRectF(10, 8, self.width() - 20, 24), Qt.AlignmentFlag.AlignLeft, self.titulo)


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


class JanelaFormaFerro(QDialog):
    """`ferro`: o `ferro_desenho.Ferro` do duplo clique. `valores()` devolve os campos para `editar_forma_ferro`."""

    def __init__(self, ferro, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaFormaFerro")
        self.setWindowTitle(f"Editar ferro N{ferro.marca}")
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
        form = QFormLayout()
        form.addRow("Aço", self.aco)
        form.addRow("Bitola", self.bitola)
        form.addRow("Posição (N)", self.marca)
        if ferro.faixa is not None:
            form.addRow("Espaçamento", self.espacamento)
        else:
            form.addRow("Quantidade", self.quantidade)
        caixa_barra = QGroupBox("Barra")
        caixa_barra.setLayout(form)
        # trechos
        grade = QGridLayout()
        grade.addWidget(QLabel("<b>Trecho</b>"), 0, 0)
        grade.addWidget(QLabel("<b>Medida externa</b>"), 0, 1)
        self.trechos: dict[int, QDoubleSpinBox] = {}
        for linha, t in enumerate(ff.trechos(ferro), start=1):
            s = QDoubleSpinBox()
            s.setObjectName(f"trechoFormaFerro{t.indice + 1}")
            s.setLocale(LOCAL_BR)
            s.setRange(1.0, 2000.0)
            s.setDecimals(1)
            s.setSuffix(" cm")
            s.setKeyboardTracking(False)
            s.setValue(round(t.medida_cm, 1))
            if t.gancho or ferro.fechada:
                s.setEnabled(False)
                s.setToolTip("Gancho: ponta mínima da norma (NBR 6118:2023, 9.4.2.3 e 9.4.6.1); muda com a bitola"
                             if t.gancho else "Estribo: os lados seguem o elemento; a bitola mantém as medidas externas")
            grade.addWidget(QLabel(f"{t.indice + 1}" + (" (gancho)" if t.gancho else "")), linha, 0)
            grade.addWidget(s, linha, 1)
            self.trechos[t.indice] = s
            s.valueChanged.connect(self._previa)
        caixa_trechos = QGroupBox("Trechos e dobras")
        caixa_trechos.setLayout(grade)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoFormaFerro")
        self.resumo.setWordWrap(True)
        self.erro = QLabel()
        self.erro.setObjectName("erroFormaFerro")
        self.erro.setWordWrap(True)
        self.erro.setStyleSheet("color:#C62828;")
        lado = QVBoxLayout()
        lado.addWidget(caixa_barra)
        lado.addWidget(caixa_trechos)
        lado.addWidget(self.resumo)
        lado.addWidget(self.erro)
        lado.addStretch(1)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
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
        self.bitola.currentIndexChanged.connect(self._previa)
        for w in (self.marca, self.quantidade):
            w.valueChanged.connect(self._previa)
        self.espacamento.valueChanged.connect(self._previa)
        self._previa()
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

    def medidas(self) -> dict[int, float]:
        """Só os trechos que o engenheiro mudou (comparados com a barra depois da troca de bitola)."""
        base = {t.indice: t.medida_cm for t in ff.trechos(self._com_barra())}
        return {i: s.value() for i, s in self.trechos.items()
                if s.isEnabled() and abs(s.value() - round(base[i], 1)) > 0.049}

    def _com_barra(self):
        return ff.com_barra(self.original, self.bitola.currentData(), self.aco.currentData())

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
        f = self.original
        if f.faixa is not None:
            esp = round(self.espacamento.value() / 100.0, 4)
            if abs(self.espacamento.value() - round(f.faixa[2] * 100, 1)) > 1e-9:    # só se o campo mudou
                v["faixa"] = [f.faixa[0], f.faixa[1], esp]
        elif self.quantidade.value() != f.quantidade:
            v["quantidade"] = self.quantidade.value()
        return v
