"""D-2047 (OBRA-10 e OBRA-9, FOR0001.POR do TQS V22 em Modelo VI): a laje com o topo fora do topo da viga não dá mesa
colaborante desse lado, mesmo encostando nela. Na Cobertura da OBRA-10 as platibandas 10 × 45 com o topo 12 cm acima
da maciça de 15 cm saem retangulares (223 barras); na Superior da OBRA-9, a V201 ao lado da maciça rebaixada 15 cm
também. É a regra da D-1856 (OBRA-8, RELGER.LST), já na main: critério `portico_mesa_laje_com_desnivel`, padrão 0 (1 = regra da
S.3c: mesa enquanto o desnível for menor que a espessura). Este teste confere a regra nos casos da OBRA-10/OBRA-9.

Conta à mão (viga 15 × 50 de 5 m do `_portico_simples`, NBR 6118:2023 14.6.2.2; maciça de 12 cm do lado +y até
y = 3): b3 = min(0,1·5,0; 2,925) = 0,50. Sem mesa: A = 0,15·0,50 = 0,075 m². Com mesa: A = 0,075 + 0,50·0,12 = 0,135.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_portico_espacial import _portico_simples, _secao


def _area(rebaixo=0.0, dfs=0.0, criterio=None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    v1.dfs = dfs
    ed.pavimentos[1].lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                                          espessura=0.12, rebaixo=rebaixo))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_laje_com_desnivel", criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv).area, s


def test_sem_desnivel_tem_mesa():
    assert _area()[0] == pytest.approx(0.135, rel=1e-12)


@pytest.mark.parametrize("rebaixo, dfs", [(0.03, 0.0), (0.0, -0.06)])
def test_desnivel_menor_que_a_espessura_tira_a_mesa(rebaixo, dfs):
    area, s = _area(rebaixo, dfs)
    assert area == pytest.approx(0.075, rel=1e-12)
    assert "K2-MESA-DESNIVEL" in {d.codigo for d in s.diagnosticos}


@pytest.mark.parametrize("rebaixo, dfs", [(0.03, 0.0), (0.0, -0.06)])
def test_criterio_um_mantem_a_mesa(rebaixo, dfs):
    assert _area(rebaixo, dfs, 1.0)[0] == pytest.approx(0.135, rel=1e-12)
