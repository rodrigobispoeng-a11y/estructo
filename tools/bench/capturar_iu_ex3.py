"""IU.EX3: as barras em unifilar, na janela 3D e nas vistas de trabalho do aço, antes e depois, e o GIF da troca.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1700x960x24" python tools/bench/capturar_iu_ex3.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import QPoint, QSettings
    from PySide6.QtGui import QPainter
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.quadro import SELECIONAR
    aplicar_tema(app)
    g = galpao()
    fazer(g, lgm.BASE, *g.e.pilares)
    fazer(g, lgm.TOPO, g.v1, *g.e.pilares[:2])
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]

    def foto(w, nome, menu=None):
        QTest.qWait(500)
        imagem = app.primaryScreen().grabWindow(w.winId())
        if menu is not None:
            p = QPainter(imagem)
            p.drawPixmap(w.mapFromGlobal(menu.mapToGlobal(QPoint(0, 0))), menu.grab())
            p.end()
        imagem.save(str(saida / f"iu-ex3-{nome}.png"))

    v = j.abrir_vista_de_trabalho()
    v.resize(1640, 920)
    for em_3d, nome in ((False, "plana"), (True, "trabalho-3d")):
        if em_3d:
            v.abrir_3d()
            v.usar(SELECIONAR)
        for ligado in (False, True):
            v.acao_unifilar.setChecked(ligado)
            foto(v, f"{nome}-{'2-unifilar' if ligado else '1-perfis'}")
    v.hide()
    w = j.abrir_vista3d_em_janela()
    w.resize(1640, 920)
    w.show()
    QTest.qWait(1200)
    foto(w, "3d-1-perfis")
    w.vista.definir_exibicao("unifilar")
    foto(w, "3d-2-unifilar")
    w.vista.selecionar([e.barras_metalicas[0].id])
    w.vista.desenhar_agora()
    foto(w, "3d-3-escolhida")
    w.vista.selecionar([])
    botao = w.botoes["exibicao"]
    menu = botao.menu()
    menu.popup(botao.mapToGlobal(QPoint(0, botao.height())))
    foto(w, "3d-4-menu", menu)
    menu.close()
    quadros = [Image.open(saida / f"iu-ex3-{n}.png").convert("RGB").resize((1100, 617)) for n in
               ("3d-1-perfis", "3d-4-menu", "3d-2-unifilar", "3d-3-escolhida", "trabalho-3d-1-perfis", "trabalho-3d-2-unifilar")]
    quadros[0].save(saida / "iu-ex3.gif", save_all=True, append_images=quadros[1:], duration=1500, loop=0)
    os._exit(0)


if __name__ == "__main__":
    pasta = Path(sys.argv[1]).resolve()
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
