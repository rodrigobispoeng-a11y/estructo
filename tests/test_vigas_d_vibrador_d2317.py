"""D-2317 (15/12/2026, RELGER do TQS V26 da obra-padrão): no CG do arranjo que dá a altura útil (D-2311) o CAD/Vigas
deixa a abertura do vibrador na face de cima e aceita a última camada com uma barra só. Conferido nos 287 CGs do
RELGER das quatro plantas (`tools/bench/cg_arranjo_relger.py`): 284 iguais com abertura de 30 a 44 mm, 226 sem.

Oráculos à mão (cobrimento 3,0 cm, estribo ø5, brita 19 mm → ah,mín = máx(2; φ; 1,2·1,9 = 2,28) cm, av,mín = máx(2;
φ; 0,95) cm), largura interna = bw − 2·(3,0 + 0,5):
- Transição V5 no P7, 3 ø25 em bw = 20 (interna 13): sem vibrador 3·2,5 + 2·2,5 = 12,5 ≤ 13 cabe numa camada,
  CG = 3,5 + 1,25 = 4,75; com 4,0 cm, 3·2,5 + 1·2,5 + 4,0 = 14,0 > 13 → 2 + 1: camadas a 4,75 e 4,75 + 2,5 + 2,5 =
  9,75, CG = (2·4,75 + 9,75)/3 = 6,42 (TQS «CG= 6.4»);
- Transição V7, 4 ø16 em bw = 20 (positivo, sem vibrador): 3 cabem (3·1,6 + 2·2,28 = 9,36 ≤ 13; 4: 13,24 > 13),
  3 + 1: camadas a 4,3 e 4,3 + 1,6 + 2,0 = 7,9, CG = (3·4,3 + 7,9)/4 = 5,2 (TQS «CG= 5.2»); sem a camada de uma
  barra, 2 + 2: 6,1;
- Transição V1, 4 ø10 em bw = 20 no negativo: 4·1,0 + 2·2,28 + 4,0 = 12,56 ≤ 13 numa camada, CG = 3,5 + 0,5 = 4,0
  (TQS 4,0; com a agulha de 45 mm do detalhamento, 13,06 > 13: 3 + 1, camadas a 4,0 e 4,0 + 1,0 + 2,0 = 7,0,
  CG = (3·4,0 + 7,0)/4 = 4,75)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm


def test_tres_25_em_20_com_vibrador_duas_camadas():
    assert dm.cg_camadas(3, 25.0, 20.0, 3.0, 5.0, 19.0, 0.0, True) == pytest.approx(4.75)
    assert dm.cg_camadas(3, 25.0, 20.0, 3.0, 5.0, 19.0, 4.0, True) == pytest.approx((2 * 4.75 + 9.75) / 3)


def test_quatro_16_em_20_tres_mais_uma():
    assert dm.cg_camadas(4, 16.0, 20.0, 3.0, 5.0, 19.0, 0.0, True) == pytest.approx(5.2)
    assert dm.cg_camadas(4, 16.0, 20.0, 3.0, 5.0, 19.0, 0.0, False) == pytest.approx(6.1)


def test_quatro_10_em_20_numa_camada_com_40mm():
    assert dm.cg_camadas(4, 10.0, 20.0, 3.0, 5.0, 19.0, 4.0, True) == pytest.approx(4.0)
    assert dm.cg_camadas(4, 10.0, 20.0, 3.0, 5.0, 19.0, 4.5, True) == pytest.approx(4.75)


def test_d_linha_so_na_face_de_cima():
    par = replace(dm.ParametrosViga(fck=30.0, cobrimento=0.03), bitolas_d=(25.0,), max_barras_d=4, vibrador_d=4.0,
                  camada_uma_barra_d=True)
    assert dm.d_linha_do_arranjo(13.5, 0.20, par, superior=True) == pytest.approx((2 * 4.75 + 9.75) / 3 / 100)
    assert dm.d_linha_do_arranjo(13.5, 0.20, par, superior=False) == pytest.approx(0.0475)


def test_desligado_igual_ao_detalhamento():
    par = replace(dm.ParametrosViga(fck=30.0, cobrimento=0.03), bitolas_d=(16.0,), max_barras_d=4)
    assert dm.d_linha_do_arranjo(8.0, 0.20, par, superior=True) == pytest.approx(0.061)
