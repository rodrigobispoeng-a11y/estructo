"""Carga do pilar que nasce em viga na grelha da planta: Estructo × .GRE do TQS, por caso (VI.11z11, 15/12/2026).

Monta o projeto como o `tools/validar_obra.py` (mesmos critérios do TQS), resolve o pórtico espacial como o
processamento global e imprime, para cada pilar que nasce em viga: a normal na base do primeiro lance no pórtico
enrijecido (D-1055, a carga que o processamento global leva à grelha) e, ao lado, a carga concentrada (FCZ) que o TQS pôs na barra da viga no .GRE da planta (caso a caso, tf). Serve para saber se
a diferença de uma viga de transição está na carga do pilar (ex.: obra-padrão, P16 na V5 da Transição).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/carga_pilar_nascendo.py <pasta TQS> "Transição" [--criterio K=V]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665


def cargas_gre(pasta: str, planta: str) -> dict[int, list[tuple[int, float]]]:
    """{caso: [(barra, FCZ em tf)]} das cargas concentradas em barra do FOR*M.GRE da planta."""
    gre = sorted(glob.glob(os.path.join(pasta, planta, "FOR*M.GRE")))
    saida: dict[int, list[tuple[int, float]]] = {}
    if not gre:
        return saida
    caso = None
    with open(gre[0], encoding="latin-1") as f:
        for linha in f:
            p = linha.split()
            if p[:1] == ["CASO"] and len(p) > 1:
                caso = int(p[1])
            elif caso is not None and len(p) >= 3 and p[1].startswith("FCZ"):
                saida.setdefault(caso, []).append((int(p[0]), float(p[2])))
    return saida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    for caso, lista in sorted(cargas_gre(a.pasta, a.planta).items()):
        print(f"TQS NC{caso}: " + "; ".join(f"barra {b} {f:.3f} tf" for b, f in lista))

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.analitico import pilares_nascendo as pn
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.bench.diag_grelha_regiao import _projeto
    extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
    projeto, edificio = _projeto(a.pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == a.planta.strip().upper())
    pilares = pn.nascendo_na_planta(edificio, pav.id)
    print("Pilares que nascem em viga ou laje na planta:", ", ".join(p.nome for p in pilares) or "nenhum")
    portico = pm.portico_resolvido(projeto, edificio, "diagnóstico")
    normais = pn.normais_do_portico(edificio, portico)
    for p in pilares:
        for caso, n in sorted(normais.get(p.id, {}).items()):
            print(f"  {p.nome} pórtico (enrijecido se houver) {caso:28s} N = {n / TF:8.3f} tf")


if __name__ == "__main__":
    main()
