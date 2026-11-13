"""V.2 (D-281): exemplos do Bastos trazidos do VigaCalc (`tests/test_bibliografia.py` do FNSvigas, sem mudar oráculo
nem tolerância; o do alojamento das barras, p. 26, vem com o V.6). Exemplos resolvidos da bibliografia, reproduzidos pelo motor de flexão.

Fonte: BASTOS, P. S. S. Flexão normal simples: vigas. Notas de aula, UNESP Bauru, out. 2023
(segundo a NBR 6118:2023). Páginas da apostila indicadas em cada caso; a apostila arredonda os
resultados a uma ou duas casas, e os testes comparam com essa precisão. Os casos resolvidos só com
os coeficientes tabelados K (Tabela A-1) têm tolerância maior, porque a tabela é arredondada.

Momentos em kN·cm, como na apostila.
"""

import pytest

from estructo.vigas import flexao as fx


def test_bastos_retangular_simples_p18():
    """1º exemplo (p. 18 a 23): bw = 20, h = 50, d = 47 cm, C20, CA-50, Mk = +10.000 kN·cm."""
    r = fx.dimensionar(bw=20, h=50, d_linha=3, fck=20, mk=10_000)
    assert r.md == pytest.approx(14_000)
    assert r.x == pytest.approx(18.1, abs=0.05)
    assert r.x_d == pytest.approx(0.39, abs=0.005)
    assert r.dominio == "3"
    assert r.x23 == pytest.approx(0.26, abs=0.005)            # x2lim = 0,26d
    assert r.x34 == pytest.approx(0.63, abs=0.005)            # x3lim = 0,63d (CA-50)
    assert r.as_calc == pytest.approx(8.10, abs=0.005)
    assert r.as_min == pytest.approx(1.50, abs=0.005)         # 0,15 %·bw·h
    assert not r.armadura_dupla
    # deformação no aço com d = 46,7 cm (do detalhamento) e x = 18,1 cm: 5,5 ‰ (p. 23)
    _, eps_s = fx.deformacoes(18.1, 46.7, r.conc)
    assert eps_s * 1000 == pytest.approx(5.5, abs=0.05)


def test_bastos_retangular_momento_negativo_p28():
    """3º exemplo (p. 28 e 29): bw = 22, h = 60, d = 55 cm, C25, Mk = −15.000 kN·cm."""
    r = fx.dimensionar(bw=22, h=60, d_linha=5, fck=25, mk=-15_000)
    assert r.md == pytest.approx(21_000)
    assert r.x == pytest.approx(16.2, abs=0.05)
    assert r.x_d == pytest.approx(0.29, abs=0.005)
    assert r.dominio == "3"
    assert r.as_calc == pytest.approx(9.95, abs=0.005)
    assert r.as_min == pytest.approx(1.98, abs=0.005)


def test_bastos_armadura_dupla_p37():
    """1º exemplo de armadura dupla (p. 37 a 39): bw = 20, h = 50, d = 45, d′ = 3 cm, C25,
    Mk = −15.700 kN·cm."""
    r = fx.dimensionar(bw=20, h=50, d_linha=5, d_linha_comp=3, fck=25, mk=-15_700)
    assert r.md == pytest.approx(21_980)
    assert r.x_simples == pytest.approx(26.2, abs=0.05)      # x/d = 0,58 > 0,45
    assert r.armadura_dupla
    assert r.x == pytest.approx(20.25)
    assert r.m_lim == pytest.approx(18_147, abs=0.5)          # M1d
    assert r.dm == pytest.approx(3_833, abs=0.5)              # M2d
    assert r.sigma_s_comp == pytest.approx(43.48, abs=0.01)   # σ′sd = fyd
    assert r.as_comp == pytest.approx(2.10, abs=0.005)
    assert r.as_calc == pytest.approx(13.41, abs=0.005)       # 11,31 + 2,10


def test_bastos_secao_t_falsa_p55():
    """1º exemplo de seção T (p. 55 a 57): bf = 100, hf = 8, bw = 20, h = 50, d = 45 cm, C20,
    Mk = +15.000 kN·cm. O bloco fica na mesa (0,8x = 4 cm < hf), domínio 2."""
    r = fx.dimensionar(bw=20, h=50, d_linha=5, fck=20, mk=15_000, bf=100, hf=8)
    assert r.x == pytest.approx(5.0, abs=0.05)
    assert r.bloco.y == pytest.approx(4.0, abs=0.05)
    assert not r.bloco.na_alma
    assert r.dominio == "2"
    assert r.eps_c * 1000 == pytest.approx(1.25, abs=0.01)
    assert r.eps_s * 1000 == pytest.approx(10.0)
    assert r.as_calc == pytest.approx(11.23, abs=0.01)        # apostila com x arredondado


