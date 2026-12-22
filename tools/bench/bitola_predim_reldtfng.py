"""Barras do negativo pelo passo a passo do RELDTFNG.LST do TQS: bitola do pré-dimensionamento e laço do número de barras
(VI.11c3f, D-2494, 22/12/2026).

O RELDTFNG lista, para cada negativo, o Mk de cálculo («M dimensiona/»), as «Bitolas selecionadas para cada apoio após
predimensionamento» e cada passada do dimensionamento (As, φ, nº de barras, ycg anterior e atual, d). Este roteiro lê
tudo isso (só negativos sem As′) e compara a escolha final do TQS com duas regras, com o As do retângulo 0,8·x (fck e
fyk em kgf/cm², D-2429) e o CG das camadas da D-2424:
  - «direta» (D-2490, a do código): a 1.ª linha da tabela de arranjos (D-2435) que cobre (1 − t)·As com o CG dela mesma;
  - «predim» (D-2494): a bitola é a da 1.ª linha da tabela que cobre (1 − t)·As com d′ = piso da D-2437; depois, com a
    bitola fixa, n = máx(2, ⌈(1 − t)·As/A1⌉) com d′ = máx(CG; piso), repetido até o CG parar.
Com `--apoio`, a bitola do apoio intermediário é a maior das duas pré-dimensionadas (D-2436), nas duas regras; confere
também a bitola pré-dimensionada contra a listada.
Uso: python tools/bench/bitola_predim_reldtfng.py <pastas das obras TQS> [--tol 0.032] [--apoio] [--lista]
Imprime só contagens e, com --lista, os rótulos das seções que não batem (dados da obra: não colar no repositório).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import barras_arranjo_relger as br                     # noqa: E402

TF = 9.80665
FI = {0.8: 8.0, 1.0: 10.0, 1.2: 12.5, 1.6: 16.0, 2.0: 20.0, 2.5: 25.0}
RE_VIGA = re.compile(r"VIGA =\s*\d+ - (\S+).*c=\s*([\d.]+) cm")
RE_LADO = re.compile(r"(ESQUERDA|DIREITA) DO VÃO -\s*(\d+)")
RE_M = re.compile(r"M dimensiona/=\s*([-\d.]+)")
RE_DIM = re.compile(r"Dimensionamento - As=\s*([\d.]+) cm2\s+Asl =\s*([\d.]+)")
RE_PASSO = re.compile(r"fi=\s*([\d.]+) cm - N.*?bar=\s*(\d+)\s*-\s*ycg,ant=\s*([\d.]+) cm\s*-\s*ycg,atual=\s*([\d.]+)")
RE_GEO = re.compile(r"^\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+")


def ler(arquivo: str) -> list[dict]:
    """[{viga, vão, lado, b, h, c, mk (tf·cm), passos [(n, φ)], fi_predim, apoio}] dos negativos sem As′."""
    out: list[dict] = []
    viga = c = None
    geo: dict[int, tuple[float, float]] = {}
    fis: list[float] = []
    em_geo = False
    atual = None
    with open(arquivo, encoding="latin-1") as fh:
        linhas = fh.read().splitlines()
    for ln in linhas:
        m = RE_VIGA.search(ln)
        if m:
            viga, c, geo, fis, atual = m.group(1), float(m.group(2)), {}, [], None
            continue
        if "Geometria dos vãos" in ln:
            em_geo = True
            continue
        if em_geo:
            g = RE_GEO.match(ln)
            if g:
                geo[int(g.group(1))] = (float(g.group(3)), float(g.group(4)))
                continue
            if ln.strip() and not ln.strip().startswith("Vao"):
                em_geo = False
        if ln.strip().startswith("fi esq/dir="):
            fis = [float(x) for x in ln.split("=", 1)[1].split()]
            continue
        m = RE_LADO.search(ln)
        if m and viga:
            lado = "esq" if m.group(1) == "ESQUERDA" else "dir"
            vao = int(m.group(2))
            apoio = vao - 1 if lado == "esq" else vao          # apoios numerados de 1, o vão k fica entre k−1 e k
            k = 2 * (apoio - 1) + (1 if lado == "esq" else 0)  # «fi esq/dir»: esq e dir de cada apoio
            b, h = geo.get(vao, (0.0, 0.0))
            atual = {"viga": viga, "vao": vao, "lado": lado, "b": b, "h": h, "c": c, "mk": None, "passos": [],
                     "asl": 0.0, "fi_predim": fis[k] if k < len(fis) else 0.0, "apoio": apoio}
            out.append(atual)
            continue
        if atual is None:
            continue
        m = RE_M.search(ln)
        if m and atual["mk"] is None:
            atual["mk"] = abs(float(m.group(1)))
        m = RE_DIM.search(ln)
        if m:
            atual["asl"] = max(atual["asl"], float(m.group(2)))
        m = RE_PASSO.search(ln)
        if m:
            atual["passos"].append((int(m.group(2)), FI.get(float(m.group(1)), float(m.group(1)) * 10.0)))
        if ln.startswith((" Determinação", " ANCORAGEM")):
            atual = None
    return [s for s in out if s["mk"] and s["passos"] and s["asl"] == 0.0 and s["b"] > 0.0]


def _area(n: int, phi: float) -> float:
    return n * math.pi * (phi / 20.0) ** 2


def _cg(n, phi, s, dm):
    return dm.cg_camadas_tqs(n, phi, s["b"], s["c"], 5.0, 19.0, dm.ADICIONAL_SUPERIOR_TQS)


def _as(s, dl):
    return br._as(s["mk"] * 1.4 * TF, s["b"], s["h"] - dl)


def _piso(s):
    return s["c"] + 0.6 + 1.0                            # D-2437: c + máx(φt; 6 mm) + 1,0 cm


def bitola_predim(s, tol, dm) -> float:
    a = (1.0 - tol) * _as(s, _piso(s)) - 1e-9
    return next((phi for n, phi in dm.TABELA_BARRAS_TQS if _area(n, phi) >= a), 25.0)


def laco(s, tol, phi, dm) -> tuple[int, float]:
    piso, ycg, n = _piso(s), _piso(s), 2
    for _ in range(12):
        a = _as(s, max(ycg, piso))
        n = max(2, math.ceil((1.0 - tol) * a / _area(1, phi) - 1e-9))
        novo = max(_cg(n, phi, s, dm), piso)
        if abs(novo - max(ycg, piso)) < 1e-6:
            break
        ycg = novo
    return n, phi


def direta(s, tol, dm, phi_apoio: float = 0.0) -> tuple[int, float]:
    piso = _piso(s)
    if phi_apoio:
        n0 = max(2, math.ceil((1.0 - tol) * _as(s, piso) / _area(1, phi_apoio) - 1e-9))
        cands = [(n, phi_apoio) for n in range(n0, n0 + 12)]
    else:
        cands = list(dm.TABELA_BARRAS_TQS)
    for n, phi in cands:
        a = _as(s, max(_cg(n, phi, s, dm), piso))
        if _area(n, phi) >= (1.0 - tol) * a - 1e-9:
            return n, phi
    return cands[-1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--tol", type=float, default=0.032)
    ap.add_argument("--apoio", action="store_true")
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args(argv)
    from estructo.vigas import dimensionamento as dm
    secoes = []
    for pasta in a.pastas:
        obra = os.path.basename(os.path.normpath(pasta))
        for arq in sorted(glob.glob(os.path.join(pasta, "**", "VIGAS", "RELDTFNG.LST"), recursive=True)):
            planta = os.path.basename(os.path.dirname(os.path.dirname(arq)))
            for s in ler(arq):
                s["rot"] = f"{obra}/{planta}/{s['viga']}/{s['vao']}/{s['lado']}"
                s["chave"] = (obra, planta, s["viga"], s["apoio"])
                secoes.append(s)
    pre = {id(s): bitola_predim(s, a.tol, dm) for s in secoes}
    por_apoio: dict = {}
    for s in secoes:
        por_apoio.setdefault(s["chave"], []).append(s)
    phi_apoio = {}
    for ss in por_apoio.values():
        mx = max(pre[id(s)] for s in ss)
        for s in ss:
            phi_apoio[id(s)] = mx if (a.apoio and len(ss) == 2) else 0.0
    ok_pre = sum(1 for s in secoes if abs((phi_apoio[id(s)] or pre[id(s)]) - s["fi_predim"]) < 1e-6)
    print(f"{len(secoes)} negativos sem As′ (tolerância {a.tol:.3f}, bitola do apoio {'sim' if a.apoio else 'não'})")
    print(f"  bitola pré-dimensionada = a listada: {ok_pre}/{len(secoes)}")
    for nome in ("direta", "predim"):
        erradas = []
        for s in secoes:
            alvo = s["passos"][-1]
            if nome == "direta":
                r = direta(s, a.tol, dm, phi_apoio[id(s)])
            else:
                r = laco(s, a.tol, phi_apoio[id(s)] or pre[id(s)], dm)
            if r != alvo:
                erradas.append((s["rot"], r, alvo))
        print(f"  {nome:7s}: barras iguais ao TQS {len(secoes) - len(erradas)}/{len(secoes)}")
        if a.lista:
            for rot, r, alvo in erradas:
                print(f"      {rot}: {r[0]} ø{r[1]:g} × TQS {alvo[0]} ø{alvo[1]:g}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
