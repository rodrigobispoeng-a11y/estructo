"""MET.37g: a resistência da alma do banzo com a chapa de nó soldada no meio dela (D-4604), por análise limite: o maior carregamento que a placa equilibra sem passar de mp em nenhuma
direção, por programação linear em diferenças finitas. Não usa nenhuma fórmula de `no_da_trelica`.

python tools/bench/conferir_alma_met37g.py <divisões do vão> <L/vão> ...

Com poucas divisões a força sai acima da exata, (4·L/vão + 4 + 2·π)·mp, e o momento também, na mesma proporção."""
import math
import sys

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog

ALEM = 1.25                              # vãos de alma além de cada ponta da linha


def limite(l: float, momento: bool, n: int = 8) -> float:
    """A força (em mp) ou o momento (em mp · vão) de uma linha rígida de `l` vãos no meio da placa comprida, apoiada nos dois lados. mx e my nos nós, mxy no centro das malhas."""
    h = 1 / n
    nx = round((l + 2 * ALEM) * n)
    x = np.arange(nx + 1) * h - (l / 2 + ALEM)
    nos, malhas = (nx + 1) * (n + 1), nx * n
    linha = [i for i in range(nx + 1) if abs(x[i]) <= l / 2 + 1e-9]
    no, malha = (lambda i, j: i * (n + 1) + j), (lambda i, j: i * n + j)
    total = 2 * nos + malhas + len(linha) + 1
    iguais, limites = [], []             # cada linha: {coluna: coeficiente}
    for i in range(nx + 1):
        for j in range(1, n):            # o equilíbrio de cada nó
            q = {no(i + d, j): w / h ** 2 for d, w in ((-1, 1), (0, -2), (1, 1)) if 0 <= i + d <= nx}
            q |= {nos + no(i, j + d): w / h ** 2 for d, w in ((-1, 1), (0, -2), (1, 1))}
            q |= {2 * nos + malha(i + a, j + b): 2 * s / h ** 2 for a, b, s in ((0, 0, 1), (-1, -1, 1), (0, -1, -1), (-1, 0, -1)) if 0 <= i + a < nx}
            if 2 * j == n and i in linha:
                q[2 * nos + malhas + linha.index(i)] = 1 / h ** 2
            iguais.append(q)
        iguais += [{nos + no(i, j): 1.0} for j in (0, n)]
    for braco, este in ((False, not momento), (True, momento)):
        iguais.append({2 * nos + malhas + k: x[i] if braco else 1.0 for k, i in enumerate(linha)} | ({total - 1: -1.0} if este else {}))
    for t in np.arange(8) * math.pi / 8:
        c, s = math.cos(t), math.sin(t)
        for i in range(nx + 1):
            for j in range(n + 1):
                perto = [malha(i + a, j + b) for a in (-1, 0) for b in (-1, 0) if 0 <= i + a < nx and 0 <= j + b < n]
                q = {no(i, j): c * c, nos + no(i, j): s * s} | {2 * nos + m: 2 * c * s / len(perto) for m in perto}
                limites += [q, {k: -w for k, w in q.items()}]

    def matriz(linhas):
        return sp.csr_matrix(([w for q in linhas for w in q.values()], ([k for k, q in enumerate(linhas) for _ in q], [c for q in linhas for c in q])), shape=(len(linhas), total))
    alvo = np.zeros(total)
    alvo[-1] = -1.0
    r = linprog(alvo, A_ub=matriz(limites), b_ub=np.ones(len(limites)), A_eq=matriz(iguais), b_eq=np.zeros(len(iguais)), bounds=(None, None), method="highs-ipm")
    if not r.success:
        raise RuntimeError(r.message)
    return -float(r.fun)


if __name__ == "__main__":
    for l in map(float, sys.argv[2:]):
        n_, m_ = (limite(l, q, int(sys.argv[1])) for q in (False, True))
        exata = 4 * l + 4 + 2 * math.pi
        print(f"L/vão {l:g}: força {n_:.2f} (exata {exata:.2f}); momento {m_:.2f}, {m_ * exata / n_:.2f} na mesma proporção, contra {l / 2 * exata:.2f} da relação 0,5·L·N")
