"""Reações (salto do cortante, ELU ÷ γf) das vigas num pilar, no modelo de transição da obra-padrão, pelo global.

VI.11d2c (D-2405): mede a reação da V5 e da V7 da Cobertura no P8 girado a 45° sem o TQS (o placar do notebook usa
o mesmo `comparar_vigas._reacoes_estructo`), para comparar critérios na nuvem.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/reacao_viga_no_pilar.py Cobertura P8 [chave=valor ...]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(argv: list[str]) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio
    from estructo.tqs.comparar_vigas import _reacoes_estructo
    from tools.obra_padrao_trans_tqs import projeto_transicao

    planta, pilar = argv[0], argv[1]
    tipos = 5
    proj = projeto_transicao(tipos)
    e = proj.edificios[0]
    for a in argv[2:]:
        k, v = a.split("=")
        proj.criterios.append(Criterio(k, float(v), "edifício", e.id))
    pav = next(p for p in e.pavimentos if p.nome == planta)
    r = eg.executar(proj, e, ("formas", "grelhas", "portico", "vigas"), processos=1)
    if r.erros or r.erros_vigas:
        print("erros:", r.erros, r.erros_vigas)
    pg = r.vigas[pav.id]
    gama_f = 1.4
    for vid, vp in sorted(pg.vigas.items(), key=lambda kv: kv[1].entrada.nome if hasattr(kv[1].entrada, "nome") else ""):
        nome = getattr(vp.entrada, "nome", vid)
        reac = _reacoes_estructo(vp, gama_f)
        if pilar in reac:
            mx, mn = reac[pilar]
            print(f"{nome:6s} R {pilar}: máx {mx:8.2f}  mín {mn:8.2f} kN")


if __name__ == "__main__":
    main(sys.argv[1:])
