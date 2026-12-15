"""GR.1: capturas do desenho da grelha do pavimento (como o GRE####.DWG do TQS) no edifício-exemplo.

capturar_gr1.py <pasta de saída> [nome do pavimento] [prefixo, GR1]

Monta o edifício-exemplo (tools/exemplo_3d.py), abre a janela do desenho da grelha do pavimento e grava a vista
inteira e os zooms no pilar do canto (0; 0), no pilar central (4,5; 5,0) e numa viga. Rodar com janela real
(xvfb-run, QT_QPA_PLATFORM=xcb) para a captura ficar como a tela do Windows."""
import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    sys.path.insert(0, os.path.join(raiz, "tools"))
    saida = sys.argv[1]
    nome_pav = sys.argv[2] if len(sys.argv) > 2 else "Tipo"
    prefixo = sys.argv[3] if len(sys.argv) > 3 else "GR1"
    os.makedirs(saida, exist_ok=True)
    from exemplo_3d import projeto_exemplo
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    try:
        aplicar_tema(app)
    except TypeError:
        pass
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == nome_pav)
    j = JanelaDesenhoGrelha(projeto, ed, pav.id, f"{ed.nome} › {pav.nome}")
    j.resize(1600, 900)
    j.show()
    for _ in range(20):
        app.processEvents()
    vistas = {f"{prefixo}-grelha-inteira": None, f"{prefixo}-grelha-pilar-canto": (-0.4, -0.35, 1.2, 0.6),
              f"{prefixo}-grelha-pilar-central": (3.9, 4.55, 5.1, 5.45),
              f"{prefixo}-grelha-viga": (1.4, -0.2, 3.0, 0.45),
              f"{prefixo}-grelha-carga-parcial": (8.6, 7.1, 10.4, 9.1)}
    for nome, caixa in vistas.items():
        j.vista.enquadrar(margem=0.02, caixa=caixa) if caixa else j.vista.enquadrar()
        for _ in range(10):
            app.processEvents()
        j.grab().save(os.path.join(saida, nome + ".png"))
    from estructo.analitico import desenho_grelha as dg
    dg.gravar_dxf(j.desenho, os.path.join(saida, f"{prefixo}-grelha.dxf"))
    print("ok", saida)
