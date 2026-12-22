"""Bitola do negativo dos dois lados do apoio: RELGER do TQS × regras de escolha (VI.11c2z, D-2436, 22/12/2026).

Para cada apoio com vão dos dois lados (negativos «esq» e «dir» do RELGER.LST, sem AsL), tira o Md do As e do «CG»
listados (`barras_arranjo_relger._md`), refaz a escolha das barras do arranjo da altura útil com a tabela de arranjos do
TQS (D-2435) e conta quantos lados saem com as barras e o As do TQS (a 1 %), sem unificar e unificando a bitola do apoio
por várias regras:
  - «max»: a maior das bitolas que cada lado escolhe sozinho (critério `vigas_d_bitola_unica_apoio`);
  - «min»: a menor; «menor_area»: a que dá a menor área somada com a bitola imposta aos dois lados.
`--passadas N`: no máximo N escolhas de barras por seção (o código refaz até parar, como N grande).
`--codigo` (VI.11c3d, D-2490): pelo próprio `dimensionamento` (escolha direta da D-2490 e d′ mínimo da D-2437 ligados,
Md com o d′ = máx(CG; piso) do RELGER), sem e com a bitola do apoio, nas tolerâncias pedidas.
Uso: python tools/bench/bitola_apoio_relger.py <pastas das obras TQS> [--tol 0.025 0.03] [--passadas 10] [--lista max]
     [--codigo]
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
    ap.add_argument("--codigo", action="store_true")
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
    if a.codigo:
        return _pelo_codigo(apoios, a, dm, par)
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


def _pelo_codigo(apoios, a, dm, par) -> int:
    """Barras e As de cada negativo pelo `dimensionamento` (D-2490 + D-2437), com e sem a bitola do apoio (D-2436)."""
    par = replace(par, tabela_barras_d=dm.TABELA_BARRAS_TQS, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0),
                  cg_minimo_d=0.01, escolha_direta_d=True)
    for unica in (False, True):
        for tol in a.tol:
            barras = as_ok = 0
            for chave, ss in apoios.items():
                pars, mds = [], []
                for s in ss:
                    viga, vao, bw, h, cob, lado, as_t, n, p, cg, pt = s
                    q = replace(par, cobrimento=cob / 100.0, phi_estribo=pt, tolerancia_barras_d=tol)
                    piso = cob + max(pt, dm.ESTRIBO_MINIMO_CG_TQS) / 10.0 + 1.0
                    pars.append(q)
                    mds.append(-br._md(as_t, bw, h - max(cg, piso)) / 100.0)
                escs = [dm._escolha_direta(s[2] / 100.0, s[3] / 100.0, q.d_linha, m, q, None, None, q.crit, None)
                        for s, q, m in zip(ss, pars, mds)]
                if unica and len(ss) > 1 and all(e is not None for e in escs) and len({e[1][1] for e in escs}) > 1:
                    phi = max(e[1][1] for e in escs)
                    escs = [dm._escolha_direta(s[2] / 100.0, s[3] / 100.0, q.d_linha, m, replace(q, bitola_d=phi),
                                               None, None, q.crit, None) for s, q, m in zip(ss, pars, mds)]
                for s, e in zip(ss, escs):
                    if e is None:
                        continue
                    igual, perto = e[1] == (s[7], s[8]), abs(e[0].as_adotada - s[6]) <= 0.01 * s[6]
                    barras += igual
                    as_ok += perto
                    if a.lista and unica and abs(tol - a.tol[0]) < 1e-12 and not (igual and perto):
                        print(f"  {chave[1]:10s} {s[0]:5s} v{s[1]} {s[5]} As {s[6]:5.2f} TQS {s[7]}φ{s[8]:g} | "
                              f"{e[1][0]}φ{e[1][1]:g} As {e[0].as_adotada:5.2f}")
            print(f"{'bitola do apoio' if unica else 'cada lado'} tol {tol:5.3f}: barras {barras}, As a 1 % {as_ok}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
