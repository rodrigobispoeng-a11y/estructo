"""Rotina de cálculo com os critérios da NBR (padrão do app)."""

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm
from exemplos_calcpunc import entrada_exemplo

NBR = pm.CRITERIOS_NBR


def test_tabela_k():
    assert pm.coef_k(0.4) == 0.45
    assert pm.coef_k(1.0) == pytest.approx(0.60)
    assert pm.coef_k(1.25) == pytest.approx(0.625)
    assert pm.coef_k(2.5) == pytest.approx(0.75)
    assert pm.coef_k(4.0) == 0.80


def test_fywd():
    assert calc.fywd(15, pm.ESTRIBO, NBR) == pytest.approx(250)
    assert calc.fywd(18, pm.ESTRIBO, NBR) == pytest.approx(277.75)
    assert calc.fywd(18, pm.STUD, NBR) == pytest.approx(320.25)
    assert calc.fywd(40, pm.ESTRIBO, NBR) == pytest.approx(500 / 1.15)    # ≤ fyd = 434,8


def test_tensoes_resistentes_do_exemplo():
    r = calc.calcular(entrada_exemplo("interno", NBR))
    assert r.ke_bruto == pytest.approx(1 + math.sqrt(20 / 15))
    assert r.ke == 2.0
    assert r.tau_rd1 == pytest.approx(0.13 * 2 * 9 ** (1 / 3))
    assert r.tau_rd2 == pytest.approx(0.27 * (1 - 30 / 250) * 30 / 1.4)


def test_rho_pelas_barras():
    e = entrada_exemplo("interno", NBR, neg_x=[calc.Barras(10, 18)], neg_y=[calc.Barras(10, 18)])
    r = calc.calcular(e)
    assert r.rho == pytest.approx(math.pi * 0.25 * 100 / 18 / (100 * 15))
    # duas camadas somam
    e.laje.neg_x = [calc.Barras(10, 18), calc.Barras(12.5, 18)]
    assert calc.calcular(e).rho_x > r.rho_x


def test_rho_limitado_a_2_por_cento():
    e = entrada_exemplo("interno", NBR, rho_x=3.0, rho_y=3.0)
    assert calc.calcular(e).rho == 0.02


def test_momento_em_C_decisao_D1():
    """D1: τSd em C com u0 no lugar de u e as parcelas de momento de C'."""
    valores = {"interno": 1.13, "borda_superior": 2.24, "borda_esquerda": 1.87,
               "canto_sup_esq": 3.59}
    for pos, esperado in valores.items():
        r = calc.calcular(entrada_exemplo(pos, NBR))
        assert round(r.c.tau_sd, 2) == esperado
        lp = calc.calcular(entrada_exemplo(pos, pm.CRITERIOS_ALTERNATIVO))
        assert r.c1.tau_sd == pytest.approx(lp.c1.tau_sd)


def test_linhas_minimas_decisao_D7():
    r = calc.calcular(entrada_exemplo("interno", NBR))
    assert r.armadura.linhas_calculo == 2
    assert r.armadura.n_linhas == 3
    assert len(r.armadura.contornos) == 3


def test_alerta_trd3_decisao_D6():
    r = calc.calcular(entrada_exemplo("canto_sup_esq", NBR))
    assert any("τRd1" in a and "EC2" in a for a in r.alertas)
    r = calc.calcular(entrada_exemplo("interno", NBR))         # 1,53·τRd1
    assert not any("EC2" in a for a in r.alertas)


def test_sinal_do_momento_decisao_D8():
    """Positivo (para dentro da laje) é aliviado por MSd*; negativo é somado."""
    e = entrada_exemplo("borda_superior", NBR)
    pos = calc.calcular(e)
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=-7.0, myk=5.0)]
    neg = calc.calcular(e)
    pp = next(p for p in pos.c1.parcelas if p.papel == "perpendicular")
    pn = next(p for p in neg.c1.parcelas if p.papel == "perpendicular")
    assert pp.m_calc == pytest.approx(9.8 * 1000 - pp.m_estrela)
    assert pn.m_calc == pytest.approx(9.8 * 1000 + pn.m_estrela)
    assert neg.c1.tau_sd > pos.c1.tau_sd
    # o momento paralelo à borda não depende do sinal
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=7.0, myk=-5.0)]
    assert calc.calcular(e).c1.tau_sd == pytest.approx(pos.c1.tau_sd)
    # sem considerar o sinal (conjunto alternativo), o negativo é tratado como positivo
    e.criterios = NBR.com(considerar_sinal=False)
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=-7.0, myk=5.0)]
    assert calc.calcular(e).c1.tau_sd == pytest.approx(pos.c1.tau_sd)


def test_alternar_sinais_pega_o_pior():
    e = entrada_exemplo("borda_superior", NBR.com(alternar_sinais=True))
    r = calc.calcular(e)
    assert len(r.esforcos) == 4
    assert "−Mx" in r.c1.esforco


def test_interno_sinal_irrelevante():
    a = calc.calcular(entrada_exemplo("interno", NBR))
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=-7.0, myk=-5.0)]
    assert calc.calcular(e).c1.tau_sd == pytest.approx(a.c1.tau_sd)


def test_canto_duas_verificacoes_vale_a_maior():
    r = calc.calcular(entrada_exemplo("canto_sup_esq", NBR))
    assert len(r.c1.verificacoes) == 2
    t = [r.c1.tensao_forca + sum(p.tensao for p in v) for v in r.c1.verificacoes]
    assert r.c1.tau_sd == pytest.approx(max(t))


