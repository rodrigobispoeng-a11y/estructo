"""AS.5i: a força no corrimão numa escada em nível, com longarinas U, por elementos de casca, contra `estructo.aco.corrimao_na_escada` (D-3723).

python tools/bench/cascas_do_corrimao.py [parte do nome de um caso]

As duas longarinas têm alma e mesas, com as costas para dentro. O degrau é o piso com as duas frentes: soldado, encosta direto na alma; parafusado, tem a
chapa lateral, presa por dois parafusos, que nas bordas só empurra a alma. No patamar, travessas U soldadas na alma levam a chapa do piso, solta das
longarinas. Nas pontas, a alma não anda de través nem na altura e, numa delas, o meio também não anda ao longo. A força de través no corrimão entra na
mesa de cima de uma longarina: força mais binário vertical na largura da mesa."""
from __future__ import annotations

import math
import os
import sys
import time
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

E_ACO, NU = 2.0e8, 0.3
FORCA, ALTURA = 1.5, 1.0                                     # kN em cada montante e m acima da mesa
H, B, TW, TF = 0.254, 0.06604, 0.0061, 0.0111                # U 10" × 22,77, sem os raios nem a inclinação das mesas
DX, POR_DEGRAU = 0.04, 7                                     # o degrau toma sete divisões menos uma
TRAVESSA = (0.062, 0.04, 0.003)                              # altura e mesa entre linhas médias, espessura
PRESA = 1.0e8                                                # kN/m: parafuso e encosto


@dataclass(frozen=True)
class Caso:
    lances: tuple[int, ...]                                  # degraus de cada um
    livre: float
    t: float
    frente: float
    montantes: tuple[int, ...]                               # divisão de `DX` em que ficam
    lateral: float = 0.0
    frentes_soldadas: bool = False
    patamar: int = 0                                         # divisões

    @property
    def lugares(self) -> tuple[list[int], list[int], int]:
        """(início de cada degrau, início de cada patamar, fim), em divisões."""
        degraus, patamares, i = [], [], 0
        for k, n in enumerate(self.lances):
            if k:
                patamares.append(i)
                i += self.patamar
            degraus += [i + POR_DEGRAU * j for j in range(n)]
            i += POR_DEGRAU * n
        return degraus, patamares, i

    def travessas(self, inicio: int) -> tuple[int, ...]:
        fim = inicio + self.patamar - 2                      # a mesa dela toma mais uma divisão, e a chapa acaba ali
        return inicio, (inicio + fim) // 2, fim


def _cotas(c: Caso) -> tuple[np.ndarray, float]:
    ho, piso = H - TF, c.frente / 2 if c.lateral else 0.0
    firmes = [-ho / 2, *((piso - c.frente, piso - c.frente / 2) if c.lateral or c.frentes_soldadas else ()), piso, ho / 2]
    if c.patamar:
        firmes += [piso - TRAVESSA[0], piso - TRAVESSA[0] / 2]
    firmes = sorted({round(z, 6) for z in firmes})
    zs = [firmes[0]]
    for a, b in zip(firmes, firmes[1:]):
        zs += list(np.linspace(a, b, max(1, math.ceil((b - a) / 0.032)) + 1)[1:])
    return np.array(zs), piso


