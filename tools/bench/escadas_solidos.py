"""K.9d2: as escadas especiais de laje em elementos sólidos, como árbitro entre o motor em cascas e o SAP2000.

    python tools/bench/escadas_solidos.py "Em U" [--malha 0.5] [--camadas 2]

A superfície média da malha de cascas ganha espessura: hexaedros de 8 nós com modos incompatíveis (Wilson, Taylor, Doherty e
Ghaboussi, 1973, com a correção de Taylor, Beresford e Wilson, 1976). Não usa nenhuma hipótese de casca nem o solver do
Estructo; dele vêm só a malha e as forças nodais da carga. ELU = 1,4·G + 1,4·Q. Escreve reações (kN, kN·m, no centro da
borda) e deslocamento vertical, ao lado dos das cascas.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sl
from sap2000_escadas import MODELOS, miolo

from estructo.analitico.solver import casca as cs
from estructo.escadas_especiais import analise as an

CANTOS = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
GAUSS = CANTOS / 3 ** 0.5


def _derivadas(p) -> np.ndarray:
    return np.array([CANTOS[:, a] * np.prod([1 + CANTOS[:, b] * p[b] for b in range(3) if b != a], axis=0) / 8 for a in range(3)])


def _b(d: np.ndarray) -> np.ndarray:
    b = np.zeros((6, 3 * d.shape[1]))
    for linha, (g, eixo) in enumerate(((0, 0), (1, 1), (2, 2))):
        b[linha, g::3] = d[eixo]
    b[3, 0::3], b[3, 1::3] = d[1], d[0]
    b[4, 1::3], b[4, 2::3] = d[2], d[1]
    b[5, 0::3], b[5, 2::3] = d[2], d[0]
    return b


def rigidez(x: np.ndarray, c: np.ndarray) -> np.ndarray:
    j0 = _derivadas((0, 0, 0)) @ x
    i0, d0 = np.linalg.inv(j0), np.linalg.det(j0)
    k, ka, aa = np.zeros((24, 24)), np.zeros((9, 24)), np.zeros((9, 9))
    for p in GAUSS:
        d = _derivadas(p)
        j = d @ x
        det = np.linalg.det(j)
        assert det > 0, "hexaedro invertido"
        b, a = _b(np.linalg.solve(j, d)), _b(i0 @ np.diag(-2 * p)) * (d0 / det)
        k += b.T @ c @ b * det
        ka += a.T @ c @ b * det
        aa += a.T @ c @ a * det
    return k - ka.T @ np.linalg.solve(aa, ka)


def _meia_espessura(e: an.EscadaEspecial, m: an.Malha) -> np.ndarray:
    """Por nó, o vetor da superfície média à face de cima: t/2 na normal de cada trecho que chega (na dobra, a mitra)."""
    normais: list[dict] = [{} for _ in m.nos]
    for t, filas in enumerate(m.faixas):
        for k in (k for fila in filas for k in fila):
            n = cs.eixos(np.array([m.nos[i] for i in m.cascas[k]]))[2]
            for i in m.cascas[k]:
                normais[i].setdefault(t, []).append(n)
    saida = []
    for por_trecho in normais:
        ns = np.array([np.mean(v, axis=0) / np.linalg.norm(np.mean(v, axis=0)) for v in por_trecho.values()])
        saida.append(np.linalg.lstsq(ns, np.full(len(ns), e.espessura / 2), rcond=None)[0])
    return np.array(saida)


def _por_metro(m: an.Malha, x: np.ndarray, u: np.ndarray, c: np.ndarray, a: int, camadas: int) -> np.ndarray:
    """Média no elemento a dos esforços por metro (`an.GRANDEZAS`), pelo trabalho das forças nodais internas da coluna de sólidos
    em campos de deformação unitária: ε11 = 1 dá N11, ε11 = z dá M11, γ13 = 1 dá Q1 e assim por diante."""
    q, n = m.cascas[a], len(m.nos)
    meio = np.array([m.nos[i] for i in q], float)
    eixos = cs.eixos(meio)
    area = np.linalg.norm(np.cross(meio[2] - meio[0], meio[3] - meio[1])) / 2
    total = np.zeros(8)
    for k in range(camadas):
        nos = [i + (k + z) * n for z in (0, 1) for i in q]
        f = (rigidez(x[nos], c) @ u[(3 * np.array(nos)[:, None] + np.arange(3)).ravel()]).reshape(8, 3) @ eixos.T
        X, Y, Z = ((x[nos] - meio.mean(axis=0)) @ eixos.T).T
        o = np.zeros(8)
        campos = ((X, o, o), (o, Y, o), (Y / 2, X / 2, o), (X * Z, o, -X ** 2 / 2), (o, Y * Z, -Y ** 2 / 2),
                  (Y * Z / 2, X * Z / 2, -X * Y / 2), (o, o, X), (o, o, Y))
        total += [float((f * np.array(v).T).sum()) for v in campos]
    return total / area * [1, 1, 1, -1, -1, -1, 1, 1]      # M > 0 traciona a face de baixo


def resolver(e: an.EscadaEspecial, m: an.Malha, camadas: int = 2) -> dict:
    mod, nu = an.modulo(e), an.NU
    g = mod / 2 / (1 + nu)
    c = np.diag([2 * g] * 3 + [g] * 3)
    c[:3, :3] += mod * nu / (1 + nu) / (1 - 2 * nu)
    meio, alto, n = np.array(m.nos, float), _meia_espessura(e, m), camadas + 1
    x = np.concatenate([meio + alto * (2 * k / camadas - 1) for k in range(n)])      # nó i da camada k = k·len(nós) + i
    linhas, colunas, valores = [], [], []
    f = np.zeros(3 * len(x))
    casos = {q: an._cascas(e, m, q, mod) for q in an.CASOS}
    for a, q in enumerate(m.cascas):
        for k in range(camadas):
            nos = [i + (k + z) * len(meio) for z in (0, 1) for i in q]
            gl = (3 * np.array(nos)[:, None] + np.arange(3)).ravel()
            linhas.append(np.repeat(gl, 24))
            colunas.append(np.tile(gl, 24))
            valores.append(rigidez(x[nos], c).ravel())
        for cascas in casos.values():
            loc = cs.local(cascas[a], m.nos)
            fz = 1.4 * (loc.t.T @ loc.f)[2::6]
            for i, v in zip(q, fz):
                f[3 * (i + camadas // 2 * len(meio)) + 2] += v
    k = sp.csc_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))))
    preso = np.zeros(len(f), bool)
    for borda, tipo in ((m.pe, e.apoio_pe), (m.topo, e.apoio_topo)):
        for i in borda:
            for z in range(n) if tipo == "Engastado" else [camadas // 2]:
                preso[3 * (i + z * len(meio)):3 * (i + z * len(meio)) + 3] = True
    for i in m.patamar:
        preso[3 * (i + camadas // 2 * len(meio)) + 2] = True
    livre = np.flatnonzero(~preso)
    u = np.zeros(len(f))
    u[livre] = sl.splu(k[livre][:, livre]).solve(f[livre])
    r = (k @ u - f).reshape(-1, 3)
    saida = {}
    for nome, borda in (("pe", m.pe), ("topo", m.topo), ("patamar", m.patamar)):
        if borda:
            ks = [i + z * len(meio) for i in borda for z in range(n)]
            saida[nome] = (r[ks].sum(axis=0), np.cross(x[ks] - meio[borda].mean(axis=0), r[ks]).sum(axis=0))
    saida["elementos"] = np.array([_por_metro(m, x, u, c, a, camadas) for a in range(len(m.cascas))])
    saida["uz"] = 1000 * float(u[2::3][camadas // 2 * len(meio):(camadas // 2 + 1) * len(meio)].min())
    return saida


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("modelo", choices=[n for n, e in MODELOS.items() if e.tipo not in an.COM_VIGA])
    p.add_argument("--malha", type=float, default=1.0)
    p.add_argument("--camadas", type=int, default=2)
    a = p.parse_args()
    if a.camadas < 2 or a.camadas % 2:
        p.error("--camadas: número par (a carga e os apoios ficam no plano médio)")
    e = MODELOS[a.modelo]
    m, casos = an.analisar(e, tamanho=an.tamanho_da_malha(e) * a.malha)
    r = an.combinar(casos, {"G": 1.4, "Q": 1.4})
    s = resolver(e, m, a.camadas)
    for nome, (fo, mo) in r.reacoes.items():
        print(f"{a.modelo} {nome:8s} cascas  F {np.round(fo, 3)}  M {np.round(mo, 3)}")
        print(f"{a.modelo} {nome:8s} sólidos F {np.round(s[nome][0], 3)}  M {np.round(s[nome][1], 3)}")
    dentro = miolo(e, m)
    for nome, filas in zip(m.nomes, m.faixas):
        ks = [k for fila in filas for k in fila if dentro[k]]
        for g, x, y in zip(an.GRANDEZAS, r.elementos[ks].T, s["elementos"][ks].T):
            print(f"{a.modelo} {nome}, miolo {g.upper()}: cascas {np.abs(x).max():.3f}, sólidos {np.abs(y).max():.3f}, "
                  f"dif. {np.abs(x - y).max():.3f}")
    print(f"{a.modelo} uz mín. (mm): cascas {1000 * r.deslocamentos[:, 2].min():.4f}, sólidos {s['uz']:.4f} (malha {a.malha:g})")


if __name__ == "__main__":
    main()
