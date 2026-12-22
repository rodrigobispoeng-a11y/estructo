"""d′ do cálculo da flexão do CAD/Vigas do TQS pela linha neutra do FLEXNG × o CG listado no RELGER (VI.11c3a, D-2437).

Para cada negativo de seção retangular (armadura simples) do FLEXNG.LST de cada planta: M (tf·cm), b, h e a «L.NEUTRA»
x. Com o retângulo 0,8·x e 0,85·fcd (NBR 6118 17.2.2; fck lido no FLEXNG em kgf/cm², D-2429), o d′ usado pelo TQS é
    d′ = h − (Md / (0,68·fcd·b·x) + 0,4·x)
e se compara com o «CG» do RELGER do mesmo apoio. Conta quantos d′ ficam no CG, quantos em c + máx(φt; 6 mm) +
1,0 cm (o piso; φt = «Bit» do cisalhamento do vão no RELGER) e quantos em nenhum dos dois.
Uso: python tools/bench/cg_minimo_flexng.py <pastas das obras TQS> [--alem 1.0] [--lista]
Imprime só contagens (e, com --lista, as seções; dados da obra: não colar no repositório).
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import barras_arranjo_relger as br  # noqa: E402

G = 9.80665
RE_VIGA = re.compile(r"VIGA=\s+\d+ - (\S+).*-COBR\.=\s*([\d.]+)")
RE_VAO = re.compile(r"VAO=\s*(\d+).*LARGURA=\s*([\d.]+).*ALTURA=\s*([\d.]+)")
RE_MOM = re.compile(r"MOM\.(ESQ|DIR)\.=\s*([-\d.]+) TF.CM\s+-\s+SEC.RET.ARM.SIMPLES")
RE_LN = re.compile(r"L.NEUTRA ESQ.=\s*([\d.]+) CM\s+DIR.=\s*([\d.]+)")


def ler_flexng(arquivo: str):
    """[(viga, vão, lado, M tf·cm, b cm, h cm, x cm, cobrimento cm, fcd kN/cm²)]."""
    txt = open(arquivo, encoding="latin-1").read()
    fck = float(re.search(r"FCK =\s*([\d.]+)", txt).group(1)) * G / 1000.0     # kgf/cm² → kN/cm²
    out, viga, cob, vao, b, h, momentos = [], None, 3.0, 0, 0.0, 0.0, []
    for ln in txt.splitlines():
        m = RE_VIGA.search(ln)
        if m:
            viga, cob = m.group(1), float(m.group(2))
        m = RE_VAO.match(ln)
        if m:
            vao, b, h, momentos = int(m.group(1)), float(m.group(2)) * 100, float(m.group(3)) * 100, []
        m = RE_MOM.match(ln)
        if m:
            momentos.append(("esq" if m.group(1) == "ESQ" else "dir", float(m.group(2))))
        m = RE_LN.match(ln)
        if m and len(momentos) == 2:
            for (lado, mom), x in zip(momentos, (float(m.group(1)), float(m.group(2)))):
                out.append((viga, vao, lado, mom, b, h, x, cob, fck / 1.4))
            momentos = []
    return out


def d_linha_do_tqs(mom: float, b: float, h: float, x: float, fcd: float) -> float | None:
    if mom <= 0.0 or x <= 0.0:
        return None
    md = mom * G * 1.4                                     # tf·cm → kN·cm, de cálculo
    return h - (md / (0.68 * fcd * b * x) + 0.4 * x)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("obras", nargs="+")
    ap.add_argument("--alem", type=float, default=1.0, help="cm além do cobrimento e do estribo")
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args(argv)
    no_cg = no_piso = abaixo_ok = abaixo = outros = 0
    for obra in a.obras:
        for fl in sorted(glob.glob(os.path.join(obra, "*", "VIGAS", "FLEXNG.LST"))):
            rel = os.path.join(os.path.dirname(fl), "RELGER.LST")
            cgs = {}
            if os.path.exists(rel):
                cgs = {(r[0], r[1], r[5]): (r[9], r[10]) for r in br.ler(rel)}
            for viga, vao, lado, mom, b, h, x, cob, fcd in ler_flexng(fl):
                dl = d_linha_do_tqs(mom, b, h, x, fcd)
                cg_phi = cgs.get((viga, vao, lado))
                if dl is None or cg_phi is None:
                    continue
                cg, phi_t = cg_phi
                piso = cob + max(phi_t, 6.0) / 10.0 + a.alem
                esperado = max(cg, piso)
                if cg < piso - 1e-9:
                    abaixo += 1
                    abaixo_ok += abs(dl - piso) <= 0.02
                if abs(dl - cg) <= 0.06:
                    no_cg += 1
                elif abs(dl - piso) <= 0.02:
                    no_piso += 1
                else:
                    outros += 1
                if a.lista and abs(dl - esperado) > 0.06:
                    print(f"{fl.split(os.sep)[-3]} {viga} vão {vao} {lado}: CG {cg} d′ do TQS {dl:.2f} (piso {piso})")
    print(f"d′ = CG: {no_cg}; d′ = piso: {no_piso}; outros: {outros}; CG abaixo do piso: {abaixo} "
          f"(d′ = piso em {abaixo_ok})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
