"""V.6c4b1: armadura da região do furo que não dispensa a verificação (13.2.5.1), modelo de dois banzos (D67 do
VigaCalc: Leonhardt e Mönnig v. 3; Fusco).

Oráculo à mão (biapoiada de 5 m entre centros, 20 × 50, C25, CA-50, c = 2,5 cm, φt 5, φ12,5): abertura retangular
de 30 cm (ao longo da viga) × 15 cm, centro em s = 1,5 m, topo a 17,5 cm do topo (banzos hs = hi = 17,5 cm; não
dispensa: 30 > 12 cm).
- q = 20 kN/m: M(x) = 10·x·(5 − x); bordas 1,35 e 1,65 m: Md = 10·1,65·3,35 = 55,275 kN·m = 5527,5 kN·cm;
  V(x) = 20·(2,5 − x), Vd = 20·1,15 = 23 kN;
- z = 50 − 17,5 = 32,5 cm; N = 5527,5/32,5 = 170,08 kN; banzos iguais: 11,5 kN cada; Mb = 11,5·30/2 = 172,5 kN·cm;
- banzo tracionado (de baixo): eixo das barras a 2,5 + 0,5 + 0,625 = 3,625 cm, zt = 17,5 − 7,25 = 10,25 cm;
  camada = 170,08/2 + 172,5/10,25 = 101,87 kN; As = 2·101,87/43,478 = 4,686 cm²;
- banzo comprimido: σ = 170,08/(20·17,5) + 6·172,5/(20·17,5²) = 0,48594 + 0,16898 = 0,65492 kN/cm² = 6,549 MPa (C25: αc·ηc = 0,85)
  ≤ 0,85·25/1,4 = 15,18 MPa;
- cortante dos banzos, d = 17,5 − 3,625 = 13,875 cm: VRd2 = 0,27·0,9·1,7857·20·13,875 = 120,4 kN;
  comprimido: Vc = 0,6·0,12825·20·13,875 = 21,35 kN > 11,5, vale a mínima 0,2·2,565/500·20 = 0,02052 cm²/cm
  = 2,052 cm²/m; tracionado (sem Vc): 11,5/(0,9·13,875·43,478) = 0,02118 cm²/cm = 2,118 cm²/m;
- suspensão: 23/43,478 = 0,529 cm² de cada lado, numa faixa de 17,5 cm.
- q = 60 kN/m (tudo × 3): σ = 3·0,65492 = 1,9648 kN/cm² = 19,65 MPa > 15,18: não resiste (ERRO VIG-10).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import avisos as av
from estructo.vigas import central
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

FURO = FuroNaViga("F1", 1.5, 0.30, 0.15, 0.175)


def _res(q: float):
    v = replace(_viga([0.0, 5.0]), furos=(FURO,))
    return dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), _par())


def test_dois_banzos_oraculo():
    r = _res(20.0)
    [f] = r.furos
    assert not f.dispensa and f.ok_borda
    a = f.armadura
    assert (a.hs, a.hi, a.a, a.z) == pytest.approx((17.5, 17.5, 30.0, 32.5))
    assert a.md == pytest.approx(5527.5, rel=1e-3) and a.vd == pytest.approx(23.0, rel=1e-3)
    assert a.n == pytest.approx(170.08, abs=0.02) and a.v_sup == pytest.approx(11.5, rel=1e-3) == a.v_inf
    assert a.mb_inf == pytest.approx(172.5, rel=1e-3) and a.tracionado_embaixo
    assert a.as_tracionado == pytest.approx(4.686, abs=0.002) and a.as_long == pytest.approx(2.343, abs=0.001)
    assert a.sigma_comprimido == pytest.approx(6.549, abs=0.002) and a.sigma_lim == pytest.approx(15.18, abs=0.01)
    assert a.vrd2_sup == pytest.approx(120.4, abs=0.1)
    assert a.asw_sup == pytest.approx(2.052, abs=0.001) and a.asw_inf == pytest.approx(2.118, abs=0.002)
    assert a.asw_suspensao == pytest.approx(0.529, abs=0.001) and a.trecho_suspensao == 17.5
    assert a.ok and r.ok
    assert any("Furo F1: não dispensa" in x and "dois banzos" in x for x in r.avisos)


def test_banzo_comprimido_esmagado_vira_erro():
    r = _res(60.0)
    [f] = r.furos
    assert f.armadura.sigma_comprimido == pytest.approx(19.65, abs=0.01) and not f.armadura.ok and not r.ok

    class _P:
        id, nome = "P1", "Térreo"
        vigas = []
    ed = type("E", (), {"pavimentos": [_P]})()
    lista = central.avisos_de_vigas(None, ed, [central.ResultadoVigaEdificio("P1", "V1", r)])
    [e] = [a for a in lista if a.codigo == "VIG-10"]
    assert e.gravidade == av.ERRO and "banzo comprimido (17,5 cm) passa de αc·ηc·fcd (19,6" in e.mensagem
    assert not any(a.codigo == "VIG-06" and "αc·ηc·fcd" in a.mensagem for a in lista)


def test_furo_que_dispensa_ou_na_face_nao_dimensiona():
    v = replace(_viga([0.0, 5.0]), furos=(FuroNaViga("F1", 2.5, 0.10, 0.10, 0.20, circular=True),
                                          FuroNaViga("F2", 0.6, 0.30, 0.15, 0.02)))
    r = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),)), _par())
    a, b = r.furos
    assert a.dispensa and a.armadura is None and not b.ok_borda and b.armadura is None


def test_concreto_c60_reduz_alfa_c_e_usa_fctm_logaritmico():
    """C60 (8.2.5 e 8.2.10.1), mesma abertura e esforços do q = 20:
    - αc = 0,85·(1 − 10/200) = 0,8075; ηc = (40/60)^(1/3) = 0,87358; fcd = 60/1,4 = 42,857 MPa:
      σlim = 0,8075·0,87358·42,857 = 30,232 MPa;
    - fctm = 2,12·ln(1 + 0,1·(60 + 8)) = 2,12·ln 7,8 = 4,3547 MPa; mínima 0,2·4,3547/500·20 = 0,034838 cm²/cm
      = 3,484 cm²/m, que vale nos dois banzos (o tracionado pediria 2,118 cm²/m);
    - VRd2 = 0,27·(1 − 60/250)·4,2857·20·13,875 = 244,05 kN."""
    from estructo.vigas import furos as fu
    a = fu.dimensionar("F1", 17.5, 17.5, 30.0, 50.0, 20.0, 2.5, 60.0, 500.0, 500.0, 5527.5, 23.0, 5.0, 12.5)
    assert a.sigma_lim == pytest.approx(30.232, abs=0.005)
    assert a.asw_sup == pytest.approx(3.484, abs=0.001) and a.asw_inf == pytest.approx(3.484, abs=0.001)
    assert a.vrd2_sup == pytest.approx(244.05, abs=0.05) and a.ok
