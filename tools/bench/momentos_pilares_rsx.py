"""Momentos das pontas dos lances de pilar, caso a caso: pórtico do Estructo × FOR*.RSX do TQS (VI.11z17, 16/12/2026).

Para decompor os «|M| eixo de menor momento» fora da meta: em cada lance do pilar pedido, o momento nas duas pontas
(pé, topo) nos dois eixos globais, para PP, Permanente e Variável, no VTN do Estructo e nos casos «- VTN» do TQS.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/momentos_pilares_rsx.py <pasta TQS> --guardar /tmp/portico.pkl P9 P8
    python tools/bench/momentos_pilares_rsx.py <pasta TQS> --de /tmp/portico.pkl P9
Os momentos do TQS (eixos locais da barra) vêm em módulo, com sinal, em tf·m × 9,80665; os do Estructo em kN·m
(Mx, My globais). Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665
CASOS = (("PP", "Peso Próprio - VTN"), ("Permanente", "Cargas permanentes - VTN"),
         ("Variável", "Cargas acidentais - VTN"))


def portico(pasta: str):
    from pathlib import Path

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    p = pm.portico_resolvido(projeto, edificio, "diagnóstico")
    snap, res = getattr(p, "vtn", None) or (p[0], p[1])
    # o principal ao lado (os casos de vento do TQS, 5 a 8, são do pórtico principal)
    return {"snap": snap, "res": res, "snap_principal": p[0], "res_principal": p[1],
            "nomes": {x.id: x.nome for x in edificio.pilares}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("pilares", nargs="+")
    ap.add_argument("--guardar")
    ap.add_argument("--de")
    a = ap.parse_args()
    if a.de:
        with open(a.de, "rb") as fh:
            d = pickle.load(fh)
    else:
        d = portico(a.pasta)
        if a.guardar:
            with open(a.guardar, "wb") as fh:
                pickle.dump(d, fh)
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.combinacoes import CombinacaoAnalise, _barras_de_pilar
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.tqs import portico_rsx as pr
    snap, res, nomes = d["snap"], d["res"], d["nomes"]
    f_por, f_rsx, f_bar = pr.arquivos(a.pasta)
    por = pr.ler_por(f_por.read_bytes())
    casos_t = pr.ler_rsx(f_rsx, len(por.barras))
    ids = {getattr(c, "id", c) for c in snap.casos}
    est = {}
    for caso, _t in CASOS:
        if caso not in ids:
            continue
        comb = CombinacaoAnalise(caso, cb.CARACTERISTICA, ((caso, 1.0),), "diag")
        for e in cm.esforcos_de_pilares(snap, res, [comb]):
            if e.estacao in ("base", "topo"):
                est[(nomes.get(e.pilar, e.pilar), e.lance, e.estacao, caso)] = (e.cota, e.N, e.Mx, e.My)
    barras = _barras_de_pilar(snap)
    for nome in a.pilares:
        pid = next(k for k, v in nomes.items() if v == nome)
        lances = sorted({k[1] for k in est if k[0] == nome}, key=lambda la: est[(nome, la, "base", "PP")][0])
        for k, la in enumerate(lances, start=1):
            bs = barras[(pid, la)]
            p0 = snap.no(bs[0].no_i)
            z0, z1 = est[(nome, la, "base", "PP")][0], est[(nome, la, "topo", "PP")][0]
            print(f"{nome} lance {k} ({z0:.2f} a {z1:.2f}), x {p0.x:.3f} y {p0.y:.3f}")
            for caso, titulo in CASOS:
                if (nome, la, "base", caso) not in est:
                    continue
                ib = por.titulos.index(titulo)
                tr = [t for t in pr.trechos_de_pilar(por, casos_t[ib])
                      if abs(t.x - p0.x) < 0.15 and abs(t.y - p0.y) < 0.15 and t.z_base > z0 - 0.05
                      and t.z_topo < z1 + 0.05]
                tr.sort(key=lambda t: t.z_base)
                eb, et = est[(nome, la, "base", caso)], est[(nome, la, "topo", caso)]
                txt_t = " | ".join(f"My {t.my[0] * TF:6.2f} {t.my[1] * TF:6.2f}  Mz {t.mz[0] * TF:6.2f} {t.mz[1] * TF:6.2f}"
                                   for t in tr) or "sem barra"
                print(f"  {caso:10s} E Mx {eb[2]:6.2f} {et[2]:6.2f}  My {eb[3]:6.2f} {et[3]:6.2f}   T {txt_t}")


if __name__ == "__main__":
    main()
