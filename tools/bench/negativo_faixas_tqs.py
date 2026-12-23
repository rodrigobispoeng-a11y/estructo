"""Confere o negativo das bidirecionais por faixa (D-2692) com o FAN do TQS: em cada apoio dos modelos-padrão, o aço necessário do Estructo
nas faixas maciças (cm² na faixa) e nas nervuras (cm² por nervura) ao lado do As da faixa do TQS que cobre a mesma linha. Só leitura.

Uso: python tools/bench/negativo_faixas_tqs.py <FOR0003.FAN> [--geometria]      (sem a opção, o modelo-padrão de lajes)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fan")
    ap.add_argument("--geometria", action="store_true")
    a = ap.parse_args(argv)
    from faixas_nervuras_tqs import registros

    from estructo.lajes import processamento as pl
    from estructo.modelo import Criterio
    from tools.obra_padrao_geo_tqs import projeto_geometria
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    # as faixas armadas nas nervuras e nas faixas maciças (b = 100 cm é o capitel, por metro)
    regs = [r for r in registros(Path(a.fan).read_bytes()) if r["as_"] > 0 and 0 < r["b"] < 99]
    proj = projeto_geometria() if a.geometria else projeto_lajes()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("lajes_altura_util_camadas_tqs", True, "edifício", ed.id))
    lajes = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes
    total = fora = 0
    print("laje lado   linha(m)  faixa(cm)     As    As TQS    dif.")
    for lp in sorted(lajes.values(), key=lambda q: q.nome):
        for lado, na in sorted((lp.nervurada.negativos_faixas if lp.nervurada else {}).items()):
            d, k = lado[0], int(lado[1])
            u, t = ("x", "y") if d == "x" else ("y", "x")
            apoio = lp.painel.faces(d)[k] * 100
            cams = [c for c in lp.dimensionamento.camadas if c.lado == lado and c.regioes]
            for tr in na.trechos:
                if not cams:                             # guardado pela vizinha: sai na laje dela
                    continue
                # a largura toda da região: o aço da nervura concentrado ao lado de uma faixa maciça é o dela inteiro
                feitas = [(c, r) for c in cams for r in c.regioes if r[0] - 1e-6 <= tr.coord <= r[1] + 1e-6]
                c, r = feitas[0]
                largura = tr.b or (r[1] - r[0] if "concentrado" in c.regra_min else lp.nervurada.secoes[d].intereixo)
                deles = [q for q in regs if (round(q["ang"]) % 180 == 0) == (d == "x") and abs(q[t] - tr.coord * 100) <= q["larg"] / 2 + 1
                         and q[u] - 10 <= apoio <= q[u] + q["comp"] + 10 and (q["bf"] > q["b"]) == (not tr.b)]
                if not deles:
                    print(f"{lp.nome:4s} {lado}  {tr.coord:9.3f}  sem faixa no TQS")
                    continue
                q = min(deles, key=lambda q: abs(q[t] - tr.coord * 100) if tr.b else q["larg"])
                nosso, dif = c.as_necessaria * largura, 100 * (c.as_necessaria * largura / q["as_"] - 1)
                total, fora = total + 1, fora + (abs(dif) > 2.0)
                print(f"{lp.nome:4s} {lado}  {tr.coord:9.3f}  {tr.b * 100:9.1f}  {nosso:7.3f}  {q['as_']:7.3f}  {dif:+6.2f} %{'  <<' if abs(dif) > 2 else ''}")
    print(f"{total} trechos, {fora} fora de 2 %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
