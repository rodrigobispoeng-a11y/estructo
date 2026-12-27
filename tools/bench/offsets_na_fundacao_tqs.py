"""Offsets rígidos das barras do pórtico do TQS na planta da fundação, medidos do contorno do bloco (VI.11h5, D-3121).

Para cada barra horizontal na cota dada, com offset numa ponta que cai num bloco da planta do Estructo: a distância do ponto em
que a barra começa a deformar até o contorno do bloco (positiva = dentro), ao longo da barra.

Uso (na pasta do repositório): python tools/bench/offsets_na_fundacao_tqs.py <pasta do edifício TQS> <projeto.pkl> <cota>
O projeto.pkl é o `Projeto` importado (`pickle`), só leitura e feito nesta máquina.
"""
from __future__ import annotations

import math
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _saida(p, d, poli) -> float | None:
    """Menor distância de p, no sentido −d (para trás, rumo ao nó) ou +d, até o contorno: o valor com sinal."""
    melhor = None
    for a, b in zip(poli, poli[1:] + poli[:1]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        det = d[0] * -ey + d[1] * ex
        if abs(det) < 1e-9:
            continue
        t = ((a[0] - p[0]) * -ey + (a[1] - p[1]) * ex) / det
        u = (d[0] * (a[1] - p[1]) - d[1] * (a[0] - p[0])) / det
        if -1e-6 <= u <= 1 + 1e-6 and (melhor is None or abs(t) < abs(melhor)):
            melhor = t
    return melhor


def main(argv: list[str]) -> None:
    from estructo.modelo import blocos as mb
    from estructo.tqs import portico_rsx as pr

    por_p = pr.arquivos(argv[0])[0]
    por = pr.ler_por(por_p.read_bytes())
    with open(argv[1], "rb") as f:
        ed = pickle.load(f).edificios[0]
    polis = [(b.nome, [tuple(q) for q in mb.contorno_na_planta(b)]) for pav in ed.pavimentos for b in (pav.blocos or [])]
    linhas = por_p.read_bytes().decode("latin-1").splitlines()
    i = next(n for n, t in enumerate(linhas) if t.startswith("BARRAS"))
    cota = float(argv[2])
    for t in linhas[i + 1:]:
        a = t.split()
        if not a or not a[0].isdigit():
            break
        if len(a) < 19:
            continue
        p, q = por.nos[int(a[1])], por.nos[int(a[2])]
        if abs(p[2] - cota) > 1e-3 or abs(q[2] - cota) > 1e-3:
            continue
        oi, oj = [float(x) for x in a[13:16]], [float(x) for x in a[16:19]]
        pi, pj = (p[0] + oi[0], p[1] + oi[1]), (q[0] + oj[0], q[1] + oj[1])
        comp = math.dist(pi, pj)
        d = ((pj[0] - pi[0]) / comp, (pj[1] - pi[1]) / comp)
        saida = []
        for lado, pt, no, sentido in (("i", pi, p, d), ("j", pj, q, (-d[0], -d[1]))):
            if math.dist(pt, no[:2]) < 1e-3:
                continue
            perto = [(s, nome) for nome, poli in polis if (s := _saida(pt, sentido, poli)) is not None and abs(s) < 1.0]
            s, nome = min(perto, key=lambda x: abs(x[0])) if perto else (None, "sem bloco")
            saida.append(f"{lado} {nome} dentro {s:+.3f}" if s is not None else f"{lado} {nome}")
        if saida:
            print(f"{a[0]:>5s} L {comp:6.3f} seção {a[4]:>3s} ({pi[0]:.3f};{pi[1]:.3f})→({pj[0]:.3f};{pj[1]:.3f})  " + " | ".join(saida))


if __name__ == "__main__":
    main(sys.argv[1:])
