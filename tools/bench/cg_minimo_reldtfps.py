"""d′ que o CAD/Vigas do TQS usa no momento POSITIVO, tirado do RELDTFPS.LST (D-2495, VI.11c3h).

Cada vão traz M («M,max - meio do vão - após Mk,min», tf·cm), As e x (linha neutra) por passada e o ycg das barras
escolhidas. Do equilíbrio (NBR 6118, 17.2.2): d′ = h − (1,4·M/(fyd·As) + 0,4·x), com o intervalo da As de 2 casas.
Compara com máx(CG da passada anterior; piso). Vãos em que a mínima governa a As não servem (o d′ sai irreal): contados
à parte pela As mínima «As calculada com M,min».

Uso: python tools/bench/cg_minimo_reldtfps.py <pastas das obras TQS> [--piso 4.6] [--lista]
Dados das obras só fora do repositório.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

FYD = 5000.0 / 1.15 / 1000.0          # tf/cm²


def passadas(arquivo: Path):
    """(viga, vão, M, As, x, h, CG anterior ou None) de cada passada do positivo sem armadura dupla."""
    linhas = arquivo.read_text(encoding="latin-1").splitlines()
    viga = vao = m = h = ant = None
    for i, l in enumerate(linhas):
        if a := re.search(r"VIGA =\s+\d+ - (\S+)", l):
            viga = a[1]
        if a := re.search(r"DIREITA DO V.O =\s+(\d+)", l):
            vao = a[1]
        if a := re.search(r"b=\s*[\d.]+ cm\s+h=\s*([\d.]+)", l):
            h = float(a[1])
        if a := re.search(r"M,max - meio do v.o - ap.s Mk,min=\s*([\d.]+)", l):
            m, ant = float(a[1]), None
        a = re.search(r"Dimensionamento - As=\s*([\d.]+).*Asl=\s*([\d.]+).*x=\s*([\d.]+)", l)
        if a and m:
            as_, asl, x = map(float, a.groups())
            if as_ > 0.0 and asl == 0.0:
                yield viga, vao, m, as_, x, h, ant
            ant = next((float(b[1]) for z in linhas[i:i + 8] if (b := re.search(r"ycg=\s*([\d.]+)", z))), None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--piso", type=float, default=4.6)
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args(argv)
    conta: Counter = Counter()
    for pasta in a.pastas:
        for arq in sorted(Path(pasta).rglob("RELDTFPS.LST")):
            for viga, vao, m, as_, x, h, ant in passadas(arq):
                d1, d2 = (h - (1.4 * m / (FYD * (as_ + e)) + 0.4 * x) for e in (-0.005, 0.005))
                esperado = max(ant or 0.0, a.piso)
                if d1 - 0.07 <= esperado <= d2 + 0.07:
                    tipo = "d′ = máx(CG; piso)"
                elif d2 < esperado:
                    tipo = "d′ menor que o esperado"
                else:
                    tipo = "As acima da de M (mínima ou outra)"
                conta[tipo] += 1
                if a.lista:
                    print(f"{arq.parts[-3]};{viga};{vao};{m};{as_};{x};{d1:.2f};{d2:.2f};{ant or ''};{tipo}")
    for k, v in conta.most_common():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
