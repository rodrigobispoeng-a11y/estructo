"""BOT.3 (D-1424, Botanique 01-TOPO-FUND1): viga larga cujo eixo passa na fresta entre dois pilares e termina além deles.

Na obra, a V12 de 125 cm corre na fresta de 3 cm entre o P505 e o P506 e termina 5 cm adiante. A regra da «ponta
encostada na face» (distância até b/2) dava aos dois pilares o apoio no mesmo ponto, a ponta; o segundo nó ficava sem
barra (K3-NO-SOLTO) e a grelha era recusada. No LDF do TQS a V12 apoia no P505 e no P506 em nós próprios do eixo (nós 9 e
10) e a ponta fica livre.

Oráculo (geometria à mão): V1 de 1,25 × 0,50 m com o eixo em y = 0, do P1 (0; 0) até x = 4,20, com vértices em x = 3,90 e
4,00. P2 de 0,30 (x) × 0,60 (y) com centro em (4,00; 0,315): faces y = 0,015 e x = 3,85..4,15; P3 simétrico, centro em
(4,00; −0,315). A fresta tem 3 cm e o eixo passa no meio. Ponta (4,20; 0) a √(0,05² + 0,015²) = 0,052 m dos dois,
menos que b/2 = 0,625: os dois apoiam a ponta pela face.
- P2 (primeiro na ordem dos nomes): vértice livre mais perto da projeção do centro (x = 4,00) entre os vértices a até b/2 dele:
  x = 4,00.
- P3: 4,00 já usado; dos livres (3,90 a 0,10 e 4,20 a 0,20 da projeção), x = 3,90.
- A ponta x = 4,20 fica livre (como o nó 11 «B» do TQS); todo nó tem barra; apoios P1, P2 e P3.
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar


def _modelo():
    ed = Edificio("Fresta", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 4.00, 0.315, fund, fund, b=0.30, h=0.60)
    _pilar(ed, "P3", 4.00, -0.315, fund, fund, b=0.30, h=0.60)
    cob.vigas.append(el.Viga("V1", b=1.25, h=0.50, pontos=[(0.0, 0.0), (3.90, 0.0), (4.00, 0.0), (4.20, 0.0)]))
    return proj, ed, cob


def test_cada_pilar_apoia_num_vertice_proprio():
    proj, ed, cob = _modelo()
    g = grelha.gerar(proj, ed, cob.id, 1)
    assert not g.erros, [(d.codigo, d.mensagem) for d in g.erros]
    nomes = {p.id: p.nome for p in ed.pilares}
    onde = {nomes[o.elemento_id]: (g.no(v.no).x, g.no(v.no).y) for v in g.vinculos for o in v.origem
            if o.elemento_id in nomes}
    assert onde["P2"] == pytest.approx((4.00, 0.0), abs=1e-6)
    assert onde["P3"] == pytest.approx((3.90, 0.0), abs=1e-6)
    usados = {n for b in g.barras for n in (b.no_i, b.no_j)}
    assert all(n.id in usados for n in g.nos)
    ponta = next(n for n in g.nos if abs(n.x - 4.20) < 1e-6 and abs(n.y) < 1e-6)
    assert not any(v.no == ponta.id for v in g.vinculos)
