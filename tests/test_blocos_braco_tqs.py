"""Q.5k7 (D-706): braço da treliça como o MBT do TQS, z = d − x/2, com x pela tensão do pilar espraiada a 45°.

Oráculo: listagem do TQS V26 do CT-B3 (rodada da ponte de 30/11/2026, EST-TESTE-BLOCOS-3, INB padrão, d' = 7,2 cm):
x = 6,46 cm, z = 69,6 cm, θ = 55,7°, c = 47,5 cm, Rs = 73,12 tf sem γn. Conta à mão da condição (NBR 6118:2023,
22.3.2): limite 0,85·αv2·fcd = 0,85·(1 − 25/250)·25/1,4 = 13,66 MPa; Nd = 1,2 × 2100 = 2520 kN (γn da D-704); em
x = 6,46 cm, z = 72,8 − 3,23 = 69,57 cm, sen²θ = 69,57²/(69,57² + 47,5²) = 0,6820 e a tensão é
2520/[(0,5 + 0,1292)(0,3 + 0,1292)·0,6820] = 13,69 MPa ≈ limite.
"""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

D_LINHA = 0.072


def _ct_b3():
    est = tuple(Estaca(f"E{k}", x, 0.0, 0.40) for k, x in enumerate((-0.6, 0.6), 1))
    return Bloco("CT-B3", ((-1.0, -0.4), (1.0, -0.4), (1.0, 0.4), (-1.0, 0.4)), 0.80, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.30)),), fck=25.0)


def _carga(n):
    return Carregamento("ELU", {"P1": Esforcos(N=n)}, com_peso_proprio=False)


def test_x_e_z_do_ct_b3_como_o_tqs():
    b = _ct_b3()
    x, z = bi.braco_tqs(b, _carga(2520.0), 0.80 - D_LINHA)
    assert x == pytest.approx(0.0646, abs=3e-4)            # TQS 6,46 cm
    assert z == pytest.approx(0.696, abs=1e-3)             # TQS 69,6 cm
    assert math.degrees(math.atan2(z, 0.475)) == pytest.approx(55.7, abs=0.05)
    lim = 0.85 * (1 - 25 / 250) * 25 / 1.4 * 1000

    def sigma(xx):
        zz = 0.728 - xx / 2
        return 2520.0 / ((0.5 + 2 * xx) * (0.3 + 2 * xx) * zz ** 2 / (zz ** 2 + 0.475 ** 2))
    assert sigma(x) <= lim < sigma(x - bi.PASSO_X_TQS)


def test_tirante_do_ct_b3_com_o_braco_do_tqs():
    """Rs = R·c/z (nó do pilar a ap/4 do eixo): sem γn, 1050 × 0,475/0,6956 = 717 kN = 73,1 tf (TQS 73,12 tf)."""
    b = _ct_b3()
    carga = _carga(2520.0)                                 # já com γn: R = 1260 por estaca
    reac = rc.rigido_6gl(b, carga)
    t = bi.resolver(bi.montar(b, carga, reac, d_linha=D_LINHA, braco="TQS"), b)
    tir = max(br.forca for br in t.barras if br.barra.tipo == "tirante")
    _x, z = bi.braco_tqs(b, carga, 0.80 - D_LINHA)
    assert tir == pytest.approx(1260.0 * 0.475 / z, rel=1e-6)
    assert tir / 1.2 / 9.80665 == pytest.approx(73.12, rel=5e-3)


def test_braco_beta_d_continua_disponivel():
    b = _ct_b3()
    carga = _carga(2100.0)
    reac = rc.rigido_6gl(b, carga)
    t = bi.resolver(bi.montar(b, carga, reac, d_linha=D_LINHA, braco="β·d"), b)
    tir = max(br.forca for br in t.barras if br.barra.tipo == "tirante")
    assert tir == pytest.approx(1050.0 * 0.475 / (0.85 * 0.728), rel=1e-6)
    with pytest.raises(ValueError):
        bi.montar(b, carga, reac, braco="z")
