"""GR.8: captura do desenho da grelha do Estructo no modelo-padrão (Mod-Padrao.estr, Tipo) com o contorno livre das
lajes no nível 240 (balanços L1 e L5 com os cantos em cordas, patamar L8), para o lado a lado com o GRE0003.DWG do TQS
(`gre_json_png.py` com o recorte «balanco»).

capturar_gr8.py <Mod-Padrao.estr> <pasta de saída> [xmin ymin xmax ymax]   (janela real: xvfb-run, QT_QPA_PLATFORM=xcb)

Imprime a janela do modelo visível (para recortar o lado do TQS igual) e grava o DXF."""
import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    estr, saida = sys.argv[1], sys.argv[2]
    caixa = tuple(map(float, sys.argv[3:7])) if len(sys.argv) >= 7 else (-8.0, -0.3, -3.8, 9.0)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from estructo.analitico import desenho_grelha as dg
    from estructo.modelo import arquivo
    from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    try:
        aplicar_tema(app)
    except TypeError:
        pass
    proj = arquivo.abrir(estr)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome.lower().startswith("tipo"))
    j = JanelaDesenhoGrelha(proj, ed, pav.id, f"{ed.nome} › {pav.nome}")
    j.resize(820, 1900)
    j.show()
    from PySide6.QtGui import QCursor
    QCursor.setPos(2500, 2000)                    # o ponteiro fora do desenho
    for _ in range(20):
        app.processEvents()
    for nome, cx in {"GR8-estructo-balanco": caixa, "GR8-estructo-inteira": None}.items():
        if cx is None:
            j.vista.enquadrar()
        else:
            j.vista.enquadrar(margem=0.0, caixa=cx)
        for _ in range(10):
            app.processEvents()
        j.grab().save(os.path.join(saida, nome + ".png"))
        j.vista.canvas.viewport().grab().save(os.path.join(saida, nome + "-vista.png"))   # só o desenho
        vp = j.vista.canvas.viewport().rect()
        (xa, ya), (xb, yb) = j.vista._modelo_no_pixel(0, vp.height()), j.vista._modelo_no_pixel(vp.width(), 0)
        print(nome, "visível", round(xa, 4), round(ya, 4), round(xb, 4), round(yb, 4), vp.width(), vp.height())
    print("linhas 240:", sum(1 for ln in j.desenho.linhas if ln.nivel == dg.N_BALANCO))
    dg.gravar_dxf(j.desenho, os.path.join(saida, "GR8-estructo.dxf"))
    print("ok", saida)
