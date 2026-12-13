"""VI.10b4l (D-2024): o trecho da malha da maciça que chega à face de um pilar atrás do qual a mesma linha segue dentro
da laje e da faixa de uma viga paralela some no .GRE do TQS V26 quando, medindo a partir do contorno da laje (eixo da
viga de baixo), max(centro do pilar; face oposta − 0,15 m) < 1,00 m.

Oráculo: rodada EST-D2024-TOCO no TQS V26 (12/12/2026, 71 ilhas copiando o P109 da OBRA-3; tabela na pasta privada da
frente). Geometria de cada ilha: linha x = 2,10; laje com o contorno no eixo da viga de baixo VB (y = 0) e no eixo da
VA (x = 2,053); pilar de 14 cm em x (1,983 a 2,123) e hp ao longo da linha, com a face de baixo em y = f; VA de 14 cm
saindo do centro do pilar para cima (faixa x 1,9833 a 2,1233, que contém a linha). O trecho vai da face da VB até f.
Linhas da tabela usadas (eixo da VB → face do pilar, resultado do TQS):
- hp 0,30: 0,84 some (eixo → centro 0,99) e 0,85 fica (1,00); com VB de 30 cm, 0,84 some e 0,86 fica;
- hp 0,50: 0,63 some (eixo → face oposta − 0,15 = 0,98) e 0,65 fica (1,00).
À mão: sem viga atrás, viga atrás cruzando a linha, laje que acaba dentro do pilar ou linha que volta depois do pilar:
o trecho fica; limite 0 desliga.
"""
from types import SimpleNamespace

from estructo.analitico.grelha import _Gerador

LAJE = [(2.053, 0.0), (4.49, 0.0), (4.49, 5.0), (2.053, 5.0)]


def _pilar(f, hp):
    return [(1.983, f), (2.123, f), (2.123, f + hp), (1.983, f + hp)]


def _va(f, hp):
    return [(1.9833, f + hp / 2), (2.1233, f + hp / 2), (2.1233, 5.0), (1.9833, 5.0)]


def _filtra(f, hp, trechos=None, faixas=None, contorno=LAJE, lim=1.0, b_vb=0.14):
    ger = SimpleNamespace(
        p=lambda nome: {"grelha_toco_junto_ao_pilar": lim, "grelha_toco_folga_face_oposta": 0.15}[nome],
        faixas=[(None, None, None, [x]) for x in (faixas if faixas is not None else [_va(f, hp)])],
        pilares=[(None, _pilar(f, hp), (2.053, f + hp / 2))])
    trechos = trechos if trechos is not None else [(b_vb / 2, f)]
    return _Gerador.sem_toco_junto_ao_pilar(ger, "y", 2.10, trechos, contorno)


def test_pilar_de_30_vale_o_centro():
    assert _filtra(0.84, 0.30) == []
    assert _filtra(0.85, 0.30) == [(0.07, 0.85)]


def test_largura_da_viga_de_baixo_nao_muda_o_limite():
    assert _filtra(0.84, 0.30, b_vb=0.30) == []
    assert _filtra(0.86, 0.30, b_vb=0.30) == [(0.15, 0.86)]


def test_pilar_de_50_vale_a_face_oposta_menos_15():
    assert _filtra(0.63, 0.50) == []
    assert _filtra(0.65, 0.50) == [(0.07, 0.65)]


def test_ponta_de_cima_tambem_e_toco():
    """Espelho: contorno em y = 5 em cima, pilar de 4,16 a 4,46, VA saindo para baixo; o trecho vai de 4,46 a 4,93."""
    ger = SimpleNamespace(
        p=lambda nome: {"grelha_toco_junto_ao_pilar": 1.0, "grelha_toco_folga_face_oposta": 0.15}[nome],
        faixas=[(None, None, None, [[(1.9833, 0.0), (2.1233, 0.0), (2.1233, 4.31), (1.9833, 4.31)]])],
        pilares=[(None, _pilar(4.16, 0.30), (2.053, 4.31))])
    assert _Gerador.sem_toco_junto_ao_pilar(ger, "y", 2.10, [(4.46, 4.93)], LAJE) == []


def test_sem_viga_atras_ou_com_viga_que_cruza_fica():
    cruza = [(1.5, 1.15), (2.6, 1.15), (2.6, 1.29), (1.5, 1.29)]
    assert _filtra(0.84, 0.30, faixas=[]) == [(0.07, 0.84)]
    assert _filtra(0.84, 0.30, faixas=[cruza]) == [(0.07, 0.84)]


def test_laje_que_acaba_no_pilar_fica():
    curta = [(2.053, 0.0), (4.49, 0.0), (4.49, 1.0), (2.053, 1.0)]
    assert _filtra(0.84, 0.30, contorno=curta) == [(0.07, 0.84)]


def test_linha_que_continua_depois_do_pilar_fica():
    trechos = [(0.07, 0.84), (1.14, 3.0)]
    assert _filtra(0.84, 0.30, trechos=trechos) == trechos


def test_limite_zero_desliga():
    assert _filtra(0.84, 0.30, lim=0.0) == [(0.07, 0.84)]