def cascas(c: Caso) -> dict:
    """{«degrau»: (degrau, ponta) → (em torno da escada, em torno da vertical), kN·m, no meio da ligação; «mesa»: σ ao longo nos quatro cantos das mesas;
    «parafuso»: a maior tração, kN}."""
    from estructo.analitico.solver.casca import Casca, local
    ho, bo = H - TF, B - TW / 2
    onde_degraus, onde_patamares, fim = c.lugares
    xs, (zs, piso) = np.arange(fim + 1) * DX, _cotas(c)
    lados, afasta = (0.0, c.livre + TW), (TW + c.lateral) / 2 if c.lateral else 0.0
    mesa = np.linspace(0.0, bo, 4)
    meio = np.array([0.0, 0.02, 0.05, 0.10, 0.20, 0.35])
    vao = lados[1] - 2 * afasta
    ys = afasta + np.concatenate((meio, [vao / 2], (vao - meio)[::-1]))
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
            quads += [([no(a, y0, e), no(b, y0, e), no(b, y0, d), no(a, y0, d)], TW, -1) for e, d in zip(zs, zs[1:])]
            for z in (zs[0], zs[-1]):
                quads += [([no(a, y0 + lado * e, z), no(b, y0 + lado * e, z), no(b, y0 + lado * d, z), no(a, y0 + lado * d, z)], TF, -1) for e, d in zip(mesa, mesa[1:])]
    baixo = (piso, piso - c.frente / 2, piso - c.frente)
    for k, i in enumerate(onde_degraus):
        meus = xs[i:i + POR_DEGRAU]
        na_ponta = "L" if c.lateral else ""                  # as peças da ponta do degrau: da lateral ou da alma

        def do_piso(x, y):
            return no(x, y, piso, na_ponta if y in (ys[0], ys[-1]) else "D")

        def da_frente(x, y, z):
            ponta = y in (ys[0], ys[-1])
            return do_piso(x, y) if z == piso else no(x, y, z, na_ponta if ponta and c.frentes_soldadas else "F")
        for e, d in zip(ys, ys[1:]):
            quads += [([do_piso(a, e), do_piso(b, e), do_piso(b, d), do_piso(a, d)], c.t, k) for a, b in zip(meus, meus[1:])]
            for a in (meus[0], meus[-1]):
                quads += [([da_frente(a, y, z) for y, z in ((e, z0), (d, z0), (d, z1), (e, z1))], c.t, k) for z0, z1 in zip(baixo, baixo[1:])]
        if c.lateral:
            for y in (ys[0], ys[-1]):
                quads += [([no(p, y, z, "L") for p, z in ((a, z0), (b, z0), (b, z1), (a, z1))], c.lateral, k) for a, b in zip(meus, meus[1:]) for z0, z1 in zip(baixo, baixo[1:])]
    alto, aba, tt = TRAVESSA
    for i in onde_patamares:
        ts = c.travessas(i)

        def da_chapa(j, y):                                  # só se prende à longarina pela travessa
            return no(xs[j], y, piso, "" if any(j in (q, q + 1) for q in ts) or y not in lados else "P")
        yp = np.concatenate(([lados[0]], ys[1:-1], [lados[1]]))
        for e, d in zip(yp, yp[1:]):
            quads += [([da_chapa(j, e), da_chapa(j + 1, e), da_chapa(j + 1, d), da_chapa(j, d)], c.t, -1) for j in range(i, ts[-1] + 1)]
            for j in ts:
                quads.append(([da_chapa(j, e), da_chapa(j + 1, e), da_chapa(j + 1, d), da_chapa(j, d)], tt, -1))
                a, b, z1, z2 = xs[j], xs[j + 1], piso - alto / 2, piso - alto
                quads.append(([no(a, e, piso), no(a, d, piso), no(a, d, z1), no(a, e, z1)], tt, -1))
                quads.append(([no(a, e, z1), no(a, d, z1), no(a, d, z2), no(a, e, z2)], tt, -1))
                quads.append(([no(a, e, z2), no(b, e, z2), no(b, d, z2), no(a, d, z2)], tt, -1))
    p = np.array(nos)
    n, li, co, va, locais = 6 * len(p), [], [], [], {}
    for q, esp, k in quads:
        m = local(Casca(tuple(q), E_ACO, NU, esp, drilling=0.01), p)
        gl, ke = np.array(m.gl), m.t.T @ m.k @ m.t
        li.append(np.repeat(gl, 24))
        co.append(np.tile(gl, 24))
        va.append(ke.ravel())
        if k >= 0 and not c.lateral:
            locais.setdefault(k, []).append((gl, ke))
    K = sp.csr_matrix((np.concatenate(va), (np.concatenate(li), np.concatenate(co))), shape=(n, n))
    f = np.zeros(n)
    for i in c.montantes:
        linha = [onde[(round(xs[i], 5), round(-e, 5), round(zs[-1], 5), "")] for e in mesa]
        y = p[linha, 1] - p[linha, 1].mean()
        for g, dy in zip(linha, y):
            f[6 * g + 1] += FORCA / len(linha)
            f[6 * g + 2] -= FORCA * ALTURA * dy / (y ** 2).sum()
    presos = []
    for y0 in lados:
        for x in (xs[0], xs[-1]):
            presos += [6 * no(x, y0, z) + q for z in zs for q in (1, 2)]
        presos.append(6 * no(xs[0], y0, zs[np.abs(zs).argmin()]))
    livres = np.setdiff1d(np.arange(n), presos)
    # a chapa lateral: parafusos nos três rumos e encosto na alma, que só empurra
    parafusos, encostos = [], []
    for k, i in enumerate(onde_degraus if c.lateral else ()):
        for j, (y, y0) in enumerate(((ys[0], lados[0]), (ys[-1], lados[1]))):
            for x in xs[i:i + POR_DEGRAU]:
                for z in baixo:
                    a, b = onde[(round(x, 5), round(y, 5), round(z, 5), "L")], no(x, y0, z)
                    if z == baixo[1] and x in (xs[i + 1], xs[i + POR_DEGRAU - 2]):
                        parafusos.append((k, j, a, b))
                    elif z != baixo[1]:
                        encostos.append((k, j, a, b))

    def linha_de(a, b, q):                                   # u(a) − u(b) − θ(b) × r, no rumo q
        v = {6 * a + q: 1.0, 6 * b + q: -1.0}
        r = p[a, 1] - p[b, 1]
        if q == 0:
            v[6 * b + 5] = r                                 # (θ × r)x = −θz·ry
        if q == 2:
            v[6 * b + 3] = -r
        return v
    firmes = [linha_de(a, b, q) for _k, _j, a, b in parafusos for q in range(3)]
    fora = np.array([1.0 if j else -1.0 for _k, j, _a, _b in encostos])                  # para onde fica a alma
    ativos = np.zeros(len(encostos), bool)

    def matriz(linhas):
        i = [m for m, v in enumerate(linhas) for _ in v]
        return sp.csr_matrix(([x for v in linhas for x in v.values()], (i, [g for v in linhas for g in v])), shape=(len(linhas), n))
    C, D = matriz(firmes), matriz([linha_de(a, b, 1) for _k, _j, a, b in encostos])
    u = np.zeros(n)
    for _ in range(12):
        Ka = K + PRESA * (C.T @ C) + PRESA * (D[ativos].T @ D[ativos])
        u[livres] = spsolve(Ka[livres][:, livres].tocsc(), f[livres])
        entra = fora * (D @ u)                               # positivo: a lateral entraria na alma
        novos = entra > 0.0
        if (novos == ativos).all():
            break
        ativos = novos
    dos_degraus = np.zeros((len(onde_degraus), 2, 2))
    if c.lateral:
        no_parafuso = -PRESA * (C @ u).reshape(-1, 3)        # sobre a lateral
        no_encosto = np.where(ativos, -PRESA * (D @ u), 0.0)
        for (k, j, a, _b), v in zip(parafusos, no_parafuso):
            x = p[a, 0] - (xs[onde_degraus[k]] + 2.5 * DX + DX / 2)
            dos_degraus[k, j] += (0.0, x * v[1])
        for (k, j, a, _b), v in zip(encostos, no_encosto):
            x = p[a, 0] - (xs[onde_degraus[k]] + 3 * DX)
            dos_degraus[k, j] += (-(p[a, 2] - baixo[1]) * v, x * v)
        puxa = float((-np.array([1.0 if j else -1.0 for _k, j, _a, _b in parafusos]) * -no_parafuso[:, 1]).max())
    for k, pecas in locais.items():
        soma = np.zeros(n)
        for gl, ke in pecas:
            soma[gl] += ke @ u[gl]
        soma, i = soma.reshape(-1, 6), onde_degraus[k]
        for j, y0 in enumerate(lados):
            quais = [no(x, y0, z) for x in xs[i:i + POR_DEGRAU] for z in (baixo if c.frentes_soldadas else baixo[:1])]
            v, r = soma[quais], p[quais] - (xs[i] + 3 * DX, y0, piso)
            dos_degraus[k, j] = (v[:, 3] - r[:, 2] * v[:, 1]).sum(), (v[:, 5] + r[:, 0] * v[:, 1]).sum()
    # σ ao longo, E·Δu/Δx, nos cantos e nas pontas das mesas: longarina × (canto de cima, ponta de cima, canto de baixo, ponta de baixo) × x
    cantos = np.zeros((2, 4, len(xs) - 1))
    for i, (lado, y0) in enumerate(zip((-1, 1), lados)):
        for j, (e, z) in enumerate(((0.0, zs[-1]), (bo, zs[-1]), (0.0, zs[0]), (bo, zs[0]))):
            ux = u[[6 * no(x, y0 + lado * e, z) for x in xs]]
            cantos[i, j] = E_ACO * np.diff(ux) / DX / 1000
    return {"degrau": dos_degraus, "x": (xs[1:] + xs[:-1]) / 2, "mesa": cantos, "deslocamento": float(np.abs(u.reshape(-1, 6)[:, 1]).max()),
            "parafuso": puxa if c.lateral else 0.0, "nos": len(p)}


