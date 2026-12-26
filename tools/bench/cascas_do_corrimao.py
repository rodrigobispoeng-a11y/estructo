"""AS.5i: a força no corrimão numa escada em nível, com longarinas U e degraus de chapa soldados, por elementos de casca, contra o quadro de
`estructo.aco.quadro_da_escada` (D-3723).

python tools/bench/cascas_do_corrimao.py

As duas longarinas têm alma e mesas, com as costas para dentro; o degrau é o piso com as duas frentes, e só o piso se prende à alma. Nas pontas, a alma não
anda de través nem na altura e, numa delas, o meio também não anda ao longo. A força de través no corrimão entra na mesa de cima da primeira longarina:
força mais binário vertical na largura da mesa."""
from __future__ import annotations

import os
import sys

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

E_ACO, NU = 2.0e8, 0.3
H, B, TW, TF = 0.254, 0.06604, 0.0061, 0.0111                # U 10" × 22,77, sem os raios nem a inclinação das mesas
HO, BO = H - TF, B - TW / 2
FORCA, ALTURA = 1.5, 1.0                                     # kN em cada montante e m acima da mesa


def cascas(degraus: int, passo: float, livre: float, t: float, frente: float, montantes, malha: int = 7, na_alma: int = 8) -> dict:
    """{«degrau»: (degrau, ponta) → (em torno da escada, em torno da vertical) na linha da solda; «mesa»: σ ao longo nos quatro cantos das mesas}."""
    from estructo.analitico.solver.casca import Casca, local
    dx, m = passo / malha, malha - 1                         # o degrau toma o passo menos uma divisão
    xs, zs = np.arange(degraus * malha + 1) * dx, np.linspace(-HO / 2, HO / 2, na_alma + 1)
    piso, lados = float(zs[na_alma // 2]), (0.0, livre + TW)
    mesa, ys = np.linspace(0.0, BO, 4), np.linspace(0.0, livre + TW, 25)
    nos, onde = [], {}

    def no(x, y, z, peca=""):
        chave = (round(x, 5), round(y, 5), round(z, 5), peca)
        if chave not in onde:
            onde[chave] = len(nos)
            nos.append((x, y, z))
        return onde[chave]
    quads = []                                               # (nós, espessura, degrau ou −1)
    for lado, y0 in zip((-1, 1), lados):
        for a, b in zip(xs, xs[1:]):
            quads += [([no(a, y0, c), no(b, y0, c), no(b, y0, d), no(a, y0, d)], TW, -1) for c, d in zip(zs, zs[1:])]
            for z in (zs[0], zs[-1]):
                quads += [([no(a, y0 + lado * c, z), no(b, y0 + lado * c, z), no(b, y0 + lado * d, z), no(a, y0 + lado * d, z)], TF, -1) for c, d in zip(mesa, mesa[1:])]
    for k in range(degraus):
        meus = xs[k * malha:k * malha + m + 1]

        def do_piso(x, y):
            return no(x, y, piso, "" if y in (ys[0], ys[-1]) else "D")
        for c, d in zip(ys, ys[1:]):
            quads += [([do_piso(a, c), do_piso(b, c), do_piso(b, d), do_piso(a, d)], t, k) for a, b in zip(meus, meus[1:])]
            for a in (meus[0], meus[-1]):
                cotas = (piso, piso - frente / 2, piso - frente)
                for z0, z1 in zip(cotas, cotas[1:]):
                    q = [do_piso(a, y) if z == piso else no(a, y, z, "F") for y, z in ((c, z0), (d, z0), (d, z1), (c, z1))]
                    quads.append((q, t, k))
    p = np.array(nos)
    n, li, co, va, locais = 6 * len(p), [], [], [], {}
    for q, esp, k in quads:
        e = local(Casca(tuple(q), E_ACO, NU, esp, drilling=0.01), p)
        gl, ke = np.array(e.gl), e.t.T @ e.k @ e.t
        li.append(np.repeat(gl, 24))
        co.append(np.tile(gl, 24))
        va.append(ke.ravel())
        if k >= 0:
            locais.setdefault(k, []).append((gl, ke))
    K = sp.csr_matrix((np.concatenate(va), (np.concatenate(li), np.concatenate(co))), shape=(n, n))
    f = np.zeros(n)
    for k in montantes:                                      # no vazio entre dois degraus
        linha = [onde[(round(xs[k * malha + m], 5), round(-c, 5), round(zs[-1], 5), "")] for c in mesa]
        y = p[linha, 1] - p[linha, 1].mean()
        for g, dy in zip(linha, y):
            f[6 * g + 1] += FORCA / len(linha)
            f[6 * g + 2] -= FORCA * ALTURA * dy / (y ** 2).sum()
    presos = []
    for y0 in lados:
        for x in (xs[0], xs[-1]):
            presos += [6 * no(x, y0, z) + q for z in zs for q in (1, 2)]
        presos.append(6 * no(xs[0], y0, 0.0))
    livres = np.setdiff1d(np.arange(n), presos)
    u = np.zeros(n)
    u[livres] = spsolve(K[livres][:, livres].tocsc(), f[livres])
    dos_degraus = np.zeros((degraus, 2, 2))
    for k, pecas in locais.items():
        soma = np.zeros(n)
        for gl, ke in pecas:
            soma[gl] += ke @ u[gl]
        soma = soma.reshape(-1, 6)
        x0 = (xs[k * malha] + xs[k * malha + m]) / 2
        for i, y0 in enumerate(lados):
            quais = [no(x, y0, piso) for x in xs[k * malha:k * malha + m + 1]]
            dos_degraus[k, i] = soma[quais, 3].sum(), (soma[quais, 5] + (p[quais, 0] - x0) * soma[quais, 1]).sum()
    # σ ao longo, E·Δu/Δx, nos cantos e nas pontas das mesas: longarina × (canto de cima, ponta de cima, canto de baixo, ponta de baixo) × x
    cantos = np.zeros((2, 4, len(xs) - 1))
    for i, (lado, y0) in enumerate(zip((-1, 1), lados)):
        for j, (c, z) in enumerate(((0.0, zs[-1]), (BO, zs[-1]), (0.0, zs[0]), (BO, zs[0]))):
            ux = u[[6 * no(x, y0 + lado * c, z) for x in xs]]
            cantos[i, j] = E_ACO * np.diff(ux) / dx / 1000
    return {"degrau": dos_degraus, "x": (xs[1:] + xs[:-1]) / 2, "mesa": cantos, "deslocamento": float(np.abs(u.reshape(-1, 6)[:, 1]).max())}


def quadro(degraus: int, passo: float, livre: float, t: float, frente: float, montantes, malha: int = 7) -> dict:
    from estructo.aco import contencao_degraus as cg
    from estructo.aco import quadro_da_escada as qe
    area = HO * TW + 2 * BO * TF
    yc = BO * BO * TF / area                                 # do meio da alma ao centroide
    forte = TW * HO ** 3 / 12 + 2 * BO * TF * (HO / 2) ** 2
    fraca = HO * TW * yc ** 2 + 2 * (TF * BO ** 3 / 12 + BO * TF * (BO / 2 - yc) ** 2)
    es = 3 * BO ** 2 * TF / (HO * TW + 6 * BO * TF)          # do meio da alma ao centro de cisalhamento, para o outro lado
    wn = (es * HO / 2, (BO - es) * HO / 2)
    cw = TF * HO ** 2 / 4 * 2 * ((es ** 3 + (BO - es) ** 3) / 3) + TW * es ** 2 * HO ** 3 / 12
    j = (HO * TW ** 3 + 2 * BO * TF ** 3) / 3
    largura = passo * (malha - 1) / malha
    a_p, a_f = largura * t, frente * t
    zc = 2 * a_f * frente / 2 / (a_p + 2 * a_f)
    inercia = a_p * zc ** 2 + 2 * (t * frente ** 3 / 12 + a_f * (frente / 2 - zc) ** 2)
    d = cg.Degrau(livre, 1000 * largura, 1000 * t, 1000 * frente, 1000 * t, inercia)
    giro = 1 / (1 / cg.rigidez_da_ligacao(d) + 1 / cg.rigidez_da_alma(1000 * HO, 1000 * TW))
    mola = (giro, cg.mola_de_lado(d, 1000 * HO, 1000 * TW))
    q, eixos = qe.Quadro(), np.eye(3)
    xs = sorted({0.0, degraus * passo, *(k * passo + largura / 2 for k in range(degraus)), *(k * passo + largura for k in montantes)})
    linhas = []
    for lado, y0 in ((-1, 0.0), (1, livre + TW)):
        p = qe.Perfil(area, forte, fraca, j, cw, corte=-lado * (yc + es))
        linha = {round(x, 6): q.no((x, y0 + lado * yc, 0.0)) for x in xs}
        ids = list(linha.values())
        q.trechos += [qe.Trecho(a, b, p, eixos, x1 - x0) for a, b, x0, x1 in zip(ids, ids[1:], xs, xs[1:])]
        q.prender(ids[0], 0, 1, 2, 3)
        q.prender(ids[-1], 1, 2, 3)
        linhas.append(linha)
    do_degrau = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    for k in range(degraus):
        a, b = (li[round(k * passo + largura / 2, 6)] for li in linhas)
        q.travessas.append(qe.Travessa(a, b, np.array([0.0, yc, 0.0]), np.array([0.0, -yc, 0.0]), a_p, inercia, t * largura ** 3 / 12, mola, do_degrau, livre + TW))
    r = q.resolver([(linhas[0][round(k * passo + largura, 6)], np.array([0.0, FORCA, 0.0]), np.array([0.0, yc - BO / 2, HO / 2 + ALTURA])) for k in montantes])
    # σ nas pontas de cada trecho, nos mesmos cantos; N, My, Mz e B internos na face de cada ponta
    n, tensao = len(xs) - 1, []
    for i, lado in enumerate((-1, 1)):
        dele = r.trechos[i * n:(i + 1) * n]
        for x0, x1, forcas in zip(xs, xs[1:], dele):
            for x, sinal, g in ((x0, -1.0, forcas[0]), (x1, 1.0, forcas[1])):
                N, My, Mz, Bi = (sinal * g[q_] for q_ in (0, 4, 5, 6))
                pontos = []
                for c, z in ((0.0, 1), (BO, 1), (0.0, -1), (BO, -1)):
                    y = lado * (c - yc)
                    w = lado * z * (wn[1] if c else -wn[0])          # a coordenada setorial, positiva onde o empenamento φ′ alonga
                    pontos.append((N / area + My * z * HO / 2 / forte - Mz * y / fraca + Bi * w / cw) / 1000)
                tensao.append((i, x, pontos))
    fora = [[(g[3], g[5]) for g in par] for par in r.travessas]                 # em torno de y local
    return {"degrau": np.array([[(-g[4], g[5]) for g in par] for par in r.travessas]), "mesa": tensao, "deslocamento": float(np.abs(r.u[:, 1]).max()), "mola": mola, "fora": fora}


CASOS = {"4 m, montantes a cada 1,1 m": (14, 0.28, 1.0, 0.00475, 0.05, (1, 5, 9, 12)),
         "4 m, um montante": (14, 0.28, 1.0, 0.00475, 0.05, (6,)),
         "7 m, chapa de 6,35": (24, 0.28, 1.2, 0.00635, 0.05, (1, 5, 9, 13, 17, 21))}


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    np.set_printoptions(precision=3, suppress=True, linewidth=200)
    for nome, caso in CASOS.items():
        a, b = cascas(*caso), quadro(*caso)
        print(nome, "| molas", b["mola"], "| deslocamento (mm): cascas", round(1000 * a["deslocamento"], 2), "quadro", round(1000 * b["deslocamento"], 2))
        for j, qual in enumerate(("em torno da escada", "em torno da vertical")):
            print("  M na ponta do degrau,", qual, "(kN·m)\n   cascas", a["degrau"][:, 0, j], a["degrau"][:, 1, j], "\n   quadro", b["degrau"][:, 0, j], b["degrau"][:, 1, j])
        for i in (0, 1):
            for j, canto in enumerate(("canto de cima", "ponta de cima", "canto de baixo", "ponta de baixo")):
                dela = [p_[j] for i_, _x, p_ in b["mesa"] if i_ == i]
                print(f"  σ longarina {i + 1}, {canto} (MPa): cascas {a['mesa'][i, j].min():.1f} a {a['mesa'][i, j].max():.1f}; quadro {min(dela):.1f} a {max(dela):.1f}")
