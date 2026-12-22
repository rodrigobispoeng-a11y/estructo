"""VI.11d3c5 (22/12/2026): carga vertical de um caso do pórtico por piso, Estructo × TQS, para localizar a diferença do
equilíbrio (PP −0,3 % no modelo-padrão de cargas especiais, EST-OP-CARGAS-16B).

- TQS: entrada do pórtico ``ESPACIAL/FOR0001.POR`` (texto): ``FORCAS`` (par de linhas por nó, a 2ª com fx fy fz),
  ``CARREG`` com FUZLL (distribuída em z, q_i q_j, no comprimento FLEXÍVEL: entre os nós deslocados pelas
  excentricidades da barra; assim o total fecha com as reações do FOR0001.LST, 2511,63 tf no EST-OP-CARGAS-16B),
  FCZLL (concentrada em z) e FUXLL (pilares: distribuída no eixo local x, parcela vertical q·dz). tf → kN × 9,80665.
- Estructo: `CargaBarra` (q no trecho deformável, entre os offsets, ou no `trecho`), `CargaConcentrada`,
  `CargaNodal` do snapshot do pórtico (kN).
Carga do piso k = cargas nodais em z_k + barras horizontais em z_k + lances de pilar com o nó de cima em z_k (as barras
do Estructo com o eixo 0,2–0,4 m abaixo da cota entram na cota de cima, tolerância 0,5 m).

Uso (na pasta do repositório):
    python -m tools.bench.pp_portico_por_piso [--tipos 16] [--pasta-tqs PASTA] [--de PKL | --guardar PKL] [--caso PP]
        [--tqs PASTA/ESPACIAL/FOR0001.POR]
Sem `--de` gera o modelo de `tools/obra_padrao_cargas_tqs.py` (ou importa `--pasta-tqs`, como o placar) e resolve o
pórtico (~5 min). «grelha» = transferência da grelha (concentradas nas vigas e nos pilares e distribuídas que não são o
peso próprio da viga).
"""
from __future__ import annotations

import argparse
import math
import os
import pickle
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TF = 9.80665


def _piso(z: float, cotas: list[float]) -> float:
    acima = [c for c in cotas if c >= z - 1e-6]
    c = min(acima) if acima else max(cotas)
    return c if c - z <= 0.5 + 1e-6 else round(z, 2)


