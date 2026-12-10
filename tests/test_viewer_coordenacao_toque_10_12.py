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
    assert _el(c) == {"classes": ["IfcWall"], "n": [12], "c": [0], "nome": ["Parede 1"], "tipos": [], "t": [-1]}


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
    assert el == {"classes": ["IfcWall", "IfcFlowSegment"], "n": [1, 1, 1], "c": [0, 0, 1], "nome": ["a", "b", ""],
                  "tipos": [["Tubos PVC", "IfcPipeSegmentType"]], "t": [-1, -1, 0]}
    assert sum(el["n"]) == c["nt"] and c["elementos"] >= len(el["n"])   # o viewer reserva `elementos` ids por camada


def test_viewer_tem_a_ficha_do_elemento_do_ifc():
    from pathlib import Path
    html = Path("estructo/bim/viewer/viewer.html").read_text(encoding="utf-8")
    assert "mostrarFichaCoord" in html and "Classe IFC" in html and "BASE_CO=1<<23" in html
    assert "idNoPixel(x,y,true)" in html          # o toque passa os IFC; medir (capturar) continua só na estrutura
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
