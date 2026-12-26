"""VI.10b9b (D-1281): TSd do vão lido em 13 pontos entre as faces, como o CAD/Vigas do TQS.

Oráculo à mão: vão com faces em a = 0,20 m e b = 5,20 m (ℓ0 = 5,00 m); 13 pontos a cada 5,00/12 = 0,41667 m:
0,2000; 0,6167; 1,0333; ...; 5,2000.
"""
import pytest

from estructo import criterios as cr
from estructo.vigas.dimensionamento import ParametrosViga, tsd_do_vao


def test_pico_estreito_entre_pontos_de_leitura_fica_de_fora():
    # |T| = 1 kN·m no vão todo, com um pico de 8 kN·m em x = 2,80 (entre 2,7000 e 3,1167), largura ±0,05 m
    xs = (0.0, 0.2, 2.75, 2.80, 2.85, 5.2, 5.4)
    ts = (5.0, 1.0, 1.0, 8.0, 1.0, 1.0, 5.0)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 0) == pytest.approx(8.0)      # pico (leitura antiga)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13) == pytest.approx(1.0)     # nenhum dos 13 pontos cai no pico


def test_face_vale_o_lado_de_dentro_do_vao():
    # salto na face esquerda: 6 dentro do apoio, 2 dentro do vão; decresce linearmente até 0 na face direita
    xs = (0.0, 0.2, 0.2, 5.2)
    ts = (6.0, 6.0, 2.0, 0.0)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13) == pytest.approx(2.0)


def test_ponto_de_leitura_sobre_um_salto_interno_pega_o_maior_lado():
    # salto 1 → 3 exatamente no 7º ponto (x = 0,2 + 6·5/12 = 2,70)
    xs = (0.2, 2.7, 2.7, 5.2)
    ts = (1.0, 1.0, 3.0, 3.0)
    assert tsd_do_vao(xs, ts, 0.2, 5.2, 13) == pytest.approx(3.0)


def test_leitura_linear_interpola():
    # |T| linear de 0 (x = 0,2) a 12 (x = 5,2): o maior ponto é a face direita, 12
    assert tsd_do_vao((0.2, 5.2), (0.0, 12.0), 0.2, 5.2, 13) == pytest.approx(12.0)
    # e o pico triangular de 10 no meio do vão (x = 2,7 = 7º ponto) é lido inteiro
    assert tsd_do_vao((0.2, 2.7, 5.2), (0.0, 10.0, 0.0), 0.2, 5.2, 13) == pytest.approx(10.0)


def test_criterio_padrao_13():
    assert ParametrosViga.__dataclass_fields__["torcao_pontos_leitura"].default == 13
    assert cr.POR_CHAVE["vigas_torcao_pontos_leitura"].padrao == 13
    assert cr.valor_efetivo("vigas_torcao_pontos_leitura", (), "NBR 6118:2023").valor == 13
