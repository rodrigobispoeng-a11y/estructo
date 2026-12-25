"""PRE.8: escolha do painel alveolar: as seções do catálogo do fabricante (desenhos da pasta de fôrmas) e as próprias, com a
capa, a direção, o apoio e o lado da sobra. A conta e os comandos ficam em `estructo/modelo/alveolares.py`; aqui só a tela."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.modelo import alveolares as al
from estructo.modelo.elementos import SecaoPainel
from estructo.unidades import KN_POR_TF
from estructo_ui.entrada import CampoNumerico
from estructo_ui.janelas.esquema_3d import cota
from estructo_ui.tema import CORES

COLUNAS = ("Fabricante", "Painel", "Largura (cm)", "Altura (cm)", "Alvéolos", "Peso (kgf/m²)")
MENOR_VAO, HORIZONTAL, VERTICAL, DIGITADO = "Menor vão de cada laje", "Horizontal na planta", "Vertical na planta", "Ângulo digitado"
DIRECOES = (MENOR_VAO, HORIZONTAL, VERTICAL, DIGITADO)
LADOS = {"No fim (lado de cima ou da esquerda)": al.FIM, "No início (lado de baixo ou da direita)": al.INICIO}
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


class JanelaPaineis(QDialog):
    """`escolha()` dá (seção, capa, ângulo em graus ou None = menor vão, critérios)."""

    def __init__(self, do_catalogo, proprias=(), avisos=(), capa: float = 0.05, criterios: al.CriteriosPaineis | None = None,
                 atual=None, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaPaineisAlveolares")
        self.setWindowTitle("Laje alveolar")
        self.resize(1280, 620)
        self.do_catalogo, self.proprias = list(do_catalogo), list(proprias)
        self._criterios = criterios or al.CriteriosPaineis()
        caixa = QVBoxLayout(self)
        lista = QHBoxLayout()
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaPaineis")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        lista.addWidget(self.tabela, 1)
        self.quadro = QuadroPainel()
        lista.addWidget(self.quadro, 1)
        caixa.addLayout(lista, 1)
        linha = QHBoxLayout()
        self.botao_nova, self.botao_apagar = QPushButton("Nova seção…"), QPushButton("Apagar seção própria")
        linha.addWidget(self.botao_nova)
        linha.addWidget(self.botao_apagar)
        linha.addStretch(1)
        caixa.addLayout(linha)
        dados = QFormLayout()
        self.capa = CampoNumerico("dimensao_secao", capa, minimo=al.CAPA_MINIMA)
        self.direcao = QComboBox()
        self.direcao.addItems(DIRECOES)
        self.angulo = CampoNumerico("angulo", 0.0)
        self.apoio = CampoNumerico("dimensao_secao", self._criterios.apoio, minimo=0.0)
        self.lado = QComboBox()
        self.lado.addItems(LADOS)
        self.lado.setCurrentIndex(list(LADOS.values()).index(self._criterios.lado))
        dados.addRow("Capa concretada no local", self.capa)
        dados.addRow("Direção dos painéis", self.direcao)
        dados.addRow("Ângulo com o eixo x", self.angulo)
        dados.addRow("Entrada do painel na viga", self.apoio)
        dados.addRow("Painel cortado", self.lado)
        caixa.addLayout(dados)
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
        self._preencher(atual[0] if atual else None)
        if atual:
            _secao, capa, angulo, criterios = atual
            self.capa.definir_valor(capa)
            self.apoio.definir_valor(criterios.apoio)
            self.lado.setCurrentIndex(list(LADOS.values()).index(criterios.lado))
            self.direcao.setCurrentText({None: MENOR_VAO, 0.0: HORIZONTAL, 90.0: VERTICAL}.get(angulo, DIGITADO))
            self.angulo.definir_valor(math.radians(angulo or 0.0))
            self._ao_escolher()

    def secoes(self) -> list[SecaoPainel]:
        return [*self.proprias, *self.do_catalogo]

    def _preencher(self, escolhida: SecaoPainel | None = None) -> None:
        secoes = self.secoes()
        self.tabela.setRowCount(len(secoes))
        for r, s in enumerate(secoes):
            textos = (s.fabricante or "Seção própria", s.nome, _cm(s.largura), _cm(s.altura), str(len(s.alveolos)),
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
        textos = [self._avisos] if self._avisos else []
        if s is not None:
            peso = al.peso_do_painel(s, GAMA)
            textos.insert(0, f"Peso próprio: painel {_kgf(peso)} + capa {_kgf(GAMA * capa)} = {_kgf(peso + GAMA * capa)} kgf/m². "
                             f"Laje com {_cm(s.altura + capa)} cm.")
        elif not textos:
            textos.append("Nenhuma seção no catálogo. Use «Nova seção…».")
        self.aviso.setText("\n".join(textos))

    def nova_secao(self, secao: SecaoPainel | None = None) -> SecaoPainel | None:
        if secao is None:
            janela = JanelaSecaoPropria(self)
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

    def escolha(self) -> tuple[SecaoPainel, float, float | None, al.CriteriosPaineis] | None:
        from dataclasses import replace
        s, capa = self.secao_escolhida(), self.capa.valor()
        if s is None or not capa:
            return None
        angulo = {MENOR_VAO: None, HORIZONTAL: 0.0, VERTICAL: 90.0}.get(self.direcao.currentText(),
                                                                       math.degrees(self.angulo.valor() or 0.0))
        return s, float(capa), angulo, replace(self._criterios, apoio=float(self.apoio.valor() or 0.0),
                                               lado=LADOS[self.lado.currentText()])

    def _sair(self) -> None:
        if self.escolha() is None:
            self.aviso.setText("Escolha a seção e informe a capa.")
            return
        self.accept()