def _secao(altura: float, aba: float, tw: float, tf: float, h: float = 0.0) -> SimpleNamespace:
    """U de cantos vivos, pelas linhas médias."""
    area = altura * tw + 2 * aba * tf
    yc, es = aba * aba * tf / area, 3 * aba ** 2 * tf / (altura * tw + 6 * aba * tf)          # do meio da alma ao centroide e, para o outro lado, ao de cisalhamento
    return SimpleNamespace(forma="U", h=altura + tf, b=aba + tw / 2, tw=tw, tf=tf, enrijecedor=0.0, area=area, xg=yc + tw / 2, x0=-(yc + es),
                           ix=tw * altura ** 3 / 12 + 2 * aba * tf * (altura / 2) ** 2, iy=altura * tw * yc ** 2 + 2 * (tf * aba ** 3 / 12 + aba * tf * (aba / 2 - yc) ** 2),
                           j=(altura * tw ** 3 + 2 * aba * tf ** 3) / 3, cw=tf * altura ** 2 / 4 * 2 * ((es ** 3 + (aba - es) ** 3) / 3) + tw * es ** 2 * altura ** 3 / 12)


def quadro(c: Caso, gira: bool = False) -> dict:
    """O mesmo caso pelo `montar` do programa; `gira`: as longarinas soltas ao giro nas pontas."""
    from estructo.aco import contencao_degraus as cg
    from estructo.aco import corrimao_na_escada as cr
    from estructo.aco import quadro_da_escada as qe
    ho, bo, _z = H - TF, B - TW / 2, _cotas(c)
    piso, largura = _z[1], (POR_DEGRAU - 1) * DX
    onde_degraus, onde_patamares, fim = c.lugares
    sec = _secao(ho, bo, TW, TF)
    a_p, a_f = largura * c.t, c.frente * c.t
    zc = 2 * a_f * c.frente / 2 / (a_p + 2 * a_f)
    inercia = a_p * zc ** 2 + 2 * (c.t * c.frente ** 3 / 12 + a_f * (c.frente / 2 - zc) ** 2)
    d = cg.Degrau(c.livre, 1000 * largura, 1000 * c.t, 1000 * c.frente, 1000 * c.t, inercia, 1000 * c.lateral, 1000 * (largura - 2 * DX) if c.lateral else 0.0,
                  12.7 if c.lateral else 0.0, fechado=c.frentes_soldadas)
    degraus = [SimpleNamespace(x=i * DX, comprimento=largura, z=piso, patamar=False) for i in onde_degraus]
    degraus += [SimpleNamespace(x=i * DX - 1e-6, comprimento=(c.patamar - 1) * DX, z=piso, patamar=True) for i in onde_patamares]
    s = SimpleNamespace(nos=[(0.0, 0.0), (fim * DX, 0.0)], degraus=degraus, bocel=0.0, largura=c.livre, eixo=lambda x: 0.0, p=POR_DEGRAU * DX, e=0.0)
    da_travessa = _secao(*TRAVESSA[:2], TRAVESSA[2], TRAVESSA[2])
    travessas = {i * DX: (da_travessa, piso - TRAVESSA[0] / 2) for j in onde_patamares for i in c.travessas(j)}
    montantes = [cr.Montante(-1.0, i * DX, -(c.livre / 2 + TW / 2 + bo / 2), 1.0, ho / 2 + ALTURA) for i in c.montantes]
    q, cargas, linhas = cr.montar(s, sec, d, c.frente / 2000 if c.lateral else 0.0, travessas, montantes, True)
    if gira:
        q.soltar_o_giro([ids[i] for ids in linhas.values() for i in (0, -1)])
    r = q.resolver([(no, np.array([0.0, FORCA, 0.0]), np.array([0.0, m.y, m.altura]) - q.nos[no] * (0.0, 1.0, 1.0)) for no, m in cargas])
    n, cantos = len(r.trechos) // 2, {}
    for i, lado in enumerate((-1.0, 1.0)):
        k = 0 if lado > 0 else 1
        cantos[i] = qe.tensoes(sec, lado, r.trechos[k * n:(k + 1) * n])[[2, 3, 0, 1]]      # (canto, trecho, ponta)
    return {"degrau": np.array([[(-g[4], g[5]) for g in par] for par in r.travessas[:len(onde_degraus)]]), "mesa": cantos,
            "deslocamento": float(np.abs(r.u[:, 1]).max()), "mola": q.travessas[0].mola}


