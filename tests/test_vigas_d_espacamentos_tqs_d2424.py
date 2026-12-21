"""D-2424 (21/12/2026): camadas do arranjo da altura útil (D-2311) pelos espaçamentos dos critérios do CAD/Vigas do
TQS V26 (critérios 82 a 85 do VIGAS.XML, PRJ-0001.INS «2.0 0.0 2.0 2.0»): ah,mín = máx(2 cm; φ), sem o 1,2·dmáx da
brita; 2 cm a mais numa camada de cima (vibrador); a camada leva k barras com k·φ + (k − 1)·ah + adicional
estritamente menor que a largura interna; uma barra por camada quando duas não cabem. RELGER da obra-padrão e da
geometria especial (`tools/bench/cg_arranjo_relger.py`): 419 de 419 CGs iguais (antes 412).

Oráculos à mão (cobrimento 3,0 cm, estribo ø5, av = máx(2; φ; 0,95) cm), largura interna = bw − 2·(3,0 + 0,5):
- geometria, Tipo V6 no P6, 3 ø20 em bw = 15 (interna 8), em cima: 2·2,0 + 1·2,0 + 2,0 = 8,0, não menor que 8 → uma
  barra por camada, camadas a 3,5 + 1,0 = 4,5, 4,5 + 2,0 + 2,0 = 8,5 e 12,5, CG = 8,5 (TQS «CG= 8.5», As 9,00 cm²);
- geometria, Tipo V5 vão 3, 3 ø12,5 em bw = 15 embaixo: 3·1,25 + 2·2,0 = 7,75 < 8 numa camada, CG = 3,5 + 0,625 =
  4,125 (TQS «CG= 4.1»; com a brita, ah = 2,28: 8,31 > 8, 2 + 1, 5,21);
- geometria, Piso 1 V1 vão 1, 3 ø10 em bw = 15 em cima: 2·1,0 + 2,0 + 2,0 = 6,0 < 8 e 3·1,0 + 2·2,0 + 2,0 = 9,0 > 8 →
  2 + 1, camadas a 4,0 e 4,0 + 1,0 + 2,0 = 7,0, CG = (2·4,0 + 7,0)/3 = 5,0 (TQS «CG= 5.0»);
- obra-padrão, Transição V5 no P7, 3 ø25 em bw = 20 (interna 13) em cima: 2·2,5 + 2,5 + 2,0 = 9,5 < 13 e 3·2,5 +
  2·2,5 + 2,0 = 14,5 > 13 → 2 + 1, camadas a 4,75 e 4,75 + 2,5 + 2,5 = 9,75, CG = 6,42 (TQS «CG= 6.4»)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm


def test_tres_20_em_15_uma_por_camada():
    assert dm.cg_camadas_tqs(3, 20.0, 15.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx(8.5)


def test_tres_12_5_em_15_embaixo_uma_camada():
    assert dm.cg_camadas_tqs(3, 12.5, 15.0, 3.0, 5.0, 19.0, 0.0) == pytest.approx(4.125)


def test_tres_10_em_15_em_cima_duas_mais_uma():
    assert dm.cg_camadas_tqs(3, 10.0, 15.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx(5.0)


def test_tres_25_em_20_em_cima_duas_mais_uma():
    assert dm.cg_camadas_tqs(3, 25.0, 20.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx((2 * 4.75 + 9.75) / 3)


def test_d_linha_do_arranjo_usa_o_criterio():
    """Ligado, o d′ do negativo de 3 ø20 em 15 cm é o CG de 8,5 cm; desligado, a abertura de 4 cm da D-2317 (2 + 1:
    camadas a 4,5 e 4,5 + 2,0 + 2,0 = 8,5, CG = (2·4,5 + 8,5)/3 = 5,83)."""
    par = replace(dm.ParametrosViga(fck=30.0), bitolas_d=(20.0,), vibrador_d=4.0, camada_uma_barra_d=True,
                  cobrimento=0.03, phi_estribo=5.0)
    assert dm.d_linha_do_arranjo(9.0, 0.15, par, superior=True) == pytest.approx(0.0583333, abs=1e-6)
    par = replace(par, espacamentos_tqs_d=True)
    assert dm.d_linha_do_arranjo(9.0, 0.15, par, superior=True) == pytest.approx(0.085)
