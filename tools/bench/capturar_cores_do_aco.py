"""Capturas do aço na cor do layer (25/12/2026): a caixa de layers ao lado do galpão no 3D, os estilos e a vista de trabalho.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2180x1000x24" python tools/bench/capturar_cores_do_aco.py <pasta de saída>"""
from __future__ import annotations

import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    saida = os.path.abspath(sys.argv[1])
    os.makedirs(saida, exist_ok=True)
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    os.chdir(raiz)
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.estilo3d import EXIBICOES
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tools.bench.capturar_met20e import galpao
    app = QApplication([])
    aplicar_tema(app)

    def foto(nome: str) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow(0).save(os.path.join(saida, nome + ".png"))
        print(nome, flush=True)

    projeto, _g = galpao()
    m = JanelaPrincipal()
    m.definir_projeto(projeto)
    m.selecionar_na_arvore(m.nos["Edifícios"].child(0).data())
    caixa = m.layers.abrir_caixa()
    caixa.setFixedWidth(560)
    caixa.resize(560, 960)
    caixa.move(0, 0)
    j = JanelaVista3D(projeto.edificios[0])
    j.move(570, 0)
    j.resize(1600, 960)
    j.show()
    for k, chave in enumerate(EXIBICOES, 1):
        j.vista.definir_exibicao(chave)
        j.vista.desenhar_agora()
        foto(f"cores-{k}-{chave}")
    j.hide()
    w = m.abrir_nos_e_barras()
    m.hide()
    w.move(570, 0)
    w.resize(1600, 960)
    w.quadro_3d.enquadrar()
    foto("cores-6-vista-de-trabalho")
    os._exit(0)
