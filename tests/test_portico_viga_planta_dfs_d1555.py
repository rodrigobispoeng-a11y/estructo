"""D-1555 (10/12/2026): no pórtico, a barra da viga fica na cota da planta com ou sem DFS, como o TQS.

Oráculo: o pórtico do TQS V26 da OBRA-9 (ESPACIAL/FOR0001.POR, pasta privada), lido barra a barra. Na Superior (planta
4,08), a V205 tem DFS −10 cm no trecho junto ao P12 e a V210 tem DFS 15 cm. Os nós das duas ficam na planta (347 e 291
a z = 4,08). Das 234 barras com offset, só 3 têm componente vertical, todas do nó 304 (topo do P102 rebaixado pelo «DFT
25», a 3,83): +0,25 até a planta. Nenhum offset vertical vem do DFS de viga.

Medido no Estructo (OBRA-9, Modelo IV, soma PP + Permanente + Variável): com a barra da V205 10 cm acima do nó do P12,
a viga recebia 84 kN de compressão e 70 kN de cortante horizontal só com carga vertical (efeito de arco do braço
vertical), e o P12 girava em y −0,76 mrad (TQS-IV, caso VTN: +0,60). Na planta: +0,64 mrad.

Caso: o da D-798 (V1 20/50 de (0; 0) a (9; 0) sobre P1, P2 e P3, trecho 2 de 20/30 com DFS 0,20; planta a 3,00).
Esperado: o trecho 2 na planta (barra no meio da altura, 3,00 − 0,15), não 0,20 abaixo; com o critério
`portico_vigas_com_dfs` = 1 volta a descer o DFS."""
import pytest

from estructo.modelo import Criterio
from test_d798_desnivel_por_trecho import _caso_portico, _z_das_barras


def test_barra_da_viga_na_planta_sem_o_dfs():
    proj, ed, _t, v = _caso_portico(0.20)
    z = _z_das_barras(proj, ed, v)
    assert z[(0.0, 5.0)] == {round(3.0 - 0.25, 6)}
    assert z[(5.0, 9.0)] == {round(3.0 - 0.15, 6)}


def test_criterio_volta_a_descer_o_dfs():
    proj, ed, _t, v = _caso_portico(0.20)
    proj.criterios.append(Criterio("portico_vigas_com_dfs", 1.0, "edifício", ed.id))
    z = _z_das_barras(proj, ed, v)
    assert z[(5.0, 9.0)] == {round(3.0 - 0.20 - 0.15, 6)}


def test_catalogo_padrao_como_o_tqs():
    from estructo.criterios.catalogo.analise import CRITERIOS
    d = next(x for x in CRITERIOS if x.chave == "portico_vigas_com_dfs")
    assert d.padrao == pytest.approx(0.0)
