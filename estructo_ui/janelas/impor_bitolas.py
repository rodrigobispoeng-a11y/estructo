"""Janela «Imposição de bitolas» como a do TQS V26 (levantamento de 28/11/2026, captura 25 do editor de vigas): uma linha
por seção da flexão da viga (negativo de cada apoio, positivo de cada vão), a As do cálculo e a bitola: «Cálculo» deixa
a do dimensionamento, outra impõe. «Processar» reprocessa a viga com as impostas (D-726)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout

from estructo.vigas.parametros import BITOLAS_MM

CALCULO = "Cálculo"


def _mm(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


class JanelaImporBitolas(QDialog):
    def __init__(self, nome_viga: str, secoes: list[dict], impostas: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Imposição de bitolas ({nome_viga})")
        self.secoes = secoes
        col = QVBoxLayout(self)
        aviso = QLabel("A viga se reprocessa com as bitolas impostas: a quantidade sai da As e do MRd do arranjo real. "
                       "Edições de ferros que não acharem mais as barras viram aviso.")
        aviso.setWordWrap(True)
        col.addWidget(aviso)
        self.tabela = QTableWidget(len(secoes), 3)
        self.tabela.setObjectName("tabelaImporBitolas")
        self.tabela.setHorizontalHeaderLabels(["Seção", "As (cm²)", "Bitola (mm)"])
        self.tabela.verticalHeader().setVisible(False)
        self.combos: list[QComboBox] = []
        for i, s in enumerate(secoes):
            face = "positivo" if s.get("positivo") else "negativo"
            rot = s["rotulo"] if "negativo" in s["rotulo"] else f"{s['rotulo']} ({face})"
            self.tabela.setItem(i, 0, QTableWidgetItem(rot))
            self.tabela.setItem(i, 1, QTableWidgetItem(f"{s['as']:.2f}".replace(".", ",")))
            combo = QComboBox()
            combo.addItem(f"{CALCULO} (ø {_mm(s.get('phi_calculo') or 16.0)})", None)
            for b in BITOLAS_MM:
                if b >= 6.3:
                    combo.addItem(_mm(b), b)
            atual = impostas.get(s["rotulo"])
            combo.setCurrentIndex(max(0, combo.findData(float(atual))) if atual else 0)
            self.tabela.setCellWidget(i, 2, combo)
            self.combos.append(combo)
        self.tabela.resizeColumnsToContents()
        self.tabela.setMinimumWidth(420)
        col.addWidget(self.tabela)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Processar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def valores(self) -> dict[str, float]:
        """{rótulo: φ} só das seções com bitola imposta (as em «Cálculo» ficam de fora)."""
        return {s["rotulo"]: float(c.currentData()) for s, c in zip(self.secoes, self.combos)
                if c.currentData() is not None}
