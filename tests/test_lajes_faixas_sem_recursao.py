"""Faixas de duas lajes vizinhas sem o negativo de continuidade no lado comum (29/11/2026, achado no R.4).

A cobertura do edifício-modelo (vigas invertidas que dividem as lajes, D-510) fazia `faixas.desenho_da_laje` de uma laje
buscar o negativo na vizinha, e a vizinha buscar de volta, sem fim: «maximum recursion depth exceeded» e o pavimento
inteiro ficava sem lajes no detalhamento e nos Relatórios. Oráculo: as nove lajes maciças da cobertura processam
(nenhum erro) e cada negativo de continuidade aparece nas duas lajes do apoio (o TQS desenha a faixa sobre as duas).
"""
from __future__ import annotations

from estructo.lajes import faixas as fx
from estructo.lajes import processamento as lpr
from tools.exemplo_3d import projeto_exemplo


def test_cobertura_do_modelo_processa_sem_recursao():
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    cob = next(p for p in ed.pavimentos if p.nome == "Cobertura")
    res = lpr.processar_pavimento(proj, ed, cob.id)
    assert len(res.lajes) == 9
    assert all(lp.ok for lp in res.lajes.values()), {lp.nome: lp.erro for lp in res.lajes.values()}
    for lp in res.lajes.values():
        regs = fx.desenho_da_laje(lp, 0.0, res.lajes)
        assert regs, lp.nome
        # a faixa emprestada da vizinha é a dela (laje_id da vizinha), nunca uma cópia desta laje
        for r in regs:
            if r.laje_id != lp.laje_id:
                assert r.negativo and r.laje_id in res.lajes
