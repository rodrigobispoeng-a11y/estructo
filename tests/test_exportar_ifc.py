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
    jp.perguntar_armaduras_ifc = lambda: False
    jp.perguntar_escopo_ifc = lambda _o: "edificio"
    assert jp.exportar_ifc(jp.projeto.edificios[0]) == caminho
    f = ifcopenshell.open(caminho)
    assert f.by_type("IfcColumn") and f.by_type("IfcBeam") and f.by_type("IfcSlab")
    assert len(f.by_type("IfcBuildingStorey")) == len(jp.projeto.edificios[0].pavimentos)


def test_botao_exportar_ifc_so_a_planta_atual(qtbot, tmp_path):
    """BIM.7 na tela: com uma planta aberta a pergunta oferece edifício, planta atual (e seleção, se houver);
    escolhida a planta, o IFC sai com um andar só, o dela."""
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    edificio = jp.projeto.edificios[0]
    pav = next(p for p in edificio.pavimentos if p.pilares or p.vigas)
    jp.pavimento_atual = pav.id
    caminho = str(tmp_path / "planta.ifc")
    vistas = []
    jp.pedir_arquivo_ifc = lambda s: (vistas.append(s), caminho)[1]
    jp.perguntar_armaduras_ifc = lambda: False
    perguntas = []
    jp.perguntar_escopo_ifc = lambda o: (perguntas.append([k for k, _t in o]), "pavimento")[1]
    assert jp.exportar_ifc(edificio) == caminho
    assert perguntas[0][:2] == ["edificio", "pavimento"]
    assert vistas[0].endswith(f"{edificio.nome}-{pav.nome}.ifc")
    andares = ifcopenshell.open(caminho).by_type("IfcBuildingStorey")
    assert [a.Name for a in andares] == [pav.nome]
    jp.perguntar_escopo_ifc = lambda _o: None                 # cancelar a pergunta não grava nada
    assert jp.exportar_ifc(edificio, str(tmp_path / "nada.ifc")) is None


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


def test_barras_de_armadura(tmp_path):
    """BIM.2. Oráculo à mão: barra em U ø10 de pernas 0,2 m e base 1,0 m → comprimento 1,4 m, área π·0,005² =
    7,854e-5 m², volume 1,4 × 7,854e-5 = 1,0996e-4 m³ (a malha lida de volta aproxima o círculo: tolerância de 2 %)."""
    from estructo.bim.exportar_ifc import BarraIFC
    caminho = tmp_path / "barras.ifc"
    u = BarraIFC("P1", "t", "N1", 10.0, ((4.0, 0.1, 1.3), (4.0, 0.1, 1.1), (5.0, 0.1, 1.1), (5.0, 0.1, 1.3)), "u")
    n = exportar_ifc(_modelo()[:1], caminho, pavimentos=PAV, nomes={"P1": "P1"}, barras=[u])
    assert n == 2
    f = ifcopenshell.open(str(caminho))
    b, = f.by_type("IfcReinforcingBar")
    assert (b.Name, b.PredefinedType, b.NominalDiameter) == ("P1 N1 ø10", "MAIN", 0.010)
    assert b.BarLength == pytest.approx(1.4) and b.CrossSectionArea == pytest.approx(7.853982e-5)
    assert b.HasAssociations[0].RelatingMaterial.Name == "Aço CA-50"
    assert b.ContainedInStructure[0].RelatingStructure.Name == "Tipo 1"
    m = next(m for m in ler_ifc(str(caminho)) if m.classe == "IfcReinforcingBar")
    assert _volume(m) == pytest.approx(1.4 * 7.853982e-5, rel=0.02)
    assert m.vertices[:, 2].min() == pytest.approx(1.1 - 0.005, abs=1e-3)


def test_barras_da_colocacao_no_mundo():
    """Oráculo à mão: ponto local (1, 0, 0,5) girado 90° → (0, 1, 0,5), mais a origem (10, 20, 3) → (10, 21, 3,5).
    Estribo fechado ganha o ponto final igual ao inicial; 60A → material «Aço CA-60»."""
    from estructo.bim.exportar_ifc import barras_da_colocacao
    from estructo.colisao.barra3d import Barra3D
    b = Barra3D("N2#1", ((1.0, 0.0, 0.5), (1.0, 1.0, 0.5), (0.0, 1.0, 0.5)), bitola=5.0, aco="60A", marca=2,
                elemento="P1", fechada=True)
    r, = barras_da_colocacao([b], "t", (10.0, 20.0, 3.0), math.pi / 2)
    assert r.pontos[0] == pytest.approx((10.0, 21.0, 3.5)) and r.pontos[-1] == r.pontos[0]
    assert (r.posicao, r.elemento_id, r.aco) == ("N2", "P1", "60A")


