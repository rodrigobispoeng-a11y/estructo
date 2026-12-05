"""Editor de lajes protendidas do pavimento (LP.1b, frente «Lajes protendidas», 05/12/2026).

Pedido do Eng. Rodrigo (05/12/2026): editor igual ao Editor de Lajes Protendidas do TQS (EAGLPRO), com as mesmas
funções, a mesma forma de lançamento e de análise, vinculado ao pavimento (abre pelo pavimento; RPU, RTE e cabos ficam
guardados no pavimento); RPU e RTE são lançadas só aqui, nunca no modelador. Os diagramas em planta seguem o padrão já
implementado no Estructo (Rodrigo, 05/12 19h19).

Esta fatia traz a janela com as abas do EAGLPRO (Geral, Planta, Elevação, Cabos) e o modo Planta: Dados de RPU (abas
Geometria, Inserção e Ancoragem, como a janela do TQS), Criar RPU (pontos da linha, Enter ou botão direito conclui),
Alterar RPU, Apagar, Inserir RTE (pontos do contorno, ou «C» e um clique numa RPU para tomar o contorno dela), Ângulo
de projeção, Divisão de esforços, Verificar RTE e Consistência. Tudo pelos comandos de domínio, com desfazer. Elevação
e Cabos chegam nas fatias LP.3 e LP.5. O dado e a geometria vêm de `estructo.modelo.protensao_lajes` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QPolygonF, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QListWidget, QPushButton, QRadioButton, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget, QToolButton,
    QVBoxLayout, QWidget)

from estructo.lajes import planta_faixas as pf
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl

FUNDO, BRANCO, VERMELHO = QColor("#000000"), QColor("#FFFFFF"), QColor("#FF3030")
CINZA, AZUL, CIANO, AMARELO = QColor("#6E6E6E"), QColor("#2F8CFF"), QColor("#00E5FF"), QColor("#F2D95A")
VERDE_RTE = QColor("#3CDC78")
PASSO_PONTO = 0.01        # m: o ponto clicado vai ao centímetro


class PlantaProtendidas(QWidget):
    """A planta do pavimento com as RPUs e RTEs. Modos: "" (escolher), "rpu" (pontos da linha), "rte" (contorno)."""
    pontosConcluidos = Signal(str, list)        # modo, pontos (m)
    contornoDaRpu = Signal(object)              # RPU escolhida com «C» no modo "rte"
    selecaoMudou = Signal()
    alterarPedido = Signal(object)              # duplo clique numa RPU ou RTE

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("plantaProtendidas")
        self.setMinimumSize(400, 300)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.forma: pf.CenaFaixas | None = None
        self.pavimento = None
        self.modo, self.pontos, self.cursor = "", [], None
        self.tomar_contorno = False               # «C» no modo "rte"
        self.selecionada = None
        self._t = None

    # --- transformação planta ↔ tela
    def limites(self):
        pts = [p for _n, poli in (self.forma.vigas + self.forma.pilares if self.forma else []) for p in poli]
        for la in getattr(self.pavimento, "lajes", []) or []:
            pts += list(la.contorno)
        for r in getattr(self.pavimento, "rpus", []) or []:
            pts += pl.contorno(r) or list(r.pontos)
        if not pts:
            return 0.0, 0.0, 10.0, 10.0
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def _transformacao(self):
        x0, y0, x1, y1 = self.limites()
        w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
        margem = 60.0
        k = min((self.width() - 2 * margem) / w, (self.height() - 2 * margem) / h)
        return max(k, 1e-6), (x0 + x1) / 2, (y0 + y1) / 2

    def _p(self, x: float, y: float) -> QPointF:
        k, cx, cy = self._t
        return QPointF(self.width() / 2 + (x - cx) * k, self.height() / 2 - (y - cy) * k)

    def para_planta(self, q: QPointF) -> tuple[float, float]:
        k, cx, cy = self._t or self._transformacao()
        x = cx + (q.x() - self.width() / 2) / k
        y = cy - (q.y() - self.height() / 2) / k
        return round(x / PASSO_PONTO) * PASSO_PONTO, round(y / PASSO_PONTO) * PASSO_PONTO

    def para_tela(self, x: float, y: float) -> QPointF:
        self._t = self._t or self._transformacao()
        return self._p(x, y)

    # --- desenho
    def _poligono(self, pt: QPainter, pontos, fechado=True) -> None:
        q = [self._p(*p) for p in pontos]
        if fechado:
            pt.drawPolygon(QPolygonF(q))
        else:
            pt.drawPolyline(QPolygonF(q))

    def paintEvent(self, _e) -> None:  # noqa: N802
        pt = QPainter(self)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        pt.fillRect(self.rect(), FUNDO)
        if self.pavimento is None:
            return
        self._t = self._transformacao()
        pt.setBrush(Qt.BrushStyle.NoBrush)
        pt.setPen(QPen(CINZA, 1.0))
        for la in self.pavimento.lajes:
            if len(la.contorno) >= 3:
                self._poligono(pt, la.contorno)
        if self.forma is not None:
            pt.setPen(QPen(BRANCO, 1.0))
            for _n, poli in self.forma.vigas:
                self._poligono(pt, poli)
            pt.setPen(QPen(VERMELHO, 1.0))
            for _n, poli in self.forma.pilares:
                self._poligono(pt, poli)
        pt.setFont(QFont("Segoe UI", 9))
        for t in self.pavimento.rtes:
            sel = t is self.selecionada
            pt.setPen(QPen(CIANO if sel else VERDE_RTE, 2.0 if sel else 1.0, Qt.PenStyle.DashLine))
            if len(t.contorno) >= 2:
                self._poligono(pt, t.contorno)
                c = max(t.contorno, key=lambda q: q[1] - q[0])      # o canto de cima à esquerda, longe das cotas
                pt.drawText(self._p(*c) + QPointF(4, 14), t.nome)
        for r in self.pavimento.rpus:
            self._rpu(pt, r, r is self.selecionada)
        if self.modo and self.pontos:
            pt.setPen(QPen(AMARELO, 1.2, Qt.PenStyle.DashLine))
            pontos = self.pontos + ([self.cursor] if self.cursor else [])
            self._poligono(pt, pontos, fechado=self.modo == "rte" and len(pontos) >= 3)

    def _rpu(self, pt: QPainter, r, selecionada: bool) -> None:
        """RPU como no EAGLPRO: faixa (contorno), linha de referência tracejada, o símbolo da ancoragem em cada ponta
        (triângulo na ponta passiva, hexágono alongado na ativa; leitura das capturas do TQS, D-1151) e o espaçamento
        de borda («1/2» ou «1») com linha de chamada junto de cada borda lateral."""
        cor = CIANO if selecionada else AZUL
        contorno = pl.contorno(r)
        if not contorno or len(r.pontos) < 2:
            return
        pt.setPen(QPen(cor, 2.0 if selecionada else 1.2))
        self._poligono(pt, contorno)
        pt.setPen(QPen(cor, 1.0, Qt.PenStyle.DashLine))
        self._poligono(pt, r.pontos, fechado=False)
        esq, dir_ = pl.deslocamentos_laterais(r)
        meio_lateral = (esq + dir_) / 2.0
        eixo = pl.polilinha_deslocada(r.pontos, meio_lateral)      # o eixo da faixa
        largura, comp = float(r.largura), pl.comprimento(r)
        pt.setPen(QPen(cor, 1.0))
        for ponta in ("inicio", "fim"):
            a, b = (eixo[0], eixo[1]) if ponta == "inicio" else (eixo[-1], eixo[-2])
            ativa = (r.ancoragem in ("Duplamente ativa", "Alternada")
                     or (r.ancoragem == "Ativa à esquerda") == (ponta == "inicio"))
            self._simbolo_ancoragem(pt, a, b, largura, comp, ativa)
        fonte = QFont("Segoe UI", 11)
        pt.setFont(fonte)
        for d, borda, dentro in ((esq, r.borda_esquerda, -1.0), (dir_, r.borda_direita, 1.0)):
            lado = pl.polilinha_deslocada(r.pontos[:2], d + dentro * min(0.06 * largura, 0.25))
            (x0, y0), (x1, y1) = lado[0], lado[1]
            n = max(comp, 1e-9)
            ux, uy = (x1 - x0) / n, (y1 - y0) / n
            p0 = (x0 + ux * 0.05 * n, y0 + uy * 0.05 * n)
            p1 = (x0 + ux * 0.12 * n, y0 + uy * 0.12 * n)
            pt.drawLine(self._p(*p0), self._p(*p1))
            pt.drawText(self._p(*p1) + QPointF(4, 5), "1/2" if borda == "1/2" else "1")
        pt.setFont(QFont("Segoe UI", 9))
        rotulo = r.nome + (f" • {r.numero_cabos} cabos" if r.numero_cabos else "")
        pt.drawText(self._p(*pl._ponto_medio(eixo)) + QPointF(6, -6), rotulo)

    def _simbolo_ancoragem(self, pt: QPainter, a, b, largura: float, comp: float, ativa: bool) -> None:
        """Símbolo na ponta `a` do eixo da faixa (b dá a direção para dentro). Medidas proporcionais à faixa, como na
        captura do TQS: meia largura de altura; triângulo de 0,35 do comprimento, hexágono de 0,12."""
        import math
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        vx, vy = -uy, ux
        h = largura / 4.0
        if ativa:
            c = min(0.12 * comp, 0.8 * largura)
            q = [(0.0, 0.0), (0.25 * c, h), (0.75 * c, h), (c, 0.0), (0.75 * c, -h), (0.25 * c, -h)]
        else:
            c = min(0.35 * comp, 1.2 * largura)
            q = [(0.0, 0.0), (c, h), (c, -h)]
        self._poligono(pt, [(a[0] + s * ux + t * vx, a[1] + s * uy + t * vy) for s, t in q])

    # --- mouse e teclado
    def objeto_no_ponto(self, x: float, y: float):
        from estructo.geometria import poligonos as pg
        for r in reversed(self.pavimento.rpus):
            c = pl.contorno(r)
            if len(c) >= 3 and pg.ponto_no_poligono((x, y), c) != pg.FORA:
                return r
        for t in reversed(self.pavimento.rtes):
            if len(t.contorno) >= 3 and pg.ponto_no_poligono((x, y), t.contorno) != pg.FORA:
                return t
        return None

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if self.pavimento is None:
            return
        x, y = self.para_planta(e.position())
        if e.button() == Qt.MouseButton.RightButton:
            if self.modo:
                self.concluir()
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.modo == "rte" and self.tomar_contorno:
            alvo = self.objeto_no_ponto(x, y)
            if isinstance(alvo, pl.RegiaoProtensaoUniforme):
                self.contornoDaRpu.emit(alvo)
            return
        if self.modo:
            if not self.pontos or (x, y) != self.pontos[-1]:
                self.pontos.append((x, y))
            self.update()
            return
        self.selecionada = self.objeto_no_ponto(x, y)
        self.selecaoMudou.emit()
        self.update()

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802
        if not self.modo and self.pavimento is not None:
            alvo = self.objeto_no_ponto(*self.para_planta(e.position()))
            if alvo is not None:
                self.alterarPedido.emit(alvo)

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self.modo and self.pavimento is not None:
            self.cursor = self.para_planta(e.position())
            self.update()

    def concluir(self) -> None:
        modo, pontos = self.modo, list(self.pontos)
        self.cancelar()
        if modo:
            self.pontosConcluidos.emit(modo, pontos)

    def cancelar(self) -> None:
        self.modo, self.pontos, self.cursor, self.tomar_contorno = "", [], None, False
        self.update()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.modo:
            self.concluir()
        elif e.key() == Qt.Key.Key_C and self.modo == "rte":
            self.tomar_contorno = True
        else:
            super().keyPressEvent(e)


class DialogoDadosRpu(QDialog):
    """«Dados de RPUs a inserir» do TQS: abas Geometria (largura e espaçamento de borda à esquerda e à direita),
    Inserção (alinhamento) e Ancoragem; mais os dados dos cabos da RPU (número, cordoalhas por cabo, bitola, perda
    estimada e cobrimentos Cp,s/Cp,i). Serve para a próxima RPU (Dados de RPU) e para alterar uma RPU."""

    def __init__(self, rpu: pl.RegiaoProtensaoUniforme, titulo: str = "Dados de RPUs a inserir", parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoDadosRpu")
        self.setWindowTitle(titulo)
        abas = QTabWidget()
        abas.setObjectName("abasDadosRpu")
        # Geometria
        geo = QWidget()
        f = QFormLayout()
        self.nome = QComboBox()
        self.nome.setEditable(True)
        self.nome.setObjectName("nomeRpu")
        self.nome.setEditText(rpu.nome)
        self.largura = QDoubleSpinBox(decimals=1, minimum=1.0, maximum=100000.0, suffix=" cm")
        self.largura.setObjectName("larguraRpu")
        self.largura.setValue(rpu.largura * 100.0)
        f.addRow("Nome", self.nome)
        f.addRow("Largura da RPU", self.largura)
        bordas = QHBoxLayout()
        self.bordas = {}
        for lado, rotulo in (("borda_esquerda", "à Esquerda"), ("borda_direita", "à Direita")):
            caixa = QGroupBox(rotulo)
            grupo = QButtonGroup(self)
            col = QVBoxLayout(caixa)
            for opcao, texto in (("1/2", "1/2"), ("Inteiro", "Inteiro")):
                b = QRadioButton(texto)
                b.setObjectName(f"{lado}_{opcao}")
                b.setProperty("valor", opcao)
                b.setChecked(getattr(rpu, lado) == opcao)
                grupo.addButton(b)
                col.addWidget(b)
            self.bordas[lado] = grupo
            bordas.addWidget(caixa)
        caixa_bordas = QGroupBox("Espaçamento de borda")
        caixa_bordas.setLayout(bordas)
        col_geo = QVBoxLayout(geo)
        col_geo.addLayout(f)
        col_geo.addWidget(caixa_bordas)
        col_geo.addStretch(1)
        abas.addTab(geo, "Geometria")
        # Inserção e Ancoragem
        self.alinhamento = self._opcoes(abas, "Inserção", "Alinhamento",
                                        (("Esquerda", "à Esquerda"), ("Central", "Central"), ("Direita", "à Direita")),
                                        rpu.alinhamento, "alinhamento")
        self.ancoragem = self._opcoes(abas, "Ancoragem", "", tuple((a, a) for a in pl.ANCORAGENS), rpu.ancoragem,
                                      "ancoragem")
        # Cabos
        cab = QWidget()
        fc = QFormLayout(cab)
        self.numero = QSpinBox(minimum=0, maximum=10000)
        self.numero.setObjectName("numeroCabosRpu")
        self.numero.setSpecialValueText("pelo pré-dimensionamento")
        self.numero.setValue(rpu.numero_cabos)
        self.cordoalhas = QSpinBox(minimum=1, maximum=50)
        self.cordoalhas.setValue(rpu.cordoalhas_por_cabo)
        self.bitola = QComboBox()
        for b in (12.7, 15.2):
            self.bitola.addItem(f"{b:.1f} mm".replace(".", ","), b)
        self.bitola.setCurrentIndex(max(0, self.bitola.findData(rpu.bitola)))
        self.perda = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=99.0, suffix=" %")
        self.perda.setValue(rpu.perda_estimada * 100.0)
        self.cps = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=50.0, suffix=" cm")
        self.cps.setValue(rpu.cobrimento_superior * 100.0)
        self.cpi = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=50.0, suffix=" cm")
        self.cpi.setValue(rpu.cobrimento_inferior * 100.0)
        self.direcao = QComboBox()
        self.direcao.addItems(pl.DIRECOES)
        self.direcao.setCurrentText(rpu.direcao)
        for rotulo, w in (("Número de cabos (feixes)", self.numero), ("Cordoalhas por cabo", self.cordoalhas),
                          ("Bitola", self.bitola), ("Perda estimada", self.perda), ("Cp,s", self.cps),
                          ("Cp,i", self.cpi), ("Direção", self.direcao)):
            fc.addRow(rotulo, w)
        abas.addTab(cab, "Cabos")
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        col.addWidget(abas)
        col.addWidget(botoes)

    def _opcoes(self, abas, titulo_aba, titulo_grupo, opcoes, atual, nome) -> QButtonGroup:
        w = QWidget()
        caixa = QGroupBox(titulo_grupo) if titulo_grupo else QWidget()
        grupo = QButtonGroup(self)
        col = QVBoxLayout(caixa)
        for valor, texto in opcoes:
            b = QRadioButton(texto)
            b.setObjectName(f"{nome}_{valor}")
            b.setProperty("valor", valor)
            b.setChecked(valor == atual)
            grupo.addButton(b)
            col.addWidget(b)
        lay = QVBoxLayout(w)
        lay.addWidget(caixa)
        lay.addStretch(1)
        abas.addTab(w, titulo_aba)
        return grupo

    def valores(self) -> dict:
        """Campos da RPU (unidades internas: m e fração)."""
        return {"nome": self.nome.currentText().strip() or "RPU",
                "largura": round(self.largura.value() / 100.0, 6),
                "borda_esquerda": self.bordas["borda_esquerda"].checkedButton().property("valor"),
                "borda_direita": self.bordas["borda_direita"].checkedButton().property("valor"),
                "alinhamento": self.alinhamento.checkedButton().property("valor"),
                "ancoragem": self.ancoragem.checkedButton().property("valor"),
                "numero_cabos": int(self.numero.value()), "cordoalhas_por_cabo": int(self.cordoalhas.value()),
                "bitola": float(self.bitola.currentData()), "perda_estimada": round(self.perda.value() / 100.0, 6),
                "cobrimento_superior": round(self.cps.value() / 100.0, 6),
                "cobrimento_inferior": round(self.cpi.value() / 100.0, 6), "direcao": self.direcao.currentText()}


class DialogoDivisao(QDialog):
    """Divisão de esforços da RTE entre as RPUs (%; tem que somar 100) e o ângulo de projeção."""

    def __init__(self, rte, rpus, parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoDivisaoRte")
        self.setWindowTitle(f"{rte.nome}: divisão de esforços")
        self.tabela = QTableWidget(len(rpus), 2)
        self.tabela.setHorizontalHeaderLabels(["RPU", "%"])
        self._ids = [r.id for r in rpus]
        for i, r in enumerate(rpus):
            item = QTableWidgetItem(r.nome)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.tabela.setItem(i, 0, item)
            self.tabela.setItem(i, 1, QTableWidgetItem(f"{rte.divisao.get(r.id, 0.0):g}"))
        self.angulo = QDoubleSpinBox(decimals=1, minimum=-180.0, maximum=180.0, suffix=" °")
        self.angulo.setObjectName("anguloProjecao")
        self.angulo.setValue(rte.angulo_projecao)
        self.soma = QLabel()
        self.tabela.itemChanged.connect(lambda _i: self._somar())
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        f = QFormLayout()
        f.addRow("Ângulo de projeção", self.angulo)
        col = QVBoxLayout(self)
        col.addLayout(f)
        col.addWidget(self.tabela)
        col.addWidget(self.soma)
        col.addWidget(botoes)
        self._somar()

    def divisao(self) -> dict[str, float]:
        saida = {}
        for i, ident in enumerate(self._ids):
            try:
                v = float(self.tabela.item(i, 1).text().replace(",", "."))
            except (AttributeError, ValueError):
                v = 0.0
            if v:
                saida[ident] = v
        return saida

    def _somar(self) -> None:
        s = sum(self.divisao().values())
        self.soma.setText(f"Soma: {s:g} %" + ("" if abs(s - 100.0) <= pl.TOLERANCIA_SOMA else "  (tem que somar 100 %)"))


# abas e grupos do EAGLPRO (Geral, Planta, Elevação, Cabos); o que ainda não existe fica desligado com a fatia
ABAS = (
    ("Geral", (("Modo", (("modo_planta", "Planta", ""), ("modo_elevacao", "Elevação", "LP.3"))),
               ("Visualizar", (("ver_rpus", "RPUs/RTEs", ""), ("ver_diagramas", "Diagramas", "LP.2"),
                               ("ver_cabos", "Cabos", "LP.5"))))),
    ("Planta", (("RPU", (("dados_rpu", "Dados de RPU", ""), ("criar_rpu", "Criar RPU", ""),
                         ("alterar_rpu", "Alterar RPU", ""), ("apagar", "Apagar", ""))),
                ("RTE", (("inserir_rte", "Inserir RTE", ""), ("divisao_rte", "Divisão de esforços", ""),
                         ("verificar_rte", "Verificar RTE", ""))),
                ("Consistência", (("consistencia", "Verificar", ""),)),
                ("Detalhamento", (("detalhar_todas", "Detalhar todas", "LP.3"),)),
                ("Hiperestático", (("hiperestatico", "Calcular hiperestático", "LP.4"),)))),
    ("Elevação", (("Elevação", (("detalhar_rpu", "Detalhar RPU", "LP.3"),)),)),
    ("Cabos", (("Gerar", (("gerar_cabos", "Gerar todos", "LP.5"),)),)),
)


class JanelaLajesProtendidas(QWidget):
    """Editor de lajes protendidas de UM pavimento (vinculado a ele)."""

    def __init__(self, projeto, edificio, pavimento_id: str, parent=None, executar=None):
        super().__init__(parent, Qt.WindowType.Window)
        self._executar = executar
        self._historico = None
        self.setObjectName("janelaLajesProtendidas")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.projeto, self.edificio = projeto, edificio
        self.pavimento = next(p for p in edificio.pavimentos if p.id == pavimento_id)
        self.setWindowTitle(f"Estructo • Editor de lajes protendidas • {edificio.nome} • {self.pavimento.nome}")
        self.proxima = pl.RegiaoProtensaoUniforme(nome=self._nome_livre("RPU", self.pavimento.rpus))
        self.botoes: dict[str, QToolButton] = {}
        self.faixa = QTabWidget()
        self.faixa.setObjectName("faixaLajesProtendidas")
        self.faixa.setMaximumHeight(96)
        acoes = {"modo_planta": lambda: None, "ver_rpus": self.area_update, "dados_rpu": self.dados_rpu,
                 "criar_rpu": self.criar_rpu, "alterar_rpu": lambda: self.alterar(self.area.selecionada),
                 "apagar": self.apagar, "inserir_rte": self.inserir_rte, "divisao_rte": self.divisao_rte,
                 "verificar_rte": self.consistencia, "consistencia": self.consistencia}
        for aba, grupos in ABAS:
            w = QWidget()
            linha = QHBoxLayout(w)
            linha.setContentsMargins(4, 2, 4, 2)
            for titulo, itens in grupos:
                caixa = QGroupBox(titulo)
                lay = QHBoxLayout(caixa)
                lay.setContentsMargins(4, 2, 4, 2)
                for chave, rotulo, fatia in itens:
                    b = QToolButton()
                    b.setObjectName(f"lp_{chave}")
                    b.setText(rotulo)
                    if fatia:
                        b.setEnabled(False)
                        b.setToolTip(f"Chega na fatia {fatia} da frente de lajes protendidas.")
                    elif chave in acoes:
                        b.clicked.connect(acoes[chave])
                    self.botoes[chave] = b
                    lay.addWidget(b)
                linha.addWidget(caixa)
            linha.addStretch(1)
            self.faixa.addTab(w, aba)
        self.faixa.setCurrentIndex(1)                       # abre no modo Planta, aba Planta
        self.area = PlantaProtendidas()
        self.area.pavimento = self.pavimento
        self.area.forma = pf.forma(edificio, self.pavimento)
        self.area.pontosConcluidos.connect(self._pontos_concluidos)
        self.area.contornoDaRpu.connect(self._rte_da_rpu)
        self.area.alterarPedido.connect(self.alterar)
        self.area.selecaoMudou.connect(self._estado)
        self.mensagens = QListWidget()
        self.mensagens.setObjectName("mensagensLajesProtendidas")
        self.mensagens.setMaximumHeight(90)
        self.rodape = QLabel()
        self.rodape.setObjectName("rodapeLajesProtendidas")
        col = QVBoxLayout(self)
        col.addWidget(self.faixa)
        col.addWidget(self.area, 1)
        col.addWidget(self.mensagens)
        col.addWidget(self.rodape)
        for tecla, acao in ((QKeySequence.StandardKey.Undo, self.desfazer), (QKeySequence.StandardKey.Redo, self.refazer),
                            (QKeySequence(Qt.Key.Key_Escape), self.cancelar),
                            (QKeySequence(Qt.Key.Key_Delete), self.apagar)):
            QShortcut(tecla, self, activated=acao)
        self.resize(1400, 900)
        self._estado()
        self.consistencia(mostrar_vazio=False)

    # --- utilidades
    @staticmethod
    def _nome_livre(prefixo: str, lista) -> str:
        usados = {x.nome for x in lista}
        n = 1
        while f"{prefixo} {n}" in usados:
            n += 1
        return f"{prefixo} {n}"

    def area_update(self) -> None:
        self.area.update()

    def _estado(self) -> None:
        sel = self.area.selecionada
        self.botoes["alterar_rpu"].setEnabled(sel is not None)
        self.botoes["apagar"].setEnabled(sel is not None)
        self.botoes["divisao_rte"].setEnabled(isinstance(sel, pl.RegiaoTransferenciaEsforcos))
        if not self.area.modo:
            self.rodape.setText(
                f"{len(self.pavimento.rpus)} RPU(s), {len(self.pavimento.rtes)} RTE(s). Clique escolhe; duplo clique "
                "altera; Delete apaga; Ctrl+Z desfaz." + ("" if self.pavimento.protendido else
                                                          "  Pavimento sem a marca de protendido."))

    def _executar_dif(self, dif) -> bool:
        """Pela janela principal (pilha de desfazer do projeto) quando há; senão por um histórico desta janela."""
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
                    self._historico = cm.Historico(self.projeto)
                self._historico.executar(dif)
                ok = True
        except cm.ComandoRecusado as recusa:
            self.rodape.setText(f"Não foi possível: {recusa}")
            return False
        if ok is not False:
            self.rodape.setText(dif.descricao)
        self.area.update()
        return ok is not False

    # --- RPU
    def dados_rpu(self) -> DialogoDadosRpu:
        d = DialogoDadosRpu(self.proxima, parent=self)
        d.accepted.connect(lambda: [setattr(self.proxima, k, v) for k, v in d.valores().items()])
        d.open()
        return d

    def criar_rpu(self) -> None:
        self.area.cancelar()
        self.area.modo = "rpu"
        self.area.setFocus()
        self.rodape.setText(f"Criar {self.proxima.nome}: clique os pontos da linha da RPU; Enter ou botão direito "
                            "conclui; Esc cancela.")

    def inserir_rte(self) -> None:
        self.area.cancelar()
        self.area.modo = "rte"
        self.area.setFocus()
        self.rodape.setText("Inserir RTE: clique os pontos do contorno (no mínimo 3); Enter ou botão direito conclui; "
                            "«C» e um clique numa RPU toma o contorno dela; Esc cancela.")

    def _pontos_concluidos(self, modo: str, pontos: list) -> None:
        if modo == "rpu":
            self.criar_rpu_com(pontos)
        elif modo == "rte":
            self.criar_rte_com(pontos)

    def criar_rpu_com(self, pontos: list) -> bool:
        if len(pontos) < 2:
            self.rodape.setText("A RPU precisa de pelo menos 2 pontos.")
            return False
        import copy
        nova = copy.deepcopy(self.proxima)
        nova.id = pl.RegiaoProtensaoUniforme().id
        nova.pontos = [tuple(p) for p in pontos]
        nova.nome = self.proxima.nome if self.proxima.nome not in {r.nome for r in self.pavimento.rpus} \
            else self._nome_livre("RPU", self.pavimento.rpus)
        ok = self._executar_dif(cm.criar(self.edificio, nova, self.pavimento.id))
        if ok:
            self.proxima.nome = self._nome_livre("RPU", self.pavimento.rpus)
            self.area.selecionada = nova
            self._estado()
        return ok

    def alterar(self, obj) -> None:
        if isinstance(obj, pl.RegiaoProtensaoUniforme):
            d = DialogoDadosRpu(obj, f"Alterar {obj.nome}", parent=self)
            d.accepted.connect(lambda: self._executar_dif(cm.alterar(self.edificio, obj.id, **d.valores(),
                                                                       hiperestatico_calculado=False)))
            d.open()
        elif isinstance(obj, pl.RegiaoTransferenciaEsforcos):
            self.divisao_rte()

    def apagar(self) -> None:
        sel = self.area.selecionada
        if sel is None:
            return
        if self._executar_dif(cm.apagar(self.edificio, [sel.id])):
            self.area.selecionada = None
            self._estado()

    # --- RTE
    def criar_rte_com(self, pontos: list, divisao: dict | None = None) -> bool:
        if len(pontos) < 3:
            self.rodape.setText("A RTE precisa de pelo menos 3 pontos.")
            return False
        from estructo.geometria import poligonos as pg
        if divisao is None:          # as RPUs cujo meio cai dentro dela, em partes iguais
            dentro = [r for r in self.pavimento.rpus if len(r.pontos) >= 2
                      and pg.ponto_no_poligono(pl._ponto_medio(r.pontos), pontos) != pg.FORA]
            divisao = {r.id: round(100.0 / len(dentro), 4) for r in dentro} if dentro else {}
        rte = pl.RegiaoTransferenciaEsforcos(nome=self._nome_livre("RTE", self.pavimento.rtes),
                                             contorno=[tuple(p) for p in pontos], divisao=divisao)
        ok = self._executar_dif(cm.criar(self.edificio, rte, self.pavimento.id))
        if ok:
            self.area.selecionada = rte
            self._estado()
        return ok

    def _rte_da_rpu(self, rpu) -> None:
        self.area.cancelar()
        self.criar_rte_com(pl.contorno(rpu), {rpu.id: 100.0})

    def divisao_rte(self) -> DialogoDivisao | None:
        rte = self.area.selecionada
        if not isinstance(rte, pl.RegiaoTransferenciaEsforcos):
            return None
        d = DialogoDivisao(rte, self.pavimento.rpus, parent=self)
        d.accepted.connect(lambda: self._executar_dif(cm.alterar(self.edificio, rte.id, divisao=d.divisao(),
                                                                   angulo_projecao=float(d.angulo.value()))))
        d.open()
        return d

    # --- consistência, desfazer
    def consistencia(self, mostrar_vazio: bool = True) -> list:
        problemas = pl.consistencia(self.pavimento)
        self.mensagens.clear()
        erros = sum(1 for g, _, _ in problemas if g == "erro")
        avisos = len(problemas) - erros
        for g, _i, m in problemas:
            self.mensagens.addItem(f"{'ERRO' if g == 'erro' else 'Aviso'}: {m}")
        if mostrar_vazio or problemas:
            self.rodape.setText(f"Consistência: {avisos:03d} aviso(s) / {erros:03d} erro(s)")
        return problemas

    def cancelar(self) -> None:
        self.area.cancelar()
        self._estado()

    def desfazer(self) -> None:
        if self._historico is not None and self._historico.pode_desfazer:
            self._historico.desfazer()
        else:
            w = self.parent()
            if w is not None and hasattr(w, "pilha_desfazer"):
                w.pilha_desfazer.undo()
        self.area.selecionada = None
        self._estado()
        self.area.update()

    def refazer(self) -> None:
        if self._historico is not None and self._historico.pode_refazer:
            self._historico.refazer()
        else:
            w = self.parent()
            if w is not None and hasattr(w, "pilha_desfazer"):
                w.pilha_desfazer.redo()
        self._estado()
        self.area.update()
