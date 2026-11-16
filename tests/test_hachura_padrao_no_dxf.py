"""16/11/2026: a hachura «Pontilhada» da seção do muro saía cheia no DXF e, no PDF, a seção ficava toda preta. Os
padrões da hachura vão como padrões ISO do DXF; «Sólida» continua cheia. Oráculo da escala: o DOTS do ezdxf tem os
pontos a 1,5875 mm na escala 1; no documento 1:25 gravado em mm, a escala do padrão é 25, e os pontos ficam a
1,5875 mm de papel."""
import ezdxf
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import dxf_documento as dxd
from estructo.modelo.elementos import DesenhoPlanta

QUADRADO = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def _hatch(padrao, tmp_path):
    doc = dd.DocumentoDesenho(escala=25, niveis=[dd.NivelDesenho(7, "Hachura")], objetos=[
        dd.ObjetoDesenho(nivel=7, anotacao=DesenhoPlanta(tipo="Hachura", pontos=QUADRADO, padrao_hachura=padrao))])
    caminho = tmp_path / "h.dxf"
    dxd.exportar(doc, caminho, unidade="mm")
    return next(iter(ezdxf.readfile(caminho).modelspace().query("HATCH")))


def test_pontilhada_vira_dots_na_escala_do_papel(tmp_path):
    h = _hatch("Pontilhada", tmp_path)
    assert h.dxf.solid_fill == 0 and h.dxf.pattern_name == "DOTS"
    assert h.dxf.pattern_scale == pytest.approx(25.0)


@pytest.mark.parametrize("padrao,nome", [("Diagonal", "ANSI31"), ("Cruzada", "NET"), ("Vertical", "LINE")])
def test_outros_padroes(tmp_path, padrao, nome):
    h = _hatch(padrao, tmp_path)
    assert h.dxf.solid_fill == 0 and h.dxf.pattern_name == nome


def test_solida_continua_cheia(tmp_path):
    assert _hatch("Sólida", tmp_path).dxf.solid_fill == 1
