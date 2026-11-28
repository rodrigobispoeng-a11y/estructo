"""Ponto de entrada do Estructo: `python app.py`."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Estructo")
    app.setOrganizationName("EstructoCalc")
    # Tela de carregamento antes dos módulos pesados (VTK, janela principal)
    from estructo_ui.splash import TelaCarregamento
    splash = TelaCarregamento()
    splash.show()
    splash.avancar(10, "Iniciando o Estructo…")
    from estructo_ui.janela_principal import JanelaPrincipal, configuracoes_do_usuario
    from estructo_ui.tema.qt import aplicar_tema
    splash.avancar(45, "Carregando o tema…")
    from estructo_ui import preferencias
    configuracoes = configuracoes_do_usuario()
    tema = str(configuracoes.value("interface/tema", "claro"))
    # VIS-02: tema escolhido pelo usuário; IU.3: tamanho do texto das Configurações
    aplicar_tema(app, tema if tema in ("claro", "escuro") else "claro", preferencias.ler(configuracoes).tamanho_texto)
    splash.avancar(60, "Montando a janela principal…")
    janela = JanelaPrincipal()
    splash.avancar(100, "Pronto")
    janela.show()
    splash.finish(janela)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
