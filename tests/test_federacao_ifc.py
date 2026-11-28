"""Federação BIM (28/11/2026): origem da arquitetura na importação e interferências estrutura × instalações.

Oráculos à mão.
- Origem: arquitetura com IfcMapConversion E = 1000, N = 2000, rotação 0; projeto com origem compartilhada (1010,
  2005), rotação 0 → ponto (12, 7, 0) da arquitetura = (1012, 2007) no compartilhado = (2, 2, 0) no projeto. Com o
  projeto girado 90° na mesma origem (1000, 2000): (12, 7) → R(−90°)·(12, 7) = (7, −12).
- Interferência: viga 0,2 × 0,5 m de x = 0 a 4 (y de 0 a 0,2, z de 2,5 a 3,0). Tubo (caixa 0,1 × 0,1) de y = −1 a 1
  em x = 2, z = 2,7 a 2,8: atravessa a viga, ponto médio em (2, 0,1, 2,75), profundidade 0,1 (a meia largura menos 0;
  o centro da viga está a 0,1 das faces laterais). Tubo ao lado (x = 5) e tubo encostado por baixo (z de 2,4 a 2,5,
  toque na face) não interferem.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

from estructo.bim.exportar_ifc import Georreferencia, exportar_ifc  # noqa: E402
from estructo.bim.interferencias import interferencias  # noqa: E402
from estructo.bim.leitura_ifc import MalhaIFC, conversao_do_arquivo, ler_ifc, para_o_projeto  # noqa: E402
from estructo.geometria.solidos import Prisma  # noqa: E402


def _caixa(nome, x0, y0, z0, x1, y1, z1, classe="IfcPipeSegment"):
    v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float)
    t = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
                  (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    return MalhaIFC(classe, nome, "g-" + nome, v, t)


def test_conversao_lida_e_aplicada(tmp_path):
    caminho = tmp_path / "arq.ifc"
    p = Prisma("P1:t:1", "P1", "Pilar", "t", 1, ((12, 7), (12.2, 7), (12.2, 7.2), (12, 7.2)), z0=0.0, z1=3.0)
    exportar_ifc([p], caminho, georreferencia=Georreferencia(1000.0, 2000.0, 0.0, 0.0))
    origem = conversao_do_arquivo(str(caminho))
    assert (origem.origem_x, origem.origem_y, origem.rotacao) == pytest.approx((1000.0, 2000.0, 0.0))
    m = ler_ifc(str(caminho), destino=Georreferencia(1010.0, 2005.0, 0.0, 0.0))[0]
    assert m.vertices.min(axis=0) == pytest.approx((2.0, 2.0, 0.0), abs=1e-6)
    sem = ler_ifc(str(caminho))[0]
    assert sem.vertices.min(axis=0) == pytest.approx((12.0, 7.0, 0.0), abs=1e-6)


def test_rotacao_do_projeto():
    m = MalhaIFC("IfcWall", "w", "g", np.array([(12.0, 7.0, 1.0)]), np.zeros((0, 3), int))
    r = para_o_projeto(m, Georreferencia(1000.0, 2000.0, 0.0, 0.0), Georreferencia(1000.0, 2000.0, math.pi / 2, 0.0))
    assert r.vertices[0] == pytest.approx((7.0, -12.0, 1.0))


def test_tubo_atravessando_a_viga():
    viga = Prisma("V1:t:1", "V1", "Viga", "t", 1, ((0, 0), (4, 0), (4, 0.2), (0, 0.2)), z0=2.5, z1=3.0)
    tubos = [_caixa("cruza", 1.95, -1, 2.7, 2.05, 1, 2.8), _caixa("lado", 4.95, -1, 2.7, 5.05, 1, 2.8),
             _caixa("encosta", 1.95, -1, 2.4, 2.05, 1, 2.5)]
    r = interferencias([viga], tubos)
    assert [i.ifc_nome for i in r] == ["cruza"]
    assert r[0].ponto[0] == pytest.approx(2.0, abs=0.01) and r[0].ponto[2] == pytest.approx(2.75, abs=0.01)
    assert r[0].ponto[1] == pytest.approx(0.1, abs=0.02) and r[0].profundidade == pytest.approx(0.1, abs=0.01)
