"""TR.5d (D-1451 fechada): «Tolerância da LN» das treliçadas = 5 % da altura, como no TQS.

Oráculo (fonte externa, não o código): o leitor de critérios do próprio TQS V26 (NCRITEST.DLL,
TQS.Criterios.LAJES.CriteriosDeProjeto.Ler, propriedade LJT_PERCEMAXLNCIS) lido em 10/12/2026 sobre o padrão do TQS
(SUPORTE\\LAJES\\PRJ-0000.INL) e os PRJ-0001.INL de todas as obras do escritório: 5 em todos. Gravando 37,25 com o mesmo
leitor, o único campo que muda no .INL é o 1º da 2ª linha depois de «MASTRE3» (5.000 → 37.250); as obras com
treliçadas dos pacotes de emissão (9 .INL) têm 5.000 nesse campo."""
from estructo import criterios as cr
from estructo.lajes import trelicada as tl

TR = tl.trelica_do_nome("TR12645")
SEC = tl.SecaoVigota(bw=0.09, bw_inferior=0.09, h=0.16, hf=0.04, bf=0.49, intereixo=0.49, area_por_metro=0.0)
COB = 0.025


def test_padrao_do_criterio_e_o_do_tqs():
    assert cr.POR_CHAVE["lajes_trelicada_tolerancia_ln"].padrao == 5.0


def test_limite_de_5_por_cento_na_secao_de_16_cm():
    # eixo do banzo superior a 0,16 − (0,025 + 0,0025) − (0,12 − 0,0055) = 0,018 m do topo; 5 % de 16 cm = 0,008 m
    assert tl.trelica_colabora(SEC, TR, COB, 5.0, x_ln=0.010, tol_ln=0.05)        # 0,018 ≤ 0,010 + 0,008
    assert not tl.trelica_colabora(SEC, TR, COB, 5.0, x_ln=0.009, tol_ln=0.05)    # 0,018 > 0,009 + 0,008 = 0,017
    assert tl.trelica_colabora(SEC, TR, COB, 5.0, x_ln=0.009, tol_ln=0.10)        # com a hipótese antiga passava
