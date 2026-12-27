"""Fatia 1 (17/11/2026): visualizador de grelha do pavimento (modo «Piso», em planta), como o visualizador de grelhas
do TQS: área gráfica com as barras, os nós e os apoios; barra de seleção do pavimento, do caso ou combinação e do
resultado (cargas, momento fletor, cortante, torçor, deslocamento, reações); árvore dos elementos; painel com os dados
do elemento escolhido (tabela das estações). A grelha é vista e analisada por pavimento (Eng. Rodrigo, 17/11/2026).
Pedidos de 22/11/2026 (aberto também do editor de armaduras): esforços das lajes por barra da grelha ou por metro de
seção, e as envoltórias de máximos e de mínimos de cada finalidade na lista de casos e combinações. Fatia 4 de lajes
(«faixas como o TQS»): a aba «Memória da laje» mostra o caminho de cada armadura, do pico da grelha à barra; as
faixas ficam sobre a planta do pavimento (`faixas_lajes`, pedido de 22/11).

O dado vem de `estructo.analitico.visualizador_grelha` (sem Qt); esta tela só pinta. Valores na unidade de
apresentação do projeto (tf, tf·m e cm no perfil TQS). Fundo escuro, como a área gráfica do TQS.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QPushButton, QSlider, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.analitico import visualizador_grelha as vg
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

RESULTADOS = (("Cargas", "P"), ("Momento fletor", "M"), ("Força cortante", "V"), ("Momento torçor", "T"),
              ("Deslocamentos", "w"), ("Reações", "R"))
COR_VIGA, COR_LAJE, COR_NO, COR_APOIO = QColor("#F2D95A"), QColor("#4A78F0"), QColor("#C9D3E0"), QColor("#F08A3C")
COR_POS, COR_NEG, COR_TEXTO = QColor(232, 92, 80), QColor(80, 160, 232), QColor("#E8EDF3")
FUNDO = QColor(CORES.fundo_vista_escuro)
SEM_ELEMENTO = "Clique numa barra ou num elemento da árvore"
CONTEUDO_LEVE_S = 0.05             # acima disto, o conteúdo do modelo só é conferido com a janela em uso


def _fmt(v: float, casas: int = 2) -> str:
    v = round(v, casas)
    return un.formatar_numero(v + 0.0 if v != 0 else 0.0, casas)     # sem «-0,00»


def _apresentar(valor: float, grandeza: str) -> tuple[float, str]:
    nome = vg.GRANDEZAS[grandeza][1] if grandeza in vg.GRANDEZAS else grandeza
    if nome == "comprimento":                    # deslocamentos em cm, como o TQS
        return valor * 100.0, "cm"
    u = un.unidade_de_apresentacao(nome)
    return un.de_interna(valor, nome, u), u


class AreaGrelha(QWidget):
    """A planta da grelha com o diagrama escolhido; clique numa barra escolhe o elemento."""
    elementoClicado = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("areaGrelha")
        self.setMinimumSize(200, 200)
        self.cena: vg.CenaGrelha | None = None
        self.resultado = "M"
        self.cargas: list[vg.CargaPlanta] | None = []      # None: envoltória, sem carga própria
        self.escala = 1.0
        self.mostrar_valores = True
        self.mostrar = {"viga": True, "laje": True}
        self.selecionado = ""
        self.por_metro = False
        self._t = None

    # --- transformação planta → tela
    def _transformacao(self):
        if not self.cena or not self.cena.barras:
            return None
        xs = [p[0] for b in self.cena.barras for p in (b.a, b.b)]
        ys = [p[1] for b in self.cena.barras for p in (b.a, b.b)]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
        margem = 90.0
        k = min((self.width() - 2 * margem) / w, (self.height() - 2 * margem) / h)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return k, cx, cy

    def _p(self, x: float, y: float) -> QPointF:
        k, cx, cy = self._t
        return QPointF(self.width() / 2 + (x - cx) * k, self.height() / 2 - (y - cy) * k)

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), FUNDO)
        self._t = self._transformacao()
        if self._t is None:
            pintor.setPen(COR_TEXTO)
            pintor.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Pavimento sem grelha (sem vigas nem lajes)")
            return
        fonte = QFont("Segoe UI", 9)
        pintor.setFont(fonte)
        if self.resultado in vg.GRANDEZAS:
            self._diagramas(pintor)
        self._barras(pintor)
        self._apoios(pintor)
        if self.resultado == "P":
            self._cargas(pintor)
        self._legenda(pintor)

    def _visivel(self, b) -> bool:
        return self.mostrar.get(b.tipo, True)

    def _barras(self, pintor: QPainter) -> None:
        for b in self.cena.barras:
            if not self._visivel(b):
                continue
            cor = COR_VIGA if b.tipo == "viga" else COR_LAJE
            largura = 2.6 if b.elemento_id == self.selecionado and self.selecionado else 1.6
            if b.elemento_id == self.selecionado and self.selecionado:
                cor = QColor(CORES.selecao_vista)
            pintor.setPen(QPen(cor, largura))
            pintor.drawLine(self._p(*b.a), self._p(*b.b))
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(COR_NO)
            for q in (b.a, b.b):
                pintor.drawEllipse(self._p(*q), 2.2, 2.2)
        nomes = {}
        for b in self.cena.barras:
            if b.nome and self._visivel(b):
                nomes.setdefault(b.nome, []).append(b)
        pintor.setPen(COR_TEXTO)
        for nome, bs in nomes.items():
            meio = bs[len(bs) // 2]
            p = self._p((meio.a[0] + meio.b[0]) / 2, (meio.a[1] + meio.b[1]) / 2)
            pintor.drawText(p + QPointF(-30, -14 if self.resultado not in vg.GRANDEZAS else 34), nome)

    def _apoios(self, pintor: QPainter) -> None:
        escritos: list[QPointF] = []                  # dois apoios quase no mesmo ponto: um texto embaixo do outro
        for a in self.cena.apoios:
            p = self._p(*a.p)
            tri = QPolygonF([p, p + QPointF(-8, 13), p + QPointF(8, 13)])
            pintor.setPen(QPen(COR_APOIO, 1.4))
            pintor.setBrush(QBrush(COR_APOIO if a.tipo == "rigido" else Qt.BrushStyle.NoBrush))
            pintor.drawPolygon(tri)
            if a.tipo == "mola":
                pintor.drawLine(p + QPointF(-8, 17), p + QPointF(8, 17))
            if self.resultado == "R":
                v, u = _apresentar(a.fz, "V")
                seta_topo = p + QPointF(0, 56)
                pintor.setPen(QPen(COR_POS, 2))
                pintor.drawLine(p + QPointF(0, 18), seta_topo)
                pintor.drawLine(p + QPointF(0, 18), p + QPointF(-5, 27))
                pintor.drawLine(p + QPointF(0, 18), p + QPointF(5, 27))
                pintor.setPen(COR_TEXTO)
                onde = seta_topo + QPointF(-34, 16)
                while any(abs(onde.x() - q.x()) < 90 and abs(onde.y() - q.y()) < 30 for q in escritos):
                    onde = onde + QPointF(0, 32)
                escritos.append(onde)
                pintor.drawText(onde, f"Rz = {_fmt(v)} {u}")
                m, um = _apresentar(math.hypot(a.mx, a.my), "M")
                if abs(m) > 1e-6:
                    pintor.drawText(onde + QPointF(0, 15), f"M = {_fmt(m)} {um}")

    def _cargas(self, pintor: QPainter) -> None:
        if self.cargas is None:
            pintor.setPen(COR_TEXTO)
            pintor.drawText(QPointF(14, 38), "Escolha um caso ou uma combinação para ver as cargas")
            return
        u, up = un.unidade_de_apresentacao("forca_por_comprimento"), un.unidade_de_apresentacao("forca")
        barras = {b.id: b for b in self.cena.barras}
        feitos = set()
        for cg in self.cargas:
            barra = barras.get(cg.barra_id)
            if barra is not None and not self._visivel(barra):
                continue
            a, c = self._p(*cg.a), self._p(*cg.b)
            pintor.setPen(QPen(COR_POS, 1.2))
            if cg.tipo == "ponto":
                sobe = 34.0 if cg.valor > 0 else 3.0            # para baixo: a ponta da seta no ponto da carga
                ponta, cauda = a + QPointF(0, sobe - 37), a + QPointF(0, -sobe)
                lado = 5 if ponta.y() < cauda.y() else -5
                pintor.drawLine(cauda, ponta)
                for dx in (-3, 3):
                    pintor.drawLine(ponta, ponta + QPointF(dx, lado))
                texto = f"P = {_fmt(un.de_interna(cg.valor, 'forca', up))} {up}"
                onde = a + QPointF(-20, -42)
            else:
                d = c - a
                L = math.hypot(d.x(), d.y()) or 1.0
                n = QPointF(-d.y() / L, d.x() / L)
                if n.y() > 0:
                    n = -n
                h = 22.0
                pintor.drawLine(a + n * h, c + n * h)
                for k in range(0, 5):
                    p = a + d * (k / 4)
                    pintor.drawLine(p + n * h, p + n * 3)
                    pintor.drawLine(p + n * 3, p + n * 8 + QPointF(n.y(), -n.x()) * 3)
                texto = f"q = {_fmt(un.de_interna(cg.valor, 'forca_por_comprimento', u))} {u}"
                onde = (a + c) / 2 + n * (h + 8) + QPointF(-30, 0)
            chave = (barra.elemento_id if barra is not None else cg.a, cg.tipo, round(cg.valor, 6))
            if chave not in feitos:
                feitos.add(chave)
                pintor.setPen(COR_TEXTO)
                pintor.drawText(onde, texto)

    def _diagramas(self, pintor: QPainter) -> None:
        c = self.cena
        maior = max(abs(c.maximo), abs(c.minimo)) or 1.0
        k = self._t[0]
        base_px = 70.0 * self.escala
        for b in c.barras:
            d = c.diagramas.get(b.id)
            if d is None or not self._visivel(b):
                continue
            a, q = self._p(*b.a), self._p(*b.b)
            dx, dy = q.x() - a.x(), q.y() - a.y()
            L = math.hypot(dx, dy) or 1.0
            u = QPointF(dx / L, dy / L)
            nrm = QPointF(-u.y(), u.x())
            if nrm.y() < 0:                              # positivo para baixo da barra na tela, como o TQS desenha M
                nrm = -nrm
            caminho = QPainterPath(a)
            pts = []
            for p in d.pontos:
                base = a + u * (p.t * k)
                topo = base + nrm * (p.valor / maior * base_px)
                pts.append((base, topo, p.valor))
                caminho.lineTo(topo)
            caminho.lineTo(q)
            caminho.closeSubpath()
            sinal_medio = sum(p.valor for p in d.pontos)
            cor = COR_POS if sinal_medio >= 0 else COR_NEG
            preench = QColor(cor)
            preench.setAlpha(70)
            pintor.setPen(QPen(cor, 1.3))
            pintor.setBrush(preench)
            pintor.drawPath(caminho)
        if self.mostrar_valores:
            self._valores_extremos(pintor, base_px, maior)

    def _valores_extremos(self, pintor: QPainter, base_px: float, maior: float) -> None:
        """Máximo e mínimo de cada elemento (os pontos especiais do diagrama do TQS)."""
        c, k = self.cena, self._t[0]
        por_elemento: dict[str, list] = {}
        for b in c.barras:
            d = c.diagramas.get(b.id)
            if d is not None and self._visivel(b):
                for p in d.pontos:
                    por_elemento.setdefault(b.elemento_id or b.id, []).append((b, p))
        pintor.setPen(COR_TEXTO)
        for _el, pares in por_elemento.items():
            escolhidos = {id(max(pares, key=lambda x: x[1].valor)): max(pares, key=lambda x: x[1].valor),
                          id(min(pares, key=lambda x: x[1].valor)): min(pares, key=lambda x: x[1].valor)}
            for b, p in escolhidos.values():
                if abs(p.valor) < 1e-9:
                    continue
                a, q = self._p(*b.a), self._p(*b.b)
                dx, dy = q.x() - a.x(), q.y() - a.y()
                L = math.hypot(dx, dy) or 1.0
                u = QPointF(dx / L, dy / L)
                nrm = QPointF(-u.y(), u.x())
                if nrm.y() < 0:
                    nrm = -nrm
                topo = a + u * (p.t * k) + nrm * (p.valor / maior * base_px)
                v, unid = _apresentar(p.valor, c.grandeza)
                pintor.drawText(topo + QPointF(-24, 14 if p.valor >= 0 else -6), f"{_fmt(v)}")

    def _legenda(self, pintor: QPainter) -> None:
        pintor.setPen(COR_TEXTO)
        c = self.cena
        titulo = dict((g, r) for r, g in RESULTADOS)[self.resultado]
        linhas = [f"{titulo} • {c.combinacao}"]
        if self.resultado in vg.GRANDEZAS:
            mx, u = _apresentar(c.maximo, c.grandeza)
            mn, _ = _apresentar(c.minimo, c.grandeza)
            pm = "/m nas lajes" if getattr(self, "por_metro", False) and c.grandeza != "w" else ""
            linhas.append(f"máx. {_fmt(mx)}  mín. {_fmt(mn)}  ({u}{pm})")
        for i, t in enumerate(linhas):
            pintor.drawText(QPointF(14, 22 + 16 * i), t)
        pintor.setPen(QColor(CORES.ambar))
        pintor.drawText(QPointF(14, self.height() - 12), vg.AVISO)

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if self._t is None or not self.cena:
            return
        p = evento.position()
        melhor, dist = "", 10.0
        for b in self.cena.barras:
            if not self._visivel(b):
                continue
            a, q = self._p(*b.a), self._p(*b.b)
            d = _dist_segmento(p, a, q)
            if d < dist:
                melhor, dist = b.elemento_id, d
        if melhor:
            self.elementoClicado.emit(melhor)


def _dist_segmento(p: QPointF, a: QPointF, b: QPointF) -> float:
    dx, dy = b.x() - a.x(), b.y() - a.y()
    L2 = dx * dx + dy * dy or 1.0
    t = max(0.0, min(1.0, ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / L2))
    return math.hypot(p.x() - (a.x() + t * dx), p.y() - (a.y() + t * dy))


class VisualizadorGrelha(QWidget):
    """Janela do visualizador de grelha do pavimento."""

    def __init__(self, projeto, edificio, pavimento_id: str | None = None, resultado: str = "M", parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("visualizadorGrelha")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.projeto, self.edificio = projeto, edificio
        self.setWindowTitle(f"Estructo • Visualizador de grelha • {edificio.nome}")
        self.proc = None
        self._cache: dict[str, object] = {}
        self._conteudos: dict[str, str] = {}      # pavimento → conteúdo do modelo (`_conteudo`) na solução
        self._aberto = ""                         # o pavimento que está na tela
        self._revisao_vista = self._revisao_conferida = projeto.revisao
        self._tempo_do_conteudo = 0.0
        self._lajes: dict[str, object] = {}       # pavimento → lajes.processamento.ProcessamentoLajes

        topo = QHBoxLayout()
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("pavimentoGrelha")
        for pav in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            if pav.vigas or pav.lajes:
                self.pavimento.addItem(pav.nome, pav.id)
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoGrelha")
        self.combinacao.setMinimumWidth(240)
        self.resultado = QComboBox()
        self.resultado.setObjectName("resultadoGrelha")
        for rotulo, chave in RESULTADOS:
            self.resultado.addItem(rotulo, chave)
        self.vigas, self.lajes = QCheckBox("Vigas"), QCheckBox("Lajes")
        for c in (self.vigas, self.lajes):
            c.setChecked(True)
        self.unidade_laje = QComboBox()
        self.unidade_laje.setObjectName("esforcosLaje")
        self.unidade_laje.addItem("Por barra da grelha", False)
        self.unidade_laje.addItem("Por metro de seção", True)
        self.unidade_laje.setToolTip("Esforços das barras de laje: o da barra da grelha ou dividido pela largura "
                                     "tributária dela (por metro de seção)")
        self.valores = QCheckBox("Valores")
        self.valores.setChecked(True)

        self.escala = QSlider(Qt.Orientation.Horizontal)
        self.escala.setRange(20, 300)
        self.escala.setValue(100)
        self.escala.setFixedWidth(110)
        for rotulo, w in (("Pavimento", self.pavimento), ("Caso ou combinação", self.combinacao),
                          ("Resultado", self.resultado), ("Lajes", self.unidade_laje)):
            topo.addWidget(QLabel(rotulo))
            topo.addWidget(w)
        topo.addSpacing(12)
        topo.addWidget(self.vigas)
        topo.addWidget(self.lajes)
        topo.addWidget(self.valores)
        topo.addWidget(QLabel("Escala do diagrama"))
        topo.addWidget(self.escala)
        topo.addStretch(1)

        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreGrelha")
        self.arvore.setHeaderLabel("Elementos do pavimento")
        self.area = AreaGrelha()
        self.botao_recalcular = QPushButton("O modelo mudou: recalcular a grelha")     # como o visualizador de esforços (PRE.10e)
        self.botao_recalcular.setObjectName("recalcularGrelha")
        self.botao_recalcular.setToolTip("Os resultados na tela são os de antes da última alteração do modelo.")
        pintar(self.botao_recalcular, lambda: f"background: {CORES.ambar_fundo}; color: #5A3B00; border: 1px solid {CORES.ambar};"
                                         " padding: 2px 8px; border-radius: 3px;")
        self.botao_recalcular.clicked.connect(lambda: self.carregar())
        self.botao_recalcular.hide()
        self.titulo_dados = QLabel(SEM_ELEMENTO)
        self.titulo_dados.setWordWrap(True)
        self.titulo_dados.setStyleSheet("font-weight: 600;")
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaGrelha")
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        dados = QWidget()
        dl = QVBoxLayout(dados)
        dl.setContentsMargins(6, 6, 6, 6)
        dl.addWidget(self.botao_recalcular)
        dl.addWidget(QLabel("Dados do elemento"))
        dl.addWidget(self.titulo_dados)
        self.memoria = QPlainTextEdit()
        self.memoria.setObjectName("memoriaLaje")
        self.memoria.setReadOnly(True)
        self.memoria.setPlaceholderText("Escolha uma laje para ver a memória do dimensionamento")
        self.abas = QTabWidget()
        self.abas.addTab(self.tabela, "Estações")
        self.abas.addTab(self.memoria, "Memória da laje")
        dl.addWidget(self.abas, 1)

        divisao = QSplitter(Qt.Orientation.Horizontal)
        divisao.addWidget(self.arvore)
        divisao.addWidget(self.area)
        divisao.addWidget(dados)
        divisao.setStretchFactor(1, 1)
        divisao.setSizes([220, 900, 360])
        col = QVBoxLayout(self)
        col.addLayout(topo)
        col.addWidget(divisao, 1)

        self.pavimento.currentIndexChanged.connect(lambda _i: self.carregar())
        self.combinacao.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.resultado.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.unidade_laje.currentIndexChanged.connect(lambda _i: self.redesenhar())
        for c in (self.vigas, self.lajes, self.valores):
            c.toggled.connect(lambda _v: self.redesenhar())
        self.abas.currentChanged.connect(lambda _i: self._atualizar_laje())
        self.escala.valueChanged.connect(lambda _v: self.redesenhar())
        self.area.elementoClicado.connect(self.escolher)
        self.arvore.itemClicked.connect(lambda it, _c: self.escolher(it.data(0, Qt.ItemDataRole.UserRole) or ""))
        if pavimento_id:
            i = self.pavimento.findData(pavimento_id)
            if i >= 0:
                self.pavimento.setCurrentIndex(i)
        self.resultado.setCurrentIndex(max(0, self.resultado.findData(resultado)))
        self.resize(1500, 860)
        self.carregar()
        relogio = QTimer(self)                    # a janela não é modal: o modelo muda com ela aberta
        relogio.timeout.connect(self.conferir_modelo)
        relogio.start(700)

    # --- dados
    def _conteudo(self) -> str:
        """O que a análise lê do modelo; sem conversão possível, cada revisão conta como outro modelo."""
        from estructo.execucao_global import chave_do_portico
        inicio = time.perf_counter()
        conteudo = chave_do_portico(self.projeto, self.edificio) or f"revisão {self.projeto.revisao}"
        self._tempo_do_conteudo = time.perf_counter() - inicio
        return conteudo

    def conferir_modelo(self) -> None:
        """Os resultados na tela são de outro conteúdo do modelo: o botão oferece o cálculo; desfeita a mudança, ele some. Só confere
        quando os comandos param por uma volta do relógio e, com o modelo pesado, com esta janela em uso (quem modela não espera)."""
        from estructo_ui.janelas import em_segundo_plano
        if em_segundo_plano.em_curso:
            return
        revisao = self.projeto.revisao
        if self._revisao_vista != revisao:
            self._revisao_vista = revisao
        elif self._revisao_conferida != revisao and (self._tempo_do_conteudo <= CONTEUDO_LEVE_S or self.isActiveWindow()):
            self._revisao_conferida = revisao
            self.botao_recalcular.setVisible(self._conteudos.get(self._aberto) != self._conteudo())

    def _nomes(self) -> dict[str, str]:
        pav = self._pav()
        return {e.id: e.nome for e in [*pav.vigas, *pav.lajes]} if pav else {}

    def _pav(self):
        pid = self.pavimento.currentData()
        return next((p for p in self.edificio.pavimentos if p.id == pid), None)

    def carregar(self) -> None:
        pid = self.pavimento.currentData()
        if not pid:
            return
        revisao, conteudo = self.projeto.revisao, self._conteudo()
        if self._conteudos.get(pid) != conteudo:         # nova, ou de antes de uma mudança no modelo
            try:
                proc = self._resolver(pid)
            except Exception as erro:
                if self.proc is None:                    # a janela nem abriu: quem chamou mostra o motivo
                    raise
                self.pavimento.blockSignals(True)        # a lista volta ao pavimento que está na tela
                nome = self.pavimento.currentText()
                self.pavimento.setCurrentIndex(self.pavimento.findData(self._aberto))
                self.pavimento.blockSignals(False)
                self.titulo_dados.setText(f"{nome}: grelha não resolvida: {erro or type(erro).__name__}")
                return
            self._cache[pid], self._conteudos[pid] = proc, conteudo
            self._lajes.pop(pid, None)
        antes = self.combinacao.currentText() if pid == self._aberto else ""        # recalculado: a mesma combinação
        self.proc, self._aberto = self._cache[pid], pid
        self._revisao_vista = self._revisao_conferida = revisao
        self.botao_recalcular.hide()
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        self._envoltorias = vg.envoltorias(self.proc.combinacoes)
        for i, e in enumerate(self._envoltorias):
            self.combinacao.addItem(e.nome, ("env", i))
        for c in self.proc.combinacoes:
            self.combinacao.addItem(f"{c.nome} ({c.finalidade})", ("comb", c.nome))
        for c in self.proc.snapshot.casos:
            self.combinacao.addItem(f"Caso {c.id}", ("caso", c.id))
        self.combinacao.setCurrentIndex(max(0, self.combinacao.findText(antes)) if antes else 0)
        self.combinacao.blockSignals(False)
        self._arvore()
        if self.area.selecionado not in self._nomes():       # elemento de outro pavimento, ou apagado
            self.area.selecionado = ""
            self.tabela.setRowCount(0)
            self.memoria.setPlainText("")
        if not self.area.selecionado:
            self.titulo_dados.setText(SEM_ELEMENTO)
        self.redesenhar()

    def _resolver(self, pid: str):
        from estructo.vigas import processamento as pr
        from estructo_ui import resultado_do_global as rg
        from estructo_ui.janelas import em_segundo_plano
        # RR.10: a grelha do último global, com o modelo igual, sem resolver
        do_global = rg.grelha_do_global(self.projeto, self.edificio, pid, self)
        if do_global is not None:
            return do_global
        # IU.F6 (04/12/2026): a montagem e a solução da grelha (1–2 s num edifício grande) em segundo plano, com a janela de
        # andamento; a interface não fica parada
        return em_segundo_plano.executar(lambda: pr.resolver_grelha(self.projeto, self.edificio, pid),
                                         "Resolvendo a grelha do pavimento…", self)

    def _arvore(self) -> None:
        self.arvore.clear()
        pav = self._pav()
        raiz = QTreeWidgetItem([pav.nome])
        self.arvore.addTopLevelItem(raiz)
        for rotulo, lista in (("Vigas", pav.vigas), ("Lajes", pav.lajes)):
            grupo = QTreeWidgetItem([f"{rotulo} ({len(lista)})"])
            raiz.addChild(grupo)
            for e in sorted(lista, key=lambda x: x.nome):
                it = QTreeWidgetItem([e.nome])
                it.setData(0, Qt.ItemDataRole.UserRole, e.id)
                grupo.addChild(it)
        self.arvore.expandAll()

    def _combinacao(self):
        tipo, nome = self.combinacao.currentData()
        if tipo == "env":
            return self._envoltorias[nome]
        return self.proc.combinacao(nome) if tipo == "comb" else vg.combinacao_do_caso(nome)

    @property
    def por_metro(self) -> bool:
        return bool(self.unidade_laje.currentData())

    def redesenhar(self) -> None:
        if self.proc is None:
            return
        res = self.resultado.currentData()
        c = self._combinacao()
        grandeza = res if res in vg.GRANDEZAS else "M"
        tipos = tuple(t for t, cb in (("viga", self.vigas), ("laje", self.lajes)) if cb.isChecked())
        self.area.cena = vg.cena(self.proc.snapshot, self.proc.resultados, c, grandeza, self.proc.pavimento_id,
                                 self._nomes(), tipos=tipos, por_metro=self.por_metro)
        self.area.por_metro = self.por_metro
        self.area.resultado = res
        self.area.mostrar = {"viga": self.vigas.isChecked(), "laje": self.lajes.isChecked()}
        self.area.mostrar_valores = self.valores.isChecked()
        self.area.escala = self.escala.value() / 100.0
        self.area.cargas = None if isinstance(c, vg.Envoltoria) else vg.cargas_em_planta(self.proc.snapshot, c) if res == "P" else []
        self.area.update()
        if self.area.selecionado:
            self.escolher(self.area.selecionado)

    def escolher(self, elemento_id: str) -> None:
        if not elemento_id or self.proc is None:
            return
        self.area.selecionado = elemento_id
        self.area.update()
        nome = self._nomes().get(elemento_id, elemento_id)
        c = self._combinacao()
        barras = vg.barras_do_elemento(self.proc.snapshot, elemento_id)
        linhas = vg.consulta(self.proc.snapshot, self.proc.resultados, c, barras, por_metro=self.por_metro)
        pm = "/m" if self.por_metro and any(e.id == elemento_id for e in (self._pav().lajes if self._pav() else ())) \
            else ""
        um = un.unidade_de_apresentacao("momento") + pm
        uf = un.unidade_de_apresentacao("forca") + pm
        self.titulo_dados.setText(f"{nome} • {c.nome} • {len(barras)} barra(s) da grelha")
        self.tabela.setHorizontalHeaderLabels(["s (m)", f"M ({um})", f"V ({uf})", f"T ({um})", "w (cm)"])
        self.tabela.setRowCount(len(linhas))
        for i, ln in enumerate(linhas):
            vals = (_fmt(ln.s, 2), _fmt(_apresentar(ln.m, "M")[0]), _fmt(_apresentar(ln.v, "V")[0]),
                    _fmt(_apresentar(ln.t, "T")[0]), _fmt(ln.w * 100, 3))
            for j, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        for i in range(self.arvore.topLevelItemCount()):
            raiz = self.arvore.topLevelItem(i)
            for g in range(raiz.childCount()):
                grupo = raiz.child(g)
                for k in range(grupo.childCount()):
                    it = grupo.child(k)
                    it.setSelected(it.data(0, Qt.ItemDataRole.UserRole) == elemento_id)
        self._atualizar_laje()

    # --- faixas e memória da laje (fatia 4 de lajes)
    def processamento_lajes(self):
        """As lajes do pavimento processadas sobre a grelha já resolvida (uma vez por pavimento)."""
        from estructo.lajes import processamento as lp
        pid = self.pavimento.currentData()
        if pid not in self._lajes:
            self._lajes[pid] = lp.processar_pavimento(self.projeto, self.edificio, pid, proc=self.proc)
        return self._lajes[pid]

    def _atualizar_laje(self) -> None:
        from estructo.lajes import memoria as me
        sel = self.area.selecionado
        pav = self._pav()
        e_laje = bool(sel) and pav is not None and any(x.id == sel for x in pav.lajes)
        quer = self.abas.currentWidget() is self.memoria
        if not (e_laje and quer and self.proc is not None):
            if not e_laje:
                self.memoria.setPlainText("")
            self.area.update()
            return
        res = self.processamento_lajes()
        lpj = res.lajes.get(sel)
        if lpj is None:
            txt = "Laje fora do processamento de lajes maciças"
        else:
            txt = me.texto(me.memoria_laje(lpj, res.lajes))
        self.memoria.setPlainText(txt)
        self.area.update()
