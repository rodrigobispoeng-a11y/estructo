"""Plantas de armação positiva e negativa das lajes de um pavimento do modelo-padrão de lajes (VI.11e3h, D-2558), em DXF e PNG,
para a aprovação visual. Não precisa da pasta do TQS.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_plantas_lajes.py <saída> [--uni | --uni-furo | --uni-bi | --furo-borda | --geometria] [--pavimento 1]
     [--shaft: a treliçada com shaft da CT.8, EST-OP-TRE-SHAFT]
     [--puncao: a laje lisa com pilares desalinhados, EST-OP-LAJES-PUN]
     [--c50: as lajes especiais em C50, EST-OP-LAJES-C50]     [--grelha: o aço pela grelha do pavimento, como antes da D-3944]
     [--capitel-medio: o negativo do capitel da nervurada pelo momento médio, como antes da D-4330]
     [--recorte x0,x1,y0,y1]     (em m da planta; amplia só esse trecho, num segundo PNG)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("saida")
    ap.add_argument("--uni", action="store_true")
    ap.add_argument("--uni-furo", action="store_true")
    ap.add_argument("--shaft", action="store_true")
    ap.add_argument("--puncao", action="store_true")
    ap.add_argument("--c50", action="store_true")
    ap.add_argument("--grelha", action="store_true")
    ap.add_argument("--capitel-medio", action="store_true")
    ap.add_argument("--uni-bi", action="store_true")
    ap.add_argument("--furo-borda", action="store_true")
    ap.add_argument("--geometria", action="store_true", help="o modelo-padrão de geometria especial, laje lisa com capitéis")
    ap.add_argument("--pavimento", type=int, default=1)
    ap.add_argument("--recorte")
    a = ap.parse_args(argv)
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    import matplotlib
    matplotlib.use("Agg")
    import ezdxf
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import dxf_documento as dx
    from tools.obra_padrao_lajes_tqs import projeto_lajes

    if a.shaft:
        from tools.sonda_trelicada_shaft_tqs import projeto
        proj = projeto()
    elif a.puncao:
        from tools.obra_padrao_puncao_tqs import projeto_puncao
        proj = projeto_puncao()
    elif a.geometria:
        from tools.obra_padrao_geo_tqs import projeto_geometria
        proj = projeto_geometria()
    elif a.c50:
        from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50
        proj = projeto_lajes_c50()
    else:
        proj = projeto_lajes(a.uni, uni_furo=a.uni_furo, uni_bi=a.uni_bi, furo_borda=a.furo_borda)
    ed = proj.edificios[0]
    if a.grelha:
        from estructo.modelo import Criterio
        proj.criterios.append(Criterio("lajes_esforcos_do_portico", False, "edifício", ed.id))
    if a.capitel_medio:
        from estructo.modelo import Criterio
        proj.criterios.append(Criterio("lajes_nervurada_capitel_faixas_tqs", False, "edifício", ed.id))
    pav = ed.pavimentos[a.pavimento]
    docs, avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    print([d.nome for d in docs], *avisos, sep="\n")
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    for i, doc in enumerate(docs):
        nome = f"{i}-" + "".join(c if c.isalnum() else "-" for c in doc.nome)
        dx.exportar(doc, out / f"{nome}.dxf")
        d = ezdxf.readfile(out / f"{nome}.dxf")
        fig, ax = plt.subplots(figsize=(18, 13))
        Frontend(RenderContext(d), MatplotlibBackend(ax), config=cfg).draw_layout(d.modelspace())
        ax.margins(0)
        ax.set_axis_off()
        fig.set_size_inches(18, 13)                   # o desenho encolhe a figura para a proporção dele
        fig.savefig(out / f"{nome}.png", dpi=170, bbox_inches="tight")
        if a.recorte:
            x0, x1, y0, y1 = (float(v) * 100 for v in a.recorte.split(","))       # o DXF das plantas sai em cm
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            fig.savefig(out / f"{nome}-recorte.png", dpi=150, bbox_inches="tight")
        plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
