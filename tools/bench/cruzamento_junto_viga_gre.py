"""D-3126: nos .GRE do TQS, a linha da laje que chega a uma viga tem nó no cruzamento com a linha paralela à viga a d cm do eixo dela?

Conta, por distância d, os cruzamentos com nó e os que passam sem nó, separando a linha que TERMINA na viga da que segue do outro lado. É a
«Dist min(m) para intersec prox a ponta de barra» do CRITGRE.DAT (0,05). Só imprime contagens; os .GRE ficam fora do repositório.

Uso: python tools/bench/cruzamento_junto_viga_gre.py PASTA_DO_EDIFICIO [PASTA…] [--ate 9]
"""
from __future__ import annotations

import argparse
import collections
import glob
import os

VIGA, LAJE = ("1", "5"), ("2", "4")        # 8º campo da seção: viga (T ou retangular); laje (retangular ou nervura)


def ler(caminho: str):
    """(nós {n: (x, y, z)}, barras [(ni, nj, material, seção)], tipo da seção) do .GRE, em colunas fixas (V22 e V26)."""
    with open(caminho, encoding="latin-1") as fh:
        linhas = fh.read().splitlines()

    def bloco(chave):
        i = next(k for k, s in enumerate(linhas) if s.startswith(chave))
        return linhas[i + 1:i + 1 + int(linhas[i].split()[1])]
    nos = {int(s[:5]): tuple(([float(v) for v in s[5:].split()[:3]] + [0.0])[:3]) for s in bloco("NOS")}
    barras = [tuple(int(s[a:a + 5]) for a in (5, 10, 15, 20)) for s in bloco("BARRAS")]
    tipos = {int(s[:5]): (s[5:].split() + ["?"] * 9)[7] for s in bloco("SECOES")}
    return nos, barras, tipos


def contar(caminho: str, ate: float, conta) -> None:
    nos, barras, tipos = ler(caminho)
    vigas = [b for b in barras if b[2] == 1 and tipos.get(b[3]) in VIGA]
    lajes = [b for b in barras if b[2] == 1 and tipos.get(b[3]) in LAJE]
    nas_vigas = {n for b in vigas for n in b[:2]}
    vizinhos = collections.defaultdict(list)
    for a, b, *_ in lajes:
        vizinhos[a].append(b)
        vizinhos[b].append(a)
    for k in (0, 1):                                       # k: a coordenada constante na linha paralela à viga
        paralelas = collections.defaultdict(list)
        for b in lajes:
            p, q = nos[b[0]], nos[b[1]]
            if abs(p[k] - q[k]) < 1e-3:
                u, v = sorted((p[1 - k], q[1 - k]))
                for m in range(int(u * 2) - 1, int(v * 2) + 2):
                    paralelas[m].append((u, v, p[k], b))
        for b in lajes:
            if abs(nos[b[0]][1 - k] - nos[b[1]][1 - k]) >= 1e-3:
                continue
            for a, e in (b[:2], b[1::-1]):
                if a not in nas_vigas:
                    continue
                x, y = nos[a][1 - k], nos[a][k]
                lado, comp = (1 if nos[e][k] > y else -1), abs(nos[e][k] - y)
                segue = any(abs(nos[j][1 - k] - x) < 2e-3 and (nos[j][k] - y) * lado < -1e-3 for j in vizinhos[a])
                for u, v, yp, p in paralelas[int(x * 2)]:
                    d = (yp - y) * lado
                    if 5e-4 < d <= ate and u - 1e-3 <= x <= v + 1e-3 and a not in p[:2] and abs(nos[p[0]][2] - nos[a][2]) < 0.02:
                        if d < comp - 5e-4:
                            conta[segue, round(100 * d, 1)][1] += 1
                        elif abs(d - comp) <= 5e-4 and e in p[:2]:
                            conta[segue, round(100 * d, 1)][0] += 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--ate", type=float, default=9.0, help="distância máxima ao eixo da viga (cm)")
    a = ap.parse_args()
    conta = collections.defaultdict(lambda: [0, 0])
    for pasta in a.pastas:
        for f in sorted(glob.glob(os.path.join(pasta, "*", "FOR*M.GRE"))):
            contar(f, a.ate / 100, conta)
    for segue, titulo in ((False, "a linha TERMINA na viga"), (True, "a linha SEGUE do outro lado")):
        print(f"{titulo}\n  d (cm)  com nó  sem nó")
        for (s, d), (com, sem) in sorted(conta.items()):
            if s == segue:
                print(f"  {d:6.1f}  {com:6d}  {sem:6d}")


if __name__ == "__main__":
    main()
