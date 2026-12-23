"""Vento por piso no pórtico do TQS: resultante, braço e nº de cargas em cada cota (VI.11d2s10, D-2627, 23/12/2026).

Lê as FORCAS dos casos de vento do FOR0001.POR (nó, Fx, Fy, Fz, em tf). Braço = distância da resultante à origem,
perpendicular ao vento; o nº de cargas maior que o de pilares que chegam ao piso mostra a faixa de cima nos pilares dela.
Com `--snapshot`, o mesmo do Estructo, a partir do pickle do `momentos_pilares_rsx.py --guardar`. Só leitura.

    python tools/bench/vento_por_piso_tqs.py <pasta do edifício TQS> [--snapshot /tmp/portico.pkl]

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import argparse
import os
import pickle
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665


def casos_do_tqs(por: Path) -> dict[str, dict[float, list]]:
    linhas = por.read_text(encoding="cp850", errors="replace").splitlines()
    i = next(k for k, t in enumerate(linhas) if t.startswith("NOS"))
    nos = {int(p[0]): tuple(float(v) for v in p[1:4])
           for p in (t.split() for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])])}
    inicio = [k for k, t in enumerate(linhas) if t.split()[:1] == ["CASO"]] + [len(linhas)]
    saida = {}
    for a, b in zip(inicio, inicio[1:]):
        titulo = " ".join(linhas[a:a + 2])
        if "ento" not in titulo:
            continue
        pisos: dict[float, list] = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
        for k in range(a, b):
            p = linhas[k].split()
            if p[:1] != ["FORCAS"]:
                continue
            for t in linhas[k + 1:k + 1 + int(p[1])]:
                q = t.split()
                x, y, z = nos[int(q[0])]
                _soma(pisos[round(z, 2)], x, y, float(q[1]), float(q[2]))
        saida[titulo.strip()] = pisos
    return saida


def casos_do_estructo(arquivo: str) -> dict[str, dict[float, list]]:
    with open(arquivo, "rb") as fh:
        snap = pickle.load(fh)["snap_principal"]
    nos = {n.id: n for n in snap.nos}
    saida: dict = {}
    for c in snap.cargas_nodais:
        if c.caso.startswith("Vento"):
            n = nos[c.no]
            _soma(saida.setdefault(c.caso, defaultdict(lambda: [0.0, 0.0, 0.0, 0]))[round(n.z, 2)], n.x, n.y,
                  c.forca[0] / TF, c.forca[1] / TF)
    return saida


def _soma(piso: list, x: float, y: float, fx: float, fy: float) -> None:
    piso[0] += fx
    piso[1] += fy
    piso[2] += fy * x - fx * y
    piso[3] += 1


def imprimir(casos: dict) -> None:
    for nome, pisos in casos.items():
        print(nome)
        for z, (fx, fy, mz, n) in sorted(pisos.items()):
            f = fy if abs(fy) >= abs(fx) else -fx
            print(f"  z {z:7.2f} m  Fx {fx:8.3f}  Fy {fy:8.3f} tf  braço {mz / f if f else 0.0:7.3f} m  {n} cargas")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pasta_tqs")
    ap.add_argument("--snapshot", default="")
    a = ap.parse_args()
    imprimir(casos_do_tqs(Path(a.pasta_tqs) / "ESPACIAL" / "FOR0001.POR"))
    if a.snapshot:
        print("--- Estructo")
        imprimir(casos_do_estructo(a.snapshot))


if __name__ == "__main__":
    main()
