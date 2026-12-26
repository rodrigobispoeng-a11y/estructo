"""VI.10b9c (D-1282): |T| tomado pela média numa faixa de 2h antes da leitura do TSd em 13 pontos.

Origem: V902 da OBRA-3, vão 2 (30 × 30): o pórtico e a grelha do próprio TQS e os do Estructo têm a mesma torção, com
picos de poucos centímetros entre vigotas que chegam desencontradas dos dois lados da viga (par de momentos da
continuidade da laje = torção de compatibilidade num trecho curto, NBR 6118 17.5.1.2). Um dos 13 pontos caía num trecho
de 8 cm com 11,24 kN·m.

Oráculos à mão (vão com faces a = 0,20 e b = 5,20 m; 13 pontos a cada 5,00/12 m; o 7º em x = 2,70 m).
"""
import pytest

from estructo import criterios as cr
from estructo.vigas.dimensionamento import ParametrosViga, media_na_faixa, tsd_do_vao


def test_media_exata_com_salto():
    # 0 → 2 linear em [0, 1], salto para 4 em x = 1, constante até 2. Em [0,5; 1,5]:
    # ∫0,5..1 2x dx = 1 − 0,25 = 0,75; ∫1..1,5 4 dx = 2,00; média = 2,75 / 1,0 = 2,75
    assert media_na_faixa((0.0, 1.0, 1.0, 2.0), (0.0, 2.0, 4.0, 4.0), 0.5, 1.5) == pytest.approx(2.75)


def test_pico_curto_das_vigotas_desencontradas_vira_media():
    # |T| = 1 no vão, pico de 11,24 entre 2,66 e 2,74 (8 cm, como a V902) sobre o 7º ponto de leitura
    xs = (0.2, 2.66, 2.66, 2.74, 2.74, 5.2)
    ts = (1.0, 1.0, 11.24, 11.24, 1.0, 1.0)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13) == pytest.approx(11.24)          # D-1281 sem faixa: lê o pico
    # h = 0,30 → faixa 2h = 0,60 em [2,40; 3,00]: (1 × 0,52 + 11,24 × 0,08) / 0,60 = 1,41920 / 0,60 = 2,36533
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13, 0.60) == pytest.approx(1.4192 / 0.60)


def test_torcao_de_equilibrio_linear_quase_nao_muda():
    # |T| linear 0 → 12 de a a b (torção de equilíbrio acumulada): na face b a faixa vai de 4,90 a 5,20 (cortada),
    # média = T(5,05) = 12 × 4,85 / 5,00 = 11,64 (3 % abaixo do pico na face)
    assert tsd_do_vao((0.2, 5.2), (0.0, 12.0), 0.2, 5.2, 13, 0.60) == pytest.approx(11.64)


def test_sem_pontos_le_as_secoes_do_diagrama():
    xs = (0.2, 2.66, 2.66, 2.74, 2.74, 5.2)
    ts = (1.0, 1.0, 11.24, 11.24, 1.0, 1.0)
    # seção em x = 2,66: faixa [2,36; 2,96]: mesmo pico inteiro dentro → 2,36533
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 0, 0.60) == pytest.approx(1.4192 / 0.60)


def test_faixa_zero_e_a_leitura_da_d1281():
    xs = (0.0, 0.2, 2.75, 2.80, 2.85, 5.2, 5.4)
    ts = (5.0, 1.0, 1.0, 8.0, 1.0, 1.0, 5.0)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13, 0.0) == tsd_do_vao(xs, ts, 0.2, 5.2, 13)


def test_criterio_padrao_2h():
    assert ParametrosViga.__dataclass_fields__["torcao_faixa_media"].default == 2.0
    assert cr.POR_CHAVE["vigas_torcao_faixa_media"].padrao == 2.0
    assert cr.valor_efetivo("vigas_torcao_faixa_media", (), "NBR 6118:2023").valor == 2.0
