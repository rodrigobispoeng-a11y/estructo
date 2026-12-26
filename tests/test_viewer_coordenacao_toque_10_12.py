"""G14V.13c (pedido do Eng. Rodrigo, 10/12/2026): no viewer, um toque num elemento de um IFC da coordenação mostra o nome
e a classe IFC dele.

Oráculos à mão:
- Parede do IFC de teste (`test_ifc_disciplinas.IFC_PAREDE_MM`): um IFCWALL de nome «Parede 1», caixa soldada de
  12 triângulos → elementos {"classes": ["IfcWall"], "n": [12], "c": [0], "nome": ["Parede 1"]}.
- Três triângulos soltos (dois IfcWall «a», «b» e um IfcFlowSegment sem nome, do tipo IfcPipeSegmentType «Tubos PVC»,
  como vêm os IFC2x3 de instalações): a classe repetida entra uma vez só, n = [1, 1, 1], c = [0, 0, 1], nomes
  ["a", "b", ""], tipos [["Tubos PVC", "IfcPipeSegmentType"]] e t = [−1, −1, 0] (−1 = sem tipo). Um elemento degenerado (os três cantos no mesmo ponto) some na
  soldagem e sai da lista, sem deslocar os outros.
"""
from __future__ import annotations

import base64
import gzip
import json

import numpy as np
import pytest

pytest.importorskip("ifcopenshell")

from tests.test_ifc_disciplinas import IFC_PAREDE_MM  # noqa: E402


def _el(c: dict) -> dict:
    return json.loads(gzip.decompress(base64.b64decode(c["el"])).decode("utf-8"))


def test_parede_leva_nome_e_classe(tmp_path):
    from estructo.bim.leitura_ifc import ler_ifc
    from estructo.bim.viewer.coordenacao import camada
    from estructo.modelo.modelos_ifc import novo_modelo
    arq = tmp_path / "ARQ.ifc"
    arq.write_text(IFC_PAREDE_MM, encoding="ascii")
    c = camada(novo_modelo(str(arq), "EST × ARQ", "Arquitetura"), ler_ifc(str(arq)))
    el = _el(c)
    assert {k: el[k] for k in ("classes", "n", "c", "nome", "tipos", "t", "med")} == {
        "classes": ["IfcWall"], "n": [12], "c": [0], "nome": ["Parede 1"], "tipos": [], "t": [-1], "med": [[]]}
    # caixa 2 × 1 × 3 m de x = 9 a 11 m: planta 2 × 1, altura 3, volume 6 m³, base 0, topo 3
    assert el["geo"] == [[2.0, 1.0, 3.0, 6.0, 0.0, 3.0]]


def test_elementos_na_ordem_dos_triangulos_e_degenerado_fora():
    from estructo.bim.leitura_ifc import MalhaIFC
    from estructo.bim.viewer.coordenacao import camada
    from estructo.modelo.modelos_ifc import ModeloIFC
    v = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0)], float)
    t = np.array([(0, 1, 2)])
    ponto = np.zeros((3, 3))
    malhas = [MalhaIFC("IfcWall", "a", "g1", v, t), MalhaIFC("IfcSlab", "sumiu", "g2", ponto + 7, t),
              MalhaIFC("IfcWall", "b", "g3", v + 2, t),
              MalhaIFC("IfcFlowSegment", "", "g4", v + 4, t, None, "Tubos PVC", "IfcPipeSegmentType")]
    c = camada(ModeloIFC(id="x", caminho="x.ifc"), malhas)
    el = _el(c)
    assert {k: el[k] for k in ("classes", "n", "c", "nome", "tipos", "t")} == {
        "classes": ["IfcWall", "IfcFlowSegment"], "n": [1, 1, 1], "c": [0, 0, 1], "nome": ["a", "b", ""],
        "tipos": [["Tubos PVC", "IfcPipeSegmentType"]], "t": [-1, -1, 0]}
    assert [g[3] for g in el["geo"]] == [None, None, None]        # um triângulo solto é malha aberta: sem volume
    assert sum(el["n"]) == c["nt"] and c["elementos"] >= len(el["n"])   # o viewer reserva `elementos` ids por camada


def test_viewer_tem_a_ficha_do_elemento_do_ifc():
    from pathlib import Path
    html = Path("estructo/bim/viewer/viewer.html").read_text(encoding="utf-8")
    assert "mostrarFichaCoord" in html and "Classe IFC" in html and "BASE_CO=1<<23" in html
    assert "idNoPixel(x,y,true)" in html and "<h4>Geometria</h4>" in html and "Medidas do IFC" in html          # o toque passa os IFC; medir (capturar) continua só na estrutura
    assert "const k=idNoPixel(x,y);if(k<0||k>=pecas.length)return null" in html


IFC_COM_TIPO = IFC_PAREDE_MM.replace("ENDSEC;\nEND-ISO", """#90=IFCWALLTYPE('2hSrX7Lu5BqfQq2V0Tq1aX',$,'Alvenaria 14',$,$,$,$,$,$,.STANDARD.);
#91=IFCRELDEFINESBYTYPE('3hSrX7Lu5BqfQq2V0Tq1aX',$,$,$,(#18),#90);
ENDSEC;\nEND-ISO""", 1)


def test_leitura_traz_o_tipo_do_elemento(tmp_path):
    """Oráculo: o IFC de teste com um IFCWALLTYPE «Alvenaria 14» ligado à parede por IFCRELDEFINESBYTYPE."""
    from estructo.bim.leitura_ifc import ler_ifc
    assert IFC_COM_TIPO != IFC_PAREDE_MM
    arq = tmp_path / "ARQ-tipo.ifc"
    arq.write_text(IFC_COM_TIPO, encoding="ascii")
    m = ler_ifc(str(arq))[0]
    assert (m.classe, m.nome, m.tipo, m.classe_tipo) == ("IfcWall", "Parede 1", "Alvenaria 14", "IfcWallType")