def test_bastos_secao_t_verdadeira_p58():
    """2º exemplo de seção T (p. 58 a 60): bf = 45, hf = 7, bw = 18, h = 30, d = 25 cm, C25,
    Mk = +8.000 kN·cm. O bloco passa da mesa: abas + alma."""
    r = fx.dimensionar(bw=18, h=30, d_linha=5, fck=25, mk=8_000, bf=45, hf=7)
    assert r.bloco.na_alma
    m_abas = r.bloco.r_abas * (r.d - 7 / 2)
    assert m_abas == pytest.approx(6_168, abs=0.5)            # M1d das abas
    assert r.x == pytest.approx(11.2, abs=0.05)
    assert r.x_d == pytest.approx(0.45, abs=0.005)
    assert r.dominio == "3"
    # a apostila soma As1 = 6,56 + As2 = 5,64 = 12,20 cm²; As1 exato é 6168/(43,48·21,5) = 6,60
    # (a resolução pelos coeficientes K da mesma página dá 12,23 cm²)
    assert r.as_calc == pytest.approx(12.20, rel=0.005)


def test_bastos_laje_nervurada_p61():
    """3º exemplo de seção T (p. 61): nervura bw = 10, h = 29, hf = 4, bf = 60, d = 26,5 cm, C30,
    Mk = +1.350 kN·cm. Resolvido só com a Tabela A-1 (Ks = 0,023): As = 1,64 cm²."""
    r = fx.dimensionar(bw=10, h=29, d_linha=2.5, fck=30, mk=1_350, bf=60, hf=4)
    assert not r.bloco.na_alma
    assert r.x == pytest.approx(0.8, abs=0.05)
    assert r.dominio == "2"
    assert r.as_calc == pytest.approx(1.64, rel=0.02)


# ---------------------------------------------------------------- verificação (armadura dada)


def _verificar(sec, camadas, fck, positivo=True):
    return fx.verificar(sec, [fx.Camada(a, y) for a, y in camadas], fx.concreto(fck),
                        fx.aco(500), positivo=positivo)


def test_bastos_verificacao_retangular_p30():
    """4º exemplo (p. 31 e 32): bw = 20, h = 50, d = 46 cm, As = 8,00 cm², C20. x = 17,9 cm,
    domínio 3, Mk admissível = 9.650 kN·cm."""
    v = _verificar(fx.secao(20, 50), [(8.00, 46)], 20)
    assert v.x == pytest.approx(17.9, abs=0.05)
    assert v.dominio == "3"
    assert v.mk_admissivel == pytest.approx(9_650, rel=0.001)
    assert v.ductil and not v.avisos


def test_bastos_verificacao_fora_da_ductilidade_p32():
    """5º exemplo (p. 32 e 33): bw = 20, h = 40, d = 36 cm, As = 3 Ø20 = 9,45 cm², C25. x = 16,9
    cm, x/d = 0,47 > 0,45 (não atende à ductilidade), Mk = 8.581 kN·cm."""
    v = _verificar(fx.secao(20, 40), [(9.45, 36)], 25)
    assert v.x == pytest.approx(16.9, abs=0.05)
    assert v.x_d == pytest.approx(0.47, abs=0.005)
    assert not v.ductil and not v.ok
    assert any("ductilidade" in a for a in v.avisos)
    assert v.mk_admissivel == pytest.approx(8_581, rel=0.001)


def test_bastos_verificacao_secao_t_momento_negativo_p62():
    """4º exemplo de seção T (p. 62 e 63): mesa inferior comprimida bf = 200, hf = 8, bw = 20,
    h = 85, d = 80 cm, As = 25,20 cm², C20. A apostila dá x = 5,6 cm e Mk = 60.431 kN·cm com x
    arredondado; o cálculo exato fica 0,7 % acima. Com a mesa comprimida o desenho equivale a
    uma T com mesa superior sob momento positivo."""
    v = _verificar(fx.secao(20, 85, 200, 8), [(25.20, 80)], 20)
    assert v.x == pytest.approx(5.6, abs=0.05)
    assert v.dominio == "2"
    assert not v.bloco.na_alma
    assert v.mk_admissivel == pytest.approx(60_431, rel=0.01)


def test_bastos_verificacao_secao_t_p63():
    """5º exemplo de seção T (p. 64): bf = 120, hf = 8, bw = 20, h = 50, d = 45 cm,
    As = 20,80 cm², C30. x = 5,2 cm, x/d = 0,12; Mk = 27.875 kN·cm (x arredondado)."""
    v = _verificar(fx.secao(20, 50, 120, 8), [(20.80, 45)], 30)
    assert v.x == pytest.approx(5.2, abs=0.05)
    assert v.x_d == pytest.approx(0.12, abs=0.006)
    assert v.mk_admissivel == pytest.approx(27_875, rel=0.01)
