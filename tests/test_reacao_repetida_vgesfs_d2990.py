"""D-2990: o mesmo pilar listado duas vezes no VGESFS, a segunda zerada (V309 no P4, OBRA-8, Tipo 2, TQS V26).

Oráculo: a própria listagem. A viga tem um apoio só (o RELGER traz uma linha, «P4 17,806 14,569»); a segunda linha do VGESFS
é a ponta da viga dentro do pilar largo, com os treze cortantes do vão 2 iguais a zero."""
from types import SimpleNamespace

from estructo.tqs.comparar_vigas import _sem_apoio_repetido


def _r(nome, maxima, minima):
    return SimpleNamespace(nome=nome, maxima=maxima, minima=minima)


def test_sai_so_a_repeticao_zerada():
    lista = [_r("P4", 17.806, 14.569), _r("P4", 0.0, 0.0)]
    assert [(r.nome, r.maxima) for r in _sem_apoio_repetido(lista)] == [("P4", 17.806)]
    assert [r.maxima for r in _sem_apoio_repetido(lista[::-1])] == [17.806]


def test_apoio_zerado_sem_repeticao_e_repeticao_com_reacao_ficam():
    lista = [_r("P1", 0.0, 0.0), _r("P2", 5.0, 3.0), _r("P2", 1.0, -1.0), _r("V7", 0.0, -2.0), _r("V7", 0.0, 0.0)]
    assert [(r.nome, r.minima) for r in _sem_apoio_repetido(lista)] == [("P1", 0.0), ("P2", 3.0), ("P2", -1.0), ("V7", -2.0)]
