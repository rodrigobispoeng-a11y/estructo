"""V.2 (D-281): testes do motor de flexão trazidos do VigaCalc (`tests/test_flexao.py` do FNSvigas, sem mudar
oráculo nem tolerância). Motor de flexão: equilíbrio, compatibilidade, armadura mínima pela Tabela 17.3, seção T e
entradas inválidas. Momentos em kN·cm."""

import math

import pytest

from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm


def _equilibrio(r: fx.ResultadoFlexao) -> tuple[float, float]:
    """(soma das forças, momento resistente em torno de As) do resultado."""
    rst = r.as_calc * r.aco.fyd
    rsc = r.as_comp * r.sigma_s_comp
    forcas = r.bloco.rc + rsc - rst
    momento = r.bloco.rc * (r.d - r.bloco.z_c) + rsc * (r.d - r.d_linha_comp)
    return forcas, momento


@pytest.mark.parametrize("args", [
    dict(bw=20, h=50, d_linha=5, fck=25, mk=10_000),
    dict(bw=15, h=40, d_linha=4, fck=30, mk=6_000),
    dict(bw=20, h=50, d_linha=5, fck=25, mk=25_000),                       # armadura dupla
    dict(bw=20, h=60, d_linha=5, fck=70, mk=30_000),                       # grupo II
    dict(bw=15, h=50, d_linha=5, fck=25, mk=18_000, bf=40, hf=8),          # T verdadeira
    dict(bw=15, h=50, d_linha=5, fck=25, mk=26_000, bf=40, hf=8),          # T com dupla
    dict(bw=15, h=50, d_linha=5, fck=45, mk=-14_000, bf=60, hf=10),        # T, M negativo
])
def test_equilibrio_da_secao(args):
    r = fx.dimensionar(**args)
    forcas, momento = _equilibrio(r)
    assert forcas == pytest.approx(0.0, abs=1e-6)
    assert momento == pytest.approx(r.md, rel=1e-9)
    assert r.x_d <= r.conc.xd_lim + 1e-12


def test_armadura_minima_reproduz_tabela_17_3():
    """As,min por Md,min, com d/h = 0,8, CA-50 e γ da norma, dá a Tabela 17.3 (nota a) até
    40 MPa. Acima disso a tabela, que é a mesma da edição de 2014, não tem o ηc nem o fctm do
    grupo II de 2023 (2,12·ln[1 + 0,1·(fck + 8)] no lugar de 2,12·ln[1 + 0,11·fck]): o cálculo
    dá até 2 % mais armadura."""
    for fck, rho in pm.TABELA_17_3.items():
        r = fx.dimensionar(bw=100, h=100, d_linha=20, fck=fck, mk=1.0)
        calc = 100 * r.as_min / r.sec.area
        if fck <= 40:
            assert calc == pytest.approx(rho, abs=0.0015), fck
        else:
            assert rho - 0.0015 <= calc <= rho * 1.02, fck


def test_tabela_17_3_como_alternativa():
    crit = pm.Criterios(md_min=False)
    r = fx.dimensionar(bw=20, h=50, d_linha=5, fck=37.5, mk=1.0, crit=crit)
    assert r.as_min == pytest.approx((0.164 + 0.179) / 2 / 100 * 1000)


def test_fctm():
    """8.2.5 (NBR 6118:2023, p. 23)."""
    assert fx.concreto(30).fctm == pytest.approx(0.3 * 30 ** (2 / 3))
    assert fx.concreto(60).fctm == pytest.approx(2.12 * math.log(1 + 0.1 * 68))
    assert fx.concreto(60).fctk_sup == pytest.approx(1.3 * 2.12 * math.log(7.8))


def test_eta_c_acima_de_40_mpa():
    """8.2.10.1: ηc = (40/fck)^(1/3) acima de 40 MPa; 1 até 40 MPa."""
    assert fx.concreto(40).eta_c == 1.0
    assert fx.concreto(50).eta_c == pytest.approx((40 / 50) ** (1 / 3))
    c = fx.concreto(70)
    assert c.sigma_cd == pytest.approx(0.85 * (1 - 20 / 200) * (40 / 70) ** (1 / 3) * 7 / 1.4)
    assert c.lam == pytest.approx(0.75)
    assert c.eps_cu * 1000 == pytest.approx(2.6 + 35 * 0.2 ** 4)
    assert c.xd_lim == 0.35


def test_limites_dos_dominios_grupo_i():
    c, a = fx.concreto(25), fx.aco(500)
    x23, x34 = fx.limites_dominio(c, a)
    assert x23 == pytest.approx(0.259, abs=0.001)
    assert x34 == pytest.approx(0.628, abs=0.001)


