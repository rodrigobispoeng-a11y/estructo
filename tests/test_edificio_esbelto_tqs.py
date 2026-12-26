"""Edifício esbelto para as rodadas contra o TQS (tools/edificio_esbelto_tqs.py, pedido de 29/11/2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import validar
from estructo.tqs import ida
from tools.edificio_esbelto_tqs import projeto_esbelto

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


def test_esbelto_altura_parametrica_e_vento():
    """Oráculo à mão: 12 pisos de 3,00 m = 36 m; planta de 10 × 5 m, 6 pilares, 2 lajes por piso."""
    proj = projeto_esbelto()
    assert not [p for p in validar(proj) if p.severidade == "erro"]
    e = proj.edificios[0]
    assert e.pavimentos[-1].cota == pytest.approx(36.0) and len(e.pavimentos) == 13
    pac = json.loads(json.dumps(ida.pacote(e, proj)))
    ops, _ = mt.plano(pac)
    assert sum(1 for op in ops if op[0] == "planta") == 13
    assert sum(1 for op in ops if op[0] == "laje") == 24
    v = pac["analise"]["vento"]
    assert (v["categoria"], v["classe"], v["excentricidade"]) == ("IV", "B", 0.0)
    alto = projeto_esbelto(16, (0.25, 0.25))
    assert alto.edificios[0].pavimentos[-1].cota == pytest.approx(48.0)
    assert alto.edificios[0].pilares[0].lances[0].b == pytest.approx(0.25)
    with pytest.raises(ValueError):
        projeto_esbelto(1)
