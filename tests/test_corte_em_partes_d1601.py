"""D-1601 (Eng. Rodrigo, 10/12/2026: «Divida cortes grandes em mais folhas. Deixe os cortes com escala 1:50 ou 1:75 no
máximo»): o corte que não cabe em 1:75 sai em 1:75, em partes de altura.

Oráculo à mão: em 1:75 uma parte de 540 mm de papel (16 mm do título) tem (540 − 16) × 75 / 1000 = 39,3 m. Um pilar de
0 a 60 m com níveis a cada 3 m: 60 / 39,3 → 2 partes; a divisão em partes iguais é 30 m, e o nível + 0,5 m mais perto
dela é 30,5 m (27,5 fica a 2,5 m); as partes: 0 a 30,5 m e 30,5 a 60 m (29,5 m, cabem)."""
import pytest

from estructo.desenho import cortes_edificio as ce


def _g():
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p1", "Pilar", 0.0, 0.3, 0.0, 60.0, 0.0, tuple(3.0 * i for i in range(1, 21)))]
    g.niveis = [(3.0 * i, f"N{i}") for i in range(21)]
    return g


def test_partes_cortadas_acima_de_um_nivel():
    assert ce.partes_do_corte(_g(), 75) == [pytest.approx((0.0, 30.5)), pytest.approx((30.5, 60.0))]


def test_parte_recorta_as_caixas_e_os_niveis():
    h = ce.parte(_g(), 30.5, 60.0, 2, 2)
    assert [(r.z0, r.z1) for r in h.vistos] == [pytest.approx((30.5, 60.0))]
    assert [c for c, _n in h.niveis][0] == pytest.approx(33.0)
    assert h.cortes_z == (30.5,) and h.parte == (2, 2)


def test_dxf_da_parte_tem_titulo_e_linha_de_continuacao():
    from types import SimpleNamespace
    from estructo.modelo import Edificio
    h = ce.parte(_g(), 0.0, 30.5, 1, 2)
    dxf = ce.dxf_do_corte(Edificio(nome="t"), SimpleNamespace(titulo="A"), 75, h)
    msp = dxf.modelspace()
    assert "CORTE A-A (PARTE 1/2)" in [t.dxf.text for t in msp.query('TEXT[layer=="CORTE-TITULO"]')]
    assert {round(e.dxf.start.y) for e in msp.query('LINE[layer=="CORTE-CONTINUA"]')} == {30500}


def test_corte_baixo_fica_inteiro():
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p1", "Pilar", 0.0, 0.3, 0.0, 9.0)]
    assert len(ce.partes_do_corte(g, 75)) == 1
