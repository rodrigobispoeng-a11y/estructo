"""Esforços ao longo das linhas da grelha, TQS × Estructo (CT.8, D-2545): em cada retângulo pedido, por linha de barras de
laje na direção dada, o maior momento positivo (kN·m) e o maior cortante (kN) da barra no ELU, o cortante só a partir
de `--d` da borda do retângulo. As linhas a menos de `--junta` uma da outra (as tiras em que o TQS corta a nervura que
o shaft pega) somam, estação por estação. O TQS vem do FOR####M.GRE/.RSX (combinação ELU com permanente e acidental,
que o TQS grava sem majorar: vezes 1,4); o Estructo, da grelha resolvida com os critérios lidos do TQS. Só leitura.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/esforcos_linha_grelha_tqs.py <pasta TQS> <planta> x|y x0,x1,y0,y1 [...]
     [--secoes-de-viga 1,2,3] [--d 0.20] [--junta 0.06]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TF = 9.80665
GAMA_F = 1.4                             # NBR 8681: o γf único das combinações ELU do pavimento


def linhas(barras, caixa, k: int, junta: float) -> list:
    """[[coordenadas], [(u0, u1, M0, M1, V0, V1)]] das barras [(a, b, M na ponta a, M em b, V em a, V em b)] do retângulo que
    correm na direção `k`, juntando as linhas vizinhas a menos de `junta`."""
    x0, x1, y0, y1 = caixa
    por_linha: dict = {}
    for a, b, ma, mb, va, vb in barras:
        if abs(a[1 - k] - b[1 - k]) > 1e-3 or not (x0 < (a[0] + b[0]) / 2 < x1 and y0 < (a[1] + b[1]) / 2 < y1):
            continue
        t = (a[k], b[k], ma, mb, va, vb) if a[k] < b[k] else (b[k], a[k], mb, ma, -vb, -va)
        por_linha.setdefault(round(a[1 - k], 3), []).append(t)
    grupos: list = []
    for c in sorted(por_linha):
        if grupos and c - grupos[-1][0][-1] < junta:
            grupos[-1][0].append(c)
            grupos[-1][1].extend(por_linha[c])
        else:
            grupos.append([[c], list(por_linha[c])])
    return grupos


def maximos(trechos, u0: float, u1: float, d: float) -> tuple[float, float]:
    """(maior M, maior |V| de u0 + d a u1 − d) da soma das barras que passam por cada estação (as pontas delas)."""
    m = v = 0.0
    for u in sorted({round(t[k], 4) for t in trechos for k in (0, 1)} | {round(u0 + d, 4), round(u1 - d, 4)}):
        for lado in (-1e-4, 1e-4):
            passam = [t for t in trechos if t[0] < u + lado < t[1]]
            if not passam:
                continue
            f = [(u + lado - t[0]) / (t[1] - t[0]) for t in passam]
            m = max(m, sum(t[2] + (t[3] - t[2]) * r for t, r in zip(passam, f)))
            if u0 + d <= u <= u1 - d:
                v = max(v, abs(sum(t[4] + (t[5] - t[4]) * r for t, r in zip(passam, f))))
    return m, v


def _do_tqs(pasta, vigas) -> list:
    from estructo.tqs.rsx_grelha import ler_grelha_tqs
    g = ler_grelha_tqs(next(pasta.glob("FOR*M.RSX")))
    topo = g.topologia
    caso = next(n.split()[0] for n in topo.casos if "ELU/PERMACID" in n)
    saida = []
    for b in topo.barras.values():
        if b.secao not in vigas:
            e = g.esforcos_da_barra(b.id, caso)
            f = GAMA_F * TF
            saida.append((topo.nos[b.no_i], topo.nos[b.no_f], f * e.momento_inicio, f * e.momento_fim, f * e.fz_i, -f * e.fz_f))
    return saida


def _do_estructo(proc) -> list:
    from estructo.analitico import combinacoes as cm
    snap = proc.snapshot
    combo = max((c for c in proc.combinacoes if c.finalidade == "ELU"), key=lambda c: sum(f for _k, f in c.parcelas))
    saida = []
    for b in snap.barras:
        if b.tipo != "grelha_laje":
            continue
        for a, z in zip(*(lambda e: (e, e[1:]))(cm.estacoes(snap, b.id))):
            q = [[sum(f * float(cm.esforcos_na_estacao(snap, proc.resultados[c], e)[k]) for c, f in combo.parcelas)
                  for k in (4, 2)] for e in (a, z)]
            saida.append((cm.ponto_da_estacao(snap, a), cm.ponto_da_estacao(snap, z), -q[0][0], -q[1][0], q[0][1], q[1][1]))
    return saida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("direcao", choices=("x", "y"))
    ap.add_argument("caixas", nargs="+")
    ap.add_argument("--secoes-de-viga", default="1,2,3")
    ap.add_argument("--d", type=float, default=0.20)
    ap.add_argument("--junta", type=float, default=0.06)
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto

    k = "xy".index(a.direcao)
    projeto, edificio = _projeto(a.pasta, {})
    pav = next(p for p in edificio.pavimentos if p.nome.upper() == a.planta.upper())
    lados = (("TQS", _do_tqs(Path(a.pasta) / a.planta, {int(v) for v in a.secoes_de_viga.split(",")})),
             ("Estructo", _do_estructo(vp.resolver_grelha(projeto, edificio, pav.id))))
    for texto in a.caixas:
        caixa = tuple(float(v) for v in texto.split(","))
        print(f"##### {texto}, linhas em {a.direcao}: M (kN·m) e V (kN) da linha no ELU")
        for nome, barras in lados:
            for cs, ts in linhas(barras, caixa, k, a.junta):
                m, v = maximos(ts, caixa[2 * k], caixa[2 * k + 1], a.d)
                print(f"  {nome:8} {'+'.join(f'{c:.3f}' for c in cs):30} M {m:7.2f}  V {v:7.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
