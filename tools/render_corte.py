"""Render com a caixa de corte (01/12/2026): o edifício-exemplo 3D cortado ao meio por uma caixa, na placa NVIDIA
com o removedor de ruído, e o mesmo sem corte para comparar. A caixa não aparece: só o recorte das peças.

Uso: python tools/render_corte.py [pasta_saida] [--rascunho]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0]) if args else RAIZ / "docs" / "capturas"
    saida.mkdir(parents=True, exist_ok=True)
    rascunho = "--rascunho" in sys.argv
    import numpy as np
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from estructo.cena3d import CaixaCorte
    from estructo.modelo import arquivo
    from estructo.render import raytracing as rt
    from estructo_ui.vista3d.janela import JanelaVista3D
    from estructo_ui.vista3d.renderizar import camera_do_vtk, malhas_dos_prismas

    app = QApplication.instance() or QApplication(sys.argv)
    projeto = arquivo.abrir(str(RAIZ / "exemplos" / ("Edificio-exemplo-3D" + arquivo.EXTENSAO)))
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    j.resize(1000, 700)
    j.show()
    app.processEvents()
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    prismas = list(j.vista.cena.mostrados())
    v = np.concatenate([m.vertices for m in malhas_dos_prismas(prismas)])
    lo, hi = v.min(axis=0), v.max(axis=0)
    meio = (lo + hi) / 2
    # caixa: metade da frente em y (a câmera padrão olha de −y) e até meia altura, para ver lajes, vigas e pilares
    # cortados
    caixa = CaixaCorte((float(lo[0]) - 1, float(meio[1]), float(lo[2]) - 1),
                       (float(hi[0]) + 1, float(hi[1]) + 1, float(lo[2] + 0.62 * (hi[2] - lo[2]))))
    rt.variante("auto", "externo_branco")
    for nome, corte in (("sem-corte", None), ("com-caixa", caixa)):
        op = rt.OpcoesRender(largura=1920, altura=1080, amostras=64 if rascunho else 256, passadas=8,
                             preset="externo_branco", superamostragem=1 if rascunho else 2, remover_ruido=True)
        cam = camera_do_vtk(j.vista.renderer.camera(), op.largura, op.altura)
        usada = []
        t0 = time.perf_counter()
        img = rt.renderizar(malhas_dos_prismas(prismas, corte), cam, op, informar=usada.append)
        print(f"{nome}: {time.perf_counter() - t0:.1f} s ({usada[0]})", flush=True)
        Image.fromarray(img).save(saida / f"render-corte-{nome}.png")
    j.close()


if __name__ == "__main__":
    main()
