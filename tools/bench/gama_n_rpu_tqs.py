"""γn das RPUs sobre laje em balanço × TQS (D-4173): a passiva de cada RPU com o γn, sem ele e a do TQS (RPU-<nnnn>.DAT, vetores 22 e 23),
ponto a ponto. Só lê a pasta do TQS.

    python tools/bench/gama_n_rpu_tqs.py <pasta do edifício no TQS> --planta 02-01_PAV-LAZER [--rpus 10 13]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]


def main(argv=None) -> int:
    import protendidas_rpu_tqs as base

    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import hiperestatico as hp
    from estructo.tqs import rpu_dat as rd
    from estructo.vigas import processamento as vpr
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta")
    ap.add_argument("--planta", required=True)
    ap.add_argument("--rpus", nargs="*", type=int)
    args = ap.parse_args(argv)
    projeto, edificio, lido = base.projeto_da_pasta(args.pasta)
    pav = next(p for p in edificio.pavimentos if p.nome == args.planta)
    pasta = next(p.ldf.parent for p in lido.plantas if p.nome == args.planta)
    grelha, central = vpr.resolver_grelha(projeto, edificio, pav.id), hp.central(projeto, edificio, pav)
    fck = float(edificio.fck_do_pavimento(pav))
    _indice, vivas = rd.ler_pavimento(pasta, rd.planta_atual(pasta))
    for reg in vivas:
        if args.rpus and reg.numero not in args.rpus:
            continue
        rpu = next(r for r in pav.rpus if r.nome == f"RPU {reg.numero}")
        env, ev, c = dt.elevacao_completa(grelha, edificio, pav, rpu, central)
        if not ev.gama_n:
            continue
        fins, gamas = dt.finalidades_da_elevacao(grelha, env, central), ev.gama_n
        com = base.passiva(ev, env, fins, rpu, fck, c)
        ev.gama_n = []
        sem = base.passiva(ev, env, fins, rpu, fck, c)
        est = np.array(ev.estacoes) - env.s[0]
        print(f"RPU {reg.numero}: passiva em cm²/m, inferior / superior\n{'x (m)':>7s}{'γn':>6s}{'TQS':>14s}{'sem γn':>14s}{'com γn':>14s}")
        for k, x in enumerate(np.array(reg.x) / 100.0):
            em = lambda q: float(np.interp(x, est, q))                                              # noqa: B023, E731
            if em(gamas) > 1.0:
                pares = ((reg.vetor(22)[k], reg.vetor(23)[k]), (em(sem[2]), em(sem[1])), (em(com[2]), em(com[1])))
                print(f"{x:7.2f}{em(gamas):6.2f}" + "".join(f"{f'{i:.2f} / {s:.2f}':>14s}" for i, s in pares))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
