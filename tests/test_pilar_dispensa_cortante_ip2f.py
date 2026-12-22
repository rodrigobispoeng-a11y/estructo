"""IP.2f (D-1374): dispensa do estribo mínimo de cortante no pilar (17.4.1.1.2 c) só por N de compressão e VSd ≤ Vc,
como o TQS (obra OBRA-10: P302 14 × 30, φ6,3 c/14 no TQS; c/6 com a leitura da D-238, que exige a seção sem tração).

Oráculo à mão (C30, γc 1,4, seção 14 × 30, cortante na direção da altura 14, bw = 0,30, d = 0,10):
- fctm = 0,3·30^(2/3) = 2,896 MPa (8.2.5); fctd = 0,7·2,896/1,4 = 1,448 MPa;
- Vc0 = 0,6·fctd·bw·d = 0,6·1448·0,30·0,10 = 26,06 kN (17.4.2.2);
- Nd = 15 kN, Md = 10 kN·m: σ = N/A − M/W = 15/0,042 − 10/(0,30·0,14²/6) = 357 − 10 204 = −9 847 kPa,
  tração acima de 0,7·fctm = 2 027 kPa: a leitura da D-238 não dispensa;
- VSd = 7 kN ≤ Vc0 ≤ Vc: com a dispensa como o TQS, o mínimo não vale (só a 18.4.3).
"""
import pytest

from estructo.pilares.transversal import cortante_modelo_i


def _c(**kw):
    return cortante_modelo_i(vsd=7.0, n_sd=15.0, m_sd=10.0, bw=0.30, h=0.14, d=0.10, fck=30.0, **kw)


def test_vc0_a_mao():
    assert _c().vc0 == pytest.approx(0.6 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1000 * 0.30 * 0.10, rel=1e-9)
    assert _c().vc0 == pytest.approx(26.06, abs=0.01)


def test_leitura_d238_nao_dispensa_com_a_secao_tracionada():
    c = _c()
    assert not c.dispensa_minimo and c.asw_s == pytest.approx(c.asw_s_min)


def test_como_o_tqs_dispensa_com_vsd_abaixo_de_vc():
    c = _c(dispensa_pela_cortante=True)
    assert c.dispensa_minimo and c.asw_s == 0.0


def test_como_o_tqs_nao_dispensa_com_tracao_ou_cortante_alta():
    assert not cortante_modelo_i(vsd=7.0, n_sd=-15.0, m_sd=10.0, bw=0.30, h=0.14, d=0.10, fck=30.0,
                                 dispensa_pela_cortante=True).dispensa_minimo
    assert not cortante_modelo_i(vsd=80.0, n_sd=15.0, m_sd=10.0, bw=0.30, h=0.14, d=0.10, fck=30.0,
                                 dispensa_pela_cortante=True).dispensa_minimo


def test_residuo_de_torcao_abaixo_de_5_por_cento_de_trd2_nao_pede_estribo_minimo():
    """Oráculo: TRd2 = 0,50·αv2·fcd·Ae·he·sen 2θ (17.5.1.5), θ = 45°; com TSd = 0,01 kN·m ≪ 5 % de TRd2 a torção
    fica de fora (como as vigas, D-1229) e o estribo sai só pela 18.4.3 (φ5 com φℓ 10: 12·10 = 120 mm, 18.4.3)."""
    from estructo.pilares.transversal import SolicitacaoTransversal, estribo_do_lance
    sol = SolicitacaoTransversal("ELU1", n=15.0, vx=7.0, vy=1.0, t=0.01, mx_max=1.0, my_max=10.0)
    kw = dict(b=0.30, h=0.14, phi_l=10.0, cobrimento=0.025, fck=30.0, bitolas_t=(5.0,))
    e = estribo_do_lance([sol], dispensa_pela_cortante=True, **kw)
    assert e.s == pytest.approx(120.0) and e.combinacoes[0].torcao is None
    assert estribo_do_lance([sol], **kw).s < 120.0
