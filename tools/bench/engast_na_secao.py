"""D-2931: soma do «ENGAST» (P·e do hiperestático de protensão) de uma grelha do TQS (.GRE) nas barras cortadas por uma seção.

Uso: python tools/bench/engast_na_secao.py <FORnnnnMSE.GRE> x|y <de> <até> <posição> [<posição>...]
`x`: barras paralelas a X cortadas em x = posição, com y entre <de> e <até>; `y`: o contrário. Para cada seção: a soma, a soma de
b·h³/12 e, por barra, M/(b·h³/12) (constante quando o TQS reparte pela inércia). Só lê; o arquivo do TQS nunca vai ao repositório.
"""
from __future__ import annotations

import sys

TF = 9.80665


def ler(caminho):
    linhas = open(caminho, encoding="latin-1").read().split("\n")

    def bloco(nome, de=0):
        i = next(k for k in range(de, len(linhas)) if linhas[k].startswith(nome))
        return i + 1, int(linhas[i].split()[1])
    i, n = bloco("NOS")
    nos = {int(a[0]): (float(a[1]), float(a[2])) for a in (ln.split() for ln in linhas[i:i + n])}
    i, n = bloco("SECOES")
    secoes = {int(a[0]): (float(a[5]), float(a[6])) for a in (ln.split() for ln in linhas[i:i + n])}
    i, n = bloco("BARRAS")
    barras, k = {}, i
    while len(barras) < n:                               # campos fixos de 5; a linha de continuação não começa com número
        ln = linhas[k]
        k += 1
        try:
            barras[int(ln[0:5])] = (int(ln[5:10]), int(ln[10:15]), int(ln[15:].split()[1]))
        except (ValueError, IndexError):
            continue
    i, n = bloco("ENGAST")
    pe = {}
    for q in range(n):
        a, c = linhas[i + 2 * q].split(), linhas[i + 2 * q + 1].split()
        pe[int(a[0])] = (-TF * float(a[5]), TF * float(c[4]))
    return nos, secoes, barras, pe


def main(argv) -> int:
    nos, secoes, barras, pe = ler(argv[0])
    e = "xy".index(argv[1])
    de, ate, *secs = map(float, argv[2:])
    for s in secs:
        itens = []
        for i, (mi, mj) in pe.items():
            a, c, sec = barras[i]
            p, q = nos[a], nos[c]
            if abs(p[1 - e] - q[1 - e]) > 0.01 or not min(p[e], q[e]) <= s < max(p[e], q[e]) or not de <= p[1 - e] <= ate:
                continue
            u = (s - p[e]) / (q[e] - p[e])
            b, h = secoes[sec]
            itens.append((p[1 - e], mi * (1 - u) + mj * u, b * h ** 3 / 12.0))
        print(f"{argv[1]} = {s:.2f}: soma {sum(m for _y, m, _i in itens):.1f} kN·m, Σ b·h³/12 = {sum(i for *_x, i in itens):.5f} m⁴")
        print("   ", " ".join(f"{y:.2f}:{m / i:.0f}" for y, m, i in sorted(itens) if i))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
