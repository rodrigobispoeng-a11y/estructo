"""Roda a tabela de ensaios de blocos no CSFM (Q.5h6) e imprime o quadro Pu,ensaio / Pu,previsto.

Uso: python tools/csfm_ensaios.py <tabela.csv> [--malha 0.08] [--modelo 2D|3D|ambos]
Colunas da tabela: `estructo.fundacoes.blocos.csfm_ensaios.COLUNAS` (CSV ';'). A tabela com os dados dos ensaios
publicados fica junto do registro da conferência; cite a fonte (autor, ano, tabela) na coluna `fonte`."""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.fundacoes.blocos import csfm_bloco as cb  # noqa: E402
from estructo.fundacoes.blocos import csfm_ensaios as ce  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tabela", type=Path)
    ap.add_argument("--malha", type=float, default=None, help="m; padrão: H/10 entre 0,04 e 0,10")
    ap.add_argument("--modelo", default="2D", choices=("2D", "3D", "ambos"))
    arg = ap.parse_args()
    modelos = ("2D", "3D") if arg.modelo == "ambos" else (arg.modelo,)
    print("id;estacas;modelo;malha_m;Pu_ensaio_kN;Pu_CSFM_kN;ens/CSFM;Pu_Blevot_kN;ens/Blevot;ruptura;fim;s")
    razoes: dict[str, list[float]] = {m: [] for m in modelos}
    rb: list[float] = []
    for en in ce.ler_tabela(arg.tabela):
        h = arg.malha or min(max(en.H / 10, 0.04), 0.10)
        for mod in modelos:
            if mod == "2D" and en.n_estacas != 2:
                continue
            t0 = time.time()
            try:
                p = ce.prever(en, h, mod)
            except cb.ForaDoDominioCSFM as e:
                print(f"{en.id};{en.n_estacas};{mod};{h:.3f};{en.Pu:.1f};;;;;{en.ruptura};fora do domínio: {e};")
                continue
            razoes[mod].append(p.razao_csfm)
            fim = "pico" if p.passou_do_pico else "SEM QUEDA"
            print(f"{en.id};{en.n_estacas};{mod};{h:.3f};{en.Pu:.1f};{p.Pu_csfm:.1f};{p.razao_csfm:.3f};"
                  f"{p.Pu_blevot:.1f};{p.razao_blevot:.3f};{en.ruptura};{fim};{time.time() - t0:.0f}")
        if en.n_estacas in (2, 3, 4):
            rb.append(en.Pu / ce.pu_blevot_tirante(en))
    for mod, r in razoes.items():
        if len(r) > 1:
            print(f"# CSFM {mod}: n = {len(r)}, média {statistics.mean(r):.3f}, CV {statistics.stdev(r) / statistics.mean(r):.3f}")
    if len(rb) > 1:
        print(f"# Blévot (tirante): n = {len(rb)}, média {statistics.mean(rb):.3f}, CV {statistics.stdev(rb) / statistics.mean(rb):.3f}")


if __name__ == "__main__":
    main()
