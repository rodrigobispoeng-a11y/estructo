"""Janelas da LP.3c2 do editor de lajes protendidas: «Detalhar todas», relatório geral e «Catálogo de perfis».

Arranjo das janelas do EAGLPRO do TQS (capturas 16–18 e 27 do levantamento de 05/12/2026, só o arranjo; cores e fontes
do Estructo): «Detalhar/Calcular RPUs» com as três opções, o quadro que explica a opção escolhida e a caixa «Gravar
relatório geral»; «Catálogo de perfis» com o desenho do perfil escolhido em cima, a tabela (Perfil, Título, Número de
pontos, Comprimento) e, embaixo, «Remover perfil», «Copiar seção», «Espelhar perfil» e «Transladar perfil».
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QPushButton, QRadioButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)

from estructo.lajes import detalhar_rpus as dt
from estructo.lajes import visualizar as lv

PRETO, VERDE, BRANCO, AMARELO = QColor("#000000"), QColor(lv.COR_TEXTO), QColor("#E8E8E8"), QColor("#F2D95A")


class DialogoDetalharTodas(QDialog):
    """«Detalhar/Calcular RPUs»: opção (0, 1, 2 de `detalhar_rpus.OPCOES`; padrão «Apenas as alteradas») e «Gravar
    relatório geral»."""

    def __init__(self, parent=None, resumo: str = ""):
        super().__init__(parent)
        self.setObjectName("dialogoDetalharTodas")
        self.setWindowTitle("Detalhar/Calcular RPUs")
        lay = QVBoxLayout(self)
        caixa = QGroupBox("Detalhar")
        cl = QVBoxLayout(caixa)
        self.grupo = QButtonGroup(self)
        for i, texto in enumerate(dt.OPCOES):
            b = QRadioButton(texto)
            b.setObjectName(f"detalhar_opcao_{i}")
            self.grupo.addButton(b, i)
            cl.addWidget(b)
        lay.addWidget(caixa)
        self.explicacao = QLabel()
        self.explicacao.setObjectName("detalhar_explicacao")
        self.explicacao.setWordWrap(True)
        self.explicacao.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.explicacao.setMinimumSize(360, 220)
        self.explicacao.setFrameShape(QLabel.Shape.StyledPanel)
        self.explicacao.setMargin(8)
        lay.addWidget(self.explicacao, 1)
        if resumo:
            info = QLabel(resumo)
            info.setObjectName("detalhar_resumo")
            info.setWordWrap(True)
            lay.addWidget(info)
        self.relatorio = QCheckBox("Gravar relatório geral")
        self.relatorio.setChecked(True)
        lay.addWidget(self.relatorio)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.grupo.idToggled.connect(lambda i, ligado: ligado and self.explicacao.setText(dt.TEXTOS_OPCOES[i]))
        self.grupo.button(dt.PADRAO).setChecked(True)

    def opcao(self) -> int:
        return self.grupo.checkedId()


class DialogoRelatorio(QDialog):
    """Relatório geral do «Detalhar todas» (o DETTOD.TXT do TQS): texto e «Salvar…»."""

    def __init__(self, texto: str, parent=None, nome_arquivo: str = "DETTOD.TXT"):
        super().__init__(parent)
        self.setObjectName("dialogoRelatorioDetalhar")
        self.setWindowTitle("Detalhar todas: relatório geral")
        self.texto, self.nome_arquivo = texto, nome_arquivo
        lay = QVBoxLayout(self)
        self.caixa = QPlainTextEdit(texto)
        self.caixa.setReadOnly(True)
        self.caixa.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.caixa.setFont(f)
        lay.addWidget(self.caixa, 1)
        linha = QHBoxLayout()
        salvar = QPushButton("Salvar…")
        salvar.setObjectName("relatorio_salvar")
        salvar.clicked.connect(self._salvar_como)
        linha.addWidget(salvar)
        linha.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        linha.addWidget(fechar)
        lay.addLayout(linha)
        self.resize(900, 560)

    def salvar(self, caminho) -> Path:
        p = Path(caminho)
        p.write_text(self.texto, encoding="utf-8")
        return p

    def _salvar_como(self) -> None:
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar relatório geral", self.nome_arquivo,
                                                 "Texto (*.txt);;Todos (*.*)")
        if caminho:
            self.salvar(caminho)


class VistaPerfilCatalogo(QWidget):
    """Desenho do perfil escolhido no catálogo: excentricidade ao longo do comprimento (exagerada), linha do CG
    tracejada, ordenadas nos pontos e o valor de e (cm) em cada um, fundo preto como o EAGLPRO."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("vistaPerfilCatalogo")
        self.setMinimumHeight(200)
        self.perfil = None

    def mostrar(self, perfil) -> None:
        self.perfil = perfil
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        perf = self.perfil
        if perf is None or len(perf.pontos) < 2:
            p.setPen(BRANCO)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Catálogo vazio: «Catalogar» grava o perfil da RPU.")
            return
        q = QRectF(self.rect()).adjusted(16, 22, -16, -22)
        L = max(float(perf.comprimento), 1e-6)
        emax = max(max(abs(e) for _x, e, _t in perf.pontos), 1e-6)

        def pt(x: float, e: float) -> QPointF:
            return QPointF(q.left() + q.width() * x / L, q.center().y() - (q.height() / 2.0) * e / emax)

        p.setPen(QPen(BRANCO, 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(q.left(), q.center().y()), QPointF(q.right(), q.center().y()))
        f = p.font()
        f.setPointSizeF(7.0)
        p.setFont(f)
        for x, e, _t in perf.pontos:
            p.setPen(QPen(AMARELO, 0.8))
            p.drawLine(pt(x, 0.0), pt(x, e))
        # curva pelos pontos com as tangentes (a mesma interpolação de Hermite do cabo)
        from estructo.protensao import vpro
        cabo = vpro.Cabo("catálogo", elevacao=[vpro.Ponto(float(x), float(e), float(t)) for x, e, t in perf.pontos])
        n = 200
        poli = QPolygonF([pt(L * i / n, cabo.z(L * i / n)) for i in range(n + 1)])
        p.setPen(QPen(VERDE, 2.0))
        p.drawPolyline(poli)
        for x, e, _t in perf.pontos:                     # e (cm) em cada ponto, do lado de fora da curva
            a = pt(x, e)
            dy = -6.0 if e >= 0 else 14.0
            p.drawText(QPointF(a.x() - 12.0, a.y() + dy), f"{0.0 if abs(e) < 0.05 else e:.1f}".replace(".", ","))
        p.setPen(BRANCO)
        p.drawText(QRectF(q.left(), self.rect().top() + 2, q.width(), 18), Qt.AlignmentFlag.AlignLeft,
                   f"{perf.nome}: {len(perf.pontos)} pontos, {L:.0f} cm (e em cm; vertical exagerada)".replace(".", ","))


class DialogoCatalogo(QDialog):
    """«Catálogo de perfis» do edifício: escolher o perfil a importar na RPU detalhada (com as opções) ou remover."""

    def __init__(self, perfis: list, parent=None, remover=None):
        super().__init__(parent)
        self.setObjectName("dialogoCatalogoPerfis")
        self.setWindowTitle("Catálogo de perfis")
        self.perfis = list(perfis)
        self._remover = remover
        lay = QVBoxLayout(self)
        self.vista = VistaPerfilCatalogo()
        lay.addWidget(self.vista, 1)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("catalogo_tabela")
        self.tabela.setHorizontalHeaderLabels(["Perfil", "Título", "Número de pontos", "Comprimento [cm]"])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        for col in (0, 2, 3):
            cab.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabela.itemSelectionChanged.connect(lambda: self.vista.mostrar(self.escolhido()))
        lay.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        self.botao_remover = QPushButton("Remover perfil")
        self.botao_remover.setObjectName("catalogo_remover")
        self.botao_remover.clicked.connect(self.remover)
        linha.addWidget(self.botao_remover)
        linha.addStretch(1)
        self.copiar_secao = QCheckBox("Copiar seção")
        self.copiar_secao.setToolTip("Leva também as alturas da laje por faixa da RPU de origem (na mesma proporção).")
        self.espelhar = QCheckBox("Espelhar perfil")
        linha.addWidget(self.copiar_secao)
        linha.addWidget(self.espelhar)
        linha.addWidget(QLabel("Transladar perfil:"))
        self.transladar = QDoubleSpinBox()
        self.transladar.setObjectName("catalogo_transladar")
        self.transladar.setRange(-50.0, 50.0)
        self.transladar.setDecimals(1)
        self.transladar.setSuffix(" cm")
        linha.addWidget(self.transladar)
        linha.addWidget(QLabel("(+) para cima"))
        linha.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        linha.addWidget(bb)
        lay.addLayout(linha)
        self._preencher()
        self.resize(980, 600)

    def _preencher(self) -> None:
        self.tabela.setRowCount(len(self.perfis))
        for i, perf in enumerate(self.perfis):
            for j, v in enumerate((str(i + 1), perf.nome, str(len(perf.pontos)), f"{perf.comprimento:.0f}")):
                it = QTableWidgetItem(v)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(i, j, it)
        if self.perfis:
            self.tabela.selectRow(0)
        self.botao_remover.setEnabled(bool(self.perfis))
        self.vista.mostrar(self.escolhido())

    def escolhido(self):
        linhas = self.tabela.selectionModel().selectedRows() if self.tabela.selectionModel() else []
        i = linhas[0].row() if linhas else -1
        return self.perfis[i] if 0 <= i < len(self.perfis) else None

    def remover(self) -> None:
        perf = self.escolhido()
        if perf is None:
            return
        if self._remover is not None and self._remover(perf) is False:
            return
        self.perfis.remove(perf)
        self._preencher()

    def opcoes(self) -> dict:
        return {"copiar_secao": self.copiar_secao.isChecked(), "espelhar": self.espelhar.isChecked(),
                "transladar": self.transladar.value()}


# --- LP.5: aba Cabos ---------------------------------------------------------------------------------------------------
class DialogoDadosCabos(QDialog):
    """«Dados de Cabos» do EAGLPRO (captura 31): Ident. RPU (só leitura), número de cordoalhas por cabo, força P0 por
    cabo (na unidade de força da tela), bitola, alongamento inicial e final (cm) e «Cotar cruzamentos do cabo». Vale
    para todos os cabos escolhidos; os valores de saída são os do primeiro."""

    BITOLAS = (12.7, 15.2)

    def __init__(self, cabos: list, nome_rpu: str, unidade_forca: str, para_tela, da_tela, parent=None,
                 titulo: str = ""):
        super().__init__(parent)
        from PySide6.QtWidgets import QComboBox, QFormLayout, QLineEdit, QSpinBox
        self.setObjectName("dialogoDadosCabos")
        self.setWindowTitle(titulo or ("Dados de Cabos" + (f" ({len(cabos)} cabos)" if len(cabos) > 1 else "")))
        self._da_tela = da_tela
        c = cabos[0]
        form = QFormLayout(self)
        rpu = QLineEdit(nome_rpu or "−1 (avulso)")
        rpu.setReadOnly(True)
        rpu.setEnabled(False)
        self.cordoalhas = QSpinBox()
        self.cordoalhas.setRange(1, 12)
        self.cordoalhas.setValue(int(c.cordoalhas))
        self.p0 = QDoubleSpinBox()
        self.p0.setDecimals(2)
        self.p0.setRange(0.0, 1.0e5)
        self.p0.setValue(para_tela(c.forca_p0))
        self.p0.setSuffix(f" {unidade_forca}")
        self.bitola = QComboBox()
        for b in self.BITOLAS:
            self.bitola.addItem(f"{b:.1f}".replace(".", ",") + " mm", b)
        self.bitola.setCurrentIndex(min(range(len(self.BITOLAS)), key=lambda i: abs(self.BITOLAS[i] - c.bitola)))
        self.al_ini, self.al_fim = QDoubleSpinBox(), QDoubleSpinBox()
        for w, v in ((self.al_ini, c.alongamento_inicio), (self.al_fim, c.alongamento_fim)):
            w.setDecimals(2)
            w.setRange(0.0, 200.0)
            w.setValue(v / 10.0)
            w.setSuffix(" cm")
        self.cotar = QCheckBox("Cotar cruzamentos do cabo")
        self.cotar.setChecked(bool(c.cotar_cruzamentos))
        self.cotar.setToolTip("As cotas dos cruzamentos entram na fatia LP.6 (prancha de cabos).")
        for rotulo, w in (("Ident. RPU", rpu), ("Número de cordoalhas/cabo", self.cordoalhas),
                          ("Força de protensão P0 (por cabo)", self.p0), ("Bitola Ø", self.bitola),
                          ("Alongamento inicial", self.al_ini), ("Alongamento final", self.al_fim)):
            form.addRow(rotulo, w)
        form.addRow(self.cotar)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        form.addRow(botoes)

    def valores(self) -> dict:
        """Campos do `CaboLaje` em unidades internas (kN, mm)."""
        return {"cordoalhas": int(self.cordoalhas.value()), "forca_p0": float(self._da_tela(self.p0.value())),
                "bitola": float(self.bitola.currentData()), "alongamento_inicio": round(self.al_ini.value() * 10.0, 2),
                "alongamento_fim": round(self.al_fim.value() * 10.0, 2), "cotar_cruzamentos": self.cotar.isChecked()}


class DialogoParametrosCabos(QDialog):
    """«Parâmetros de Cabos» do EAGLPRO (captura 15): Cabos/Mostrar (numeração, círculo de interferência e
    sobreposição; cotas nos cruzamentos e nas linhas de cotagem, LP.6) e Controles (mostrar cabos em 2 direções ou somente 1)."""

    def __init__(self, parametros: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoParametrosCabos")
        self.setWindowTitle("Parâmetros de Cabos")
        lay = QVBoxLayout(self)
        mostrar = QGroupBox("Cabos/Mostrar")
        ml = QVBoxLayout(mostrar)
        self.numeracao = QCheckBox("Numeração de cabos")
        self.numeracao.setChecked(bool(parametros.get("numeracao", True)))
        ml.addWidget(self.numeracao)
        # LP.6: altura do eixo do cabo acima do fundo da laje, nos cruzamentos e nas linhas adicionais
        self.cotas_cruzamentos = QCheckBox("Cotas em cruzamentos c/ cabos")
        self.cotas_cruzamentos.setChecked(bool(parametros.get("cotas_cruzamentos", False)))
        self.cotas_cruzamentos.setToolTip("Altura dos dois cabos em todos os cruzamentos das duas direções (o «Cotar "
                                          "cruzamentos do cabo» dos Dados de cabos vale sempre). Na prancha: critério "
                                          "«lajes_prot_cotas_cruzamentos».")
        self.cotas_linhas = QCheckBox("Cotas em cruzamentos com linhas de cotagem")
        self.cotas_linhas.setChecked(bool(parametros.get("cotas_linhas", True)))
        self.cotas_linhas.setToolTip("Altura de cada cabo cortado pelas linhas adicionais (aba Cabos › Linhas "
                                     "adicionais).")
        ml.addWidget(self.cotas_cruzamentos)
        ml.addWidget(self.cotas_linhas)
        # LP.5b: círculo vermelho nos cruzamentos que não cabem; magenta nos feixes a menos de 5 cm (20.3.2.3)
        self.interferencia = QCheckBox("Círculo/Interferência de cabos")
        self.interferencia.setChecked(bool(parametros.get("interferencia", False)))
        self.interferencia.setToolTip("Círculo vermelho nos cruzamentos em que a diferença de altura dos cabos é "
                                      "menor que a soma dos raios com a capa.")
        self.sobreposicao = QCheckBox("Sobreposição de cabos")
        self.sobreposicao.setChecked(bool(parametros.get("sobreposicao", False)))
        self.sobreposicao.setToolTip("Círculo magenta onde dois feixes da mesma direção ficam a menos de 5 cm livres "
                                     "(NBR 6118, 20.3.2.3).")
        ml.addWidget(self.interferencia)
        ml.addWidget(self.sobreposicao)
        lay.addWidget(mostrar)
        controles = QGroupBox("Controles")
        cl = QHBoxLayout(controles)
        cl.addWidget(QLabel("Mostrar cabos:"))
        self.duas = QRadioButton("2 direções")
        self.uma = QRadioButton("Somente 1")
        (self.duas if parametros.get("duas_direcoes") else self.uma).setChecked(True)
        cl.addWidget(self.duas)
        cl.addWidget(self.uma)
        lay.addWidget(controles)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        lay.addWidget(botoes)

    def valores(self) -> dict:
        return {"numeracao": self.numeracao.isChecked(), "duas_direcoes": self.duas.isChecked(),
                "interferencia": self.interferencia.isChecked(), "sobreposicao": self.sobreposicao.isChecked(),
                "cotas_cruzamentos": self.cotas_cruzamentos.isChecked(), "cotas_linhas": self.cotas_linhas.isChecked()}


class FiguraEixosVista(QWidget):
    """O desenho de eixos da janela «Vista Espacial» do TQS (captura 33): x, y e z vistos do canto escolhido."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(92, 92)
        self.vista = "A"

    def paintEvent(self, _ev):                                # noqa: N802 — nome do Qt
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#c8c8c8"))
        o = QPointF(46, 62)
        # a direção de quem olha (`DialogoVistaEspacial.DIRECOES`) decide para onde x e y apontam na tela
        dx, dy, _dz = DialogoVistaEspacial.DIRECOES[self.vista]
        az = math.atan2(-dy, -dx)                             # o eixo x da tela, como a câmera olhando para o alvo
        for nome, ang in (("x", 0.0), ("y", math.pi / 2)):
            a = ang - az - math.pi / 2
            fim = QPointF(o.x() + 34 * math.cos(a), o.y() - 18 * math.sin(a) - 6)
            p.setPen(QPen(QColor("#1f3fbf"), 2))
            p.drawLine(o, fim)
            p.setPen(QColor("#202020"))
            p.drawText(QPointF(fim.x() - 4 + 6 * math.copysign(1, fim.x() - o.x()), fim.y() - 2), nome)
        p.setPen(QPen(QColor("#1f3fbf"), 2))
        p.drawLine(o, QPointF(o.x(), o.y() - 46))
        p.setPen(QColor("#202020"))
        p.drawText(QPointF(o.x() + 4, o.y() - 44), "z")
        p.end()


class DialogoVistaEspacial(QDialog):
    """«Desenho de Cabos - Vista Espacial» do EAGLPRO (captura 33): Vista A a D e o multiplicador de excentricidade;
    no Estructo abre os cabos na janela 3D (padrão de toda vista 3D) em vez de um desenho 2D em perspectiva. As vistas
    são os quatro cantos de cima (HIPÓTESE D-1238: A = de −x/−y, girando no sentido anti-horário)."""

    DIRECOES = {"A": (-1.0, -1.0, 1.0), "B": (1.0, -1.0, 1.0), "C": (1.0, 1.0, 1.0), "D": (-1.0, 1.0, 1.0)}
    CABOS = (("ativa", "Direção ativa"), ("ambas", "Duas direções"))

    def __init__(self, multiplicador: float = 1.0, cabos: str = "ativa", parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
                                       QRadioButton, QVBoxLayout)
        self.setObjectName("dialogoVistaEspacial")
        self.setWindowTitle("Desenho de Cabos - Vista Espacial")
        col = QVBoxLayout(self)
        caixa = QGroupBox("Selecione Vista")
        linha = QHBoxLayout(caixa)
        radios = QVBoxLayout()
        self.grupo = QButtonGroup(self)
        self.figura = FiguraEixosVista()
        for k, letra in enumerate(self.DIRECOES):
            r = QRadioButton(f"Vista {letra}")
            r.setObjectName(f"vistaEspacial{letra}")
            r.setChecked(k == 0)
            self.grupo.addButton(r, k)
            radios.addWidget(r)
        self.grupo.idToggled.connect(self._vista_mudou)
        linha.addLayout(radios)
        linha.addWidget(self.figura)
        col.addWidget(caixa)
        mult = QGroupBox("Multiplicador")
        form = QFormLayout(mult)
        self.multiplicador = QDoubleSpinBox()
        self.multiplicador.setObjectName("multiplicadorVistaEspacial")
        self.multiplicador.setRange(1.0, 50.0)
        self.multiplicador.setDecimals(1)
        self.multiplicador.setValue(float(multiplicador))
        self.multiplicador.setToolTip("Estica as alturas a partir do topo da laje (cabos, ancoragens e concreto), para "
                                      "ver o perfil dos cabos; 1 = escala real (a verificação de colisões só vale "
                                      "nela). O TQS usa 10 no desenho em perspectiva.")
        form.addRow("Multiplicador de excentricidade:", self.multiplicador)
        self.cabos = QComboBox()
        self.cabos.setObjectName("cabosVistaEspacial")
        for chave, texto in self.CABOS:
            self.cabos.addItem(texto, chave)
        self.cabos.setCurrentIndex(max(0, self.cabos.findData(cabos)))
        form.addRow("Cabos:", self.cabos)
        col.addWidget(mult)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def _vista_mudou(self, _id: int, ligado: bool) -> None:
        if ligado:
            self.figura.vista = self.vista()
            self.figura.update()

    def vista(self) -> str:
        return "ABCD"[max(0, self.grupo.checkedId())]

    def valores(self) -> dict:
        return {"vista": self.vista(), "direcao": self.DIRECOES[self.vista()],
                "multiplicador": float(self.multiplicador.value()), "cabos": self.cabos.currentData()}
