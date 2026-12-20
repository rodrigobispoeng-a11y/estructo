"""Cargas de um caso do pórtico numa região de um piso: TQS (FOR*.POR) × Estructo (pickle do momentos_pilares_rsx)
(VI.11c2c, D-2368, 20/12/2026).

Para decompor um momento de pilar fora da meta apertada: soma Fz e os momentos em torno de um ponto (x0, y0) de todas
as cargas do caso (nodais, distribuídas e concentradas nas barras) com z entre cota − 0,4 m (eixo das vigas do Estructo) e cota, e (x, y) na caixa pedida.
- TQS: ``FORCAS`` (par de linhas por nó: «nó 0 0 0 Mx My Mz», «nó Fx Fy Fz») e ``CARREG`` (FUZLL q_i q_j a b, trecho de a a b, barra inteira sem trecho;
  FCZLL/MCXLL/MCYLL valor, 0, posição), em tf e tf·m, × 9,80665.
- Estructo: `CargaBarra` (q constante), `CargaConcentrada` (posição, força, momento), `CargaNodal`, em kN e kN·m.
Uso (na pasta do repositório):
    python tools/bench/cargas_portico_regiao.py <FOR0001.POR> <caso TQS 1-based> <pickle> <caso Estructo> \
        cota xmin xmax ymin ymax [x0 y0]
"""
from __future__ import annotations

import math
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TF = 9.80665


