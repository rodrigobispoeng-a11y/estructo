"""Vista 3D do pilar com a emenda engarrafada (pedido do Eng. Rodrigo, 05/12/2026: o 3D mostrava armadura contínua no
nível; a barra de baixo faz um pequeno desvio e as de cima ficam nos vértices do estribo).

Oráculo à mão: o mesmo do P.4f (`test_colisao_engarrafamento`, D-389), agora aplicado sem o usuário aceitar. P39 de
`test_pilar_desenho` (30 × 14, 4 φ10 CA-50, estribo φ5 CA-60, lances TER 0–3,35, COB1 3,35–6,50, COB2 6,50–8,40):
- canto (0,114268; 0,034268); afastamento (10 + 10)/2 = 10 mm; desvio 1:6 → 60 mm de comprimento; raio de dobra no
  eixo 30 mm, θ = atan(1/6), 30·tg(θ/2) = 2,483 mm → o desvio termina ⌈10 + 2,483⌉ = 13 mm antes da N3 (3,337) e começa
  em 3,277; para dentro na bissetriz (−1; −1)/√2, 10 mm: (0,107197; 0,027197) até o topo da N1 (3,75);
- as N3 começam no nível (3,35) no canto do estribo (0,114268; 0,034268), sem desvio;
- nenhum conflito grave; as 8 emendas (N1 × N3 e N3 × N4) ficam como contato declarado.
"""
import math

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from test_pilar_desenho import _doc

D = 0.0075 - 0.0025 / math.sqrt(2.0) - 0.005
XC, YC = 0.115 - D, 0.035 - D


def test_p39_emenda_engarrafada_a_mao():
    col = co.do_documento(_doc()[2], realista=False)
    b = {x.id: x for x in col.barras}
    n1 = next(x for x in b.values() if x.id.startswith("N1#") and x.pontos[1][0] > 0 and x.pontos[1][1] > 0)
    w = (-1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0))
    g = 0.20 / math.sqrt(2.0)
    esperado = [(XC + g, YC + g, -0.35), (XC, YC, -0.35), (XC, YC, 3.277),
                (XC + 0.010 * w[0], YC + 0.010 * w[1], 3.337), (XC + 0.010 * w[0], YC + 0.010 * w[1], 3.75)]
    assert [c for q in n1.pontos for c in q] == pytest.approx([c for q in esperado for c in q], abs=1e-9)
    n3 = sorted((x.pontos[0][0], x.pontos[0][1], x.pontos[0][2]) for x in b.values() if x.id.startswith("N3#"))
    assert [c for q in n3 for c in q] == pytest.approx(
        [c for q in [(-XC, -YC, 3.35), (-XC, YC, 3.35), (XC, -YC, 3.35), (XC, YC, 3.35)] for c in q])


def test_sem_conflito_grave_e_emendas_como_contato():
    col = co.do_documento(_doc()[2])
    assert [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"] == []
    pares = {tuple(sorted(i.split("#")[0] for i in c)) for c in col.contatos
             if all(i.split("#")[0] in ("N1", "N3", "N4") for i in c)}
    assert pares == {("N1", "N3"), ("N3", "N4")}
    n = sum(1 for c in col.contatos if all(i.split("#")[0] in ("N1", "N3", "N4") for i in c))
    assert n == 8
