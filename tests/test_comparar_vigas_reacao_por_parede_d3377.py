"""D-3377: a viga apoiada nas duas paredes de um pilar em U tem duas reações com o mesmo nome; cada uma casa com a sua."""
from types import SimpleNamespace as N

from estructo.tqs.comparar_vigas import _casar_reacoes


def _r(nome):
    return N(nome=nome)


def test_cada_parede_com_a_sua_reacao():
    tqs = [_r("P6"), _r("P13"), _r("P13"), _r("P7")]
    est = {"P6": [(9, 6)], "P13": [(3, 0), (2, -1)], "P7": [(8, 5)]}
    assert [e for _, e in _casar_reacoes(tqs, est, False)] == [(9, 6), (3, 0), (2, -1), (8, 5)]


def test_viga_lancada_no_outro_sentido():
    tqs = [_r("P7"), _r("P13"), _r("P13"), _r("P6")]
    est = {"P6": [(9, 6)], "P13": [(3, 0), (2, -1)], "P7": [(8, 5)]}
    assert [e for _, e in _casar_reacoes(tqs, est, True)] == [(8, 5), (2, -1), (3, 0), (9, 6)]


def test_numero_de_vezes_diferente_fica_com_a_ultima_e_sem_apoio_nada():
    est = {"P13": [(3, 0), (2, -1)]}
    assert [e for _, e in _casar_reacoes([_r("P13"), _r("P1")], est, False)] == [(2, -1), None]
