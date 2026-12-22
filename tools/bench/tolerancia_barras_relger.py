"""Que grandeza o TQS usa para aceitar barras com área a menos no negativo, e em que faixa (VI.11c3e, D-2491, 22/12/2026).

Para cada negativo do RELGER.LST (sem AsL) tira o Md da As e do «CG» listados (d′ = máx(CG; piso da D-2437), como
`bitola_apoio_relger --codigo`) e monta as restrições da escolha do TQS:
  - ACEITO: o arranjo que o TQS listou (n φ);
  - RECUSADO: (n − 1) φ quando n − 1 ≥ 2 (vale com bitola livre ou imposta pelo apoio) e, nos negativos sem vão do outro
    lado do apoio (bitola livre), todas as linhas da tabela de arranjos (D-2435) antes da do TQS.
Cada grandeza de «falta» (área contra As do próprio CG, momento resistente contra Md, falta em cm²...) é calculada com a
As listada ± 0,005 (o RELGER arredonda a 2 casas: numa As de 2,5 cm² isso é ±0,2 % na falta). A grandeza explica o TQS
quando existe um limite t com todo aceito podendo ficar ≤ t e todo recusado podendo ficar > t: imprime a faixa de t
(maior falta mínima dos aceitos, menor falta máxima dos recusados) e os casos que a fecham.
`--sem` exclui negativos (obra/planta/viga/vão/lado, ex.: `geo/Piso 1/V4/2/dir`) que outra regra explica.
Uso: python tools/bench/tolerancia_barras_relger.py <pastas das obras TQS> [--sem ...] [--lista N]
Imprime só faixas e rótulos (dados da obra: não colar no repositório).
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

ARRED = 0.005                                          # meia unidade da 2.ª casa da As do RELGER


def _area(n: int, phi: float) -> float:
    return n * math.pi * (phi / 20.0) ** 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--sem", nargs="*", default=[])
    ap.add_argument("--lista", type=int, default=3)
    a = ap.parse_args(argv)
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas import flexao as fx
    par = replace(dm.ParametrosViga(fck=br.FCK, fyk=br.FYK), espacamentos_tqs_d=True)
    apoios: dict = {}
    for pasta in a.pastas:
        obra = os.path.basename(os.path.normpath(pasta))
        for arq in sorted(glob.glob(os.path.join(pasta, "**", "VIGAS", "RELGER.LST"), recursive=True)):
            planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
            for s in br.ler(arq):
                apoio = s[1] if s[5] == "dir" else s[1] - 1
                apoios.setdefault((obra, planta, s[0], apoio), []).append(s)
    sem = set(a.sem)
    cands = []                                   # (aceito, rótulo, {grandeza: (mín, máx)})
    for chave, ss in apoios.items():
        livre = len(ss) == 1
        for s in ss:
            viga, vao, bw, h, cob, lado, as_t, n, p, cg, pt = s
            if f"{chave[0]}/{chave[1]}/{viga}/{vao}/{lado}" in sem:
                continue
            piso = cob + max(pt, dm.ESTRIBO_MINIMO_CG_TQS) / 10.0 + 1.0
            linhas = [((n, p), True)] + ([((n - 1, p), False)] if n - 1 >= 2 else [])
            if livre:
                for row in dm.TABELA_BARRAS_TQS:
                    if row == (n, p):
                        break
                    if row != (n - 1, p):
                        linhas.append((row, False))
            for (nn, pp), ok in linhas:
                cgc = dm.cg_camadas_tqs(nn, pp, bw, cob, pt, par.brita_d, dm.ADICIONAL_SUPERIOR_TQS)
                dl = min(max(cgc, piso), 0.5 * h)
                ar = _area(nn, pp)
                vals: dict = {}
                for eps in (-ARRED, ARRED):
                    md = br._md(as_t + eps, bw, h - max(cg, piso))
                    as_c = fx.dimensionar_md(bw / 100.0, h / 100.0, dl / 100.0, par.fck, -md / 100.0, par.fyk,
                                             crit=par.crit).as_adotada
                    g = {"área / As do próprio CG": 1 - ar / as_c,
                         "MRd / Md (próprio CG)": 1 - br._md(ar, bw, h - dl) / md,
                         "falta em cm²": as_c - ar,
                         "falta / área de uma barra": (as_c - ar) / _area(1, pp)}
                    for k, v in g.items():
                        vals.setdefault(k, []).append(v)
                rot = (f"{chave[0][-12:]:12s} {chave[1]:10s} {viga:5s} v{vao} {lado} As {as_t:5.2f} "
                       f"TQS {n}φ{p:g} | {nn}φ{pp:g}")
                cands.append((ok, rot, {k: (min(v), max(v)) for k, v in vals.items()}))
    print(f"{sum(c[0] for c in cands)} aceitos, {sum(not c[0] for c in cands)} recusados")
    for nome in cands[0][2]:
        aceitos = sorted((c[2][nome][0], c[1]) for c in cands if c[0])
        recus = sorted((c[2][nome][1], c[1]) for c in cands if not c[0])
        lo, hi = aceitos[-1][0], recus[0][0]
        print(f"{nome:28s} t entre {lo:8.4f} e {hi:8.4f}  {'EXPLICA' if lo < hi else 'não explica'}")
        for v, r in aceitos[-a.lista:]:
            print(f"    aceito,   falta mínima {v:8.4f} {r}")
        for v, r in recus[:a.lista]:
            print(f"    recusado, falta máxima {v:8.4f} {r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