def test_deformacoes_dos_dominios_2_e_3():
    c = fx.concreto(25)
    eps_c, eps_s = fx.deformacoes(5.0, 45.0, c)          # domínio 2: aço a 10 ‰
    assert eps_s == pytest.approx(0.010)
    assert eps_c == pytest.approx(0.010 * 5 / 40)
    eps_c, eps_s = fx.deformacoes(18.0, 45.0, c)         # domínio 3: concreto a 3,5 ‰
    assert eps_c == pytest.approx(0.0035)
    assert eps_s == pytest.approx(0.0035 * 27 / 18)


def test_t_com_linha_neutra_na_mesa_igual_a_retangular_bf():
    t = fx.dimensionar(bw=15, h=50, d_linha=5, fck=30, mk=15_000, bf=80, hf=10)
    ret = fx.dimensionar(bw=80, h=50, d_linha=5, fck=30, mk=15_000)
    assert not t.bloco.na_alma
    assert t.x == pytest.approx(ret.x)
    assert t.as_calc == pytest.approx(ret.as_calc)
    assert t.sec.area == pytest.approx(15 * 50 + 65 * 10)


def test_t_com_momento_negativo_igual_a_retangular_bw():
    t = fx.dimensionar(bw=15, h=50, d_linha=5, fck=30, mk=-9_000, bf=80, hf=10)
    ret = fx.dimensionar(bw=15, h=50, d_linha=5, fck=30, mk=-9_000)
    assert t.x == pytest.approx(ret.x)
    assert t.as_calc == pytest.approx(ret.as_calc)
    assert any("Momento negativo" in a for a in t.avisos)
    # W0 relativo à face superior, tracionada, da seção T
    assert t.w0 == pytest.approx(t.sec.inercia / t.sec.y_cg)


def test_geometria_da_secao_t():
    s = fx.secao(20, 50, 100, 8)
    assert s.area == pytest.approx(20 * 50 + 80 * 8)
    y = (20 * 50 * 25 + 80 * 8 * 4) / s.area
    assert s.y_cg == pytest.approx(y)
    i = (20 * 50 ** 3 / 12 + 20 * 50 * (25 - y) ** 2 + 80 * 8 ** 3 / 12 + 80 * 8 * (4 - y) ** 2)
    assert s.inercia == pytest.approx(i)


def test_mesa_igual_a_alma_e_retangular():
    t = fx.dimensionar(bw=20, h=50, d_linha=5, fck=25, mk=25_000, bf=20, hf=10)
    ret = fx.dimensionar(bw=20, h=50, d_linha=5, fck=25, mk=25_000)
    assert t.sec.tipo == pm.RETANGULAR
    assert t.as_calc == pytest.approx(ret.as_calc)
    assert t.as_comp == pytest.approx(ret.as_comp)


def test_momento_pequeno_usa_armadura_minima():
    r = fx.dimensionar(bw=20, h=50, d_linha=5, fck=25, mk=500)
    assert r.as_calc < r.as_min
    assert r.as_adotada == r.as_min
    assert any("As,min" in a for a in r.avisos)


def test_armadura_maxima():
    r = fx.dimensionar(bw=12, h=30, d_linha=3, fck=20, mk=9_000)
    assert r.excede_as_max and not r.ok
    assert any("As,max" in a for a in r.avisos)


def test_secao_sem_capacidade_com_armadura_simples_vai_para_dupla():
    r = fx.dimensionar(bw=20, h=50, d_linha=5, fck=25, mk=25_000)
    assert math.isinf(r.x_simples)
    assert r.armadura_dupla
    assert r.x_d == pytest.approx(0.45)


@pytest.mark.parametrize("args, trecho", [
    (dict(bw=20, h=50, d_linha=30, fck=25, mk=1), "d′"),
    (dict(bw=20, h=50, d_linha=5, fck=10, mk=1), "20 a 90"),
    (dict(bw=0, h=50, d_linha=5, fck=25, mk=1), "positivas"),
    (dict(bw=20, h=50, d_linha=5, fck=25, mk=1, bf=15, hf=10), "bf"),
    (dict(bw=20, h=50, d_linha=5, fck=25, mk=1, bf=60, hf=50), "hf"),
    (dict(bw=20, h=50, d_linha=5, fck=25, mk=1, bf=60), "bf e a espessura hf"),
])
def test_entradas_invalidas(args, trecho):
    with pytest.raises(fx.ErroEntrada, match=trecho):
        fx.dimensionar(**args)


def test_armadura_comprimida_fora_da_zona_comprimida():
    with pytest.raises(fx.ErroEntrada, match="fora da zona comprimida"):
        fx.dimensionar(bw=20, h=40, d_linha=4, d_linha_comp=19, fck=25, mk=20_000)
