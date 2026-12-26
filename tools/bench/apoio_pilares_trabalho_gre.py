"""Pilares que só compatibilizam, tirantes e de tração no TQS: apoio e força na grelha, e o papel deles no LDF (D-3852, D-3853).

Para cada planta: o pilar, a situação dele no LDF, se tem restrição no FOR*M.GRE, as vigas que o citam («P» = a viga se apoia
nele; «RP» = a viga o recebe) e a força que ele deixa no nó.

Uso: python tools/bench/apoio_pilares_trabalho_gre.py <pasta do edifício>
Só lê os arquivos do TQS; a saída fica fora do repositório.
"""
from __future__ import annotations

import glob
import math
import os
import re
import sys
from pathlib import Path


def ler(arquivo):
    """(linhas, função que devolve as linhas de um bloco, {nó: (x, y)}) de um .GRE."""
    linhas = Path(arquivo).read_text(encoding="latin-1").splitlines()

    def bloco(nome):
        i = next(j for j, linha in enumerate(linhas) if linha.startswith(nome))
        return linhas[i + 1:i + 1 + int(linhas[i].split()[1])]
    nos = {}
    for linha in bloco("NOS"):
        p = linha.split()
        nos[int(p[0])] = (float(p[1]), float(p[2]))
    return linhas, bloco, nos


def pilares_do_ldf(texto):
    """([(pilar, nó, situação)], {nó: (x, y)} em metros)."""
    nos = {m[1]: (float(m[2]) / 100, float(m[3]) / 100)
           for m in re.finditer(r"^\s+(\d+)\s+(-?\d+\.\d+),\s+(-?\d+\.\d+)", texto, re.MULTILINE)}
    pilares = re.findall(r"^\s+(P\w+)\s+(?:'[^']*'\s+)?(\d+)\s+((?:NAS|MOR|CON)\b.*)$", texto, re.MULTILINE)
    return [p for p in pilares if re.search("COMPAT|TIRANTE|TRACAO|ESCORA", p[2])], nos


def forcas(linhas):
    saida, secao, caso = [], "", ""
    for linha in linhas:
        if linha[:1].isalpha():
            secao = linha.split()[0]
            caso = linha.split()[1] if secao == "CASO" else caso
        elif secao == "FORCAS":
            q = linha.split()
            saida.append((caso, int(q[0]), float(q[3])))
    return saida


def main(raiz):
    for ldf in sorted(glob.glob(os.path.join(raiz, "*", "*.LDF"))):
        texto = Path(ldf).read_text(encoding="latin-1")
        pilares, nos = pilares_do_ldf(texto)
        gre = glob.glob(os.path.join(os.path.dirname(ldf), "FOR*M.GRE"))
        if not gre or not pilares:
            continue
        linhas, bloco, nos_gre = ler(gre[0])
        apoios = [int(s[:5]) for s in bloco("RESTRICOES")]
        eixos = re.findall(r"^\s+V\w+\s+(?:'[^']*'\s+)?EIXO.*$", re.sub(r"-\n\s+", " ", texto), re.MULTILINE)
        for nome, no, situacao in pilares:
            def dist(n, c=nos[no], nos_gre=nos_gre):
                return math.dist(nos_gre[n], c)
            papeis = [(e.split()[0], m[1]) for e in eixos if (m := re.search(rf"\b{no}(R?{nome})\b", e))]
            print(os.path.basename(os.path.dirname(ldf)), nome, situacao.strip(),
                  "apoio" if min(map(dist, apoios)) < 0.05 else "SEM apoio", papeis,
                  "força", [(c, f) for c, n, f in forcas(linhas) if dist(n) < 0.05][:4])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
