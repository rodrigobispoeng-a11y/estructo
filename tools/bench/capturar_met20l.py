"""Capturas da MET.20l (a placa de base e os chumbadores no detalhe da sapata e do bloco): python tools/bench/capturar_met20l.py <pasta>.

O galpão dos testes, sem dados de obra. Cada detalhe sai em DXF e em PNG."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
PREFIXO = "MET.20l"


def detalhes() -> dict:
    from test_placa_na_prancha_met20l import com_placas, desenhos
    return desenhos(com_placas())


def main(pasta: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    from estructo.desenho import dxf_documento as dxd
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    for nome, doc in detalhes().items():
        dxf, _rel = dxd.exportar(doc, saida / f"{PREFIXO}-{nome}.dxf")
        fig = plt.figure(figsize=(10, 10), dpi=200)
        ax = fig.add_axes([0, 0, 1, 1])
        cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
        Frontend(RenderContext(dxf), MatplotlibBackend(ax), config=cfg).draw_layout(dxf.modelspace(), finalize=True)
        fig.savefig(saida / f"{PREFIXO}-{nome}.png", facecolor="white")
        plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1])
