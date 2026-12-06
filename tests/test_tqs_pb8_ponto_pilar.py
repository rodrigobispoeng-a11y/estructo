"""PB.8 (rodada EST-PB8-OBRA-1 R7): a carga do pilar importada do LDF fica DENTRO da seção, mesmo num L côncavo.

Oráculo à mão: L de pernas 1,0 m e espessura 0,2 m com o canto em (0; 0). Média dos vértices = (0,4; 0,4) e centroide
de área = ((0,2·0,5 + 0,16·0,1)/0,36; (0,2·0,1 + 0,16·0,6)/0,36) = (0,322; 0,322): os dois caem no vazio do L.
"""
from estructo.geometria import poligonos as pg
from estructo.tqs.importar_ldf import _ponto_interno
from estructo.tqs.ldf import PilarLDF, PlantaLDF

L = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.2), (0.2, 0.2), (0.2, 1.0), (0.0, 1.0)]


def _pilar(no):
    return PilarLDF("P18", "P18", no, "CON", forma="G", poligono=L)


def test_l_concavo_usa_o_no_de_insercao_quando_esta_dentro():
    planta = PlantaLDF(nos={1: (0.1, 0.1)})
    assert _ponto_interno(planta, _pilar(1)) == (0.1, 0.1)


def test_l_concavo_sem_no_dentro_cai_na_malha_dentro_da_secao():
    planta = PlantaLDF(nos={1: (0.6, 0.6)})
    q = _ponto_interno(planta, _pilar(1))
    assert pg.ponto_no_poligono(q, L) == pg.DENTRO


def test_secao_retangular_continua_no_centro():
    p = PilarLDF("P1", "P1", 1, "CON", forma="R", b=0.2, h=0.5)
    planta = PlantaLDF(nos={1: (3.0, 4.0)})
    x, y = _ponto_interno(planta, p)
    assert (round(x, 9), round(y, 9)) == (3.1, 4.25)
