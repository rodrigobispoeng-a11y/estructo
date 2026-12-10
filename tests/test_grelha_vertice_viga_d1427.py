"""D-1427 (BOT.3, OBRA-7 V802/V901 na 06-LAZER): linha de laje que chega a uma viga poligonal a poucos milímetros de
um vértice do eixo.

Caso à mão: viga V4 com um vértice em (3,02; 1,05) entre (3; 0) e (3; 2,4), lajes maciças L1 (x de 0 a 3) e L2 (x de 3
a 6) com malha de 0,351 m e origem 0 (linhas y = 0,351·k). A linha y = 1,053 corta o eixo da V4 a cerca de 3 mm (ao
longo do eixo) do vértice de y = 1,05, que é nó da viga. Sem a regra a V4 ganha uma barra de ~3 mm, rígida ao lado das de
35 cm (na obra a grelha carregada ficou quase singular). Hipótese D-1427: os vértices do eixo valem como estações do
D-1224 e a linha a menos de 5 mm usa o nó do vértice.
"""
import math

import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")


def _caso():
    ed = Edificio("Vértice", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.351, "edifício", ed.id))
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 2.4), (6.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.02, 1.05), (3.0, 2.4)]),
                      ("V5", [(6.0, 0.0), (6.0, 2.4)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)],
                             espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4)],
                             espessura=0.12))
    return proj, ed, cob


def test_linha_de_laje_a_3_mm_do_vertice_usa_o_no_do_vertice():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    comprimentos = [math.dist((s.no(b.no_i).x, s.no(b.no_i).y), (s.no(b.no_j).x, s.no(b.no_j).y))
                    for b in s.barras_de(v4.id)]
    assert comprimentos and min(comprimentos) > 0.005
    # o vértice (3,02; 1,05) é nó da V4 e recebe as linhas y = 1,053 das duas lajes
    vertice = [n for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)
               if math.dist((s.no(n).x, s.no(n).y), (3.02, 1.05)) < 1e-6]
    assert vertice
    lajes_no_vertice = {b.id for b in s.barras if b.tipo == "grelha_laje" and vertice[0] in (b.no_i, b.no_j)}
    assert len(lajes_no_vertice) >= 2
