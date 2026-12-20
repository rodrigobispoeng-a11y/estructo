"""IU.F143 (20/12/2026, apagar viga ≤ 50 ms): `lances_no_nivel_de_todos` monta as ocorrências dos pavimentos uma vez
para todos os pilares (o ajuste das lajes pedia `Edificio.instancias` uma vez por pilar). Oráculo: `lance_no_nivel`
pilar a pilar (a conta de antes), em todos os pavimentos do edifício-modelo, nas duas preferências, com pavimento
repetido e pilar que nasce na planta; e as seções do ajuste das lajes iguais às de antes."""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def edificio():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO)).edificios[0]


def test_igual_ao_pilar_a_pilar(edificio):
    from estructo.modelo.elementos import lance_no_nivel, lances_no_nivel_de_todos
    assert any(isinstance(p.repeticoes, int) and p.repeticoes > 1 for p in edificio.pavimentos)
    tocados = 0
    for pav in edificio.pavimentos:
        for preferir in ("sobe", "chega"):
            todos = lances_no_nivel_de_todos(edificio, pav.id, preferir)
            um_a_um = [lance_no_nivel(edificio, p, pav.id, preferir) for p in edificio.pilares]
            assert todos == um_a_um, (pav.nome, preferir)
            assert all(a is b for a, b in zip(todos, um_a_um))       # o mesmo objeto do lance, não uma cópia
            tocados += sum(x is not None for x in todos)
    assert tocados


def test_secoes_do_ajuste_iguais(edificio, monkeypatch):
    from estructo.modelo import contorno_lajes as cl
    from estructo.modelo import elementos as el
    for pav in edificio.pavimentos:
        novo = cl.secoes_dos_pilares(edificio, pav.id)
        with monkeypatch.context() as m:          # a conta de antes: pilar a pilar
            m.setattr(el, "lances_no_nivel_de_todos", lambda *a, **k: (_ for _ in ()).throw(TypeError()))
            antigo = cl.secoes_dos_pilares(edificio, pav.id)
        assert novo == antigo, pav.nome
