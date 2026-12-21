"""CG das barras de flexão do RELGER do TQS × o arranjo do Estructo (VI.11v, 15/12/2026).

Para cada vão de cada RELGER.LST da obra: bw, as barras adotadas (n B φ) e o «CG» das três seções (negativo à esquerda,
positivo no meio, negativo à direita). Arranja as mesmas barras com `vigas.detalhamento.arranjar` (cobrimento «Cob/S»
da viga, estribo φ5, brita 19) e com `vigas.dimensionamento.cg_camadas` (abertura do vibrador em cm no negativo e camada
de uma barra, D-2317) e com `vigas.dimensionamento.cg_camadas_tqs` (espaçamentos dos critérios do TQS, D-2424) e conta
quantos CGs batem (±0,15 cm).

Uso: python tools/bench/cg_arranjo_relger.py <pasta da obra TQS> [--vibrador 4.5] [--estribo 5.0] [--estribo-do-vao]
[--lista]
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

RE_VAO = re.compile(r"^Vao=\s*(\d+)\s*/L=\s*([\d.]+)\s*/B=\s*([\d.]+)\s*/H=\s*([\d.]+)")
RE_VIGA = re.compile(r"^Viga=\s*\d+\s+(\S+).*Cob/S=\s*([\d.]+)")
RE_BAR = re.compile(r"\[\s*(\d+)\s*B\s*([\d.]+)mm\s*\]")
RE_CG = re.compile(r"CG=\s*([\d.]+)")


def ler(arquivo: str):
    """[(viga, vão, bw cm, cob cm, seção, n, φ mm, CG cm, φ estribo mm)] com seção em esq/meio/dir; o estribo é a maior
    «Bit» das linhas de cisalhamento do vão (D-2320)."""
    out, viga, cob, vao, bw = [], None, 3.0, None, None
    estribo: dict = {}
    no_cis = False
    linhas = open(arquivo, encoding="latin-1").read().splitlines()
    i = 0
    while i < len(linhas):
        ln = linhas[i]
        m = RE_VIGA.match(ln)
        if m:
            viga, cob = m.group(1), float(m.group(2))
        m = RE_VAO.match(ln)
        if m:
            vao, bw = int(m.group(1)), float(m.group(3)) * 100.0
        if ln.startswith("CISALHAMENTO-"):
            no_cis = True
        elif no_cis and ln.strip() and not ln.startswith("T O R C A O"):
            tok = ln.replace("[tf,cm]", "").split()
            if len(tok) >= 10:
                estribo[(viga, vao)] = max(estribo.get((viga, vao), 0.0), float(tok[9]))
        else:
            no_cis = False
        if ln.startswith("[tf,cm]| As =") and viga and vao:
            bars_lado = RE_BAR.findall(ln)                       # esq e dir
            meio = RE_BAR.findall(linhas[i + 1])                 # positivo
            cg_lado = RE_CG.findall(linhas[i + 3])               # esq e dir
            cg_meio = RE_CG.findall(linhas[i + 5])               # positivo
            if len(bars_lado) == 2 and len(cg_lado) == 2:
                for sec, b, cg in (("esq", bars_lado[0], cg_lado[0]), ("dir", bars_lado[1], cg_lado[1])):
                    out.append((viga, vao, bw, cob, sec, int(b[0]), float(b[1]), float(cg)))
            if meio and cg_meio:
                out.append((viga, vao, bw, cob, "meio", int(meio[0][0]), float(meio[0][1]), float(cg_meio[-1])))
        i += 1
    return [(*o, estribo.get((o[0], o[1]), 5.0)) for o in out]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--vibrador", type=float, default=4.0)
    ap.add_argument("--estribo", type=float, default=5.0)
    ap.add_argument("--brita", type=float, default=19.0)
    ap.add_argument("--lista", action="store_true")
    ap.add_argument("--estribo-do-vao", action="store_true",
                    help="no arranjo da D-2317, a bitola do estribo do próprio vão (D-2320) em vez de --estribo")
    a = ap.parse_args(argv)
    from estructo.vigas import detalhamento as dt
    from estructo.vigas import dimensionamento as dm
    tot = {"sem": 0, "com": 0, "tqs": 0}
    n = 0
    for arq in sorted(glob.glob(os.path.join(a.pasta, "*", "VIGAS", "RELGER.LST"))):
        planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
        for viga, vao, bw, cob, sec, nb, phi, cg, phi_t in ler(arq):
            if nb < 2:
                continue
            res = {}
            try:
                arr = dt.arranjar(nb, phi, bw, cob, a.estribo, a.brita, 0.0)
                res["sem"] = sum(b.prof for b in arr.barras) / len(arr.barras)
            except dt.ErroDetalhamento:
                res["sem"] = float("nan")
            # D-2317: o arranjo da altura útil (abertura do vibrador só no negativo, camada de uma barra)
            est = phi_t if a.estribo_do_vao else a.estribo
            res["com"] = dm.cg_camadas(nb, phi, bw, cob, est, a.brita, a.vibrador if sec != "meio" else 0.0, True)
            # D-2424: espaçamentos dos critérios do CAD/Vigas (2 cm a mais em cima)
            res["tqs"] = dm.cg_camadas_tqs(nb, phi, bw, cob, est, a.brita,
                                           dm.ADICIONAL_SUPERIOR_TQS if sec != "meio" else 0.0)
            n += 1
            for k in res:
                tot[k] += abs(res[k] - cg) <= 0.15
            if a.lista and any(abs(v - cg) > 0.15 for v in res.values()):
                print(f"{planta:10s} {viga:5s} v{vao} {sec:4s} bw {bw:4.0f} {nb}φ{phi:g}  TQS CG {cg:4.1f}  "
                      f"sem {res['sem']:4.2f}  com vibrador {res['com']:4.2f}  D-2424 {res['tqs']:4.2f}")
    print(f"{n} seções; CG igual (±0,15 cm): sem vibrador {tot['sem']}, D-2317 (vibrador {a.vibrador:g} cm no negativo, "
          f"camada de uma barra) {tot['com']}, D-2424 (espaçamentos do TQS) {tot['tqs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
