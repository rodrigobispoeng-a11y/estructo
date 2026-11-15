"""U.13a: armação do pilar ao longo dos lances. Oráculos à mão (NBR 6118:2023, 9.3.2.1, 9.4.2.4, 9.4.2.5, 9.5.2.3)."""
from __future__ import annotations

import pytest

from estructo.pilares import armacao as ar


def test_traspasse_de_compressao_a_mao():
    """C25, CA-50, boa aderência. fctm = 0,3·25^(2/3) = 2,5650; fctd = 0,7·2,5650/1,4 = 1,2825; fbd = 2,25·1,2825 =
    2,8856 MPa; fyd = 500/1,15 = 434,78 MPa.
    φ10: ℓb = 10/4·434,78/2,8856 = 376,7 mm (≥ 25φ = 250); ℓ0c = máx(376,7; 0,6·376,7 = 226; 150; 200) = 376,7 mm;
    40φ = 400 mm → 40 cm. φ12,5: ℓb = 470,8 mm; 40φ = 500 → 50 cm. φ20: ℓb = 753,4; 40φ = 800 → 80 cm.
    C20: fctm = 0,3·20^(2/3) = 2,2104; fbd = 2,25·0,7·2,2104/1,4 = 2,4867; φ10: ℓb = 2,5·434,78/2,4867 = 437,1 mm >
    40φ = 400 → 43,7 cm, de 5 em 5 para cima: 45 cm (a norma governa)."""
    assert ar.traspasse_compressao_cm(25.0, 10.0) == 40
    assert ar.traspasse_compressao_cm(25.0, 12.5) == 50
    assert ar.traspasse_compressao_cm(25.0, 20.0) == 80
    assert ar.traspasse_compressao_cm(20.0, 10.0) == 45


def _lances():
    return [ar.LanceArmacao("TER", 0.00, 3.35, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]


def test_pilar_de_tres_lances_a_mao():
    """Pilar 30 × 14, c = 2,5 cm, 4 φ10 em todos os lances, estribo φ5 c/12, C25; lances de 335, 315 e 190 cm, com
    80 cm de prolongamento no último (o arranjo da prancha-modelo).
    Longitudinais: 335 + 40 = 375; 315 + 40 = 355; último 190 + 80 = 270 (sem traspasse).
    Estribos: medidas 30 − 5 = 25 e 14 − 5 = 9 cm; n = ⌈335/12⌉ = 28, ⌈315/12⌉ = 27, ⌈270/12⌉ = 23 → 78 da mesma
    posição. Comprimento do estribo pelo ferro inteligente (ganchos de 135°, 9.4.6.1), não conferido aqui (é o da
    Fase P, testado nos testes dela).
    Numeração: N1 estribos, N2 a N4 as longitudinais de baixo para cima."""
    arm = ar.armar_pilar(_lances(), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    est = arm.da_posicao(1)
    assert est.tipo == "estribo" and est.medidas_cm == (25.0, 9.0) and est.quantidade == 28 + 27 + 23
    assert est.espacamento_cm == 12.0 and est.lances == ["TER", "COB1", "COB2"]
    longs = [arm.da_posicao(n) for n in (2, 3, 4)]
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.lances) for p in longs] == [
        ("longitudinal", 375, 4, ["TER"]), ("longitudinal", 355, 4, ["COB1"]), ("longitudinal", 270, 4, ["COB2"])]
    assert arm.traspasses_cm == {10.0: 40}


def test_arranque_e_lances_iguais_somam():
    """Arranque com 60 cm de embutimento: C = 60 + 40 = 100, N1, 4 barras. Dois lances iguais de 300 cm com lance em
    cima: a mesma posição, 8 barras de 300 + 40 = 340."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L3", 6.0, 9.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, embutimento_arranque=0.60)
    assert (arm.da_posicao(1).tipo, arm.da_posicao(1).comprimento_cm, arm.da_posicao(1).quantidade) == ("arranque", 100, 4)
    longs = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert [(p.comprimento_cm, p.quantidade, p.lances) for p in longs] == [(340, 8, ["L1", "L2"]), (300, 4, ["L3"])]


def test_mudanca_de_secao_fica_para_o_proximo_sub_item():
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.20, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    with pytest.raises(ar.ArmacaoNaoCoberta):
        ar.armar_pilar(ls, fck=25.0, cobrimento=0.025)
