"""Q.2b2/Q.2b4: lançar o bloco sobre estacas na planta, sob um ou vários pilares (Modelagem › Fundação).

Fluxo pedido pelo Eng. Rodrigo (13/11/2026): o botão abre esta janela com as dimensões do bloco (número de estacas e
arranjo do catálogo `fundacoes.blocos.arranjos`, diâmetro, espaçamento entre eixos, folga de borda e altura, automática
pela D-211 ou informada); "Aplicar" fecha a janela e a barra de comando pede o pilar ou os pilares (caixa de seleção ou
Shift soma); Enter ou o botão direito confirmam e o bloco é inserido. O bloco é montado pelo domínio
(`modelo.blocos.bloco_sob_pilares`) e entra no modelo pelo comando `criar`, com desfazer. A tela não calcula.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout,
    QWidget)

from estructo.fundacoes.blocos import arranjos as ar
from estructo_ui.tema import CORES


def _m(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


class PreviaBloco(QWidget):
    """Prévia em planta do bloco da janela (pedido do Eng. Rodrigo, 13/11/2026): contorno, estacas numeradas, centro
    (que vai ao centro dos pilares) e as medidas do contorno e do espaçamento. A geometria vem do catálogo de arranjos
    (`arranjos.coordenadas` e `arranjos.contorno`, os mesmos do lançamento); a tela só desenha."""

    MARGEM = 52

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.estacas: list[tuple[float, float]] = []
        self.contorno: list[tuple[float, float]] = []
        self.diametro = 0.0
        self.espacamento = 0.0
        self.setMinimumSize(280, 280)

    def mostrar(self, arranjo, diametro: float, fator: float, folga: float) -> None:
        self.estacas = [tuple(q) for q in arranjo.coordenadas(diametro, fator)]
        self.contorno = [tuple(q) for q in ar.contorno(self.estacas, diametro, folga)]
        self.diametro, self.espacamento = diametro, fator * diametro
        self.update()

    def medidas(self) -> tuple[float, float]:
        """Dimensões do retângulo que envolve o contorno, em x e em y (m)."""
        xs, ys = [q[0] for q in self.contorno], [q[1] for q in self.contorno]
        return max(xs) - min(xs), max(ys) - min(ys)

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if not self.contorno:
            return
        xs, ys = [q[0] for q in self.contorno], [q[1] for q in self.contorno]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        m = self.MARGEM
        esc = min((self.width() - 2 * m) / max(x1 - x0, 1e-6), (self.height() - 2 * m) / max(y1 - y0, 1e-6))
        cx, cy = self.width() / 2, self.height() / 2
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2

        def T(x, y):
            return QPointF(cx + (x - xm) * esc, cy - (y - ym) * esc)
        texto = QColor(CORES.texto)
        pintor.setPen(QPen(texto, 1.6))
        pintor.setBrush(QColor(236, 238, 241))
        pintor.drawPolygon(QPolygonF([T(x, y) for x, y in self.contorno]))
        r = self.diametro / 2 * esc
        for i, (x, y) in enumerate(self.estacas, 1):
            c = T(x, y)
            pintor.setPen(QPen(texto, 1.2, Qt.PenStyle.DashLine))
            pintor.setBrush(QColor(210, 200, 180, 120))
            pintor.drawEllipse(c, r, r)
            pintor.setPen(texto)
            pintor.drawText(QRectF(c.x() - 20, c.y() - 9, 40, 18), Qt.AlignmentFlag.AlignCenter, f"E{i}")
        o = T(0.0, 0.0)                                  # centro: vai ao centro dos pilares
        pintor.setPen(QPen(QColor(CORES.texto_secundario), 1))
        pintor.drawLine(o + QPointF(-8, 0), o + QPointF(8, 0))
        pintor.drawLine(o + QPointF(0, -8), o + QPointF(0, 8))
        cor_cota = QColor(CORES.texto_secundario)
        # cotas em cadeia (pedido do Eng. Rodrigo, 13/11/2026): borda → eixo da estaca → eixo → … → borda, em x
        # embaixo e em y à esquerda; por fora, a dimensão total
        for valores, eixo in ((self.cadeia_x(), "x"), (self.cadeia_y(), "y")):
            for nivel, cadeia in ((1, valores), (2, [valores[0], valores[-1]])):
                for k in range(len(cadeia) - 1):
                    u, v = cadeia[k], cadeia[k + 1]
                    if v - u < 1e-6:
                        continue
                    if eixo == "x":
                        p, q = T(u, y0) + QPointF(0, 14 * nivel), T(v, y0) + QPointF(0, 14 * nivel)
                    else:
                        p, q = T(x0, u) - QPointF(14 * nivel, 0), T(x0, v) - QPointF(14 * nivel, 0)
                    pintor.setPen(QPen(cor_cota, 0.6))                  # linhas de chamada
                    for ponto, base in ((p, T(u, y0) if eixo == "x" else T(x0, u)),
                                        (q, T(v, y0) if eixo == "x" else T(x0, v))):
                        pintor.drawLine(base + (ponto - base) * (3 / max((ponto - base).manhattanLength(), 1)), ponto)
                    self._cota(pintor, p, q, _m(v - u), eixo, cor_cota)
        if len(self.estacas) > 1:
            pintor.setPen(cor_cota)
            pintor.drawText(QRectF(6, 4, self.width() - 12, 18), Qt.AlignmentFlag.AlignLeft,
                            f"Espaçamento entre eixos {_m(self.espacamento)} m")

    def _cota(self, pintor: QPainter, p: QPointF, q: QPointF, texto: str, eixo: str, cor: QColor) -> None:
        pintor.setPen(QPen(cor, 1))
        pintor.drawLine(p, q)
        for ponto in (p, q):                              # traço de chamada inclinado, como nas cotas do escritório
            pintor.drawLine(ponto + QPointF(-3, 3), ponto + QPointF(3, -3))
        meio = (p + q) / 2
        pintor.save()
        if eixo == "x":
            pintor.translate(meio.x(), meio.y())
        else:
            pintor.translate(meio.x(), meio.y())
            pintor.rotate(-90)
        pintor.drawText(QRectF(-40, -15, 80, 14), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, texto)
        pintor.restore()

    def cadeia_x(self) -> list[float]:
        """Pontos da cota em cadeia em x: borda, eixos distintos das estacas, borda (m, crescentes)."""
        return self._cadeia(0)

    def cadeia_y(self) -> list[float]:
        return self._cadeia(1)

    def _cadeia(self, k: int) -> list[float]:
        borda = [q[k] for q in self.contorno]
        eixos: list[float] = []
        for v in sorted(q[k] for q in self.estacas):
            if not eixos or v - eixos[-1] > 1e-6:
                eixos.append(v)
        return [min(borda)] + eixos + [max(borda)]


def _campo(minimo: float, maximo: float, valor: float, sufixo: str, passo: float = 0.05) -> QDoubleSpinBox:
    campo = QDoubleSpinBox()
    campo.setRange(minimo, maximo)
    campo.setDecimals(2)
    campo.setSingleStep(passo)
    campo.setValue(valor)
    campo.setSuffix(sufixo)
    return campo


class DialogoBloco(QDialog):
    """Dimensões do bloco antes de escolher os pilares. `criterios`: os `ParametrosBlocos` efetivos do projeto, que
    dão o espaçamento e a folga iniciais; `anteriores`: os `valores()` do último lançamento (a janela os repete)."""

    TIPOS = (("bloco", "Bloco sobre estacas"), ("sapata", "Sapata associada"))

    def __init__(self, criterios=None, anteriores: dict | None = None, parent: QWidget | None = None,
                 pilares: tuple[str, ...] = (), editar: str = "") -> None:
        super().__init__(parent)
        from estructo.fundacoes.blocos.criterios import parametros
        crit = parametros() if criterios is None else criterios
        v = dict(anteriores or {})
        self.setWindowTitle("Bloco sobre estacas")
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.tipo = None
        if editar:                                       # Q.2b3: dois cliques num bloco lançado
            self.setWindowTitle(f"Editar bloco {editar}")
        if pilares:                                      # "Associar pilares" ou edição: os pilares já foram escolhidos
            rotulo = QLabel(", ".join(pilares))
            rotulo.setWordWrap(True)
            form.addRow("Pilares", rotulo)
        if pilares and not editar:
            self.tipo = QComboBox()
            for chave, nome in self.TIPOS:
                self.tipo.addItem(nome, chave)
            self.tipo.setItemData(1, "Abre a janela da sapata associada (P.6i2)", Qt.ItemDataRole.ToolTipRole)
            # P.6i2: escolher a sapata fecha esta janela, e a da sapata associada abre com os mesmos pilares
            self.tipo.currentIndexChanged.connect(lambda _i: self.tipo.currentData() == "sapata" and self.accept())
            form.addRow("Fundação", self.tipo)
        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(f"{n} estaca{'s' if n > 1 else ''}", n)
        self.n.setCurrentIndex(max(self.n.findData(v.get("n", 4)), 0))
        self.arranjo = QComboBox()
        self.n.currentIndexChanged.connect(self._arranjos)
        self._arranjos()
        self.arranjo.setCurrentIndex(max(self.arranjo.findText(v.get("arranjo", "")), 0))
        self.diametro = _campo(0.15, 3.0, v.get("diametro", 0.40), " m")
        self.espacamento = _campo(1.0, 10.0, v.get("espacamento", crit.espacamento_min_d), " × D", 0.1)
        self.espacamento.setToolTip("Distância entre eixos de estacas vizinhas, em diâmetros (critério de Blocos)")
        self.folga = _campo(0.0, 2.0, v.get("folga", crit.folga_borda), " m")
        self.folga.setToolTip("Da face da estaca à face do bloco (critério de Blocos)")
        self.altura_auto = QCheckBox("Altura automática (bloco rígido, D-211)")
        self.altura_auto.setChecked(v.get("altura") is None)
        self.altura = _campo(0.30, 5.0, v.get("altura") or 0.80, " m")
        self.altura.setEnabled(not self.altura_auto.isChecked())
        self.altura_auto.toggled.connect(lambda auto: self.altura.setEnabled(not auto))
        form.addRow("Estacas", self.n)
        form.addRow("Arranjo", self.arranjo)
        form.addRow("Diâmetro", self.diametro)
        form.addRow("Espaçamento", self.espacamento)
        form.addRow("Folga de borda", self.folga)
        form.addRow(self.altura_auto)
        form.addRow("Altura", self.altura)
        linha = QHBoxLayout()
        linha.addLayout(form)
        self.previa = PreviaBloco()
        linha.addWidget(self.previa, 1)
        col.addLayout(linha)
        for sinal in (self.arranjo.currentIndexChanged, self.diametro.valueChanged, self.espacamento.valueChanged,
                      self.folga.valueChanged):
            sinal.connect(self._atualizar_previa)
        self._atualizar_previa()
        nota = QLabel("Ao aplicar, o bloco muda no lugar (posição e ângulo ficam); Ctrl+Z desfaz." if editar else
                      "Ao aplicar, o bloco é inserido sob os pilares, com origem no centro deles." if pilares else
                      "Ao aplicar, selecione na planta o pilar ou os pilares do bloco (caixa ou Shift soma) e tecle "
                      "Enter ou o botão direito. Origem no centro dos pilares.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def _arranjos(self) -> None:
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)

    def _atualizar_previa(self, *_args) -> None:
        arranjo = self.arranjo.currentData()
        if arranjo is not None:
            self.previa.mostrar(arranjo, self.diametro.value(), self.espacamento.value(), self.folga.value())

    def valores(self) -> dict:
        """As escolhas da janela (serializáveis: o arranjo vai pelo nome), guardadas para o próximo lançamento."""
        return {"n": self.n.currentData(), "arranjo": self.arranjo.currentText(), "diametro": self.diametro.value(),
                "espacamento": self.espacamento.value(), "folga": self.folga.value(),
                "altura": None if self.altura_auto.isChecked() else self.altura.value()}


def montar_bloco(valores: dict, edificio, pavimento_id: str, ids_pilares, nome: str, criterios=None, **lugar):
    """Bloco do domínio com as escolhas da janela sob os pilares escolhidos na planta (ValueError com o motivo se não
    der)."""
    from estructo.modelo.blocos import bloco_sob_pilares
    arranjo = next((a for a in ar.CATALOGO[valores["n"]] if a.nome == valores["arranjo"]), ar.CATALOGO[valores["n"]][0])
    return bloco_sob_pilares(edificio, pavimento_id, list(ids_pilares), arranjo, valores["diametro"], nome=nome,
                             altura=valores["altura"], fator=valores["espacamento"], folga=valores["folga"],
                             criterios=criterios, **lugar)
