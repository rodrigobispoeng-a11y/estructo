"""Envoltória dos 13 pontos de um vão de viga do TQS refeita a partir do pórtico (D-2410, 20/12/2026).

Monta o momento de cada combinação ELU do pórtico do TQS barra a barra (pontas do ``ESPACIAL/FOR<nnnn>.RSX`` e
cargas FUZLL/FCZLL/MCYLL do ``.POR``; as combinações 13+ já estão no RSX, pesos em ``COMBIN``) e compara o MMX/MMN do
TEV da planta com três leituras: no ponto, na janela de três seções (vão de eixo a eixo em 24 partes, o ponto e as
meias-partes vizinhas, a regra do TQS) e o extremo contínuo da janela. Sem Qt e sem o Estructo: só os arquivos do TQS.

Uso (dados da obra fora do repositório):
    python tools/bench/envoltoria_tev_rsx.py <pasta TQS> "<planta>/VIGAS/PRJ-nnnn.TEV" <viga (1 = a 1ª do TEV)> \
        <vão> <barras do vão em ordem, separadas por vírgula> [--combinacoes 13-22,26-35]
Ex.: obra-padrão, Transição V5 vão 3 (barra 65): ... "Transição/VIGAS/PRJ-0003.TEV" 5 3 65
"""
from __future__ import annotations

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from estructo.tqs import portico_rsx as pr  # noqa: E402


def _faixas(texto: str) -> list[int]:
    out = []
    for p in texto.split(","):
        a, _, b = p.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def ler_tev(caminho: str) -> list[list[dict[str, list[float]]]]:
    vigas, cur, chave = [], None, None
    for ln in open(caminho, encoding="latin-1").read().splitlines():
        s = ln.split()
        if not s or ln.startswith("$"):
            continue
        if s[0] == "V0":
            cur = []
            vigas.append(cur)
            continue
        if cur is None:
            continue
        if s[0] == "VAO":
            cur.append({})
            continue
        if s[0] in ("RMX", "RMN"):
            chave = None
            continue
        if s[0] in ("MMX", "MMN", "CMX", "CMN", "TMX", "TMN", "NMX", "NMN") and cur:
            chave, s = s[0], s[1:]
            cur[-1][chave] = []
        if chave and cur:
            cur[-1][chave] += [float(x) for x in s if x != "-"]
    return vigas


class Portico:
    def __init__(self, pasta: str):
        f_por, f_rsx, _ = pr.arquivos(pasta)
        self.txt = f_por.read_bytes().decode("latin-1").splitlines()
        self.por = pr.ler_por(f_por.read_bytes())
        self.rs = pr.ler_rsx(f_rsx, len(self.por.barras))
        self.ini = [k for k, ln in enumerate(self.txt) if ln.split()[:1] == ["CASO"]]
        self.comb: dict[int, list[tuple[int, float]]] = {}
        for k, ln in enumerate(self.txt):
            t = ln.split()
            if t[:1] == ["COMBIN"]:
                n = int(self.txt[k + 1].split()[0])
                self.comb[int(t[1])] = [(int(self.txt[k + 2 + m].split()[0]), float(self.txt[k + 2 + m].split()[1]))
                                        for m in range(n)]
        self._cargas: dict[tuple[int, int], list] = {}

    def comprimento(self, b: int) -> float:
        i, j = self.por.barras[b]
        return math.dist(self.por.nos[i], self.por.nos[j])

    def cargas(self, caso: int, b: int) -> list:
        if (caso, b) not in self._cargas:
            a = self.ini[caso - 1]
            z = self.ini[caso] if caso < len(self.ini) else len(self.txt)
            self._cargas[(caso, b)] = [(p[1], [float(v) for v in p[2:]]) for p in (ln.split() for ln in self.txt[a:z])
                                       if len(p) >= 4 and p[0].isdigit() and int(p[0]) == b
                                       and p[1] in ("FUZLL", "FCZLL", "MCYLL")]
        return self._cargas[(caso, b)]

    def momento(self, caso: int, b: int, x: float) -> float:
        """Momento da barra a x do nó inicial (tf·m, tração embaixo +): M = Mi + Vi·x + cargas à esquerda."""
        if caso in self.comb:
            return sum(f * self.momento(s, b, x) for s, f in self.comb[caso])
        r = self.rs[caso - 1][b - 1]
        m = r[4] + r[2] * x
        for tipo, v in self.cargas(caso, b):
            if tipo == "FUZLL":
                q1, q2 = v[0], v[1]
                a, z = (v[2], v[3]) if len(v) >= 4 else (0.0, 0.0)
                if z <= a:
                    a, z = 0.0, self.comprimento(b)
                n = 200
                for s in range(n):
                    u = (s + 0.5) / n
                    xx = a + u * (z - a)
                    if xx < x:
                        m += (q1 + (q2 - q1) * u) * (z - a) / n * (x - xx)
            elif tipo == "FCZLL" and v[2] < x:
                m += v[0] * (x - v[2])
            elif tipo == "MCYLL" and v[2] < x:
                m += v[0]
        return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("tev")
    ap.add_argument("viga", type=int)
    ap.add_argument("vao", type=int)
    ap.add_argument("barras")
    ap.add_argument("--combinacoes", default="13-22,26-35")
    a = ap.parse_args()
    p = Portico(a.pasta)
    combs = _faixas(a.combinacoes)
    barras = [int(b) for b in a.barras.split(",")]
    trechos, x0 = [], 0.0
    for b in barras:
        trechos.append((b, x0))
        x0 += p.comprimento(b)
    L = x0

    def env(x: float) -> tuple[float, float]:
        b, o = next((b, o) for b, o in reversed(trechos) if x >= o - 1e-9)
        v = [p.momento(c, b, x - o) for c in combs]
        return max(v), min(v)

    tev = ler_tev(os.path.join(a.pasta, a.tev))[a.viga - 1][a.vao - 1]
    h = L / 24
    sec = [env(i * h) for i in range(25)]
    fino = [env(L * i / 240) for i in range(241)]
    pior = {"ponto": 0.0, "3 seções": 0.0, "contínuo": 0.0}
    print(f"vão de {L:.3f} m; tf·m; TEV × ponto | 3 seções | contínuo")
    for k in range(13):
        viz = [i for i in (2 * k - 1, 2 * k, 2 * k + 1) if 0 <= i < 25]
        lo, hi = max(0.0, (k - 0.5) * L / 12), min(L, (k + 0.5) * L / 12)
        cont = [e for i, e in enumerate(fino) if lo - 1e-9 <= L * i / 240 <= hi + 1e-9]
        lei = {"ponto": sec[2 * k], "3 seções": (max(sec[i][0] for i in viz), min(sec[i][1] for i in viz)),
               "contínuo": (max(e[0] for e in cont), min(e[1] for e in cont))}
        for nome, (mx, mn) in lei.items():
            pior[nome] = max(pior[nome], abs(mx - tev["MMX"][k]), abs(mn - tev["MMN"][k]))
        print(f"{k:2d} MMX {tev['MMX'][k]:8.3f} × {lei['ponto'][0]:8.3f} {lei['3 seções'][0]:8.3f} "
              f"{lei['contínuo'][0]:8.3f} | MMN {tev['MMN'][k]:8.3f} × {lei['ponto'][1]:8.3f} "
              f"{lei['3 seções'][1]:8.3f} {lei['contínuo'][1]:8.3f}")
    print("maior diferença (tf·m):", {k: round(v, 4) for k, v in pior.items()})


if __name__ == "__main__":
    main()
