"""Configuração dos modos de captura (J.19, pedido do Eng. Rodrigo de 11/11/2026 19h22): os modos do AutoCAD com o
ícone do marcador, Ligar todos, Limpar e o raio de captura em pixels."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema.qt import icone

DESCRICOES = {
    "Extremidade": "Pontas das linhas e vértices dos contornos",
    "Ponto médio": "Meio de cada linha e de cada lado",
    "Centro": "Centro do círculo e do arco (também com o cursor sobre a curva)",
    "Centro geométrico": "Centroide do contorno fechado (pilar, laje, polígono, hachura)",
    "Nó": "Pontos de definição das cotas e marcas de nível",
    "Quadrante": "Pontos a 0°, 90°, 180° e 270° do círculo e do arco",
    "Interseção": "Cruzamento de duas linhas",
    "Extensão": "Prolongamento da linha tocada por último, além da ponta",
    "Inserção": "Ponto de inserção do pilar, do texto e do símbolo",
    "Perpendicular": "Pé da perpendicular a partir do ponto anterior",
    "Tangente": "Ponto de tangência ao círculo a partir do ponto anterior",
    "Mais próximo": "Ponto da linha ou da curva mais perto do cursor",
    "Interseção aparente": "Cruzamento das linhas prolongadas",
    "Paralelo": "Paralela à linha tocada por último, a partir do ponto anterior",
    "No eixo": "Ponto sobre o eixo de uma viga",
    "Ortogonal": "Só nas direções x e y (ou do sistema local), F10 ou Shift+F10",
}


class JanelaCapturas(QDialog):
    def __init__(self, icones: dict[str, str], ligadas, raio_px: int = 10, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCapturas")
        self.setWindowTitle("Modos de captura")
        coluna = QVBoxLayout(self)
        grupo = QGroupBox("Modos de captura ligados")
        grade = QGridLayout(grupo)
        self.caixas: dict[str, QCheckBox] = {}
        nomes = list(icones)
        metade = (len(nomes) + 1) // 2
        for k, nome in enumerate(nomes):
            caixa = QCheckBox(nome)
            caixa.setObjectName(f"capturaModo_{icones[nome]}")
            caixa.setIcon(icone(icones[nome]))
            caixa.setToolTip(DESCRICOES.get(nome, ""))
            caixa.setChecked(nome in set(ligadas))
            grade.addWidget(caixa, k % metade, k // metade)
            self.caixas[nome] = caixa
        coluna.addWidget(grupo)
        botoes = QHBoxLayout()
        todos = QPushButton("Ligar todos")
        todos.setObjectName("capturasTodos")
        todos.clicked.connect(lambda: self._marcar_todos(True))
        limpar = QPushButton("Limpar")
        limpar.setObjectName("capturasLimpar")
        limpar.clicked.connect(lambda: self._marcar_todos(False))
        botoes.addWidget(todos)
        botoes.addWidget(limpar)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        forma = QFormLayout()
        self.raio = QSpinBox()
        self.raio.setObjectName("capturasRaio")
        self.raio.setRange(3, 30)
        self.raio.setSuffix(" px")
        self.raio.setValue(int(raio_px))
        self.raio.setToolTip("Distância do cursor, na tela, em que a captura acode")
        forma.addRow("Raio de captura", self.raio)
        coluna.addLayout(forma)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)

    def _marcar_todos(self, sim: bool) -> None:
        for caixa in self.caixas.values():
            caixa.setChecked(sim)

    def ligadas(self) -> set[str]:
        return {n for n, c in self.caixas.items() if c.isChecked()}

    def raio_px(self) -> int:
        return int(self.raio.value())
