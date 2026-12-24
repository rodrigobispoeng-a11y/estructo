"""D-1761 (OBRA-14, Térreo e Cobertura: V701/V702 entre o P19 e o P20): a ponta da viga fica fora dos dois pilares
justapostos, encostada pela face nos dois (distância até b/2), e o eixo não tem vértice livre para o segundo. A regra da
D-1424 punha o segundo apoio na própria ponta, num nó sem barra (K3-NO-SOLTO), e a grelha inteira era recusada.

Oráculo (geometria à mão): V1 de 0,50 × 0,50 m, eixo em y = 0 de (0; 0) a (4,00; 0), só dois vértices. P2 de 0,40 (x) ×
0,14 (y) com centro em (4,00; −0,18): faces x 3,80..4,20 e y −0,25..−0,11; a ponta (4,00; 0) fica a 0,11 m dele. P3 de
0,14 × 0,40 com centro em (4,28; −0,20): faces x 4,21..4,35; a ponta fica a √(0,21² + 0²) = 0,21 m dele. Os dois a menos
de b/2 = 0,25. A ponta é apoiada só pelo mais perto (P2); o P3 não ganha um segundo nó no mesmo ponto."""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar


def test_ponta_entre_pilares_justapostos_apoia_so_no_mais_perto():
    ed = Edificio("Justapostos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 4.00, -0.18, fund, fund, b=0.40, h=0.14)
    _pilar(ed, "P3", 4.28, -0.20, fund, fund, b=0.14, h=0.40)
    cob.vigas.append(el.Viga("V1", b=0.50, h=0.50, pontos=[(0.0, 0.0), (4.00, 0.0)]))
    g = grelha.gerar(proj, ed, cob.id, 1)
    assert not g.erros, [(d.codigo, d.mensagem) for d in g.erros]
    nomes = {p.id: p.nome for p in ed.pilares}
    onde = {nomes[o.elemento_id]: (g.no(v.no).x, g.no(v.no).y) for v in g.vinculos for o in v.origem
            if o.elemento_id in nomes}
    assert onde["P2"] == pytest.approx((4.00, 0.0), abs=1e-6)
    assert "P3" not in onde
    usados = {n for b in g.barras for n in (b.no_i, b.no_j)}
    assert all(n.id in usados for n in g.nos)
