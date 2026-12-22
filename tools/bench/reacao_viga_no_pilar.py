"""Reações (salto do cortante, ELU ÷ γf) das vigas num pilar, no modelo de transição da obra-padrão, pelo global.

VI.11d2c (D-2405): mede a reação da V5 e da V7 da Cobertura no P8 girado a 45° sem o TQS (o placar do notebook usa
o mesmo `comparar_vigas._reacoes_estructo`), para comparar critérios na nuvem.
VI.11d2e: `--pasta` usa o edifício IMPORTADO da pasta do TQS (como o placar; `diag_grelha_regiao._projeto`) em vez do
modelo nativo; `--diagrama` imprime o apoio (s0, s1) e o diagrama ELU de maior |V| junto do pilar; e as seções dos
lances do pilar (contorno) em volta da planta.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/reacao_viga_no_pilar.py Cobertura P8 [chave=valor ...]
     ... reacao_viga_no_pilar.py "Piso 2" P8 --pasta <pasta do edifício TQS> --diagrama [--tipos 16]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("planta")
    ap.add_argument("pilar")
    ap.add_argument("criterios", nargs="*", metavar="chave=valor")
    ap.add_argument("--pasta")
    ap.add_argument("--tipos", type=int, default=5)
    ap.add_argument("--diagrama", action="store_true")
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio
    from estructo.tqs.comparar_vigas import _reacoes_estructo
    from estructo.vigas.esforcos import ELU

    extra = {k: float(v) for k, v in (c.split("=") for c in a.criterios)}
    if a.pasta:
        from tools.bench.diag_grelha_regiao import _projeto
        proj, e = _projeto(a.pasta, extra)
    else:
        from tools.obra_padrao_trans_tqs import projeto_transicao
        proj = projeto_transicao(a.tipos)
        e = proj.edificios[0]
        for k, v in extra.items():
            proj.criterios.append(Criterio(k, v, "edifício", e.id))
    pav = next(p for p in e.pavimentos if p.nome.strip().upper() == a.planta.strip().upper())
    if a.diagrama:
        pil = next((p for p in e.pilares if p.nome == a.pilar), None)
        for lc in getattr(pil, "lances", ()) or ():
            print("lance", getattr(lc, "pavimento_id", "?")[:8], {k: getattr(lc, k, None) for k in
                                                                 ("b", "h", "angulo", "forma", "poligono")})
    r = eg.executar(proj, e, ("formas", "grelhas", "portico", "vigas"), processos=1)
    if r.erros or r.erros_vigas:
        print("erros:", r.erros, r.erros_vigas)
    pg = r.vigas[pav.id]
    gama_f = 1.4
    for vid, vp in sorted(pg.vigas.items(), key=lambda kv: getattr(kv[1].entrada, "nome", "")):
        nome = getattr(vp.entrada, "nome", vid)
        reac = _reacoes_estructo(vp, gama_f)
        if a.pilar not in reac:
            continue
        mx, mn = reac[a.pilar]
        print(f"{nome:6s} R {a.pilar}: máx {mx:8.2f}  mín {mn:8.2f} kN")
        if not a.diagrama:
            continue
        for ap_ in vp.entrada.apoios:
            if ap_.nome.replace(" ", "") != a.pilar:
                continue
            print(f"  apoio {ap_.nome} s0 {ap_.s0:.3f} s1 {ap_.s1:.3f}")
            d = max(vp.esforco.do_tipo(ELU), key=lambda d: max(abs(v) for v in d.v))
            print(f"  diagrama {d.nome}")
            for x, v, m in zip(d.x, d.v, d.m):
                if ap_.s0 - 1.0 <= x <= ap_.s1 + 1.0:
                    print(f"    x {x:7.3f} V {v:9.2f} M {m:9.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])
