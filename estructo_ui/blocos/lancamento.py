"""Q.2b2/Q.2b4: lançar o bloco sobre estacas na planta, sob um ou vários pilares (Modelagem › Fundação).

Fluxo pedido pelo Eng. Rodrigo (13/11/2026): o botão abre esta janela com as dimensões do bloco (número de estacas e
arranjo do catálogo `fundacoes.blocos.arranjos`, diâmetro, espaçamento entre eixos, folga de borda e altura, automática
pela D-211 ou informada); "Aplicar" fecha a janela e a barra de comando pede o pilar ou os pilares (caixa de seleção ou
Shift soma); Enter ou o botão direito confirmam e o bloco é inserido. O bloco é montado pelo domínio
(`modelo.blocos.bloco_sob_pilares`) e entra no modelo pelo comando `criar`, com desfazer. A tela não calcula.

Q.9j (bloco livre, D-483): «Livre» no fim da lista do número de estacas troca o arranjo e o espaçamento por uma
tabela com os eixos das estacas (x e y em m, em relação ao centro dos pilares) e pela forma do contorno (poligonal
pela envoltória das estacas ou retangular). Ao passar de um arranjo do catálogo para «Livre» com a tabela vazia, ela
começa com as posições do arranjo que estava na janela, para só mover as estacas. Posições recusadas pelo domínio
(`arranjos.problemas_livre`) aparecem em vermelho embaixo da prévia e bloqueiam o «Aplicar».
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import arranjos as ar
from estructo_ui.sapatas.lancamento import _campo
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
        self.livre = False
        self.setMinimumSize(280, 280)

    def mostrar(self, arranjo, diametro: float, fator: float, folga: float) -> None:
        self.estacas = [tuple(q) for q in arranjo.coordenadas(diametro, fator)]
        self.livre = arranjo.tipo == ar.LIVRE
        if arranjo.tipo == ar.LIVRE:                 # Q.9j: o contorno da D-483 (o mesmo do lançamento)
            self.contorno = ([tuple(q) for q in ar.contorno_livre(self.estacas, diametro, folga, arranjo.contorno)]
                             if self.estacas else [])
            dist = [((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
                    for i, a in enumerate(self.estacas) for b in self.estacas[i + 1:]]
            self.espacamento = min(dist) if dist else 0.0
        else:
            self.contorno = [tuple(q) for q in ar.contorno(self.estacas, diametro, folga)]
            self.espacamento = fator * diametro
        self.diametro = diametro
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
        pintor.setBrush(QColor(CORES.bloco_concreto))
        pintor.drawPolygon(QPolygonF([T(x, y) for x, y in self.contorno]))
        r = self.diametro / 2 * esc
        for i, (x, y) in enumerate(self.estacas, 1):
            c = T(x, y)
            pintor.setPen(QPen(texto, 1.2, Qt.PenStyle.DashLine))
            estaca = QColor(CORES.bloco_estaca)
            estaca.setAlpha(120)
            pintor.setBrush(estaca)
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
            rotulo = "Menor distância entre eixos" if self.livre else "Espaçamento entre eixos"
            pintor.drawText(QRectF(6, 4, self.width() - 12, 18), Qt.AlignmentFlag.AlignLeft,
                            f"{rotulo} {_m(self.espacamento)} m")

    def _cota(self, pintor: QPainter, p: QPointF, q: QPointF, texto: str, eixo: str, cor: QColor) -> None:
        pintor.setPen(QPen(cor, 1))
        pintor.drawLine(p, q)
        for ponto in (p, q):                              # traço de chamada inclinado, como nas cotas do escritório
            pintor.drawLine(ponto + QPointF(-3, 3), ponto + QPointF(3, -3))
        meio = (p + q) / 2
        if (q - p).manhattanLength() < 7 * len(texto):    # Q.9j: trecho curto (bloco livre), sem texto encavalado
            return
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
            self.tipo.setItemData(1, "Abre a janela da sapata associada", Qt.ItemDataRole.ToolTipRole)
            # P.6i2: escolher a sapata fecha esta janela, e a da sapata associada abre com os mesmos pilares
            self.tipo.currentIndexChanged.connect(lambda _i: self.tipo.currentData() == "sapata" and self.accept())
            form.addRow("Fundação", self.tipo)
        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(f"{n} estaca{'s' if n > 1 else ''}", n)
        self.n.addItem(ar.NOME_LIVRE, ar.NOME_LIVRE)      # Q.9j: estacas em posição qualquer
        self.n.setItemData(self.n.count() - 1, "Bloco livre: as estacas nas posições da tabela (x, y em relação ao "
                           "centro dos pilares)", Qt.ItemDataRole.ToolTipRole)
        self.n.setCurrentIndex(max(self.n.findData(v.get("n", 4)), 0))
        self.arranjo = QComboBox()
        self._ultimo_catalogo = None                     # o arranjo que estava na janela antes do «Livre»
        self._arranjos()
        self.arranjo.setCurrentIndex(max(self.arranjo.findText(v.get("arranjo", "")), 0))
        # Q.9j: tabela das estacas e forma do contorno do bloco livre
        self.contorno = QComboBox()
        for chave, nome in ar.FORMAS_CONTORNO:
            self.contorno.addItem(nome, chave)
        self.contorno.setCurrentIndex(max(self.contorno.findData(v.get("contorno", ar.CONTORNO_POLIGONAL)), 0))
        self.tabela = QTableWidget(0, 2)
        self.tabela.setHorizontalHeaderLabels(["x (m)", "y (m)"])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setMinimumHeight(150)
        self.tabela.setToolTip("Eixo de cada estaca em relação ao centro dos pilares (origem do bloco), em metros")
        self._carregando = False
        self.estacas_livres(v.get("estacas") or [])
        self.botao_mais = QPushButton("Acrescentar estaca")
        self.botao_menos = QPushButton("Remover estaca")
        self.botao_mais.clicked.connect(self._acrescentar)
        self.botao_menos.clicked.connect(self._remover)
        self.painel_livre = QWidget()
        col_livre = QVBoxLayout(self.painel_livre)
        col_livre.setContentsMargins(0, 0, 0, 0)
        col_livre.addWidget(self.tabela)
        botoes_livre = QHBoxLayout()
        botoes_livre.addWidget(self.botao_mais)
        botoes_livre.addWidget(self.botao_menos)
        col_livre.addLayout(botoes_livre)
        self.erro_livre = QLabel("")
        self.erro_livre.setWordWrap(True)
        self.erro_livre.setStyleSheet("color: #c0392b;")
        self.n.currentIndexChanged.connect(self._arranjos)
        self.diametro = _campo(0.15, 3.0, v.get("diametro", 0.40), " m")
        self.espacamento = _campo(1.0, 10.0, v.get("espacamento", crit.espacamento_min_d), " × D", 0.1)
        self.espacamento.setToolTip("Distância entre eixos de estacas vizinhas, em diâmetros (critério de Blocos)")
        self.folga = _campo(0.0, 2.0, v.get("folga", crit.folga_borda), " m")
        self.folga.setToolTip("Da face da estaca à face do bloco (critério de Blocos)")
        self.altura_auto = QCheckBox("Altura automática (bloco rígido)")
        self.altura_auto.setChecked(v.get("altura") is None)
        self.altura = _campo(0.30, 5.0, v.get("altura") or 0.80, " m")
        self.altura.setEnabled(not self.altura_auto.isChecked())
        self.altura_auto.toggled.connect(lambda auto: self.altura.setEnabled(not auto))
        # Q.4d (D-700): solo sobre o topo; automático = o desnível do topo (DFS) abaixo da planta
        self.solo_auto = QCheckBox("Solo sobre o bloco pelo DFS (desnível do topo)")
        self.solo_auto.setChecked(v.get("altura_solo") is None)
        self.solo_auto.setToolTip("Altura de solo sobre o topo do bloco; entra com o peso próprio, com o γ do critério "
                                  "«Blocos: peso específico do solo sobre o bloco»")
        self.altura_solo = _campo(0.0, 10.0, v.get("altura_solo") or 0.0, " m")
        self.altura_solo.setEnabled(not self.solo_auto.isChecked())
        self.solo_auto.toggled.connect(self._solo_auto_mudou)
        form.addRow("Estacas", self.n)
        form.addRow("Arranjo", self.arranjo)
        form.addRow("Contorno", self.contorno)
        form.addRow(self.painel_livre)
        form.addRow("Diâmetro", self.diametro)
        form.addRow("Espaçamento", self.espacamento)
        form.addRow("Folga de borda", self.folga)
        form.addRow(self.altura_auto)
        form.addRow("Altura", self.altura)
        form.addRow(self.solo_auto)
        form.addRow("Solo sobre o bloco", self.altura_solo)
        self.form = form
        linha = QHBoxLayout()
        linha.addLayout(form)
        lado = QVBoxLayout()
        self.previa = PreviaBloco()
        lado.addWidget(self.previa, 1)
        lado.addWidget(self.erro_livre)
        linha.addLayout(lado, 1)
        col.addLayout(linha)
        for sinal in (self.arranjo.currentIndexChanged, self.diametro.valueChanged, self.espacamento.valueChanged,
                      self.folga.valueChanged, self.contorno.currentIndexChanged, self.tabela.itemChanged):
            sinal.connect(self._atualizar_previa)
        nota = QLabel("Ao aplicar, o bloco muda no lugar (posição e ângulo ficam); Ctrl+Z desfaz." if editar else
                      "Ao aplicar, o bloco é inserido sob os pilares, com origem no centro deles." if pilares else
                      "Ao aplicar, selecione na planta o pilar ou os pilares do bloco (caixa ou Shift soma) e tecle "
                      "Enter ou o botão direito. Origem no centro dos pilares.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        self.botao_aplicar = botoes.button(QDialogButtonBox.StandardButton.Ok)
        self._mostrar_modo()
        self._atualizar_previa()
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def e_livre(self) -> bool:
        return self.n.currentData() == ar.NOME_LIVRE

    def _arranjos(self) -> None:
        if self.e_livre():
            # Q.9j: a tabela vazia começa com as posições do arranjo do catálogo que estava na janela
            if hasattr(self, "tabela") and self.tabela.rowCount() == 0 and self._ultimo_catalogo is not None:
                self.estacas_livres(self._ultimo_catalogo.coordenadas(self.diametro.value(), self.espacamento.value()))
            if hasattr(self, "form"):
                self._mostrar_modo()
                self._atualizar_previa()
            return
        self.arranjo.blockSignals(True)
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)
        self.arranjo.blockSignals(False)
        if hasattr(self, "form"):
            self._mostrar_modo()
            self._atualizar_previa()

    def _mostrar_modo(self) -> None:
        livre = self.e_livre()
        for campo in (self.arranjo, self.espacamento):
            self.form.setRowVisible(campo, not livre)
        for campo in (self.contorno, self.painel_livre):
            self.form.setRowVisible(campo, livre)
        self.erro_livre.setVisible(livre)

    def estacas_livres(self, pontos=None):
        """Sem argumento: os eixos da tabela [(x, y)] (m; a linha com número inválido fica de fora, e `problemas` a recusa).
        Com `pontos`: preenche a tabela."""
        if pontos is None:
            return [q for q in map(self._lida, range(self.tabela.rowCount())) if q is not None]
        self._carregando = True
        self.tabela.blockSignals(True)
        self.tabela.setRowCount(0)
        for x, y in pontos:
            self._linha(x, y)
        self.tabela.blockSignals(False)
        self._carregando = False
        return None

    def _lida(self, i: int) -> tuple[float, float] | None:
        """O eixo da linha `i` (m); a célula que ninguém mudou devolve o valor inteiro, não o arredondado da tela. None: número
        inválido."""
        try:
            saida = []
            for k in (0, 1):
                item = self.tabela.item(i, k)
                mostrado, exato = item.data(Qt.ItemDataRole.UserRole) or (None, 0.0)
                saida.append(exato if item.text() == mostrado else float(item.text().replace(",", ".")))
            return saida[0], saida[1]
        except (AttributeError, ValueError):
            return None

    def _linha(self, x: float, y: float) -> None:
        i = self.tabela.rowCount()
        self.tabela.insertRow(i)
        self.tabela.setVerticalHeaderItem(i, QTableWidgetItem(f"E{i + 1}"))
        for k, v in enumerate((x, y)):
            item = QTableWidgetItem(f"{v:.3f}".replace(".", ","))
            item.setData(Qt.ItemDataRole.UserRole, (item.text(), float(v)))
            self.tabela.setItem(i, k, item)

    def _renumerar(self) -> None:
        for i in range(self.tabela.rowCount()):
            self.tabela.setVerticalHeaderItem(i, QTableWidgetItem(f"E{i + 1}"))

    def _acrescentar(self) -> None:
        """Estaca nova a 3·D (espaçamento da janela) à direita da última, para o usuário acertar a posição."""
        pts = self.estacas_livres()
        x, y = pts[-1] if pts else (0.0, 0.0)
        self.tabela.blockSignals(True)
        self._linha(x + self.espacamento.value() * self.diametro.value() if pts else 0.0, y)
        self.tabela.blockSignals(False)
        self._atualizar_previa()

    def _remover(self) -> None:
        linhas = sorted({i.row() for i in self.tabela.selectedIndexes()}, reverse=True) or (
            [self.tabela.rowCount() - 1] if self.tabela.rowCount() else [])
        for i in linhas:
            self.tabela.removeRow(i)
        self._renumerar()
        self._atualizar_previa()

    def arranjo_escolhido(self):
        """O `arranjos.Arranjo` da janela (o livre com as posições da tabela)."""
        if self.e_livre():
            return ar.livre(self.estacas_livres(), self.contorno.currentData())
        return self.arranjo.currentData()

    def problemas(self) -> list[str]:
        if not self.e_livre():
            return []
        ilegiveis = [f"E{i + 1}" for i in range(self.tabela.rowCount()) if self._lida(i) is None]
        return ([f"posição inválida em {', '.join(ilegiveis)}"] if ilegiveis else
                ar.problemas_livre(self.estacas_livres(), self.diametro.value()))

    def _atualizar_previa(self, *_args) -> None:
        if getattr(self, "_carregando", False) or not hasattr(self, "previa"):
            return
        if not self.e_livre() and self.arranjo.currentData() is not None:
            self._ultimo_catalogo = self.arranjo.currentData()
        arranjo = self.arranjo_escolhido()
        erros = self.problemas()
        if hasattr(self, "botao_aplicar"):
            self.botao_aplicar.setEnabled(not erros)
        self.erro_livre.setText(erros[0][0].upper() + erros[0][1:] if erros else "")
        if arranjo is not None:
            self.previa.mostrar(arranjo, self.diametro.value(), self.espacamento.value(), self.folga.value())

    def _solo_auto_mudou(self, auto: bool) -> None:
        self.altura_solo.setEnabled(not auto)

    def valores(self) -> dict:
        """As escolhas da janela (serializáveis: o arranjo vai pelo nome), guardadas para o próximo lançamento. No
        bloco livre (Q.9j), também os eixos das estacas e a forma do contorno."""
        v = {"n": self.n.currentData(), "arranjo": ar.NOME_LIVRE if self.e_livre() else self.arranjo.currentText(),
             "diametro": self.diametro.value(), "espacamento": self.espacamento.value(), "folga": self.folga.value(),
             "altura": None if self.altura_auto.isChecked() else self.altura.value(),
             "altura_solo": None if self.solo_auto.isChecked() else self.altura_solo.value()}
        if self.e_livre():
            v["estacas"] = [list(q) for q in self.estacas_livres()]
            v["contorno"] = self.contorno.currentData()
        return v


def montar_bloco(valores: dict, edificio, pavimento_id: str, ids_pilares, nome: str, criterios=None, **lugar):
    """Bloco do domínio com as escolhas da janela sob os pilares escolhidos na planta (ValueError com o motivo se não
    der)."""
    from estructo.modelo.blocos import bloco_sob_pilares
    if valores.get("arranjo") == ar.NOME_LIVRE:      # Q.9j: bloco livre
        arranjo = ar.livre(valores.get("estacas") or [], valores.get("contorno") or ar.CONTORNO_POLIGONAL)
    else:
        arranjo = next((a for a in ar.CATALOGO[valores["n"]] if a.nome == valores["arranjo"]),
                       ar.CATALOGO[valores["n"]][0])
    bloco = bloco_sob_pilares(edificio, pavimento_id, list(ids_pilares), arranjo, valores["diametro"], nome=nome,
                              altura=valores["altura"], fator=valores["espacamento"], folga=valores["folga"],
                              criterios=criterios, **lugar)
    bloco.altura_solo = valores.get("altura_solo")       # Q.4d (D-700): None = pelo DFS
    return bloco
