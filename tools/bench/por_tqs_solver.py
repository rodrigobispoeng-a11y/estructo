"""Solver independente do pórtico espacial do TQS (FOR*.POR) para separar carga de rigidez (VI.11c2n, 21/12/2026).

Lê o .POR (texto do TQS: NOS, MATERIAIS, SECOES, BARRAS, RESTRICOES e os CASO com FORCAS e CARREG), monta o pórtico
3D com 6 GL por nó (barra de Euler-Bernoulli, sem deformação por cortante) e resolve um caso. Confere com o FOR*.RSX
do próprio TQS (`--conferir`): esforços das pontas nos eixos locais. Convenções achadas no .POR (V25):
- SECOES: A (0 = b·h), I2, I3 (0 = do retângulo), J (0 = do retângulo b × h dividido pelo divisor), b, h, divisor da
  torção, tipo; I2 é a inércia para a flexão no plano local x–z' em que h é a altura (vertical na viga);
- BARRAS: nó inicial, nó final, material, seção, …, ponto de referência (x, y, z) que dá a orientação da seção;
- RESTRICOES: nó, E/R (mola/restrito) por GL (x, y, z, rx, ry, rz) e as molas;
- FORCAS: pares de linhas por nó (momentos, forças); CARREG: FUZLL/FUXLL (uniforme global z / local x), FCZLL
  (força z), MCXLL e MCYLL (momento nos eixos LOCAIS x e y' da barra: nas vigas em y o MCYLL é a flexão, como as
  `transferencia_grelha` do Estructo, 7,92 tf·m somados nos dois) na posição medida do nó inicial.
- V26 (CASO com 9 campos; `v26`), achado pelo equilíbrio das barras do FOR0001.RSX das OBRA-7 e OBRA-8 (VI.11h6): as posições se medem do
  começo do trecho DEFORMÁVEL, o 3º e o 4º valores do FU?LL são as distâncias às DUAS pontas, e todas as cargas estão nos eixos locais;
- Ligação viga–pilar: a viga chega ao nó do pilar por uma barra RIGID de 0,10 m TRANSVERSAL à viga, com as inércias
  do 31º campo; a flexão vertical da viga passa por ela como TORÇÃO.
Na V26 só a leitura das cargas foi conferida (o equilíbrio das 2.106 barras carregadas da OBRA-8 fecha a 0,0001 tf); a rigidez, não.
Estado (21/12/2026, geometria VI.11c): com a ligação rígida, vento (caso 5) a 0,68 tf·m e PP-VTN (10) a 0,62 tf·m do
RSX no pior pilar; com a torção da ligação G·J = f·G_RIGID·I (`--fator-ligacao f`) o vento cai a 0,04 tf·m (pior barra) em
f ≈ 0,15, sem fonte escrita (o PP-VTN segue ~1 tf de N). Serve para experimentos de rigidez, não como referência; o
pórtico do Estructo bate com o RSX no vento (P7 lance 1: 5,72/0,85 × 5,75/0,83 tf·m).
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).

Uso (na pasta do repositório):
    python tools/bench/por_tqs_solver.py <FOR0001.POR> --caso 10 --conferir <FOR0001.RSX>
"""
from __future__ import annotations

import argparse
import os
import re
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _num(s: str) -> float:
    return float(s)


