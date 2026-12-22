"""Leituras do cortante com que o CAD/Vigas do TQS dimensiona (RELDTVeT.LST) refeitas a partir da VGESFS (D-2496).

Para cada vão das obras TQS: as 13 leituras V,max e V,min da tabela «FORÇAS CORTANTES MÁXIMAS E MÍNIMAS» contra
`leituras_cortante_eixo_tqs` aplicada às 13 da VGESFS (DEPEV = distância do eixo efetivo ao do pilar), e o maior Vsd do
RELGER contra 1,4 × a maior leitura.

Uso: python tools/bench/cortante_reldtvet.py <pastas das obras TQS> [--tol 0.0125] [--lista]
Dados das obras só fora do repositório.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

RE_VIGA = re.compile(r"VIGA = *\d+ - (\S+)")


def ler_vgesfs(arq: Path):
    """({(viga, vão, MX|MN): 13 V}, {(viga, vão): comprimento}, {(viga, nº do apoio): DEPEV})."""
    q, vao, depev, viga = {}, {}, {}, None
    for ln in arq.read_text(encoding="latin-1").splitlines():
        if a := RE_VIGA.search(ln):
            viga = a[1]
        elif a := re.match(r"\s*Q (MN|MX)\. ?VAO= *(\d+)(.*)", ln):
            q[viga, int(a[2]), a[1]] = [float(x) for x in re.findall(r"-?\d+\.\d{3}", a[3])]
        elif a := re.match(r" +(\d+) +-?\d+\.\d+ +-?\d+\.\d+ +\d\.\d\d +(\d\.\d\d) +\d+\. +\S", ln):
            depev[viga, int(a[1])] = float(a[2])
        elif a := re.match(r" +(\d+) +(\d+\.\d{3}) +\d\.\d{3} +\d\.\d{3} +", ln):
            vao[viga, int(a[1])] = float(a[2])
    return q, vao, depev


def ler_reldtvet(arq: Path):
    """{(viga, vão, MX|MN): 13 V} da 1.ª tabela de cada viga; o vão 1 do arquivo é o balanço fictício da esquerda."""
    t, viga = {}, None
    for ln in arq.read_text(encoding="latin-1").splitlines():
        if a := RE_VIGA.search(ln):
            viga = a[1]
        elif a := re.match(r" V.o= *(\d+) +V,(max|min) =(.*)", ln):
            t.setdefault((viga, int(a[1]) - 1, {"max": "MX", "min": "MN"}[a[2]]), [float(x) for x in a[3].split()])
    return t


def ler_vsd(arq: Path):
    """{(viga, vão): maior Vsd (tf)} do RELGER."""
    vsd, viga, vao, dentro = {}, None, 0, False
    for ln in arq.read_text(encoding="latin-1").splitlines():
        if a := re.match(r"Viga= *\d+ +(\S+)", ln):
            viga = a[1]
        elif a := re.match(r"Vao= *(\d+)", ln):
            vao = int(a[1])
        if "CISALHAMENTO-" in ln:
            dentro = True
        elif "T O R C A O" in ln or ln.startswith("REAC"):
            dentro = False
        elif dentro and (a := re.match(r".{0,12} +[\d.]+- *[\d.]+ +([\d.]+)", ln)):
            vsd[viga, vao] = max(vsd.get((viga, vao), 0.0), float(a[1]))
    return vsd


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--tol", type=float, default=0.0125)
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args(argv)
    from estructo.vigas.dimensionamento import leituras_cortante_eixo_tqs
    c: Counter = Counter()
    for pasta in a.pastas:
        for arq in sorted(Path(pasta).rglob("RELDTVeT.LST")):
            q, vaos, dep = ler_vgesfs(arq.with_name("VGESFS.LST"))
            t, vsd, planta = ler_reldtvet(arq), ler_vsd(arq.with_name("RELGER.LST")), arq.parts[-3]
            for (viga, k, m), g in q.items():
                r = t.get((viga, k, m))
                if r is None or len(g) != 13 or (viga, k) not in vaos or not ({(viga, k), (viga, k + 1)} <= dep.keys()):
                    continue
                e_a = dep[viga, k] if (viga, k - 1) in dep else 0.0
                e_b = dep[viga, k + 1] if (viga, k + 2) in dep else 0.0
                e = max(abs(x - y) for x, y in zip(leituras_cortante_eixo_tqs(g, vaos[viga, k], e_a, e_b), r))
                igual = max(abs(x - y) for x, y in zip(g, r))
                c["envoltórias"] += 1
                c["iguais pela regra"] += e <= a.tol
                c["iguais à VGESFS"] += igual <= a.tol
                if a.lista and e > a.tol:
                    print(f"{planta} {viga} vão {k} {m}: {e:.3f} tf (e = {e_a:.2f} / {e_b:.2f} m)")
            for (viga, k), v in vsd.items():
                ls = [abs(x) for m in ("MX", "MN") for x in t.get((viga, k, m), ())]
                if ls:
                    c["Vsd"] += 1
                    c["Vsd = 1,4 × maior leitura"] += abs(v - 1.4 * max(ls)) <= a.tol
    for k, v in c.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
