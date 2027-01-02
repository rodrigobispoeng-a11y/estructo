"""Eixos pelos pilares (pedidos do Eng. Rodrigo de 21/11/2026, modelo da janela «Geração automática de eixos de
locação» que ele mostrou): configuração prévia antes de gerar a malha sobre os pilares existentes. `pedido()` devolve
os valores para a janela principal (estructo/geometria/malha_eixos.py e estructo/desenho/cotas_eixos.py)."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QGroupBox, QLabel,
                               QLineEdit, QVBoxLayout)

from estructo import unidades as un
from estructo_ui.entrada import CampoNumerico

DISTANCIA_MAXIMA_PADRAO = 1.50     # m: pilar afastado mais que isso do alinhamento cria um eixo novo (pedido de 21/11)
EXTENSAO_PADRAO = 1.00             # m além dos pilares extremos, como na Malha de eixos


class JanelaEixosPelosPilares(QDialog):
    def __init__(self, n_pilares: int = 0, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEixosPelosPilares")
        self.setWindowTitle("Eixos pelos pilares")
        grade = QGridLayout()
        rotulo = QGroupBox("Rótulo")
        f = QFormLayout(rotulo)
        self.primeiro_y, self.primeiro_x = QLineEdit("A"), QLineEdit("1")
        f.addRow("Horizontal", self.primeiro_y)
        f.addRow("Vertical", self.primeiro_x)
        grade.addWidget(rotulo, 0, 0)
        geracao = QGroupBox("Geração")
        f = QFormLayout(geracao)
        self.distancia_maxima = CampoNumerico("coordenada", DISTANCIA_MAXIMA_PADRAO)
        self.distancia_maxima.setToolTip("Pilar afastado mais que esta distância do eixo cria um eixo novo")
        f.addRow("Distância máxima", self.distancia_maxima)
        self.extensao = CampoNumerico("coordenada", EXTENSAO_PADRAO)
        f.addRow("Extensão além dos pilares", self.extensao)
        self.angulo = CampoNumerico("angulo", 0.0)
        f.addRow("Ângulo do sistema", self.angulo)
        for campo in (self.distancia_maxima, self.extensao, self.angulo):
            campo.setMinimumWidth(130)                  # campo e unidade: estreito, cortava o primeiro dígito («50,00 cm»)
        grade.addWidget(geracao, 0, 1)
        cotagem = QGroupBox("Cotagem")
        v = QVBoxLayout(cotagem)
        self.cota_cadeia = QCheckBox("Cotas entre eixos")
        self.cota_cadeia.setChecked(True)
        self.cota_acumulada = QCheckBox("Cotagem acumulada")
        self.cota_acumulada.setChecked(True)
        for c in (self.cota_cadeia, self.cota_acumulada):
            v.addWidget(c)
        grade.addWidget(cotagem, 1, 0)
        aplicacao = QGroupBox("Aplicação")
        v = QVBoxLayout(aplicacao)
        # pedido de 21/11/2026: os eixos e as cotas se repetem em todas as plantas, com a configuração desta; numa
        # planta, os eixos fora dos alinhamentos de pilares podem ser apagados (somem só dela)
        self.todas_plantas = QCheckBox("Todas as plantas do edifício")
        self.todas_plantas.setChecked(True)
        self.todas_plantas.setToolTip("Desmarcado: os eixos e as cotas só nesta planta")
        v.addWidget(self.todas_plantas)
        grade.addWidget(aplicacao, 1, 1)
        corpo = QVBoxLayout(self)
        corpo.addLayout(grade)
        self.aviso = QLabel(f"{n_pilares} pilares na planta de trabalho." if n_pilares else
                            "Nenhum pilar na planta de trabalho.")
        self.aviso.setObjectName("avisoEixosPilares")
        self.aviso.setWordWrap(True)
        corpo.addWidget(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        corpo.addWidget(botoes)

    def pedido(self) -> dict:
        """Valores em unidades internas (m, rad)."""
        return {"primeiro_x": self.primeiro_x.text().strip() or "1",
                "primeiro_y": self.primeiro_y.text().strip() or "A",
                "distancia_maxima": self.distancia_maxima.valor() or 0.0,
                "extensao": self.extensao.valor() or 0.0, "angulo": self.angulo.valor() or 0.0,
                "cadeia": self.cota_cadeia.isChecked(), "acumulada": self.cota_acumulada.isChecked(),
                "todas_plantas": self.todas_plantas.isChecked()}

    def _aceitar(self) -> None:
        if (self.distancia_maxima.valor() or 0.0) <= 0:
            unidade = un.unidade_de_apresentacao("coordenada")
            self.aviso.setText(f"A distância máxima precisa ser maior que zero ({unidade}).")
            return
        self.accept()
