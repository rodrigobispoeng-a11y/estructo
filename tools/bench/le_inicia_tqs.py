"""ℓe dos pilares do TQS (D-2449): confere FLAMB × PD do INICIA.LST com a distância entre os eixos das vigas que travam o lance.

Uso: python tools/bench/le_inicia_tqs.py <edifício>/PILAR/INICIA.LST [...]
Só leitura. As listagens são do TQS e nunca entram no repositório.
"""
from __future__ import annotations

import re
import sys

NUMERO = re.compile(r"^-?[\d.]+$")


def lances(caminho: str) -> dict[str, dict]:
    """{pilar: {"lances": [...], "base": [HVx, HVy do piso 0]}} (HV, DFS em cm; PD em m)."""
    pilares, atual, pendente = {}, None, None
    with open(caminho, encoding="latin1") as arquivo:
        for linha in arquivo:
            if m := re.search(r"PILAR :(\S+)", linha):
                atual = pilares.setdefault(m[1], {"lances": [], "base": [0.0, 0.0]})
            elif atual is None:
                continue
            elif m := re.match(r"\s+L\s*(\d+)\s", linha):
                t = linha[linha.index("L") + 1:].split()
                i = next((k for k, x in enumerate(t) if not NUMERO.match(x)), None)
                if i is not None:                        # depois do título: JX DFSP PD HVx DFSx V MX MY FLAMBx COEF
                    t = t[i + 1:]
                    pendente = {"n": int(m[1]), "pd": float(t[2]), "h": [float(t[3])], "d": [float(t[4])],
                                "f": [float(t[8])]}
            elif pendente and re.match(r"\s+[\d.]+\s+[\d.]+\s+-?[\d.]+\s+[\d.]+\s*$", linha):
                for chave, valor in zip("hdf", linha.split()[1:]):
                    pendente[chave].append(float(valor))
                atual["lances"].append(pendente)
                pendente = None
            elif m := re.search(r"Altura da VigaHV([xy]),PISO 0 :\s*([\d.]+)", linha):
                atual["base"]["xy".index(m[1])] = float(m[2])
    return pilares


def conferir(caminho: str) -> None:
    total = iguais = menores = 0
    fora = []
    for nome, dados in lances(caminho).items():
        ls = sorted(dados["lances"], key=lambda q: q["n"])
        for k, q in enumerate(ls):
            for e in (0, 1):
                h_baixo, d_baixo = (ls[k - 1]["h"][e], ls[k - 1]["d"][e]) if k else (dados["base"][e], 0.0)
                if not q["h"][e] or (k and not h_baixo):
                    continue                             # sem viga na direção: a laje ou outro nível trava
                ell = q["pd"] - (q["h"][e] / 2 + q["d"][e]) / 100 + (h_baixo / 2 + d_baixo) / 100
                total += 1
                if abs(q["f"][e] - ell / q["pd"]) < 0.0011:
                    iguais += 1
                    menores += k == 0 and ell < q["pd"] - 1e-6
                else:
                    fora.append((nome, q["n"], "xy"[e], q["f"][e], round(ell / q["pd"], 3)))
    print(f"{caminho}: {iguais} de {total} lances × direção iguais; 1º lance menor que o piso a piso: {menores}")
    for linha in fora:
        print("  fora", *linha)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        conferir(arg)
