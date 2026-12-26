"""GD.20 (22/12/2026): a conta dos encostos e as interações entre opções do arranjo dos textos das lajes pelo núcleo
compilado são iguais às referências em numpy (`_conta_textos_py`, `_interacoes_py`)."""
import os

import numpy as np
import pytest

from estructo.aplicacoes import laje_desenho as ld

conta_rs, interacoes_rs = ld._nucleo_textos()
if conta_rs is None:
    if os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
        raise AssertionError("núcleo compilado sem conta_textos")
    pytest.skip("sem o núcleo compilado: vale a referência em numpy", allow_module_level=True)

PESOS = (ld.PESO_LINHA_DE_OUTRO, ld.PESO_TEXTO_SOBRE_TEXTO, ld.PESO_ENCOSTO_REAL)


def _geometria(rng, n, m, grade: bool):
    """Linhas e textos num quadro de 4 m; em `grade`, coordenadas repetidas (contatos exatos nas bordas)."""
    def sorteio(forma, a, b):
        v = rng.uniform(a, b, forma)
        return np.round(v * 4) / 4 if grade else v
    canto = sorteio((m, 2), 0, 4)
    caixas = np.hstack([canto, canto + np.abs(sorteio((m, 2), 0, 1.5))])
    f = 0.25 if grade else 0.02
    return sorteio((n, 4), 0, 4), caixas + np.array([-f, -f, f, f]), caixas + np.array([f, f, -f, -f])


@pytest.mark.parametrize("grade", [False, True])
def test_conta_igual_a_referencia(grade):
    rng = np.random.default_rng(17)
    vistos = set()
    for _ in range(600):
        gf = _geometria(rng, rng.integers(0, 6), rng.integers(0, 4), grade)
        viz = _geometria(rng, rng.integers(0, 25), rng.integers(0, 12), grade)
        for so_real in (False, True):
            ref = ld._conta_textos_py(gf, viz, ld._parte_propria, so_real)
            assert conta_rs(gf, viz, PESOS, so_real) == ref
            vistos.add(ref)
    assert len(vistos) > 50 and 0 in vistos


@pytest.mark.parametrize("grade", [False, True])
def test_interacoes_iguais_a_referencia(grade):
    rng = np.random.default_rng(18)
    for _ in range(120):
        a, b = ([_geometria(rng, rng.integers(0, 6), rng.integers(0, 4), grade) for _i in range(rng.integers(1, 9))]
                for _k in range(2))
        obtido = np.frombuffer(interacoes_rs(a, b, PESOS), dtype=float).reshape(len(a), len(b))
        assert np.array_equal(obtido, ld._interacoes_py(a, b))
