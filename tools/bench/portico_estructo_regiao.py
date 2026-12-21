"""Barras do pórtico espacial do Estructo numa região de um piso, com os esforços de um caso (VI.11d2d).

Par do `portico_tqs_regiao.py` (TQS): no modelo de transição da obra-padrão (`tools/obra_padrao_trans_tqs.py`, sem
passar pelo TQS), resolve o pórtico como o processamento global (`pilares_do_modelo.portico_resolvido`, VTN quando
houver) e lista as barras com as duas pontas na caixa (x, y) e na cota (± 0,6 m; DZ=… muda a faixa, para pegar os lances de pilar): tipo, motivo, nós e as 12 forças
locais das pontas (kN, kN·m), e os deslocamentos dos nós (mm, mrad). Elos rígidos aparecem sem esforço.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/portico_estructo_regiao.py <tipos> <caso> <cota> <xmin> <xmax> <ymin> <ymax> [chave=valor ...]
    GUARDAR=/tmp/p.pk ...   guarda o pórtico; LER=/tmp/p.pk ... usa o guardado (os critérios então não valem).
Sem caso conhecido, lista os casos. Os dados ficam fora do repositório.
"""
from __future__ import annotations

import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _portico(tipos: int, extra: list[str]):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Criterio
    from tools.obra_padrao_trans_tqs import projeto_transicao
    proj = projeto_transicao(tipos)
    e = proj.edificios[0]
    for a in extra:
        k, v = a.split("=")
        proj.criterios.append(Criterio(k, float(v), "edifício", e.id))
    p = pm.portico_resolvido(proj, e, "diagnóstico")
    snap, res = getattr(p, "vtn", None) or (p[0], p[1])
    return snap, res


def main(argv: list[str]) -> None:
    if os.environ.get("LER"):
        with open(os.environ["LER"], "rb") as fh:
            snap, res = pickle.load(fh)
    else:
        snap, res = _portico(int(argv[0]), argv[7:])
        if os.environ.get("GUARDAR"):
            with open(os.environ["GUARDAR"], "wb") as fh:
                pickle.dump((snap, res), fh)
    caso = argv[1]
    if caso not in res:
        print("casos:", ", ".join(sorted(res)))
        return
    cota, x0, x1, y0, y1 = map(float, argv[2:7])
    r = res[caso]

    def dentro(n):
        p = snap.no(n)
        return x0 <= p.x <= x1 and y0 <= p.y <= y1 and abs(p.z - cota) <= float(os.environ.get("DZ", "0.6"))

    vistos = set()
    for b in sorted(snap.barras, key=lambda b: (b.tipo, b.id)):
        if not (dentro(b.no_i) and dentro(b.no_j)):
            continue
        a, c = snap.no(b.no_i), snap.no(b.no_j)
        mot = b.origem[0].motivo if b.origem else ""
        e = r.esforcos.get(b.id)
        txt = ("  i " + " ".join(f"{v:8.2f}" for v in e[:6]) + "  j " + " ".join(f"{v:8.2f}" for v in e[6:])) if e \
            else ""
        print(f"{b.tipo:12s} {mot[:28]:28s} {b.no_i[-6:]}({a.x:.3f};{a.y:.3f};{a.z:.2f}) → "
              f"{b.no_j[-6:]}({c.x:.3f};{c.y:.3f};{c.z:.2f}){txt}")
        vistos.update((b.no_i, b.no_j))
    for n in sorted(vistos, key=lambda n: (snap.no(n).x, snap.no(n).y)):
        p, d = snap.no(n), r.deslocamentos.get(n)
        if d:
            print(f"nó {n[-6:]} ({p.x:.3f};{p.y:.3f}) " + " ".join(f"{v * 1000:8.4f}" for v in d))


if __name__ == "__main__":
    main(sys.argv[1:])
