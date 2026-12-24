"""Barras positivas das nervuradas, Estructo × TQS (D-2733): cada nervura e cada tira maciça em volta de um furo, com o momento e a
armadura necessária ao lado dos da faixa do FOR####.FAP em que ela cai. Só leitura.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/faixas_positivas_fap_tqs.py <pasta TQS> <planta> [<planta> ...] [--tudo]
     sem --tudo, só as linhas com o aço mais de 2 % diferente.

O Mk do FAP vem por metro da largura da peça, sem o γf; na faixa em T das nervuras da bidirecional é o da faixa inteira (D-2641). A
nervura da unidirecional (retângulo) e a tira maciça são faixas de uma linha só.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def da_barra(regs, laje: int, d: str, coord: float, meio: float, b: float) -> dict | None:
    """A faixa do FAP com aço da `laje` na direção `d` que contém a linha de coordenada `coord` e a posição `meio` (m), a de largura de
    peça mais perto de `b` (m)."""
    u, t = ("x", "y") if d == "x" else ("y", "x")
    regs = [{**q, u: q[u] - q["comp"]} if round(q["ang"]) in (180, 270) else q for q in regs]      # gravada da outra ponta
    achadas = [q for q in regs if q["laje"] == laje and q["b"] > 0 and (round(q["ang"]) % 180 == 0) == (d == "x")
               and abs(q[t] / 100 - coord) <= q["larg"] / 200 + 0.012 and q[u] / 100 - 0.02 <= meio <= (q[u] + q["comp"]) / 100 + 0.02]
    return min(achadas, key=lambda q: (abs(q["b"] / 100 - b) > 0.012, q["comp"], abs(q[t] / 100 - coord)), default=None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("plantas", nargs="+")
    ap.add_argument("--tudo", action="store_true")
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.lajes import processamento as pl
    from tools.bench.diag_grelha_regiao import _projeto
    from tools.bench.faixas_nervuras_tqs import registros

    projeto, edificio = _projeto(a.pasta, {})
    for planta in a.plantas:
        pav = next(p for p in edificio.pavimentos if p.nome.upper() == planta.upper())
        regs = registros(next((Path(a.pasta) / planta).glob("*.FAP")).read_bytes())
        difs = []
        print(f"##### {planta}\nlaje dir  linha   b(cm)  Md Estructo × TQS (kN·m)  As nec. Estructo × TQS (cm²)   dif.")
        for lp in sorted(pl.processar_pavimento(projeto, edificio, pav.id).lajes.values(), key=lambda x: x.nome):
            if lp.nervurada is None:
                print(lp.nome, lp.erro or "não é nervurada")
                continue
            for d, ns in lp.nervurada.nervuras.items():
                g0, g1 = lp.painel.faces(d)
                for n in ns:
                    s = lp.nervurada.secoes.get(d)
                    b = n.faixa or s.bw_minima or s.bw
                    de, ate = (g if p is None else p for g, p in zip((g0, g1), n.pontas))
                    q = da_barra(regs, int(lp.nome.lstrip("L")), d, n.coord, (de + ate) / 2, b)
                    if q is None:
                        print(f"{lp.nome} {d} {n.coord:.3f} sem faixa no TQS")
                        continue
                    k = b / (q["b"] / 100)                        # as tiras encostadas que o Estructo junta (D-2558)
                    md, as_t = q["mk"] * 1.4 * 9.80665 * q["b"] / 100 * k, q["as_"] * k
                    difs.append(100 * (n.as_necessaria / as_t - 1))
                    if a.tudo or abs(difs[-1]) > 2.0:
                        print(f"{lp.nome:4} {d} {n.coord:7.3f} {b * 100:5.1f} {n.md:9.2f} {md:9.2f} {n.as_necessaria:12.3f} {as_t:9.3f} "
                              f"{difs[-1]:+7.1f} %")
        if difs:
            print(f"{len(difs)} barras, {sum(abs(v) <= 2.0 for v in difs)} até 2 %; de {min(difs):+.1f} a {max(difs):+.1f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
