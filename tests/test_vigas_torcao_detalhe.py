"""Torção no detalhamento (pedido do Eng. Rodrigo, 18/11/2026; D-408): estribos fechados (18.3.4) e barras longitudinais
de torção ΔAsl = (Asl/ue)·Δu em cada face (17.5.1.6 b).

Caso: viga 20/50 biapoiada, eixos a 5,0 m (pilares de 20 cm), q = 24 kN/m, TSd = 10 kN·m constante; fck 25 MPa,
c = 2,5 cm, φt = 5 mm, φℓ estimada 12,5 mm.

Oráculo (à mão):
- c1 = 2,5 + 0,5 + 0,625 = 3,625 cm; A = 1000 cm², u = 140 cm, A/u = 7,143 < 2·c1 = 7,25 → he = A/u e Ae pelos eixos
  das barras de canto (17.5.1.4.1): lados 20 − 7,25 = 12,75 e 50 − 7,25 = 42,75 cm; Ae = 545,06 cm².
- Asl/ue = TSd/(2·Ae·fywd·tg θ) = 1000/(2·545,06·43,48·1) = 0,02110 cm²/cm (θ = 45°); mínimo ρ·he = 0,2·2,565/500·7,143 =
  0,00733 → vale 0,02110.
- em cima e embaixo: ΔAsl = 0,02110·12,75 = 0,269 cm² → 2 φ10 (no mínimo 2, um por canto).
- cada face lateral: ΔAsl = 0,02110·42,75 = 0,902 cm²; h = 50 cm, sem pele; φ8 (0,503 cm²): ⌈0,902/0,503⌉ = 2 por face;
  altura livre 50 − 2·(2,5 + 2) = 41 cm, ⌈41/20⌉ − 1 = 2 → 2 por face, 4 barras.
"""
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
from tests.test_vigas_v6_armacao import PASSO, _par, _viga


def _caso(**k):
    xs = [i * PASSO for i in range(int(round(5.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(24 * x * (5 - x) / 2 for x in xs),
                        tuple(24 * (2.5 - x) for x in xs), tuple(10.0 for _ in xs))
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (diag,)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def test_barras_de_torcao_pelo_calculo_a_mao():
    res, arm = _caso()
    tor = res.cortante[0].torcao
    assert tor.asl_adotada == pytest.approx(1000 / (2 * 12.75 * 42.75 * 50 / 1.15), rel=1e-3)
    assert tor.asl_adotada == pytest.approx(0.02110, abs=1e-5)
    # D-408 respondida (Eng. Rodrigo, 18/11/2026: «sim», como no TQS): o ΔAsl de cima e de baixo soma à flexão; não há
    # mais peça de torção separada (o oráculo anterior, 2 φ10 a mais em cada face, saiu por esse critério dele)
    assert not [b for b in arm.barras if "torção" in b.descricao and b.face != am.PELE]
    # à mão: ΔAsl = (Asl/ue)·Δu = 0,02110 · 12,75 = 0,269 cm² por face (Δu = lado b da parede, 12,75 cm)
    d_asl = 0.02110 * 12.75
    assert tor.asl_face(True) == pytest.approx(d_asl, rel=1e-3)
    sf = next(f for f in res.flexao if f.rotulo.startswith("Vão"))
    as_pos = sum(b.qtd * math.pi * (b.phi / 10) ** 2 / 4 for b in arm.barras
                 if b.face == am.INFERIOR and b.papel == am.PRINCIPAL and b.s0 <= sf.s <= b.s1)
    assert as_pos >= sf.resultado.as_adotada + d_asl - 1e-6
    (pele,) = [b for b in arm.barras if b.face == am.PELE]
    assert pele.qtd == 4 and pele.phi == 8.0 and "torção" in pele.descricao
    assert math.ceil(0.02110 * 42.75 / (math.pi * 0.8 ** 2 / 4)) == 2


def test_torcao_fecha_o_estribo_mesmo_com_o_criterio_de_aberto():
    _res, arm = _caso(estribo_aberto=True)
    assert all(not e.aberto for e in arm.estribos)
    assert any("torção, 18.3.4" in a for a in arm.avisos)


def test_com_torcao_o_estribo_e_fechado_com_o_lado_de_cima_sobreposto():
    """Exemplo do escritório «9 N10 ø 8 C=155» (18/11/2026): C = o do estribo normal + b. À mão, 20/50, c = 2,5,
    φt 5 mm: b = 15, h = 45, gancho 6,25 → normal 2·(15 + 45) + 2·6,25 = 132,5; fechado 132,5 + 15 = 147,5 → 148."""
    _res, arm = _caso()
    (e,) = arm.estribos
    assert e.fechado and e.comprimento == 148
    _res, arm = _caso(estribo_fechado_torcao=False)
    (e,) = arm.estribos
    assert not e.fechado and e.comprimento == 133


def test_com_torcao_nao_ha_estribo_em_c():
    _res, arm = _caso(estribo_em_c=True)
    assert all(not e.em_c for e in arm.estribos)
