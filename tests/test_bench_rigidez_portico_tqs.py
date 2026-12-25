"""VI.11f4i: a rigidez medida pelos deslocamentos do TQS bate com a da viga conhecida."""
import pytest

from tools.bench.rigidez_portico_tqs import fator_viga


@pytest.mark.parametrize("fator", [1.0, 10.0])
def test_viga_engastada_e_livre_com_carga_uniforme(fator):
    """Balanço de L = 2 m com q = 3 tf/m: M no engaste = 6 tf·m, V = 6 tf, giro na ponta = q·L³/(6·E·I) = 4/(E·I)."""
    ei, q, comprimento = 100.0, -3.0, 2.0
    giro = q * comprimento ** 3 / 6 / (ei * fator)
    ci, cj = (0.0,) * 6, (0.0, 0.0, 0.0, 0.0, giro, 0.0)
    esforcos = [0.0, 0.0, 6.0, 0.0, 6.0, 0.0] + [0.0] * 6
    medido, resto = fator_viga((0.0, 0.0), (comprimento, 0.0), [0.0] * 6, ei, ci, cj, esforcos, [("FUZLL", [q])])
    assert abs(medido) == pytest.approx(fator, rel=1e-4) and resto == pytest.approx(0.0, abs=1e-9)
