"""Converter elementos (pedido do Eng. Rodrigo, 09/11/2026 22h45): uma janela para copiar em matriz (X e Y com número
de cópias; distância 0 = sem cópia naquela direção), mover, matriz polar, girar e refletir a seleção da planta.

As telas que o Eng. Rodrigo enviou serviram de referência das funções, não do desenho. As cópias para outros
pavimentos (Z, "anexar ao nível"), o alinhamento e a adaptação ficam para depois (D-45).
"""
from __future__ import annotations

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QRadioButton, QSpinBox, QStackedWidget, QVBoxLayout,
                               QWidget)

from estructo_ui.entrada import CampoNumerico

OPERACOES = ("Copiar", "Mover", "Matriz polar", "Girar", "Reflexão")


class JanelaConverter(QDialog):
    """Escolha da operação e dos valores; `pedido()` devolve (operação, valores) para a janela principal executar."""

    def __init__(self, n_selecionados: int, centro_padrao=(0.0, 0.0), pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConverter")
        self.setWindowTitle("Converter elementos")
        coluna = QVBoxLayout(self)
        self.contagem = QLabel(f"{n_selecionados} elemento(s) selecionado(s) na planta")
        coluna.addWidget(self.contagem)
        caixa = QGroupBox("Operação")
        grade = QGridLayout(caixa)
        self.grupo = QButtonGroup(self)
        self.opcoes: dict[str, QRadioButton] = {}
        for k, nome in enumerate(OPERACOES):
            r = QRadioButton(nome)
            r.setObjectName(f"converter_{k}")
            self.grupo.addButton(r, k)
            self.opcoes[nome] = r
            grade.addWidget(r, k // 3, k % 3)
        coluna.addWidget(caixa)
        self.paginas = QStackedWidget()
        coluna.addWidget(self.paginas, 1)

        # Copiar (matriz em X e Y)
        p = QWidget()
        f = QFormLayout(p)
        self.dx, self.dy = CampoNumerico("comprimento", 0.0), CampoNumerico("comprimento", 0.0)
        self.nx, self.ny = QSpinBox(), QSpinBox()
        for n in (self.nx, self.ny):
            n.setRange(0, 999)
            n.setValue(1)
        for rotulo, dist, n in (("X", self.dx, self.nx), ("Y", self.dy, self.ny)):
            linha = QHBoxLayout()
            linha.addWidget(dist, 1)
            linha.addWidget(QLabel("cópias"))
            linha.addWidget(n)
            f.addRow(f"Distância em {rotulo}", linha)
        nota = QLabel("Distância 0 numa direção: nenhuma cópia nela.")
        nota.setWordWrap(True)
        f.addRow(nota)
        self.paginas.addWidget(p)

        # Mover
        p = QWidget()
        f = QFormLayout(p)
        self.mx, self.my = CampoNumerico("comprimento", 0.0), CampoNumerico("comprimento", 0.0)
        f.addRow("Deslocamento em X", self.mx)
        f.addRow("Deslocamento em Y", self.my)
        self.paginas.addWidget(p)

        # Matriz polar
        p = QWidget()
        f = QFormLayout(p)
        self.pcx, self.pcy = CampoNumerico("comprimento", centro_padrao[0]), CampoNumerico("comprimento", centro_padrao[1])
        self.itens = QSpinBox()
        self.itens.setRange(2, 999)
        self.itens.setValue(4)
        self.ang_entre = CampoNumerico("angulo", 1.5707963267948966)
        self.girar_elementos = QCheckBox("Girar os elementos")
        self.girar_elementos.setChecked(True)
        f.addRow("Centro X", self.pcx)
        f.addRow("Centro Y", self.pcy)
        f.addRow("Número total de itens", self.itens)
        f.addRow("Ângulo entre os itens", self.ang_entre)
        f.addRow(self.girar_elementos)
        self.paginas.addWidget(p)

        # Girar
        p = QWidget()
        f = QFormLayout(p)
        self.gcx, self.gcy = CampoNumerico("comprimento", centro_padrao[0]), CampoNumerico("comprimento", centro_padrao[1])
        self.ang = CampoNumerico("angulo", 0.0)
        self.apagar_fonte = QCheckBox("Apagar os elementos originais")
        self.apagar_fonte.setChecked(True)
        f.addRow("Centro X", self.gcx)
        f.addRow("Centro Y", self.gcy)
        f.addRow("Ângulo de rotação", self.ang)
        f.addRow(self.apagar_fonte)
        self.paginas.addWidget(p)

        # Reflexão
        p = QWidget()
        f = QFormLayout(p)
        texto = QLabel("OK volta à planta para clicar os dois pontos do eixo de simetria (como o Espelhar); depois "
                       "vem a pergunta se apaga os originais.")
        texto.setWordWrap(True)
        f.addRow(texto)
        self.paginas.addWidget(p)

        self.grupo.idToggled.connect(lambda i, ligado: ligado and self.paginas.setCurrentIndex(i))
        self.opcoes["Copiar"].setChecked(True)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def operacao(self) -> str:
        return OPERACOES[self.grupo.checkedId()]

    def pedido(self) -> tuple[str, dict]:
        op = self.operacao()
        if op == "Copiar":
            return op, {"dx": self.dx.valor() or 0.0, "nx": self.nx.value(),
                        "dy": self.dy.valor() or 0.0, "ny": self.ny.value()}
        if op == "Mover":
            return op, {"dx": self.mx.valor() or 0.0, "dy": self.my.valor() or 0.0}
        if op == "Matriz polar":
            return op, {"centro": (self.pcx.valor() or 0.0, self.pcy.valor() or 0.0), "n_itens": self.itens.value(),
                        "angulo_entre": self.ang_entre.valor() or 0.0, "girar_elementos": self.girar_elementos.isChecked()}
        if op == "Girar":
            return op, {"centro": (self.gcx.valor() or 0.0, self.gcy.valor() or 0.0), "angulo": self.ang.valor() or 0.0,
                        "apagar_originais": self.apagar_fonte.isChecked()}
        return op, {}
