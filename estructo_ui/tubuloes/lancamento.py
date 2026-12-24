"""SE.6b1: janela de lançamento e edição do tubulão (Fundações › Tubulão). A tela não calcula: a geometria, a altura da base e as exigências
vêm de `fundacoes.tubuloes`."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from estructo.fundacoes import tubuloes as tb
from estructo.modelo import tubuloes as mt
from estructo.modelo.elementos import Tubulao
from estructo.unidades import formatar_numero
from estructo_ui.sapatas.lancamento import _campo
from estructo_ui.tema import CORES

CAMPOS = ("fuste", "base", "comprimento", "altura_base", "rodape", "desnivel_topo", "escavacao")


class CorteTubulao(QWidget):
    """O tubulão em corte, na proporção real, com as cotas; o fuste comprido sai interrompido."""

    MARGEM = 14
    FUSTE_VISTO = 1.6                    # altura desenhada do fuste ÷ diâmetro da base, no máximo

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.geometria: tb.Tubulao | None = None
        self.motivo = ""
        self.setMinimumSize(330, 380)

    def mostrar(self, geometria: tb.Tubulao | None, motivo: str = "") -> None:
        self.geometria, self.motivo = geometria, motivo
        self.update()

    def paintEvent(self, _evento) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        t = self.geometria
        if t is None:
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(self.rect().adjusted(12, 12, -12, -12), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.motivo)
            return
        linha = pintor.fontMetrics().height()
        fuste = min(t.comprimento - t.altura_base, self.FUSTE_VISTO * t.base)
        interrompido = fuste < t.comprimento - t.altura_base - 1e-9
        total = fuste + t.altura_base
        lado = 2 * linha + 18                                  # as cotas verticais, à direita; a do rodapé, à esquerda, pega metade disso
        topo, fundo = self.MARGEM + linha + 8, self.height() - self.MARGEM - linha - 8
        esc = min((self.width() - 2 * self.MARGEM - 1.5 * lado) / t.base, (fundo - topo) / total)
        cx, z0 = self.MARGEM + (self.width() - 2 * self.MARGEM - 0.5 * lado) / 2, (topo + fundo + total * esc) / 2

        def ponto(x: float, z: float) -> QPointF:
            return QPointF(cx + x * esc, z0 - z * esc)
        perfil = [(r, min(z, total)) for r, z in mt.perfil(t)]
        contorno = [ponto(r, z) for r, z in perfil] + [ponto(-r, z) for r, z in reversed(perfil)]
        caneta = QPen(QColor(CORES.texto), 1.6)
        pintor.setPen(caneta)
        pintor.setBrush(QColor(CORES.fundo_campo_somente_leitura))
        pintor.drawPolygon(QPolygonF(contorno))
        r, b = t.fuste / 2, t.base / 2
        if interrompido:
            meio, passo = z0 - (t.altura_base + 0.62 * fuste) * esc, 5.0
            pintor.fillRect(QRectF(cx - r * esc - 3, meio - passo, 2 * r * esc + 6, 2 * passo), QColor(CORES.fundo_vista))
            for y in (meio - passo, meio + passo):
                pintor.drawPolyline(QPolygonF([QPointF(cx - r * esc - 8, y), QPointF(cx - 5, y), QPointF(cx - 2, y - 5), QPointF(cx + 2, y + 5),
                                               QPointF(cx + 5, y), QPointF(cx + r * esc + 8, y)]))
        cor = QColor(CORES.texto_secundario)
        pintor.setPen(QPen(cor, 1))

        def horizontal(x: float, z: float, dy: float, texto: str) -> None:
            p, q = ponto(-x, z) + QPointF(0, dy), ponto(x, z) + QPointF(0, dy)
            pintor.drawLine(p, q)
            for e in (p, q):
                pintor.drawLine(e + QPointF(-3, 3), e + QPointF(3, -3))
            y = p.y() - linha - 1 if dy < 0 else p.y() + 2
            pintor.drawText(QRectF(cx - 100, y, 200, linha), Qt.AlignmentFlag.AlignCenter, texto)

        def vertical(za: float, zb: float, coluna: int, texto: str) -> None:
            """`coluna` −1: à esquerda da base."""
            x = cx + b * esc + 12 + coluna * (linha + 6) if coluna >= 0 else cx - b * esc - 12
            p, q = QPointF(x, z0 - za * esc), QPointF(x, z0 - zb * esc)
            pintor.drawLine(p, q)
            for e in (p, q):
                pintor.drawLine(e + QPointF(-3, 3), e + QPointF(3, -3))
            pintor.save()
            pintor.translate(x, (p.y() + q.y()) / 2)
            pintor.rotate(-90)
            pintor.drawText(QRectF(-100, 1 if coluna >= 0 else -linha - 1, 200, linha), Qt.AlignmentFlag.AlignCenter, texto)
            pintor.restore()
        horizontal(r, total, -8, f"Ø {formatar_numero(100 * t.fuste, 0)}")
        if t.alargado:
            horizontal(b, 0.0, 8, f"Ø {formatar_numero(100 * t.base, 0)}")
            vertical(0.0, t.altura_base, 0, formatar_numero(100 * t.altura_base, 0))
            if t.rodape > 0.0:
                vertical(0.0, t.rodape, -1, formatar_numero(100 * t.rodape, 0))
            pintor.drawText(QRectF(cx - 60, z0 - (t.rodape + t.altura_base) / 2 * esc - linha / 2, 120, linha), Qt.AlignmentFlag.AlignCenter,
                            f"β = {formatar_numero(t.beta, 1)}°")
        vertical(0.0, total, 1 if t.alargado else 0, formatar_numero(100 * t.comprimento, 0))


class DialogoTubulao(QDialog):
    """`anteriores`: os `valores()` do último lançamento, ou os campos do tubulão em `editar` (o nome dele)."""

    def __init__(self, anteriores: dict | None = None, parent: QWidget | None = None, editar: str = "") -> None:
        super().__init__(parent)
        padrao = Tubulao()
        v = {c: getattr(padrao, c) for c in CAMPOS} | dict(anteriores or {})
        if not anteriores:
            v["altura_base"] = tb.altura_da_base(v["fuste"], v["base"], v["rodape"])
        self.setWindowTitle(f"Tubulão {editar}" if editar else "Tubulão")
        self.fuste = _campo(min(0.50, v["fuste"]), max(5.0, v["fuste"]), v["fuste"])
        self.base = _campo(min(0.50, v["base"]), max(10.0, v["base"]), v["base"])
        self.comprimento = _campo(min(1.0, v["comprimento"]), max(60.0, v["comprimento"]), v["comprimento"], passo=0.50)
        self.comprimento.setToolTip("Do topo do fuste ao fundo da base")
        self.automatica = QCheckBox("A menor com β ≥ 60°")
        self.automatica.setChecked(abs(v["altura_base"] - tb.altura_da_base(v["fuste"], v["base"], v["rodape"])) < 1e-6)
        self.altura_base = _campo(min(0.10, v["altura_base"]), max(5.0, v["altura_base"]), v["altura_base"])
        self.altura_base.setToolTip("Do início do alargamento ao fundo, com o rodapé")
        self.rodape = _campo(min(0.0, v["rodape"]), max(1.0, v["rodape"]), v["rodape"])
        self.desnivel_topo = _campo(min(-20.0, v["desnivel_topo"]), max(50.0, v["desnivel_topo"]), v["desnivel_topo"])
        self.desnivel_topo.setToolTip("Do nível da planta ao topo do tubulão, positivo para baixo")
        self.escavacao = QComboBox()
        self.escavacao.addItems(mt.ESCAVACOES)
        self.escavacao.setCurrentText(v["escavacao"])
        form = QFormLayout()
        for rotulo, campo in (("Diâmetro do fuste", self.fuste), ("Diâmetro da base", self.base), ("Comprimento", self.comprimento),
                              ("Altura da base", self.automatica), ("", self.altura_base), ("Rodapé", self.rodape),
                              ("Topo abaixo da planta", self.desnivel_topo), ("Escavação", self.escavacao)):
            form.addRow(rotulo, campo)
        self.volume = QLabel()
        form.addRow("Volume", self.volume)
        self.avisos = QLabel()
        self.avisos.setTextFormat(Qt.TextFormat.RichText)
        self.avisos.setWordWrap(True)
        self.avisos.setMinimumWidth(270)
        esquerda = QVBoxLayout()
        esquerda.addLayout(form)
        esquerda.addWidget(self.avisos)
        esquerda.addStretch(1)
        self.corte = CorteTubulao()
        linha = QHBoxLayout()
        linha.addLayout(esquerda)
        linha.addWidget(self.corte, 1)
        nota = QLabel("Ao aplicar, a geometria muda e a posição fica (Ctrl+Z desfaz)." if editar else
                      "Ao aplicar, selecione o pilar na planta e tecle Enter ou o botão direito.")
        nota.setObjectName("textoSecundario")
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        coluna = QVBoxLayout(self)
        coluna.addLayout(linha)
        coluna.addWidget(nota)
        coluna.addWidget(self.botoes)
        for sinal in (self.fuste.valueChanged, self.base.valueChanged, self.comprimento.valueChanged, self.altura_base.valueChanged,
                      self.rodape.valueChanged, self.desnivel_topo.valueChanged, self.automatica.toggled, self.escavacao.currentIndexChanged):
            sinal.connect(self._atualizar)
        self._originais = {c: (getattr(self, c).value(), v[c]) for c in CAMPOS if c != "escavacao"}
        self._atualizar()

    def _atualizar(self, *_args) -> None:
        self.altura_base.setEnabled(not self.automatica.isChecked())
        if self.automatica.isChecked():
            self.altura_base.blockSignals(True)
            self.altura_base.setValue(tb.altura_da_base(self.fuste.value(), self.base.value(), self.rodape.value()))
            self.altura_base.blockSignals(False)
        v, t, motivo = self.valores(), None, ""
        try:
            t = tb.Tubulao(*(v[c] for c in ("fuste", "base", "comprimento", "altura_base", "rodape")))
        except ValueError as erro:
            motivo = str(erro)
        faltas = [f"{f.texto} ({f.referencia})" for f in
                  (tb.conferir(t, manual=v["escavacao"] == "Manual", cabeca=max(v["desnivel_topo"], 0.0)) if t else [])]
        notas = []
        if t and v["escavacao"] == "Manual":
            notas = ["a escavação manual pede encamisamento (NR-18)",
                     "a profundidade é contada da cota da planta; se o terreno for mais alto, some a diferença"]
        self.corte.mostrar(t, motivo)
        self.volume.setText(f"{formatar_numero(t.volume, 2)} m³" if t else "—")
        self.avisos.setText("<br>".join(f'<span style="color:{cor}">• {escape(x[0].upper() + x[1:])}.</span>'
                                        for textos, cor in ((faltas, CORES.vermelho), (notas, CORES.texto_secundario)) for x in textos))
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(t is not None)

    def valores(self) -> dict:
        """O campo que ninguém mudou devolve o valor do elemento, não o arredondado a 2 casas da tela."""
        campos = {}
        for c, (mostrado, original) in self._originais.items():
            valor = getattr(self, c).value()
            campos[c] = original if valor == mostrado else round(valor, 4)
        return campos | {"escavacao": self.escavacao.currentText()}
