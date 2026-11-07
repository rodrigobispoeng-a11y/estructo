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
    from estructo_ui.janela_principal import configuracoes_do_usuario
    tema = str(configuracoes_do_usuario().value("interface/tema", "claro"))
    aplicar_tema(app, tema if tema in ("claro", "escuro") else "claro")   # VIS-02: escolha do usuário
    janela = JanelaPrincipal()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
