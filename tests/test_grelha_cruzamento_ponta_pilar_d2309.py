"""D-2309 (14/12/2026, FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2): no P11 de canto (30 × 30 em (0; 10), face
x = 0,15) a linha y = 9,90, que só CHEGA à face (laje de um lado só), tem a ponta própria de 1 cm (barra 0,15 → 0,16,
seção 21) e a vigota x = 0,155, 0,5 cm além da face, passa direto de y = 8,994 a 9,99 sem nó no cruzamento. O Estructo
criava o nó (0,155; 9,90), a ponta ficava com 0,5 cm e a vigota descarregava no pilar: o apoio da laje no P11 levava
6,2 kN (TQS 2,45) e a V2 recebia menos no P11. Critério `grelha_cruzamento_na_ponta_do_pilar` (1, como o TQS; 0 cria o
nó). Fora da ponta (1,75 cm no P2 do EST-CT-D4-P2, D-1085) o nó fica.

Caso (oráculo pela geometria): laje 4,00 × 2,50 com malha de 0,35, P1 de canto 0,69 × 0,80 em (0; 0) (face x = 0,345,
y de −0,40 a 0,40). A linha y = 0,35 entra no P1 pela face x = 0,345 (laje só do lado x > 0,345); a linha x = 0,35 fica
0,5 cm além da face, dentro da ponta de 1 cm (`grelha_comprimento_plastificado_pilar`): com o critério, a y = 0,35 vai da
face à ponta em 0,355 sem nó em (0,35; 0,35); sem ele, o nó fica."""
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar


def _p1_de_canto(*criterios):
    proj, ed, cob, _laje = _caso(espacamento=0.35, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=2):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.69, h=0.80)
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob


def _barra(s, a, b):
    return [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]


def test_vigota_dentro_da_ponta_passa_sem_no():
    s = _gerar(*_p1_de_canto())
    assert s.erros == []
    assert not _no_em(s, 0.35, 0.35)
    (face,), (ponta,) = _no_em(s, 0.345, 0.35), _no_em(s, 0.355, 0.35)
    assert _barra(s, face, ponta)                       # ponta de 1 cm própria, como a 0,15 → 0,16 do TQS


def test_criterio_desligado_cria_o_no():
    s = _gerar(*_p1_de_canto(("grelha_cruzamento_na_ponta_do_pilar", 0.0)))
    assert _no_em(s, 0.35, 0.35)