def test_material_do_aco(tmp_path):
    from estructo.bim.exportar_ifc import BarraIFC
    caminho = tmp_path / "aco.ifc"
    exportar_ifc([], caminho, pavimentos=PAV, barras=[
        BarraIFC("P1", "t", "N1", 5.0, ((0, 0, 0), (1, 0, 0)), "a", "60A"),
        BarraIFC("P1", "t", "N2", 10.0, ((0, 0, 0), (1, 0, 0)), "b")])
    assert sorted(m.Name for m in ifcopenshell.open(str(caminho)).by_type("IfcMaterial")) == ["Aço CA-50", "Aço CA-60"]


def test_transformacao_por_caixas():
    """Oráculo à mão: detalhe do pilar 0,20 × 0,50 × 3,0 m com o canto na origem local; no 3D o pilar está girado
    (0,50 × 0,20) de (10; 20; 3) a (10,5; 20,2; 6). Giro de 90°: o canto local (0,2; 0) vai a (0; 0,2), mínimos em
    x = −0,5 e y = 0 → translação (10,5; 20; 3)."""
    from estructo.bim.exportar_ifc import transformacao_por_caixas
    ang, origem = transformacao_por_caixas(((0, 0, 0), (0.2, 0.5, 3.0)), ((10, 20, 3), (10.5, 20.2, 6.0)))
    assert ang == pytest.approx(math.pi / 2) and origem == pytest.approx((10.5, 20.0, 3.0))
    assert transformacao_por_caixas(((0, 0, 0), (0.2, 0.5, 3.0)), ((0, 0, 0), (0.3, 0.3, 3.0))) is None


def test_edificio_com_armaduras_dos_documentos(tmp_path):
    """BIM.2b no edifício-exemplo completo: as barras dos documentos de muro e sapata saem no IFC, cada uma dentro da
    caixa do seu elemento (folga de 1 cm); as peças que não se posicionam ficam nos avisos."""
    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.modelo import arquivo
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    avisos: list = []
    caminho = tmp_path / "ar.ifc"
    exportar_edificio(p.edificios[0], caminho, p, armaduras=True, avisos=avisos)
    f = ifcopenshell.open(str(caminho))
    barras = f.by_type("IfcReinforcingBar")
    assert barras
    malhas = ler_ifc(str(caminho))
    escadas = {m.nome for m in malhas if m.classe == "IfcStair"}
    pilares = {m.nome for m in malhas if m.classe == "IfcColumn"}
    caixas = {}
    for m in malhas:
        if m.classe != "IfcReinforcingBar":
            caixas.setdefault(m.nome, []).append((m.vertices.min(axis=0), m.vertices.max(axis=0)))
    for m in malhas:
        if m.classe == "IfcReinforcingBar":
            dono = m.nome.split()[0]
            # alavanca (leva as barras das sapatas das pontas), escada (ancoragem nas vigas de apoio) e pilar (o arranque
            # desce na fundação; conferido à parte em test_posicao_detalhe): fora da caixa
            if dono.startswith("VA") or dono in escadas or dono in pilares:
                continue
            lo = np.min([c[0] for c in caixas[dono]], axis=0)
            hi = np.max([c[1] for c in caixas[dono]], axis=0)
            assert (m.vertices.min(axis=0) >= lo - 0.01).all() and (m.vertices.max(axis=0) <= hi + 0.01).all(), m.nome


