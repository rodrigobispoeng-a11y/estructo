"""D-4289: duas linhas perpendiculares da malha chegam ao pilar girado pelo mesmo nó da face, com cordas parecidas.

Laje maciça de 12 cm com viga na borda x = 4,0 e o P9, 20 × 40 a 0,4 rad, com o centro a 22 cm do eixo dela. Oráculos à mão, nas coordenadas do pilar
(u ao longo de 20, v de 40; c = cos 0,4 = 0,92106, s = sen 0,4 = 0,38942): a linha horizontal corta as duas faces compridas e tem corda
0,20/c = 0,21714, limitada a 1,5·h = 0,18; a vertical entra pela face comprida e sai pela curta. L = 3,0 m e divisores 4 e 4."""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Criterio

from test_grelha_pavimento import _caso, _gerar, _pilar

C, S = math.cos(0.4), math.sin(0.4)


def _p9(modelo, y, origem, malha, x=3.78, b=0.20, h=0.40, angulo=0.4):
    proj, ed, cob, _laje = _caso(espacamento=malha)
    ed.modelo_estrutural = modelo
    fund = ed.pavimentos[0]
    _pilar(ed, "P9", x, y, fund, fund, b=b, h=h)
    p = ed.pilares[-1]
    p.angulo = angulo
    proj.criterios += [Criterio(f"grelha_origem_{e}", v, "edifício", ed.id) for e, v in zip("xy", origem)]
    g = _gerar(proj, ed, cob)
    codigos = {d.codigo for d in g.diagnosticos}
    assert g.erros == [] and "K3-G11-SEM-REGRA" not in codigos
    nos = {n.id: (n.x, n.y) for n in g.nos}
    molas = {nos[v.no]: v.mola_regra for v in g.vinculos if v.origem[0].elemento_id == p.id and v.mola_regra is not None
             and v.mola_regra.regra.startswith("G11:")}
    elos = [(nos[b.no_i], nos[b.no_j]) for b in g.barras if b.tipo == "elo_rigido"]
    return molas, elos, codigos


def _mola(molas, x, y):
    (m,) = [m for q, m in molas.items() if math.dist(q, (x, y)) < 5e-3]
    return m


