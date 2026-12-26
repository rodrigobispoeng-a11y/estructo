"""O galpão metálico com ligações no render, em cada preset pedido (material do aço, 26/12/2026).

python tools/bench/render_estrutura_metalica.py <pasta de saída> [preset ...]"""
from __future__ import annotations

import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    saida = os.path.abspath(sys.argv[1])
    os.makedirs(saida, exist_ok=True)
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import numpy as np
    from PIL import Image
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.cena3d import Cena3D, RendererNulo
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.render import raytracing as rt
    from estructo_ui.vista3d.renderizar import malhas_dos_prismas
    g = galpao()
    fazer(g, lgm.BASE, *g.e.pilares, furos_graute="2")
    fazer(g, lgm.TOPO, g.mez.vigas[0], *g.e.pilares[:3])
    fazer(g, lgm.SIMPLES, g.mez.vigas[2], g.mez.vigas[0])
    fazer(g, lgm.NO, g.p1, g.d1)
    cena = Cena3D(RendererNulo())
    cena.carregar(g.e)
    solidos = cena.desenhados()
    print(sorted({(p.tipo, getattr(p, "cor", None)) for p in solidos}, key=str))
    malhas = malhas_dos_prismas(solidos)
    v = np.concatenate([m.vertices for m in malhas])
    lo, hi = v.min(axis=0), v.max(axis=0)
    centro, d = (lo + hi) / 2, float(np.linalg.norm(hi - lo))
    geral = rt.CameraRender(posicao=tuple(centro + d * np.array((-0.75, -1.05, 0.45))), alvo=tuple(centro), campo_visao=30.0)
    base = rt.CameraRender(posicao=(1.3, -2.0, 1.3), alvo=(0.05, 0.0, 0.35), campo_visao=32.0)
    for nome in sys.argv[2:] or ("externo_sol",):
        for vista, camera in (("geral", geral), ("base", base)):
            img = np.asarray(rt.renderizar(malhas, camera, rt.OpcoesRender(largura=1000, altura=620, amostras=96, preset=nome)))
            Image.fromarray(img).save(os.path.join(saida, f"{nome}-{vista}.png"))
            print(nome, vista, img.shape, flush=True)
