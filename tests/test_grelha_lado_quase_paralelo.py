"""T.1b3 (D-796; térreo do Guilherme-Anna): a distância mínima ao contorno (K.3d6b, CRITGRE 5 cm, D-97, D-192) só
valia para lados paralelos à linha da malha (|sen·cos| ≤ 1e-4). A V213 do térreo é 0,23° fora do eixo; a linha x = 0
corria a 2 mm da face dela e criava barras de laje de 2 mm, e o resíduo numérico desses nós travava a transferência ao
pórtico (S3-RESIDUO). Hipótese: o lado até 1° da linha conta como paralelo, e sai o trecho da linha onde a distância à
reta do lado fica entre zero (exclusive) e a mínima.

Caso: o da grelha do pavimento (laje 4,00 × 2,50 nos eixos das vigas 20 × 50, malha de 1 m, sem o G12), origem da
malha em x = 0,13, com a V3 inclinada: de (0; 0) a (0,01; 2,50), 0,23°. A face da V3 vai de x = 0,10 a 0,11 (mais
0,004·y): a linha x = 0,13 fica a 2 a 3 cm dela em todo o vão, abaixo dos 5 cm, e sai; as outras ficam.
"""
from tests.test_grelha_discretizacao_k3d6b import _com, _linhas
from tests.test_grelha_pavimento import _gerar


def test_linha_perto_de_lado_quase_paralelo_sai():
    proj, ed, cob = _com(grelha_origem_x=0.13)
    for v in cob.vigas:
        v.pontos = [(0.01, 2.5) if p == (0.0, 2.5) else p for p in v.pontos]
    cob.lajes[0].contorno = [(0.01, 2.5) if p == (0.0, 2.5) else p for p in cob.lajes[0].contorno]
    xs, _ys = _linhas(_gerar(proj, ed, cob))
    assert xs == [1.13, 2.13, 3.13]


def test_linha_que_cruza_a_face_quase_paralela_perde_o_trecho_perto_dela():
    """Como no térreo do Guilherme-Anna: a V3 de (−0,02; 0) a (0,02; 2,50) (0,92°); a face dela vai de x = 0,08 a
    0,12 e cruza a linha x = 0,10 em y = 1,25. A distância da linha à face, |0,02 − 0,016·y|, fica abaixo de 5 cm em
    todo o vão: a linha x = 0,10 sai inteira (com a origem da malha em 0,10); as outras ficam."""
    proj, ed, cob = _com(grelha_origem_x=0.10)
    troca = {(0.0, 0.0): (-0.02, 0.0), (0.0, 2.5): (0.02, 2.5)}
    for v in cob.vigas:
        v.pontos = [troca.get(p, p) for p in v.pontos]
    cob.lajes[0].contorno = [troca.get(p, p) for p in cob.lajes[0].contorno]
    xs, _ys = _linhas(_gerar(proj, ed, cob))
    assert xs == [1.1, 2.1, 3.1]
