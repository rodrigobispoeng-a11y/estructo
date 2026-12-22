"""Item 8 do 3º ranking (13/12/2026): `json_em_pedacos.dumps` dá o mesmo texto de `json.dumps`, byte a byte.

Oráculo: o próprio `json.dumps` da biblioteca padrão com as mesmas opções, em valores gerados ao acaso (hypothesis) e em
casos de borda escritos à mão (contêineres vazios, chaves que não são texto, textos com quebra de linha e aspas,
contêiner maior que um pedaço dentro de outro), com pedaços pequenos para forçar a colagem em todos os níveis."""
from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from estructo.modelo import json_em_pedacos as jp

OPCOES = [{"indent": 2}, {"indent": None, "sort_keys": True, "separators": (",", ":")}, {"indent": 4, "sort_keys": True},
          {}]

simples = st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False, allow_infinity=False) | st.text()
valores = st.recursive(simples, lambda filhos: st.lists(filhos, max_size=8) | st.dictionaries(st.text(), filhos,
                                                                                               max_size=8), max_leaves=60)


def _oraculo(valor, opcoes) -> str:
    return json.dumps(valor, ensure_ascii=False, allow_nan=False, **opcoes)


@pytest.fixture(autouse=True)
def _pedacos_pequenos(monkeypatch):
    monkeypatch.setattr(jp, "NOS_POR_PEDACO", 3)


@settings(max_examples=300, deadline=None)
@given(valores)
def test_igual_ao_json_dumps_ao_acaso(valor):
    for opcoes in OPCOES:
        assert jp.dumps(valor, **opcoes) == _oraculo(valor, opcoes)


def test_casos_de_borda():
    grande = list(range(20))
    casos = [
        {}, [], {"a": {}, "b": [], "c": [[], {}]}, (1, (2, 3), [4, (5,)]),
        {1: [1, 2, 3, 4], 2.5: {"x": grande}, 7: None},            # chaves que não são texto: vão inteiras
        {"texto\ncom quebra": "e \"aspas\" e \\barra\\ e ç", "z": grande, "a": [grande, {"k": grande}]},
        [grande, [grande, [grande]], {"x": [{"y": grande}] * 5}],
    ]
    for valor in casos:
        for opcoes in OPCOES:
            assert jp.dumps(valor, **opcoes) == _oraculo(valor, opcoes)


def test_nan_recusado_como_no_json():
    with pytest.raises(ValueError):
        jp.dumps({"a": [1.0, float("nan")] * 5}, indent=2)


def test_cede_entre_pedacos():
    vezes = []
    jp.dumps({"a": list(range(50)), "b": [list(range(10))] * 10}, indent=2, ceder=lambda: vezes.append(1))
    assert len(vezes) > 5