def test_as_duas_param_na_face_e_cada_uma_tem_a_sua_mola():
    """Modelo IV, cruzamento (Δx; Δy) na face comprida da direita (u = Δx·c + Δy·s = 0,10), Δy = 0,0073 acima do centro: Δx = (0,10 − 0,0073·s)/c = 0,1055.
    A vertical desce até a face curta de baixo, v = −Δx·s + Δy·c = −0,20: Δy = (−0,20 + 0,1055·s)/c = −0,1725, corda 0,1798 (menor que 0,18, sem limite), e a mola
    dela fica no nó dessa face, ligado por elo rígido. A horizontal fica com a do cruzamento, e a face da esquerda com a sua (o limite agiu)."""
    molas, elos, codigos = _p9("IV", 0.5693, (0.1355, 0.0774), 0.25)
    assert "K3-G11-DUAS-LINHAS" in codigos
    dy = 0.57656 - 0.5693
    dx = (0.10 - dy * S) / C
    x, embaixo = 3.78 + dx, 0.5693 + (-0.20 + dx * S) / C
    corda = 0.57656 - embaixo
    assert corda == pytest.approx(0.1798, abs=3e-4)
    assert len(molas) == 3
    horizontal, vertical = _mola(molas, x, 0.57656), _mola(molas, x, embaixo)
    k = {(i, j): v for i, j, v in horizontal.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(0.25 * 0.18 / 3.0 / 4.0, rel=1e-6)
    assert k[("UZ", "RY")] == pytest.approx(0.09 * k[("UZ", "UZ")], rel=1e-6)       # o meio do trecho fica em −x
    k = {(i, j): v for i, j, v in vertical.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(0.25 * corda / 3.0 / 4.0, rel=2e-3)
    assert k[("UZ", "RX")] == pytest.approx(corda / 2 * k[("UZ", "UZ")], rel=2e-3)  # em +y
    assert any(math.dist(min(e, key=lambda q: q[1]), (x, embaixo)) < 5e-3 and math.dist(max(e, key=lambda q: q[1]), (x, 0.57656)) < 5e-3
               for e in elos)


def test_a_linha_que_atravessa_nao_ganha_mola():
    """Modelo VI: a vertical atravessa o pilar e se liga ao centro dele (D-2125); a horizontal para na face, porque a viga da borda está logo além.
    O nó fica com uma mola só, a da horizontal: b = 0,35, d = 0,18, em +x."""
    molas, elos, codigos = _p9("VI", 1.0906, (0.2205, 0.2761), 0.35)
    assert "K3-G11-DUAS-LINHAS" not in codigos
    ((no, m),) = molas.items()
    k = {(i, j): v for i, j, v in m.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(0.35 * 0.18 / 3.0 / 4.0, rel=1e-6)
    assert k[("UZ", "RY")] == pytest.approx(-0.09 * k[("UZ", "UZ")], rel=1e-6)
    assert abs(k.get(("UZ", "RX"), 0.0)) < 1e-12
    assert any(no in e and any(math.dist(q, (3.78, 1.0906)) < 1e-3 for q in e) for e in elos)


def test_as_duas_molas_somadas_no_mesmo_no():
    """Pilar 30 × 30 a 0,4 rad, Modelo IV: o cruzamento cai na face de cima à direita (3,8918; 1,3623) e as duas cordas passam de 0,18, então cada
    face tem a sua mola e o nó soma as duas, com o meio de uma em −x e o da outra em −y. b = 0,25, d = 0,18, kz = b·d/3/4;
    giro em cada eixo: (d·b³ + b·d³)/12/3 da torção de uma com a flexão da outra, mais kz·0,09²; sem acoplamento entre os dois."""
    molas, _elos, codigos = _p9("IV", 1.2415388983837041, (3.891809011868302, 1.362275585082544), 0.25, b=0.30, h=0.30)
    assert "K3-G11-DUAS-LINHAS" in codigos
    m = _mola(molas, 3.8918, 1.3623)
    k = {(i, j): v for i, j, v in m.coeficientes}
    b, d = 0.25, 0.18
    kz = b * d / 3.0 / 4.0
    giro = (d * b ** 3 + b * d ** 3) / 12.0 / 3.0 + kz * 0.09 ** 2
    assert k[("UZ", "UZ")] == pytest.approx(2 * kz, rel=1e-6)
    assert k[("UZ", "RX")] == pytest.approx(-0.09 * kz, rel=1e-6) and k[("UZ", "RY")] == pytest.approx(0.09 * kz, rel=1e-6)
    assert k[("RX", "RX")] == pytest.approx(giro, rel=1e-6) and k[("RY", "RY")] == pytest.approx(giro, rel=1e-6)
    assert abs(k.get(("RX", "RY"), 0.0)) < 1e-12
    assert len(m.medidas_g11) == 2                        # no Modelo VI cada parte tem a sua ligação (D-3875)


@pytest.mark.parametrize("modelo, malha, angulo, x, y, origem", [
    ("VI", 0.35, 1.0, 3.78, 1.0502661049396216, (3.518722286864594, 1.1979152400086779)),
    ("IV", 0.50, 0.6, 3.694901578314848, 1.8147108549730007, (3.6687881152884567, 2.0307268025180085))])
def test_as_duas_atravessam_e_o_no_fica_sem_mola(modelo, malha, angulo, x, y, origem):
    """Pilar 20 × 60 com o cruzamento na face e as duas linhas dentro dele: o nó se liga ao centro pelo elo rígido, sem mola G11 na face."""
    molas, elos, _codigos = _p9(modelo, y, origem, malha, x=x, h=0.60, angulo=angulo)
    assert not [q for q in molas if math.dist(q, origem) < 0.01]
    assert any(min(math.dist(q, origem) for q in e) < 0.01 and min(math.dist(q, (x, y)) for q in e) < 1e-3 for e in elos)
