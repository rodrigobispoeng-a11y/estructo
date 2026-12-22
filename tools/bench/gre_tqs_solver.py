"""Solver independente da grelha do TQS (FOR*M.GRE) e a carga que a laje entrega a uma linha de viga (VI.11z3, D-2324).

Lê o .GRE (texto do TQS: NOS, MATERIAIS, SECOES, BARRAS, RESTRICOES, CASO/CARREG com FUZLL), monta a grelha com 3 GL
por nó (w, θx, θy) e resolve um caso. Conferido na obra-padrão (Tipo, FOR0005M, caso 4): deslocamentos iguais aos do
RSX do TQS até a 7.ª casa. Convenções achadas no .GRE (V26):
- SECOES: I (m⁴; 0 = b·h³/12), -, -, h, b, divisor da torção, bf, hf, -, -, tipo (1 viga, 2 laje); J do retângulo
  b × h (Timoshenko, a·c³·(1/3 − 0,21·c/a·(1 − c⁴/(12·a⁴))) dividido pelo divisor;
- MATERIAIS: E e G (tf/m²); RESTRICOES: nó, E/R por GL (θx, θy, z), kθx, kθy, kz e o ângulo dos eixos das molas;
- FUZLL: carga uniforme (tf/m) no 1.º número (o 2.º, na laje, é 0).

Serve para isolar a peça do modelo que muda um resultado: trocar as cargas do TQS pelas do Estructo (`--cargas-estructo`,
barra a barra pela geometria) ou multiplicar molas e seções, e ver a carga que a laje entrega à viga (`--linha`).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen só com `--cargas-estructo`):
    python tools/bench/gre_tqs_solver.py <pasta TQS> Tipo --caso 4 --linha x=15:0:5 [--cargas-estructo Variável]
        [--caixa 7.3:7.7:4.8:5.2]  (reações dos apoios dentro da caixa, ex.: um pilar)
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665


def ler(path: str):
    linhas = open(path, encoding="latin-1").read().splitlines()

    def bloco(chave):
        i = next(k for k, s in enumerate(linhas) if s.startswith(chave))
        return linhas[i + 1:i + 1 + int(linhas[i].split()[1])]
    nos = {int(a[0]): (float(a[1]), float(a[2])) for a in (s.split() for s in bloco("NOS"))}
    mats = {int(a[0]): (float(a[3]), float(a[4])) for a in (s.split() for s in bloco("MATERIAIS"))}
    secs = {int(a[0]): [float(x) for x in a[1:11]] + [int(x) for x in a[11:]] for a in (s.split() for s in bloco("SECOES"))}
    bars = {int(a[0]): (int(a[1]), int(a[2]), int(a[4]), int(a[5])) for a in (s.split() for s in bloco("BARRAS"))}
    rest = {}
    for s in bloco("RESTRICOES"):
        a = s[:9].split() + s[9:].split()
        valores = s[30:].replace("-", " -").replace("E -", "E-").split()
        rest[int(a[0])] = (a[1:4], [float(x) for x in valores])
    casos = []
    for i in [k for k, s in enumerate(linhas) if s.startswith("CASO")]:
        c, j = {}, i + 3
        while j < len(linhas) and not linhas[j].startswith(("CASO", "COMBIN")):
            a = linhas[j].split()
            if len(a) >= 3 and a[1] == "FUZLL":
                c[int(a[0])] = float(a[2])
            j += 1
        casos.append(c)
    return nos, mats, secs, bars, rest, casos


def _j_retangulo(b, h):
    a, c = max(b, h), min(b, h)
    return a * c ** 3 * (1 / 3 - 0.21 * (c / a) * (1 - (c / a) ** 4 / 12))


def propriedades(sec):
    inercia, h, b, divisor = sec[0], sec[3], sec[4], sec[5]
    if inercia == 0:
        inercia = b * h ** 3 / 12
    return inercia, _j_retangulo(b, h) / (divisor if divisor > 0 else 1.0)


def _local(E, G, inercia, J, L):
    k = np.zeros((6, 6))
    kk = [[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L], [-12, -6 * L, 12, -6 * L],
          [6 * L, 2 * L * L, -6 * L, 4 * L * L]]
    idx = [0, 2, 3, 5]
    for a in range(4):
        for b in range(4):
            k[idx[a], idx[b]] = E * inercia / L ** 3 * kk[a][b]
    k[1, 1] = k[4, 4] = G * J / L
    k[1, 4] = k[4, 1] = -G * J / L
    return k


def _geometria(nos, ni, nf):
    (x1, y1), (x2, y2) = nos[ni], nos[nf]
    L = math.hypot(x2 - x1, y2 - y1)
    c, s = (x2 - x1) / L, (y2 - y1) / L
    t3 = np.array([[1, 0, 0], [0, c, s], [0, s, -c]])
    T = np.zeros((6, 6))
    T[:3, :3] = T3 = t3
    T[3:, 3:] = T3
    return L, T


class Grelha:
    def __init__(self, path: str):
        self.nos, self.mats, self.secs, self.bars, self.rest, self.casos = ler(path)
        self.ix = {k: i for i, k in enumerate(sorted(self.nos))}

    def _gl(self, ni, nf):
        a, b = 3 * self.ix[ni], 3 * self.ix[nf]
        return [a, a + 1, a + 2, b, b + 1, b + 2]

    def resolver(self, cargas: dict[int, float]) -> np.ndarray:
        n = 3 * len(self.ix)
        lin, col, val = [], [], []
        for ni, nf, m, s in self.bars.values():
            E, G = self.mats[m]
            inercia, J = propriedades(self.secs[s])
            L, T = _geometria(self.nos, ni, nf)
            kg = T.T @ _local(E, G, inercia, J, L) @ T
            d = self._gl(ni, nf)
            for a in range(6):
                for b in range(6):
                    lin.append(d[a])
                    col.append(d[b])
                    val.append(kg[a, b])
        presos = []
        for no, (tipos, v) in self.rest.items():
            i = 3 * self.ix[no]
            if tipos[2] == "R":
                presos.append(i)
            else:
                lin.append(i)
                col.append(i)
                val.append(v[2])
            ca, sa = math.cos(math.radians(v[3])), math.sin(math.radians(v[3]))
            R = np.array([[ca, -sa], [sa, ca]])
            kg = R @ np.diag([v[0], v[1]]) @ R.T
            for a in range(2):
                for b in range(2):
                    lin.append(i + 1 + a)
                    col.append(i + 1 + b)
                    val.append(kg[a, b])
        K = sp.csr_matrix((val, (lin, col)), shape=(n, n))
        F = np.zeros(n)
        for bid, q in cargas.items():
            ni, nf, _m, _s = self.bars[bid]
            L, T = _geometria(self.nos, ni, nf)
            fl = np.array([q * L / 2, 0, q * L * L / 12, q * L / 2, 0, -q * L * L / 12])
            F[self._gl(ni, nf)] += T.T @ fl
        nb = 36 * len(self.bars)                          # as primeiras entradas são das barras (sem as molas)
        self._kb = sp.csr_matrix((val[:nb], (lin[:nb], col[:nb])), shape=(n, n))
        self._f = F
        livres = np.setdiff1d(np.arange(n), presos)
        self._K, self._livres = K, livres
        u = np.zeros(n)
        u[livres] = spl.spsolve(K[livres][:, livres].tocsc(), F[livres])
        return u

    def reacao_na_caixa(self, u, x0, x1, y0, y1) -> float:
        """Soma das reações em Z (tf, para cima) dos nós com restrição ou mola dentro da caixa (VI.11z7)."""
        r = self._kb @ u - self._f
        return sum(r[3 * self.ix[no]] for no in self.rest
                   if x0 <= self.nos[no][0] <= x1 and y0 <= self.nos[no][1] <= y1)

    def momentos_na_caixa(self, u, x0, x1, y0, y1) -> tuple[float, float]:
        """Soma dos momentos de reação (θx, θy; tf·m) dos apoios dentro da caixa, sem transporte (VI.11e3)."""
        r = self._kb @ u - self._f
        dentro = [no for no in self.rest if x0 <= self.nos[no][0] <= x1 and y0 <= self.nos[no][1] <= y1]
        return sum(r[3 * self.ix[no] + 1] for no in dentro), sum(r[3 * self.ix[no] + 2] for no in dentro)

    def forcas(self, u, bid, q=0.0):
        """[Fz_i, T_i, M_i, Fz_f, T_f, M_f] da barra nos eixos locais (tf, tf·m)."""
        ni, nf, m, s = self.bars[bid]
        E, G = self.mats[m]
        inercia, J = propriedades(self.secs[s])
        L, T = _geometria(self.nos, ni, nf)
        return (_local(E, G, inercia, J, L) @ (T @ u[self._gl(ni, nf)])
                - np.array([q * L / 2, 0, q * L * L / 12, q * L / 2, 0, -q * L * L / 12]))

    def carga_na_linha(self, u, cargas, eixo, coord, a, b) -> float:
        """Soma das forças que as barras de laje (seção tipo 2) entregam aos nós da linha eixo = coord, entre a e b."""
        k = 0 if eixo == "x" else 1
        tot = 0.0
        for bid, (ni, nf, _m, s) in self.bars.items():
            if self.secs[s][10] != 2:
                continue
            pi, pf = self.nos[ni], self.nos[nf]
            oi = abs(pi[k] - coord) < 1e-4 and a < pi[1 - k] < b
            of = abs(pf[k] - coord) < 1e-4 and a < pf[1 - k] < b
            if oi != of:
                f = self.forcas(u, bid, cargas.get(bid, 0.0))
                tot += f[0] if oi else f[3]
        return tot


def cargas_do_estructo(g: Grelha, pasta: str, planta: str, caso: str, base: dict[int, float]) -> dict[int, float]:
    """As cargas das barras do TQS trocadas pelas do Estructo na mesma posição (barra colinear que contém o meio)."""
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    projeto, edificio = _projeto(pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    segs = [((nos[barras[c.barra_id].no_i].x, nos[barras[c.barra_id].no_i].y),
             (nos[barras[c.barra_id].no_j].x, nos[barras[c.barra_id].no_j].y), c.q[2] / TF,
             barras[c.barra_id].tipo == "grelha_laje") for c in snap.cargas if c.caso == caso]
    saida = {}
    for bid, q in base.items():
        ni, nf, _m, s = g.bars[bid]
        pi, pf = g.nos[ni], g.nos[nf]
        mx, my = (pi[0] + pf[0]) / 2, (pi[1] + pf[1]) / 2
        L = math.dist(pi, pf)
        dx, dy = (pf[0] - pi[0]) / L, (pf[1] - pi[1]) / L
        saida[bid] = q
        for a, d, qe, laje in segs:
            La = math.dist(a, d)
            if laje != (g.secs[s][10] != 1) or La < 1e-9:      # 2 laje, 4 nervura com mesa
                continue
            ex, ey = (d[0] - a[0]) / La, (d[1] - a[1]) / La
            px, py = mx - a[0], my - a[1]
            t = px * ex + py * ey
            if abs(ex * dy - ey * dx) < 1e-3 and abs(px * ey - py * ex) < 2e-3 and -1e-6 <= t <= La + 1e-6:
                saida[bid] = qe
                break
    return saida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--caso", type=int, default=1, help="número do CASO do .GRE (1 = NC1)")
    ap.add_argument("--linha", action="append", default=[], metavar="x=15:0:5",
                    help="linha de viga: eixo=coordenada:início:fim (m)")
    ap.add_argument("--cargas-estructo", metavar="CASO", help="trocar as cargas pelas do caso do Estructo")
    ap.add_argument("--caixa", action="append", default=[], metavar="X0:X1:Y0:Y1",
                    help="soma das reações dos apoios na caixa (ex.: um pilar com folga)")
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))[0]
    g = Grelha(gre)
    versoes = [("TQS", g.casos[a.caso - 1])]
    if a.cargas_estructo:
        versoes.append(("cargas do Estructo", cargas_do_estructo(g, a.pasta, a.planta, a.cargas_estructo, versoes[0][1])))
    for nome, cargas in versoes:
        u = g.resolver(cargas)
        print(f"{nome}: Σ cargas {sum(q * math.dist(g.nos[g.bars[b][0]], g.nos[g.bars[b][1]]) for b, q in cargas.items()):.3f} tf")
        for lin in a.linha:
            eixo, resto = lin.split("=")
            c, ini, fim = (float(x) for x in resto.split(":"))
            print(f"  laje → linha {lin}: {g.carga_na_linha(u, cargas, eixo, c, ini, fim):.4f} tf")
        for cx in a.caixa:
            cxs = [float(v) for v in cx.split(":")]
            mx, my = g.momentos_na_caixa(u, *cxs)
            print(f"  reações na caixa {cx}: {g.reacao_na_caixa(u, *cxs):.4f} tf; momentos θx {mx:.4f}, θy {my:.4f} tf·m")


if __name__ == "__main__":
    main()
