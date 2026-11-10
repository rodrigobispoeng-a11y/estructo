"""Malha de eixos (J.3i, pedido de 09/11/2026 22h42): origem, espaçamentos em X e em Y ("3*5 4,5"), giro, extensão
além dos eixos extremos e o nome do primeiro eixo de cada direção. `pedido()` devolve os valores para a janela
principal criar os eixos (estructo/geometria/malha_eixos.py)."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit

from estructo import unidades as un
from estructo.geometria import malha_eixos as me
from estructo_ui.entrada import CampoNumerico


class JanelaMalhaEixos(QDialog):
    def __init__(self, origem=(0.0, 0.0), pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaMalhaEixos")
        self.setWindowTitle("Malha de eixos")
        forma = QFormLayout(self)
        self.x0, self.y0 = CampoNumerico("coordenada", origem[0]), CampoNumerico("coordenada", origem[1])
        linha = QHBoxLayout()
        for rotulo, campo in (("X", self.x0), ("Y", self.y0)):
            linha.addWidget(QLabel(rotulo))
            linha.addWidget(campo, 1)
        self.unidade = un.unidade_de_apresentacao("coordenada")      # 10/11/2026: cm por padrão
        forma.addRow("Origem", linha)
        fator = un.de_interna(1.0, "coordenada", self.unidade)
        self.espacos_x = QLineEdit(f"3*{un.formatar_numero(5 * fator, 0)}")
        self.espacos_y = QLineEdit(f"2*{un.formatar_numero(5 * fator, 0)}")
        for campo in (self.espacos_x, self.espacos_y):
            campo.setPlaceholderText(f"ex.: 3*{un.formatar_numero(5 * fator, 0)} {un.formatar_numero(4.5 * fator, 0)}")
        forma.addRow(f"Espaçamentos em X ({self.unidade})", self.espacos_x)
        forma.addRow(f"Espaçamentos em Y ({self.unidade})", self.espacos_y)
        self.angulo = CampoNumerico("angulo", 0.0)
        forma.addRow("Ângulo", self.angulo)
        self.extensao = CampoNumerico("coordenada", 1.0)
        forma.addRow("Extensão além dos extremos", self.extensao)
        self.primeiro_x, self.primeiro_y = QLineEdit("1"), QLineEdit("A")
        forma.addRow("Primeiro eixo em X (verticais)", self.primeiro_x)
        forma.addRow("Primeiro eixo em Y (horizontais)", self.primeiro_y)
        self.aviso = QLabel("")
        self.aviso.setObjectName("avisoMalha")
        self.aviso.setWordWrap(True)
        forma.addRow(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def pedido(self) -> dict:
        """Valores da malha; espaçamento inválido: ValueError."""
        return {"origem": (self.x0.valor() or 0.0, self.y0.valor() or 0.0),
                "espacos_x": self._em_metros(me.ler_espacamentos(self.espacos_x.text())),
                "espacos_y": self._em_metros(me.ler_espacamentos(self.espacos_y.text())),
                "angulo": self.angulo.valor() or 0.0, "extensao": self.extensao.valor() or 0.0,
                "primeiro_x": self.primeiro_x.text().strip() or "1",
                "primeiro_y": self.primeiro_y.text().strip() or "A"}

    def _em_metros(self, espacos: list[float]) -> list[float]:
        return [un.para_interna(v, "coordenada", self.unidade) for v in espacos]

    def _aceitar(self) -> None:
        try:
            self.pedido()
        except ValueError as erro:
            self.aviso.setText(f"Espaçamento inválido: {erro}")
            return
        self.accept()
