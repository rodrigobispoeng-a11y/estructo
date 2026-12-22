"""D-2463: os DXF antes × depois de `capturar_lajes_d2463.py` (em /tmp/lajes/cap) num PNG lado a lado por face."""
import matplotlib; matplotlib.use("Agg")
import ezdxf, matplotlib.pyplot as plt
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK, min_lineweight=0.15)
d0 = "/tmp/lajes/cap/"
for face in ("positiva", "negativa"):
    imgs = []
    fig, eixos = plt.subplots(1, 2, figsize=(28, 11))
    for ax, rot in zip(eixos, ("antes", "depois")):
        doc = ezdxf.readfile(f"{d0}{rot}-{face}.dxf"); msp = doc.modelspace()
        Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp, finalize=True)
        ax.set_title(f"Cobertura, armação {face}: {rot}" + (" (padrões de antes)" if rot == "antes" else " (como o TQS, D-2463)"), fontsize=20)
    fig.set_size_inches(28, 11)
    fig.tight_layout()
    fig.savefig(f"{d0}D-2463-Cobertura-{face}.png", dpi=110)
