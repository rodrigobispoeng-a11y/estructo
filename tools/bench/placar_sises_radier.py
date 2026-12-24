"""SE.5e: o radier estaqueado do EST-RADIER-SOND (`tests/test_radier_sises_se5e.py`) contra o SISEs do TQS.

    python tools/bench/placar_sises_radier.py <SONDAGEM.DAT> <molas.json>

1. CRV e CRH por nó das estacas, com o solo do arquivo (A) e com o E por faixa de NSPT (B), isoladas e em grupo. A sondagem e as listagens ficam fora
   do repositório (`/mnt/project-files/estructo/sises/tqs-radier-sond/`).
2. A placa do SISEs numa grelha à parte, com a carga dos pilares lida no .RSX: cargas das estacas e recalques do radier.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import placar_sises_estacas as pe                                              # noqa: E402

from estructo.fundacoes.interacao import padrao, profundas                     # noqa: E402
from estructo.fundacoes.interacao.fonte import Fonte                           # noqa: E402

XY = [(x, y) for x in (3.43, 8.57) for y in (1.07, 3.57, 6.07)]
D, TOPO, L, CARGA, INDESLOCAVEL = 0.40, 0.60, 10.0, 21.0, 30.0                  # m e tf; indeslocável contado da boca do furo


def molas(sondagem: Path, tqs: dict) -> None:
    [sp15] = [f for nome, f in pe.ler_sondagens(sondagem).items() if "15" in nome]
    do_arquivo = dict(pe.MODULOS)
    for caso in "AB":
        pe.MODULOS.clear()
        if caso == "A":
            pe.MODULOS.update(do_arquivo)
        par = padrao.parametros(D)
        par.__class__ = pe.Parametros
        par.solos.update(pe.SOLOS)
        par.indeslocavel_m = INDESLOCAVEL - TOPO - L
        f = Fonte([(sp15, 1.0)], pe.pm.HELICE, D, TOPO, L, par=par)
        for nome, i in (("isolada", None), ("E1", 0), ("E2", 1)):
            x, y = XY[i or 0]
            vizinhas = [] if i is None else [(a - x, b - y, CARGA * pe.TF) for j, (a, b) in enumerate(XY) if j != i]
            [e] = profundas.estacas_do_grupo(f.perfis, f.res.estaca.tipo, D, TOPO, L, [(0.0, 0.0)], CARGA * pe.TF, vizinhas=vizinhas, par=f.par)
            dif = {k: [getattr(no, c) / pe.TF / v - 1.0 for no, v in zip(e.fuste.nos[1:], tqs[chave])]
                   for k, c, chave in (("CRV", "kz", f"{caso} {nome}"), ("CRH", "kh", "CRH"))}
            print(f"{caso} {nome:8}" + "".join(f"   {k} {min(v):+.1%} a {max(v):+.1%}" for k, v in dif.items())
                  + f"   mola no topo {profundas.rigidez_axial(e.fuste) / pe.TF:.0f} tf/m")


# a placa do SISEs, lida no FOR0001.POR e no FOR0001.RSX (caso 1), em tf e m
XS, YS = np.linspace(0.0, 12.0, 31), np.linspace(0.0, 7.0, 18)
EI, GJ, RIGIDA = 2.952e6 * 7.2e-3, 1.23e6 * 1.878e-3, 1e6
MOLA_SOLO, MOLA_ESTACA, PESO = 331.2, 19129.0, 126.0
# pilar: x, y, N, My e Mz a 30 cm do plano da placa, |Vz| e |Vy|, que ainda somam 30 cm de braço
PILARES = ((1, 1, 28.609, 1.593, 0.332, 8.159, 2.199), (1, 6, 28.618, 1.585, 0.306, 8.155, 2.289), (6, 1, 66.912, 2.384, 0.0, 15.768, 0.0),
           (6, 6, 66.980, 2.355, 0.0, 15.710, 0.0), (11, 1, 29.035, 1.706, 0.287, 8.809, 2.305), (11, 6, 28.935, 1.682, 0.268, 8.728, 2.289))
CARGAS_TQS = (24.476, 21.917, 24.565, 24.581, 22.014, 24.638)
RECALQUES_TQS = {(0, 0): 1.315, (15, 0): 1.628, (0, 8): 1.062, (15, 8): 1.262, (30, 17): 1.318}                       # mm


def placa() -> None:
    nos = [(x, y) for x in XS for y in YS]
    malha = len(nos)
    linhas, colunas, valores, forcas = [], [], [], {}

    def no(i, j):
        return i * len(YS) + j

    def barra(a, b, ei=EI, gj=GJ):
        """Barra de grelha: por nó, w, dw/dy e −dw/dx."""
        d = np.subtract(nos[b], nos[a])
        c, s = d / (v := np.hypot(*d))
        k = np.zeros((6, 6))
        k[np.ix_([0, 1, 3, 4], [0, 1, 3, 4])] = ei / v ** 3 * np.array(
            [[12, 6 * v, -12, 6 * v], [6 * v, 4 * v * v, -6 * v, 2 * v * v], [-12, -6 * v, 12, -6 * v], [6 * v, 2 * v * v, -6 * v, 4 * v * v]])
        k[2, 2] = k[5, 5] = gj / v
        k[2, 5] = k[5, 2] = -gj / v
        t = np.kron(np.eye(2), np.array([[1.0, 0.0, 0.0], [0.0, s, -c], [0.0, c, s]]))
        g = [3 * a, 3 * a + 1, 3 * a + 2, 3 * b, 3 * b + 1, 3 * b + 2]
        linhas.extend(np.repeat(g, 6))
        colunas.extend(np.tile(g, 6))
        valores.extend((t.T @ k @ t).ravel())

    def ligado(x, y, vizinhos):
        nos.append((x, y))
        for b in vizinhos:
            barra(len(nos) - 1, b, RIGIDA, RIGIDA)
        return 3 * (len(nos) - 1)

    for i in range(len(XS)):
        for j in range(len(YS)):
            if i + 1 < len(XS):
                barra(no(i, j), no(i + 1, j))
            if j + 1 < len(YS):
                barra(no(i, j), no(i, j + 1))
    estacas = []
    for x, y in XY:
        i, j = int(x / XS[1]), int(y / YS[1])
        estacas.append(ligado(x, y, [no(i, j), no(i + 1, j), no(i, j + 1), no(i + 1, j + 1)]))
        forcas[estacas[-1]] = PESO / len(XY)
    for x, y, n, my, mz, vz, vy in PILARES:
        colunas_x = (14, 15, 16) if x == 6 else (round(x / XS[1] - 0.5), round(x / XS[1] + 0.5))
        vizinhos = [no(i, j) for i in colunas_x for j in ((2, 3) if y == 1 else (14, 15))] + ([no(15, 1 if y == 1 else 16)] if x == 6 else [])
        g = ligado(x + 0.001, y + 0.001, vizinhos)                             # fora do nó da malha, para a barra ter comprimento
        forcas[g] = n
        # o pé dos pilares do pórtico empurra para fora nas duas direções
        forcas[g + 1] = (my + 0.30 * vz) * (1.0 if y == 1 else -1.0)
        forcas[g + 2] = (mz - 0.30 * vy) * (1.0 if x == 1 else -1.0)
    n = 3 * len(nos)
    apoio, f = np.zeros(n), np.zeros(n)
    apoio[0:3 * malha:3] = MOLA_SOLO
    apoio[estacas] = MOLA_ESTACA
    for g, v in forcas.items():
        f[g] = v
    u = spsolve(sp.csc_matrix((valores, (linhas, colunas)), (n, n)) + sp.diags(apoio, format="csc"), f)
    for i, (g, q) in enumerate(zip(estacas, CARGAS_TQS), 1):
        print(f"E{i} {MOLA_ESTACA * u[g]:7.3f} × {q:7.3f} tf {MOLA_ESTACA * u[g] / q - 1.0:+.1%}")
    for (i, j), w in RECALQUES_TQS.items():
        print(f"recalque em ({XS[i]:.1f}; {YS[j]:.2f}): {1000.0 * u[3 * no(i, j)]:.3f} × {w:.3f} mm")


if __name__ == "__main__":
    molas(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf8")))
    placa()
