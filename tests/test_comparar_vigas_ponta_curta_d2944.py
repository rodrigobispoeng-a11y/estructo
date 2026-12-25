"""D-2944: a ponta da viga além do pilar extremo, até o canto com a viga vizinha, não é um vão do TQS (OBRA-10, V218: o TQS
tem os vãos 4,54 e 7,594 m; o Estructo, 0,209, 4,54 e 7,594 m)."""
from types import SimpleNamespace as Ns

from estructo.tqs.comparar_vigas import _sem_pontas_curtas


def _vaos(medidas, esq=True, dir_=True):
    s, saida = 0.0, []
    for i, m in enumerate(medidas, start=1):
        saida.append(Ns(indice=i, s0=s, s1=s + m, apoio_esq=object(), apoio_dir=object()))
        s += m
    if not esq:
        saida[0].apoio_esq = None
    if not dir_:
        saida[-1].apoio_dir = None
    return saida


def _indices(vaos, quantos):
    return [v.indice for v in _sem_pontas_curtas(vaos, quantos)]


def test_ponta_curta_a_mais_sai_e_os_vaos_se_alinham():
    assert _indices(_vaos([0.209, 4.54, 7.594], esq=False), 2) == [2, 3]
    assert _indices(_vaos([4.54, 7.594, 0.209], dir_=False), 2) == [1, 2]


def test_so_sai_o_que_sobra():
    assert _indices(_vaos([0.209, 4.54, 7.594], esq=False), 3) == [1, 2, 3]      # o TQS também lista a ponta
    assert _indices(_vaos([1.50, 4.54, 7.594], esq=False), 2) == [1, 2, 3]       # balanço de verdade
    assert _indices(_vaos([0.209, 4.54, 7.594]), 2) == [1, 2, 3]                 # vão curto entre dois apoios
