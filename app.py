"""Ponto de entrada do Estructo: `python app.py`."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.tema.qt import aplicar_tema


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Estructo")
    app.setOrganizationName("EstructoCalc")
    aplicar_tema(app)
    janela = JanelaPrincipal()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
