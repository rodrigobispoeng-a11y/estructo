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
    f = lambda m, n: dp.as_flexo_tracao(m, n, 1.0, 0.20, 0.15, 30.0, 500.0, 1.4, 1.15)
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
        assert a.wk <= a.wk_limite + 1e-9
        h = 0.25 if a.superficie == "LF1" else 0.20
        assert a.as_retracao == pytest.approx(0.8 * 3 * h / 500 / 2 * 1e4, rel=1e-9)       # 17.3.5.2.2 à mão
        # σs logo após a fissura de deformação imposta com a barra escolhida: ≤ fyk e wk ≤ 0,10 mm (D-818)
        sig = 0.8 * 3 * h / (2 * a.barra.area / 1e4)
        assert sig <= 500 + 1e-9
    assert all(c.atende for c in d.cortantes)


def test_parede_face_interna_vertical_governada_pela_agua(piscina):
    _r, d = piscina
    interna = next(a for a in d.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "interna")
    externa = next(a for a in d.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "externa")
    assert interna.pico_elu["combinacao"].startswith("Cheia")
    assert externa.pico_elu["combinacao"].startswith("Vazia")


def test_wood_armer_a_mao():
    """Wood (1968), k = 1: ma = 10, mb = −4, mab = 3 → m*a+ = 13, m*a− = −7 (não traciona), m*b+ = −1, m*b− = 7."""
    assert dp.wood_armer(10, -4, 3, "a", 1.0) == 13
    assert dp.wood_armer(10, -4, 3, "a", -1.0) == -7
    assert dp.wood_armer(10, -4, 3, "b", 1.0) == -1
    assert dp.wood_armer(10, -4, 3, "b", -1.0) == 7


@pytest.mark.norma("NBR 6118", "19.4.1")
def test_vrd1_com_tracao_a_mao():
    """19.4.1: VRd1 = [τRd·k·(1,2 + 40ρ1) + 0,15σcp]·bw·d; C30: fctk,inf = 0,7·0,3·30^⅔ = 2,028 MPa,
    fctd = 1,449 MPa, τRd = 0,362 MPa; d = 0,15, k = 1,45, ρ1 = 5e-4/0,15; tração N = 60 kN/m em h = 0,20 →
    σcp = −300 kPa."""
    from estructo.fundacoes.muros.motor import dimensionamento as dm
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1000
    trd = 0.25 * fctd
    rho = 5e-4 / 0.15
    oraculo = (trd * 1.45 * (1.2 + 40 * rho) + 0.15 * -300.0) * 0.15
    assert dm.vrd1_laje(0.15, 5e-4, 30.0, 1.4, sigma_cp=-300.0)["VRd1"] == pytest.approx(oraculo, rel=1e-9)


def test_escolha_da_barra_a_mao():
    """Sem retração e com esforço desprezível, vale ρmín·h = 0,15 %·20 = 3,0 cm²/m: a menor área ≥ 3,0 entre as
    candidatas (passo 2,5 cm, 10 a 20 cm, Ø ≤ h/8) é ø8 c/15 = 3,35 cm²/m (ø8 c/17,5 = 2,87 não atende).
    Com a retração (D-818): ø8 c/10 dá σs = 0,8·3·0,20/(2·5,03e-4) = 477 MPa e wk ≈ 0,33 mm > 0,10: recusada."""
    c0 = dp.CriteriosDimensionamento(retracao=False, wk_pela_altura=False)
    b, *_ = dp.escolher_barra(0.20, 0.045, 8.0, [(0.1, 0.0, "x", 0)], [], 30.0, c0)
    assert (b.diametro, b.espacamento) == (8.0, 0.15)
    c1 = dp.CriteriosDimensionamento(wk_pela_altura=False)
    sig = 0.8 * 3 * 0.20 / (2 * math.pi * 0.008 ** 2 / 4 / 0.10)
    assert sig == pytest.approx(477.5, abs=0.5)
    d = 0.20 - 0.045 - 0.008 - 0.004
    acri = min(0.10, 15 * 0.008) * min(0.20 - d + 7.5 * 0.008, 0.20)
    rho = math.pi * 0.008 ** 2 / 4 / acri
    f = 8.0 / (12.5 * 2.25) * sig / 210000.0
    wk = min(f * 3 * sig / (0.3 * 30 ** (2 / 3)), f * (4 / rho + 45))
    assert wk > 0.10
    b, *_ = dp.escolher_barra(0.20, 0.045, 8.0, [(0.1, 0.0, "x", 0)], [], 30.0, c1)
    assert b.area > math.pi * 0.8 ** 2 / 4 / 0.10
    sig_b = dp.sigma_retracao(0.20, b.area / 1e4, c1, 30.0)
    assert dp.wk_por_sigma(sig_b, 0.20, 0.20 - 0.045 - 0.008 - b.diametro / 2000, b, 30.0, 500.0) <= 0.10


def test_fct_ef_acima_de_c32():
    """Revisão A2: C40 tem fctm = 0,3·40^⅔ = 3,51 MPa > 3 MPa: vale o fctm."""
    assert dp.fct_efetivo(40.0, dp.CriteriosDimensionamento()) == pytest.approx(0.3 * 40 ** (2 / 3), rel=1e-6)
    assert dp.fct_efetivo(25.0, dp.CriteriosDimensionamento()) == 3.0


def test_cobrimento_maior_nas_faces_com_solo(piscina):
    r, _d = piscina
    d1 = dp.dimensionar(r, dp.CriteriosDimensionamento(cobrimento_solo=0.045))
    d2 = dp.dimensionar(r, dp.CriteriosDimensionamento(cobrimento_solo=0.080))
    ext1 = next(a for a in d1.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "externa")
    ext2 = next(a for a in d2.armaduras if a.superficie == "PA1" and a.direcao == "b" and a.rotulo == "externa")
    assert ext2.as_elu > ext1.as_elu                   # d menor na face do solo


def test_wk_da_estanqueidade_pela_altura():
    """EN 1992-3, tab. 7.105: hD/h = 1,5/0,2 = 7,5 → 0,2 − 0,15·2,5/30 = 0,1875 mm; ≤ 5 → 0,2; ≥ 35 → 0,05."""
    assert dp.wk_estanqueidade(1.5, 0.20) == pytest.approx(0.1875)
    assert dp.wk_estanqueidade(0.8, 0.20) == 0.2
    assert dp.wk_estanqueidade(8.0, 0.20) == 0.05


def test_wood_armer_vetorizado_igual_ao_escalar():
    """Revisão B3: o caminho de produção (`_wood_armer`, colunas ma, mb, mab, na, nb, nab) = `wood_armer` elemento a
    elemento; n* = n + |nab|."""
    import numpy as np
    el = np.array([[10.0, -4.0, 3.0, 5.0, -2.0, 1.5], [-6.0, 2.0, -1.0, 0.0, 3.0, -2.0]])
    for direcao, i_n in (("a", 3), ("b", 4)):
        for sinal in (1.0, -1.0):
            m, n = dp._wood_armer(el, direcao, sinal)
            for k in range(2):
                assert m[k] == pytest.approx(dp.wood_armer(*el[k, :3], direcao, sinal))
                assert n[k] == pytest.approx(el[k, i_n] + abs(el[k, 5]))
