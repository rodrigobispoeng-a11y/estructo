"""Exportação IFC4 da estrutura (PLANEJAMENTO 15, 28/11/2026).

Oráculos à mão. Pilar 1 × 2 m (x de 4 a 5, y de 0 a 2) de z = 1 a 4: volume 1 · 2 · 3 = 6 m³. Laje 4 × 4 m com furo
1 × 1 m, 0,10 m de espessura: (16 − 1) · 0,10 = 1,5 m³. A geometria lida de volta pelo IfcOpenShell (malha em coordenadas
de mundo) tem de cobrir as mesmas caixas: o pilar vai de (4, 0, 1) a (5, 2, 4) com a cota do andar (3,0 m) somada.
Origem compartilhada (J.19c): E = 1000, N = 2000, rotação 30° → XAxisAbscissa = cos 30° = 0,866025, Ordinate = 0,5.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

from estructo.bim.exportar_ifc import Georreferencia, exportar_ifc, guid  # noqa: E402
from estructo.bim.leitura_ifc import ler_ifc  # noqa: E402
from estructo.geometria.solidos import Prisma  # noqa: E402

PAV = [SimpleNamespace(id="t", nome="Tipo 1", cota=3.0), SimpleNamespace(id="f", nome="Fundação", cota=0.0)]


def _modelo():
    pilar = Prisma("P1:t:1", "P1", "Pilar", "t", 1, ((4, 0), (5, 0), (5, 2), (4, 2)), z0=1.0, z1=4.0)
    laje = Prisma("L1:t:1", "L1", "Laje", "t", 1, ((0, 0), (4, 0), (4, 4), (0, 4)),
                  furos=(((1, 1), (1, 2), (2, 2), (2, 1)),), z0=3.9, z1=4.0)
    estaca = Prisma("E1:f:1", "E1", "Estaca", "f", 1, ((0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)), z0=-8.0, z1=-1.0)
    return [pilar, laje, estaca]


def _volume(m) -> float:
    v, t = m.vertices, m.triangulos
    return abs(sum(np.dot(v[a], np.cross(v[b], v[c])) for a, b, c in t) / 6.0)


def test_classes_andares_e_volumes(tmp_path):
    caminho = tmp_path / "estrutura.ifc"
    n = exportar_ifc(_modelo(), caminho, pavimentos=PAV, nomes={"P1": "P1", "L1": "L1", "E1": "E1"})
    assert n == 3
    f = ifcopenshell.open(str(caminho))
    assert f.schema == "IFC4"
    pilar, = f.by_type("IfcColumn")
    laje, = f.by_type("IfcSlab")
    estaca, = f.by_type("IfcPile")
    assert (pilar.Name, pilar.PredefinedType, laje.PredefinedType) == ("P1", "COLUMN", "FLOOR")
    assert pilar.Representation.Representations[0].RepresentationType == "SweptSolid"
    andar = pilar.ContainedInStructure[0].RelatingStructure
    assert (andar.is_a(), andar.Name, andar.Elevation) == ("IfcBuildingStorey", "Tipo 1", 3.0)
    assert estaca.ContainedInStructure[0].RelatingStructure.Name == "Fundação"
    assert f.by_type("IfcMaterial")[0].Name == "Concreto armado"
    malhas = {m.nome: m for m in ler_ifc(str(caminho))}
    assert _volume(malhas["P1"]) == pytest.approx(6.0, abs=1e-6)
    assert _volume(malhas["L1"]) == pytest.approx(1.5, abs=1e-6)
    assert _volume(malhas["E1"]) == pytest.approx(0.09 * 7.0, abs=1e-6)
    v = malhas["P1"].vertices
    assert v.min(axis=0) == pytest.approx((4, 0, 1)) and v.max(axis=0) == pytest.approx((5, 2, 4))
    ps = {p.Name: p for r in pilar.IsDefinedBy for p in [r.RelatingPropertyDefinition]}
    assert ps["Pset_ColumnCommon"].HasProperties[0].NominalValue.wrappedValue is True


def test_guid_estavel_e_valido():
    g = guid("solido:P1:t:1")
    assert g == guid("solido:P1:t:1") != guid("solido:P2:t:1") and len(g) == 22
    assert ifcopenshell.guid.expand(g)


def test_origem_compartilhada_em_map_conversion(tmp_path):
    caminho = tmp_path / "geo.ifc"
    exportar_ifc(_modelo()[:1], caminho, pavimentos=PAV,
                 georreferencia=Georreferencia(1000.0, 2000.0, math.radians(30), 0.32))
    mc, = ifcopenshell.open(str(caminho)).by_type("IfcMapConversion")
    assert (mc.Eastings, mc.Northings, mc.OrthogonalHeight) == (1000.0, 2000.0, 0.32)
    assert (mc.XAxisAbscissa, mc.XAxisOrdinate) == pytest.approx((0.866025, 0.5), abs=1e-6)
    # sem origem compartilhada (padrão, fluxo do TQS) não grava a conversão
    exportar_ifc(_modelo()[:1], caminho, pavimentos=PAV)
    assert not ifcopenshell.open(str(caminho)).by_type("IfcMapConversion")


def test_botao_exportar_ifc_grava_o_edificio_exemplo(qtbot, tmp_path):
    from estructo.modelo import arquivo
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    assert jp.registro.implementado("bim.exportar_ifc") and DICAS_BOTOES["bim.exportar_ifc"]
    caminho = str(tmp_path / "estrutura.ifc")
    jp.pedir_arquivo_ifc = lambda _s: caminho
    assert jp.exportar_ifc(jp.projeto.edificios[0]) == caminho
    f = ifcopenshell.open(caminho)
    assert f.by_type("IfcColumn") and f.by_type("IfcBeam") and f.by_type("IfcSlab")
    assert len(f.by_type("IfcBuildingStorey")) == len(jp.projeto.edificios[0].pavimentos)


def test_material_por_classe_fck_caa_e_volume(tmp_path):
    """BIM.3. Oráculo: pilar C40 e laje C30 → dois materiais «Concreto armado C40»/«C30»; NetVolume = 6 m³ do pilar."""
    caminho = tmp_path / "mat.ifc"
    pilar, laje, _e = _modelo()
    exportar_ifc([pilar, laje], caminho, pavimentos=PAV, fck=lambda p: 40.0 if p.tipo == "Pilar" else 30.0, caa="III")
    f = ifcopenshell.open(str(caminho))
    assert sorted(m.Name for m in f.by_type("IfcMaterial")) == ["Concreto armado C30", "Concreto armado C40"]
    col, = f.by_type("IfcColumn")
    assert col.HasAssociations[0].RelatingMaterial.Name == "Concreto armado C40"
    defs = [r.RelatingPropertyDefinition for r in col.IsDefinedBy]
    est = next(d for d in defs if d.Name == "Estructo")
    valores = {p.Name: p.NominalValue.wrappedValue for p in est.HasProperties}
    assert valores["fck (MPa)"] == 40.0 and valores["Classe de agressividade"] == "III"
    qto = next(d for d in defs if d.is_a("IfcElementQuantity"))
    assert qto.Name == "Qto_ColumnBaseQuantities" and qto.Quantities[0].VolumeValue == pytest.approx(6.0)
