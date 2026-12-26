"""VI.11z14 (D-2338, 16/12/2026): a mola G11 da faixa maciça de borda da nervurada usa o b da própria seção, como o
FOR*M.GRE do TQS V26, e não o espaçamento da maciça.

Medido no FOR0004M.GRE da obra-padrão (Piso 2, nervurada L9; dados só no material privado): a faixa de borda x = 19,739
(b = 0,372, D-2333) chega à face do P5 em y = 0,075 e vai por RIGID ao nó 408 (19,739; −0,125), com kz = 33 280 tf/m =
E·b·d/H/4 = 2 684 000 · 0,372 · 0,40 / 3,0 / 4 (d = corda 0,40 < 1,5·h = 0,45) e giro na barra 3 070 = 4·2·E·d·b³/12/3/4;
no P9 (15,15; 4,739) b = 0,372 e d = 0,30. Todas as outras molas G11 das quatro plantas também saem com o b da seção
(0,025 a 0,35). O Estructo limitava o b ao espaçamento da maciça (0,35, D-1974, medido na maciça): mola 6 % mais mole,
o P5 tirava 0,10 tf de peso próprio da laje e a V4 levava mais (R mín no P5 +7 % no placar 45).

Oráculo à mão no caso do `test_grelha_nervurada` (laje 2,60 × 1,95, h = 0,25, fôrma C65 de intereixo 0,65), com o P1
de 0,90 × 0,90 centrado em (0; 0): a faixa de borda x = 0,3925 (b = 0,585, D-2333) chega à face y = 0,45 do P1 e a
faixa y = 0,3925 à face x = 0,45. Corda 0,90, d = mín(0,90; 1,5 · 0,25) = 0,375; só o lance de baixo, H = 3,0 (m = 1).
A linha vizinha a meio intereixo (x = 0,0675) também cairia no P1 saindo de maciço, então soma (0,65 − b)/2 ao b (D-2054):
- com o b da seção: b = 0,585 + 0,0325 = 0,6175; kz = 0,6175 · 0,375 / 3,0 / 4 = 0,019297; giro na barra
  kt = 4 · d · b³ / 12 / 3,0 / 4 = 0,375 · 0,6175³ / 36 = 0,0024527;
- com o critério 0 (teto 0,35): b = 0,35 + 0,15 = 0,50; kz = 0,50 · 0,375 / 12 = 0,015625.
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo")   # D-2414: oráculos sem as células sem fôrma


def _caso():
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (2.6, 0.0), (2.6, 1.95), (0.0, 1.95)), start=1):
        lado = 0.90 if i == 1 else 0.20
        _pilar(ed, f"P{i}", x, y, fund, fund, b=lado, h=lado)
    for nome, pts in (("V1", [(0.0, 0.0), (2.6, 0.0)]), ("V2", [(0.0, 1.95), (2.6, 1.95)]),
                      ("V3", [(0.0, 0.0), (0.0, 1.95)]), ("V4", [(2.6, 0.0), (2.6, 1.95)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (2.6, 0.0), (2.6, 1.95), (0.0, 1.95)],
                             espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0,
                                                                    [el.VazioLaje(c) for c in ((0.975, 0.975),
                                                                                               (1.625, 0.975))])))
    return proj, ed, cob


def _molas_g11(proj, ed, cob):
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    saida = {}
    for v in s.vinculos:
        m = v.mola_regra
        if m is not None and m.regra.startswith("G11:"):
            n = nos[v.no]
            saida[(round(n.x, 4), round(n.y, 4))] = {(a, b): c for a, b, c in m.coeficientes}
    return saida


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_g11_da_faixa_da_nervurada_com_o_b_da_secao():
    molas = _molas_g11(*_caso())
    assert set(molas) == {(0.3925, 0.45), (0.45, 0.3925)}
    b, d, h_lance = 0.585 + (0.65 - 0.585) / 2, 0.375, 3.0
    for no in molas:
        assert molas[no][("UZ", "UZ")] == pytest.approx(b * d / h_lance / 4, rel=1e-6)
    assert b * d / h_lance / 4 == pytest.approx(0.019297, rel=1e-4)
    # giro em torno da própria barra (y na faixa x = 0,3925)
    assert molas[(0.3925, 0.45)][("RY", "RY")] == pytest.approx(4 * d * b ** 3 / 12 / h_lance / 4, rel=1e-6)
    assert 4 * d * b ** 3 / 12 / h_lance / 4 == pytest.approx(0.0024527, rel=1e-4)


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_criterio_0_volta_ao_teto_do_espacamento():
    proj, ed, cob = _caso()
    proj.criterios.append(Criterio("grelha_g11_faixa_nervurada_secao", 0.0, "edifício", ed.id))
    molas = _molas_g11(proj, ed, cob)
    for no in molas:
        assert molas[no][("UZ", "UZ")] == pytest.approx((0.35 + 0.15) * 0.375 / 3.0 / 4, rel=1e-6)
