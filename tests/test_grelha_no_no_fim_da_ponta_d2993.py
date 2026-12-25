"""D-2993 (VI.11h2): o cruzamento de linhas que cai no fim da ponta de 1 cm junto do pilar é o próprio nó da ponta.

Medido nos FOR*M.GRE da OBRA-8 (TQS V26, só leitura): a 1,00 e a 1,17 cm da face do pilar o TQS guarda o nó e não põe outro
no fim da ponta; a 0,23 e 0,73 cm (dentro da ponta) o cruzamento passa sem nó.

Oráculo pela geometria, no caso da D-2309: a linha y = 0,35 chega à face do P1 e a linha x = 0,35 cruza-a a δ da face.
"""
import pytest

from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar


def _p1(delta):
    proj, ed, cob, _laje = _caso(espacamento=0.35, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=2):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=2 * (0.35 - delta), h=0.80)
    return proj, ed, cob


@pytest.mark.parametrize("delta", [0.0085, 0.0100, 0.0117])
def test_no_no_cruzamento_e_nenhum_outro_no_fim_da_ponta(delta):
    s = _gerar(*_p1(delta))
    assert s.erros == []
    face = 0.35 - delta
    na_linha = sorted(round(n.x, 4) for n in s.nos if abs(n.y - 0.35) < 1e-6 and face - 1e-6 < n.x < 0.36)
    assert na_linha == [pytest.approx(face, abs=1e-4), pytest.approx(0.35, abs=1e-4)]
    (a,), (b,) = _no_em(s, face, 0.35), _no_em(s, 0.35, 0.35)
    assert [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]        # a ponta própria, até o cruzamento


@pytest.mark.parametrize("delta", [0.0023, 0.0073])
def test_dentro_da_ponta_continua_sem_no(delta):
    s = _gerar(*_p1(delta))
    assert not _no_em(s, 0.35, 0.35) and _no_em(s, 0.35 - delta + 0.01, 0.35)
