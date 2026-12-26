"""S.5d2 (D-192, 30/11/2026): a distância mínima da barra de laje ao contorno (CRITGRE 5 cm) não vale na face paralela
de viga, como no TQS V26: no Piso 3 do edifício de teste do CT-D4 (maciça, malha de 35 cm a partir da origem) o .GRE tem
a linha y = 4,90, a 2,5 cm da face da viga de 15 cm no eixo y = 5,00, e ela chega ao pilar com apoio próprio (o TQS leva
por ela carga da laje direto ao pilar; os números ficam na pasta privada).

Caso: o da grelha do pavimento (laje 4,00 × 2,50 nos eixos das vigas 20 × 50, faces em x = 0,10 e 3,90), malha de 1 m,
origem x = 0,13. Oráculo à mão:
- a linha x = 0,13 fica a 3 cm da face da V3 (x = 0,10) e a 13 cm do contorno (eixo x = 0): com o padrão, FICA;
- com `grelha_distancia_face_viga` = 1 (hipótese antiga da D-192), sai;
- a face só quase paralela continua contando (T.1b3, `test_grelha_lado_quase_paralelo`).
"""
from test_grelha_discretizacao_k3d6b import _com, _linhas
from test_grelha_pavimento import _gerar


def test_linha_a_3_cm_da_face_da_viga_fica_como_no_tqs():
    xs, _ys = _linhas(_gerar(*_com(grelha_origem_x=0.13)))
    assert xs == [0.13, 1.13, 2.13, 3.13]


def test_criterio_ligado_volta_a_regra_da_face():
    xs, _ys = _linhas(_gerar(*_com(grelha_origem_x=0.13, grelha_distancia_face_viga=1.0)))
    assert xs == [1.13, 2.13, 3.13]


def test_linha_a_3_cm_do_contorno_continua_saindo():
    """Com origem x = 0,03 a linha x = 0,03 fica a 3 cm do contorno (eixo da V3, x = 0): sai pela regra do contorno, que
    não muda; ela estaria dentro da faixa da viga de qualquer jeito."""
    xs, _ys = _linhas(_gerar(*_com(grelha_origem_x=0.03)))
    assert 0.03 not in xs and xs[0] == 1.03
