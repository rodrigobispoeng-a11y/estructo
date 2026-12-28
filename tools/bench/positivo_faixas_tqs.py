"""Confere o positivo das bidirecionais (D-2641, D-2644, D-2645) com o FAP do TQS: em cada faixa do arquivo, o aço necessário do Estructo na
mesma linha: cm² por nervura nas nervuras, cm² na faixa junto das vigas e na linha do pilar, cm²/m no capitel. Só leitura.

Uso: python tools/bench/positivo_faixas_tqs.py <FOR####.FAP> [--geometria | --c50]      (sem a opção, o modelo-padrão de lajes; --c50: a Cobertura da
EST-OP-LAJES-C50, FOR0006.FAP)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def faixa_do_estructo(lp, q: dict) -> tuple[str, float] | None:
    """(o que é, As) do Estructo na faixa `q` do TQS da laje `lp`; None: nada na mesma linha."""
    d = "x" if round(q["ang"]) % 180 == 0 else "y"
    u, t = ("x", "y") if d == "x" else ("y", "x")
    c, meio = q[t] / 100, (q[u] + q["comp"] / 2) / 100
    nd = lp.nervurada
    if q["bf"] > q["b"]:                                       # nervuras: a de maior aço da faixa
        ns = [n for n in nd.nervuras[d] if not n.faixa and abs(n.coord - c) <= q["larg"] / 200 + 0.01
              and (n.pontas[0] or -1e9) <= meio <= (n.pontas[1] or 1e9)]
        return ("nervuras", max(n.as_necessaria for n in ns)) if ns else None
    for r in nd.regioes:                                       # capitel: por metro, qualquer que seja a largura da faixa do TQS
        x0, y0, x1, y1 = r.caixa_macica
        t0, t1, u0, u1 = (y0, y1, x0, x1) if d == "x" else (x0, x1, y0, y1)
        if d in r.direcoes and t0 - 0.15 <= c <= t1 + 0.15 and u0 <= meio <= u1:
            return "capitel", r.direcoes[d].as_necessaria * q["b"] / 100
    ns = [n for n in nd.nervuras[d] if n.faixa and abs(n.coord - c) <= 0.05 and (n.pontas[0] or -1e9) <= meio <= (n.pontas[1] or 1e9)]
    return ("linha do pilar" if ns[0].tira_do_pilar else "junto da viga ou do furo", ns[0].as_necessaria) if ns else None


def comparar(lajes: dict, regs: list) -> list[tuple]:
    """[(laje, direção, linha em cm, início, comprimento, o que é, As, As do TQS)]."""
    saida = []
    for q in regs:
        if q["as_"] <= 0 or q["b"] <= 0:
            continue
        lp = lajes.get(f"L{q['laje']}")
        if lp is None or lp.nervurada is None:
            continue
        d = "x" if round(q["ang"]) % 180 == 0 else "y"
        u, t = ("x", "y") if d == "x" else ("y", "x")
        nosso = faixa_do_estructo(lp, q)
        saida.append((lp.nome, d, q[t], q[u], q["comp"], *(nosso or ("sem par", 0.0)), q["as_"]))
    return saida


def lajes_do_modelo(geometria: bool, c50: bool = False) -> dict:
    from estructo.lajes import processamento as pl
    if c50:
        from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50
        proj = projeto_lajes_c50()
        ed = proj.edificios[0]
        return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[-1].id).lajes.values()}
    from tools.obra_padrao_geo_tqs import projeto_geometria
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_geometria() if geometria else projeto_lajes()
    ed = proj.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fap")
    ap.add_argument("--geometria", action="store_true")
    ap.add_argument("--c50", action="store_true")
    a = ap.parse_args(argv)
    from faixas_nervuras_tqs import registros
    linhas = comparar(lajes_do_modelo(a.geometria, a.c50), registros(Path(a.fap).read_bytes()))
    print("laje dir  linha(cm)  início   comp.  faixa                          As   As TQS    dif.")
    fora = 0
    for nome, d, linha, ini, comp, tipo, nosso, tqs in linhas:
        dif = 100 * (nosso / tqs - 1)
        fora += abs(dif) > 2.0
        print(f"{nome:4s} {d}  {linha:9.1f} {ini:8.1f} {comp:7.1f}  {tipo:26s} {nosso:7.3f}  {tqs:7.3f}  {dif:+6.2f} %{'  <<' if abs(dif) > 2 else ''}")
    print(f"{len(linhas)} faixas, {fora} fora de 2 %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
