"""V.6c3a: barras dobradas de suspensão (preferência do Eng. Rodrigo na D-293; geometria e tensão na D-294).

Oráculo à mão (viga 20 × 50, c = 2,5 cm, estribo φ5, barras φ12,5, CA-50, C25):
- y de baixo = 2,5 + 0,5 + 1,25/2 = 3,625 cm; de cima = 50 − 3,625 = 46,375 cm; desnível z = 42,75 cm;
  a 45°: projeção = z = 42,75 cm e trecho inclinado = z/sen 45° = 60,46 cm;
- fywd das dobradas = mín(0,7·500/1,15; 435) MPa = 30,43 kN/cm² (17.4.2.2);
- cada barra suspende pelos dois trechos 2·A1·sen 45°·fywd = 2·1,2272·0,7071·30,43 = 52,82 kN;
- ℓb de cima (y = 46,4 cm > 30 cm com h < 60: má aderência, 9.3.1): fctd = 0,7·0,3·25^(2/3)/1,4 = 1,282 MPa,
  fbd = 2,25·0,7·1·fctd = 2,020 MPa, ℓb = φ/4·fyd/fbd = 1,25/4·434,8/2,020 = 67,3 cm ≥ 25φ (9.4.2.4);
- vão com q = 10 kN/m: 2 φ12,5 embaixo e 2 φ10 porta-estribos em cima; numa alma de 20 cm cabem 4 φ12,5 por camada
  (livre 20 − 2·3 = 14 cm, ah = máx(2; 1,25; 1,2·1,9) = 2,28 cm: 4·1,25 + 3·2,28 = 11,8 ≤ 14 < 5·1,25 + 4·2,28),
  então entram no máximo 2 dobradas na 1ª camada de cada face.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-522, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


# estes testes são das dobradas e dos estribos de suspensão; o padrão passou a grampos em U (D-405)
SEM_GRAMPO = am.ParametrosArmacao(suspensao_grampo=False)

A1 = math.pi * 1.25 ** 2 / 4
Z = 50 - 2 * (2.5 + 0.5 + 0.625)
FYWD_DOB = 0.7 * 50 / 1.15
F1 = 2 * A1 * math.sin(math.radians(45)) * FYWD_DOB
FCTD = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
LB = max(1.25 / 4 * 500 / 1.15 / (2.25 * 0.7 * FCTD), 25 * 1.25)


def _armada(q: float):
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), _par())
    return res, am.armar_viga(res)


def test_oraculo_numerico():
    assert F1 == pytest.approx(52.82, abs=0.01) and LB == pytest.approx(67.3, abs=0.05)


def test_dobradas_levam_a_reacao_inteira():
    """Rd = 100 kN no meio: ⌈100/52,82⌉ = 2 dobradas, que cabem; nenhum estribo de suspensão."""
    res, arm = _armada(10.0)
    n_est = len(arm.estribos)
    [dob] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)], SEM_GRAMPO)
    assert isinstance(dob, am.DobradaViga) and dob.qtd == 2 == math.ceil(100 / F1)
    assert len(arm.estribos) == n_est and arm.dobradas == [dob]
    assert dob.y_sup - dob.y_inf == pytest.approx(Z) and dob.projecao == pytest.approx(Z)
    assert dob.inclinado == pytest.approx(Z * math.sqrt(2)) and dob.reto_inf == pytest.approx(15.0)
    assert dob.reto_sup == pytest.approx(LB, rel=1e-3)
    meia = (15.0 / 2 + Z + LB) / 100
    assert (dob.s0, dob.s1) == pytest.approx((2.5 - meia, 2.5 + meia), rel=1e-3)
    assert dob.comprimento == math.ceil(15.0 + 2 * Z * math.sqrt(2) + 2 * LB - 1e-3)
    # peça própria na tabela de ferros, depois das barras e antes dos estribos
    [pos] = [p for p in arm.posicoes() if p.marca == arm.marca(dob)]
    assert pos.quantidade == 2 and pos.comprimento_cm == dob.comprimento
    assert all(arm.marca(b) < arm.marca(dob) for b in arm.barras if b.face != am.PELE)
    assert all(arm.marca(dob) < arm.marca(e) for e in arm.estribos)
    pts = dob.pontos()
    assert pts[0] == pytest.approx((dob.s0, dob.y_sup)) and pts[2][1] == pytest.approx(dob.y_inf)


def test_o_que_nao_cabe_vai_para_estribos():
    """Rd = 200 kN: seriam ⌈200/52,82⌉ = 4, só cabem 2 (105,64 kN); o resto, 94,36 kN, em estribos φ5 de 2 ramos:
    94,36/43,48 = 2,170 cm², ⌈2,170/0,3927⌉ = 6."""
    res, arm = _armada(10.0)
    dob, est = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 200.0, 0.15, 0.40)], SEM_GRAMPO)
    assert dob.qtd == 2 and est.suspensao == "V7"
    resto = 200 - 2 * F1
    assert est.qtd == math.ceil(resto / (50 / 1.15) / (2 * math.pi * 0.5 ** 2 / 4)) == 6
    assert any("o que as dobradas não levam" in c[2] for c in arm.comprimentos)


def test_sem_espaco_ou_fora_da_viga_so_estribos():
    """q = 24 kN/m: 4 φ12,5 embaixo enchem a camada, nenhuma dobrada cabe (6 estribos, como na V.6c1). Junto ao apoio
    (s = 0,3 m) a peça sairia da viga: só estribos."""
    res, arm = _armada(24.0)
    [est] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)], SEM_GRAMPO)
    assert isinstance(est, am.EstriboViga) and est.qtd == 6 and arm.dobradas == []
    assert any("não cabem na 1ª camada" in c[2] for c in arm.comprimentos)
    res, arm = _armada(10.0)
    [est] = am.suspender(arm, res, [am.CargaIndireta("V8", 0.3, 50.0, 0.15, 0.40)], SEM_GRAMPO)
    assert isinstance(est, am.EstriboViga) and any("sai da viga" in c[2] for c in arm.comprimentos)


def test_duas_cargas_disputam_o_espaco_e_opcao_desligada():
    """Duas vigas apoiadas lado a lado: as dobradas da primeira ocupam a camada; a segunda (a 0,3 m) só tem estribos.
    Com `suspensao_dobrada=False`, tudo em estribos (o comportamento da V.6c1)."""
    res, arm = _armada(10.0)
    novos = am.suspender(arm, res, [am.CargaIndireta("V7", 2.4, 100.0, 0.15, 0.40),
                                    am.CargaIndireta("V8", 2.7, 100.0, 0.15, 0.40)], SEM_GRAMPO)
    assert [type(p).__name__ for p in novos] == ["DobradaViga", "EstriboViga"]
    res, arm = _armada(10.0)
    [est] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)],
                         am.ParametrosArmacao(suspensao_grampo=False, suspensao_dobrada=False))
    assert est.qtd == math.ceil(100 / (50 / 1.15) / (2 * math.pi * 0.5 ** 2 / 4)) and arm.dobradas == []


def test_face_com_duas_camadas_so_estribos():
    """q = 40 kN/m: embaixo passam 6 φ12,5 no meio, em duas camadas (4 + 2); uma dobrada iria para a 2ª camada, fora
    do y da 1ª camada da peça, então só estribos: ⌈(150/43,48)/0,3927⌉ = 9."""
    res, arm = _armada(40.0)
    assert am._n_barras(arm.barras, am.INFERIOR, 2.5) == 6
    [est] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 150.0, 0.15, 0.40)], SEM_GRAMPO)
    assert isinstance(est, am.EstriboViga) and arm.dobradas == []
    assert est.qtd == math.ceil(150 / (50 / 1.15) / (2 * math.pi * 0.5 ** 2 / 4)) == 9