def ler(path: str):
    with open(path, encoding="latin-1") as fh:
        linhas = fh.read().replace("\r", "").split("\n")
    # colunas coladas pelo sinal («-14.738-10.974», V22): um espaço antes do menos que vem depois de algarismo
    linhas = [re.sub(r"(?<=[\d.])-(?=[\d.])", " -", s) if s[:1] in " 0123456789" else s for s in linhas]

    def bloco(chave):
        i = next(k for k, s in enumerate(linhas) if s.startswith(chave))
        return i, int(linhas[i].split()[1])
    i, n = bloco("NOS")
    nos = {}
    for s in linhas[i + 1:i + 1 + n]:
        a = s.split()
        nos[int(a[0])] = np.array([float(a[1]), float(a[2]), float(a[3])])
    i, n = bloco("MATERIAIS")
    mats = {int(a[0]): (float(a[3]), float(a[4])) for a in (s.split() for s in linhas[i + 1:i + 1 + n])}
    i, n = bloco("SECOES")
    secs = {}
    for s in linhas[i + 1:i + 1 + n]:
        a = s.split()
        secs[int(a[0])] = [float(x) for x in a[1:8]]
    i, n = bloco("BARRAS")
    bars = {}
    j = i + 1
    while len(bars) < n:
        a = linhas[j].split()
        j += 1
        if len(a) >= 13 and a[0].isdigit():
            extra = {}
            if len(a) >= 19:          # excentricidades (trechos rígidos) das pontas, globais
                extra["off_i"] = np.array([float(x) for x in a[13:16]])
                extra["off_f"] = np.array([float(x) for x in a[16:19]])
            if len(a) >= 24:          # barra de ligação viga-pilar com as inércias dela
                extra["inercias"] = (float(a[22]), float(a[23]))
            bars[int(a[0])] = (int(a[1]), int(a[2]), int(a[3]), int(a[4]),
                               np.array([float(a[10]), float(a[11]), float(a[12])]), extra)
    i, n = bloco("RESTRICOES")
    rest = {}
    for s in linhas[i + 1:i + 1 + n]:
        no, flags = int(s[:5]), s[5:11]
        valores = [float(x) for x in s[11:].split()[2:]]
        rest[no] = (flags, valores)
    casos = []
    inicios = [k for k, s in enumerate(linhas) if s.startswith("CASO")]
    for c, a in enumerate(inicios):
        b = inicios[c + 1] if c + 1 < len(inicios) else len(linhas)
        cab = linhas[a].split()
        titulo = linhas[a + 1].strip()
        forcas, carreg = [], []
        k = a
        while k < b:
            t = linhas[k].split()
            if t[:1] == ["FORCAS"]:
                for m in range(int(t[1])):          # nó, Fx, Fy, Fz[, Mx, My, Mz, …]; o nó pode repetir
                    a = linhas[k + 1 + m].split()
                    v = [float(x) for x in a[1:4]] + ([float(x) for x in a[4:7]] if len(a) >= 7 else [0.0] * 3)
                    forcas.append((int(a[0]), v))
                k += int(t[1])
            elif t[:1] == ["CARREG"]:
                j = k + 1
                while j < b and len(linhas[j].split()) >= 3 and linhas[j].split()[1].endswith("LL"):
                    p = linhas[j].split()
                    carreg.append((int(p[0]), p[1], [float(x) for x in p[2:6]]))
                    j += 1
                k = j - 1
            k += 1
        casos.append({"cabecalho": cab, "titulo": titulo, "forcas": forcas, "carreg": carreg})
    return nos, mats, secs, bars, rest, casos


def _j_retangulo(b, h):
    a, c = max(b, h), min(b, h)
    return a * c ** 3 * (1 / 3 - 0.21 * (c / a) * (1 - (c / a) ** 4 / 12))


