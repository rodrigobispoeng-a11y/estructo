"""Ponto de entrada do Estructo: `python app.py`."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication


def main() -> int:
    # G15.3 (02/01/2027): na cópia instalada (PyInstaller) o processo de trabalho do cálculo é o próprio Estructo.exe aberto
    # de novo; sem esta chamada, antes de tudo, cada processo do cálculo global abriria outra janela do programa
    import multiprocessing
    multiprocessing.freeze_support()
    # o atalho abre pelo pythonw.exe, sem console (stdout/stderr None): sem destino, o Dr.Jit derruba o processo ao
    # escrever um aviso no import (queda do «Renderizar», 01/12/2026). Antes de tudo, inclusive da sonda do OptiX
    from estructo_ui.registro_falhas import garantir_saidas
    garantir_saidas()
    from estructo.render.raytracing import SONDA_OPTIX
    if len(sys.argv) > 2 and sys.argv[1] == SONDA_OPTIX:
        # processo filho da sonda do OptiX (render na placa NVIDIA): roda sem abrir a janela
        from estructo.render.raytracing import _sonda_optix
        return _sonda_optix(sys.argv[2])
    from estructo_ui import autoteste
    if len(sys.argv) > 2 and sys.argv[1] == autoteste.ARGUMENTO:
        # conferência da cópia instalada (G15.3), feita pelo instalador em teste: não abre a sessão normal do usuário
        return autoteste.rodar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    app = QApplication(sys.argv)
    app.setApplicationName("Estructo")
    app.setOrganizationName("EstructoCalc")
    # 05/12/2026: botões padrão do Qt (Salvar, Descartar, Cancelar, Sim, Não) em português
    from estructo_ui import traducao_qt
    traducao_qt.instalar(app)
    # estabilidade (28/11/2026): registro de falhas e marcador de sessão antes da janela (o atalho abre sem console);
    # a pasta fica nos dados do usuário, ao lado da de recuperação (por isso depois do nome do programa)
    from estructo_ui import registro_falhas
    registro = registro_falhas.instalar()
    interrompida = registro.sessao_anterior_interrompida()
    registro.abrir_sessao()
    app.aboutToQuit.connect(registro.fechar_sessao)
    # IU.F3 (04/12/2026): a interface parada por mais de 1 s fica no registro, com a pilha de onde estava presa
    from estructo_ui import vigia_travamento
    vigia_travamento.instalar(app, registro)
    # estabilidade (28/11/2026): a coleta de lixo do Python só na linha da interface, nunca na de um cálculo
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)
    coleta_lixo.congelar_projetos()   # M11: o projeto aberto sai das coletas de ciclos
    # M11 (13/12/2026): o 3D, as malhas e as miniaturas noutras linhas cedem a vez à tela (`estructo.prioridade`)
    from estructo_ui import prioridade_tela
    prioridade_tela.instalar()
    # IU.F11 (05/12/2026): scipy e VTK carregam numa linha à parte enquanto a janela se monta (o 1.º Abrir parava 7 s)
    from estructo_ui import pre_carga
    pre_carga.iniciar()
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
    # D-923 (02/01/2027): na cópia instalada, sem licença nem teste valendo, o programa pede para entrar ou fecha aqui
    from estructo_ui.principal.licenca import abrir_com_licenca
    licenca = abrir_com_licenca(splash)
    if licenca is None:
        registro.fechar_sessao()
        return 0
    splash.avancar(60, "Montando a janela principal…")
    janela = JanelaPrincipal()
    janela.ligar_registro_de_falhas(registro, interrompida)
    splash.avancar(100, "Pronto")
    janela.show()
    splash.finish(janela)
    janela.iniciar_licenca(licenca)      # confere e renova a licença com o programa aberto
    janela.preparar_biblioteca_em_segundo_plano()   # JA.22: Blocos de detalhes sem esperar a leitura na 1ª abertura
    # JA.24: a 1ª procura de fonte de reserva (símbolos dos cartões) numa linha à parte, não na 1ª calculadora
    from PySide6.QtCore import QTimer

    from estructo_ui import aquecer_fontes
    QTimer.singleShot(1500, aquecer_fontes.iniciar)
    codigo = app.exec()
    licenca.fechar()          # a licença fica livre para outro computador
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
