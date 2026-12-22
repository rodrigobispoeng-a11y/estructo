"""Bitola do negativo de cada apoio («após predimensionamento», RELDTFNG.LST) pela regra do Estructo (D-2494, VI.11c3h).

Para cada apoio das obras TQS, a maior bitola dos dois lados (D-2436) achada de dois jeitos: «uma passada» (1.ª linha da
tabela de arranjos que cobre (1 − t)·As com d′ = piso, a hipótese antiga da D-2494) e «direta» (a As do CG de cada
arranjo, D-2490, a do código). Mostra os apoios que não batem com a bitola listada, separando extremos e internos.

Uso: python tools/bench/bitola_apoio_reldtfng.py <pastas das obras TQS> [--tol 0.032]
Dados das obras só fora do repositório.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--tol", type=float, default=0.032)
    a = ap.parse_args(argv)
    import bitola_predim_reldtfng as bp
    from estructo.vigas import dimensionamento as dm
    apoios: dict = {}
    for pasta in a.pastas:
        for arq in sorted(glob.glob(os.path.join(pasta, "**", "RELDTFNG.LST"), recursive=True)):
            for s in bp.ler(arq):
                apoios.setdefault((arq, s["viga"], s["apoio"]), []).append(s)
    regras = {"uma passada": lambda s: bp.bitola_predim(s, a.tol, dm), "direta": lambda s: bp.direta(s, a.tol, dm)[1]}
    for tipo, lados in (("extremos", 1), ("internos", 2)):
        grupo = {k: v for k, v in apoios.items() if len(v) == lados}
        for nome, regra in regras.items():
            erros = [(k, max(map(regra, v)), v) for k, v in grupo.items() if max(map(regra, v)) != v[0]["fi_predim"]]
            print(f"{tipo}, {nome}: {len(grupo) - len(erros)}/{len(grupo)}")
            for (arq, viga, apoio), phi, v in erros:
                planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
                print(f"    {planta} {viga} apoio {apoio}: ø{phi:g} × TQS ø{v[0]['fi_predim']:g}; "
                      + "; ".join(f"M {s['mk']:.1f} tf·cm, {s['passos']}" for s in v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
