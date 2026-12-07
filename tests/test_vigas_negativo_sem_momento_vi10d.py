"""VI.10d (OBRA-4, 06/12/2026): apoio com seção de flexão negativa e envoltória sem momento negativo nenhum.

Oráculo à mão: m_min ≥ 0 em toda a viga → não há trecho com M < 0; o negativo do apoio fica centrado nele, trecho
[s; s] (a barra recebe aℓ + ℓb de cada lado na armação). Com momento negativo, o trecho é o intervalo onde M < 0."""
from estructo.vigas.armacao import _trecho_negativo_no_apoio


def test_sem_momento_negativo_o_trecho_e_o_apoio():
    xs = [0.0, 1.0, 2.0, 3.0, 4.0]
    assert _trecho_negativo_no_apoio(xs, [0.0, 5.0, 2.0, 5.0, 0.0], 2.0) == (2.0, 2.0)


def test_com_momento_negativo_o_trecho_e_onde_m_e_negativo():
    xs = [0.0, 1.0, 2.0, 3.0, 4.0]
    # M = −10 no apoio (x = 2) e +10 em 1 e 3: cruza o zero em 1,5 e 2,5
    assert _trecho_negativo_no_apoio(xs, [0.0, 10.0, -10.0, 10.0, 0.0], 2.0) == (1.5, 2.5)
