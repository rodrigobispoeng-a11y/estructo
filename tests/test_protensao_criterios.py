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


def test_tensao_no_macaco_pelo_criterio_e_alongamento_do_escritorio():
    """σpi = 0,70·fptk = 1330 MPa (padrão do escritório, 23/11/2026), abaixo do máximo de 9.6.1.2.1
    (min(0,80·1900; 0,88·1710) = 1504,8 MPa). Sem atrito, ε = σ/Ep = 1330/200 000 = 6,65 mm/m, dentro da faixa de
    6,5 a 6,7 mm/m do escritório; com o atrito padrão (μ = 0,05) fica um pouco abaixo, ainda na faixa de ±0,2."""
    from estructo.protensao import tabela as tb
    _proj, ed, _ter, v = _caso()
    par = pp.parametros_da_viga(ed, v)
    assert par.sigma_pi == pytest.approx(1330.0) and par.pi == pytest.approx(1330.0 * 0.987 / 10.0)
    assert pp.ParametrosEstructo(frac_fptk=0.8).sigma_pi == pytest.approx(1504.8)        # o máximo da norma manda
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proj.criterios = [Criterio("protensao_mu", 0.0)]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    r = proc.vigas[v.id].protensao.dimensionamento
    ini, _ = tb.alongamentos(r)
    assert ini / float(r.x[-1] - r.x[0]) == pytest.approx(6.65, abs=1e-6)


def test_psi_dos_criterios_na_protendida():
    """D-2870: ψ1 e ψ2 da protendida são os critérios da grelha e do pórtico. Antes saíam de uma tabela por uso cujos
    nomes não existem na lista de usos, e valiam sempre 0,4 e 0,3. Garagem na NBR 6118:2023, tabela 11.2: 0,7 e 0,6."""
    proj, ed, _ter, v = _caso()
    par = pp.parametros_da_viga(ed, v, proj)
    assert (par.psi1, par.psi2) == (0.4, 0.3)
    proj.criterios = [Criterio("psi1_variavel", 0.7, "edifício", ed.id), Criterio("psi2_variavel", 0.6, "edifício", ed.id)]
    par = pp.parametros_da_viga(ed, v, proj)
    assert (par.psi1, par.psi2) == (0.7, 0.6)


def test_psi_proprio_do_caso_na_protendida():
    """D-2870/D-469: a carga variável num caso de garagem (ψ = 0,8/0,7/0,6) leva ψ1 = 0,7 e ψ2 = 0,6 à protendida; um
    caso com ψ menor que o dos critérios não os reduz (o VigaCalc junta as variáveis: vale o maior)."""
    from estructo.modelo.casos_carga import CasoCarga
    for psi, esperado in (((0.8, 0.7, 0.6), (0.7, 0.6)), ((0.2, 0.1, 0.0), (0.4, 0.3))):
        proj, ed, ter, v = _caso()
        v.b = 0.35
        caso = CasoCarga("Garagem", "Variável", psi=psi)
        ed.casos_carga.append(caso)
        v.cargas[1].caso = caso.id
        proc = pr.resolver_grelha(proj, ed, ter.id)
        pp.processar_protendidas(proj, ed, proc)
        assert proc.vigas[v.id].erro is None
        par = proc.vigas[v.id].protensao.dimensionamento.par
        assert (par.psi1, par.psi2) == esperado
