"""Equação geral de capacidade de carga contra valores publicados (Bowles, 1996, Tabela 4-4; Das)
e contas manuais, sem usar a função testada para gerar o valor esperado."""
import pytest
from estructo.fundacoes.sapatas.sapatacalc.bearing import Solo, capacidade, fatores, fator_seguranca

GW = 10.0


def solo(c=0.0, phi=30.0, gamma=18.0, gamma_sat=None, nivel_agua=None, prof=False):
    return Solo(c, phi, gamma, gamma_sat, nivel_agua, prof, 'teste')


@pytest.mark.parametrize('phi, esperado', [
    (0, (5.14, 1.00, 0.00)),
    (20, (14.83, 6.40, 5.39)),
    (30, (30.14, 18.40, 22.40)),
    (35, (46.12, 33.30, 48.03)),
])
def test_fatores_vesic_tabela(phi, esperado):
    for v, e in zip(fatores(phi), esperado):
        assert v == pytest.approx(e, abs=0.01, rel=1e-3)


def test_nao_drenado_quadrada_centrada():
    # sc = 1 + (B′/L′)(Nq/Nc) = 1 + 1/5,1416; qult = 50·5,1416·sc = 50·(5,1416 + 1) = 307,08
    cap = capacidade(2, 2, 0, solo(c=50, phi=0), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.sc == pytest.approx(1.19449, rel=1e-4)
    assert cap.qult == pytest.approx(307.08, rel=1e-3)
    assert cap.Rult == pytest.approx(307.08 * 4, rel=1e-3)
    assert fator_seguranca(cap) == pytest.approx(307.08 * 4 / 1000, rel=1e-3)


def test_drenado_sapata_longa():
    # B′/L′ = 0,02; q = 18·1 = 18; sq = 1 + 0,02·tg30° = 1,011547; sγ = 1 − 0,4·0,02 = 0,992
    # q·Nq·sq = 18·18,401·1,011547 = 335,04; 0,5·18·2·22,402·0,992 = 400,01; soma 735,05
    cap = capacidade(2, 100, 1, solo(), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.q == pytest.approx(18)
    assert cap.sq == pytest.approx(1.011547, rel=1e-5)
    assert cap.sg == pytest.approx(0.992)
    assert cap.parcelas[0] == 0
    assert cap.parcelas[1] == pytest.approx(335.04, rel=1e-3)
    assert cap.parcelas[2] == pytest.approx(400.01, rel=1e-3)
    assert cap.qult == pytest.approx(735.05, rel=1e-3)


def test_excentricidade_reduz_largura():
    cap = capacidade(2, 3, 1, solo(), 1000, 0, 0, 0, 200, gamma_w=GW)
    assert cap.ex == pytest.approx(0.2)
    assert cap.B_ef == pytest.approx(1.6) and cap.L_ef == pytest.approx(3)
    assert cap.A_ef == pytest.approx(4.8)
    assert cap.q_ef == pytest.approx(1000 / 4.8)


def test_convencao_sinal_mx():
    cap = capacidade(2, 3, 1, solo(), 1000, 0, 0, -100, 0, gamma_w=GW)
    assert cap.ey == pytest.approx(0.1)
    assert cap.L_ef == pytest.approx(2.8) and cap.B_ef == pytest.approx(2)


def test_agua_na_cota_de_apoio():
    # zw = Df: q = 18·1 (sem água acima da base); γef = 20 − 10 = 10
    # quadrada φ = 30°: sq = 1 + tg30°, sγ = 0,6
    # 18·18,401·1,57735 = 522,45; 0,5·10·2·22,402·0,6 = 134,41
    cap = capacidade(2, 2, 1, solo(gamma_sat=20, nivel_agua=1), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.q == pytest.approx(18) and cap.gamma_ef == pytest.approx(10)
    assert cap.parcelas[1] == pytest.approx(522.45, rel=1e-3)
    assert cap.parcelas[2] == pytest.approx(134.41, rel=1e-3)


def test_agua_na_superficie_reduz_q():
    # zw = 0: q = (20 − 10)·1 = 10
    cap = capacidade(2, 2, 1, solo(gamma_sat=20, nivel_agua=0), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.q == pytest.approx(10) and cap.gamma_ef == pytest.approx(10)


def test_agua_intermediaria_interpola():
    # zw = Df + B′/2: γef = 10 + 0,5·(18 − 10) = 14
    cap = capacidade(2, 2, 1, solo(gamma_sat=20, nivel_agua=2), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.gamma_ef == pytest.approx(14) and cap.q == pytest.approx(18)


def test_agua_profunda_igual_sem_agua():
    seco = capacidade(2, 2, 1, solo(), 1000, 0, 0, 0, 0, gamma_w=GW)
    fundo = capacidade(2, 2, 1, solo(nivel_agua=3.5), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert fundo.qult == pytest.approx(seco.qult) and fundo.gamma_ef == 18


def test_inclinacao_nao_drenada():
    # B = L = 2: mB = mL = 1,5; ic = 1 − 1,5·100/(4·50·5,1416) = 0,854131
    # qult = 50·5,1416·1,19449·0,854131 = 262,29
    cap = capacidade(2, 2, 0, solo(c=50, phi=0), 1000, 100, 0, 0, 0, gamma_w=GW)
    assert cap.ic == pytest.approx(0.854131, rel=1e-5)
    assert cap.iq == 1 and cap.ig == 1
    assert cap.qult == pytest.approx(262.29, rel=1e-3)


def test_inclinacao_direcao_de_b():
    # B = 2, L = 4, H ao longo de B′ (x): m = mB = (2 + 0,5)/(1 + 0,5) = 5/3
    # ic = 1 − (5/3)·100/(8·50·5,1416) = 0,918962; ao longo de L′ (y): m = mL = 4/3, ic = 0,935169
    b = capacidade(2, 4, 0, solo(c=50, phi=0), 1000, 100, 0, 0, 0, gamma_w=GW)
    l = capacidade(2, 4, 0, solo(c=50, phi=0), 1000, 0, 100, 0, 0, gamma_w=GW)
    assert b.ic == pytest.approx(0.918962, rel=1e-5)
    assert l.ic == pytest.approx(0.935169, rel=1e-5)


def test_inclinacao_excessiva_zera_fator():
    cap = capacidade(2, 2, 0, solo(c=10, phi=0), 100, 500, 0, 0, 0, gamma_w=GW)
    assert cap.ic == 0 and cap.qult == 0
    assert any('negativa' in a for a in cap.avisos)


def test_profundidade_hansen():
    # φ = 30°, B′ = 2, Df = 1: k = 0,5; dq = 1 + 2·0,57735·0,25·0,5 = 1,144338; dγ = 1
    cap = capacidade(2, 2, 1, solo(prof=True), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.dq == pytest.approx(1.144338, rel=1e-5) and cap.dg == 1
    # φ = 0, Df = 3, B′ = 2: k = arctg(1,5) = 0,982794; dc = 1 + 0,4·k = 1,393117
    cap = capacidade(2, 2, 3, solo(c=50, phi=0, prof=True), 1000, 0, 0, 0, 0, gamma_w=GW)
    assert cap.dc == pytest.approx(1.393117, rel=1e-5)
    assert any('arctg' in a for a in cap.avisos)


@pytest.mark.parametrize('kw', [
    dict(N=0, Mx=0, My=0, s=solo()),
    dict(N=-10, Mx=0, My=0, s=solo()),
    dict(N=1000, Mx=0, My=1000, s=solo()),          # ex = 1 = B/2
    dict(N=1000, Mx=1600, My=0, s=solo()),          # |ey| = 1,6 > L/2
    dict(N=1000, Mx=0, My=0, s=solo(nivel_agua=1.5)),  # γsat ausente com água influente
])
def test_erros(kw):
    with pytest.raises(ValueError):
        capacidade(2, 3, 1, kw['s'], kw['N'], 0, 0, kw['Mx'], kw['My'], gamma_w=GW)
