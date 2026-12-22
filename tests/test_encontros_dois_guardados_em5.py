"""EM.5 (11/12/2026): o recorte do edifício inteiro e o da edição (`somente`) ficam guardados em lugares separados:
editar pela vista 3D não apaga o do edifício. Oráculo: `_recortar_encontros` chamado direto (sem guardado)."""
from __future__ import annotations

from estructo.geometria import encontros as enc
from tests.test_encontros import _p, _ret


def _prismas():
    return [_p("P1:0", "Pilar", _ret(0.0, 0.0, 0.2, 0.2), 0.0, 3.0),
            _p("V1:0", "Viga", _ret(0.0, 0.05, 4.0, 0.15), 2.5, 3.0),
            _p("L1:0", "Laje", _ret(0.0, 0.0, 4.0, 4.0), 2.9, 3.0)]


def test_edificio_guardado_nao_some_com_a_edicao(monkeypatch):
    prismas = _prismas()
    completo = enc._recortar_encontros(tuple(prismas), None)
    parcial = enc._recortar_encontros(tuple(prismas), {"V1"})
    chamadas = []
    original = enc._recortar_encontros
    monkeypatch.setattr(enc, "_recortar_encontros", lambda p, s: chamadas.append(s) or original(p, s))
    enc._ULTIMO.clear()
    assert enc.recortar_encontros(prismas) == completo
    assert enc.recortar_encontros(prismas, {"V1"}) == parcial
    assert enc.recortar_encontros(prismas, set()) == {}
    assert enc.recortar_encontros(prismas) == completo           # do guardado, mesmo depois das edições
    assert chamadas == [None, {"V1"}, set()]
    outros = prismas[:2]
    assert enc.recortar_encontros(outros) == original(tuple(outros), None)
    assert chamadas[-1] is None and len(chamadas) == 4           # prismas diferentes: recorta de novo
