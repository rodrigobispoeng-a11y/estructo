"""O 3D da estrutura em DXF (28/11/2026).

Oráculos à mão. Caixa de 1 × 2 × 3 m (x de 4 a 5, y de 0 a 2, z de 1 a 4): volume 6 m³ (pela divergência, soma de
v1 · (v2 × v3) / 6 dos triângulos, que só fecha 6 se as faces estão fechadas e voltadas para fora), área 2·(1·2 + 1·3 +
2·3) = 22 m², 12 triângulos e as 12 arestas da caixa visíveis (as 6 diagonais das faces, invisíveis). Pilar em L de 6
vértices: 2 tampas de 4 triângulos + 6 faces de 2 = 20 triângulos, 18 arestas visíveis.
"""
from __future__ import annotations

import ezdxf
import numpy as np
import pytest

from estructo.bim.dxf_3d import camada_do_tipo, exportar_dxf_3d, faces_com_arestas
from estructo.geometria.solidos import Prisma
from estructo_ui.vista3d.malha import _peca


def _caixa(eid="P1", tipo="Pilar", contorno=((4, 0), (5, 0), (5, 2), (4, 2))):
    return Prisma(f"{eid}:pav:1", eid, tipo, "pav", 1, tuple(contorno), z0=1.0, z1=4.0)


def _triangulos(doc, bloco):
    return [np.array([f.dxf.vtx0, f.dxf.vtx1, f.dxf.vtx2]) for f in doc.blocks[bloco] if f.dxftype() == "3DFACE"]


def _arestas_visiveis(doc, bloco):
    vis = set()
    for f in doc.blocks[bloco]:
        p = [tuple(round(c, 9) for c in f.dxf.get(f"vtx{i}")) for i in range(4)]
        for bit, (i, j) in ((1, (0, 1)), (2, (1, 2)), (4, (2, 3)), (8, (3, 0))):
            if not f.dxf.invisible_edges & bit and p[i] != p[j]:
                vis.add(frozenset((p[i], p[j])))
    return vis


def test_caixa_fechada_com_as_arestas_vivas(tmp_path):
    caminho = tmp_path / "estrutura-3d.dxf"
    assert exportar_dxf_3d([_caixa()], caminho, _peca, {"P1": "P1"}, {"pav": "Tipo"}) == 1
    doc = ezdxf.readfile(caminho)
    assert doc.header["$INSUNITS"] == 6
    [ins] = doc.modelspace().query("INSERT")
    assert ins.dxf.layer == "EST-3D-PILARES" and ins.dxf.name == "P1-Tipo-1"
    assert doc.layers.get("EST-3D-PILARES").color == 1
    tri = _triangulos(doc, ins.dxf.name)
    assert len(tri) == 12
    volume = sum(np.dot(a, np.cross(b, c)) for a, b, c in tri) / 6.0
    area = sum(np.linalg.norm(np.cross(b - a, c - a)) / 2 for a, b, c in tri)
    assert volume == pytest.approx(6.0) and area == pytest.approx(22.0)
    assert len(_arestas_visiveis(doc, ins.dxf.name)) == 12


def test_pilar_em_l_e_camadas(tmp_path):
    l_ = ((0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2))
    caminho = tmp_path / "l.dxf"
    prismas = [_caixa("P2", contorno=l_), _caixa("V1", "Viga"), _caixa("L1", "Laje"), _caixa("X", "Rampa")]
    assert exportar_dxf_3d(prismas, caminho, _peca, {q.elemento_id: q.elemento_id for q in prismas[:3]}) == 4
    doc = ezdxf.readfile(caminho)
    camadas = {i.dxf.name: i.dxf.layer for i in doc.modelspace().query("INSERT")}
    assert camadas == {"P2-1": "EST-3D-PILARES", "V1-1": "EST-3D-VIGAS", "L1-1": "EST-3D-LAJES",
                       "Rampa-1": "EST-3D-OUTROS"}                 # sem nome: o tipo
    assert len(_triangulos(doc, "P2-1")) == 20 and len(_arestas_visiveis(doc, "P2-1")) == 18
    volume = sum(np.dot(a, np.cross(b, c)) for a, b, c in _triangulos(doc, "P2-1")) / 6.0
    assert volume == pytest.approx(3.0 * 3.0)                        # área do L = 3 m², altura 3 m
    assert camada_do_tipo("Sapata") == camada_do_tipo("Estaca") == ("EST-3D-FUNDACOES", 30)


def test_codigo_das_arestas_e_nomes_repetidos(tmp_path):
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=float)
    [(_pts, codigo)] = faces_com_arestas(v, np.array([[0, 1, 2]]), np.array([[0, 1]]))
    assert codigo == 2 | 4 | 8                                     # só a 1–2 visível
    caminho = tmp_path / "rep.dxf"
    exportar_dxf_3d([_caixa("P1"), _caixa("P1b")], caminho, _peca, {"P1": "P1", "P1b": "P1"})
    nomes = sorted(i.dxf.name for i in ezdxf.readfile(caminho).modelspace().query("INSERT"))
    assert nomes == ["P1-1", "P1-1_2"]


def test_botao_da_ribbon_grava_so_a_estrutura(qtbot, tmp_path):
    from estructo.cena3d import Cena3D
    from estructo.modelo import arquivo
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    from estructo_ui.tema import caminho_icone
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = jp.projeto.edificios[0]
    bim = next(et for et in ETAPAS if et.nome == "BIM")
    aba = next(a for a in bim.abas if a.nome == "IFC e coordenação")
    assert "bim.exportar_dxf_3d" in [i.id for g in aba.grupos for i in g.itens]
    assert jp.registro.implementado("bim.exportar_dxf_3d") and DICAS_BOTOES["bim.exportar_dxf_3d"]
    assert caminho_icone("exportar_dxf_3d").exists()
    caminho = str(tmp_path / "estrutura.dxf")
    jp.pedir_arquivo_dxf_3d = lambda _s: caminho
    assert jp.exportar_dxf_3d(e) == caminho
    cena = Cena3D()
    cena.carregar(e)
    doc = ezdxf.readfile(caminho)
    inserts = doc.modelspace().query("INSERT")
    assert len(inserts) == len(cena.exibidos)                       # uma peça por sólido da vista, nada de IFC
    assert {i.dxf.layer for i in inserts} == {"EST-3D-PILARES", "EST-3D-VIGAS", "EST-3D-LAJES"}
    assert any(i.dxf.name.startswith("P1-") for i in inserts)
