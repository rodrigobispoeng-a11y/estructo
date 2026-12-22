"""Barras do arranjo da altura útil do RELGER do TQS × a escolha do Estructo (VI.11c2y, D-2435, 21/12/2026).

Para cada negativo de apoio (seção retangular, sem armadura de compressão) de cada RELGER.LST: bw, h, As, as barras
(n B φ) e o «CG». O Md sai do próprio As com d = h − CG (retângulo 0,8·x, 0,85·fcd; fck e fyk convertidos de kgf/cm²,
D-2429). Com esse Md, simula a escolha das barras do Estructo (`dimensionamento.barras_do_arranjo` com as bitolas e o
máximo de barras dos critérios, camadas da D-2424) em três hipóteses e conta quantas dão as barras do TQS:
  - «refeito»: refeito até o d′ parar (padrão até a D-2435), com tolerância de área a menos t;
  - «uma passada»: barras escolhidas uma vez pela As com o d′ fixo, com tolerância t.
Uso: python tools/bench/barras_arranjo_relger.py <pastas das obras TQS> [--tol 0 0.025] [--lista 0.025]
Com --tabela, a escolha pela tabela do TQS (D-2435) direto em `dimensionamento._flexao_pelo_arranjo` (As a 1 %).
Imprime só contagens e, com --lista, as seções que não batem (dados da obra: não colar no repositório).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import re
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

RE_VAO = re.compile(r"^Vao=\s*(\d+)\s*/L=\s*([\d.]+)\s*/B=\s*([\d.]+)\s*/H=\s*([\d.]+)")
RE_VIGA = re.compile(r"^Viga=\s*\d+\s+(\S+).*Cob/S=\s*([\d.]+)")
RE_AS_BAR = re.compile(r"As =\s*([\d.]+)\s*-SRAS-\s*\[\s*(\d+)\s*B\s*([\d.]+)mm\s*\]")
RE_ASL = re.compile(r"AsL=\s*([\d.]+)")
RE_CG = re.compile(r"CG=\s*([\d.]+)")
FCK, FYK = 300 * 0.0980665, 5000 * 0.0980665          # D-2429


def ler(arquivo: str):
    """[(viga, vão, bw, h, cob, lado, As, n, φ, CG, φ estribo)] dos negativos (esq e dir) sem AsL."""
    out, viga, cob, vao, bw, h = [], None, 3.0, None, None, None
    estribo: dict = {}
    no_cis = False
    linhas = open(arquivo, encoding="latin-1").read().splitlines()
    for i, ln in enumerate(linhas):
        m = RE_VIGA.match(ln)
        if m:
            viga, cob = m.group(1), float(m.group(2))
        m = RE_VAO.match(ln)
        if m:
            vao, bw, h = int(m.group(1)), float(m.group(3)) * 100.0, float(m.group(4)) * 100.0
        if ln.startswith("CISALHAMENTO-"):
            no_cis = True
        elif no_cis and ln.strip() and not ln.startswith("T O R C A O"):
            tok = ln.replace("[tf,cm]", "").split()
            if len(tok) >= 10:
                estribo[(viga, vao)] = max(estribo.get((viga, vao), 0.0), float(tok[9]))
        else:
            no_cis = False
        if ln.startswith("[tf,cm]| As =") and viga and vao:
            ases = RE_AS_BAR.findall(ln)
            asl = RE_ASL.findall(linhas[i + 1])
            cgs = RE_CG.findall(linhas[i + 3])
            if len(ases) == 2 and len(cgs) == 2 and len(asl) >= 2:
                for lado, (a, n, phi), cg, l in zip(("esq", "dir"), ases, cgs, (asl[0], asl[-1])):
                    if float(l) == 0.0 and float(a) > 0.0 and int(n) >= 2:
                        out.append([viga, vao, bw, h, cob, lado, float(a), int(n), float(phi), float(cg)])
    return [(*o, estribo.get((o[0], o[1]), 5.0)) for o in out]


def _as(md: float, b: float, d: float) -> float:
    """As (cm²) do retângulo 0,8·x com 0,85·fcd (17.2.2), Md em kN·cm."""
    fcd, fyd = FCK / 1.4 / 10.0, FYK / 1.15 / 10.0
    a, bb = 0.272 * b * fcd, -0.68 * b * fcd * d
    disc = bb * bb - 4.0 * a * md
    if disc < 0:
        return float("nan")
    x = (-bb - math.sqrt(disc)) / (2.0 * a)
    return 0.68 * b * fcd * x / fyd


def _md(as_: float, b: float, d: float) -> float:
    fcd, fyd = FCK / 1.4 / 10.0, FYK / 1.15 / 10.0
    x = as_ * fyd / (0.68 * b * fcd)
    return as_ * fyd * (d - 0.4 * x)


def simular(md, bw, h, cob, phi_t, par, dm, tol, uma_passada, phi_long=16.0):
    p = replace(par, cobrimento=cob / 100.0, phi_estribo=phi_t, tolerancia_barras_d=tol)
    dl = cob + phi_t / 10.0 + phi_long / 20.0
    a = _as(md, bw, h - dl)
    esc = None
    for _ in range(8):
        novo = dm.barras_do_arranjo(a, bw / 100.0, p)
        if novo is None or novo == esc:
            break
        esc = novo
        cg = dm.cg_camadas_tqs(esc[0], esc[1], bw, cob, phi_t, 19.0, dm.ADICIONAL_SUPERIOR_TQS)
        a = _as(md, bw, h - max(cg, dl))
        if uma_passada:
            break
    return esc, a


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--tol", type=float, nargs="*", default=[0.0, 0.025, 0.03])
    ap.add_argument("--lista", type=float, default=None, help="lista as que não batem com esta tolerância")
    ap.add_argument("--tabela", action="store_true", help="a tabela de arranjos do TQS (D-2435), pelo código")
    a = ap.parse_args(argv)
    from estructo.vigas import dimensionamento as dm
    par = replace(dm.ParametrosViga(fck=FCK, fyk=FYK), bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4,
                  espacamentos_tqs_d=True)
    secoes = []
    for pasta in a.pastas:
        for arq in sorted(glob.glob(os.path.join(pasta, "**", "VIGAS", "RELGER.LST"), recursive=True)):
            planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
            secoes += [(planta, *s) for s in ler(arq)]
    print(f"{len(secoes)} negativos com 2 barras ou mais, sem AsL")
    if a.tabela:
        for tol in a.tol:
            ok = 0
            for planta, viga, vao, bw, h, cob, lado, as_t, n, phi, cg, phi_t in secoes:
                p = replace(par, cobrimento=cob / 100.0, phi_estribo=phi_t, phi_long=16.0,
                            tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=tol)
                md = -_md(as_t, bw, h - cg) / 100.0
                r = dm._flexao_pelo_arranjo(bw / 100.0, h / 100.0, p.d_linha, md, p, None, None, p.crit, None)
                ok += abs(r.as_adotada - as_t) <= 0.01 * as_t
            print(f"tol {tol:5.3f} tabela do TQS: As a 1 % {ok}")
        return 0
    for tol in a.tol:
        for uma in (False, True):
            iguais = as_ok = 0
            for planta, viga, vao, bw, h, cob, lado, as_t, n, phi, cg, phi_t in secoes:
                md = _md(as_t, bw, h - cg)
                esc, as_e = simular(md, bw, h, cob, phi_t, par, dm, tol, uma)
                ok = esc == (n, phi)
                iguais += ok
                as_ok += abs(as_e - as_t) <= 0.01 * as_t
                if a.lista is not None and abs(tol - a.lista) < 1e-9 and not uma and not ok:
                    print(f"  {planta:10s} {viga:5s} v{vao} {lado} {bw:.0f}x{h:.0f} As {as_t:5.2f} TQS {n}φ{phi:g} "
                          f"CG {cg:.1f} | Estructo {esc} As {as_e:5.2f}")
            print(f"tol {tol:5.3f} {'uma passada' if uma else 'refeito    '}: barras iguais {iguais}, As a 1 % {as_ok}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
