"""D-2463 (VI.11e3c): plantas de armação positiva e negativa de um pavimento antes × depois dos padrões de lajes como
o TQS (d por direção, mínima pelo Md,mín, faixa única com M̄ e %M1 = 85 %). Monta a obra como o `validar_obra`
(pasta do TQS), resolve a grelha uma vez e gera as plantas com os padrões de antes e os novos; grava os DXF e um PNG
lado a lado por face.

Uso: python tools/bench/capturar_lajes_d2463.py <pasta TQS> <planta> <saída> [CRITÉRIO=VALOR ...]
Com critérios (D-2466), o «antes» usa só eles no lugar do padrão da D-2463, ex.: lajes_wood_armer_tqs=0.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ANTES = {"lajes_altura_util_camadas_tqs": False, "lajes_minima_md_min_tqs": False,
         "lajes_faixa_unica_media_tqs": False, "lajes_faixas_pm1": 0.80}


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    pasta, planta, saida = args[:3]
    from estructo import criterios as cr
    antes = {k: bool(float(v)) if cr.POR_CHAVE[k].tipo == "sim/não" else float(v)
             for k, v in (a.split("=", 1) for a in args[3:])} or ANTES
    out = Path(saida)
    out.mkdir(parents=True, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import validar_obra as vo
    from estructo import execucao_global as eg
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    fck_v, fck_p = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _a = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        ed.fck_pilares = fck_p
    base = ep.criterios_do_tqs(lido, ed)
    pav = vo._pavimento(ed, planta)
    proj = Projeto(obra=Obra("captura", autores=["Eng. Rodrigo"]), edificios=[ed], criterios=list(base))
    r = eg.executar(proj, ed, vo.GRUPOS_VIGAS, processos=1)
    pngs = {}
    for rotulo, extra in (("antes", antes), ("depois", {})):
        proj.criterios = [*base, *(Criterio(k, v, "edifício", ed.id) for k, v in extra.items())]
        docs, avisos = ld.documentos(proj, ed, grelhas={pav.id: r.vigas[pav.id]}, pavimentos={pav.id})
        for doc in docs:
            face = "positiva" if "osit" in doc.nome else "negativa"
            dxf = out / f"{rotulo}-{face}.dxf"
            dx.exportar(doc, dxf)
            pngs.setdefault(face, []).append((rotulo, dxf))
        print(rotulo, [d.nome for d in docs], avisos[:3])
    import matplotlib
    matplotlib.use("Agg")
    import ezdxf
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    for face, lista in pngs.items():
        fig, eixos = plt.subplots(len(lista), 1, figsize=(16, 9.5 * len(lista)))
        for ax, (rotulo, dxf) in zip(eixos, lista):
            d = ezdxf.readfile(dxf)
            Frontend(RenderContext(d), MatplotlibBackend(ax), config=cfg).draw_layout(d.modelspace())
            ax.set_title(f"{planta}, armação {face}: {rotulo}", fontsize=18)
            ax.margins(0)
            ax.set_axis_off()
        fig.tight_layout()
        fig.savefig(out / f"D-2463-{planta}-{face}.png", dpi=130, bbox_inches="tight")
        plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