CASOS = {
    "soldado, 4 m, montantes a cada 1,1 m": Caso((14,), 1.0, 0.00475, 0.05, (13, 41, 69, 90)),
    "soldado, 4 m, um montante": Caso((14,), 1.0, 0.00475, 0.05, (48,)),
    "soldado, 7 m, chapa de 6,35": Caso((24,), 1.2, 0.00635, 0.05, (13, 41, 69, 97, 125, 153)),
    "parafusado, 4 m": Caso((14,), 1.0, 0.00475, 0.05, (13, 41, 69, 90), 0.00635),
    "parafusado, frentes soldadas, 4 m": Caso((14,), 1.0, 0.00475, 0.05, (13, 41, 69, 90), 0.00635, True),
    "parafusado, frentes soldadas de 100, 4 m": Caso((14,), 1.0, 0.00475, 0.10, (13, 41, 69, 90), 0.00635, True),
    "soldado, frentes soldadas, 4 m": Caso((14,), 1.0, 0.00475, 0.05, (13, 41, 69, 90), 0.0, True),
    "soldado, com patamar": Caso((9, 8), 1.0, 0.00475, 0.05, (6, 20, 34, 48, 69, 80, 94, 108, 122, 136), 0.0, False, 30),
    "parafusado, frentes soldadas, com patamar": Caso((9, 8), 1.0, 0.00475, 0.05, (6, 20, 34, 48, 69, 80, 94, 108, 122, 136), 0.00635, True, 30),
    "parafusado, frentes soldadas de 75, 4 m": Caso((14,), 1.0, 0.00475, 0.075, (13, 41, 69, 90), 0.008, True),
    "curta de 4, soldada": Caso((4,), 1.0, 0.00475, 0.05, (7, 20)),
    "curta de 4, parafusada, frentes soldadas": Caso((4,), 1.0, 0.00475, 0.05, (7, 20), 0.00635, True),
    "curta de 6, soldada": Caso((6,), 1.0, 0.00475, 0.05, (13, 28)),
    "curta de 6, parafusada": Caso((6,), 1.0, 0.00475, 0.05, (13, 28), 0.00635),
    "curta de 6, parafusada, frentes soldadas de 75": Caso((6,), 1.0, 0.00475, 0.075, (13, 28), 0.008, True),
    "curta de 6, parafusada, frentes soldadas de 100": Caso((6,), 1.0, 0.00475, 0.10, (13, 28), 0.00635, True),
    "curta de 3 e 3 com patamar, soldada, frentes soldadas": Caso((3, 3), 1.0, 0.00475, 0.05, (9, 24, 38), 0.0, True, 16),
}


