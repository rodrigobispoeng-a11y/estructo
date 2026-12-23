"""Aço necessário de uma seção de pilar com os esforços e as barras da LISPIL do TQS, pela conta de seção do Estructo
(VI.11d3c17): separa a diferença de esforços da diferença da conta da seção, sem processar o edifício.

Uso (na pasta do repositório; cm, mm, tf e tf·cm; nx barras em cada face paralela a x, ny em cada face paralela a y):
    python tools/bench/as_secao_pilar_tqs.py --fck 40 --secao 30x50 --barras 3,5,16 --estribo 6.3 --esforcos 207.3,-3071.6,293.6
Mx é o momento que flete na altura (2.º lado da seção). Imprime o As com e sem o desconto do concreto no lugar das barras.
"""
from __future__ import annotations

import argparse
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TF = 9.80665


def as_necessario(fck: float, b: float, h: float, nx: int, ny: int, phi: float, estribo: float, n: float, mx: float, my: float,
                  cobrimento: float = 3.0, desconto: bool = True) -> float | None:
    """As (cm²) com fck e CA-50 em kgf/cm² (D-2431); None se nem com 50 mm passa."""
    import numpy as np

    from estructo.concreto.secao.geometria import SecaoConcreto
    from estructo.concreto.secao.materiais import Aco, Concreto
    from estructo.pilares.arranjos import ArranjoRetangular
    from estructo.pilares.as_necessario import _passa, secao_escalada
    barras = ArranjoRetangular(nx, ny, phi).barras(b / 100.0, h / 100.0, cobrimento=cobrimento / 100.0, estribo_mm=estribo,
                                                   aco=Aco(fyk=490.3325))
    x, y = b / 200.0, h / 200.0
    sec = SecaoConcreto(concreto=Concreto(fck=fck * 0.980665), contornos=[np.array([[-x, -y], [x, -y], [x, y], [-x, y]])],
                        barras=barras, descontar_concreto_nas_barras=desconto)
    q = [SimpleNamespace(combinacao="", estacao="", n=n * TF, mx=mx * TF / 100.0, my=my * TF / 100.0)]
    lo, hi = (5.05 / phi) ** 2, (49.9 / phi) ** 2
    if not _passa(secao_escalada(sec, hi), q):
        return None
    while hi - lo > 5e-4 * hi:
        m = 0.5 * (lo + hi)
        lo, hi = (lo, m) if _passa(secao_escalada(sec, m), q) else (m, hi)
    return hi * sec.area_aco * 1e4


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fck", type=float, required=True)
    ap.add_argument("--secao", required=True)
    ap.add_argument("--barras", required=True)
    ap.add_argument("--estribo", type=float, default=6.3)
    ap.add_argument("--esforcos", required=True)
    ap.add_argument("--cobrimento", type=float, default=3.0)
    a = ap.parse_args()
    b, h = map(float, a.secao.split("x"))
    nx, ny, phi = a.barras.split(",")
    n, mx, my = map(float, a.esforcos.split(","))
    for desc in (True, False):
        r = as_necessario(a.fck, b, h, int(nx), int(ny), float(phi), a.estribo, n, mx, my, a.cobrimento, desc)
        print("com desconto do concreto nas barras" if desc else "sem desconto", "—" if r is None else f"{r:.2f} cm²")


if __name__ == "__main__":
    main()
