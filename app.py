"""Ponto de entrada do Estructo: `python app.py`."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Estructo")
    app.setOrganizationName("EstructoCalc")
    # estabilidade (28/11/2026): a coleta de lixo do Python só na linha da interface, nunca na de um cálculo
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)
    # Tela de carregamento antes dos módulos pesados (VTK, janela principal)
    from estructo_ui.splash import TelaCarregamento
    splash = TelaCarregamento()
    splash.show()
    splash.avancar(10, "Iniciando o Estructo…")
    from estructo_ui.janela_principal import JanelaPrincipal, configuracoes_do_usuario
    from estructo_ui.tema.qt import aplicar_tema
    splash.avancar(45, "Carregando o tema…")
    tema = str(configuracoes_do_usuario().value("interface/tema", "claro"))
    aplicar_tema(app, tema if tema in ("claro", "escuro") else "claro")   # VIS-02: escolha do usuário
    splash.avancar(60, "Montando a janela principal…")
    janela = JanelaPrincipal()
    splash.avancar(100, "Pronto")
    janela.show()
    splash.finish(janela)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
