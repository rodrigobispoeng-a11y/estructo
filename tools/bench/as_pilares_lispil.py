"""As necessário dos pilares retangulares de uma pasta do TQS, refeito pela conta de seção do Estructo com os esforços da
LISPESP e os arranjos da LISPIL (VI.11d2s9, D-2626). Compara só a conta da seção, sem processar o edifício.

Uso (na pasta do repositório; cobrimento de 3 cm, o dos modelos-padrão):
    python tools/bench/as_pilares_lispil.py --fck 40 PASTA_TQS [--divisoes 0,16,20,25] [--processos 4] [--linhas]
Só entram os arranjos acima da armadura mínima. Imprime, por malha (0 = limite na borda da seção), a mediana, a média, o
desvio e os extremos de Estructo/TQS − 1 (%).
"""
from __future__ import annotations

import argparse
import os
import re
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TF = 9.80665
_ARRANJO = re.compile(r"\s(\d+\.\d)\s+(\d+\.\d)\s+(\d+)\s+(\d+)\s+(\d+)\s+\d+\.\d\d\s+\d+\.\d\s+(\d+\.\d+)\s*\|")
_LANCE = re.compile(r"\|L\.\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s")
_ESFORCO = re.compile(r"\|L\s*(\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+\|")
_PILAR = re.compile(r"\s*PILAR:(\S+)")


def ler(pasta: str) -> dict:
    """{(pilar, lance): {"b", "h" (cm), "arranjos": [(φ, φt, Nb, NbH, NbB, As nec.)], "esforcos": {(N, Mx, My)}}}."""
    lances: dict = {}
    pilar, antes, atual = None, [], None
    with open(os.path.join(pasta, "PILAR", "LISPIL.LST"), encoding="cp850", errors="replace") as f:
        for linha in f:
            if m := _PILAR.match(linha):
                pilar, antes, atual = m.group(1), [], None
            if pilar is None or not linha.startswith("|"):
                continue
            if "VALORES" in linha:                      # fim do quadro do lance
                antes, atual = [], None
            if m := _LANCE.match(linha):                # a bitola menor pode vir na linha antes da do lance
                atual = {"b": float(m.group(2)), "h": float(m.group(3)), "arranjos": antes, "esforcos": set()}
                lances[(pilar, int(m.group(1)))] = atual
            if m := _ARRANJO.search(linha):
                g = m.groups()
                arr = (float(g[0]), float(g[1]), int(g[2]), int(g[3]), int(g[4]), float(g[5]))
                (antes if atual is None else atual["arranjos"]).append(arr)
    with open(os.path.join(pasta, "PILAR", "LISPESP.LST"), encoding="cp850", errors="replace") as f:
        for linha in f:
            if m := _PILAR.match(linha):
                pilar = m.group(1)
            elif (m := _ESFORCO.match(linha)) and (pilar, int(m.group(1))) in lances:
                lances[(pilar, int(m.group(1)))]["esforcos"].add(tuple(map(float, m.groups()[1:])))
    return lances


def as_necessario(caso, divisoes: int, fck: float) -> float | None:
    """cm², com fck e CA-50 em kgf/cm² (D-2431) e, com malha, Es = 2100 tf/cm²; None fora da busca (φ de 3 a 50 mm)."""
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares.arranjos import ArranjoRetangular
    from estructo.pilares.as_necessario import _passa, secao_escalada
    from estructo.pilares.opcoes import OpcoesPilar
    _, b, h, (phi, phi_t, _nb, nbh, nbb, _as), esforcos = caso
    o = OpcoesPilar(materiais_kgf_tqs=True, secao_malha_tqs=divisoes > 0)
    # faces de lado H paralelas a x na seção quadrada (D-2456); na retangular, H em x com a flexão Mx na largura B
    bx, hy = (h / 100.0, b / 100.0)
    barras = ArranjoRetangular(nbh, nbb + 2, phi).barras(bx, hy, cobrimento=0.03, estribo_mm=phi_t, aco=o.aco_calculo())
    sec = SecaoConcreto.retangular(Concreto(o.fck_calculo(fck)), bx, hy, barras, divisoes_malha=divisoes)
    q = [SimpleNamespace(combinacao="", estacao="", n=n * TF, mx=mx * TF / 100.0, my=my * TF / 100.0) for n, mx, my in esforcos]
    lo, hi = (3.05 / phi) ** 2, (49.9 / phi) ** 2
    if not _passa(secao_escalada(sec, hi), q):
        return None
    while hi - lo > 1e-3 * hi:
        f = 0.5 * (lo + hi)
        lo, hi = (lo, f) if _passa(secao_escalada(sec, f), q) else (f, hi)
    return hi * sec.area_aco * 1e4


def _todas(caso, divisoes, fck):
    return [as_necessario(caso, n, fck) for n in divisoes]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--fck", type=float, required=True)
    ap.add_argument("--divisoes", default="0,20")
    ap.add_argument("--processos", type=int, default=4)
    ap.add_argument("--linhas", action="store_true")
    a = ap.parse_args()
    divisoes = [int(x) for x in a.divisoes.split(",")]
    casos = []
    for chave, d in ler(a.pasta).items():
        if not d["esforcos"]:
            continue
        minimo = max(0.004 * d["b"] * d["h"], 0.15 * max(e[0] for e in d["esforcos"]) * 1.15 / 5.0)
        casos += [(chave, d["b"], d["h"], arr, sorted(d["esforcos"])) for arr in d["arranjos"] if arr[5] > 1.02 * minimo]
    with ProcessPoolExecutor(a.processos) as pool:
        valores = list(pool.map(partial(_todas, divisoes=divisoes, fck=a.fck), casos))
    difs = []
    for caso, vs in zip(casos, valores):
        if None in vs:
            print(f"{caso[0][0]} L{caso[0][1]}: não passa nem com ø50")
            continue
        d = [100.0 * (v / caso[3][5] - 1.0) for v in vs]
        difs.append(d)
        if a.linhas:
            (p, k), b, h, arr, _ = caso
            print(f"{p} L{k} {b:.0f}×{h:.0f} {arr[2]} ø{arr[0]:g}: TQS {arr[5]:.2f}; "
                  + "; ".join(f"n {n} {v:.2f} ({x:+.1f} %)" for n, v, x in zip(divisoes, vs, d)))
    print(f"{len(difs)} arranjos acima da mínima")
    for i, n in enumerate(divisoes):
        x = [d[i] for d in difs]
        if x:
            print(f"malha {n:3d}: mediana {statistics.median(x):+.2f} média {statistics.fmean(x):+.2f} desvio "
                  f"{statistics.pstdev(x):.2f} de {min(x):+.1f} a {max(x):+.1f} %")


if __name__ == "__main__":
    main()
