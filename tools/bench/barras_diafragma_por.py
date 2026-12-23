"""Barras de diafragma dos pilares sem viga no FOR0001.POR do TQS e os candidatos empatados (D-2539, 23/12/2026).

Para cada piso: o pilar solto, os vizinhos a que o TQS o liga e os outros pilares do piso até a mesma distância. Serve
para conferir a regra de escolha do Estructo (`analitico/portico.py`, `_faixas_na_ordem_do_tqs`).

Uso: python tools/bench/barras_diafragma_por.py <FOR0001.POR> [<outro.POR> ...]
Só lê os arquivos do TQS; a saída fica fora do repositório.
"""
from __future__ import annotations

import math
import sys
from collections import OrderedDict

SECAO = (1.0e4, 10.0, 0.01)            # A, b, h da seção das barras de diafragma


def ler(caminho):
    linhas = open(caminho, encoding="cp850").read().splitlines()

    def bloco(nome):
        i = next(k for k, ln in enumerate(linhas) if ln.startswith(nome))
        return [ln.split() for ln in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]
    nos = {int(p[0]): tuple(float(v) for v in p[1:4]) for p in bloco("NOS")}
    diaf = {int(p[0]) for p in bloco("SECOES") if (float(p[1]), float(p[5]), float(p[6])) == SECAO}
    ligacoes: OrderedDict = OrderedDict()
    pilares = set()
    for p in bloco("BARRAS"):
        a, b, sec = int(p[1]), int(p[2]), int(p[4])
        if sec in diaf:
            ligacoes.setdefault(a, []).append(b)
        elif abs(nos[a][2] - nos[b][2]) > 0.3:
            pilares |= {a, b}
    return nos, ligacoes, pilares


def main() -> None:
    for caminho in sys.argv[1:]:
        nos, ligacoes, pilares = ler(caminho)
        print(f"== {caminho}: {len(ligacoes)} pilares soltos (por piso)")
        antes = None
        for no, vizinhos in ligacoes.items():
            x, y, z = nos[no]
            d = {q: round(math.dist(nos[q][:2], (x, y)), 3) for q in pilares if q != no and abs(nos[q][2] - z) < 1e-3}
            alcance = max(round(math.dist(nos[q][:2], (x, y)), 3) for q in vizinhos)
            texto = (f"({x:g}; {y:g}) -> " + " e ".join(f"({nos[q][0]:g}; {nos[q][1]:g})" for q in vizinhos)
                     + " | até a mesma distância: " + ", ".join(
                         f"({nos[q][0]:g}; {nos[q][1]:g}) {v:.3f}" for q, v in sorted(d.items(), key=lambda t: t[1])
                         if v <= alcance and q not in vizinhos))
            if texto != antes:
                print(f"  z {z:g}: {texto}")
            antes = texto


if __name__ == "__main__":
    main()
