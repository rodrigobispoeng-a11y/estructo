"""Lajes maciças de contorno recortado de um projeto (D-2914): as que saem armadas, as recusadas e os apoios sem negativo.

Uso: python tools/bench/conferir_lajes_recortadas.py <projeto.estr> <pavimento> [--grelha guardada.pk]
     (`--grelha`: guarda a grelha resolvida na primeira vez e a usa nas seguintes; não vale depois de mudar o modelo ou a análise)
"""
from __future__ import annotations

import argparse
import math
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

ALCANCE = 0.12        # m: a barra do negativo tem de cruzar o apoio, ou chegar a menos disto dele
MINIMO = 0.30         # m de apoio sem negativo a partir do qual se avisa


def sem_negativo(lado, faixas) -> float:
    """Comprimento (m) do lado do contorno sem barra de cima transversal a ele."""
    (xa, ya), (xb, yb) = lado.a, lado.b
    comprimento, k = math.dist(lado.a, lado.b), 0 if abs(xb - xa) >= abs(yb - ya) else 1
    n, fora = max(3, int(comprimento / 0.05)), 0
    for i in range(n):
        t = (i + 0.5) / n
        m = (xa + (xb - xa) * t, ya + (yb - ya) * t)
        for direcao, f in faixas:
            t0, t1 = sorted((f.inicio[k], f.fim[k]))
            u0, u1 = sorted((f.eixo[0][1 - k], f.eixo[1][1 - k]))
            if direcao == "yx"[k] and t0 - 0.2 <= m[k] <= t1 + 0.2 and u0 - ALCANCE <= m[1 - k] <= u1 + ALCANCE:
                break
        else:
            fora += 1
    return fora / n * comprimento


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("projeto")
    ap.add_argument("pavimento")
    ap.add_argument("--grelha")
    a = ap.parse_args(argv)
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import processamento as lpr
    from estructo.modelo import arquivo
    from estructo.vigas import processamento as vpr
    proj = arquivo.abrir(a.projeto)
    ed, pav = next((e, p) for e in proj.edificios for p in e.pavimentos if p.nome == a.pavimento)
    if a.grelha and Path(a.grelha).exists():
        proc = pickle.loads(Path(a.grelha).read_bytes())
    else:
        proc = vpr.resolver_grelha(proj, ed, pav.id)
        if a.grelha:
            Path(a.grelha).write_bytes(pickle.dumps(proc))
    lajes = list(lpr.processar_pavimento(proj, ed, pav.id, proc=proc).lajes.values())
    faixas = [(f.direcao or q.direcao, f) for lp in lajes if lp.armacao is not None
              for q in lp.armacao.posicoes if q.face == dm.SUPERIOR for f in q.faixas]
    faltas = 0
    for lp in lajes:
        if lp.erro or not lp.partes:
            print(f"{lp.nome}: {lp.erro or 'retangular'}")
            continue
        print(f"{lp.nome}: recortada, {len(lp.armacao.posicoes)} posições")
        for lado in lp.partes[0].contorno.lados:
            falta = sem_negativo(lado, faixas)
            if falta > MINIMO:
                faltas += 1
                print(f"  apoio {lado.apoio.viga or 'livre'}: {falta:.2f} m sem negativo")
    return 1 if faltas else 0


if __name__ == "__main__":
    raise SystemExit(main())
