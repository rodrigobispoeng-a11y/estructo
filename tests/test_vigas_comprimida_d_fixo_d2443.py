"""D-2443 (VI.11d2h, 22/12/2026): na armadura dupla do negativo com o d′ do arranjo (D-2490), a armadura comprimida
fica no d′ fixo da face oposta, não no CG das barras tracionadas.

Oráculo 1, cálculo à mão (NBR 6118 17.2.2 e 17.2.4.1; αc = 0,85, λ = 0,8, εcu = 3,5 ‰, x/d ≤ 0,45 da 14.6.4.3):
viga 15 × 50, fck 30, CA-50, c = 3 cm, estribo ø8, Mk = −16,69 tf·m (Md = 1,4 × 16,69 × 9,80665 = 229,14 kN·m).
4 ø25 numa barra por camada (15 cm, `cg_camadas_tqs` da D-2424): camadas a 5,05, 10,05, 15,05 e 20,05 cm, CG 12,55 cm
→ d = 37,45 cm.
x = 0,45·37,45 = 16,8525 cm; Rc = 0,85·(3/1,4)·15·0,8·16,8525 = 368,36 kN; z = 37,45 − 0,4·16,8525 = 30,709 cm;
Mlim = 11 312 kN·cm; ΔM = 22 914 − 11 312 = 11 602 kN·cm; d′c = 5 cm: braço 32,45 cm.
As = 368,36/43,478 + 11 602/(43,478·32,45) = 8,472 + 8,223 = 16,70 cm²; ε′ = 3,5 ‰·(16,85 − 5)/16,85 = 2,46 ‰ > εyd,
σ′ = fyd: As′ = 8,22 cm².
Oráculo 2, TQS V25 (RELDTFPS.LST da EST-OP-TRANS-16, Tipo 1, V6 no P2, só leitura, fora do repositório): 4 ø25, ycg
12,3 cm, As = 16,85 e Asl = 8,43 cm² (o CG do TQS é 0,25 cm menor: 1 % na As, 2,5 % na Asl).
"""
from __future__ import annotations

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas import parametros as pm

MD = -1.4 * 16.69 * 9.80665          # kN·m


def _par(fixa: bool) -> dm.ParametrosViga:
    return dm.ParametrosViga(fck=30.0, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), espacamentos_tqs_d=True,
                             tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.03, escolha_direta_d=True,
                             phi_estribo=8.0, cobrimento=0.03, comprimida_fixa_d=fixa)


def test_comprimida_no_d_fixo_bate_a_conta_a_mao_e_o_tqs():
    r, barras = dm._escolha_direta(0.15, 0.50, 0.05, MD, _par(True), None, None, pm.PADRAO, None)
    assert barras == (4, 25.0) and r.d_linha == pytest.approx(12.55, abs=0.01)
    assert r.armadura_dupla
    assert r.as_adotada == pytest.approx(16.70, abs=0.02) and r.as_comp == pytest.approx(8.22, abs=0.02)
    assert r.as_adotada == pytest.approx(16.85, rel=0.02) and r.as_comp == pytest.approx(8.43, rel=0.03)   # TQS


def test_sem_o_criterio_a_comprimida_no_cg_das_tracionadas_estoura():
    # d′c = 12,55 cm: ε′ = 3,5 ‰·(16,85 − 12,55)/16,85 = 0,89 ‰, As′ enorme, passa de 4 % Ac e a escolha desiste
    assert dm._escolha_direta(0.15, 0.50, 0.05, MD, _par(False), None, None, pm.PADRAO, None) is None
