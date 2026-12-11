"""D-1443 (10/12/2026, decisão do Eng. Rodrigo): o mecanismo do solver pelo resíduo escalado pela diagonal.

Oráculo (à mão): K = diag(1e12, 1), f = (1, 1). Solução exata x = (1e-12, 1). Com x = (1e-12·(1 + 1e-5), 1), o
resíduo bruto é K·x − f = (1e-5, 0): ‖r‖/‖f‖ = 1e-5/√2 = 7,1e-6 > 1e-6 (falharia). Escalado por D^-½ = (1e-6, 1):
‖D^-½r‖ = 1e-11 e ‖D^-½f‖ = √(1e-12 + 1) ≈ 1: 1e-11 < 1e-6 (passa). O erro de 1e-5 relativo num GL de rigidez 1e12 é
arredondamento, não mecanismo.
Solução errada de verdade (x2 = 0,5 no GL de rigidez 1): escalado ‖(0; −0,5)‖/1 = 0,5 > 1e-6 → Mecanismo.
"""
import numpy as np
import pytest
import scipy.sparse as sp

from estructo.analitico.solver import nucleo as nu


def test_arredondamento_no_gl_rigido_nao_e_mecanismo():
    k = sp.diags([1e12, 1.0]).tocsr()
    f = np.array([1.0, 1.0])
    x = np.array([1e-12 * (1 + 1e-5), 1.0])
    assert np.linalg.norm(k @ x - f) / np.linalg.norm(f) == pytest.approx(1e-5 / np.sqrt(2), rel=1e-6)
    nu._conferir(k, x, f)                # não levanta


def test_solucao_errada_continua_mecanismo():
    k = sp.diags([1e12, 1.0]).tocsr()
    f = np.array([1.0, 1.0])
    with pytest.raises(nu.Mecanismo):
        nu._conferir(k, np.array([1e-12, 0.5]), f)
    with pytest.raises(nu.Mecanismo):
        nu._conferir(k, np.array([np.nan, 1.0]), f)