def ler_por(caminho: str, caso: int):
    with open(caminho, encoding="latin-1") as fh:
        linhas = fh.read().splitlines()
    nos, barras = {}, {}
    i = 0
    while i < len(linhas):
        t = linhas[i].split()
        if t and t[0] == "NOS":
            for k in range(int(t[1])):
                p = linhas[i + 1 + k].split()
                nos[int(p[0])] = tuple(map(float, p[1:4]))
            i += int(t[1])
        elif t and t[0] == "BARRAS":
            n, k, j = int(t[1]), 0, i + 1
            while k < n:
                p = linhas[j].split()
                if len(p) >= 3 and p[1].isdigit() and p[2].isdigit() and int(p[0]) not in barras:
                    barras[int(p[0])] = (int(p[1]), int(p[2]))
                    k += 1
                j += 1
            i = j - 1
        i += 1
    # o bloco do caso
    inicios = [k for k, ln in enumerate(linhas) if ln.split()[:1] == ["CASO"]]
    a = inicios[caso - 1]
    b = inicios[caso] if caso < len(inicios) else len(linhas)
    cargas = []          # (x, y, z, fz, mx, my) em kN, kN·m
    k = a
    while k < b:
        t = linhas[k].split()
        if t[:1] == ["FORCAS"]:
            for m in range(int(t[1]) // 2):          # o número conta as linhas (2 por nó)
                l1, l2 = linhas[k + 1 + 2 * m].split(), linhas[k + 2 + 2 * m].split()
                no = int(l1[0])
                x, y, z = nos[no]
                cargas.append((x, y, z, float(l2[3]) * TF, float(l1[4]) * TF, float(l1[5]) * TF))
            k += int(t[1])
        elif t[:1] == ["CARREG"]:
            j = k + 1
            while j < b and len(linhas[j].split()) >= 3 and linhas[j].split()[1] in (
                    "FUZLL", "FCZLL", "MCXLL", "MCYLL", "FCXLL", "FCYLL", "MCZLL", "FUXLL", "FUYLL"):
                p = linhas[j].split()
                ni, nj = barras[int(p[0])]
                (xi, yi, zi), (xj, yj, zj) = nos[ni], nos[nj]
                L = math.dist((xi, yi, zi), (xj, yj, zj))
                if p[1] == "FUZLL":
                    q1, q2 = float(p[2]), float(p[3])
                    ini, fim = (float(p[4]), float(p[5])) if len(p) >= 6 else (0.0, 0.0)
                    if fim <= ini:                              # sem trecho: a barra inteira
                        ini, fim = 0.0, L
                    n = 20
                    for s in range(n):
                        u = (s + 0.5) / n
                        f = (ini + u * (fim - ini)) / L
                        q = q1 + (q2 - q1) * u
                        cargas.append((xi + f * (xj - xi), yi + f * (yj - yi), zi + f * (zj - zi),
                                       q * (fim - ini) / n * TF, 0, 0))
                elif p[1] in ("FCZLL", "MCXLL", "MCYLL"):
                    v, pos = float(p[2]), float(p[4])
                    f = pos / L if L else 0.0
                    pt = (xi + f * (xj - xi), yi + f * (yj - yi), zi + f * (zj - zi))
                    fz = v * TF if p[1] == "FCZLL" else 0.0
                    mx = v * TF if p[1] == "MCXLL" else 0.0
                    my = v * TF if p[1] == "MCYLL" else 0.0
                    cargas.append((*pt, fz, mx, my))
                j += 1
            k = j - 1
        k += 1
    return cargas


def ler_estructo(caminho: str, caso: str):
    with open(caminho, "rb") as fh:
        d = pickle.load(fh)
    s = d["snap"]
    nos = {n.id: (n.x, n.y, n.z) for n in s.nos}
    barras = {b.id: (nos[b.no_i], nos[b.no_j]) for b in s.barras}
    cargas = []
    for c in s.cargas:
        if c.caso != caso or c.trecho is not None:
            continue
        pi, pj = barras[c.barra_id]
        L = math.dist(pi, pj)
        n = 20
        for k in range(n):
            f = (k + 0.5) / n
            cargas.append((*[a + f * (b - a) for a, b in zip(pi, pj)], c.q[2] * L / n, 0.0, 0.0))
    for c in s.cargas_concentradas:
        if c.caso != caso:
            continue
        pi, pj = barras[c.barra_id]
        L = math.dist(pi, pj)
        f = c.posicao / L if L else 0.0
        cargas.append((*[a + f * (b - a) for a, b in zip(pi, pj)], c.forca[2], c.momento[0], c.momento[1]))
    for c in s.cargas_nodais:
        if c.caso != caso:
            continue
        cargas.append((*nos[c.no], c.forca[2], c.momento[0], c.momento[1]))
    return cargas


def resumo(cargas, cota, xmin, xmax, ymin, ymax, x0, y0):
    fz = mx = my = 0.0
    for x, y, z, f, m1, m2 in cargas:
        if not (cota - 0.4 <= z <= cota + 0.05) or not (xmin - 1e-6 <= x <= xmax + 1e-6 and ymin - 1e-6 <= y <= ymax + 1e-6):
            continue
        fz += f
        mx += m1 + f * (y - y0)          # momento em torno do eixo x pelo ponto (x0, y0)
        my += m2 - f * (x - x0)
    return fz, mx, my


def main() -> None:
    por, caso_t, pkl, caso_e, *num = sys.argv[1:]
    cota, xmin, xmax, ymin, ymax, *ref = map(float, num)
    x0, y0 = ref if ref else (0.5 * (xmin + xmax), 0.5 * (ymin + ymax))
    t = resumo(ler_por(por, int(caso_t)), cota, xmin, xmax, ymin, ymax, x0, y0)
    e = resumo(ler_estructo(pkl, caso_e), cota, xmin, xmax, ymin, ymax, x0, y0)
    print(f"região z={cota} x[{xmin},{xmax}] y[{ymin},{ymax}] em torno de ({x0}, {y0})")
    for nome, a, b in zip(("Fz (kN)", "Mx (kN·m)", "My (kN·m)"), t, e):
        print(f"  {nome:10s} TQS {a:10.3f}  Estructo {b:10.3f}  E/T {b / a if abs(a) > 1e-9 else float('nan'):.4f}")


if __name__ == "__main__":
    main()
