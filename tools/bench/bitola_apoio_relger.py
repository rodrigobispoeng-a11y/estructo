"""Bitola do negativo dos dois lados do apoio: RELGER do TQS × regras de escolha (VI.11c2z, D-2436, 22/12/2026).

Para cada apoio com vão dos dois lados (negativos «esq» e «dir» do RELGER.LST, sem AsL), tira o Md do As e do «CG»
listados (`barras_arranjo_relger._md`), refaz a escolha das barras do arranjo da altura útil com a tabela de arranjos do
TQS (D-2435) e conta quantos lados saem com as barras e o As do TQS (a 1 %), sem unificar e unificando a bitola do apoio
por várias regras:
  - «max»: a maior das bitolas que cada lado escolhe sozinho (critério `vigas_d_bitola_unica_apoio`);
  - «min»: a menor; «menor_area»: a que dá a menor área somada com a bitola imposta aos dois lados.
`--passadas N`: no máximo N escolhas de barras por seção (o código refaz até parar, como N grande).
Uso: python tools/bench/bitola_apoio_relger.py <pastas das obras TQS> [--tol 0.025 0.03] [--passadas 10] [--lista max]
Imprime só contagens e, com --lista, os lados que não batem (dados da obra: não colar no repositório).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import barras_arranjo_relger as br                     # noqa: E402

REGRAS = ("sem", "max", "min", "menor_area")


def _area(n: int, phi: float) -> float:
    return n * math.pi * (phi / 20.0) ** 2


def _escolhe(as_cm2: float, tol: float, phi: float | None, dm) -> tuple[int, float]:
    alvo = (1.0 - tol) * as_cm2 - 1e-9
    if phi:
        return max(2, math.ceil(alvo / _area(1, phi))), phi
    for n, p in dm.TABELA_BARRAS_TQS:
        if _area(n, p) >= alvo:
            return n, p
    return dm.TABELA_BARRAS_TQS[-1]


def _itera(sec, tol, phi, passadas, dm, fx, par):
    """(barras, As) de um lado: Md fixo, d′ inicial c + φt + 0,8 cm, escolhe e refaz até o d′ parar ou voltar."""
    viga, vao, bw, h, cob, lado, as_t, n, p, cg, pt = sec
    md = -br._md(as_t, bw, h - cg) / 100.0
    cg0 = cob + pt / 10.0 + 0.8
    atual, vistos, esc = cg0, [], None
    for _ in range(passadas):
        a = fx.dimensionar_md(bw / 100.0, h / 100.0, atual / 100.0, par.fck, md, par.fyk, crit=par.crit).as_adotada
        esc = _escolhe(a, tol, phi, dm)
        if esc in vistos:
            return esc, a
        vistos.append(esc)
        novo = max(dm.cg_camadas_tqs(esc[0], esc[1], bw, cob, pt, par.brita_d, dm.ADICIONAL_SUPERIOR_TQS), cg0)
        if abs(novo - atual) < 1e-6:
            return esc, a
        atual = novo
    a = fx.dimensionar_md(bw / 100.0, h / 100.0, atual / 100.0, par.fck, md, par.fyk, crit=par.crit).as_adotada
    return esc, a


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--tol", type=float, nargs="*", default=[0.025, 0.03])
    ap.add_argument("--passadas", type=int, default=10)
    ap.add_argument("--lista", choices=REGRAS, default=None)
    a = ap.parse_args(argv)
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas import flexao as fx
    par = replace(dm.ParametrosViga(fck=br.FCK, fyk=br.FYK), espacamentos_tqs_d=True)
    apoios: dict = {}
    for pasta in a.pastas:
        for arq in sorted(glob.glob(os.path.join(pasta, "**", "VIGAS", "RELGER.LST"), recursive=True)):
            planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
            for s in br.ler(arq):
                apoio = s[1] if s[5] == "dir" else s[1] - 1
                apoios.setdefault((pasta, planta, s[0], apoio), []).append(s)
    print(f"{sum(len(v) for v in apoios.values())} negativos, {sum(len(v) > 1 for v in apoios.values())} apoios com "
          "dois lados")
    for regra in REGRAS:
        linha = []
        for tol in a.tol:
            barras = as_ok = 0
            for chave, ss in apoios.items():
                res = [_itera(s, tol, None, a.passadas, dm, fx, par) for s in ss]
                cands = sorted({e[1] for e, _ in res})
                if regra != "sem" and len(ss) > 1 and len(cands) > 1:
                    forc = {p: [_itera(s, tol, p, a.passadas, dm, fx, par) for s in ss] for p in cands}
                    if regra == "max":
                        phi = cands[-1]
                    elif regra == "min":
                        phi = cands[0]
                    else:
                        phi = min(cands, key=lambda p: (sum(_area(*e) for e, _ in forc[p]), p))
                    res = forc[phi]
                for s, (e, as_e) in zip(ss, res):
                    igual, perto = e == (s[7], s[8]), abs(as_e - s[6]) <= 0.01 * s[6]
                    barras += igual
                    as_ok += perto
                    if a.lista == regra and abs(tol - a.tol[0]) < 1e-12 and not (igual and perto):
                        print(f"  {chave[1]:10s} {s[0]:5s} v{s[1]} {s[5]} As {s[6]:5.2f} TQS {s[7]}φ{s[8]:g} | "
                              f"{e[0]}φ{e[1]:g} As {as_e:5.2f}")
            linha.append(f"tol {tol:5.3f}: barras {barras}, As a 1 % {as_ok}")
        print(f"{regra:11s} " + "; ".join(linha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