def test_sigma_cp_regras_2023():
    e = entrada_exemplo("interno", NBR, sigma_cp_x=2.0, sigma_cp_y=0.8)
    assert calc.calcular(e).sigma_cp == 0.0                     # σcp,y ≤ 1 MPa
    e = entrada_exemplo("interno", NBR, sigma_cp_x=5.0, sigma_cp_y=4.0)
    r = calc.calcular(e)
    assert r.sigma_cp == 3.5
    assert r.tau_rd1 == pytest.approx(0.13 * 2 * 9 ** (1 / 3) + 0.35)


def test_tau_pd_alivia_C_linha():
    a = calc.calcular(entrada_exemplo("interno", NBR))
    b = calc.calcular(entrada_exemplo("interno", NBR, p_sen=50.0))
    assert b.c1.tau_sd == pytest.approx(a.c1.tau_sd - 10 * 50 / (a.c1.u * a.d))
    assert b.c.tau_sd == pytest.approx(a.c.tau_sd)              # não se aplica em C


def test_sem_armadura_quando_passa():
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento("C1", fk=4.0, mxk=0.0, myk=0.0)]
    r = calc.calcular(e)
    assert r.c1.ok and not r.precisa_armadura and r.armadura is None


def test_armadura_obrigatoria():
    e = entrada_exemplo("interno", NBR.com(armadura_obrigatoria=True))
    e.carregamentos = [calc.Carregamento("C1", fk=4.0)]
    r = calc.calcular(e)
    assert r.precisa_armadura
    f = 1.4 * 4.0 * 10
    forca_barra = pm.area_barra(8.0) * 277.75 / 10
    assert r.armadura.n == math.ceil(0.5 * f / forca_barra)


def test_armadura_obrigatoria_tem_no_minimo_3_linhas():
    # laje que atua na estabilidade global (19.5.3.5): mesmo com τSd ≤ τRd1 e sem mínimo de
    # linhas nos critérios, o pilar recebe ao menos 3 linhas
    for minimo in (0, 1, 3):
        crit = NBR.com(armadura_obrigatoria=True, linhas_minimas=minimo)
        assert crit.linhas_minimas_efetivas == pm.LINHAS_OBRIGATORIA == 3
        e = entrada_exemplo("interno", crit)
        e.carregamentos = [calc.Carregamento("C1", fk=4.0)]
        r = calc.calcular(e)
        assert r.c.ok and r.c1.ok and r.armadura.ok
        assert r.armadura.linhas_calculo == 1 and r.armadura.n_linhas == 3
        assert len(r.armadura.contornos) == 3
    # o mínimo maior dos critérios continua valendo; sem a opção, nada muda
    assert NBR.com(armadura_obrigatoria=True, linhas_minimas=5).linhas_minimas_efetivas == 5
    assert NBR.com(linhas_minimas=0).linhas_minimas_efetivas == 0


def test_estribo_maior_que_h_sobre_20():
    e = entrada_exemplo("interno", NBR)
    e.armadura = calc.ArmaduraPuncao(pm.ESTRIBO, 10.0)
    assert any("h/20" in x for x in calc.calcular(e).erros)
    e.armadura = calc.ArmaduraPuncao(pm.STUD, 10.0)
    assert not any("h/20" in x for x in calc.calcular(e).erros)


def test_ruptura_em_C():
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento("C1", fk=80.0)]          # 5,33 > 5,09 MPa
    r = calc.calcular(e)
    assert not r.c.ok and not r.ok


def test_colapso_progressivo():
    r = calc.calcular(entrada_exemplo("interno", NBR))
    assert r.colapso.f_sd == pytest.approx(1.2 * 80)
    assert r.colapso.as_nec == pytest.approx(1.5 * 96 / (500 / 1.15 / 10))
    assert r.colapso.as_det == pytest.approx(8 * pm.area_barra(10))     # 2 barras por face
    canto = calc.calcular(entrada_exemplo("canto_sup_esq", NBR))
    assert len(canto.colapso.barras) == 2 and not canto.colapso.ok


def test_pilar_circular_interno():
    e = entrada_exemplo("interno", NBR)
    e.pilar = calc.Pilar("P2", diametro=40.0)
    r = calc.calcular(e)
    u = math.pi * (40 + 60)
    wp = (40 + 60) ** 2
    t = 10 * (112 / (u * 15) + 0.6 * 7000 / (wp * 15) + 0.6 * 9800 / (wp * 15))
    assert r.c1.tau_sd == pytest.approx(t)
    e.pilar = calc.Pilar("P2", diametro=40.0, posicao="borda_esquerda")
    with pytest.raises(ValueError):
        calc.calcular(e)


def test_abertura_aumenta_tensao_e_bloqueia_aumento_trd2():
    e = entrada_exemplo("interno", NBR.com(aumento_trd2=True))
    sem = calc.calcular(e)
    assert sem.tau_rd2 == pytest.approx(1.2 * 0.27 * 0.88 * 30 / 1.4)
    e.furos = [geo.Furo(60.0, 0.0, 20.0, 40.0)]
    com = calc.calcular(e)
    assert com.c1.u < sem.c1.u and com.c1.tau_sd > sem.c1.tau_sd
    assert com.tau_rd2 == pytest.approx(0.27 * 0.88 * 30 / 1.4)


def test_envoltoria_de_carregamentos():
    e = entrada_exemplo("interno", NBR)
    e.carregamentos.append(calc.Carregamento("C2", fk=10.0, mxk=1.0, myk=1.0))
    r = calc.calcular(e)
    assert set(r.por_carregamento) == {"C1", "C2"}
    assert r.c1.tau_sd == pytest.approx(max(v[1].tau_sd for v in r.por_carregamento.values()))


def test_criterios_ida_e_volta():
    assert pm.Criterios.de_dict(pm.CRITERIOS_ALTERNATIVO.para_dict()) == pm.CRITERIOS_ALTERNATIVO
