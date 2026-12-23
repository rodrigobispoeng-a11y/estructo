"""«ENGAST» (P·e das RPUs) da grelha do TQS barra a barra, numa linha da malha (VI.11b2c4, D-2592, 23/12/2026).

Lê o FOR*M.GRE e o FOR*M.RSX da planta (só leitura) e imprime, para o caso «Hiperestático de protensão», o momento My das duas
pontas de cada barra da linha pedida e as barras RIGID que passam a menos de 1,5 m dela. Serve para ver como o TQS reparte o
P·e entre as linhas da faixa e onde um RIGID de pilar entra na divisão.

    python tools/bench/engast_grelha_tqs.py <pasta da planta> x 0.70        # linha paralela a x, em y = 0,70
    python tools/bench/engast_grelha_tqs.py <pasta da planta> y 7.70        # linha paralela a y, em x = 7,70

Unidades do TQS (tf, m). Dados das obras ficam fora do repositório."""
from __future__ import annotations

import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def engastes(gre: str) -> dict[int, tuple[float, float]]:
    """{barra: (My na ponta i, My na ponta j)} do 1º bloco ENGAST do arquivo (o caso do hiperestático)."""
    with open(gre, encoding="latin1") as f:
        linhas = f.read().splitlines()
    k = next(i for i, t in enumerate(linhas) if t.startswith("ENGAST")) + 1
    saida = {}
    while k + 1 < len(linhas) and linhas[k].split() and linhas[k].split()[0].isdigit():
        a, b = linhas[k].split(), linhas[k + 1].split()
        saida[int(a[0])] = (float(a[5]), float(b[4]))
        k += 2
    return saida


def main() -> None:
    pasta, eixo, cota = sys.argv[1], sys.argv[2].lower(), float(sys.argv[3])
    from estructo.tqs import rsx_grelha as rg
    gre = sorted(glob.glob(os.path.join(pasta, "FOR*M.GRE")))[0]
    topo = rg.ler_grelha_tqs(gre[:-3] + "RSX", gre).topologia
    momentos = engastes(gre)
    ao_longo, outro = (0, 1) if eixo == "x" else (1, 0)
    linha, rigidas = [], []
    for b in topo.barras.values():
        p, q = topo.nos[b.no_i][:2], topo.nos[b.no_f][:2]
        if b.id in momentos and all(abs(n[outro] - cota) < 0.02 for n in (p, q)):
            linha.append((min(p[ao_longo], q[ao_longo]), max(p[ao_longo], q[ao_longo]), momentos[b.id], b.secao))
        elif b.secao in (1, 2) and min(abs(n[outro] - cota) for n in (p, q)) < 1.5:       # 1 e 2: as seções RIGID
            rigidas.append((tuple(round(v, 3) for v in p), tuple(round(v, 3) for v in q)))
    for a, c, (mi, mj), secao in sorted(linha):
        print(f"{a:8.2f} {c:8.2f}  My i {mi:8.3f}  j {mj:8.3f}  seção {secao}")
    print("RIGID perto da linha:")
    for r in sorted(rigidas):
        print("  ", *r)


if __name__ == "__main__":
    main()
