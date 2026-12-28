"""PRE.8 e PRE.23: escolha do painel alveolar ou π: as seções do catálogo do fabricante (desenhos da pasta de fôrmas) e as próprias, com a
capa, a direção, o apoio e o lado da sobra. A conta e os comandos ficam em `estructo/modelo/alveolares.py`; aqui só a tela."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.geometria import secao_pi
from estructo.modelo import alveolares as al
from estructo.modelo import tabelas_alveolares as ta
from estructo.modelo.elementos import SecaoPainel
from estructo.unidades import KN_POR_TF
from estructo_ui.entrada import CampoNumerico
from estructo_ui.janelas.esquema_3d import cota
from estructo_ui.tema import CORES

COLUNAS = ("Fabricante", "Painel", "Largura (cm)", "Altura (cm)", "Alvéolos", "Peso (kgf/m²)")
COLUNAS_DO_PI = ("Fabricante", "Painel", "Largura (cm)", "Altura (cm)", "Nervuras (cm)", "Peso (kgf/m²)")
MENOR_VAO, HORIZONTAL, VERTICAL, DIGITADO = "Menor vão de cada laje", "Horizontal na planta", "Vertical na planta", "Ângulo digitado"
DIRECOES = (MENOR_VAO, HORIZONTAL, VERTICAL, DIGITADO)
LADOS = {"No fim (lado de cima ou da esquerda)": al.FIM, "No início (lado de baixo ou da direita)": al.INICIO}
SEM_TABELA, AUTOMATICA = "Sem tabela (NÃO VERIFICADO)", "Automática (a mais leve que atende)"
CORES_CURVAS = ("#28604D", "#C8742B", "#3A6EA5", "#8A4F9E", "#A33B3B", "#6B7A2A", "#2C8C8C")
AJUDA_ENTRADA = ("Quanto o painel entra na viga em «Entrada fixa» e na aba da viga em T ou L invertido. Nos outros casos, a menor entrada "
                 "sem aviso.")
GAMA = 25.0                          # kN/m³ (NBR 6118, 8.2.2)


def _cm(v: float) -> str:
    return f"{v * 100:.4g}".replace(".", ",")


def _kgf(v: float) -> str:
    return f"{v / KN_POR_TF * 1000:.0f}"


class JanelaSecaoPropria(QDialog):
    """Seção de painel por medidas: alvéolos iguais, a meia altura."""

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSecaoAlveolar")
        self.setWindowTitle("Nova seção de painel")
        forma = QFormLayout(self)
        self.nome, self.fabricante = QLineEdit("Painel 20"), QLineEdit()
        forma.addRow("Nome", self.nome)
        forma.addRow("Fabricante", self.fabricante)
        self.campos = {}
        for chave, rotulo, valor in (("largura", "Largura do painel", 1.20), ("altura", "Altura do painel", 0.20)):
            self.campos[chave] = CampoNumerico("dimensao_secao", valor, minimo=0.0, minimo_inclusivo=False)
            forma.addRow(rotulo, self.campos[chave])
        self.alveolos = QSpinBox()
        self.alveolos.setRange(1, 30)
        self.alveolos.setValue(6)
        forma.addRow("Quantidade de alvéolos", self.alveolos)
        for chave, rotulo, valor in (("largura_alveolo", "Largura do alvéolo", 0.15), ("altura_alveolo", "Altura do alvéolo", 0.14)):
            self.campos[chave] = CampoNumerico("dimensao_secao", valor, minimo=0.0, minimo_inclusivo=False)
            forma.addRow(rotulo, self.campos[chave])
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        forma.addRow(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botoes.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)
        self.secao: SecaoPainel | None = None

    def _aceitar(self) -> None:
        v = {k: (c.valor() or 0.0) for k, c in self.campos.items()}
        try:
            self.secao = al.secao_por_medidas(self.nome.text().strip() or "Sem nome", alveolos=self.alveolos.value(),
                                              fabricante=self.fabricante.text().strip(), **v)
        except ValueError as erro:
            self.aviso.setText(f"Medidas inválidas: {erro}")
            return
        self.accept()


MEDIDAS_DO_PI = (("largura", "Largura do painel", 2.50), ("altura", "Altura do painel", 0.50), ("mesa", "Espessura da mesa", 0.05),
                 ("entre", "Distância entre os eixos das nervuras", 1.25), ("b_baixo", "Largura da nervura embaixo", 0.12),
                 ("b_cima", "Largura da nervura junto da mesa", 0.17))


class JanelaSecaoPi(QDialog):
    """PRE.23: seção π por medidas; o desenho acompanha."""

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSecaoPi")
        self.setWindowTitle("Nova seção π")
        forma = QFormLayout(self)
        self.nome, self.fabricante = QLineEdit("π 250 × 50"), QLineEdit()
        forma.addRow("Nome", self.nome)
        forma.addRow("Fabricante", self.fabricante)
        self.campos = {}
        for chave, rotulo, valor in MEDIDAS_DO_PI:
            self.campos[chave] = CampoNumerico("dimensao_secao", valor, minimo=0.0, minimo_inclusivo=False)
            self.campos[chave].valorAlterado.connect(lambda _v: self._mostrar())
            forma.addRow(rotulo, self.campos[chave])
        self.quadro = QuadroPainel()
        forma.addRow(self.quadro)
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        forma.addRow(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botoes.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)
        self.secao: SecaoPainel | None = None
        self._mostrar()

    def _mostrar(self) -> None:
        try:
            self.secao = al.secao_pi_por_medidas(self.nome.text().strip() or "Sem nome", self.fabricante.text().strip(),
                                                 **{k: float(c.valor() or 0.0) for k, c in self.campos.items()})
            self.aviso.setText("")
        except ValueError as erro:
            self.secao = None
            self.aviso.setText(f"Medidas inválidas: {erro}")
        self.quadro.mostrar(self.secao, 0.0)

    def _aceitar(self) -> None:
        self._mostrar()
        if self.secao is not None:
            self.accept()


class JanelaFolgaDoRecorte(QDialog):
    """PRE.8d, «Recortar no elemento»: a folga entre o painel e o elemento que o próximo clique escolhe."""

    def __init__(self, folga: float = 0.01, pai=None) -> None:
        from estructo.modelo.ajustes_alveolares import MAIOR_FOLGA
        super().__init__(pai)
        self.setObjectName("janelaFolgaDoRecorte")
        self.setWindowTitle("Recortar no elemento")
        forma = QFormLayout(self)
        texto = QLabel("Os painéis em volta do elemento passam a contorná-lo com esta folga. Depois do OK, clique o pilar, a "
                       "viga, o muro ou o volume na planta.")
        texto.setWordWrap(True)
        forma.addRow(texto)
        self.campo = CampoNumerico("dimensao_secao", folga, minimo=0.0, maximo=MAIOR_FOLGA)
        forma.addRow("Folga entre o painel e o elemento", self.campo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botoes.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def folga(self) -> float:
        return float(self.campo.valor() or 0.0)


class QuadroPainel(QWidget):
    """A seção escolhida com a capa por cima, em escala e cotada."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(560, 260)
        self.secao: SecaoPainel | None = None
        self.capa = 0.0

    def mostrar(self, secao, capa: float) -> None:
        self.secao, self.capa = secao, capa
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        if self.secao is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        b, h = self.secao.largura, self.secao.altura
        k = min((self.width() - 170) / b, (self.height() - 120) / (h + self.capa))
        x0, y0 = (self.width() - 60 - b * k) / 2, (self.height() + (h + self.capa) * k) / 2 - 10

        def ponto(x, y):
            return QPointF(x0 + x * k, y0 - y * k)
        p.setPen(QPen(QColor(CORES.texto), 1.2))
        if self.capa > 0:
            p.setBrush(QColor(219, 163, 97, 110))
            p.drawRect(QRectF(ponto(0, h + self.capa), ponto(b, h)))
        caminho = QPainterPath()
        for anel in (self.secao.contorno, *self.secao.alveolos):
            caminho.moveTo(ponto(*anel[0]))
            for q in anel[1:]:
                caminho.lineTo(ponto(*q))
            caminho.closeSubpath()
        p.setBrush(QColor(160, 168, 172, 130))
        p.drawPath(caminho)                             # o Qt preenche par-ímpar: os alvéolos ficam vazados
        cota(p, ponto(0, 0), ponto(b, 0), QPointF(0, 1), _cm(b))
        cota(p, ponto(b, 0), ponto(b, h), QPointF(1, 0), _cm(h))
        if self.capa > 0:
            cota(p, ponto(b, h), ponto(b, h + self.capa), QPointF(1, 0), _cm(self.capa))
        p.end()


