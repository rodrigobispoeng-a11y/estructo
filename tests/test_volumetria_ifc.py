"""N.6: volumetria no IFC4. Oráculos à mão, lidos de volta pelo IfcOpenShell (geometria em coordenadas de mundo).

Planta na cota 3,0 m; todo sólido com a base 0,5 m acima do piso (z de 3,5 em diante).
- Caixa 2 × 1 × 3 m girada 90° em (10, 20): x de 9,5 a 10,5; y de 19 a 21; V = 6 m³.
- Extrusão do triângulo (0,0) (3,0) (0,4), h = 2: V = 3·4/2·2 = 12 m³.
- Varredura em L: caminho (0,0) (4,0) (4,3), seção 0,2 × 0,2 centrada: V = 0,04 · (4 + 3) = 0,28 m³ (ū = 0).
- Cilindro r = 1, h = 2: 2π. Tronco R = 2, r = 1, h = 3: π·3/3·(4 + 2 + 1) = 7π. Cone R = 1, h = 3: π.
- Revolução de 90° do retângulo r de 1 a 2, z de 0 a 1, em (0, 0): (π/2)·1·1,5 = 0,75π; fica no 1º quadrante.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

from estructo.bim.exportar_ifc import exportar_edificio  # noqa: E402
from estructo.bim.leitura_ifc import ler_ifc  # noqa: E402
from estructo.modelo import Edificio, Pavimento  # noqa: E402
from estructo.modelo.volumetria import CLASSES_IFC_VOLUMETRIA, ObjetoVolumetria  # noqa: E402

QUADRADO = [(-0.1, 0.0), (0.1, 0.0), (0.1, 0.2), (-0.1, 0.2)]
CASOS = {
    "caixa": (dict(tipo="Caixa", origem=(10.0, 20.0), angulo=math.pi / 2, largura=2.0, profundidade=1.0, altura=3.0),
              6.0, (9.5, 19, 3.5), (10.5, 21, 6.5), "IfcExtrudedAreaSolid"),
    "extrusao": (dict(tipo="Extrusão", contorno=[(0.0, 0.0), (0.0, 4.0), (3.0, 0.0)], altura=2.0),
                 12.0, (0, 0, 3.5), (3, 4, 5.5), "IfcExtrudedAreaSolid"),
    "varredura": (dict(tipo="Varredura", caminho=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], secao=QUADRADO),
                  0.28, (0, -0.1, 3.5), (4.1, 3, 3.7), "IfcTriangulatedFaceSet"),
    "cilindro": (dict(tipo="Cilindro", raio=1.0, altura=2.0),
                 2 * math.pi, (-1, -1, 3.5), (1, 1, 5.5), "IfcExtrudedAreaSolid"),
    "tronco": (dict(tipo="Cone", raio=2.0, raio_topo=1.0, altura=3.0),
               7 * math.pi, (-2, -2, 3.5), (2, 2, 6.5), "IfcRevolvedAreaSolid"),
    "cone": (dict(tipo="Cone", raio=1.0, altura=3.0),
             math.pi, (-1, -1, 3.5), (1, 1, 6.5), "IfcRevolvedAreaSolid"),
    # perfil a partir de z = −0,2 (o fundo desce para 3,3), girada 90° em (5, 5): 2º quadrante da origem dela
    "revolucao_girada": (dict(tipo="Revolução", origem=(5.0, 5.0), angulo=math.pi / 2, angulo_revolucao=math.pi / 2,
                              perfil=[(1.0, -0.2), (2.0, -0.2), (2.0, 0.8), (1.0, 0.8)]),
                         0.75 * math.pi, (3, 5, 3.3), (5, 7, 4.3), "IfcRevolvedAreaSolid"),
    # seção de v = 0,3 a 0,5: o fundo sobe para 3,8
    "varredura_alta": (dict(tipo="Varredura", caminho=[(0.0, 0.0), (4.0, 0.0)],
                            secao=[(-0.1, 0.3), (0.1, 0.3), (0.1, 0.5), (-0.1, 0.5)]),
                       0.16, (0, -0.1, 3.8), (4, 0.1, 4.0), "IfcTriangulatedFaceSet"),
    "revolucao": (dict(tipo="Revolução", perfil=[(1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)],
                       angulo_revolucao=math.pi / 2), 0.75 * math.pi, (0, 0, 3.5), (2, 2, 4.5), "IfcRevolvedAreaSolid"),
}
EXATOS = ("caixa", "extrusao", "varredura", "varredura_alta")        # faces planas: a malha lida é exata


def _exportar(tmp_path, *objetos):
    pav = Pavimento(nome="Tipo", cota=3.0)
    pav.volumetria.extend(objetos)
    caminho = tmp_path / "v.ifc"
    assert exportar_edificio(Edificio(pavimentos=[pav]), caminho) == len(objetos)
    return caminho, ifcopenshell.open(str(caminho))


def _psets(el) -> dict:
    return {r.RelatingPropertyDefinition.Name: {p.Name: p.NominalValue.wrappedValue
                                                for p in r.RelatingPropertyDefinition.HasProperties}
            for r in el.IsDefinedBy}


@pytest.mark.parametrize("caso", CASOS)
def test_geometria_exata_no_lugar(tmp_path, caso):
    campos, volume, minimo, maximo, entidade = CASOS[caso]
    caminho, f = _exportar(tmp_path, ObjetoVolumetria(nome=caso, cota_base=0.5, **campos))
    assert len(f.by_type(entidade)) == 1
    m, = ler_ifc(str(caminho))
    v = np.asarray(m.vertices)
    lido = sum(np.dot(v[a], np.cross(v[b], v[c])) for a, b, c in m.triangulos) / 6.0
    # curvas: a malha do leitor é inscrita no círculo; só o arquivo é exato
    folga = 1e-6 if caso in EXATOS else 0.02
    assert abs(lido) == pytest.approx(volume, rel=folga)
    assert v.min(axis=0) == pytest.approx(minimo, abs=folga * 2)
    assert v.max(axis=0) == pytest.approx(maximo, abs=folga * 2)
    el, = f.by_type("IfcBuildingElementProxy")
    assert _psets(el)["Estructo"]["Volume"] == pytest.approx(volume, rel=1e-9)


@pytest.mark.parametrize("classe", CLASSES_IFC_VOLUMETRIA)
def test_classe_andar_atributos_e_aparencia(tmp_path, classe):
    _c, f = _exportar(tmp_path, ObjetoVolumetria(nome="Banco", classe_ifc=classe, material="Vidro", opacidade=0.4,
                                                 atributos={"Fabricante": "Fulano", "Código": "B-01"}))
    el, = f.by_type("IfcElement")
    assert (el.is_a(), el.Name, el.ObjectType) == (classe, "Banco", "Caixa")
    assert el.ContainedInStructure[0].RelatingStructure.Name == "Tipo"
    ps = _psets(el)
    assert ps["Estructo_Atributos"] == {"Fabricante": "Fulano", "Código": "B-01"}
    assert set(ps) == {"Estructo", "Estructo_Atributos"}        # sem Pset estrutural e sem Qto de concreto
    assert "fck (MPa)" not in ps["Estructo"]
    material, = f.by_type("IfcMaterial")
    assert material.Name == "Vidro (volumetria)"
    sombra = f.by_type("IfcStyledItem")[0].Styles[0].Styles[0]
    assert sombra.Transparency == pytest.approx(0.6)
    assert sombra.SurfaceColour.Red == pytest.approx(0x9F / 255, abs=1e-4)


def test_arquivo_valido_no_esquema_ifc4(tmp_path):
    import ifcopenshell.validate
    objetos = [ObjetoVolumetria(nome=n, cota_base=0.5, classe_ifc=k, atributos={"a": "b"}, **c[0])
               for (n, c), k in zip(CASOS.items(), itertools.cycle(CLASSES_IFC_VOLUMETRIA))]
    _c, f = _exportar(tmp_path, *objetos)
    registro = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, registro, express_rules=True)
    erros = [s.get("message") for s in registro.statements]
    assert not erros, erros[:3]


def test_pavimento_tipo_repete_o_solido(tmp_path):
    pav = Pavimento(nome="Tipo", cota=3.0, repeticoes=3, pe_direito=2.8)
    pav.volumetria.append(ObjetoVolumetria(nome="V", altura=1.0))
    caminho = tmp_path / "t.ifc"
    exportar_edificio(Edificio(pavimentos=[pav]), caminho)
    f = ifcopenshell.open(str(caminho))
    assert len({e.GlobalId for e in f.by_type("IfcBuildingElementProxy")}) == 3
    bases = sorted(float(np.asarray(m.vertices)[:, 2].min()) for m in ler_ifc(str(caminho)))
    assert np.diff(bases) == pytest.approx([2.8, 2.8])
