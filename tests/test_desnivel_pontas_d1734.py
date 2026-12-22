"""CAL.1 (D-1734): no negativo da laje da viga de desnível, a estação de laje além da ponta da viga (a laje do vão
vizinho, na mesma linha) não conta; `_projecao` a prendia na ponta e a via junto da viga dos dois lados."""
import math

import pytest

from estructo.vigas import desnivel_laje as dl

EIXO = [(0.0, 0.0), (4.0, 0.0), (6.0, 0.0)]     # viga em x de 0 a 6 m, em y = 0


@pytest.mark.parametrize("p, fora", [
    ((3.0, 0.10), False),     # no meio, ao lado da viga
    ((0.0, -0.10), False),    # na seção da ponta inicial (perpendicular ao eixo)
    ((6.0, 0.10), False),     # na seção da ponta final
    ((-0.05, 0.02), True),    # 5 cm antes do início: laje do vão vizinho
    ((6.20, -0.03), True),    # 20 cm depois do fim
])
def test_alem_das_pontas_a_mao(p, fora):
    assert dl._alem_das_pontas(EIXO, p) is fora


def test_projecao_prende_na_ponta_por_isso_o_filtro():
    """Ponto 5 cm depois do fim a 3 cm do eixo: `_projecao` dá s = 6 (presa na ponta) e o afastamento com sinal pelo
    produto vetorial, 3 cm (só a componente normal à linha do eixo), dentro do alcance de uma viga de 14 cm com malha
    de 35 cm; sem o filtro, contava em s = 6 mesmo com o ponto a 5,8 cm (hipot(0,05; 0,03)) da ponta."""
    s, d, _a = dl._projecao(EIXO, (6.05, 0.03))
    assert s == pytest.approx(6.0) and d == pytest.approx(0.03) and math.hypot(0.05, 0.03) > 0.05
    assert dl._alem_das_pontas(EIXO, (6.05, 0.03))
