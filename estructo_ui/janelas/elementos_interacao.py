"""SE.7b: a aba «Fundações e solo» da interação solo-estrutura: a lista das fundações com a sondagem de cada uma, a planta com os furos que valem na
escolhida e as camadas do furo com a linha das tabelas, separada por tipo de fundação (SE.7e). Só mostra e pede: quem altera o modelo é a janela, pelos comandos de domínio."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QSplitter, QTabBar, QTableWidget,
                               QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.interacao import elementos as elm
from estructo.fundacoes.interacao import perfis, tabelas
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

DADO = Qt.ItemDataRole.UserRole
MARGEM, RAIO_FURO = 30, 7                 # px
ALCANCE = 9                               # px, do clique ao furo ou à estaca
CONFORME = {tabelas.CAPACIDADE: "Conforme o tipo da camada"}   # as outras grandezas, conforme o NSPT
ABA = {elm.BLOCO: tabelas.ESTACA, elm.SAPATA: tabelas.SAPATA, elm.TUBULAO: tabelas.TUBULAO, elm.ESTACA_RADIER: tabelas.ESTACA}
SO_MOLAS = "A linha fixada muda as molas e os recalques. A tensão admissível sai do NSPT, sem o tipo do solo, e não muda."
NOTAS = {tabelas.SAPATA: SO_MOLAS, tabelas.TUBULAO: SO_MOLAS,
         tabelas.ESTACA: "O solo de Aoki e Velloso muda a capacidade de carga e a parte da carga que chega à ponta. As outras linhas mudam só as molas e os "
                         "recalques. Valem nos blocos e nas estacas dos radiers."}
CURTO = {elm.BLOCO: "Bloco", elm.SAPATA: "Sapata", elm.TUBULAO: "Tubulão", elm.ESTACA_RADIER: "Estaca"}
PLURAL = {elm.BLOCO: "Blocos sobre estacas", elm.SAPATA: "Sapatas", elm.TUBULAO: "Tubulões", elm.ESTACA_RADIER: "Estacas dos radiers"}


def _n(v: float, casas: int = 0) -> str:
    return un.formatar_numero(v, casas)


class PlantaFundacoes(QWidget):
    """As fundações e os furos na planta. Clique escolhe a fundação (Ctrl acrescenta) ou o furo; a roda aproxima e o botão do meio arrasta."""
    fundacao = Signal(str, bool)
    furo = Signal(str)
    abrir = Signal(str)

    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.setObjectName("plantaInteracao")
        self.setMinimumSize(320, 240)
        self.setToolTip("Clique numa fundação para ver as sondagens dela; com Ctrl, escolha várias. Clique num furo para ver as camadas. A roda "
                        "do mouse aproxima e o botão do meio arrasta.")
        self.fundacoes, self.furos, self.ligacoes = [], [], {}
        self.escolhidas: set[str] = set()
        self.furo_escolhido = ""
        self.escala, self.meio, self._arrasto = 1.0, None, None

    def mostrar(self, fundacoes, furos, ligacoes) -> None:
        """`furos`: [(id, nome, x, y, se vale no cálculo)]; `ligacoes`: {id da fundação: [(id do furo, peso)]}."""
        self.fundacoes, self.furos, self.ligacoes = fundacoes, furos, ligacoes
        self.update()

    def _limites(self) -> tuple[float, float, float, float]:
        pontos = [q for f in self.fundacoes for q in (*f.contorno, f.centro)] + [(x, y) for _i, _n, x, y, _v in self.furos]
        if not pontos:
            return 0.0, 0.0, 1.0, 1.0
        xs, ys = zip(*pontos)
        return min(xs), min(ys), max(xs), max(ys)

    def _escala(self) -> tuple[float, float, float]:
        """(px por m, x e y em m no centro da tela)."""
        x0, y0, x1, y1 = self._limites()
        e = min((self.width() - 2 * MARGEM) / max(x1 - x0, 1.0), (self.height() - 2 * MARGEM - 14) / max(y1 - y0, 1.0))
        return (max(e, 1e-3) * self.escala, *(self.meio or ((x0 + x1) / 2, (y0 + y1) / 2)))

    def tela(self, x: float, y: float) -> QPointF:
        e, mx, my = self._escala()
        return QPointF(self.width() / 2 + (x - mx) * e, self.height() / 2 - (y - my) * e)

    def _na_planta(self, q: QPointF) -> tuple[float, float]:
        e, mx, my = self._escala()
        return mx + (q.x() - self.width() / 2) / e, my - (q.y() - self.height() / 2) / e

    def em(self, q: QPointF) -> tuple[str, str]:
        """("furo" ou "fundacao", id) sob o ponto da tela; ("", "") no vazio."""
        for i, _nome, x, y, _v in self.furos:
            d = self.tela(x, y) - q
            if math.hypot(d.x(), d.y()) <= ALCANCE:
                return "furo", i
        for f in self.fundacoes:
            if f.contorno and QPolygonF([self.tela(*p) for p in f.contorno]).containsPoint(q, Qt.FillRule.OddEvenFill):
                return "fundacao", f.id
            d = self.tela(*f.centro) - q
            if math.hypot(d.x(), d.y()) <= ALCANCE:
                return "fundacao", f.id
        return "", ""

    # --- mouse (nomes do Qt) ----------------------------------------------------------------------------------------
    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = self._na_planta(ev.position())
            return
        if ev.button() == Qt.MouseButton.LeftButton:
            tipo, ident = self.em(ev.position())
            if tipo == "furo":
                self.furo.emit(ident)
            elif tipo:
                self.fundacao.emit(ident, bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        tipo, ident = self.em(ev.position())
        if tipo == "fundacao":
            self.abrir.emit(ident)
        elif ev.button() == Qt.MouseButton.MiddleButton:
            self.escala, self.meio = 1.0, None
            self.update()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._arrasto is not None:
            _e, mx, my = self._escala()
            x, y = self._na_planta(ev.position())
            self.meio = (mx + self._arrasto[0] - x, my + self._arrasto[1] - y)
            self.update()

    def mouseReleaseEvent(self, _ev) -> None:  # noqa: N802
        self._arrasto = None

    def wheelEvent(self, ev) -> None:  # noqa: N802
        antes = self._na_planta(ev.position())
        self.escala = min(max(self.escala * 1.2 ** (ev.angleDelta().y() / 120.0), 1.0), 60.0)
        if self.escala == 1.0:
            self.meio = None
        else:
            _e, mx, my = self._escala()
            x, y = self._na_planta(ev.position())
            self.meio = (mx + antes[0] - x, my + antes[1] - y)
        self.update()
        ev.accept()

    # --- desenho ----------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_painel))
        if not self.fundacoes and not self.furos:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem fundações nem sondagens lançadas.")
            return
        traco, realce, cor_furo = QColor(CORES.texto), QColor(CORES.selecao_vista), QColor(CORES.ambar)
        px = self._escala()[0]
        for f in sorted(self.fundacoes, key=lambda f: f.id in self.escolhidas):
            escolhida = f.id in self.escolhidas
            p.setPen(QPen(realce if escolhida else traco, 2.2 if escolhida else 1.0))
            fundo = QColor(realce)
            fundo.setAlpha(50)
            p.setBrush(QBrush(fundo) if escolhida else Qt.BrushStyle.NoBrush)
            if f.contorno:
                p.drawPolygon(QPolygonF([self.tela(*q) for q in f.contorno]))
            p.setPen(QPen(realce if escolhida else traco, 1.0))
            for x, y, r in f.circulos:
                p.drawEllipse(self.tela(x, y), max(r * px, 2.0), max(r * px, 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        ocupados: list[QRectF] = [QRectF(self.tela(x, y) - QPointF(RAIO_FURO, RAIO_FURO), self.tela(x, y) + QPointF(RAIO_FURO, RAIO_FURO))
                                  for _i, _nome, x, y, _v in self.furos]
        lugar = {i: self.tela(x, y) for i, _nome, x, y, _v in self.furos}
        pesos = []
        for f in self.fundacoes:
            if f.id in self.escolhidas:
                for ident, peso in self.ligacoes.get(f.id, ()):
                    a, b = self.tela(*f.centro), lugar[ident]
                    p.setPen(QPen(realce, 1.4, Qt.PenStyle.DashLine))
                    p.drawLine(a, b)
                    pesos.append(((a + b) / 2, f"{_n(100 * peso)} %"))
        for ident, nome, x, y, vale in self.furos:
            c, escolhido = self.tela(x, y), ident == self.furo_escolhido
            p.setPen(QPen(cor_furo if vale else QColor(CORES.texto_secundario), 2.6 if escolhido else 1.6))
            p.setBrush(QColor(CORES.fundo_painel))
            p.drawEllipse(c, RAIO_FURO, RAIO_FURO)
            p.drawLine(c - QPointF(RAIO_FURO + 4, 0), c + QPointF(RAIO_FURO + 4, 0))
            p.drawLine(c - QPointF(0, RAIO_FURO + 4), c + QPointF(0, RAIO_FURO + 4))
            self._rotulo(p, c + QPointF(0, -RAIO_FURO - 14), nome, ocupados, True, sempre=True)
        if len(self.escolhidas) <= 6:                              # com muitas escolhidas, os pesos se cobririam
            for meio, texto in pesos:
                self._rotulo(p, meio, texto, ocupados, False)
        for f in sorted(self.fundacoes, key=lambda f: f.id not in self.escolhidas):
            c, ys = self.tela(*f.centro), [self.tela(*q).y() for q in f.contorno]
            raio = f.circulos[0][2] * px if f.circulos else 0.0
            for y in (max(ys, default=c.y() + raio) + 10, min(ys, default=c.y() - raio) - 10):      # embaixo ou, sem lugar, em cima
                if self._rotulo(p, QPointF(c.x(), y), f.nome, ocupados, f.id in self.escolhidas):
                    break

    @staticmethod
    def _rotulo(p: QPainter, centro: QPointF, texto: str, ocupados: list, negrito: bool, sempre: bool = False) -> bool:
        """O texto num cartão da cor do fundo; False, sem desenhar, quando cai sobre outro."""
        fonte = p.font()
        fonte.setBold(negrito)
        p.setFont(fonte)
        w, h = p.fontMetrics().horizontalAdvance(texto) + 6, p.fontMetrics().height()
        caixa = QRectF(centro.x() - w / 2, centro.y() - h / 2, w, h)
        if not sempre and any(caixa.intersects(o) for o in ocupados):
            return False
        ocupados.append(caixa)
        fundo = QColor(CORES.fundo_painel)
        fundo.setAlpha(220)
        p.fillRect(caixa, fundo)
        p.setPen(QColor(CORES.texto))
        p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
        return True


class PainelElementos(QWidget):
    def __init__(self, projeto, edificio, tabela, preencher, pai: QWidget | None = None, *, criterio=None):
        """`tabela(nome)` e `preencher(...)`: os da janela. `criterio()`: o critério do edifício à vista na tela (um de `perfis.CRITERIOS`)."""
        super().__init__(pai)
        self.projeto, self.edificio, self._preencher = projeto, edificio, preencher
        self.criterio = criterio or (lambda: elm.criterio_do_edificio(projeto, edificio))
        self.executar = self.editar = self.editar_furo = None      # quem altera o modelo; None = só leitura. Quem altera chama `atualizar`
        self.fundacoes, self._furo, self._em_troca, self._acompanhadas = [], "", False, set()
        self.setObjectName("painelElementos")

        faixa = QHBoxLayout()
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoElementos")
        self.sondagem = QComboBox()
        self.sondagem.setObjectName("sondagemDaFundacao")
        self.sondagem.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.sondagem.setToolTip("Vale para todas as fundações escolhidas na lista ou na planta, numa ação só. «Do edifício» segue o critério ao lado.")
        self.botao_editar = QPushButton("Editar a fundação…")
        self.botao_editar.setObjectName("editarFundacao")
        self.botao_editar.clicked.connect(lambda: self._editar())
        faixa.addWidget(QLabel("Mostrar"))
        faixa.addWidget(self.tipo)
        faixa.addSpacing(14)
        self.rotulo = QLabel()
        faixa.addWidget(self.rotulo)
        faixa.addWidget(self.sondagem)
        faixa.addStretch(1)
        faixa.addWidget(self.botao_editar)

        self.lista: QTableWidget = tabela("elementosInteracao")
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.planta = PlantaFundacoes()
        esquerda = QWidget()
        col = QVBoxLayout(esquerda)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(self.lista, 1)

        solo = QWidget()
        col = QVBoxLayout(solo)
        col.setContentsMargins(0, 4, 0, 0)
        linha = QHBoxLayout()
        titulo = QLabel("Camadas da sondagem")
        titulo.setStyleSheet("font-weight:600;")
        self.furo = QComboBox()
        self.furo.setObjectName("furoInteracao")
        self.botao_furo = QPushButton("Editar o furo…")
        self.botao_furo.setObjectName("editarFuro")
        self.botao_furo.clicked.connect(lambda: self.editar_furo and self.editar_furo(self._furo))
        self.dados_do_furo = QLabel()
        pintar(self.dados_do_furo, lambda: f"color:{CORES.texto_secundario};")
        for w in (titulo, self.furo, self.dados_do_furo):
            linha.addWidget(w)
        linha.addStretch(1)
        linha.addWidget(self.botao_furo)
        col.addLayout(linha)
        self.aba = QTabBar()
        self.aba.setObjectName("tipoDasLinhas")
        self.aba.setExpanding(False)
        self.aba.setToolTip("Cada tipo de fundação tem as linhas dele na mesma camada.")
        for tipo, nome in tabelas.TIPOS.items():
            self.aba.setTabData(self.aba.addTab(nome), tipo)
        col.addWidget(self.aba)
        self.camadas: QTableWidget = tabela("camadasInteracao")
        self.camadas.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        col.addWidget(self.camadas, 1)
        self.nota = nota = QLabel()
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        col.addWidget(nota)

        cima = QSplitter(Qt.Orientation.Horizontal)
        cima.addWidget(esquerda)
        cima.addWidget(self.planta)
        cima.setSizes([720, 440])
        divisor = QSplitter(Qt.Orientation.Vertical)
        divisor.addWidget(cima)
        divisor.addWidget(solo)
        divisor.setSizes([500, 270])
        col = QVBoxLayout(self)
        col.addLayout(faixa)
        col.addWidget(divisor, 1)

        self.tipo.currentIndexChanged.connect(lambda *_: self._listar())
        self.lista.itemSelectionChanged.connect(self._escolheu)
        self.lista.itemDoubleClicked.connect(lambda *_: self._editar())
        self.sondagem.activated.connect(self._trocar_sondagem)
        self.furo.activated.connect(lambda *_: self.mostrar_furo(self.furo.currentData()))
        self.aba.currentChanged.connect(lambda *_: self.mostrar_furo(self._furo))
        self.planta.fundacao.connect(self.escolher)
        self.planta.furo.connect(self.mostrar_furo)
        self.planta.abrir.connect(lambda ident: (self.escolher(ident), self._editar()))
        self.atualizar()

    # --- leitura do modelo ------------------------------------------------------------------------------------------
    def sondagens(self) -> list:
        return [s for pav in self.edificio.pavimentos for s in pav.sondagens]

    def atualizar(self) -> None:
        """Relê o modelo e o critério do edifício, com a escolha mantida."""
        self.fundacoes = elm.do_edificio(self.projeto, self.edificio)
        tipos = [t for t in elm.TIPOS if any(f.tipo == t for f in self.fundacoes)]
        atual = self.tipo.currentData()
        self.tipo.blockSignals(True)
        self.tipo.clear()
        self.tipo.addItem("Todas as fundações", "")
        for t in tipos:
            self.tipo.addItem(PLURAL[t], t)
        self.tipo.setCurrentIndex(max(self.tipo.findData(atual), 0))
        self.tipo.blockSignals(False)
        self.sondagem.blockSignals(True)
        self.sondagem.clear()
        self.sondagem.addItem(f"Do edifício ({elm.NOMES[self.criterio()][0].lower()}{elm.NOMES[self.criterio()][1:]})", "")
        for chave, nome in elm.NOMES.items():
            self.sondagem.addItem(nome, chave)
        self.furo.clear()
        for s in self.sondagens():
            self.sondagem.addItem(f"Só a {s.nome}", s.id)
            self.furo.addItem(s.nome, s.id)
        self.sondagem.insertSeparator(5)
        self.sondagem.blockSignals(False)
        self._listar()
        self.mostrar_furo(self._furo)

    def escolhidas(self) -> list:
        ids = {self.lista.item(i.row(), 0).data(DADO) for i in self.lista.selectionModel().selectedRows()} if self.lista.columnCount() else set()
        return [f for f in self.fundacoes if f.id in ids]

    def _listar(self) -> None:
        antes = {f.id for f in self.escolhidas()} or set(self.planta.escolhidas)
        tipo, padrao = self.tipo.currentData(), self.criterio()
        furos = perfis.do_edificio(self.edificio)
        validos = {p.id for p in furos}
        ligacoes, linhas = {}, []
        for f in self.fundacoes:
            valem = elm.furos_da(f, furos, padrao)
            ligacoes[f.id] = [(p.id, w) for p, w in valem]
            if tipo and f.tipo != tipo:
                continue
            texto = ("Sem sondagem" if not valem else ", ".join(p.nome if len(valem) == 1 else f"{p.nome} ({_n(100 * w)} %)" for p, w in valem[:3])
                     + (f" e mais {len(valem) - 3}" if len(valem) > 3 else ""))
            linhas.append(((f.nome, CURTO[f.tipo], ", ".join(f.pilares), f.dimensoes, _n(f.fundo, 2), elm.escolha(self.edificio, f), texto), f.id,
                           None if valem else CORES.vermelho, "" if valem else "Lance uma sondagem com camadas classificadas e NSPT, ou escolha outra."))
        self._em_troca = True
        self._preencher(self.lista, ("Fundação", "Tipo", "Pilares", "Dimensões", "Cota do\nfundo (m)", "Sondagem", "Furos que valem"), linhas,
                        (0, 1, 2, 3, 5, 6))
        modo = self.lista.selectionModel()
        modo.clearSelection()
        for i, (_t, ident, _c, _d) in enumerate(linhas):
            if ident in antes or (not antes and i == 0):
                modo.select(self.lista.model().index(i, 0), modo.SelectionFlag.Select | modo.SelectionFlag.Rows)
        self._em_troca = False
        self.planta.mostrar(self.fundacoes, [(s.id, s.nome, s.x, s.y, s.id in validos) for s in self.sondagens()], ligacoes)
        self._escolheu()

    def escolher(self, ident: str, acrescentar: bool = False) -> None:
        """A fundação da planta fica escolhida na lista; `acrescentar` junta às já escolhidas ou tira a que já estava."""
        if self.tipo.currentData() and not any(f.id == ident and f.tipo == self.tipo.currentData() for f in self.fundacoes):
            self.tipo.setCurrentIndex(0)
        modo = self.lista.selectionModel()
        if not acrescentar:
            modo.clearSelection()
        for i in range(self.lista.rowCount()):
            if self.lista.item(i, 0).data(DADO) == ident:
                modo.select(self.lista.model().index(i, 0), modo.SelectionFlag.Toggle | modo.SelectionFlag.Rows)
                self.lista.scrollToItem(self.lista.item(i, 0))

    def _escolheu(self) -> None:
        if self._em_troca:
            return
        fs = self.escolhidas()
        mudou, self._acompanhadas = {f.id for f in fs} != self._acompanhadas, {f.id for f in fs}
        self.planta.escolhidas = {f.id for f in fs}
        n = len(fs)
        self.rotulo.setText("Sondagem" if not n else f"Sondagem de {fs[0].nome}" if n == 1 else f"Sondagem das {n} fundações escolhidas")
        escolhas = {f.elemento.sondagem for f in fs}
        self.sondagem.setEnabled(bool(n) and self.executar is not None)
        self.sondagem.setCurrentIndex(self.sondagem.findData(escolhas.pop()) if len(escolhas) == 1 else -1)
        self.botao_editar.setEnabled(n == 1 and self.editar is not None)
        self.botao_editar.setText("Editar as estacas do radier…" if n == 1 and fs[0].tipo == elm.ESTACA_RADIER else "Editar a fundação…")
        abas = {ABA[f.tipo] for f in fs}
        if mudou and len(abas) == 1:                                # as linhas acompanham o tipo das escolhidas; reler o modelo não troca a aba
            self.aba.setCurrentIndex(list(tabelas.TIPOS).index(abas.pop()))
        valem = [v for f in fs for v in self.planta.ligacoes.get(f.id, ())]
        if valem and self._furo not in {i for i, _w in valem}:      # as camadas acompanham: o furo que mais pesa nas escolhidas
            self.mostrar_furo(max(valem, key=lambda v: v[1])[0])
        self.planta.update()

    def mostrar_furo(self, ident: str | None) -> None:
        s = next((s for s in self.sondagens() if s.id == ident), None) or next(iter(self.sondagens()), None)
        self._furo = s.id if s is not None else ""
        self.furo.setCurrentIndex(self.furo.findData(self._furo))
        self.furo.setEnabled(s is not None)
        self.botao_furo.setEnabled(s is not None and self.editar_furo is not None)
        self.planta.furo_escolhido = self._furo
        self.planta.update()
        if s is None:
            self.dados_do_furo.setText("Nenhuma sondagem lançada no edifício.")
            self._preencher(self.camadas, (), [])
            return
        self.dados_do_furo.setText(f"{len(s.nspt)} leituras; " + ("furo seco" if s.seco else "nível d'água não informado" if s.nivel_agua is None else
                                                                  f"nível d'água a {_n(s.nivel_agua, 2)} m"))
        tipo = self.aba.tabData(self.aba.currentIndex())
        grandezas = tabelas.DO_TIPO[tipo]
        self.nota.setText(NOTAS[tipo])
        linhas = []
        for c in s.camadas:
            golpes = [n for z, n in s.nspt if n is not None and c.topo - 1e-9 <= z <= c.base + 1e-9]
            faixa = "—" if not golpes else _n(golpes[0]) if min(golpes) == max(golpes) else f"{_n(min(golpes))} a {_n(max(golpes))}"
            linhas.append(((_n(c.topo, 2), _n(c.base, 2), c.tipo or "Não classificada", faixa, *[""] * len(grandezas)), None, None, c.descricao))
        self._preencher(self.camadas, ("Topo (m)", "Base (m)", "Solo", "NSPT", *(tabelas.GRANDEZAS[g] for g in grandezas)), linhas,
                        (2, *range(4, 4 + len(grandezas))))
        for i, c in enumerate(s.camadas):
            valem = tabelas.validas(c.tipo, c.linhas)
            for k, grandeza in enumerate(grandezas):
                chave = tabelas.chave(tipo, grandeza)
                campo = QComboBox()
                campo.setObjectName(f"linha_{tipo}_{grandeza}_{i}")
                campo.addItem(CONFORME.get(grandeza, "Conforme o NSPT"), "")
                for linha in tabelas.LINHAS[chave]:
                    campo.addItem(f"{linha}: {tabelas.valor(grandeza, linha)}", linha)
                campo.setCurrentIndex(max(campo.findData(valem.get(chave, "")), 0))
                campo.setEnabled(bool(c.tipo) and self.executar is not None and not (grandeza == tabelas.CAPACIDADE and c.tipo in tabelas.ROCHAS))
                campo.wheelEvent = lambda ev: ev.ignore()          # a roda rola a tabela, não troca a linha
                campo.activated.connect(lambda _n, i=i, g=chave, w=campo: self._trocar_linha(i, g, w.currentData()))
                self.camadas.setCellWidget(i, 4 + k, campo)
        cab = self.camadas.horizontalHeader()
        cab.setStretchLastSection(False)
        for k in range(len(grandezas)):
            cab.setSectionResizeMode(4 + k, QHeaderView.ResizeMode.Stretch)

    # --- alterações -------------------------------------------------------------------------------------------------
    def _trocar_sondagem(self, *_a) -> None:
        from estructo.modelo.comandos_modelador import definir_sondagem
        ids, escolha = [f.id for f in self.escolhidas()], self.sondagem.currentData()
        if self.executar is not None and ids and escolha is not None:
            self.executar(definir_sondagem(self.edificio, ids, escolha))

    def _trocar_linha(self, camada: int, grandeza: str, linha: str) -> None:
        from estructo.modelo.comandos_modelador import definir_linha_da_camada
        if self.executar is not None:
            self.executar(definir_linha_da_camada(self.edificio, self._furo, camada, grandeza, linha))

    def _editar(self) -> None:
        fs = self.escolhidas()
        if len(fs) == 1 and self.editar is not None:
            self.editar(fs[0])


__all__ = ["PainelElementos", "PlantaFundacoes"]