def comparar(nome: str) -> str:
    np.set_printoptions(precision=2, suppress=True, linewidth=220)
    antes = time.time()
    c = CASOS[nome]
    a, b, solto = cascas(c), quadro(c), quadro(c, True)
    linhas = [f"== {nome} ({a['nos']} nós, {time.time() - antes:.0f} s) | molas {np.array(b['mola'])} | deslocamento (mm): cascas {1000 * a['deslocamento']:.2f} "
              f"quadro {1000 * b['deslocamento']:.2f} | parafuso {a['parafuso']:.1f} kN"]
    for j, qual in enumerate(("em torno da escada", "em torno da vertical")):
        for i in (0, 1):
            linhas += [f"  M {qual}, ponta {i + 1}: cascas {a['degrau'][:, i, j]}", f"  {'':{len(qual) + 11}} quadro {b['degrau'][:, i, j]}"]
    for i in (0, 1):
        for j, canto in enumerate(("canto de cima", "ponta de cima", "canto de baixo", "ponta de baixo")):
            linhas.append(f"  σ longarina {i + 1}, {canto} (MPa): cascas {a['mesa'][i, j].min():.0f} a {a['mesa'][i, j].max():.0f}; "
                          f"quadro {b['mesa'][i][j].min():.0f} a {b['mesa'][i][j].max():.0f}")
    linhas.append(f"  |σ| maior: cascas {np.abs(a['mesa']).max():.0f}, em x = {a['x'][np.abs(a['mesa']).max(axis=(0, 1)).argmax()]:.2f}; quadro "
                  f"{max(np.abs(x).max() for x in b['mesa'].values()):.0f}")
    m, preso, livre = (np.abs(x["degrau"][..., 0]).max() for x in (a, b, solto))
    linhas.append(f"  M do degrau: cascas {m:.2f}, quadro {preso:.2f}, com as pontas livres ao giro {livre:.2f}, razão {m / max(preso, livre):.2f}")
    return "\n".join(linhas)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    for caso in CASOS:
        if len(sys.argv) < 2 or sys.argv[1] in caso:
            print(comparar(caso), flush=True)
