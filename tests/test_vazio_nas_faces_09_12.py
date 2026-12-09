"""O X da abertura parte dos cantos do vão livre e nunca entra nas vigas, lajes ou pilares (pedido do Eng. Rodrigo,
09/12/2026, folha 010 da OBRA-3 R02: o X do vazio entre a V2 e a V3 ia até o eixo das vigas e passava sobre o P2).

Oráculo à mão: painel pelos eixos de (0; 0) a (4; 3); vigas de 14 cm centradas nos eixos dos quatro lados (as
horizontais de ponta a ponta, as verticais entre elas) e um pilar 20 × 30 no canto (4; 3), de (3,80; 2,70) a (4,00;
3,00). O vão livre vai de 0,07 a 3,93 em x e de 0,07 a 2,93 em y, menos o canto do pilar (3,80 a 3,93; 2,70 a 2,93):
um L de 6 vértices, e nenhuma diagonal passa sobre o pilar."""
import pytest

from estructo import planta as pl


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _viga(nome, *ret):
    return pl.Figura(nome, "Viga", nome, (_ret(*ret),))


def _figuras(com_pilar: bool):
    f = [_viga("V1", -0.07, -0.07, 4.07, 0.07), _viga("V2", -0.07, 2.93, 4.07, 3.07),
         _viga("V3", -0.07, 0.07, 0.07, 2.93), _viga("V4", 3.93, 0.07, 4.07, 2.93)]
    if com_pilar:
        f.append(pl.Figura("P1", "Pilar", "P1", (_ret(3.80, 2.70, 4.00, 3.00),)))
    return f


def test_vazio_recortado_nas_faces_das_vigas():
    livre = pl.vazio_nas_faces(_ret(0.0, 0.0, 4.0, 3.0), _figuras(False))
    assert len(livre) == 4
    xs, ys = sorted({round(p[0], 6) for p in livre}), sorted({round(p[1], 6) for p in livre})
    assert xs == pytest.approx([0.07, 3.93]) and ys == pytest.approx([0.07, 2.93])
    diagonais = pl.diagonais_do_vazio(livre)
    assert {tuple(sorted((a, b))) for a, b in diagonais} == {((0.07, 0.07), (3.93, 2.93)), ((0.07, 2.93), (3.93, 0.07))}


def test_vazio_com_pilar_no_canto_nao_passa_sobre_o_pilar():
    livre = pl.vazio_nas_faces(_ret(0.0, 0.0, 4.0, 3.0), _figuras(True))
    assert len(livre) == 6
    from shapely.geometry import LineString, Polygon
    pilar = Polygon(_ret(3.80, 2.70, 4.00, 3.00))
    for a, b in pl.diagonais_do_vazio(livre):
        assert LineString([a, b]).intersection(pilar).length < 1e-9


def test_sem_sobra_fica_o_painel():
    painel = _ret(0.0, 0.0, 0.1, 0.1)
    assert pl.vazio_nas_faces(painel, [_viga("V", -1, -1, 1, 1)]) == painel
