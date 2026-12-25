"""Metros de linha de laje da grelha do TQS (FOR<n>M.GRE) que o Estructo não tem, e o contrário (VI.11f6, D-2937).

Compara as linhas de laje paralelas a x e a y pela coordenada (1 cm) e pelo trecho: acha a linha que falta, sobra, corre dentro
da viga ou para antes, sem resolver nada. Só lê a pasta do TQS; os dados das obras ficam fora do repositório.

Uso (na pasta do repositório; o projeto é um Projeto do Estructo gravado com pickle depois da importação):
    python tools/bench/linhas_grelha_tqs.py <projeto.pkl> <FOR0008M.GRE> <parte do nome do pavimento> [chave=valor …]
"""
from __future__ import annotations

import pickle
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]
MINIMO = 0.06             # m: diferença menor não conta
ALTURA_LAJE = 0.31        # m: barra do TQS mais alta é viga


def juntar(trechos):
    saida = []
    for a, b in sorted(trechos):
        if saida and a <= saida[-1][1] + 0.003:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return saida


def linhas(barras):
    """{(0 = x constante ou 1 = y constante, coordenada): trechos}."""
    d = defaultdict(list)
    for a, b in barras:
        for k in (0, 1):
            if abs(a[k] - b[k]) < 1e-3 < abs(a[1 - k] - b[1 - k]):
                d[k, round((a[k] + b[k]) / 2, 2)].append((min(a[1 - k], b[1 - k]), max(a[1 - k], b[1 - k])))
    return {q: juntar(v) for q, v in d.items()}


def faltam(de, em):
    """[(comprimento, "x" ou "y", coordenada, início, fim)] dos trechos de `de` que `em` não tem."""
    saida = []
    for (k, c), trechos in de.items():
        outros = juntar([tuple(t) for d in (-0.01, 0.0, 0.01) for t in em.get((k, round(c + d, 2)), [])])
        for a, b in trechos:
            cortes = [a, *(v for p, q in outros if q > a and p < b for v in (p, q)), b]
            saida += [(round(v - u, 2), "xy"[k], c, round(u, 2), round(v, 2)) for u, v in zip(cortes[::2], cortes[1::2])
                      if v - u > MINIMO]
    return sorted(saida, reverse=True)


def main(argv) -> int:
    from portico_se_tqs import Modelo

    from estructo.analitico import grelha as gr
    from estructo.modelo import Criterio
    projeto = pickle.loads(Path(argv[0]).read_bytes())
    ed = projeto.edificios[0]
    pav = next(p for p in ed.pavimentos if argv[2] in p.nome)
    for a in argv[3:]:
        chave, valor = a.split("=")
        projeto.criterios = [*(c for c in projeto.criterios if c.chave != chave), Criterio(chave, float(valor), "edifício", ed.id)]
    g = gr.gerar(projeto, ed, pav.id, 1, 0)
    xy = {n.id: (n.x, n.y) for n in g.nos}
    m = Modelo(Path(argv[1]))
    tqs = linhas([(m.pi[q], m.pj[q]) for q in range(len(m.L)) if m.rig[q] == 1 and m.h[q] < ALTURA_LAJE and abs(m.pi[q][2]) < 0.02])
    nosso = linhas([(xy[b.no_i], xy[b.no_j]) for b in g.barras if b.tipo == "grelha_laje"])
    for nome, falta in (("só no TQS", faltam(tqs, nosso)), ("só no Estructo", faltam(nosso, tqs))):
        print(f"{nome}: {sum(t[0] for t in falta):.1f} m")
        for t in falta[:20]:
            print("  %5.2f m em %s = %.2f, de %.2f a %.2f" % t)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
