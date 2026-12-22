"""E3 (11/12/2026): `estilos_plotagem.estilo` e `existe` leem sem copiar e dão o mesmo que `todos` (o oráculo: a
cópia inteira dos estilos do programa com os do usuário por cima, como antes)."""
from __future__ import annotations

from estructo.desenho import estilos_plotagem as es

USUARIO = {"Meu": {"pilar.secao": {"visivel": False}}, es.FORMAS: {"viga.contorno": {"estilo_linha": "Tracejada"}}}


def test_estilo_e_existe_iguais_a_todos():
    for dados in (None, {}, {"estilos": "x"}, {"estilos": USUARIO}, {"estilos": {}, "por_categoria": {"Tipo": "Meu"}}):
        todos = es.todos(dados)
        for nome in [*todos, "Inexistente"]:
            assert es.estilo(dados, nome) == todos.get(nome, {})
            assert es.existe(dados, nome) == (nome in todos)


def test_da_categoria_igual():
    dados = {"estilos": USUARIO, "por_categoria": {"Tipo": "Meu", "Cobertura": "Sumiu"}}
    assert es.da_categoria(dados, "Tipo") == "Meu"
    assert es.da_categoria(dados, "Cobertura") == es.FORMAS
    assert es.da_categoria(dados, "Outro") == es.FORMAS


def test_todos_continua_copia():
    dados = {"estilos": USUARIO}
    t = es.todos(dados)
    t["Meu"]["pilar.secao"]["visivel"] = True
    assert USUARIO["Meu"]["pilar.secao"]["visivel"] is False
