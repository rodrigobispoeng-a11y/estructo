"""Seções, cargas e flechas fissuradas linha a linha, TQS × Estructo, nos modelos de seis lajes de 5 × 5 m (L1 a L3 em y 0–5,
L4 a L6 em y 5–10): EST-OP-LAJES, EST-OP-LAJES-JUS2 e EST-OP-LAJES-JUSS (D-2632).

    python -m tools.bench.lajes_linha_a_linha_tqs PASTA_DO_EDIFICIO "Piso 1" ["Piso 2"] [--nl PASTA/FOR0003N] [-v]

- sem `--nl`: compara com o FOR*M.GRE de cada piso a posição, a seção e a carga (tf/m; PP, Permanente e Variável) das linhas;
- com `--nl`: também a flecha máxima do CQPERM no primeiro piso, com o aço do TQS. Compara por linha, com interpolação, e não
  nó a nó, porque a divisão das barras ao longo da vigota não é a mesma nos dois programas."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from estructo.analitico import els_grelha as eg
from estructo.lajes import hiperestatico as hp
from estructo.tqs import rsx_grelha as rg
from estructo.vigas import processamento as pr
from tools.bench import flecha_fissurada_cargas as ff
from tools.bench.cargas_linha_grelha_tqs import cargas_do_gre
from tools.bench.deslocamentos_servico_cargas import _projeto

CASOS = {"PP": 0, "Permanente": 1, "Variável": 2}
LAJES = [(f"L{3 * j + i + 1}", 5.0 * i, 5.0 * j) for j in (0, 1) for i in (0, 1, 2)]
G = 9.80665


def _linhas(barras, x0, y0):
    """{(direção, coordenada): (seção, cargas)} das barras internas da laje."""
    d = {}
    for p, q, secao, cargas in barras:
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        if abs(p[0] - q[0]) + abs(p[1] - q[1]) < 0.05 or not (x0 + 0.07 < mx < x0 + 4.93 and y0 + 0.07 < my < y0 + 4.93):
            continue
        em_x = abs(p[1] - q[1]) < 1e-3
        d.setdefault(("x" if em_x else "y", round(my if em_x else mx, 3)), (secao, [round(v, 4) for v in cargas]))
    return d


def comparar_linhas(snap, gre: Path, verboso: bool = False) -> None:
    dados = gre.read_bytes()
    g, q = rg.ler_gre(dados), cargas_do_gre(dados.decode("latin1"))
    tqs = [(g.nos[b.no_i], g.nos[b.no_f], b.secao, [-q[c][i] for c in (2, 3, 4)]) for i, b in g.barras.items()
           if b.secao not in (1, 2, 3)]                                       # 1 a 3: rígidas e vigas
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    secoes = {s.id: s for s in snap.secoes}
    soma: dict = {}
    for c in snap.cargas:
        if c.caso in CASOS:
            soma.setdefault(c.barra_id, [0.0, 0.0, 0.0])[CASOS[c.caso]] -= c.q[2] / G
    nossas = [(xy[b.no_i], xy[b.no_j], (secoes[b.secao_id].forma, *(round(v, 4) for _n, v in secoes[b.secao_id].dimensoes)),
               soma.get(b.id, [0.0, 0.0, 0.0])) for b in snap.barras if b.tipo == "grelha_laje"]
    for nome, x0, y0 in LAJES:
        t, n = _linhas(tqs, x0, y0), _linhas(nossas, x0, y0)
        par = {c: next((d for d in n if d[0] == c[0] and abs(d[1] - c[1]) < 0.015), None) for c in t}
        dif = max((abs(a - b) for c, d in par.items() if d for a, b in zip(t[c][1], n[d][1])), default=0.0)
        print(f"{nome}: {len(t)} linhas no TQS, sem par {[c for c, d in par.items() if d is None]}, a mais "
              f"{[d for d in n if d not in par.values()]}, maior diferença de carga {dif:.4f} tf/m")
        if verboso:
            for c, d in sorted(par.items()):
                print("   ", c, t[c], n.get(d))


def _interpolada(pontos, eixo, c, a0):
    q = {}
    for (x, y), w in pontos:
        transversal, ao_longo = (y, x) if eixo == 0 else (x, y)
        if abs(transversal - c) < 0.006 and a0 - 0.01 <= ao_longo <= a0 + 5.01:
            q[round(ao_longo, 3)] = w
    s: list = []
    for v in sorted(q):
        if not s or v - s[-1] > 0.02:
            s.append(v)
    return CubicSpline(s, [q[v] for v in s]) if len(s) > 4 else None


def comparar_flechas(proj, ed, pav, proc, base: Path) -> None:
    g = rg.ler_grelha_tqs(base.with_suffix(".RSX"))
    topo, snap = g.topologia, proc.snapshot
    k = next(i for i, c in enumerate(topo.casos) if "CQPERM" in c)
    aco = ff.aco_das_barras(base.with_suffix(".GRE").read_bytes())
    pontas = {i: (topo.nos[b.no_i], topo.nos[b.no_f]) for i, b in topo.barras.items() if i in aco}
    xy, arm = {n.id: (n.x, n.y) for n in snap.nos}, {}
    for b in snap.barras:
        i = ff._mais_perto(pontas, xy[b.no_i], xy[b.no_j]) if b.tipo in eg.TIPOS else None
        if i in aco:
            arm[b.id] = eg.ArmaduraBarra(aco[i][1] / 1e4, aco[i][0] / 1e4, 0.04, 0.04)
    qp = hp.qp_de_flecha(proc.combinacoes, proj, ed)
    longo = pr.LongoPorParcelas(eg.resolver_incrementos_tqs(snap, qp, proj, ed, arm), (1.5, 1.3, 0.0), "")
    r = eg.combinar_resultados([(c, x.resultado) for c, x in longo.coeficientes()])
    tqs = [(p, -1000 * g.resultados.casos[k].nos[i - 1][2]) for i, p in topo.nos.items()]
    nossa = [(xy[n], -1000 * d[2]) for n, d in r.deslocamentos.items() if n in xy]
    for nome, x0, y0 in LAJES:
        eixo = 0 if round(next(x for x in pav.lajes if x.nome == nome).nervura.angulo / 90) % 2 == 0 else 1
        a0, c0 = (x0, y0) if eixo == 0 else (y0, x0)
        maximos = []
        for c in sorted({round(p[1 - eixo], 3) for p in topo.nos.values() if c0 + 0.08 < p[1 - eixo] < c0 + 4.92}):
            u, v = _interpolada(tqs, eixo, c, a0), _interpolada(nossa, eixo, c, a0)
            if u is not None and v is not None:
                s = np.linspace(a0 + 0.1, a0 + 4.9, 97)
                maximos.append((u(s).max(), v(s).max()))
        t, n = max(m[0] for m in maximos), max(m[1] for m in maximos)
        print(f"{nome}: flecha TQS {t:.2f} mm, Estructo {n:.2f} mm ({100 * (n / t - 1):+.1f} %)")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("pasta", type=Path)
    a.add_argument("pisos", nargs="+")
    a.add_argument("--nl", type=Path)
    a.add_argument("-v", "--verboso", action="store_true")
    o = a.parse_args()
    proj, ed = _projeto(16, str(o.pasta))
    for k, piso in enumerate(o.pisos):
        pav = next(p for p in ed.pavimentos if p.nome == piso)
        proc = pr.resolver_grelha(proj, ed, pav.id)
        print(piso)
        comparar_linhas(proc.snapshot, next((o.pasta / piso).glob("FOR*M.GRE")), o.verboso)
        if o.nl and k == 0:
            comparar_flechas(proj, ed, pav, proc, o.nl)


if __name__ == "__main__":
    main()