def test_cor_por_bitola(tmp_path):
    """Pedido de 28/11/2026: cada bitola com a cor da vista 3D de armaduras (`colisao.cena.CORES_BITOLA`); oráculo: a
    tabela da própria vista (ø5 e ø10 com cores diferentes, uma cor por bitola) relida do estilo do IFC."""
    from estructo.bim.exportar_ifc import BarraIFC
    from estructo.colisao.cena import CORES_BITOLA
    caminho = tmp_path / "cores.ifc"
    exportar_ifc([], caminho, pavimentos=PAV, barras=[
        BarraIFC("P1", "t", "N1", 5.0, ((0, 0, 0), (1, 0, 0)), "a", "60A"),
        BarraIFC("P1", "t", "N2", 10.0, ((0, 0, 0), (1, 0, 0)), "b"),
        BarraIFC("P1", "t", "N3", 10.0, ((0, 1, 0), (1, 1, 0)), "c")])
    f = ifcopenshell.open(str(caminho))
    cores = {}
    for b in f.by_type("IfcReinforcingBar"):
        item = b.Representation.Representations[0].Items[0].MappingSource.MappedRepresentation.Items[0]
        rgb = item.StyledByItem[0].Styles[0].Styles[0].SurfaceColour
        cores[b.NominalDiameter] = (rgb.Red, rgb.Green, rgb.Blue)
    assert cores[0.005] == pytest.approx(CORES_BITOLA[5.0]) and cores[0.010] == pytest.approx(CORES_BITOLA[10.0])
    assert cores[0.005] != cores[0.010]
    assert len([s for s in f.by_type("IfcSurfaceStyle") if s.Name.startswith("Aço")]) == 2


def test_viga_alinhada_pelo_centro():
    """BIM.2c (D-930). Oráculo à mão: detalhe da viga 14,2 × 0,2 × 0,6 m (de face externa a face externa dos pilares,
    canto na origem local); no 3D o sólido recortado vai de x = 0,3 a 14,1 (13,8 m), y de 5 a 5,2, z de 2,4 a 3,0.
    Centros: local x = 7,1 → mundo 7,2, logo translação (0,1; 5; 2,4). Sem folga (outros tipos) não encaixa."""
    from estructo.bim.exportar_ifc import transformacao_por_caixas
    loc, mundo = ((0, 0, 0), (14.2, 0.2, 0.6)), ((0.3, 5.0, 2.4), (14.1, 5.2, 3.0))
    ang, origem = transformacao_por_caixas(loc, mundo, folga_comprimento=0.8)
    assert ang == pytest.approx(0) and origem == pytest.approx((0.1, 5.0, 2.4))
    assert transformacao_por_caixas(loc, mundo) is None
    # viga em y (girada): detalhe 10,75 × 0,2; sólido de y = 0,1 a 10,35 em x de 2 a 2,2
    ang, origem = transformacao_por_caixas(((0, 0, 0), (10.75, 0.2, 0.6)), ((2.0, 0.1, 0), (2.2, 10.35, 0.6)),
                                           folga_comprimento=0.8)
    assert ang == pytest.approx(math.pi / 2)



def test_estacas_instanciadas_pelo_tipo(monkeypatch):
    """BIM.2d. Oráculo à mão: detalhe por tipo «Estacas Ø40» com uma barra longitudinal em (0,15; 0) de z = −4 a 0,5
    (topo da estaca em z = 0 local). No 3D, duas estacas de 40 cm com centro em (13,4; 0) e (14,6; 0), sólido até
    z1 = −1,6 (face de baixo do bloco), e uma de 30 cm que não recebe o detalhe. Barras esperadas: (13,55; 0; −5,6 a
    −1,1) e (14,75; 0; −5,6 a −1,1), nomes «E1 N1» e «E2 N1»."""
    from estructo.bim import exportar_ifc as ei
    from estructo.colisao import colocacao as co
    from estructo.colisao.barra3d import Barra3D
    from estructo.colisao.hospedeiro import Prisma as Hosp
    circ = tuple((0.2 * math.cos(k * math.pi / 8), 0.2 * math.sin(k * math.pi / 8)) for k in range(16))
    col = co.Colocacao([Barra3D("N1#1", ((0.15, 0.0, -4.0), (0.15, 0.0, 0.5)), bitola=16.0, marca=1)],
                       [Hosp("estaca", circ, 12.0, origem=(0.0, 0.0, -12.0))])
    monkeypatch.setattr(co, "do_documento", lambda _d: col)

    def estaca(rot, cx, r):
        return Prisma(f"B1:f:1:{rot}", "B1", "Estaca", "f", 1,
                      tuple((cx + r * math.cos(k * math.pi / 8), r * math.sin(k * math.pi / 8)) for k in range(16)),
                      z0=-2.55, z1=-1.6)
    doc = SimpleNamespace(nome="Estacas Ø40", aplicacao={"tipo": "estaca"})
    barras, avisos = ei._barras_das_estacas(doc, [estaca("E1", 13.4, 0.2), estaca("E2", 14.6, 0.2),
                                                  estaca("E3", 20.0, 0.15)])
    assert not avisos and [b.posicao for b in barras] == ["E1 N1", "E2 N1"]
    assert np.asarray(barras[0].pontos) == pytest.approx(np.array([(13.55, 0.0, -5.6), (13.55, 0.0, -1.1)]))
    assert np.asarray(barras[1].pontos) == pytest.approx(np.array([(14.75, 0.0, -5.6), (14.75, 0.0, -1.1)]))
    assert {b.elemento_id for b in barras} == {"B1"}


