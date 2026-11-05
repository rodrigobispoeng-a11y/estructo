"""Ponto de entrada do Estructo: `python app.py`."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from estructo_ui.janela_principal import JanelaPrincipal


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Estructo")
    janela = JanelaPrincipal()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
