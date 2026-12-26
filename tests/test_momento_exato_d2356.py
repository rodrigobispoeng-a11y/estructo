"""VI.11z28 (D-2356, 19/12/2026): o momento entre as estações do diagrama pela parábola (cúbica de Hermite com
V = dM/dx), como o momento no ponto que o TQS lista (VGESFS/TEV); a corda linear errava q·a·b/2.

Oráculo à mão (resistência dos materiais): viga biapoiada de 4,0 m com carga uniforme q = 10 kN/m.
M(x) = q·x·(L − x)/2 e V(x) = q·(L/2 − x). Estações a cada 1,0 m: M = 0; 15; 20; 15; 0 kN·m e V = 20; 10; 0; −10; −20 kN.
- x = 0,5: M = 10·0,5·3,5/2 = 8,75 kN·m (a corda entre 0 e 15 dá 7,50; erro q·a·b/2 = 10·0,5·0,5/2 = 1,25).
- x = 2,7: M = 10·2,7·1,3/2 = 17,55 kN·m (corda: 20 − 0,7·5 = 16,50; erro 10·0,7·0,3/2 = 1,05).
Trecho sem carga distribuída coerente (trecho rígido dentro do pilar, com o salto da reação entre as estações): a corda.
"""
import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, EsforcoViga, DiagramaViga

Q, L = 10.0, 4.0
XS = (0.0, 1.0, 2.0, 3.0, 4.0)


def _diag(nome="ELU1", fator=1.0):
    return DiagramaViga(nome, ELU, XS, tuple(fator * Q * x * (L - x) / 2 for x in XS),
                        tuple(fator * Q * (L / 2 - x) for x in XS))


def test_momento_pela_parabola_entre_estacoes():
    d = _diag()
    assert d.momento(0.5) == pytest.approx(8.75, abs=1e-12)
    assert d.momento(2.7) == pytest.approx(17.55, abs=1e-12)
    assert d.valor("m", 0.5) == pytest.approx(7.50, abs=1e-12)          # a corda continua em `valor`


def test_momento_na_estacao_e_nas_pontas_e_o_valor_dela():
    d = _diag()
    assert d.momento(2.0) == pytest.approx(20.0)
    assert d.momento(0.0) == pytest.approx(0.0)
    assert d.momento(4.0) == pytest.approx(0.0)


def test_trecho_incoerente_fica_na_corda():
    # trecho rígido 1,9–2,1 dentro de um pilar: o cortante salta de +5 para −5 (reação) sem estação no meio
    d = DiagramaViga("ELU1", ELU, (1.9, 2.1), (-10.0, -12.0), (5.0, -5.0))
    assert d.momento(2.0, "dir") == pytest.approx(-11.0, abs=1e-12)     # corda: (−10 − 12)/2


def test_sem_cortante_fica_na_corda():
    d = DiagramaViga("ELU1", ELU, XS, tuple(Q * x * (L - x) / 2 for x in XS))
    assert d.momento(0.5) == pytest.approx(7.50, abs=1e-12)


def test_comparador_le_os_pontos_pela_parabola():
    esf = EsforcoViga("V1", "solver", (_diag("ELU1"), _diag("ELU2", 0.5)), "teste", ())
    assert cv._no_ponto(esf, 0.5, "m", True) == pytest.approx(8.75, abs=1e-12)
    assert cv._no_ponto(esf, 0.5, "m", False) == pytest.approx(4.375, abs=1e-12)
