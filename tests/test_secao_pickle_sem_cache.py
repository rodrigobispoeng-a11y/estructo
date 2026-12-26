"""Memória dos pilares (10/12/2026): a seção não leva o cache da integração no pickle.

Na OBRA-4 cada resultado de pilar voltava dos processos de trabalho com a memória dos planos de ruína da seção e o
processo principal passava de 10 GB. Oráculo: a seção desserializada dá as mesmas resultantes bit a bit da original
(conferidas também contra uma seção nova, sem cache), e o pickle depois de muitas integrações tem o tamanho do de
uma seção nova.
"""
import pickle

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto, elu
from estructo.concreto.secao.integracao import resultantes


def _secao():
    barras = [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.46, -0.15, 0.15, 0.46)]
    return SecaoConcreto.retangular(Concreto(30.0), 0.20, 1.00, barras)


def test_pickle_sem_a_memoria_dos_planos():
    secao = _secao()
    tamanho_novo = len(pickle.dumps(secao))
    lo, hi = elu.limites_normal(secao)
    for i in range(1, 20):
        elu._varredura(secao, lo + (hi - lo) * i / 20)
    assert "_geometria_integracao" in secao.__dict__
    assert len(pickle.dumps(secao)) == tamanho_novo
    copia = pickle.loads(pickle.dumps(secao))
    assert "_geometria_integracao" not in copia.__dict__
    for t in (0.3, 1.2, 2.5):
        plano = elu.plano_de_ruina(secao, 0.7, t)
        assert resultantes(copia, plano) == resultantes(secao, plano) == resultantes(_secao(), plano)
