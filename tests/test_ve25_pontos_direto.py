"""VE.25 (22/12/2026): os pontos dos diagramas vão à placa como estão (sem o deslocamento/escala automático do VTK) só
quando as coordenadas são pequenas perante o desenho; longe da origem o VTK continua a deslocá-los, porque a conta em
float32 da placa perderia casas."""
import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve18_troca_combinacao import grelha  # noqa: F401  (fixture)


def test_perto_da_origem():
    p = np.array([[0.0, 0.0, 0.0], [20.0, 10.0, 3.0]])
    assert vz._perto_da_origem(p)
    assert vz._perto_da_origem(p + [1900.0, 0.0, 0.0])
    assert not vz._perto_da_origem(p + [2100.0, 0.0, 0.0])
    assert not vz._perto_da_origem(p + [600_000.0, 8_000_000.0, 0.0])          # UTM
    assert not vz._perto_da_origem(p[:0])
    assert not vz._perto_da_origem(np.array([[np.nan, 0.0, 0.0], [1.0, 1.0, 1.0]]))


@pytest.mark.parametrize("grandeza", ["My", "D"])
@pytest.mark.parametrize("perto", [True, False])
def test_metodo_dos_mapeadores(grelha, monkeypatch, grandeza, perto):  # noqa: F811
    snap, res, combs, _av = grelha
    monkeypatch.setattr(vz, "_perto_da_origem", lambda _p: perto)
    vz._ESTRUTURAS_DIAGRAMAS.clear()
    atores = vz.atores_diagramas(ve.cena(snap, res, combs[0], grandeza, divisoes=5), 0.7)
    metodos = {a.GetMapper().GetVBOShiftScaleMethod() for c in ("cheio", "linha", "eixo", "eixo_laje", "hachura")
               for a in atores.get(c, ())}
    m = atores["linha"][0].GetMapper()
    assert metodos == {m.DISABLE_SHIFT_SCALE if perto else m.AUTO_SHIFT_SCALE}
    vz._ESTRUTURAS_DIAGRAMAS.clear()


def test_cena_real_perto_e_longe_da_origem(grelha):  # noqa: F811
    """A decisão sai das bases da própria cena: a mesma grelha levada a coordenadas UTM volta ao VTK."""
    snap, res, combs, _av = grelha
    cena = ve.cena(snap, res, combs[0], "My", divisoes=5)
    m = vz.atores_diagramas(cena, 0.7)["linha"][0].GetMapper()
    assert m.GetVBOShiftScaleMethod() == m.DISABLE_SHIFT_SCALE
    vz._ESTRUTURAS_DIAGRAMAS.clear()
    cena.vetores["base"] = cena.vetores["base"] + np.array([600_000.0, 8_000_000.0, 0.0])
    m = vz.atores_diagramas(cena, 0.7)["linha"][0].GetMapper()
    assert m.GetVBOShiftScaleMethod() == m.AUTO_SHIFT_SCALE
    vz._ESTRUTURAS_DIAGRAMAS.clear()
