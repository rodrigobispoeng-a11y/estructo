"""Momentos de uma viga no pórtico, caso a caso: pórtico do Estructo × FOR*.RSX do TQS (VI.11z28, 19/12/2026).

Para decompor um «Mk mín/máx: maior diferença nos 13 pontos» fora da meta quando a envoltória da viga vem do pórtico
(modelo IV): nos nós das barras de viga do TQS na linha da viga pedida (mesmo nível, até 15 cm da linha), o momento
fletor de cada caso (PP, permanentes, acidentais, ventos) do TQS e do Estructo no mesmo ponto.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/momentos_vigas_rsx.py <pasta TQS> --guardar /tmp/portico.pkl "Transição:V5" --vao 0:5
    python tools/bench/momentos_vigas_rsx.py <pasta TQS> --de /tmp/portico.pkl "Transição:V5" --portico enrijecido
Planta repetida: `--ocorrencia N` (1 = a mais baixa). O pickle é o de `momentos_pilares_rsx.py --guardar` (o mesmo
`portico`). TQS em tf·m × 9,80665 (sinal: tração embaixo +, pelo diagrama do Estructo); Estructo em kN·m. O caso de
empuxo do TQS sai ao lado do «Empuxo» do Estructo. Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tools.bench.momentos_pilares_rsx import TF, portico  # noqa: E402

CASOS_TQS = {"vtn": ("Peso Próprio - VTN", "Cargas permanentes - VTN", "Cargas acidentais - VTN"),
             "enrijecido": ("Peso Próprio", "Cargas permanentes", "Cargas acidentais"),
             "principal": ("Peso Próprio", "Cargas permanentes", "Cargas acidentais")}
VENTOS = ("Vento (1) 90°", "Vento (2) 270°", "Vento (3) 0°", "Vento (4) 180°")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("viga", help="«Planta:Viga», ex. «Transição:V5»")
    ap.add_argument("--guardar")
    ap.add_argument("--de")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    ap.add_argument("--portico", choices=("vtn", "enrijecido", "principal"), default="enrijecido")
    ap.add_argument("--vao", default="", metavar="S0:S1", help="trecho da viga (abscissa do diagrama do Estructo)")
    ap.add_argument("--vigas", help="pickle do diag_vigas_obra.py: o eixo da viga (pórtico com trecho rígido "
                                     "horizontal, ligação no pilar)")
    ap.add_argument("--diagramas", action="store_true", help="imprime os diagramas do Estructo no trecho")
    ap.add_argument("--ocorrencia", type=int, default=None,
                    help="planta repetida: a ocorrência da viga (1 = a mais baixa; VI.11d3c, 22/12/2026)")
    a = ap.parse_args()
    if a.de:
        with open(a.de, "rb") as fh:
            d = pickle.load(fh)
    else:
        d = portico(a.pasta, {k.strip(): float(v) for k, v in (c.split("=", 1) for c in a.criterio)})
        if a.guardar:
            with open(a.guardar, "wb") as fh:
                pickle.dump(d, fh)
    from estructo.analitico.combinacoes import CombinacaoAnalise
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.tqs import portico_rsx as pr
    from estructo.vigas import leitura as lt
    if a.portico == "vtn":
        snap, res = d["snap"], d["res"]
    else:
        snap, res = d.get(f"snap_{a.portico}"), d.get(f"res_{a.portico}")
        if snap is None:
            snap, res = d["snap_principal"], d["res_principal"]
            print(f"sem pórtico {a.portico}: o principal")
    planta, nome = a.viga.split(":")
    vid = d["vigas"].get((planta.strip().upper(), nome.strip()))
    if vid is None:
        sys.exit(f"viga {a.viga} não achada")
    pav_id, viga_id = vid
    casos_e = [getattr(c, "id", c) for c in snap.casos]
    print("casos do Estructo:", casos_e)
    combs = [CombinacaoAnalise(c, cb.CARACTERISTICA, ((c, 1.0),), "diag") for c in casos_e]
    eixo = None
    if a.vigas:
        with open(a.vigas, "rb") as fh:
            eixo = pickle.load(fh)[planta.strip().upper()][nome.strip()].entrada.eixo
    barras = lt.barras_da_viga(snap, viga_id, lt.PORTICO, a.ocorrencia)
    if eixo is None and any(b.offset_i or b.offset_j for b in barras):       # VI.11b2c3: viga reta, pelos nós das pontas
        eixo = tuple((n.x, n.y) for n in (snap.no(barras[0].no_i), snap.no(barras[-1].no_j)))
    esf = lt.esforco_do_solver(snap, res, combs, viga_id, tipo=lt.PORTICO, ocorrencia=a.ocorrencia, eixo=eixo)
    p_ini = snap.no(barras[0].no_i)
    p_fim = snap.no(barras[-1].no_j)
    z = p_ini.z
    u = np.array([p_fim.x - p_ini.x, p_fim.y - p_ini.y])
    comp = float(np.hypot(*u))
    u = u / comp
    # o diagrama do Estructo começa em s0 (abscissa do nó inicial); a projeção dos nós do TQS na mesma linha
    s0 = esf.diagramas[0].x[0]
    f_por, f_rsx, _ = pr.arquivos(a.pasta)
    por = pr.ler_por(f_por.read_bytes())
    casos_t = pr.ler_rsx(f_rsx, len(por.barras))
    vb = []
    for bid, (ni, nj) in por.barras.items():
        (xi, yi, zi), (xj, yj, zj) = por.nos[ni], por.nos[nj]
        if abs(zi - z) > 0.05 or abs(zj - z) > 0.05:
            continue
        si = (xi - p_ini.x) * u[0] + (yi - p_ini.y) * u[1]
        sj = (xj - p_ini.x) * u[0] + (yj - p_ini.y) * u[1]
        di = abs(-(xi - p_ini.x) * u[1] + (yi - p_ini.y) * u[0])
        dj = abs(-(xj - p_ini.x) * u[1] + (yj - p_ini.y) * u[0])
        if di < 0.15 and dj < 0.15 and -0.5 < min(si, sj) and max(si, sj) < comp + 0.5 and abs(sj - si) > 1e-3:
            vb.append((min(si, sj), max(si, sj), bid, si > sj))
    vb.sort()
    s_min, s_max = (float(x) for x in a.vao.split(":")) if a.vao else (-1e9, 1e9)
    # VI.11d3c: o caso de empuxo do TQS («Empuxo...») ao lado, contra o «Empuxo» do Estructo
    nomes_t = CASOS_TQS[a.portico] + VENTOS + tuple(t for t in por.titulos if "empux" in t.lower())
    if a.diagramas:
        for c, dd in zip(casos_e, esf.diagramas):
            print(c, " ".join(f"{x:.3f}:{m:.2f}" for x, m in zip(dd.x, dd.m) if s_min - 0.3 <= x - s0 <= s_max + 0.3))
    for titulo in nomes_t:
        if titulo not in por.titulos:
            continue
        ic = por.titulos.index(titulo)
        caso_e = {"Peso Próprio": "PP", "Cargas permanentes": "Permanente", "Cargas acidentais": "Variável"}.get(
            titulo.replace(" - VTN", ""), "Empuxo" if "empux" in titulo.lower() else None)
        dg = None
        for c, dd in zip(casos_e, esf.diagramas):
            if c == (caso_e or f"Vento {titulo.split()[-1]}"):
                dg = dd
        print(f"== {titulo}  (Estructo: {dg.nome if dg else '—'})")
        for s_a, s_b, bid, inv in vb:
            if s_b < s_min or s_a > s_max:
                continue
            e = casos_t[ic][bid - 1]
            # extremidades: My/Mz local; a viga horizontal flete no eixo local que não é o vertical
            # o eixo de flexão vertical da barra é o de maior momento no peso próprio; M(s) = My_i no início e −My_j
            # no fim (conferido no PP da obra-padrão, Transição V5)
            pp = casos_t[por.titulos.index(nomes_t[0])][bid - 1]
            k = 4 if abs(pp[4]) + abs(pp[10]) >= abs(pp[5]) + abs(pp[11]) else 5
            t_a, t_b = (e[k] * TF, -e[k + 6] * TF) if not inv else (-e[k + 6] * TF, e[k] * TF)
            e_a = float(np.interp(s0 + s_a, dg.x, dg.m)) if dg else float("nan")
            e_b = float(np.interp(s0 + s_b, dg.x, dg.m)) if dg else float("nan")
            print(f"  barra {bid:4d}  s {s_a:6.3f}–{s_b:6.3f}   T {t_a:8.2f} {t_b:8.2f}   E {e_a:8.2f} {e_b:8.2f}")


if __name__ == "__main__":
    main()