def test_alavanca_ancorada_na_sapata():
    """BIM.2e (D-930). Oráculo à mão: detalhe da alavanca com a viga «VA1» de x = 0 a 4,85 (0,25 × 0,7) e a sapata
    «S2» de x = 3,75 a 5,45, y de −0,7 a 0,7 (centro local (4,6; 0)). No 3D a viga vai de x = 0 a 4,5 (recortada na
    face) em y de −0,125 a 0,125, z de −1,7 a −1,0, e a sapata S2 tem centro em (4,5; 0) → giro 0, translação
    (4,5 − 4,6; 0; −1,7) = (−0,1; 0; −1,7)."""
    from estructo.bim.exportar_ifc import _por_ancora
    from estructo.colisao.hospedeiro import Prisma as Hosp
    viga = Hosp("VA1", ((0, -0.125), (4.85, -0.125), (4.85, 0.125), (0, 0.125)), 0.7)
    sap = Hosp("S2", ((3.75, -0.7), (5.45, -0.7), (5.45, 0.7), (3.75, 0.7)), 0.25)
    s2 = Prisma("S2:f:1", "S2", "Sapata", "f", 1, ((3.65, -0.7), (5.35, -0.7), (5.35, 0.7), (3.65, 0.7)), z0=-1.7, z1=-1.0)
    ang, o = _por_ancora([viga, sap], viga, ((0.0, -0.125, -1.7), (4.5, 0.125, -1.0)), {"S2": [s2]}, {"S2": "S2"})
    assert ang == pytest.approx(0) and o == pytest.approx((-0.1, 0.0, -1.7))


def test_viga_em_u_pelo_eixo():
    """BIM.2e (D-930). Oráculo à mão: eixo da viga em U (0,0) → (0,2) → (4,2) → (4,0), Le = 8 m; detalhe desenvolvido
    de 8,2 m (x de 0 a 8,2), largura 0,2 (meio em y = 0,1), altura 0,5, base do sólido em z = 3. Uma barra reta de
    x = 0,1 a 8,1 em y = 0,05 (t = −0,05, à direita do eixo), z = 0,05: começa em s = 0 → (0,05; 0; 3,05), ganha as
    quinas em s = 2 e 6 (bissetriz à direita: (0,05; 1,95) e (3,95; 1,95)) e termina em s = 8 → (3,95; 0; 3,05).
    Um estribo em x = 4,1 (s = 4, meio do trecho de cima) fica em x = 2 do mundo."""
    from estructo.bim.exportar_ifc import _barras_no_eixo
    from estructo.colisao.barra3d import Barra3D
    reta = Barra3D("N1#1", ((0.1, 0.05, 0.05), (8.1, 0.05, 0.05)), bitola=10.0, marca=1)
    estribo = Barra3D("N2#1", ((4.1, 0.03, 0.03), (4.1, 0.17, 0.03), (4.1, 0.17, 0.47), (4.1, 0.03, 0.47)),
                      bitola=5.0, marca=2, fechada=True)
    eixo = [(0, 0), (0, 2), (4, 2), (4, 0)]
    r, e = _barras_no_eixo([reta, estribo], ((0, 0, 0), (8.2, 0.2, 0.5)), eixo, 3.0, "t")
    assert np.asarray(r.pontos) == pytest.approx(np.array(
        [(0.05, 0, 3.05), (0.05, 1.95, 3.05), (3.95, 1.95, 3.05), (3.95, 0, 3.05)]), abs=1e-9)
    assert np.asarray(e.pontos)[:, 0] == pytest.approx(2.0) and e.pontos[0] == e.pontos[-1]


