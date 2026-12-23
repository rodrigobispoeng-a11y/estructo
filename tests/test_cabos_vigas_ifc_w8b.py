"""W.8b: cordoalhas e ancoragens das vigas protendidas no IFC4.

Oráculo à mão (caso de `test_protensao_w1_processamento`): viga 35 × 70 de 10 m entre os eixos de pilares de 30 cm, no
eixo x, topo na cota 3,0 m. O detalhe vai de face externa a face externa: x de −0,15 a 10,15 m; largura de y = −0,175 a
0,175 m; fundo em z = 2,30 m. Ponto do detalhe (x, y, z) em cm → mundo (x/100 − 0,15; z/100 − 0,175; 2,30 + y/100).
Cordoalha Ø 12,7 mm CP 190 RB, 98,7 mm² (NBR 7483).
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

import ifcopenshell.geom  # noqa: E402

from estructo.bim.exportar_ifc import BarraIFC, cabos_das_vigas, exportar_edificio, exportar_ifc  # noqa: E402
from estructo.lajes import cabos_3d as c3  # noqa: E402
from estructo.protensao import ancoragem_3d as a3  # noqa: E402
from estructo.protensao import desenho as pdes  # noqa: E402
from estructo.protensao import processamento as pp  # noqa: E402
from estructo.vigas import processamento as pr  # noqa: E402

from test_protensao_w1_processamento import _caso, _pilar  # noqa: E402


def _vertices(el):
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    return np.array(ifcopenshell.geom.create_shape(s, el).geometry.verts).reshape(-1, 3)


@pytest.fixture(scope="module")
def caso(tmp_path_factory):
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    doc = pdes.documento(vp, v)
    doc.aplicacao["viga_id"] = v.id
    ed.documentos.append(doc)
    caminho = tmp_path_factory.mktemp("w8b") / "viga.ifc"
    avisos: list = []
    exportar_edificio(ed, caminho, proj, armaduras=True, avisos=avisos)
    return vp, doc.aplicacao["protensao"]["modelo_3d"], ifcopenshell.open(str(caminho)), avisos


def test_uma_cordoalha_e_uma_placa_por_ponta(caso):
    vp, m, f, avisos = caso
    r = vp.protensao.dimensionamento
    ts, ans = f.by_type("IfcTendon"), f.by_type("IfcTendonAnchor")
    assert not avisos
    assert len(ts) == int(r.n) == len({t.GlobalId for t in ts}) and len(ans) == len(m["ancoragens"])
    assert not [b for b in f.by_type("IfcReinforcingBar") if "cordoalha" in b.Name]      # antes saía como barra de aço
    assert f.by_type("IfcReinforcingBar")                                                 # a passiva continua
    ativas = sum(1 for a in m["ancoragens"] if a["tipo"] == "A")
    assert sum(1 for a in ans if a.PredefinedType == "TENSIONING_END") == ativas


def test_atributos_do_calculo(caso):
    vp, _m, f, _a = caso
    r = vp.protensao.dimensionamento
    for t in f.by_type("IfcTendon"):
        assert (t.PredefinedType, t.SteelGrade, t.Description) == ("STRAND", "CP 190 RB", "Cabo de protensão de viga")
        assert t.NominalDiameter == pytest.approx(0.0127) and t.CrossSectionArea == pytest.approx(98.7e-6)
        # P0 médio por cordoalha depois das perdas imediatas: abaixo da força do macaco e acima de P∞
        assert r.perdas.pinf_medio * 1000 < t.TensionForce < r.perdas.p_i * 1000
        assert t.PreStress == pytest.approx(t.TensionForce / 98.7e-6)
        assert t.FrictionCoefficient == pytest.approx(0.05) and t.AnchorageSlip == pytest.approx(0.006)
        assert t.ContainedInStructure[0].RelatingStructure.Name == "Térreo"


def test_cordoalhas_no_lugar_da_viga(caso):
    _vp, m, f, _a = caso
    raio = 0.0075                                         # capa de PEAD de 15 mm
    esperado = []
    for c in m["cordoalhas"]:
        p = np.array([(x / 100 - 0.15, z / 100 - 0.175, 2.30 + y / 100) for x, y, z in c["pontos"]])
        esperado.append((*p.min(axis=0), *p.max(axis=0)))
    lido = []
    for t in f.by_type("IfcTendon"):
        v = _vertices(t)
        lido.append((v[:, 0].min(), v[:, 1].min() + raio, v[:, 2].min() + raio,
                     v[:, 0].max(), v[:, 1].max() - raio, v[:, 2].max() - raio))
    assert np.array(sorted(np.round(lido, 3).tolist())) == pytest.approx(np.array(sorted(esperado)), abs=2e-3)


def test_placas_nas_faces_como_a_vista_3d(caso):
    """Cada placa do IFC ocupa a mesma caixa das malhas da «Ferros em 3D», levadas ao mundo pela conta à mão."""
    _vp, m, f, _a = caso

    def caixa(v):
        return [*np.round(v.min(axis=0), 4), *np.round(v.max(axis=0), 4)]
    esperado = sorted(caixa(np.concatenate([v for _mat, v, _t in a3.malhas_da_ancoragem(a)])
                            + np.array([-0.15, -0.175, 2.30])) for a in m["ancoragens"])
    lido = sorted(caixa(_vertices(a)) for a in f.by_type("IfcTendonAnchor"))
    assert np.array(lido) == pytest.approx(np.array(esperado), abs=1.1e-3)


@pytest.mark.parametrize("deitada", [False, True])
def test_placa_em_pe_e_deitada_em_viga_girada(deitada):
    """Viga ao longo de y. Passiva: a cordoalha começa 2,2 cm dentro da face, então a placa volta à face (y = 5,0). A
    direção maior (13 cm) fica na vertical em pé e em x deitada."""
    dados = {"numero": 1, "tipos": ("P", ""), "deitadas": (deitada, False), "p0": 140.0, "mu": 0.05, "encunhamento": 6.0}
    b = BarraIFC("V", "t", "c", 12.7, ((1.0, 5.022, 2.0), (1.0, 9.0, 2.0)), "k", "CP190 RB", uso="cordoalha", cabo=dados)
    an, = cabos_das_vigas([b], {"V": "V1"}).ancoragens
    assert an.origem == pytest.approx((1.0, 5.0, 2.0)) and an.direcao == pytest.approx((0.0, 1.0))
    A, B, U = c3.base_da_placa(an)
    assert np.cross(A, B) == pytest.approx(U)
    assert abs(A[0 if deitada else 2]) == pytest.approx(1.0)


def test_detalhe_antigo_sem_os_dados_do_calculo(tmp_path):
    """Documento gerado antes do W.8b: a cordoalha sai sem força, μ e acomodação, nunca com valor inventado."""
    b = BarraIFC("V", "t", "c", 12.7, ((0.0, 0.0, 1.0), (5.0, 0.0, 1.0)), "k", "CP190 RB", uso="cordoalha",
                 cabo={"numero": 1, "tipos": ("A", "P"), "deitadas": (False, False)})
    caminho = tmp_path / "antigo.ifc"
    assert exportar_ifc([], caminho, pavimentos=[SimpleNamespace(id="t", nome="T", cota=0.0)], barras=[b]) == 3
    t, = ifcopenshell.open(str(caminho)).by_type("IfcTendon")
    assert (t.TensionForce, t.PreStress, t.FrictionCoefficient, t.AnchorageSlip) == (None,) * 4


@pytest.mark.parametrize("invertida, giro", [(False, 0), (True, 0), (False, -90), (False, 30)])
def test_sentido_do_lancamento_em_viga_assimetrica(tmp_path, invertida, giro):
    """Pilares em 0, 3 e 10 m ao longo da viga: o ponto alto do cabo fica no apoio interno, a 3,0 m do pilar P1,
    qualquer que seja o sentido do lançamento ou a direção em planta; as placas do início ficam na ponta do 1º ponto."""
    proj, ed, ter, v = _caso()
    v.b = 0.35
    fund = ed.pavimentos[0]
    _pilar(ed, "P3", 3.0, 0.0, fund, fund, b=0.30, h=0.30)
    a = math.radians(giro)

    def girar(x, y):
        return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    for p in ed.pilares:
        p.x, p.y = girar(p.x, p.y)
        p.angulo = a
    v.pontos = [girar(*q) for q in v.pontos][::-1 if invertida else 1]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    doc = pdes.documento(proc.vigas[v.id], v)
    doc.aplicacao["viga_id"] = v.id
    ed.documentos.append(doc)
    caminho = tmp_path / "s.ifc"
    exportar_edificio(ed, caminho, proj, armaduras=True)
    f = ifcopenshell.open(str(caminho))
    tendoes = f.by_type("IfcTendon")
    assert tendoes
    ux, uy = girar(1.0, 0.0)
    for t in tendoes:
        w = _vertices(t)                                       # todas viram sólido no OpenCascade
        s = w[:, 0] * ux + w[:, 1] * uy
        meio = (s > 1.0) & (s < 9.0)                           # longe das placas
        assert s[meio][np.argmax(w[meio][:, 2])] == pytest.approx(3.0, abs=0.35)
        assert s.min() == pytest.approx(-0.15, abs=0.03) and s.max() == pytest.approx(10.15, abs=0.03)
    modelo = doc.aplicacao["protensao"]["modelo_3d"]
    ativas_no_inicio = sum(1 for q in modelo["ancoragens"] if q["s"] > 0 and q["tipo"] == "A")
    inicio = 10.15 if invertida else -0.15
    lidas = [float((_vertices(q)[:, :2] @ [ux, uy]).mean()) for q in f.by_type("IfcTendonAnchor")
             if q.PredefinedType == "TENSIONING_END"]
    assert sum(1 for q in lidas if abs(q - inicio) < 0.3) == ativas_no_inicio
