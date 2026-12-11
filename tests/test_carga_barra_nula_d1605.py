"""D-1605: barra de comprimento nulo na malha da laje não derruba a grelha (divisão por zero em cargas._distribuir).

Oráculo manual: total 12 kN de G1 numa laje com três partes, (B1, 0,5) de 2 m, (B2, 0,5) de 3 m e (B0, 0,0) de 0 m.
q = total × fração / comprimento: B1 = 12 × 0,5 / 2 = 3,0 kN/m; B2 = 12 × 0,5 / 3 = 2,0 kN/m; B0 fica sem carga.
"""
from types import SimpleNamespace

import pytest

from estructo.analitico import cargas


class _Geo:
    def __init__(self, comps):
        self.comps = comps

    def trecho(self, barra_id):
        c = self.comps[barra_id]
        return (0.0, 0.0, 0.0), (c, 0.0, 0.0), c


def _rodar(partes, comps):
    laje = SimpleNamespace(id="L1", revisao=1)
    diag = []
    saida = cargas._distribuir(_Geo(comps), laje, 0, partes, {("L1", "G1"): 12.0}, "L1", diag)
    return {c.barra_id: -c.q[2] for c in saida}, diag


def test_barra_nula_sem_fracao_fica_de_fora():
    q, diag = _rodar([("B1", 0.5), ("B0", 0.0), ("B2", 0.5)], {"B1": 2.0, "B0": 0.0, "B2": 3.0})
    assert q == pytest.approx({"B1": 3.0, "B2": 2.0})
    assert not diag


def test_barra_nula_com_fracao_avisa():
    q, diag = _rodar([("B1", 0.9), ("B0", 0.1)], {"B1": 2.0, "B0": 0.0})
    assert q == pytest.approx({"B1": 12 * 0.9 / 2})
    assert [d.codigo for d in diag] == ["K4-BARRA-NULA"]
