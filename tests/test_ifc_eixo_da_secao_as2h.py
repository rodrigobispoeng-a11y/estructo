"""AS.2h: o eixo x do `IfcAxis2Placement3D` é a projeção do `RefDirection` na perpendicular ao `Axis` (IFC4, 8.9.3.4). Oráculo: a conta à mão do
primeiro teste e, nos outros, os vértices que o IfcOpenShell dá em coordenadas do arquivo."""
from __future__ import annotations

import ifcopenshell
import ifcopenshell.geom
import numpy as np
import pytest
from test_ifc_advance_as2e import _Advance, _gravar

from estructo.bim import leitura_aco_ifc as la
from estructo.bim.solidos_ifc import lugar_no_arquivo

L = [(0, 0), (50, 0), (50, 3), (3, 3), (3, 50), (0, 50)]


def test_a_projecao_a_mao():
    """Axis (3, 0, 4)/5 e RefDirection (1, 1, 0): x = (1, 1, 0) − 0,6 (0,6; 0; 0,8) = (0,64; 1; −0,48), de norma √1,64."""
    a = _Advance()
    m = lugar_no_arquivo(a.f.createIfcLocalPlacement(None, a.eixos((10, 20, 30), (3, 0, 4), (1, 1, 0))))
    x = np.array([0.64, 1.0, -0.48]) / np.sqrt(1.64)
    assert m[:3, 0] == pytest.approx(x) and m[:3, 2] == pytest.approx([0.6, 0.0, 0.8]) and m[:3, 3] == pytest.approx([10, 20, 30])
    assert m[:3, :3].T @ m[:3, :3] == pytest.approx(np.eye(3)) and np.linalg.det(m[:3, :3]) == pytest.approx(1.0)


def test_paralelos_nao_derrubam_a_leitura():
    a = _Advance()
    for z in ((0, 0, 1), (1, 0, 0), (0, -1, 0)):
        m = lugar_no_arquivo(a.f.createIfcLocalPlacement(None, a.eixos((0, 0, 0), z, z)))
        assert m[:3, :3].T @ m[:3, :3] == pytest.approx(np.eye(3)) and m[:3, 2] == pytest.approx(z)


@pytest.mark.parametrize("dentro", [False, True])
@pytest.mark.parametrize("furo", [False, True])
def test_a_peca_fica_onde_o_arquivo_manda(tmp_path, dentro, furo):
    """Cantoneira inclinada nos três eixos, com o `RefDirection` a menos de 45° do eixo dela; também com o lugar dado por outro lugar torto e com furo."""
    a = _Advance()
    z, x = (2.0, 1.0, 2.0), (1.0, 0.0, 0.3)
    e = a.produto("IfcMember", "Truss_Element", [a.extrudar(a.secao("L 50x50x3,00mm", L), 1500.0)], (1000.0, 2000.0, 3000.0), z, x, "L 50x50x3,00mm")
    if dentro:
        e.ObjectPlacement.PlacementRelTo = a.f.createIfcLocalPlacement(None, a.eixos((500.0, 0.0, 0.0), (0.0, 1.0, 1.0), (1.0, 0.5, 0.2)))
    if furo:
        a.abrir(e, a.extrudar(a.secao(None, [(10, -5), (30, -5), (30, 10), (10, 10)]), 100.0), (0, 0, 300.0), (0, 0, 1), (1, 0, 0))
    a.produto("IfcColumn", "Column", [a.extrudar(a.secao_i("W200X71", 216.0, 206.0, 10.2, 17.4), 3000.0)], perfil="W200X71")
    arquivo = _gravar(a, tmp_path)
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    s.set("convert-back-units", True)
    lido = ifcopenshell.open(arquivo)                       # guardado: a peça não sobrevive ao arquivo
    forma = ifcopenshell.geom.create_shape(s, lido.by_type("IfcMember")[0])
    certo = np.unique(np.round(np.reshape(forma.geometry.verts, (-1, 3)), 1), axis=0)
    c, = [c for c in la._corpos(arquivo) if c.classe == "IfcMember"]  # noqa: SLF001
    no_arquivo = c.pontos
    assert np.linalg.norm(certo[:, None] - no_arquivo[None], axis=2).min(1).max() < 0.2
    assert np.linalg.norm(no_arquivo[:, None] - certo[None], axis=2).min(1).max() < 0.2
