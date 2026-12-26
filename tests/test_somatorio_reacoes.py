"""Somatório de reações do visualizador (painel do TQS V26, captura 12; D-727). Oráculo à mão:

Viga de 6 m ao longo de x, 30 kN para baixo (−z) a 2 m do apoio A (x = 0) e apoio B em x = 6 (z = 0, y = 1):
RA = 30·4/6 = 20 kN, RB = 30·2/6 = 10 kN, para cima. F = (0, 0, 30). Momentos em torno da origem:
  My = Σ (z·fx − x·fz) = −(0·20 + 6·10) = −60 kN·m;  Mx = Σ (y·fz − z·fy) = 1·20 + 1·10 = 30 kN·m;  Mz = 0.
Conferência pelo equilíbrio: a carga em (2; 1; 0) com fz = −30 dá My = −(2·−30) = +60 e Mx = 1·(−30) = −30: a soma
com as reações é zero. Com a origem em (2; 1; 0), o momento das reações é nulo (M = 0, o ponto da carga).
Um engaste com momento próprio (My = 5) soma direto.
"""
from __future__ import annotations

import pytest

from estructo.analitico import somatorio_reacoes as sr


POS = {"A": (0.0, 1.0, 0.0), "B": (6.0, 1.0, 0.0), "C": (9.0, 9.0, 0.0)}
REAC = {"A": (0.0, 0.0, 20.0, 0.0, 0.0, 0.0), "B": (0.0, 0.0, 10.0, 0.0, 0.0, 0.0),
        "C": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)}                            # nó vinculado sem reação: não conta


def test_forcas_e_momentos_em_torno_da_origem():
    s = sr.somatorio(POS, REAC)
    assert (s.fx, s.fy, s.fz) == (0.0, 0.0, pytest.approx(30.0))
    assert (s.mx, s.my, s.mz) == (pytest.approx(30.0), pytest.approx(-60.0), pytest.approx(0.0))
    assert s.apoios == 2


def test_origem_no_ponto_da_carga_e_momento_proprio():
    s = sr.somatorio(POS, REAC, origem=(2.0, 1.0, 0.0))
    assert (s.mx, s.my, s.mz) == (pytest.approx(0.0), pytest.approx(0.0), pytest.approx(0.0))
    com_engaste = dict(REAC, A=(0.0, 0.0, 20.0, 0.0, 5.0, 0.0))
    assert sr.somatorio(POS, com_engaste).my == pytest.approx(-55.0)
    assert [c[0] for c in s.componentes()] == ["Fx", "Fy", "Fz", "Mx", "My", "Mz"]
