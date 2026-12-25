"""V e M de uma viga, trecho a trecho e caso a caso: pórtico do TQS resolvido por `portico_se_tqs.py` × pórtico do Estructo.

Uso (na pasta do repositório; os .pkl ficam fora dele):
    python tools/bench/viga_se_tqs_estructo.py <tqs.pkl> <estructo.pkl> V816 PENTHOUSE_02 FOR0010 39.65 9.90 39.65 15.1 59.03

- tqs.pkl: a saída do `portico_se_tqs.py` (casos VTN com --mult 3; vento com --mult 1);
- estructo.pkl: (snapshot, resultados, edifício) do pórtico a comparar: o VTN (`pilares_do_modelo._vtn`) nas verticais;
- viga, parte do nome da planta, parte do nome do .GRE, pontas do eixo (m) e a cota do piso.
Sinais: M positivo traciona embaixo; V = dM/dx, com x da primeira para a segunda ponta. Saída em kN e m.
"""
from __future__ import annotations

import argparse
import pickle

import numpy as np

TF = 9.80665
CASOS = {13: "PP", 14: "Permanente", 15: "Variável", 5: "Hiperestático de protensão", 7: "Vento 90°", 9: "Vento 0°"}


def do_tqs(t, gre, p0, p1, cota, tol=0.12):
    """[(x0, x1, V0, M0, V1, M1)] das barras da viga (material 1, h ≥ 0,30, no eixo p0–p1), um valor por caso."""
    piso = next(p for p in t["pisos"] if gre in p["arq"])
    _z, f, _u = min(piso["pos"], key=lambda q: abs(q[0] - cota))
    p0, p1 = np.array(p0), np.array(p1)
    comp = np.linalg.norm(p1 - p0)
    d = (p1 - p0) / comp
    n = np.array([d[1], -d[0]])
    y = np.cross(np.append(d, 0.0), [0.0, 0.0, 1.0])
    saida = []
    for q in range(len(piso["bids"])):
        a, b = piso["pi"][q], piso["pj"][q]
        if piso["mat"][q] != 1 or piso["h"][q] < 0.3 or abs(a[2] - b[2]) > 0.01:
            continue
        sa, sb = (a[:2] - p0) @ d, (b[:2] - p0) @ d
        if max(abs((a[:2] - p0) @ n), abs((b[:2] - p0) @ n)) > tol or min(sa, sb) < -0.01 or max(sa, sb) > comp + 0.01:
            continue
        r, e = piso["R"][q], f[q] * TF
        i, j = (0, 6) if sb > sa else (6, 0)
        saida.append((min(sa, sb), max(sa, sb), (r.T @ e[i:i + 3])[2], -(r.T @ e[i + 3:i + 6]).T @ y,
                      -(r.T @ e[j:j + 3])[2], (r.T @ e[j + 3:j + 6]).T @ y))
    return sorted(saida, key=lambda o: o[0])


def do_estructo(snap, resultados, edificio, nome, planta, cota, casos):
    nos = {x.id: x for x in snap.nos}
    pav = next(p for p in edificio.pavimentos if planta in p.nome)
    viga = next(v for v in pav.vigas if v.nome == nome)
    barras = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == viga.id and b.tipo != "elo_rigido"
              and abs(nos[b.no_i].z - cota) < 0.05]
    saida = []
    for b in sorted(barras, key=lambda b: b.origem[0].intervalo or (0, 0)):
        e = np.array([resultados[c].esforcos[b.id] for c in casos])
        saida.append((*b.origem[0].intervalo, e[:, 2], e[:, 4], -e[:, 8], -e[:, 10]))
    return saida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for x in ("tqs", "estructo", "viga", "planta", "gre"):
        ap.add_argument(x)
    for x in ("x0", "y0", "x1", "y1", "cota"):
        ap.add_argument(x, type=float)
    a = ap.parse_args()
    with open(a.tqs, "rb") as f:
        t = pickle.load(f)
    with open(a.estructo, "rb") as f:
        snap, resultados, edificio = pickle.load(f)
    casos = [CASOS[c] for c in t["casos"] if c in CASOS]
    colunas = [k for k, c in enumerate(t["casos"]) if c in CASOS]
    np.set_printoptions(precision=1, suppress=True, linewidth=200)
    print(f"{a.viga}: {casos}")
    for o in do_tqs(t, a.gre, (a.x0, a.y0), (a.x1, a.y1), a.cota):
        print(f"  TQS      {o[0]:6.3f}–{o[1]:6.3f} V {o[2][colunas]} M {o[3][colunas]} → {o[5][colunas]}")
    for o in do_estructo(snap, resultados, edificio, a.viga, a.planta, a.cota, casos):
        print(f"  Estructo {o[0]:6.3f}–{o[1]:6.3f} V {o[2]} M {o[3]} → {o[5]}")


if __name__ == "__main__":
    main()
