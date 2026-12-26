"""D-3856: duas linhas perpendiculares da malha entram pelo mesmo nó da face de um pilar girado; a mola é a da que corta mais.

Caso: a laje de 4 × 2,5 m, malha de 0,50, e um pilar 19 × 40 a 0,4747 rad posto para o cruzamento (2,0; 1,0) da malha cair na face
comprida, a 3,3 cm da quina, como o P7 da OBRA-6. Oráculos à mão, nas coordenadas do pilar (u ao longo de 19, v de 40):
- o cruzamento fica em u = 0,095 e v = 0,1667. A linha vertical desce com (−sen, −cos) e sai na face oposta, u = −0,095:
  d = 0,19/sen 0,4747 = 0,4157 m; a horizontal entra para a esquerda com (−cos, +sen) e sai na ponta, v = 0,20:
  d = 0,0333/sen 0,4747 = 0,073 m. Vale a vertical, limitada a 1,5·h = 0,18 m;
- a mola está a d/2 da face, só na vertical: k(UZ,RX) = −k_z·d/2 e k(UZ,RY) = 0. No FOR0005M.GRE do TQS V25 a mola do P7 fica no nó
  0,206 abaixo da face (d = 0,412) e k_z é 1,93 vez a do nó de d = 0,214 com a mesma largura (0,412/0,214 = 1,93)."""
from __future__ import annotations

import math

import pytest

from estructo.modelo import elementos as el

from test_grelha_pavimento import _caso, _gerar, _pilar

ANGULO = 0.4747


def test_mola_da_linha_que_corta_mais_o_pilar_girado():
    proj, ed, cob, _laje = _caso(espacamento=0.50)
    u, v = 0.095, 0.1667
    c, s = math.cos(ANGULO), math.sin(ANGULO)
    pavs = ed.pavimentos
    _pilar(ed, "PG", 2.0, 1.0, pavs[0], pavs[0], b=0.19, h=0.40)
    pg = ed.pilares[-1]
    _girar(pg, 2.0 - (u * c - v * s), 1.0 - (u * s + v * c))
    cob.vigas.append(el.Viga("V5", b=0.12, h=0.50, pontos=[(4.0, pg.y), (pg.x, pg.y)]))      # com viga, a laje tem G11 próprio
    g = _gerar(proj, ed, cob)
    codigos = {d.codigo for d in g.diagnosticos}
    assert "K3-G11-SEM-REGRA" not in codigos and "K3-G11-QUINA" in codigos
    (vin,) = [x for x in g.vinculos if x.origem[0].elemento_id == pg.id
              and (round(g.no(x.no).x, 3), round(g.no(x.no).y, 3)) == (2.0, 1.0)]
    k = {(a, b): kk for a, b, kk in vin.mola_regra.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(0.50 * 0.18 / 3.0 / 4.0, rel=1e-9)       # b·d/L/div_z
    assert k[("UZ", "RX")] == pytest.approx(-0.09 * k[("UZ", "UZ")], rel=1e-6)
    assert abs(k.get(("UZ", "RY"), 0.0)) <= 1e-12


def _girar(pilar, x, y):
    pilar.x, pilar.y, pilar.angulo = x, y, ANGULO
