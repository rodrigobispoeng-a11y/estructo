"""Barras com engaste parcial («ARE/ARD ENG f») no .POR ou no .GRE do TQS: em que ponta e em quantos pedaços da viga.

Conferência da PRE.6a (24/12/2026): na grelha e no superelemento (FOR<n>M.GRE, FOR<n>MSE.GRE) a viga já vem dividida
pelos nós da laje, e o fator aparece só na barra do apoio; os outros pedaços são contínuos. Nas barras longas do
arquivo, os campos depois de «000000» são duas inércias da ligação, o fator f da ponta, …, e o vão deformável.

Uso (na pasta do repositório; a pasta do TQS só é lida): python tools/bench/engaste_ponta_tqs.py <arquivo .POR/.GRE> [...]
"""
from __future__ import annotations

import math
import sys


def ler(caminho: str):
    """({nó: (x, y, z)}, [(id, nó i, nó f, seção, fator)])"""
    with open(caminho, encoding="latin-1") as fh:
        linhas = fh.read().replace("\r", "").split("\n")

    def bloco(chave):
        k = next(k for k, s in enumerate(linhas) if s.startswith(chave))
        return k + 1, int(linhas[k].split()[1])
    k, n = bloco("NOS")
    nos = {int(a[0]): tuple(map(float, a[1:4])) for a in (s.split() for s in linhas[k:k + n])}
    k, n = bloco("BARRAS")
    barras = []
    while len(barras) < n:
        linha = linhas[k]
        a = linha.split()
        k += 1
        if len(a) < 5 or not a[0].isdigit():               # linha de continuação («1») depois de algumas barras
            continue
        # o 1º «000000» é o das liberações; o 2º abre os campos da ligação
        pos = [i for i, x in enumerate(a) if x == "000000"]
        f = max(float(a[pos[1] + 3]), float(a[pos[1] + 4])) if len(pos) > 1 and len(a) > pos[1] + 4 else 0.0
        # barra, nós, material e seção em colunas de 5 (na malha grande os números se encostam)
        num = [int(linha[c:c + 5]) for c in range(0, 25, 5)]
        barras.append((num[0], num[1], num[2], num[4], f if f > 1e-3 else 0.0))
    return nos, barras


def pedacos_da_viga(nos, barras, b) -> int:
    """Barras da mesma seção em linha reta e seguidas à barra `b` (os pedaços da viga entre nós da laje)."""
    de: dict[int, list] = {}
    for c in barras:
        for no in c[1:3]:
            de.setdefault(no, []).append(c)
    p, q = nos[b[1]], nos[b[2]]
    comp = math.dist(p, q)
    u = [(q[i] - p[i]) / comp for i in range(3)]
    vistos, fila = {b[0]}, [b]
    while fila:
        c = fila.pop()
        for no in c[1:3]:
            for d in de[no]:
                if d[0] in vistos or d[3] != b[3]:
                    continue
                v = [nos[d[2]][i] - nos[d[1]][i] for i in range(3)]
                m = math.hypot(*v)
                if m > 1e-6 and abs(abs(sum(x * y for x, y in zip(u, v))) / m - 1.0) < 1e-4:
                    vistos.add(d[0])
                    fila.append(d)
    return len(vistos)


def main(argv: list[str]) -> int:
    for caminho in argv[1:]:
        nos, barras = ler(caminho)
        com = [b for b in barras if 0.0 < b[4] < 1.0]
        print(f"{caminho}: {len(barras)} barras, {len(com)} com engaste parcial")
        for b in com:
            p, q = nos[b[1]], nos[b[2]]
            print(f"  barra {b[0]} f={b[4]:g} ({p[0]:.3f}; {p[1]:.3f}) → ({q[0]:.3f}; {q[1]:.3f}), "
                  f"1 de {pedacos_da_viga(nos, barras, b)} pedaços em linha da mesma seção")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
