"""IFC.1: confere um edifício montado de um IFC contra o próprio arquivo. Uso: python tools/bench/conferir_edificio_ifc.py modelo.ifc

Monta o edifício, exporta o que foi montado e compara, por tipo de elemento, o volume dos sólidos dos dois arquivos. Não grava nada
fora da pasta temporária.
"""
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def volume(v, t) -> float:
    a, b, c = (v[t[:, k]] - v.mean(0) for k in range(3))
    return abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)


def volumes(lido) -> dict:
    soma = defaultdict(float)
    for p in lido.pecas:
        if p.papel != "fora" and p.sistema == "concreto":
            # o patamar e a rampa saem do programa como laje, e a base do muro, que no arquivo pode ser uma sapata, junto com ele
            soma[{"patamar": "laje", "rampa": "laje", "contenção": "fundação"}.get(p.papel, p.papel)] += volume(p.vertices, p.triangulos)
    return soma


def main(caminho: str) -> None:
    from estructo.bim import edificio_ifc as ei
    from estructo.bim import exportar_ifc as ex
    t = time.time()
    lido = ei.ler(caminho)
    t1 = time.time()
    r = ei.montar(lido, "Conferência")
    print(f"ler {t1 - t:.1f} s, montar {time.time() - t1:.1f} s")
    with tempfile.TemporaryDirectory() as pasta:
        volta = str(Path(pasta) / "volta.ifc")
        ex.exportar_edificio(r.edificio, volta)
        de_volta = ei.ler(volta)
    antes, depois = volumes(lido), volumes(de_volta)
    print(f"{'tipo':<14}{'arquivo m³':>12}{'modelo m³':>12}{'dif.':>8}")
    for k in sorted({*antes, *depois}):
        a, b = antes[k], depois[k]
        print(f"{k:<14}{a:>12.2f}{b:>12.2f}{(b / a - 1) * 100 if a else float('nan'):>7.1f}%")
    a, b = sum(antes.values()), sum(depois.values())
    print(f"{'total':<14}{a:>12.2f}{b:>12.2f}{(b / a - 1) * 100:>7.1f}%")
    for (classe, motivo), n in r.relatorio.fora.most_common():
        print(f"fora: {n} {classe}: {motivo}")


if __name__ == "__main__":
    main(sys.argv[1])
