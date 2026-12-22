"""M1 da revisão do código (10/12/2026): η1 da cortina e do muro vêm do mesmo ponto, `concreto.ancoragem`.

A cópia da cortina guardava η1 = 1,0 para o CA-60, enquanto o muro já seguia a D-572 (CA-60 do escritório é
entalhado: η1 = 1,4, NBR 6118 Tab. 8.2/9.3). Oráculo: a tabela da norma, escrita aqui à mão.
"""
import pytest

from estructo.fundacoes.cortinas.motor import dimensionamento as dc
from estructo.fundacoes.muros.motor import dimensionamento as dm


@pytest.mark.parametrize(("fyk", "eta"), [(250.0, 1.0), (500.0, 2.25), (600.0, 1.4)])
def test_eta1_igual_nas_duas_copias(fyk, eta):
    assert dc.eta1(fyk) == pytest.approx(eta)
    assert dm.eta1(fyk) == pytest.approx(eta)


def test_mesma_tabela():
    assert dc.ETA1 == dm.ETA1
