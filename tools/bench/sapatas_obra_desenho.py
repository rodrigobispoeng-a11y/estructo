"""D-2366: detalhes das sapatas isoladas de uma obra do TQS importada (ou de um projeto .estr), em PNG, para a revisão
visual (antes × depois de uma troca de critério das sapatas). Sem o processamento global inteiro: o pórtico e as
sapatas (`fundacoes.sapatas.processamento`).

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/bench/sapatas_obra_desenho.py <pasta do edifício no TQS ou projeto .estr> <pasta de saída> [--criterio NOME=VALOR ...]

Grava <saída>/<sapata>.png e <sapata>.dxf e imprime o As (cm²) de cada sapata nas duas direções. Os arquivos têm dados
da obra: só no material privado.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta_tqs")
    ap.add_argument("saida")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    from estructo import criterios as cr
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.desenho import dxf_documento as dxd
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    if a.pasta_tqs.lower().endswith(".estr"):                    # projeto do Estructo
        from estructo.modelo import arquivo
        proj = arquivo.abrir(a.pasta_tqs)
        ed = proj.edificios[0]
    else:
        lido = ep.ler_pasta(a.pasta_tqs)
        ed, _av = ep.importar(lido, 30.0, semente_ids=f"VI.10:{Path(a.pasta_tqs).name}", fck_vigas_por_planta=True)
        proj = Projeto(obra=Obra("sapatas", autores=["A"]), edificios=[ed], criterios=ep.criterios_do_tqs(lido, ed))
    for txt in a.criterio:
        k, v = txt.split("=", 1)
        d = cr.POR_CHAVE[k]
        val = v if d.tipo == "escolha" else (v not in ("0", "False") if d.tipo == "sim/não" else float(v))
        proj.criterios = [c for c in proj.criterios if c.chave != k] + [Criterio(k, val, "edifício", ed.id)]
    proc = ps.processar(proj, ed)
    for item in proc.sapatas.values():
        malhas = (item.armadura or {}).get("malhas") or {}
        txt = "; ".join(f"{k}: {m}" for k, m in sorted(malhas.items(), key=str))
        print(f"{item.nome}: {item.erro or txt}")
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    for pav in ed.pavimentos:
        if not getattr(pav, "sapatas", None):
            continue
        feitos, avisos = dt.dados_das_sapatas(ed, pav, (), proc)
        for aviso in avisos:
            print("aviso:", aviso)
        for s, d in feitos:
            doc = sd.novo(d)
            dxf, _rel = dxd.exportar(doc, saida / f"{s.nome}.dxf")
            fig = plt.figure(figsize=(10, 10), dpi=200)
            ax = fig.add_axes([0, 0, 1, 1])
            ctx = RenderContext(dxf)
            cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
            Frontend(ctx, MatplotlibBackend(ax), config=cfg).draw_layout(dxf.modelspace(), finalize=True)
            fig.savefig(saida / f"{s.nome}.png", facecolor="white")
            plt.close(fig)


if __name__ == "__main__":
    main()
