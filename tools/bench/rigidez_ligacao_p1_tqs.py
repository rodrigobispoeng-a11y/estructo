"""Inércia no plano da ligação P1 perpendicular (0,10 m, material RIGID) do pórtico do TQS, tirada dos giros dos nós
(VI.11b2c6, D-2594, 23/12/2026).

Em cada barra RIGID entre o nó da viga e o canto da ligação, com o momento em torno do eixo vertical M e o cortante lateral
nas pontas do .RSX: Δθz = L·(Mi + Mj)/2/(E·I). Imprime a mediana e a faixa de I (m⁴), com E do material RIGID do .POR.

    python tools/bench/rigidez_ligacao_p1_tqs.py <pasta do edifício TQS> [caso 1-based, padrão 12]

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import os
import re
import statistics
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(argv: list[str]) -> None:
    from estructo.tqs import portico_rsx as pr
    caso = int(argv[1]) if len(argv) > 1 else 12
    por_p, rsx_p, _bar = pr.arquivos(argv[0])
    texto = por_p.read_bytes().decode("cp850", "replace")
    e_rigid = float(re.search(r"RIGID\s+\S+\s+(\S+)", texto).group(1))
    por = pr.ler_por(texto.encode("cp850", "replace"))
    # barra: nó i, nó j, material, seção («    1   13    1    3    4»); material 2 = RIGID
    rigidas = {int(m.group(1)) for m in re.finditer(r"^ +(\d+) +\d+ +\d+ +2 +\d+ +\d+ +\d{6} ", texto, re.M)}
    d = rsx_p.read_bytes()
    h = struct.unpack_from("<15i", d, 0)
    nn, nb, na = h[1], h[2], h[4]
    o = 60 + (caso - 1) * (nn * 48 + nb * 96 + na * 48)
    esf = pr.ler_rsx(rsx_p, len(por.barras))[caso - 1]
    achados = []
    for b in sorted(rigidas & set(por.barras)):
        ni, nj = por.barras[b]
        gi, gj = (struct.unpack_from("<6d", d, o + (n - 1) * 48)[5] for n in (ni, nj))
        mi, mj = esf[b - 1][5], esf[b - 1][11]
        medio = (mj - mi) / 2.0                         # sinal da ponta j: o momento interno ao longo da barra
        if abs(medio) < 1.0 or abs(gj - gi) < 1e-12:
            continue
        achados.append((abs(medio) * 0.10 / (e_rigid * abs(gj - gi)), b, medio, (gj - gi) * 1e6))
    print(f"E RIGID {e_rigid:.4g} tf/m²; {len(achados)} barras com |M| ≥ 1 tf·m")
    if achados:
        i = sorted(a[0] for a in achados)
        print(f"I no plano (m⁴): mediana {statistics.median(i):.5f}, quartis {i[len(i) // 4]:.5f} e {i[3 * len(i) // 4]:.5f}; "
              f"1/12 = {1 / 12:.5f}")
        for a in achados[:12]:
            print("  barra {1}: M {2:.3f} tf·m, Δθz {3:.4f} µrad, I {0:.5f}".format(*a))


if __name__ == "__main__":
    main(sys.argv[1:])
