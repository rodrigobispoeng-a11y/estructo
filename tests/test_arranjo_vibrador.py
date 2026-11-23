"""D-522: abertura para a agulha do vibrador no arranjo da seção da viga (cálculo manual no próprio teste).

Dados comuns: c = 2,5 cm, estribo ø 5 mm, barras ø 12,5 mm, brita 19 mm.
ah,min = máx(2; 1,25; 1,2·1,9 = 2,28) = 2,28 cm (NBR 6118:2023, 18.3.2.2).
"""
import pytest

from estructo.vigas import detalhamento as dt

C, PHI_T, PHI, BRITA = 2.5, 5.0, 12.5, 19.0


def test_sem_vibrador_nada_muda():
    # bw = 30: livre = 30 − 2·(2,5 + 0,5) = 24; cabem = ⌊(24 + 2,28)/(1,25 + 2,28)⌋ = ⌊7,44⌋ = 7
    a = dt.arranjar(7, PHI, 30.0, C, PHI_T, BRITA)
    b = dt.arranjar(7, PHI, 30.0, C, PHI_T, BRITA, 0.0)
    assert a.por_camada == b.por_camada == [7]
    assert [x.x for x in a.barras] == [x.x for x in b.barras]


def test_abertura_no_meio_com_seis_barras():
    # vibrador 5 cm: k·1,25 + (k − 2)·2,28 + 5 ≤ 24 → 3,53·k + 0,44 ≤ 24 → k ≤ 6,67 → 6 por camada
    # espaçamento igual: (24 − 6·1,25)/5 = 3,3 < 5 → junta em 3 + 3; demais folgas (24 − 7,5 − 5)/4 = 2,875
    # x0 = 2,5 + 0,5 + 0,625 = 3,625; passo 1,25 + 2,875 = 4,125; abertura 1,25 + 5 = 6,25 entre eixos
    a = dt.arranjar(6, PHI, 30.0, C, PHI_T, BRITA, 5.0)
    assert a.por_camada == [6]
    xs = [b.x for b in a.barras]
    assert xs == pytest.approx([3.625, 7.75, 11.875, 18.125, 22.25, 26.375])
    assert a.ah == pytest.approx(2.875)


def test_sete_barras_passam_a_duas_camadas():
    # sem vibrador: 7 numa camada; com 5 cm cabem 6 → 6 + 1 não pode (camada de uma barra) → 5 + 2
    a = dt.arranjar(7, PHI, 30.0, C, PHI_T, BRITA, 5.0)
    assert a.por_camada == [5, 2]
    # 5 barras: igual daria (24 − 6,25)/4 = 4,4375 < 5 → 3 + 2, demais folgas (24 − 6,25 − 5)/3 = 4,25
    xs = [b.x for b in a.barras[:5]]
    assert xs == pytest.approx([3.625, 9.125, 14.625, 20.875, 26.375])


def test_espacamento_igual_que_ja_abre_o_vibrador_fica():
    # bw = 20: livre = 14; 3 barras: (14 − 3,75)/2 = 5,125 ≥ 5 → espaçamento igual, uma camada
    a = dt.arranjar(3, PHI, 20.0, C, PHI_T, BRITA, 5.0)
    assert a.por_camada == [3]
    assert a.ah == pytest.approx(5.125)
    # 4 barras: 4·1,25 + 2·2,28 + 5 = 14,56 > 14 → 3 por camada → 3 + 1 não pode → 2 + 2
    assert dt.arranjar(4, PHI, 20.0, C, PHI_T, BRITA, 5.0).por_camada == [2, 2]


def test_padrao_45_mm_so_na_face_de_cima():
    # decisão do Eng. Rodrigo (23/11/2026): agulha de 45 mm, abertura só na face de cima, configurável nos critérios
    from estructo import criterios as cr
    from estructo.vigas import armacao as am
    par = am.ParametrosArmacao()
    assert par.vibrador_na(am.SUPERIOR) == pytest.approx(4.5)
    assert par.vibrador_na(am.INFERIOR) == 0.0
    assert am.ParametrosArmacao(vibrador_todas_as_faces=True).vibrador_na(am.INFERIOR) == pytest.approx(4.5)
    assert cr.POR_CHAVE["vigas_diametro_vibrador"].padrao == 45.0
    assert cr.POR_CHAVE["vigas_vibrador_todas_as_faces"].padrao is False
