"""D-3898 (VI.11j4): o pilar com o topo abaixo do nível da planta (`desnivel_topo`, o «DFS» do pilar no TQS) leva o peso próprio no pórtico.

A barra do último lance vai até o nível da planta. Com o meio dela acima do topo rebaixado, o lance ficava sem carga nenhuma: na OBRA-6,
dez pilares do Ático (lance de 2,20 m, rebaixo de 1,70 m), 40 kN, que o FOR0001.POR do TQS tem.

Caso à mão: pórtico de um vão com pilares 40 × 20 e o piso a 3 m; a viga e os topos dos pilares rebaixados juntos. O topo que só acompanha
a viga não desce o nó: a barra vai de 0 a 3 m e pesa, de nó a nó como no TQS (D-2330), 25 · 0,40 · 0,20 · 3,00 = 6,00 kN. Com rebaixo de
1,70 m o topo do concreto fica a 1,30 m, abaixo do meio da barra (1,50); com 0,50 m, acima."""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico

from test_portico_espacial import _portico_simples


@pytest.mark.parametrize("rebaixo", [0.0, 0.50, 1.70])
def test_pilar_rebaixado_com_a_viga_leva_o_peso(rebaixo):
    proj, ed, p1, p2, v1 = _portico_simples()
    p1.desnivel_topo = p2.desnivel_topo = v1.dfs = rebaixo
    s = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    geo = cg._Geometria(s)
    for p in (p1, p2):
        peso = sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in s.cargas if c.caso == "PP" and c.origem[0].elemento_id == p.id)
        assert peso == pytest.approx(6.0, rel=1e-6)
