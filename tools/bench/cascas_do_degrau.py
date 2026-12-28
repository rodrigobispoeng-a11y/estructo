"""AS.5g: a ligação do degrau de chapa da escada metálica por elementos de casca, para conferir a rigidez de `contencao_degraus` (D-3722).

python tools/bench/cascas_do_degrau.py

Meio degrau: piso, as duas frentes e, no parafusado, a chapa lateral, soldada só ao piso. A alma da longarina é um plano rígido: nos parafusos a lateral
não se afasta dele e, na linha em que encosta, não entra nele. Na outra ponta entra o momento, com as tensões da flexão da viga. O trabalho das forças,
menos o da flexão da viga, dá o giro da ligação."""
from __future__ import annotations

import os
import sys

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

E_ACO, NU = 2.0e8, 0.3                                       # kN/m²


def rigidez(largura=280.0, frente=50.0, t=4.75, lateral=6.35, vao=200.0, passo=5.0, puxa_embaixo=True, borda=45.0) -> float:
    """kN·m/rad. Medidas em mm; `lateral` zero: o piso soldado direto na alma, com as frentes só encostadas, sem contar com elas."""
    from estructo.analitico.solver.casca import Casca, local
    nx, ny, nz = round(largura / passo), round(vao / passo), round((frente - t / 2) / passo)
    xs, ys, zs = np.linspace(0, largura, nx + 1), np.linspace(0, vao, ny + 1), np.linspace(0, -(frente - t / 2), nz + 1)
    nos, onde = [], {}

    def no(x, y, z, peca):
        chave = (round(x, 4), round(y, 4), round(z, 4), peca)
        if chave not in onde:
            onde[chave] = len(nos)
            nos.append((x / 1000, y / 1000, z / 1000))
        return onde[chave]
    quads = []
    # as frentes ficam na mesma linha da borda do piso (nós comuns) e, em y = 0, separadas da lateral
    for i in range(nx):
        for j in range(ny):
            quads.append(([no(a, b, 0.0, "") for a, b in ((xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1]))], t))
    for x in (0.0, largura):
        for j in range(ny):
            for k in range(nz):
                quads.append(([no(x, b, c, "" if c == 0.0 else "F") for b, c in ((ys[j], zs[k]), (ys[j + 1], zs[k]), (ys[j + 1], zs[k + 1]), (ys[j], zs[k + 1]))], t))
    if lateral:
        for i in range(nx):
            for k in range(nz):
                quads.append(([no(a, 0.0, c, "" if c == 0.0 else "L") for a, c in ((xs[i], zs[k]), (xs[i + 1], zs[k]), (xs[i + 1], zs[k + 1]), (xs[i], zs[k + 1]))], lateral))
    p = np.array(nos)
    n = 6 * len(p)
    linhas, colunas, valores = [], [], []
    for q, esp in quads:
        m = local(Casca(tuple(q), E_ACO, NU, esp / 1000, drilling=0.01), p)
        ke = m.t.T @ m.k @ m.t
        gl = np.array(m.gl)
        linhas.append(np.repeat(gl, 24))
        colunas.append(np.tile(gl, 24))
        valores.append(ke.ravel())
    K = sp.csr_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))), shape=(n, n))
    presos = []
    piso_na_lateral = [onde[(round(x, 4), 0.0, 0.0, "")] for x in xs]
    if lateral:
        altura = zs[np.abs(zs + (frente - t) / 2 + t / 2).argmin()]
        furos = [onde[(round(xs[np.abs(xs - x).argmin()], 4), 0.0, round(altura, 4), "L")] for x in (borda, largura - borda)]
        presos += [6 * k + 1 for k in furos]                 # o parafuso segura a lateral junto da alma
        encosta = piso_na_lateral if puxa_embaixo else [onde[(round(x, 4), 0.0, round(zs[-1], 4), "L")] for x in xs]
        presos += [6 * k + 1 for k in encosta]
        presos += [6 * k + 2 for k in furos] + [6 * furos[0]]
    else:
        presos += [6 * k + g for k in piso_na_lateral for g in range(6)]
    # tensões da flexão na outra ponta: σ = M·z/I da linha média das chapas
    alto, area = frente - t / 2, (largura + 2 * (frente - t / 2)) * t
    zc = -2 * alto * t * alto / 2 / area
    i = largura * t * zc ** 2 + 2 * (t * alto ** 3 / 12 + alto * t * (-alto / 2 - zc) ** 2)
    f, sinal = np.zeros(n), -1.0 if puxa_embaixo else 1.0

    def tracao(a, b, comp):                                  # a trecho reto entre dois nós, com tensão linear
        sa, sb = (sinal * (1000 * p[k][2] - zc) / i for k in (a, b))
        f[6 * a + 1] += t * comp * (2 * sa + sb) / 6
        f[6 * b + 1] += t * comp * (sa + 2 * sb) / 6
    fim = round(vao, 4)
    for a, b in zip(xs, xs[1:]):
        tracao(onde[(round(a, 4), fim, 0.0, "")], onde[(round(b, 4), fim, 0.0, "")], b - a)
    for x in (0.0, largura):
        for a, b in zip(zs, zs[1:]):
            tracao(onde[(round(x, 4), fim, round(a, 4), "" if a == 0.0 else "F")], onde[(round(x, 4), fim, round(b, 4), "F")], a - b)
    f *= 1000.0                                              # M = 1000 kN·mm = 1 kN·m, com σ em kN/mm²
    livres = np.setdiff1d(np.arange(n), presos)
    u = np.zeros(n)
    u[livres] = spsolve(K[livres][:, livres].tocsc(), f[livres])
    giro = float(f @ u) - vao / 1000 / (E_ACO * i * 1e-12)   # M·θ com M = 1
    return 1.0 / giro


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from estructo.aco import contencao_degraus as cg
    print("largura frente piso lateral | cascas: puxa embaixo, puxa em cima | conta (kN·m/rad)")
    for largura, frente, t, lateral in ((280, 50, 4.75, 6.35), (330, 50, 4.75, 6.35), (280, 70, 4.75, 6.35), (280, 50, 6.35, 8.0), (280, 50, 3.0, 6.35), (280, 50, 4.75, 0.0)):
        d = cg.Degrau(1.0, largura, t, frente, t, 1e-7, lateral, largura - 90.0, 12.7)
        achado = [rigidez(largura, frente, t, lateral, puxa_embaixo=x) for x in (True, False)]
        print(largura, frente, t, lateral, "|", *(round(x, 1) for x in achado), "|", round(cg.rigidez_da_ligacao(d), 1))