def _caixa(lx, ly, lz, ang_graus=0.0, origem=(0.0, 0.0, 0.0)):
    """Caixa fechada (8 vértices, 12 triângulos com as normais para fora), girada em torno de z."""
    import math
    c, s_ = math.cos(math.radians(ang_graus)), math.sin(math.radians(ang_graus))
    v = np.array([(x, y, z) for z in (0, lz) for y in (0, ly) for x in (0, lx)], float)
    v = np.column_stack([c * v[:, 0] - s_ * v[:, 1], s_ * v[:, 0] + c * v[:, 1], v[:, 2]]) + np.array(origem)
    t = np.array([(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
                  (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)])
    return v, t


def test_geometria_da_malha_caixa_girada():
    """Oráculo: viga 6,00 × 0,14 × 0,35 m girada 30° em planta, base na cota 2,65: planta 6,00 × 0,14 (o retângulo
    mínimo acha os lados mesmo fora dos eixos; a caixa nos eixos daria 6·cos30 + 0,14·sin30 = 5,266), altura 0,35,
    volume 6 × 0,14 × 0,35 = 0,294 m³, base 2,65 e topo 3,00."""
    from estructo.bim.viewer.coordenacao import geometria_da_malha
    v, t = _caixa(6.0, 0.14, 0.35, 30.0, (5.0, 2.0, 2.65))
    assert geometria_da_malha(v, t) == pytest.approx([6.0, 0.14, 0.35, 0.294, 2.65, 3.0], abs=1e-6)
    # sem a tampa de cima (2 triângulos a menos) a malha fica aberta: volume None, o resto igual
    g = geometria_da_malha(v, t[[0, 1, 4, 5, 6, 7, 8, 9, 10, 11]])
    assert g[3] is None and g[:3] == pytest.approx([6.0, 0.14, 0.35], abs=1e-6)
    # vértices repetidos por face (como sai do IfcOpenShell) continuam fechando depois de soldar
    vs = v[t.reshape(-1)]
    assert geometria_da_malha(vs, np.arange(len(vs)).reshape(-1, 3))[3] == pytest.approx(0.294, abs=1e-6)


IFC_COM_MEDIDAS = IFC_PAREDE_MM.replace("ENDSEC;\nEND-ISO", """#90=IFCPROPERTYSINGLEVALUE('Espessura',$,IFCLENGTHMEASURE(140.),$);
#91=IFCPROPERTYSINGLEVALUE('Di\\X2\\00E2\\X0\\metro',$,IFCTEXT('\\X2\\00F8\\X0\\1"'),$);
#92=IFCPROPERTYSINGLEVALUE('Rede',$,IFCTEXT('Alimenta\\X2\\00E7\\X0\\\\X2\\00E3\\X0\\o'),$);
#93=IFCPROPERTYSINGLEVALUE('PVC - Tubos - 32 mm',$,IFCLENGTHMEASURE(500.),$);
#94=IFCPROPERTYSET('4hSrX7Lu5BqfQq2V0Tq1aX',$,'Builder',$,(#90,#91,#92,#93));
#95=IFCRELDEFINESBYPROPERTIES('5hSrX7Lu5BqfQq2V0Tq1aX',$,$,$,(#18),#94);
#96=IFCPROPERTYSINGLEVALUE('Width',$,IFCPOSITIVELENGTHMEASURE(140.),$);
#97=IFCPROPERTYSET('6hSrX7Lu5BqfQq2V0Tq1aX',$,'Pset_WallCommon',$,(#96));
#98=IFCRELDEFINESBYPROPERTIES('7hSrX7Lu5BqfQq2V0Tq1aX',$,$,$,(#18),#97);
#99=IFCQUANTITYAREA('NetSideArea',$,$,6000000.,$);
#100=IFCELEMENTQUANTITY('8hSrX7Lu5BqfQq2V0Tq1aX',$,'Qto_WallBaseQuantities',$,$,(#99));
#101=IFCRELDEFINESBYPROPERTIES('9hSrX7Lu5BqfQq2V0Tq1aX',$,$,$,(#18),#100);
ENDSEC;\nEND-ISO""", 1)


def test_medidas_do_ifc_na_unidade_do_arquivo(tmp_path):
    """Oráculo: arquivo em mm. Espessura 140 mm → 0,14 m; Diâmetro em texto («ø1"») fica como texto; Rede (texto que
    não é medida) e o item de lista de materiais («PVC - Tubos - 32 mm») ficam fora; Width 140 mm do Pset_WallCommon
    repete a Espessura e fica fora; área 6 000 000 mm² → 6 m² (quantidade Qto; o arquivo não declara unidade de área,
    e ela vai pela do comprimento). Texto com acento em STEP: \\X2\\00E2\\X0\\ = «â», \\X2\\00F8\\X0\\ = «ø»."""
    from estructo.bim.leitura_ifc import ler_ifc, medidas_do_ifc
    assert IFC_COM_MEDIDAS != IFC_PAREDE_MM
    arq = tmp_path / "ARQ-medidas.ifc"
    arq.write_text(IFC_COM_MEDIDAS, encoding="ascii")
    m = ler_ifc(str(arq))[0]
    med = medidas_do_ifc(str(arq), [m.guid])[m.guid]
    assert med == [("Espessura", "c", pytest.approx(0.14)), ("Diâmetro", "t", 'ø1"'),
                   ("NetSideArea", "a", pytest.approx(6.0))]
