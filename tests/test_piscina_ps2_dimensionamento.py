"""PS.2: dimensionamento da piscina. Oráculos à mão (NBR 6118:2023 aplicada passo a passo no próprio teste):

1. Flexão simples, C30, CA-50, b = 1 m, d = 0,15 m, Md = 30 kN·m/m (17.2.2, bloco retangular λ = 0,8, αc·ηc = 0,85):
   σcd = 0,85·30/1,4 = 18,214 MPa; y = d − √(d² − 2Md/(σcd·b)); As = Md/(fyd·(d − y/2)), fyd = 500/1,15.
2. Flexo-tração (Fusco, 1981, cap. 7): grande excentricidade As = As(Md − Nd·ys) + Nd/fyd; pequena
   T1 = Nd/2 + Md/(2ys).
3. Deformação imposta (17.3.5.2.2): k = 0,8 (h ≤ 0,3 m), kc = 1, fct,ef = 3 MPa, σs = fyk: As = 0,8·3·h/500,
   metade por face.
4. Abertura de fissuras (17.3.3.2): estádio II com αe = 15, Acri da Fig. 17.4, η1 = 2,25 (CA-50), fctm = 0,3·fck^⅔.
"""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp

FYD = 500 / 1.15 * 1000.0      # kPa
SCD = 0.85 * 30 / 1.4 * 1000.0


def _as_flexao(Md, d):
    y = d - math.sqrt(d * d - 2 * Md / SCD)
    return Md / (FYD * (d - y / 2))


@pytest.mark.norma("NBR 6118", "17.2.2")
def test_flexao_simples_a_mao():
    assert dp.as_flexo_tracao(30.0, 0.0, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15) == pytest.approx(
        _as_flexao(30.0, 0.15), rel=1e-9)
    assert _as_flexao(30.0, 0.15) * 1e4 == pytest.approx(4.78, abs=0.01)     # cm²/m, conta de cabeça


def test_flexo_tracao_grande_e_pequena_excentricidade():
    ys = 0.15 - 0.10
    grande = dp.as_flexo_tracao(30.0, 50.0, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15)
    assert grande == pytest.approx(_as_flexao(30.0 - 50.0 * ys, 0.15) + 50.0 / FYD, rel=1e-9)
    pequena = dp.as_flexo_tracao(1.0, 100.0, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15)
    assert pequena == pytest.approx((50.0 + 1.0 / (2 * ys)) / FYD, rel=1e-9)
    # compressão desprezada (D-817)
    assert dp.as_flexo_tracao(30.0, -80.0, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15) == pytest.approx(
        _as_flexao(30.0, 0.15), rel=1e-9)


@pytest.mark.norma("NBR 6118", "17.3.5.2.2", fronteira=True)
def test_armadura_de_retracao_a_mao():
    c = dp.CriteriosDimensionamento()
    assert dp.as_retracao(0.20, c) * 1e4 == pytest.approx(0.8 * 3 * 0.20 / 500 / 2 * 1e4)      # 4,8 cm²/m
    assert dp.k_retracao(0.55) == pytest.approx(0.65)
    assert dp.k_retracao(1.0) == 0.5


@pytest.mark.norma("NBR 6118", "17.3.3.2")
def test_wk_a_mao():
    h, d, M = 0.20, 0.142, 15.0
    b = dp.Barra(10.0, 0.15)
    As = math.pi * 0.01 ** 2 / 4 / 0.15
    a = 15 * As
    x = (-a + math.sqrt(a * a + 2 * a * d))
    sig = M / (As * (d - x / 3)) / 1000.0                 # MPa
    acri = min(0.15, 15 * 0.01) * min(h - d + 7.5 * 0.01, h)
    rho = math.pi * 0.01 ** 2 / 4 / acri
    fctm = 0.3 * 30 ** (2 / 3)
    f = 10.0 / (12.5 * 2.25) * sig / 210000.0
    oraculo = min(f * 3 * sig / fctm, f * (4 / rho + 45))
    assert dp.wk_face(M, 0.0, h, d, b, 30.0, 500.0) == pytest.approx(oraculo, rel=1e-9)


@pytest.mark.propriedade
@settings(max_examples=200, deadline=None)
@given(st.floats(0.0, 40.0), st.floats(0.0, 200.0), st.floats(0.0, 5.0), st.floats(0.0, 20.0))
def test_flexo_tracao_cresce_com_m_e_n(M, N, dM, dN):
    """Teorema do modelo: com a partição em duas faces, As(M, N) não diminui com M nem com N (tração)."""
    f = lambda m, n: dp.as_flexo_tracao(m, n, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15)   # noqa: E731
    a = f(M, N)
    assert f(M + dM, N) >= a - 1e-12
    assert f(M, N + dN) >= a - 1e-12


@pytest.fixture(scope="module")
def piscina():
    import sys
    sys.path.insert(0, "tests")
    from test_piscina_ps1_analise import _piscina
    e = _piscina(L=6.0, B=3.0, H=1.5, malha=0.3, na=0.8, terreno=1.5, aba=0.3)
    r = an.analisar(e)
    return r, dp.dimensionar(r)


def test_dimensionamento_completo_atende(piscina):
    r, d = piscina
    assert len(d.armaduras) == 4 * len(r.malha.superficies)
    for a in d.armaduras:
        assert a.barra is not None, a.avisos
        assert a.barra.area >= a.as_nec - 1e-9
        assert a.wk <= 0.10 + 1e-9
        assert a.as_retracao == pytest.approx(4.8 * 0.20 / 0.20, rel=1e-9) or a.superficie == "LF1"
    assert all(c.atende for c in d.cortantes)


def test_parede_face_interna_vertical_governada_pela_agua(piscina):
    _r, d = piscina
    interna = next(a for a in d.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "interna")
    externa = next(a for a in d.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "externa")
    assert interna.pico_elu["combinacao"].startswith("Cheia")
    assert externa.pico_elu["combinacao"].startswith("Vazia")
