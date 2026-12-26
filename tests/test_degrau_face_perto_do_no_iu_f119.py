"""IU.F119 (15/12/2026): a linha do degrau de altura no meio da viga vai para a face da viga que atravessa o nó, lida só
na parte dela dentro da faixa da viga e perto do nó. Antes, o contorno inteiro da outra: a que faz curva ou segue fora
de esquadro levava a linha para longe do nó (OBRA-7 LAZER, V805 × V802 curva: 2 m adiante, no meio do vão), e a planta
refeita por partes saía diferente da conta inteira.

Oráculos: casos à mão (geometria de reta), como o T.10f de `test_planta_encontro_t_como_tqs.py`."""
from __future__ import annotations

from estructo import planta
from test_planta_encontro_t_como_tqs import _retangulo


def test_alcance_na_faixa_recorta_pela_faixa_e_perto_do_no():
    # nó (0; 0), eixo em x, faixa de y = −0,1 a 0,1 (com a folga de 1 cm, −0,11 a 0,11), até 1 m de cada lado
    transversal = [(0.0, -0.1), (0.0, 0.1)]
    # quadrado de x = 0,5 a 3, y = −1 a 1: dentro da faixa e a até 1 m, x de 0,5 a 1
    ts = planta._alcance_na_faixa([[(0.5, -1.0), (3.0, -1.0), (3.0, 1.0), (0.5, 1.0)]], (0.0, 0.0), (1.0, 0.0),
                                  transversal, -1.0, 1.0)
    assert round(min(ts), 9) == 0.5 and round(max(ts), 9) == 1.0
    # o que só encosta na face (y de 0,1 a 1): entra pela folga
    ts = planta._alcance_na_faixa([[(-0.07, 0.1), (0.07, 0.1), (0.07, 1.0), (-0.07, 1.0)]], (0.0, 0.0), (1.0, 0.0),
                                  transversal, -1.0, 1.0)
    assert round(min(ts), 9) == -0.07 and round(max(ts), 9) == 0.07
    # longe da faixa: nada
    assert planta._alcance_na_faixa([[(0.0, 0.5), (1.0, 0.5), (1.0, 1.0), (0.0, 1.0)]], (0.0, 0.0), (1.0, 0.0),
                                    transversal, -1.0, 1.0) == []


def test_degrau_na_face_da_que_atravessa_mesmo_com_a_outra_virando_longe():
    # o caso T.10f (VA 19 cm, trechos 0 → 2 com h 0,50 e 2 → 3 com h 0,98; VB 14 cm atravessando o nó x = 2 com o fundo
    # do trecho fundo; linha esperada em x = 1,93), agora com a VB virando: sobe até y = 0,4 e segue em x até 6 (a
    # parte de cima, a 0,4 m do eixo da VA, fica fora da faixa dela). Com o raso antes do nó vale a menor abscissa da
    # VB: a mesma de antes, x = 1,93
    trechos = [((0.0, 0.0), (2.0, 0.0), 0.19, 0.0, "Eixo"), ((2.0, 0.0), (3.0, 0.0), 0.19, 0.0, "Eixo")]
    alturas = {"VA": ((-0.50, 0.0), (-0.98, 0.0)), "VB": (-0.98, 0.0)}
    fundos = {"VA": planta._fundo_no_ponto(alturas["VA"], trechos), "VB": -0.98}
    vb_l = [((1.93, -0.3), (2.07, -0.3), (2.07, 0.33), (6.0, 0.33), (6.0, 0.47), (1.93, 0.47))]
    contornos = {"VA": [_retangulo((0.0, 0.0), (3.0, 0.0), 0.19)], "VB": vb_l}
    (linha,) = planta._degraus_internos({"VA": trechos}, alturas, contornos, fundos)["VA"]
    assert sorted((round(x, 6), round(y, 6)) for x, y in linha) == [(1.93, -0.095), (1.93, 0.095)]
    # o trecho raso depois do nó (h 0,98 → 0,50): a linha vai para a face do lado raso, x = 2,07 (antes: x = 6, o
    # canto da VB virada, fora da VA)
    alturas2 = {"VA": ((-0.98, 0.0), (-0.50, 0.0)), "VB": (-0.98, 0.0)}
    fundos2 = {"VA": planta._fundo_no_ponto(alturas2["VA"], trechos), "VB": -0.98}
    (linha,) = planta._degraus_internos({"VA": trechos}, alturas2, contornos, fundos2)["VA"]
    assert sorted((round(x, 6), round(y, 6)) for x, y in linha) == [(2.07, -0.095), (2.07, 0.095)]
