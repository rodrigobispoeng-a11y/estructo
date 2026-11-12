"""Copiar planta (pedido do Eng. Rodrigo, 11/11/2026 19h14): escolha do que copiar da planta atual para a planta
imediatamente acima, nas mesmas coordenadas. A cópia é o comando de domínio `copiar_planta` (um Ctrl+Z)."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from estructo.modelo.comandos import GRUPOS_COPIAR_PLANTA
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES


class JanelaCopiarPlanta(QDialog):
    def __init__(self, origem: str, destino: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCopiarPlanta")
        self.setWindowTitle("Copiar planta")
        coluna = QVBoxLayout(self)
        rotulo = QLabel(f"De <b>{origem}</b> para <b>{destino}</b> (a planta imediatamente acima), nas mesmas "
                        "coordenadas.")
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        self.caixas: dict[str, QCheckBox] = {}
        for grupo in GRUPOS_COPIAR_PLANTA:
            caixa = QCheckBox(grupo)
            caixa.setObjectName(f"copiar_{grupo}")
            caixa.setChecked(grupo in ("Vigas", "Lajes"))
            caixa.toggled.connect(lambda *_: self._atualizar())
            self.caixas[grupo] = caixa
            coluna.addWidget(caixa)
        atalhos = QHBoxLayout()
        for texto, marcar in (("Todos", True), ("Nenhum", False)):
            b = QPushButton(texto)
            b.clicked.connect(lambda _=False, m=marcar: [c.setChecked(m) for c in self.caixas.values()])
            atalhos.addWidget(b)
        atalhos.addStretch(1)
        coluna.addLayout(atalhos)
        nota = QLabel("Os pilares não são copiados: eles continuam pelas plantas em que nascem e morrem (Dados do "
                      "pilar). Furo de viga só vai junto com a viga.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Copiar")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self._atualizar()

    def grupos(self) -> list[str]:
        return [g for g, c in self.caixas.items() if c.isChecked()]

    def _atualizar(self) -> None:
        ok = bool(self.grupos())
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "Escolha o que copiar")
