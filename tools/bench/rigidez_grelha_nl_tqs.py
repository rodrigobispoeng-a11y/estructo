"""VI.11e4 (D-2630): a rigidez de cada barra em cada incremento da grelha não linear do TQS (FOR<nnnn>N.R<cc>), comparada com a
fórmula do Estructo (`els_grelha.propriedades_tqs` e `rigidez_tqs`) nos momentos e no aço do próprio TQS. Não monta a grelha
do Estructo: confere só o método, por tipo de seção (viga, laje, nervura) e sinal do momento.

A rigidez sai de ∫ΔM dx = EI·Δθ no incremento, com α dividindo o E (formato em docs/inventario/TQS-GRELHA-NL.md).

Uso (na pasta do repositório, segundos): python -m tools.bench.rigidez_grelha_nl_tqs PASTA/FOR0004N [--combinacao R02] [--detalhe SEÇÃO]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from estructo.analitico import els_grelha as eg
from estructo.normas import materiais_6118 as m6118
from estructo.tqs import texto_de_bytes
from estructo.vigas import flexao as fx

INCREMENTOS = 12
ALFAS = [2.5] * 5 + [2.3] * 5 + [1.0] * 2           # PSI1 e PSI2 com NINC1 = NINC2 = 5 (GRELHANL.DAT de fábrica)
TF = 10.0                                            # a grelha não linear do TQS usa 1 tf = 10 kN (D-2603)


class Incrementos:
    """Nós, barras, seções e aço do .GRE e os acumulados de cada incremento do .R<cc>."""

    def __init__(self, base: Path, combinacao: str):
        linhas = texto_de_bytes(base.with_suffix(".GRE").read_bytes()).splitlines()

        def bloco(nome):
            k = next(i for i, t in enumerate(linhas) if t.startswith(nome))
            return [t.split() for t in linhas[k + 1:k + 1 + int(linhas[k].split()[1])]]
        self.nos = np.array([[float(x) for x in v[1:3]] for v in bloco("NOS")])
        self.secoes = {v[0]: v for v in bloco("SECOES")}
        self.barras = bloco("BARRAS")
        n, b, a = len(self.nos), len(self.barras), len(bloco("RESTRICOES"))
        self.modulo = float(bloco("MATERIAIS")[0][3])
        self.i = np.array([int(v[1]) - 1 for v in self.barras])
        self.f = np.array([int(v[2]) - 1 for v in self.barras])
        self.cima, self.baixo = (np.array([float(v[k]) if len(v) >= 8 else 0.0 for v in self.barras]) for k in (-2, -1))
        d = np.fromfile(base.with_suffix("." + combinacao))
        inicio, passo = 9 * n + 27 * b + 9 * a + 9, 9 * n + 18 * b + 9 * a
        self.nos_k, self.barras_k = [], []
        for k in range(INCREMENTOS):
            x = d[inicio + k * passo:inicio + (k + 1) * passo]
            self.nos_k.append(x[:9 * n].reshape(n, 9)[:, :3])
            self.barras_k.append(x[9 * n:9 * n + 9 * b].reshape(b, 9)[:, :6])
        v = self.nos[self.f] - self.nos[self.i]
        self.comprimento = np.hypot(*v.T)
        self.direcao = v / np.maximum(self.comprimento, 1e-9)[:, None]

    def inercia(self, k: int):
        """(inércia efetiva em cm⁴, |ΔM_i + ΔM_f| em tf·m) de cada barra no incremento `k` (a partir de 0)."""
        du = self.nos_k[k] - (self.nos_k[k - 1] if k else 0.0)
        de = self.barras_k[k] - (self.barras_k[k - 1] if k else 0.0)

        def giro(n):
            return -du[n, 0] * self.direcao[:, 1] + du[n, 1] * self.direcao[:, 0]
        area = (de[:, 1] - de[:, 4]) / 2.0 * self.comprimento + (de[:, 2] + de[:, 5]) * self.comprimento ** 2 / 12.0
        with np.errstate(divide="ignore", invalid="ignore"):
            i = -area / (giro(self.f) - giro(self.i)) * ALFAS[k] / self.modulo * 1.0e8
        return i, np.abs(de[:, 1] - de[:, 4])


def comparar(g: Incrementos, fck: float, minimo: float = 2.0e-3):
    """[(seção, forma, positivo, incremento, barra, I/I1 do TQS, I/I1 da fórmula, Ma/Mr)], a partir do 2º incremento."""
    ae = m6118.ES_ACO_PASSIVO * 100.0 / g.modulo                    # MPa → tf/m² com 1 tf = 10 kN
    fct = m6118.resistencia_tracao_media(fck, "NBR 6118:2023")
    prop, saida = {}, []
    for k in range(1, INCREMENTOS):
        inercias, dm = g.inercia(k)
        antes = g.barras_k[k - 1]
        for b, v in enumerate(g.barras):
            if len(v) < 8 or dm[b] < minimo or not np.isfinite(inercias[b]) or float(g.secoes[v[5]][4]) >= 1.0:
                continue
            mi, mf = antes[b, 1], -antes[b, 4]
            m = mi if abs(mi) >= abs(mf) else mf
            q = g.secoes[v[5]]
            h, bw, _, bf, hf = (100.0 * float(x) for x in q[4:9])
            if (b, m > 0) not in prop:
                t, c = (g.baixo[b], g.cima[b]) if m > 0 else (g.cima[b], g.baixo[b])
                prop[b, m > 0] = eg.propriedades_tqs(fx.Secao(bw, h, bf or bw, hf), bool(m > 0), ae, t, c, 4.0 if q[-1] == "1" else 2.5, fct)
            i1, mr, i2 = prop[b, m > 0]
            ma = abs(m) * TF * 100.0
            saida.append((v[5], "T" if bf else "retangular", bool(m > 0), k + 1, b + 1, inercias[b] / i1,
                          eg.rigidez_tqs(i1, mr, i2, ma) / i1, ma / mr))
    return saida


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", type=Path, help="caminho do FOR<nnnn>N, sem a extensão")
    ap.add_argument("--combinacao", default="R02")
    ap.add_argument("--fck", type=float, default=30.0)
    ap.add_argument("--detalhe", default="", help="seção do .GRE: lista as barras fissuradas dela")
    a = ap.parse_args(argv)
    pares = comparar(Incrementos(a.base, a.combinacao), a.fck)
    grupos = defaultdict(list)
    for p in pares:
        grupos[p[0], p[1], "positivo" if p[2] else "negativo", "fissurada" if p[7] > 1.0 else "íntegra"].append(p)
        if p[0] == a.detalhe and p[7] > 1.0:
            print(f"  barra {p[4]} incremento {p[3]}: I/I1 {p[5]:.4f} no TQS, {p[6]:.4f} pela fórmula; Ma/Mr {p[7]:.3f}")
    for chave, l in sorted(grupos.items()):
        d = np.abs([p[5] - p[6] for p in l])
        print(f"seção {' '.join(chave)}: {len(l)} pares; diferença mediana {np.median(d):.4f}, 90 % até {np.percentile(d, 90):.4f}, "
              f"maior {d.max():.4f}; Ma/Mr até {max(p[7] for p in l):.2f}")


if __name__ == "__main__":
    main()
