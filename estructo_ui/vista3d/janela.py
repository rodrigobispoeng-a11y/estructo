"""Vista 3D em janela própria (I.6, parte do G.2/VIS-05): a mesma `Vista3D`, fora das abas, para outro monitor.

A janela segue a seleção do projeto e as diferenças do modelo como as outras vistas 3D; ocultar, isolar, transparência,
cor e corte são dela (D-27). Fecha sozinha quando o edifício sai do projeto.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from estructo_ui.vista3d.widget import Vista3D


class JanelaVista3D(QWidget):
    fechada = Signal(object)

    def __init__(self, edificio, pavimento_id: str | None = None, fundo_escuro: bool = False) -> None:
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("janelaVista3d")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.vista = Vista3D(self, fundo_escuro)
        self.vista.acao_em_janela.setVisible(False)     # já está numa janela própria
        self.vista.separador_em_janela.setVisible(False)
        self.vista.acao_menu_em_janela.setVisible(False)
        coluna.addWidget(self.vista)
        self.edificio = edificio
        self.setWindowTitle(f"Estructo • 3D • {edificio.nome}")
        self.vista.carregar(edificio, pavimento_id, modo="edificio")
        self.resize(1200, 800)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        self.fechada.emit(self)
        super().closeEvent(evento)
