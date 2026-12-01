"""Render dos Ferros em 3D no estilo Detalhe BIM (concreto translúcido e peças opacas), para mostrar o resultado do
ray tracing com armaduras. Usa o pilar P39 dos testes (três lances e a fundação).

Uso: python tools/render_ferros_bim.py [pasta_saida] [--rascunho]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

OPACAS = ("P39-fundacao", "P39-TER")        # a fundação e o lance do térreo opacos; os de cima translúcidos
PRESETS = ("externo_branco", "interno_branco")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0]) if args else RAIZ / "docs" / "capturas"
    saida.mkdir(parents=True, exist_ok=True)
    rascunho = "--rascunho" in sys.argv
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from estructo.render import raytracing as rt
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.vista3d.renderizar import camera_do_vtk, malhas_dos_prismas
    from tests.test_pilar_desenho import _doc

    app = QApplication.instance() or QApplication(sys.argv)
    ed = JanelaDocumentoProjeto(_doc()[2])
    j = ed.abrir_3d()
    j.resize(900, 1100)
    j.show()
    app.processEvents()
    j.estilo.setCurrentIndex(j.estilo.findData("bim"))
    for i in range(j.opacas.count()):
        it = j.opacas.item(i)
        it.setCheckState(Qt.CheckState.Checked if it.text() in OPACAS else Qt.CheckState.Unchecked)
    app.processEvents()
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    malhas = malhas_dos_prismas(j.vista.cena.mostrados())
    for preset in PRESETS:
        op = rt.OpcoesRender(largura=900 if rascunho else 1400, altura=1100 if rascunho else 1700,
                             amostras=16 if rascunho else 256, passadas=4 if rascunho else 8, preset=preset,
                             superamostragem=1 if rascunho else 2, remover_ruido=True)
        cam = camera_do_vtk(j.vista.renderer.camera(), op.largura, op.altura)
        usada = []
        t0 = time.perf_counter()
        img = rt.renderizar(malhas, cam, op, informar=usada.append)
        print(f"{preset}: {time.perf_counter() - t0:.1f} s ({usada[0]})", flush=True)
        Image.fromarray(img).save(saida / f"render-ferros-bim-{preset}.png")
    j.close()


if __name__ == "__main__":
    main()
