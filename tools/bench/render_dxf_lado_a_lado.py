"""Dois DXF num PNG, antes × depois, para as capturas de revisão (D-2463, D-2465).

Uso: python tools/bench/render_dxf_lado_a_lado.py <antes.dxf> <depois.dxf> <saida.png> <título antes> <título depois>
"""
import sys

import matplotlib

matplotlib.use("Agg")
import ezdxf
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend


def main(argv=None) -> int:
    antes, depois, saida, t_antes, t_depois = argv or sys.argv[1:]
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK, min_lineweight=0.15)
    fig, eixos = plt.subplots(2, 1, figsize=(22, 30))
    for ax, dxf, titulo in zip(eixos, (antes, depois), (t_antes, t_depois)):
        doc = ezdxf.readfile(dxf)
        Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
        ax.set_title(titulo, fontsize=22)
    fig.set_size_inches(22, 30)
    fig.tight_layout()
    fig.savefig(saida, dpi=110)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