def tqs_por_piso(caminho: str, caso: int = 2) -> dict[float, dict[str, float]]:
    linhas = open(caminho, encoding="latin-1").read().splitlines()

    def bloco(cab, ini=0):
        for i in range(ini, len(linhas)):
            p = linhas[i].split()
            if p and p[0] == cab:
                return i, int(p[1])
        raise KeyError(cab)

    i, n = bloco("NOS")
    nos = {int(p[0]): tuple(map(float, p[1:4])) for p in (linhas[i + 1 + k].split() for k in range(n))}
    i, n = bloco("BARRAS")
    barras = {}
    for k in range(n):
        p = linhas[i + 1 + k].split()
        off = ([float(v) for v in p[13:16]], [float(v) for v in p[16:19]]) if len(p) >= 19 else ([0.0] * 3, [0.0] * 3)
        barras[int(p[0])] = (int(p[1]), int(p[2]), off)
    ic = next(k for k, ln in enumerate(linhas) if ln.split()[:2] == ["CASO", str(caso)])
    i, n = bloco("FORCAS", ic)
    pisos: dict[float, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    k = i + 1
    for _ in range(n // 2):
        p2 = linhas[k + 1].split()
        pisos[round(nos[int(p2[0])][2], 3)]["nodal"] += -float(p2[3]) * TF
        k += 2
    i, _n = bloco("CARREG", k)
    for ln in linhas[i + 1:]:
        p = ln.split()
        if not p:
            continue
        if not p[0].isdigit():
            break
        ni, nf, (o1, o2) = barras[int(p[0])]
        a, b = nos[ni], nos[nf]
        L = math.dist(a, b)
        lf = math.dist([x + d for x, d in zip(a, o1)], [x + d for x, d in zip(b, o2)])
        t = p[1]
        if t == "FUZLL":
            f = (float(p[2]) + float(p[3])) / 2 * lf
        elif t == "FCZLL":
            f = float(p[2])
        elif t == "FUXLL":
            f = (float(p[2]) + float(p[3])) / 2 * (b[2] - a[2])
        else:
            continue
        vert = abs(a[2] - b[2]) > 0.5 * L
        z = round(max(a[2], b[2]) if vert else a[2], 3)
        pisos[z]["pilares" if vert else ("grelha" if t == "FCZLL" else "vigas")] += -f * TF
    return pisos


def estructo_snapshot(tipos: int, de: str, guardar: str, pasta: str = ""):
    if de:
        with open(de, "rb") as fh:
            return pickle.load(fh)
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.bench.pilares_lance_cargas import _modelo
    projeto, e = _modelo(tipos, pasta)            # pasta do TQS: o modelo importado, como o placar
    p = pm.portico_resolvido(projeto, e, "diagnóstico")
    snap = (getattr(p, "vtn", None) or (p[0], p[1]))[0]
    d = {"snap": snap, "cotas": None}
    if guardar:
        with open(guardar, "wb") as fh:
            pickle.dump(d, fh)
    return d


def estructo_por_piso(snap, caso: str, cotas: list[float] | None) -> dict[float, dict[str, float]]:
    nos = {n.id: n for n in snap.nos}
    bar = {b.id: b for b in snap.barras}
    if not cotas:                                 # cotas dos nós de topo dos pilares
        cotas = sorted({round(nos[b.no_j].z, 2) for b in snap.barras if b.tipo == "portico"
                        and abs(nos[b.no_i].z - nos[b.no_j].z) > 1.0})
    pisos: dict[float, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    def geo(bid):
        b = bar[bid]
        a, c = nos[b.no_i], nos[b.no_j]
        pa, pc = [a.x, a.y, a.z], [c.x, c.y, c.z]
        oi, oj = snap.offset(b.offset_i), snap.offset(b.offset_j)
        if oi:
            pa = [x + d for x, d in zip(pa, oi.vetor)]
        if oj:
            pc = [x + d for x, d in zip(pc, oj.vetor)]
        L = math.dist([a.x, a.y, a.z], [c.x, c.y, c.z])
        vert = abs(a.z - c.z) > 0.5 * L
        z = _piso(max(a.z, c.z) if vert else (a.z + c.z) / 2, cotas)
        return math.dist(pa, pc), z, vert

    for c in snap.cargas:
        if c.caso != caso:
            continue
        lf, z, vert = geo(c.barra_id)
        comp = abs(c.trecho[1] - c.trecho[0]) if c.trecho else lf
        mot = c.origem[0].motivo if c.origem else "?"
        pisos[z]["pilares" if vert else ("vigas" if mot == "peso_proprio" else "grelha")] += -c.q[2] * comp
    for c in snap.cargas_concentradas:
        if c.caso != caso:
            continue
        _lf, z, vert = geo(c.barra_id)
        pisos[z]["grelha"] += -c.forca[2]          # transferência da grelha (vigas e pilares)
    for c in getattr(snap, "cargas_nodais", ()):
        if c.caso != caso:
            continue
        pisos[_piso(nos[c.no].z, cotas)]["nodal"] += -c.forca[2]
    return pisos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tipos", type=int, default=16)
    ap.add_argument("--de", default="")
    ap.add_argument("--guardar", default="")
    ap.add_argument("--caso", default="PP")
    ap.add_argument("--caso-tqs", type=int, default=2)
    ap.add_argument("--tqs", default="")
    ap.add_argument("--pasta-tqs", default="", help="importa a pasta do TQS (modelo do placar) em vez de gerar")
    a = ap.parse_args(argv)
    d = estructo_snapshot(a.tipos, a.de, a.guardar, a.pasta_tqs)
    est = estructo_por_piso(d["snap"], a.caso, d.get("cotas"))
    tqs = tqs_por_piso(a.tqs, a.caso_tqs) if a.tqs else {}
    partes = ("nodal", "vigas", "grelha", "pilares")
    print("kN por piso; E = Estructo, T = TQS")
    print(f"{'z':>6} " + " ".join(f"{'E ' + p:>11}" for p in partes) + f" {'E total':>9}"
          + ((" " + " ".join(f"{'T ' + p:>11}" for p in partes) + f" {'T total':>9} {'E − T':>8}") if tqs else ""))
    te = tt = 0.0
    for z in sorted(set(est) | set(tqs)):
        e, t = est.get(z, {}), tqs.get(z, {})
        se, st = sum(e.values()), sum(t.values())
        te, tt = te + se, tt + st
        lin = f"{z:6.2f} " + " ".join(f"{e.get(p, 0.0):11.2f}" for p in partes) + f" {se:9.2f}"
        if tqs:
            lin += " " + " ".join(f"{t.get(p, 0.0):11.2f}" for p in partes) + f" {st:9.2f} {se - st:8.2f}"
        print(lin)
    print(f"TOTAL Estructo {te:.2f} kN" + (f"; TQS {tt:.2f} kN; E − T {te - tt:+.2f} ({(te / tt - 1) * 100:+.2f} %)"
                                           if tqs else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
