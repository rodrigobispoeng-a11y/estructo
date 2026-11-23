"""Critérios do cálculo da viga protendida na Central (pedido do Eng. Rodrigo, 23/11/2026).

Padrões = os do VigaCalc (`protensao.processamento.parametros_da_viga`); sobrescrita por viga vale só nela. Oráculo
do encunhamento: com μ = 0 e k = 0 a força após o atrito é constante e igual a Pi (9.6.3.3.2.2), logo o alongamento
é Pi·L/(Ep·Ap) (Hooke).
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso


def test_padroes_iguais_aos_do_vigacalc():
    _proj, ed, _ter, v = _caso()
    par = pp.parametros_da_viga(ed, v)
    assert (par.beta, par.ativa, par.a_inf, par.a_sup, par.inflexao) == (0.80, "ini", 4.0, 4.0, 0.10)
    assert (par.fckj, par.t0, par.umidade, par.encunhamento, par.mu) == (25.0, 7.0, 75.0, 6.0, 0.05)
    assert (par.frac_g_ato, par.comp_servico, par.nivel) == (0.70, 0.60, 1)
    assert {f"protensao_{k}" for k in ("beta", "mu", "ativa", "nivel", "reto_face")} <= set(cr.da_categoria("Vigas"))


def test_sobrescrita_na_viga_entra_no_calculo():
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proj.criterios = [Criterio("protensao_mu", 0.0, "elemento", v.id), Criterio("protensao_ativa", "Ambas", "elemento",
                                                                                 v.id),
                      Criterio("protensao_nivel", "2", "edifício", ed.id)]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    par = proc.vigas[v.id].protensao.dimensionamento.par
    assert (par.mu, par.ativa, par.nivel) == (0.0, "ambas", 2)


def test_alongamento_sem_atrito_e_hooke():
    from estructo.protensao import tabela as tb
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proj.criterios = [Criterio("protensao_mu", 0.0), Criterio("protensao_ativa", "Inicial")]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    r = proc.vigas[v.id].protensao.dimensionamento
    ini, fim = tb.alongamentos(r)
    L = float(r.x[-1] - r.x[0])
    assert ini == pytest.approx(r.par.pi * L / (r.par.ep * r.par.ap / 10.0) * 1000.0, rel=1e-6) and fim == 0.0