class Portico:
    def __init__(self, path: str, mult_axial: float = 1.0, troca_eixos: bool = False):
        self.nos, self.mats, self.secs, self.bars, self.rest, self.casos = ler(path)
        self.ix = {no: k for k, no in enumerate(sorted(self.nos))}
        self.n = 6 * len(self.nos)
        self.mult_axial, self.troca = mult_axial, troca_eixos
        self.desconta_offset = True
        self.cortante = False
        self.mc_local = True
        self.v26 = any(len(c["cabecalho"]) == 9 for c in self.casos)
        self.fator_ligacao = None          # None: ligação rígida; f: J = f·I da barra de ligação (G do RIGID)
        self._k = {}

    def pontas(self, bid):
        """As pontas do trecho deformável: os nós mais as excentricidades do .POR (trechos rígidos)."""
        ni, nf, _m, _s, _r, extra = self.bars[bid]
        return self.nos[ni] + extra.get("off_i", 0.0), self.nos[nf] + extra.get("off_f", 0.0)

    def eixos(self, bid):
        ref = self.bars[bid][4]
        pi, pf = self.pontas(bid)
        x = (pf - pi) / np.linalg.norm(pf - pi)
        r = ref - pi
        r = r - x * (r @ x)
        if np.linalg.norm(r) < 1e-9:
            raise ValueError(f"barra {bid}: ponto de referência na linha da barra")
        y = r / np.linalg.norm(r)
        z = np.cross(x, y)
        return np.array([x, y, z])

    def propriedades(self, bid):
        _ni, _nf, m, s, _r, extra = self.bars[bid]
        A, I2, I3, J, b, h, div = self.secs[s]
        A = A or b * h
        I2 = I2 or b * h ** 3 / 12
        I3 = I3 or h * b ** 3 / 12
        J = J or _j_retangulo(b, h) / (div if div > 0 else 1.0)
        if "inercias" in extra:            # só a flexão de I2 (a outra fica a do retângulo da seção RIGID)
            I2 = extra["inercias"][0]
            if self.fator_ligacao:
                J = self.fator_ligacao * extra["inercias"][0]
        E, G = self.mats[m]
        return E, G, A, I2, I3, J

    def local(self, bid, mult_axial=None, comprimento=None):
        E, G, A, I2, I3, J = self.propriedades(bid)
        pi, pf = self.pontas(bid)
        L = comprimento if comprimento is not None else float(np.linalg.norm(pf - pi))
        A = A * (mult_axial if mult_axial is not None else self.mult_axial)
        # y' para o ponto de referência; I2 na flexão no plano x–z' (giro em y'), I3 no plano x–y'
        Iy, Iz = (I2, I3) if not self.troca else (I3, I2)
        k = np.zeros((12, 12))
        ea = E * A / L
        k[0, 0] = k[6, 6] = ea
        k[0, 6] = k[6, 0] = -ea
        gj = G * J / L
        k[3, 3] = k[9, 9] = gj
        k[3, 9] = k[9, 3] = -gj
        As = A / (mult_axial if mult_axial is not None else self.mult_axial) / 1.2 if self.cortante else 0.0
        fz = 12 * E * Iz / (G * As * L * L) if As > 0 else 0.0
        fy = 12 * E * Iy / (G * As * L * L) if As > 0 else 0.0
        # flexão no plano x–y (giro em z): Iz (com a deformação por cortante, Timoshenko, quando ligada)
        a, b2 = 12 * E * Iz / L ** 3 / (1 + fz), 6 * E * Iz / L ** 2 / (1 + fz)
        c, d = (4 + fz) * E * Iz / L / (1 + fz), (2 - fz) * E * Iz / L / (1 + fz)
        for (i, j, v) in ((1, 1, a), (1, 5, b2), (1, 7, -a), (1, 11, b2), (5, 5, c), (5, 7, -b2), (5, 11, d),
                          (7, 7, a), (7, 11, -b2), (11, 11, c)):
            k[i, j] = k[j, i] = v
        # flexão no plano x–z (giro em y): Iy
        a, b2 = 12 * E * Iy / L ** 3 / (1 + fy), 6 * E * Iy / L ** 2 / (1 + fy)
        c, d = (4 + fy) * E * Iy / L / (1 + fy), (2 - fy) * E * Iy / L / (1 + fy)
        for (i, j, v) in ((2, 2, a), (2, 4, -b2), (2, 8, -a), (2, 10, -b2), (4, 4, c), (4, 8, b2), (4, 10, d),
                          (8, 8, a), (8, 10, b2), (10, 10, c)):
            k[i, j] = k[j, i] = v
        return k, L

    def T(self, bid):
        """Dos GL globais dos nós aos GL locais das pontas do trecho deformável (com os trechos rígidos)."""
        R = self.eixos(bid)
        T = np.zeros((12, 12))
        for q in range(4):
            T[3 * q:3 * q + 3, 3 * q:3 * q + 3] = R
        return T @ self._rigido(bid)

    def _rigido(self, bid):
        """u_ponta = u_nó + θ × e (e = excentricidade da ponta), em coordenadas globais."""
        extra = self.bars[bid][5]
        D = np.eye(12)
        for k, chave in ((0, "off_i"), (6, "off_f")):
            e = extra.get(chave)
            if e is not None and np.any(e):
                D[k:k + 3, k + 3:k + 6] = -np.array([[0, -e[2], e[1]], [e[2], 0, -e[0]], [-e[1], e[0], 0]])
        return D

    def _gl(self, bid):
        ni, nf = self.bars[bid][:2]
        a, b = 6 * self.ix[ni], 6 * self.ix[nf]
        return list(range(a, a + 6)) + list(range(b, b + 6))

    def _engaste(self, bid, cargas):
        """Forças de engastamento perfeito nos eixos GLOBAIS (12) das cargas da barra (tf, tf·m)."""
        pi, pf = self.pontas(bid)
        L = float(np.linalg.norm(pf - pi))
        R = self.eixos(bid)
        f = np.zeros(12)
        # posições do .POR medidas do NÓ inicial; o trecho deformável começa na excentricidade dele
        e_i = float(np.linalg.norm(self.bars[bid][5].get("off_i", np.zeros(3)))) if self.desconta_offset else 0.0
        if self.v26:
            return self._engaste_v26(bid, R, L, cargas)
        for tipo, v in cargas:
            if tipo in ("FUZLL", "FUXLL", "FUYLL"):
                q1, q2 = v[0], v[1]
                a0, a1 = (v[2], v[3]) if len(v) >= 4 and v[3] > v[2] else (0.0, L)
                eixo = {"FUZLL": 2, "FUXLL": 0, "FUYLL": 1}[tipo]
                # FUXLL: no eixo local x (a barra de pilar); FUZLL: z global
                n = 40
                for s in range(n):
                    u = (s + 0.5) / n
                    pos = min(max(a0 + u * (a1 - a0) - e_i, 0.0), L)
                    P = (q1 + (q2 - q1) * u) * (a1 - a0) / n
                    vet = R[0] * P if tipo == "FUXLL" else np.eye(3)[eixo] * P
                    f += self._pontual(bid, R, L, pos, vet, np.zeros(3))
            elif tipo in ("FCZLL", "FCXLL", "FCYLL"):
                vet = np.eye(3)[{"FCXLL": 0, "FCYLL": 1, "FCZLL": 2}[tipo]] * v[0]
                f += self._pontual(bid, R, L, min(max(v[2] - e_i, 0.0), L), vet, np.zeros(3))
            elif tipo in ("MCXLL", "MCYLL", "MCZLL"):
                k = {"MCXLL": 0, "MCYLL": 1, "MCZLL": 2}[tipo]
                mom = (R[k] if self.mc_local else np.eye(3)[k]) * v[0]
                f += self._pontual(bid, R, L, min(max(v[2] - e_i, 0.0), L), np.zeros(3), mom)
        return f

    def _engaste_v26(self, bid, R, L, cargas):
        f = np.zeros(12)
        for tipo, v in cargas:
            eixo = R["XYZ".index(tipo[2])]
            if tipo.startswith("FU"):
                a0, a1 = (v[2], L - v[3]) if len(v) >= 4 else (0.0, L)
                for x, w in zip(*np.polynomial.legendre.leggauss(4)):         # exata até o grau 7: a cúbica vezes a carga linear
                    u = (x + 1) / 2
                    f += self._pontual(bid, R, L, a0 + u * (a1 - a0), eixo * (v[0] + (v[1] - v[0]) * u) * (a1 - a0) * w / 2, np.zeros(3))
            elif tipo.startswith("FC"):
                f += self._pontual(bid, R, L, min(max(v[2], 0.0), L), eixo * v[0], np.zeros(3))
            elif tipo.startswith("MC"):
                f += self._pontual(bid, R, L, min(max(v[2], 0.0), L), np.zeros(3), eixo * v[0])
        return f

    def _pontual(self, bid, R, L, a, forca_g, mom_g):
        """Reações de engaste (globais, 12) de força e momento concentrados a distância a do início do trecho
        deformável; com a deformação por cortante, resolvidas na própria barra partida em a, com as duas pontas presas."""
        P = np.concatenate([R @ forca_g, R @ mom_g])          # locais
        r = np.zeros(12)
        if a <= 1e-9 or a >= L - 1e-9:
            k0 = 0 if a <= 1e-9 else 6
            r[k0:k0 + 6] = -P
        elif not self.cortante:                               # funções de forma da barra biengastada de EI constante
            x = a / L
            forma = np.array([1 - 3 * x * x + 2 * x ** 3, L * x * (1 - x) ** 2, 3 * x * x - 2 * x ** 3, L * x * x * (x - 1)])
            giro = np.array([6 * (x * x - x) / L, 1 - 4 * x + 3 * x * x, 6 * (x - x * x) / L, 3 * x * x - 2 * x])
            for k in (0, 3):
                r[[k, k + 6]] -= P[k] * np.array([1 - x, x])
            r[[1, 5, 7, 11]] -= P[1] * forma + P[5] * giro
            r[[2, 4, 8, 10]] -= (P[2] * forma - P[4] * giro) * np.array([1, -1, 1, -1])
        else:
            k1, _ = self.local(bid, comprimento=a)
            k2, _ = self.local(bid, comprimento=L - a)
            Kii = k1[6:, 6:] + k2[:6, :6]
            d = np.linalg.solve(Kii, P)
            r[:6] = k1[:6, 6:] @ d
            r[6:] = k2[6:, :6] @ d
        T = np.zeros((12, 12))
        for q in range(4):
            T[3 * q:3 * q + 3, 3 * q:3 * q + 3] = R
        return T.T @ r

    def resolver(self, caso: int, rigidez=None):
        """u (6 GL por nó) do caso (1-based). `rigidez`: {barra: fator sobre a matriz da barra}, para experimentos."""
        c = self.casos[caso - 1]
        cab = c["cabecalho"]
        mult = float(cab[6]) if len(cab) > 6 and float(cab[6]) > 0 and len(cab) <= 8 else 1.0
        F = np.zeros(self.n)
        for no, v in c["forcas"]:
            i = 6 * self.ix[no]
            F[i:i + 6] += v
        por_barra = {}
        for bid, tipo, v in c["carreg"]:
            por_barra.setdefault(bid, []).append((tipo, v))
        self._fe = {}
        for bid, cs in por_barra.items():
            fe = self._engaste(bid, cs)          # globais, nas pontas do trecho deformável
            self._fe[bid] = fe
            F[self._gl(bid)] -= self._rigido(bid).T @ fe
        rows, cols, vals = [], [], []
        self._kg = {}
        for bid in self.bars:
            pil = self._pilar(bid)
            k, _L = self.local(bid, mult_axial=mult if pil else 1.0)
            if rigidez and bid in rigidez:
                k = k * rigidez[bid]
            T = self.T(bid)
            kg = T.T @ k @ T
            self._kg[bid] = (k, T)
            g = self._gl(bid)
            for a in range(12):
                for b in range(12):
                    if kg[a, b]:
                        rows.append(g[a]); cols.append(g[b]); vals.append(kg[a, b])
        livres = np.ones(self.n, bool)
        for no, (flags, valores) in self.rest.items():
            i = 6 * self.ix[no]
            for g, fl in enumerate(flags):
                if fl == "R":
                    livres[i + g] = False
                elif fl == "E" and valores[g] > 0:
                    rows.append(i + g); cols.append(i + g); vals.append(valores[g])
        K = sp.csr_matrix((vals, (rows, cols)), shape=(self.n, self.n))
        idx = np.where(livres)[0]
        u = np.zeros(self.n)
        u[idx] = spl.spsolve(K[idx][:, idx].tocsc(), F[idx])
        return u

    def _pilar(self, bid):
        pi, pf = self.pontas(bid)
        d = pf - pi
        return abs(d[2]) > 0.5 * np.linalg.norm(d) and self.mats[self.bars[bid][2]][0] < 1e7

    def esforcos(self, u, bid):
        """(N, Vy, Vz, T, My, Mz) das duas pontas nos eixos locais, na convenção de forças sobre a barra."""
        k, T = self._kg[bid]
        f = k @ (T @ u[self._gl(bid)])
        if bid in self._fe:
            R = self.eixos(bid)
            Tl = np.zeros((12, 12))
            for q in range(4):
                Tl[3 * q:3 * q + 3, 3 * q:3 * q + 3] = R
            f = f + Tl @ self._fe[bid]
        return f


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("por")
    ap.add_argument("--caso", type=int, default=10)
    ap.add_argument("--conferir", help="FOR*.RSX do TQS: compara os esforços das pontas")
    ap.add_argument("--troca-eixos", action="store_true")
    ap.add_argument("--fator-ligacao", type=float, default=None, help="J da barra de ligação = f·I (experimento)")
    ap.add_argument("--barras", default="", help="barras para listar (vírgulas)")
    a = ap.parse_args()
    p = Portico(a.por, troca_eixos=a.troca_eixos)
    p.fator_ligacao = a.fator_ligacao
    u = p.resolver(a.caso)
    print(f"caso {a.caso}: {p.casos[a.caso - 1]['titulo']}")
    if a.conferir:
        from estructo.tqs import portico_rsx as pr
        rsx = pr.ler_rsx(a.conferir, len(p.bars))[a.caso - 1]
        piores = []
        for bid in p.bars:
            e = p.esforcos(u, bid)
            t = np.array(rsx[bid - 1])
            piores.append((float(np.max(np.abs(np.abs(e) - np.abs(t)))), bid))
        piores.sort(reverse=True)
        print("maior |diferença| de módulo (tf, tf·m):", [f"{d:.4f} b{b}" for d, b in piores[:8]])
    for b in (int(x) for x in a.barras.split(",") if x):
        print(b, np.round(p.esforcos(u, b), 3))
        if a.conferir:
            print("   TQS", np.round(rsx[b - 1], 3))


if __name__ == "__main__":
    main()