class QuadroTabela(QWidget):
    """As curvas vão × sobrecarga da tabela escolhida; a armação escolhida sai mais grossa."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(560, 240)
        self.tabela, self.armacao = None, ""

    def mostrar(self, tabela, armacao: str) -> None:
        self.tabela, self.armacao = tabela, armacao
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(CORES.texto))
        if self.tabela is None:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       "Escolha a tabela do fabricante para verificar os painéis.")
            p.end()
            return
        pontos = [q for a in self.tabela.armacoes for q in a.pontos]
        v0, v1 = math.floor(min(v for v, _q in pontos)), math.ceil(max(v for v, _q in pontos))
        passo = _passo(max(q for _v, q in pontos) / KN_POR_TF * 1000)
        topo = passo * math.ceil(max(q for _v, q in pontos) / KN_POR_TF * 1000 / passo)
        letra = p.fontMetrics()
        area = QRectF(self.rect()).adjusted(letra.horizontalAdvance("00000") + 14, letra.height() + 10, -16, -2 * letra.height() - 12)

        def ponto(v, q):
            return QPointF(area.left() + (v - v0) / (v1 - v0) * area.width(), area.bottom() - q / topo * area.height())
        fraca = QColor(CORES.texto)
        fraca.setAlpha(45)
        for k in range(round(topo / passo) + 1):
            a, b = ponto(v0, k * passo), ponto(v1, k * passo)
            p.setPen(QPen(fraca, 1))
            p.drawLine(a, b)
            p.setPen(QColor(CORES.texto))
            p.drawText(QRectF(0, a.y() - letra.height() / 2, area.left() - 6, letra.height()), Qt.AlignmentFlag.AlignRight, f"{k * passo:.0f}")
        for v in range(v0, v1 + 1):
            a = ponto(v, 0)
            p.setPen(QPen(fraca, 1))
            p.drawLine(a, ponto(v, topo))
            p.setPen(QColor(CORES.texto))
            p.drawText(QRectF(a.x() - 20, a.y() + 2, 40, letra.height()), Qt.AlignmentFlag.AlignHCenter, str(v))
        p.drawText(QRectF(4, 0, 400, letra.height() + 4), Qt.AlignmentFlag.AlignLeft, "Sobrecarga (kgf/m²)")
        p.drawText(QRectF(area.left(), area.bottom() + letra.height() + 2, area.width(), letra.height() + 4), Qt.AlignmentFlag.AlignHCenter,
                   "Vão (m)")
        larga = max(letra.horizontalAdvance(a.rotulo) for a in self.tabela.armacoes)
        for k, a in enumerate(self.tabela.armacoes):
            escolhida = a.rotulo == self.armacao
            caneta = QPen(QColor(CORES_CURVAS[k % len(CORES_CURVAS)]), 3.5 if escolhida else 1.6,
                          Qt.PenStyle.DashLine if a.preenchido else Qt.PenStyle.SolidLine)
            p.setPen(caneta)
            p.drawPolyline([ponto(v, q / KN_POR_TF * 1000) for v, q in a.pontos])
            y = area.top() + 4 + (k + 0.5) * (letra.height() + 1)
            p.drawLine(QPointF(area.right() - larga - 44, y), QPointF(area.right() - larga - 14, y))
            p.setPen(QColor(CORES.texto))
            p.drawText(QRectF(area.right() - larga - 8, y - letra.height() / 2, larga + 8, letra.height()), Qt.AlignmentFlag.AlignLeft, a.rotulo)
        p.end()


def _nervuras(s: SecaoPainel) -> str:
    q = secao_pi.ler(s.contorno)
    return f"{_cm(q.b_baixo)} a {_cm(q.b_cima)}, a cada {_cm(q.entre)}"


def _passo(maximo: float) -> float:
    """O passo redondo que dá até seis linhas."""
    base = 10 ** math.floor(math.log10(max(maximo, 1.0)))
    return next(f * base for f in (0.1, 0.2, 0.25, 0.5, 1.0, 2.0) if maximo / (f * base) <= 6)


class JanelaPaineis(QDialog):
    """`escolha()` dá (seção, capa, ângulo em graus ou None = menor vão, critérios, tabela do fabricante ou None, armação ou vazia =
    automática)."""

    def __init__(self, do_catalogo, proprias=(), avisos=(), capa: float = 0.05, criterios: al.CriteriosPaineis | None = None,
                 atual=None, pai=None, tabelas=(), pi: bool = False) -> None:
        super().__init__(pai)
        self.pi = pi                                    # PRE.23: painel π, armado pelo programa, sem tabela do fabricante
        self.setObjectName("janelaPaineisPi" if pi else "janelaPaineisAlveolares")
        self.setWindowTitle("Laje π" if pi else "Laje alveolar")
        self.resize(1320, 820)
        self.tabelas = list(tabelas)
        self.do_catalogo, self.proprias = list(do_catalogo), list(proprias)
        self._criterios = criterios or al.CriteriosPaineis()
        caixa = QVBoxLayout(self)
        lista = QHBoxLayout()
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaPaineis")
        self.tabela.setHorizontalHeaderLabels(COLUNAS_DO_PI if pi else COLUNAS)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        lista.addWidget(self.tabela, 1)
        self.quadro, self.quadro_tabela = QuadroPainel(), QuadroTabela()
        desenhos = QVBoxLayout()
        desenhos.addWidget(self.quadro, 1)
        desenhos.addWidget(self.quadro_tabela, 1)
        lista.addLayout(desenhos, 1)
        caixa.addLayout(lista, 1)
        linha = QHBoxLayout()
        self.botao_nova, self.botao_apagar = QPushButton("Nova seção…"), QPushButton("Apagar seção própria")
        linha.addWidget(self.botao_nova)
        linha.addWidget(self.botao_apagar)
        self.botao_importar = QPushButton("Importar tabelas…")
        self.botao_importar.setToolTip("Arquivo CSV com o vão e a sobrecarga de cada armação do fabricante")
        linha.addWidget(self.botao_importar)
        linha.addStretch(1)
        caixa.addLayout(linha)
        dados = QFormLayout()
        self.capa = CampoNumerico("dimensao_secao", capa, minimo=0.0)
        self.capa.setToolTip("Zero: laje sem capa. Com capa, 3 cm ou mais")
        self.direcao = QComboBox()
        self.direcao.addItems(DIRECOES)
        self.angulo = CampoNumerico("angulo", 0.0)
        self.ate = QComboBox()
        self.ate.addItems([a for a in al.APOIOS if not pi or a != al.PASSA])
        self.ate.setCurrentText(self._criterios.ate)
        if not pi:
            self.ate.setToolTip("«Passa direto pelo apoio»: um painel só sobre a viga do meio; as lajes escolhidas que ele atravessa viram uma")
        self.apoio = CampoNumerico("dimensao_secao", self._criterios.apoio, minimo=0.0)
        self.apoio.setToolTip(AJUDA_ENTRADA)
        self.lado = QComboBox()
        self.lado.addItems(LADOS)
        self.lado.setCurrentIndex(list(LADOS.values()).index(self._criterios.lado))
        dados.addRow("Capa concretada no local (0 = sem capa)", self.capa)
        dados.addRow("Direção dos painéis", self.direcao)
        dados.addRow("Ângulo com o eixo x", self.angulo)
        dados.addRow("Apoio do painel na viga", self.ate)
        dados.addRow("Entrada fixa ou mínima", self.apoio)
        dados.addRow("Painel cortado", self.lado)
        self.tabela_do_fabricante, self.armacao = QComboBox(), QComboBox()
        dados.addRow("Tabela do fabricante", self.tabela_do_fabricante)
        dados.addRow("Armação do painel", self.armacao)
        caixa.addLayout(dados)
        if pi:
            self.quadro_tabela.hide()
            self.botao_importar.hide()
            dados.setRowVisible(self.tabela_do_fabricante, False)
            dados.setRowVisible(self.armacao, False)
        self._avisos = "; ".join(avisos)
        self.aviso = QLabel(self._avisos)
        self.aviso.setWordWrap(True)
        caixa.addWidget(self.aviso)
        botoes = QDialogButtonBox()
        self.botao_distribuir = botoes.addButton("Distribuir nas lajes", QDialogButtonBox.ButtonRole.AcceptRole)
        botoes.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botoes.rejected.connect(self.reject)
        botoes.accepted.connect(self._sair)
        caixa.addWidget(botoes)
        self.capa.valorAlterado.connect(lambda _v: self._ao_escolher())
        self.direcao.currentTextChanged.connect(lambda t: self.angulo.setEnabled(t == DIGITADO))
        self.angulo.setEnabled(False)
        self.tabela.itemSelectionChanged.connect(self._ao_escolher)
        self.botao_nova.clicked.connect(lambda: self.nova_secao())
        self.botao_apagar.clicked.connect(self.apagar_secao)
        self.botao_importar.clicked.connect(lambda: self.importar_tabelas())
        self.tabela_do_fabricante.currentIndexChanged.connect(lambda _i: self._ao_escolher_tabela())
        self.armacao.currentIndexChanged.connect(lambda _i: self._mostrar_tabela())
        self._da_altura = None
        self._preencher(atual[0] if atual else None)
        if atual:
            _secao, capa, angulo, criterios, tabela, armacao = atual
            self.capa.definir_valor(capa)
            self.apoio.definir_valor(criterios.apoio)
            self.ate.setCurrentText(criterios.ate)
            self.lado.setCurrentIndex(list(LADOS.values()).index(criterios.lado))
            self.direcao.setCurrentText({None: MENOR_VAO, 0.0: HORIZONTAL, 90.0: VERTICAL}.get(angulo, DIGITADO))
            self.angulo.definir_valor(math.radians(angulo or 0.0))
            self._ao_escolher()
            self._escolher_tabela(tabela, armacao)

    def secoes(self) -> list[SecaoPainel]:
        return [*self.proprias, *self.do_catalogo]

    def _preencher(self, escolhida: SecaoPainel | None = None) -> None:
        secoes = self.secoes()
        self.tabela.setRowCount(len(secoes))
        for r, s in enumerate(secoes):
            textos = (s.fabricante or "Seção própria", s.nome, _cm(s.largura), _cm(s.altura), _nervuras(s) if self.pi else str(len(s.alveolos)),
                      _kgf(al.peso_do_painel(s, GAMA)))
            for c, texto in enumerate(textos):
                celula = QTableWidgetItem(texto)
                if c >= 2:
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(r, c, celula)
        if secoes:
            self.tabela.selectRow(secoes.index(escolhida) if escolhida in secoes else 0)
        self._ao_escolher()

    def secao_escolhida(self) -> SecaoPainel | None:
        linhas = self.tabela.selectionModel().selectedRows()
        return self.secoes()[linhas[0].row()] if linhas else None

    def _ao_escolher(self) -> None:
        s, capa = self.secao_escolhida(), self.capa.valor() or 0.0
        self.botao_apagar.setEnabled(s is not None and any(s is x for x in self.proprias))
        self.botao_distribuir.setEnabled(s is not None)
        self.quadro.mostrar(s, capa)
        if (s and (s.altura, s.fabricante)) != self._da_altura:
            self._da_altura = s and (s.altura, s.fabricante)
            self._preencher_tabelas()
        textos = [self._avisos] if self._avisos else []
        if s is not None:
            peso = al.peso_do_painel(s, GAMA)
            textos.insert(0, (f"Peso próprio: painel {_kgf(peso)} + capa {_kgf(GAMA * capa)} = {_kgf(peso + GAMA * capa)} kgf/m². " if capa else
                              f"Peso próprio: painel {_kgf(peso)} kgf/m², sem capa. ") +
                             f"Laje com {_cm(s.altura + capa)} cm.")
            if self.pi:
                textos.insert(1, "Concreto armado: o programa calcula as barras, os estribos e as telas de cada painel depois de distribuir.")
        elif not textos:
            textos.append("Nenhuma seção no catálogo. Use «Nova seção…».")
        self.aviso.setText("\n".join(textos))

    # --- PRE.8b: a tabela do fabricante
    def _preencher_tabelas(self) -> None:
        """As tabelas da altura do painel. Só a do mesmo fabricante entra escolhida."""
        s, atual = self.secao_escolhida(), self.tabela_do_fabricante.currentData()
        opcoes = ta.da_secao(self.tabelas, s)
        self.tabela_do_fabricante.blockSignals(True)
        self.tabela_do_fabricante.clear()
        self.tabela_do_fabricante.addItem(SEM_TABELA, None)
        for t in opcoes:
            self.tabela_do_fabricante.addItem(f"{ta.nome_da_tabela(t)}, " + (f"capa de {_cm(t.capa)} cm" if t.capa else "sem capa"), t)
        dele = next((k for k, t in enumerate(opcoes, 1) if s.fabricante and s.fabricante.casefold() in t.fabricante.casefold()), 0)
        self.tabela_do_fabricante.setCurrentIndex(next((k for k, t in enumerate(opcoes, 1) if t is atual), dele))
        self.tabela_do_fabricante.blockSignals(False)
        self._ao_escolher_tabela()

    def _escolher_tabela(self, tabela, armacao: str) -> None:
        k = next((k for k in range(self.tabela_do_fabricante.count()) if self.tabela_do_fabricante.itemData(k) == tabela), 0)
        self.tabela_do_fabricante.setCurrentIndex(k)
        self.armacao.setCurrentIndex(max(0, self.armacao.findData(armacao)))

    def _ao_escolher_tabela(self) -> None:
        t = self.tabela_do_fabricante.currentData()
        self.armacao.blockSignals(True)
        self.armacao.clear()
        self.armacao.addItem(AUTOMATICA, "")
        for a in t.armacoes if t is not None else ():
            self.armacao.addItem(a.rotulo, a.rotulo)
        self.armacao.setEnabled(t is not None)
        self.armacao.blockSignals(False)
        self._mostrar_tabela()

    def _mostrar_tabela(self) -> None:
        self.quadro_tabela.mostrar(self.tabela_do_fabricante.currentData(), self.armacao.currentData() or "")

    def importar_tabelas(self, caminho: str = "") -> bool:
        if not caminho:
            caminho, _f = QFileDialog.getOpenFileName(self, "Importar tabelas do fabricante", "", "Tabelas (*.csv)")
        if not caminho:
            return False
        try:
            novas = ta.do_arquivo(caminho)
        except (OSError, ValueError) as erro:
            self.aviso.setText(f"Não foi possível importar: {erro}")
            return False
        self.tabelas = ta.juntar(novas, self.tabelas)
        self._preencher_tabelas()
        nomes = ", ".join(ta.nome_da_tabela(t) for t in novas[:6]) + (f" e mais {len(novas) - 6}" if len(novas) > 6 else "")
        self.aviso.setText(f"{len(novas)} {'tabelas importadas' if len(novas) > 1 else 'tabela importada'}: {nomes}.")
        return True

    def nova_secao(self, secao: SecaoPainel | None = None) -> SecaoPainel | None:
        if secao is None:
            janela = JanelaSecaoPi(self) if self.pi else JanelaSecaoPropria(self)
            if janela.exec() != QDialog.DialogCode.Accepted:
                return None
            secao = janela.secao
        self.proprias = [s for s in self.proprias if (s.nome, s.fabricante) != (secao.nome, secao.fabricante)] + [secao]
        self._preencher(secao)
        return secao

    def apagar_secao(self) -> None:
        s = self.secao_escolhida()
        self.proprias = [x for x in self.proprias if x is not s]
        self._preencher()

    def escolha(self) -> tuple | None:
        from dataclasses import replace
        s, capa = self.secao_escolhida(), self.capa.valor()
        if s is None or capa is None:
            return None
        angulo = {MENOR_VAO: None, HORIZONTAL: 0.0, VERTICAL: 90.0}.get(self.direcao.currentText(),
                                                                       math.degrees(self.angulo.valor() or 0.0))
        return s, float(capa), angulo, replace(self._criterios, apoio=float(self.apoio.valor() or 0.0),
                                               lado=LADOS[self.lado.currentText()], ate=self.ate.currentText()), \
            self.tabela_do_fabricante.currentData(), self.armacao.currentData() or ""

    def _sair(self) -> None:
        if self.escolha() is None:
            self.aviso.setText("Escolha a seção e informe a capa.")
            return
        secao, capa, _angulo, _criterios, tabela, armacao = self.escolha()
        if 0.0 < capa < al.CAPA_MINIMA - 1e-9:
            self.aviso.setText("A capa tem no mínimo 3 cm. Para a laje sem capa, use zero.")
            return
        try:
            al.conferir_tabela(tabela, secao, capa, armacao)
        except ValueError as recusa:
            self.aviso.setText(f"Confira a tabela: {recusa}.")
            return
        self.accept()