def test_barras_iguais_viram_um_tipo(tmp_path):
    """Otimização (28/11): três estribos iguais (mesma forma, ø5) em x = 0, 0,1 e 0,2 e uma barra diferente → 2
    IfcReinforcingBarType e 2 sólidos (IfcSweptDiskSolid) no arquivo, cada estribo no seu lugar (oráculo: menor x da
    malha relida = x do estribo − raio 0,0025)."""
    from estructo.bim.exportar_ifc import BarraIFC
    caminho = tmp_path / "tipos.ifc"
    estribo = ((0.0, 0.0, 3.1), (0.0, 0.3, 3.1), (0.0, 0.3, 3.5), (0.0, 0.0, 3.5), (0.0, 0.0, 3.1))
    barras = [BarraIFC("V1", "t", "N2", 5.0, tuple((x + dx, y, z) for x, y, z in estribo), f"e{i}", "60A")
              for i, dx in enumerate((0.0, 0.1, 0.2))]
    barras.append(BarraIFC("V1", "t", "N1", 10.0, ((0, 0.05, 3.15), (4, 0.05, 3.15)), "l"))
    exportar_ifc([], caminho, pavimentos=PAV, barras=barras)
    f = ifcopenshell.open(str(caminho))
    assert len(f.by_type("IfcReinforcingBar")) == 4
    assert len(f.by_type("IfcReinforcingBarType")) == 2 and len(f.by_type("IfcSweptDiskSolid")) == 2
    xs = sorted(round(float(m.vertices[:, 0].min()), 4) for m in ler_ifc(str(caminho)) if m.nome.startswith("V1 N2"))
    assert xs == pytest.approx([-0.0025, 0.0975, 0.1975], abs=2e-4)


def test_exportar_so_um_pavimento_ou_selecao(tmp_path):
    """BIM.7. Oráculo: exportar só a 1ª planta do edifício-exemplo dá exatamente os sólidos da Cena3D dessa planta (a
    mesma contagem) e um andar; exportar só um pilar dá os sólidos desse pilar (todas as ocorrências)."""
    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.cena3d import Cena3D
    from estructo.modelo import arquivo
    p = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = p.edificios[0]
    cena = Cena3D()
    cena.carregar(e)
    pav = next(q.pavimento_id for q in cena.exibidos.values())
    esperado = sum(1 for q in cena.exibidos.values() if q.pavimento_id == pav)
    assert exportar_edificio(e, tmp_path / "pav.ifc", p, pavimentos=[pav]) == esperado
    assert len(ifcopenshell.open(str(tmp_path / "pav.ifc")).by_type("IfcBuildingStorey")) == 1
    pilar = next(q.elemento_id for q in cena.exibidos.values() if q.tipo == "Pilar")
    esperado = sum(1 for q in cena.exibidos.values() if q.elemento_id == pilar)
    assert exportar_edificio(e, tmp_path / "sel.ifc", p, elementos=[pilar]) == esperado


def test_escada_armada_em_todos_os_lances_pela_cota_do_pe():
    """BIM.2f (D-930). Edifício-exemplo completo: E1 no Tipo (cota 3,00, 6 repetições de 2,88) com desnível 2,88 e o
    detalhe «E1» de um lance. Cálculo manual: pé do lance k = 3,00 + 2,88·(k − 1) − 2,88 = 0,12 + 2,88·(k − 1); as
    barras do lance k são as do lance 1 transladadas de 2,88·(k − 1) em z (mesmo x, y), e as do lance 1 são as do
    detalhe com z + 0,12. Antes só o 1º lance tinha barras (a caixa do 3D muda de altura de um lance para outro)."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    from estructo.colisao import colocacao as co
    from estructo.modelo import arquivo
    e = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO).edificios[0]
    cena = Cena3D()
    cena.carregar(e)
    escada = next(x for pav in e.pavimentos for x in pav.escadas if x.nome == "E1")
    barras, avisos = barras_do_edificio(e, list(cena.exibidos.values()), nomes_dos_elementos(e))
    assert not [a for a in avisos if a.startswith("E1")]
    doc = next(d for d in e.documentos if d.nome == "E1")
    locais = co.do_documento(doc).barras
    da_escada = [b for b in barras if b.elemento_id == escada.id]
    n = len(da_escada) // 6
    assert len(da_escada) == 6 * n and n > 0
    zmin_local = min(min(float(p[2]) for p in b.pontos) for b in locais)
    lance1 = da_escada[:n]
    assert min(min(p[2] for p in b.pontos) for b in lance1) == pytest.approx(zmin_local + 0.12, abs=1e-6)
    for k in range(1, 6):
        for b1, bk in zip(lance1, da_escada[k * n:(k + 1) * n]):
            d = np.asarray(bk.pontos, float) - np.asarray(b1.pontos, float)
            assert d == pytest.approx(np.tile([0.0, 0.0, 2.88 * k], (len(d), 1)), abs=1e-6)
