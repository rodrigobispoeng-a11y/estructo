"""«Mostrar indeformada» no resultado Deslocamentos (TQS V26, captura 48).

Oráculo independente: o pilar em balanço de `test_visualizador_esforcos` nasce em (0, 0, 0) e tem L = 3 m de altura;
a indeformada é o eixo dele, de z = 0 a z = 3 m em x = y = 0, sem nenhum deslocamento.
"""
from __future__ import annotations

import pytest

from test_visualizador_esforcos import L, _janela


def test_indeformada_no_resultado_deslocamentos(qtbot):
    j, _p, _b = _janela(qtbot)
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    assert "indeformada" not in j._atores and not j.acao_indeformada.isEnabled()
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    assert j.acao_indeformada.isEnabled() and j.acao_indeformada.isChecked()
    x0, x1, y0, y1, z0, z1 = j._atores["indeformada"][0].GetBounds()
    assert (x0, x1, y0, y1) == pytest.approx((0.0, 0.0, 0.0, 0.0), abs=1e-9)
    assert (z0, z1) == pytest.approx((0.0, L), abs=1e-9)
    assert j.vista._atores_analiticos.get("pilar")
    # as barras analíticas coloridas somem sob a deformada (a indeformada cinza fica no lugar)
    assert all(not a.GetVisibility() for k in ("pilar", "viga", "laje") for a in j.vista._atores_analiticos.get(k, []))
    j.acao_indeformada.setChecked(False)
    assert "indeformada" not in j._atores and "linha" in j._atores
    # de volta a um esforço: as barras analíticas voltam
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    assert all(a.GetVisibility() for k in ("pilar", "viga", "laje") for a in j.vista._atores_analiticos.get(k, []))
