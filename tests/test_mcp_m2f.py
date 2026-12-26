"""M.2f: `criar_viga` com `ligar_pontas`, a mesma ligação automática do lançamento (D-43, `ligacao_vigas`).

Oráculo à mão no modelo de teste (V1 de (0; 0) a (6; 0), b = 0,14 m; V2 de (3; 0) a (3; 4)):
- ponta em (1,5; 0,15): distância ao eixo da V1 = 0,15 ≤ 0,07 + 0,20 e perpendicular → vai para (1,5; 0);
- início em (2,85; 2,5) indo para +x: a 0,15 da V2, perpendicular → vai para (3; 2,5);
- ponta dentro do P1 (centro (0; 0)): fica onde está (a captura no pilar vale);
- sem `ligar_pontas`: os pontos valem como dados.
"""
from __future__ import annotations

import pytest

from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _ultima(tipo):
    return [tuple(p) for p in tipo.vigas[-1].pontos]


def test_pontas_ligadas_como_no_lancamento(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[1.5, 2.0], [1.5, 0.15]],
                                     "ligar_pontas": True})
    assert _ultima(tipo) == [pytest.approx((1.5, 2.0)), pytest.approx((1.5, 0.0))]
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[2.85, 2.5], [5.0, 2.5]],
                                     "ligar_pontas": True})
    assert _ultima(tipo) == [pytest.approx((3.0, 2.5)), pytest.approx((5.0, 2.5))]
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[0.05, 2.0], [0.05, 0.1]],
                                     "ligar_pontas": True})
    assert _ultima(tipo) == [pytest.approx((0.05, 2.0)), pytest.approx((0.05, 0.1))]       # dentro do P1
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[4.5, 2.0], [4.5, 0.15]]})
    assert _ultima(tipo) == [pytest.approx((4.5, 2.0)), pytest.approx((4.5, 0.15))]        # sem ligar
