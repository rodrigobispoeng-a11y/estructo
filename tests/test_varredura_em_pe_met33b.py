"""MET.33b: a varredura em pé (caminho no plano x–z local), que leva a seção real dos perfis pelas barras da treliça."""
import copy
import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Edificio, Pavimento
from estructo.modelo.comandos import aplicar, escalar, espelhar
from estructo.modelo.volumetria import ObjetoVolumetria, problemas_volumetria


def _em_pe(**k) -> ObjetoVolumetria:
    """Seção em L de 0,10 × 0,20 com 0,02, para um espelho trocado aparecer; sobe 3 m em 4 m e segue 2 m na horizontal."""
    secao = [(0.0, 0.0), (0.10, 0.0), (0.10, 0.02), (0.02, 0.02), (0.02, 0.20), (0.0, 0.20)]
    return ObjetoVolumetria(tipo="Varredura", em_pe=True, caminho=[(0.0, 0.0), (4.0, 3.0), (6.0, 3.0)], secao=secao, **k)


def test_volume_caixa_e_projecao():
    o = _em_pe(cota_base=1.0)
    assert not problemas_volumetria(o)
    vert, faces = gv.malha(o)
    assert gv.volume_da_malha(vert, faces) == pytest.approx(gv.volume(o))
    # o u sobe: na ponta de baixo a seção vai 0,10 m na normal (−3/5, 4/5); em cima, 0,10 m para cima. O v vai para −y
    assert gv.caixa_envolvente(o) == pytest.approx((-0.06, -0.20, 1.0, 6.0, 0.0, 4.10))
    xs, ys, zs = zip(*vert)
    assert (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)) == pytest.approx(gv.caixa_envolvente(o))
    anel = gv.projecao_planta(o)[0]
    assert (min(x for x, _ in anel), max(y for _, y in anel)) == pytest.approx((-0.06, 0.0))


def _no_edificio(o):
    ed = Edificio(nome="E", pavimentos=[Pavimento(nome="Cobertura", cota=0.0)])
    ed.pavimentos[0].volumetria.append(o)
    return ed, ed.pavimentos[0]


def test_espelhar_reflete_cada_vertice():
    o = _em_pe(angulo=0.3, origem=(1.0, 2.0))
    ed, pav = _no_edificio(copy.deepcopy(o))
    aplicar(ed, espelhar(ed, [pav.volumetria[0].id], (0.0, 0.0), (1.0, 0.0), apagar_originais=True))
    novo = pav.volumetria[0]
    chave = lambda vs: sorted((round(x, 6), round(y, 6), round(z, 6)) for x, y, z in vs)      # noqa: E731
    assert chave(gv.malha(novo)[0]) == chave([(x, -y, z) for x, y, z in gv.malha(o)[0]])
    assert gv.volume_da_malha(*gv.malha(novo)) == pytest.approx(gv.volume(o))


def test_escalar_aumenta_tudo_e_a_base_fica():
    o = _em_pe(cota_base=1.0)
    o.caminho = [(x, z + 0.5) for x, z in o.caminho]
    ed, pav = _no_edificio(copy.deepcopy(o))
    aplicar(ed, escalar(ed, [pav.volumetria[0].id], (0.0, 0.0), 2.0))
    novo = pav.volumetria[0]
    assert gv.volume(novo) == pytest.approx(8 * gv.volume(o))
    assert gv.cotas(novo)[0] == pytest.approx(1.5) == gv.cotas(o)[0]
    a, b = gv.caixa_envolvente(o), gv.caixa_envolvente(novo)
    assert [b[k + 3] - b[k] for k in range(3)] == pytest.approx([2 * (a[k + 3] - a[k]) for k in range(3)])


def test_arquivo_e_ifc(tmp_path):
    import ifcopenshell
    import ifcopenshell.geom
    from estructo.bim.exportar_ifc import exportar_edificio
    o = _em_pe(cota_base=0.5, angulo=math.radians(30))
    ed, _ = _no_edificio(o)
    assert exportar_edificio(ed, tmp_path / "t.ifc") == 1
    arquivo = ifcopenshell.open(str(tmp_path / "t.ifc"))
    conf = ifcopenshell.geom.settings()
    conf.set("use-world-coords", True)
    el, = [p for p in arquivo.by_type("IfcElement") if p.Tag == o.id]
    v = ifcopenshell.geom.create_shape(conf, el).geometry.verts
    caixa = tuple(min(v[k::3]) for k in range(3)) + tuple(max(v[k::3]) for k in range(3))
    assert caixa == pytest.approx(gv.caixa_envolvente(o), abs=1e-6)


def test_em_pe_so_aceita_sim_ou_nao():
    o = _em_pe()
    o.em_pe = "sim"
    assert ("em_pe", "em_pe deve ser verdadeiro ou falso.") in problemas_volumetria(o)
