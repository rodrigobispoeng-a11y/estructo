"""D-2365: detalhes dos blocos de uma obra do TQS importada, em PNG, para a revisão visual (antes × depois de uma troca de
critério dos blocos). Sem o processamento global inteiro: o pórtico e os blocos (`fundacoes.blocos.processamento`).

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/bench/blocos_obra_desenho.py <pasta do edifício no TQS ou projeto .estr> <pasta de saída> [--criterio NOME=VALOR ...]

Grava <saída>/<bloco>.png e <bloco>.dxf e imprime o As das faixas de cada bloco. Os arquivos têm dados da obra: só no
material privado.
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
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.desenho import dxf_documento as dxd
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    if a.pasta_tqs.lower().endswith(".estr"):                    # projeto do Estructo
        from estructo.modelo import arquivo
        proj = arquivo.abrir(a.pasta_tqs)
        ed = proj.edificios[0]
    else:
        lido = ep.ler_pasta(a.pasta_tqs)
        ed, _av = ep.importar(lido, 30.0, semente_ids=f"VI.10:{Path(a.pasta_tqs).name}", fck_vigas_por_planta=True)
        proj = Projeto(obra=Obra("blocos", autores=["A"]), edificios=[ed], criterios=ep.criterios_do_tqs(lido, ed))
    for txt in a.criterio:
        k, v = txt.split("=", 1)
        d = cr.POR_CHAVE[k]
        val = v if d.tipo == "escolha" else (v not in ("0", "False") if d.tipo == "sim/não" else float(v))
        proj.criterios = [c for c in proj.criterios if c.chave != k] + [Criterio(k, val, "edifício", ed.id)]
    proc = pb.processar(proj, ed)
    for b in proc.ordenados():
        nec = b.necessidades
        fx = "; ".join(f"{f.direcao} {f.posicao:+.2f}: {f.as_cm2:.2f}" for f in (nec.faixas if nec else ()))
        print(f"{b.nome}: {fx or b.erro or b.erro_armacao}")
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    for pav in ed.pavimentos:
        if not getattr(pav, "blocos", None):
            continue
        docs, avisos = bm.documentos(ed, pav, proj.criterios, proc)
        for aviso in avisos:
            print("aviso:", aviso)
        for doc in docs:
            dxf, _rel = dxd.exportar(doc, saida / f"{doc.nome}.dxf")
            fig = plt.figure(figsize=(10, 10), dpi=200)
            ax = fig.add_axes([0, 0, 1, 1])
            ctx = RenderContext(dxf)
            cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
            Frontend(ctx, MatplotlibBackend(ax), config=cfg).draw_layout(dxf.modelspace(), finalize=True)
            fig.savefig(saida / f"{doc.nome}.png", facecolor="white")
            plt.close(fig)


if __name__ == "__main__":
    main()
