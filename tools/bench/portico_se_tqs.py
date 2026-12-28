"""Pórtico inteiro do TQS em Modelo VI (FOR0001SE.POR + superelementos FOR<n>MSE.GRE) resolvido fora do TQS (VI.11f3).

Quando a pasta da obra não traz o .RSX, só há as envoltórias das vigas. Este roteiro monta o pórtico do TQS pelos textos
(a tabela dos superelementos está no FOR0001SE.Spe: arquivo, nós de interface e posições), condensa cada pavimento nos
nós de interface e resolve os casos pedidos; depois recupera os esforços barra a barra. Só lê a pasta do TQS.

Convenções (as do `por_tqs_solver.py`): barra de Euler-Bernoulli com 6 GL por nó; I2 na flexão vertical, I3 na horizontal; a
barra RIGID com inércia própria (ligação P1) passa a flexão da viga por torção, J = 0,15·I (D-188); o engaste parcial
«ENG f» é a mola k = 3·E·I/L·f/(1 − f) no vão do arquivo (D-2010); ENGAST são as forças de engastamento do caso 5.
Casos «VTN» com a área dos pilares × MULAXI do próprio arquivo.

Uso (na pasta do repositório):
    python tools/bench/portico_se_tqs.py <pasta do edifício TQS> <saida.pkl> [--casos 5,7,9,13,14,15]
Confere a soma das reações dos apoios com o FOR0001SE.Lst. Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import pickle
import re
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

FATOR_P1 = 0.15


def _texto(p) -> list[str]:
    return Path(p).read_text(encoding="latin-1").replace("\r", "").split("\n")


def _j(b, h):
    a, c = np.maximum(b, h), np.minimum(b, h)
    return a * c ** 3 * (1 / 3 - 0.21 * (c / a) * (1 - (c / a) ** 4 / 12))


class Modelo:
    """Um .POR ou .GRE: nós, barras (vetores), cargas por caso."""

    def __init__(self, caminho) -> None:
        self.nome = Path(caminho).name
        L = _texto(caminho)

        def bloco(chave):
            k = next(k for k, s in enumerate(L) if s.startswith(chave))
            return k + 1, int(L[k].split()[1])
        k, n = bloco("NOS ")
        self.ids = [int(s[:5]) for s in L[k:k + n]]
        self.ix = {i: q for q, i in enumerate(self.ids)}
        self.xyz = np.array([[float(v) for v in s[5:].split()[:3]] for s in L[k:k + n]])
        k, n = bloco("MATERIAIS")
        mats = {int(a[0]): (float(a[3]), float(a[4])) for a in (s.split() for s in L[k:k + n])}
        k, n = bloco("SECOES")
        secs = {int(s[:5]): [float(v) for v in s[5:].split()[:7]] + [int(s[5:].split()[7])] for s in L[k:k + n]}
        k, n = bloco("BARRAS")
        self.bids, self.ni, self.nj, self.sec, self.rig, ref, oi, of, extra = [], [], [], [], [], [], [], [], []
        while len(self.bids) < n:
            s = L[k]
            k += 1
            if "000000" not in s:
                continue
            c = [int(s[q:q + 5]) for q in range(0, 25, 5)]
            a = re.sub(r"(?<=\d)-", " -", s[25:]).split()                   # campo cheio cola no sinal do seguinte
            self.bids.append(c[0])
            self.ni.append(self.ix[c[1]])
            self.nj.append(self.ix[c[2]])
            self.rig.append(c[3])
            self.sec.append(c[4])
            ref.append([float(v) for v in a[5:8]])
            v = [float(x) for x in a[8:14]] if len(a) >= 14 else [0.0] * 6
            oi.append(v[:3])
            of.append(v[3:])
            pos = [q for q, x in enumerate(a) if x == "000000"]
            extra.append([float(x) for x in a[pos[1] + 1:pos[1] + 8]] if len(pos) > 1 else [0.0] * 7)
        self.bix = {b: q for q, b in enumerate(self.bids)}
        self.ni, self.nj, self.oi, self.of = map(np.array, (self.ni, self.nj, oi, of))
        self.pi, self.pj = self.xyz[self.ni] + self.oi, self.xyz[self.nj] + self.of
        d = self.pj - self.pi
        self.L = np.linalg.norm(d, axis=1)
        x = d / self.L[:, None]
        r = np.array(ref) - self.pi
        r -= x * (r * x).sum(1)[:, None]
        y = r / np.linalg.norm(r, axis=1)[:, None]
        self.R = np.stack([x, y, np.cross(x, y)], axis=1)
        E, G = np.array([mats[m] for m in self.rig]).T
        A, I2, I3, J, b, h, div, tipo = np.array([secs[s] for s in self.sec], float).T
        ex = self.extra = np.array(extra)
        A = np.where(A > 0, A, b * h)
        I2 = np.where(I2 > 0, I2, b * h ** 3 / 12)
        I3 = np.where(I3 > 0, I3, h * b ** 3 / 12)
        J = np.where(J > 0, J, _j(b, h) / np.where(div > 0, div, 1.0))
        rigida = np.array(self.rig) == 2
        p1 = rigida & (ex[:, 0] > 0)
        J = np.where(p1, FATOR_P1 * ex[:, 0], J)
        self.E, self.G, self.A, self.I2, self.I3, self.J, self.p1 = E, G, A, I2, I3, J, p1
        self.b, self.h = b, h
        self.pilar = (np.abs(x[:, 2]) > 0.7) & ~rigida
        self.eng = {q: (ex[q, 2], ex[q, 3], ex[q, 6]) for q in np.nonzero(~rigida & ((ex[:, 2] > 0) | (ex[:, 3] > 0)))[0]}
        self.rest = {}
        k, n = bloco("RESTRICOES")
        for s in L[k:k + n]:
            self.rest[int(s[:5])] = (s[5:11], [float(v) for v in re.findall(r"[-+]?\d*\.\d*(?:E[-+]\d+)?", s[11:])])
        self.casos = self._ler_casos(L)

    def _ler_casos(self, L):
        casos, c, modo = [], None, ""
        pend = None
        for k, s in enumerate(L):
            if s[:1].isalpha():
                t = s.split()
                modo = t[0]
                if modo == "CASO":
                    nums = re.findall(r"-?\d*\.\d+", s)
                    c = {"titulo": L[k + 1].strip(), "nums": [float(v) for v in nums], "forcas": [], "carreg": [], "engast": {}}
                    casos.append(c)
                elif modo not in ("FORCAS", "CARREG", "ENGAST"):
                    c = None
                continue
            if c is None or modo == "CASO":
                continue
            t = s.split()
            if modo == "FORCAS" and len(t) >= 4:
                c["forcas"].append((int(s[:5]), [float(v) for v in t[1:4]], [float(v) for v in t[4:7]] if len(t) >= 7 else [0.0] * 3))
            elif modo == "CARREG" and len(t) >= 3 and t[1].endswith("LL"):
                c["carreg"].append((int(t[0]), t[1], [float(v) for v in t[2:6]]))
            elif modo == "ENGAST":
                if pend is None:
                    pend = (int(s[:5]), [float(v) for v in s[5:].split()[:6]])
                else:
                    c["engast"][pend[0]] = pend[1] + [float(v) for v in t[:6]]
                    pend = None
        return casos

    # --- rigidez ---------------------------------------------------------------------------------------------------
    def locais(self, mult: float) -> np.ndarray:
        n = len(self.L)
        L, E = self.L, self.E
        k = np.zeros((n, 12, 12))
        ea = E * self.A * np.where(self.pilar, mult, 1.0) / L
        gj = self.G * self.J / L
        for (a, b, v) in ((0, 6, ea), (3, 9, gj)):
            k[:, a, a] = k[:, b, b] = v
            k[:, a, b] = k[:, b, a] = -v
        for inercia, s, (w1, t1, w2, t2) in ((self.I3, 1.0, (1, 5, 7, 11)), (self.I2, -1.0, (2, 4, 8, 10))):
            a, b, c, d = 12 * E * inercia / L ** 3, s * 6 * E * inercia / L ** 2, 4 * E * inercia / L, 2 * E * inercia / L
            for i, j, v in ((w1, w1, a), (w2, w2, a), (w1, w2, -a), (t1, t1, c), (t2, t2, c), (t1, t2, d), (w1, t1, b),
                            (w1, t2, b), (w2, t1, -b), (w2, t2, -b)):
                k[:, i, j] = v
                k[:, j, i] = v
        for q, (fi, fj, vao) in self.eng.items():
            km = k[q].copy()
            for f, g in ((fi, 4), (fj, 10)):
                if f <= 0 or f >= 1:
                    continue
                mola = 3 * E[q] * self.I2[q] / (vao or L[q]) * f / (1 - f)
                v = km[:, g].copy()                          # mola em série no giro g
                km = km - np.outer(v, v) / (v[g] + mola)
            k[q] = km
        return k

    def transformacao(self) -> np.ndarray:
        n = len(self.L)
        T = np.zeros((n, 12, 12))
        for g in range(4):
            T[:, 3 * g:3 * g + 3, 3 * g:3 * g + 3] = self.R
        for g, e in ((0, self.oi), (6, self.of)):          # u_ponta = u_nó + θ × e
            S = np.zeros((n, 3, 3))
            S[:, 0, 1], S[:, 0, 2], S[:, 1, 0] = e[:, 2], -e[:, 1], -e[:, 2]
            S[:, 1, 2], S[:, 2, 0], S[:, 2, 1] = e[:, 0], e[:, 1], -e[:, 0]
            T[:, g:g + 3, g + 3:g + 6] = self.R @ S
        return T

    def montar(self, mult: float):
        self.k, self.T = self.locais(mult), self.transformacao()
        kg = np.einsum("nji,njk,nkl->nil", self.T, self.k, self.T, optimize=True)
        gl = np.concatenate([6 * self.ni[:, None] + np.arange(6), 6 * self.nj[:, None] + np.arange(6)], axis=1)
        self.gl = gl
        n = 6 * len(self.ids)
        lin = np.repeat(gl[:, :, None], 12, 2).ravel()
        col = np.repeat(gl[:, None, :], 12, 1).ravel()
        return sp.csc_matrix((kg.ravel(), (lin, col)), shape=(n, n))

    def cargas(self, caso: int):
        """(F nos nós, forças de engastamento locais por barra) do caso (1-based)."""
        F, fe = np.zeros(6 * len(self.ids)), np.zeros((len(self.L), 12))
        if caso > len(self.casos):
            return F, fe
        c = self.casos[caso - 1]
        for no, f, m in c["forcas"]:
            q = 6 * self.ix[no]
            F[q:q + 3] += f
            F[q + 3:q + 6] += m
        for bid, tipo, v in c["carreg"]:
            q = self.bix[bid]
            L, R, e0 = self.L[q], self.R[q], float(np.linalg.norm(self.oi[q]))
            eixo = "XYZ".index(tipo[2])
            if tipo.startswith("FU"):
                a, b = (v[2] - e0, v[3] - e0 if v[3] > v[2] else L) if len(v) == 4 else (0.0, L)
                a, b = max(a, 0.0), min(b, L)
                q0, q1 = v[0], v[1] or v[0]                  # na laje o 2º número é 0 e a carga, uniforme
                cheia = [(a + (b - a) * (1 + g) / 2, w / 2 * (b - a) * (q0 + (q1 - q0) * (1 + g) / 2)) for g, w in
                         zip((-0.7745966692, 0.0, 0.7745966692), (5 / 9, 8 / 9, 5 / 9))]
            else:
                cheia = [(min(max(v[2] - e0, 0.0), L) if len(v) > 2 else 0.0, v[0])]
            for p, P in cheia:
                if tipo[0] == "F":
                    vet = np.array([P, 0.0, 0.0]) if tipo.startswith("FUX") else R[:, eixo] * P   # FUXLL: x local (pilar)
                    fe[q] += _engaste(L, p, vet, np.zeros(3))
                else:
                    m = np.zeros(3)
                    m[eixo] = P
                    fe[q] += _engaste(L, p, np.zeros(3), m)
        for bid, v in c["engast"].items():
            fe[self.bix[bid]] += v
        for q in set(self.eng) & set(np.nonzero(fe.any(1))[0]):  # ponta com mola: o engastamento passa por ela
            for g, f in ((4, self.eng[q][0]), (10, self.eng[q][1])):
                if 0 < f < 1:
                    base = self._barra(q)
                    mola = 3 * self.E[q] * self.I2[q] / (self.eng[q][2] or self.L[q]) * f / (1 - f)
                    fe[q] -= base[:, g] * fe[q][g] / (base[g, g] + mola)
        np.add.at(F, self.gl.ravel(), -np.einsum("nji,nj->ni", self.T, fe).ravel())
        return F, fe

    def _barra(self, q):
        eng, self.eng = self.eng, {}
        try:
            return self.locais(1.0)[q]
        finally:
            self.eng = eng


def _engaste(L, a, P, M):
    """Forças de engastamento perfeito (12, eixos locais) da força P e do momento M em a (Roark, vigas biengastadas)."""
    b = L - a
    r = np.zeros(12)
    r[0], r[6] = -P[0] * b / L, -P[0] * a / L
    r[3], r[9] = -M[0] * b / L, -M[0] * a / L
    for p, m, s, (w1, t1, w2, t2) in ((P[1], M[2], 1.0, (1, 5, 7, 11)), (P[2], M[1], -1.0, (2, 4, 8, 10))):
        m = s * m
        r[w1] += -p * b * b * (3 * a + b) / L ** 3 + 6 * m * a * b / L ** 3
        r[w2] += -p * a * a * (a + 3 * b) / L ** 3 - 6 * m * a * b / L ** 3
        r[t1] += s * (-p * a * b * b / L ** 2 + m * b * (2 * a - b) / L ** 2)
        r[t2] += s * (p * a * a * b / L ** 2 + m * a * (2 * b - a) / L ** 2)
    return r


def tabela(espacial: Path):
    """[(caminho do .GRE, [nós de interface], [[nós do pórtico] por posição])] do FOR0001SE.Spe."""
    L = _texto(espacial / "FOR0001SE.Spe")
    saida, k = [], 0
    while k < len(L):
        if L[k].startswith("SUPERELM"):
            arq = espacial.parent / L[k + 1].strip().replace("..\\", "").replace("\\", "/")
            n = int(L[k + 2].split()[1])
            nos = [int(v) for v in L[k + 3:k + 3 + n]]
            k += 3 + n
            pos = []
            while k < len(L) and L[k].startswith("Pos"):
                pos.append([int(v) for v in L[k + 1:k + 1 + n]])
                k += 1 + n
            saida.append((arq, nos, pos))
        else:
            k += 1
    return saida


def condensar(arq, interface, casos, mult):
    t = time.time()
    m = Modelo(arq)
    K = m.montar(mult)
    n = K.shape[0]
    gb = np.concatenate([6 * m.ix[i] + np.arange(6) for i in interface])
    livre = np.setdiff1d(np.arange(n), gb)
    usados = np.zeros(n, bool)
    usados[np.unique(m.gl)] = True
    livre = livre[usados[livre]]
    Fs = [m.cargas(c) for c in casos]
    F = np.stack([f for f, _ in Fs], axis=1)
    lu = spl.splu(K[livre][:, livre], permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.01, options={"SymmetricMode": True})
    Kib = K[livre][:, gb].toarray()
    X = lu.solve(Kib)
    Y = lu.solve(F[livre])
    S = K[gb][:, gb].toarray() - Kib.T @ X
    Fb = F[gb] - Kib.T @ Y
    print(f"{arq.name}: {len(m.ids)} nós, {len(m.L)} barras, {time.time() - t:.0f} s", flush=True)
    return {"m": m, "gb": gb, "livre": livre, "X": X.astype(np.float32), "Y": Y, "S": S, "Fb": Fb, "fe": [f for _, f in Fs]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("saida")
    ap.add_argument("--casos", default="13,14,15")
    ap.add_argument("--mult", type=float, default=3.0, help="fator da área dos pilares (MULAXI dos casos «VTN»; 1 no vento)")
    a = ap.parse_args()
    casos = [int(c) for c in a.casos.split(",")]
    esp = Path(a.pasta) / "ESPACIAL"
    p = Modelo(esp / "FOR0001SE.POR")
    K = p.montar(a.mult)
    n = K.shape[0]
    F = np.stack([p.cargas(c)[0] for c in casos], axis=1)
    lin, col, val, ses = [], [], [], []
    for arq, nos, pos in tabela(esp):
        if re.search(r"^BARRAS\s+0\b", "\n".join(_texto(arq)), re.M):   # a planta de fundação sem vigas nem lajes
            continue
        s = condensar(arq, nos, casos, a.mult)
        s["pos"] = [np.concatenate([6 * p.ix[i] + np.arange(6) for i in q]) for q in pos]
        for q in s["pos"]:
            lin.append(np.repeat(q, len(q)))
            col.append(np.tile(q, len(q)))
            val.append(s["S"].ravel())
            np.add.at(F, q, s["Fb"])
        ses.append(s)
    K = K + sp.csc_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(col))), shape=(n, n))
    d, livres = np.zeros(n), np.ones(n, bool)
    for no, (fl, v) in p.rest.items():
        for g, f in enumerate(fl):
            if f == "R":
                livres[6 * p.ix[no] + g] = False
            elif f == "E":
                d[6 * p.ix[no] + g] = v[g]
    livres &= np.asarray(abs(K).sum(1)).ravel() > 0
    idx = np.nonzero(livres)[0]
    Kc = (K + sp.diags(d)).tocsc()
    u = np.zeros((n, len(casos)))
    u[idx] = spl.spsolve(Kc[idx][:, idx], F[idx])
    reac = K @ u - F
    for c, r in zip(casos, reac.T):
        print(f"caso {c} {p.casos[c - 1]['titulo']}: reações FX {r[0::6].sum():.2f} FY {r[1::6].sum():.2f} FZ {r[2::6].sum():.2f} tf")
    out = {"casos": casos, "ids": p.ids, "xyz": p.xyz, "u": u, "reac": reac, "pisos": []}
    for s in ses:
        m, forcas = s["m"], []
        for q in s["pos"]:
            um = np.zeros((6 * len(m.ids), len(casos)))
            um[s["gb"]] = u[q]
            um[s["livre"]] = s["Y"] - s["X"] @ u[q]
            loc = np.einsum("nij,njc->nic", m.T, um[m.gl])
            f = np.einsum("nij,njc->nic", m.k, loc) + np.stack(s["fe"], axis=2)
            forcas.append((float(p.xyz[q[0] // 6][2] - m.xyz[s["gb"][0] // 6][2]), f.astype(np.float32), um.astype(np.float32)))
        out["pisos"].append({"arq": m.nome, "ids": m.ids, "xyz": m.xyz, "bids": m.bids, "ni": m.ni, "nj": m.nj, "pi": m.pi, "pj": m.pj,
                             "R": m.R, "sec": m.sec, "mat": m.rig, "b": m.b, "h": m.h, "I2": m.I2, "J": m.J, "A": m.A, "pos": forcas})
    with open(a.saida, "wb") as f:
        pickle.dump(out, f)


if __name__ == "__main__":
    main()
