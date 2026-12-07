"""VI.10b8 (achado C10 das obras reais): viga estreita na torção.

- D-1228: he = A/u ≤ bw − 2·c1 (NBR 6118:2023 + Emenda 1:2026, 17.5.1.4.1) é limite de he; a viga 14 × 50 com
  cobrimento 3,0 cm, que o Estructo recusava, é dimensionada (o TQS V26 faz o mesmo: he = bw − 2·c1, sem mensagem).
- D-1229: TSd < 5 % de TRd2 é desprezado (resíduo da torção de compatibilidade, 14.6.6.2 e 17.5.1.2), como o
  «limite mínimo de momento de torção» do CAD/Vigas do TQS (VC8_LIMDMT = 5 %, PRJ-0001.INS das três obras).

Oráculo à mão (C25, γc = 1,4, CA-50, modelo I, θ = 45°): bw = 14, h = 50 cm; c1 = 3,0 + 0,5 + 1,6/2 = 4,3 cm.
A/u = 700/128 = 5,469 cm < 2·c1 = 8,6 cm e > bw − 2·c1 = 5,4 cm → he = 5,4 cm; Ae = 5,4·(50 − 8,6) = 5,4·41,4 =
223,56 cm²; TRd2 = 0,5·αv2·fcd·Ae·he = 0,5·0,9·1,7857·223,56·5,4 = 970,1 kN·cm = 9,701 kN·m; 5 % = 0,485 kN·m.
Com TSd = 0,60 kN·m (6,2 %): A90/s = 60/(2·223,56·43,478) = 0,0030865 cm²/cm por ramo.
"""
from __future__ import annotations

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

L = 4.0
PAR = dm.ParametrosViga(fck=25, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)


def _viga() -> VigaEntrada:
    a, b = ApoioViga("P1", PILAR, -0.10, 0.10), ApoioViga("P2", PILAR, L - 0.10, L + 0.10)
    return VigaEntrada("V1", "V1", 0.14, 0.50, L, (a, b), (VaoViga(1, a.s1, b.s0, a, b),))


def _esforco(t: float) -> EsforcoViga:
    xs = tuple(i * L / 32 for i in range(33))
    q = 10.0
    d = DiagramaViga("ELU1", ELU, xs, tuple(q * x * (L - x) / 2 for x in xs), tuple(q * (L / 2 - x) for x in xs),
                     tuple(t for _ in xs))
    return EsforcoViga("V1", DIGITADO, (d,))


def test_viga_de_14_cm_com_cobrimento_3_e_dimensionada_com_he_limitado():
    r = dm.dimensionar_viga(_viga(), _esforco(0.60), PAR)
    [tr] = r.cortante
    assert PAR.c1 == pytest.approx(0.043)
    p = tr.torcao.parede
    assert p.he_limitado and p.he == pytest.approx(5.4) and p.ae == pytest.approx(223.56)
    assert tr.torcao.trd2 == pytest.approx(970.1, abs=0.1)
    assert tr.torcao.a90 == pytest.approx(60 / (2 * 223.56 * 50 / 1.15), rel=1e-9)
    assert any("D-1228" in a for a in r.avisos)


def test_torcao_abaixo_de_5_porcento_de_trd2_e_desprezada():
    r = dm.dimensionar_viga(_viga(), _esforco(0.40), PAR)          # 0,40 < 0,485 kN·m
    [tr] = r.cortante
    assert tr.tsd == pytest.approx(0.40) and tr.torcao is None
    sem = dm.dimensionar_viga(_viga(), _esforco(0.0), PAR)
    assert tr.estribos.por_ramo == pytest.approx(sem.cortante[0].estribos.por_ramo)   # só a cortante
    assert any("D-1229" in a and "desprezada" in a for a in r.avisos)


def test_limite_zero_considera_qualquer_torcao():
    from dataclasses import replace
    r = dm.dimensionar_viga(_viga(), _esforco(0.40), replace(PAR, torcao_limite_trd2=0.0))
    assert r.cortante[0].torcao is not None
    assert r.cortante[0].torcao.a90 == pytest.approx(40 / (2 * 223.56 * 50 / 1.15), rel=1e-9)


def test_criterio_padrao_igual_ao_dos_parametros():
    from estructo import criterios as cr
    assert cr.POR_CHAVE["vigas_torcao_limite_trd2"].padrao == pytest.approx(PAR.torcao_limite_trd2) == 0.05
    assert cr.valor_efetivo("vigas_torcao_limite_trd2", (), "NBR 6118:2023").valor == pytest.approx(0.05)
