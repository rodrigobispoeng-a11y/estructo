"""IFC das disciplinas no painel «Modelos» da janela 3D (compatibilização, pedido do Eng. Rodrigo de 27/11/2026).

Como no Trimble Connect, cada modelo aberto na vista é uma linha do painel, com o olho; aqui, os IFC de arquitetura,
hidráulica, sanitário, elétrica… ao lado do modelo estrutural, todos na mesma origem. «Carregar IFC…» escolhe o arquivo e
a disciplina; «Estilo…» (ou dois cliques) troca nome, disciplina, cor, transparência e arestas de cada um.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QWidget,
)

from estructo.modelo.anotacoes import DESCRICAO_DISCIPLINA, DISCIPLINAS
from estructo.modelo.modelos_ifc import COR_DISCIPLINA, ModeloIFC
from estructo_ui.entrada import BarraAplicarCancelar


def rotulo_disciplina(d: str) -> str:
    return f"{d} ({DESCRICAO_DISCIPLINA[d]})"


def amostra(cor: str) -> QIcon:
    p = QPixmap(14, 14)
    p.fill(QColor(cor) if cor else QColor("#BBBBBB"))
    return QIcon(p)


def _botao_sempre_ativo(barra: BarraAplicarCancelar) -> None:
    """Diálogo de escolha (sem campos acompanhados): o botão principal responde já com os valores sugeridos."""
    barra.botao_aplicar.setEnabled(True)
    barra.motivo.setText("")


class DialogoDisciplinaIFC(QDialog):
    """Disciplina do IFC que vai ser carregado (a principal mais provável vem pelo nome do arquivo)."""

    def __init__(self, nome_arquivo: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoDisciplinaIfc")
        self.setWindowTitle("Carregar IFC da disciplina")
        form = QFormLayout(self)
        form.addRow("Arquivo", QLabel(nome_arquivo))
        self.disciplina = QComboBox()
        for d in DISCIPLINAS:
            self.disciplina.addItem(amostra(COR_DISCIPLINA.get(d, "")), rotulo_disciplina(d), d)
        self.disciplina.setCurrentIndex(max(self.disciplina.findData(disciplina_pelo_nome(nome_arquivo)), 0))
        form.addRow("Disciplina", self.disciplina)
        barra = BarraAplicarCancelar()
        barra.botao_aplicar.setText("Carregar")
        _botao_sempre_ativo(barra)         # 01/12/2026: sem campo acompanhado a barra nascia em «Nada alterado»
        barra.aplicar.connect(self.accept)
        barra.cancelar.connect(self.reject)
        form.addRow(barra)


# siglas usuais no nome dos arquivos dos projetos complementares
_PISTAS = (("EST × ARQ", ("ARQ", "ARQUIT")), ("EST × HID", ("HID", "HIDR", "AGUA", "ÁGUA")),
           ("EST × SAN", ("SAN", "ESG", "ESGOTO", "PLUV")), ("EST × ELE", ("ELE", "ELET", "ELÉT")),
           ("EST × CLI", ("CLI", "HVAC", "AR-COND", "CLIM")), ("EST × INC", ("INC", "PPCI", "SPK", "INCÊND")),
           ("EST × FUN", ("FUN", "FUND", "GEO")))


def disciplina_pelo_nome(nome: str) -> str:
    """Disciplina sugerida pelo nome do arquivo (ARQ, HID, SAN, ELE… como palavra), ou a arquitetura."""
    import re
    partes = set(re.split(r"[^0-9A-ZÀ-Ü]+", nome.upper()))
    for d, siglas in _PISTAS:
        if partes & set(siglas):
            return d
    return DISCIPLINAS[0]


class DialogoEstiloIFC(QDialog):
    """Estilo de um IFC: nome, disciplina, cor (ou as do próprio IFC), transparência, arestas e visível."""

    def __init__(self, modelo: ModeloIFC, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoEstiloIfc")
        self.setWindowTitle(f"Estilo do IFC — {modelo.nome}")
        self._cor = modelo.cor or COR_DISCIPLINA.get(modelo.disciplina, "#BBBBBB")
        form = QFormLayout(self)
        self.nome = QLineEdit(modelo.nome)
        self.disciplina = QComboBox()
        for d in DISCIPLINAS:
            self.disciplina.addItem(rotulo_disciplina(d), d)
        self.disciplina.setCurrentIndex(max(self.disciplina.findData(modelo.disciplina), 0))
        linha_cor = QHBoxLayout()
        self.botao_cor = QPushButton()
        self.botao_cor.setObjectName("corIfc")
        self.botao_cor.setToolTip("Cor única de todo o IFC")
        self.cores_do_ifc = QCheckBox("Cores do próprio IFC")
        self.cores_do_ifc.setChecked(not modelo.cor)
        linha_cor.addWidget(self.botao_cor)
        linha_cor.addWidget(self.cores_do_ifc)
        linha_cor.addStretch(1)
        self.transparencia = QSlider(Qt.Orientation.Horizontal)
        self.transparencia.setObjectName("transparenciaIfc")
        self.transparencia.setRange(0, 100)
        self.transparencia.setValue(round((1.0 - modelo.opacidade) * 100))
        self.rotulo_transp = QLabel()
        linha_t = QHBoxLayout()
        linha_t.addWidget(self.transparencia, 1)
        linha_t.addWidget(self.rotulo_transp)
        self.arestas = QCheckBox("Mostrar as arestas")
        self.arestas.setChecked(modelo.arestas)
        self.visivel = QCheckBox("Visível na vista")
        self.visivel.setChecked(modelo.visivel)
        form.addRow("Nome", self.nome)
        form.addRow("Disciplina", self.disciplina)
        form.addRow("Cor", linha_cor)
        form.addRow("Transparência", linha_t)
        form.addRow("", self.arestas)
        form.addRow("", self.visivel)
        barra = BarraAplicarCancelar()
        barra.botao_aplicar.setText("OK")
        _botao_sempre_ativo(barra)
        barra.aplicar.connect(self.accept)
        barra.cancelar.connect(self.reject)
        form.addRow(barra)
        self.botao_cor.clicked.connect(self._escolher_cor)
        self.cores_do_ifc.toggled.connect(lambda *_: self._mostrar())
        self.transparencia.valueChanged.connect(lambda *_: self._mostrar())
        self._mostrar()

    def _escolher_cor(self) -> None:
        c = QColorDialog.getColor(QColor(self._cor), self, "Cor do IFC")
        if c.isValid():
            self.definir_cor(c.name().upper())

    def definir_cor(self, cor: str) -> None:
        self._cor = cor
        self.cores_do_ifc.setChecked(False)
        self._mostrar()

    def _mostrar(self) -> None:
        self.botao_cor.setIcon(amostra(self._cor))
        self.botao_cor.setText(self._cor)
        self.botao_cor.setEnabled(not self.cores_do_ifc.isChecked())
        self.rotulo_transp.setText(f"{self.transparencia.value()} %")

    def campos(self) -> dict:
        return {"nome": self.nome.text().strip(), "disciplina": self.disciplina.currentData(),
                "cor": "" if self.cores_do_ifc.isChecked() else self._cor,
                "opacidade": round(1.0 - self.transparencia.value() / 100.0, 2),
                "arestas": self.arestas.isChecked(), "visivel": self.visivel.isChecked()}
