"""VI.1: gerador pairwise/t-wise determinístico com restrições (plano de validação independente, camada C5).

Oráculo independente do gerador: a cobertura é conferida aqui mesmo, por enumeração direta com itertools (função
`_nao_cobertas`), sem usar `pairwise.faltantes`. Os tamanhos mínimos vêm da combinatória (um arranjo t-wise de fatores
com n níveis tem pelo menos n^t casos; com 3 fatores binários e t = 3 é o produto completo, 8 casos).
"""
from __future__ import annotations

import itertools
import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tools.validacao import pairwise as pw


def _nao_cobertas(casos, niveis: dict, t: int, proibida=lambda combo: False):
    """Combinações t-wise (dict fator → nível) que nenhum caso tem. Enumeração direta, independente do gerador."""
    faltam = []
    for grupo in itertools.combinations(list(niveis), t):
        for valores in itertools.product(*(niveis[g] for g in grupo)):
            combo = dict(zip(grupo, valores))
            if proibida(combo):
                continue
            if not any(all(c[g] == v and type(c[g]) is type(v) for g, v in combo.items()) for c in casos):
                faltam.append(combo)
    return faltam


def _fatores(niveis: dict):
    return [pw.Fator(n, tuple(v)) for n, v in niveis.items()]


def test_tres_binarios_pairwise_cobre_os_12_pares_com_4_a_6_casos():
    niveis = {"a": (0, 1), "b": (0, 1), "c": (0, 1)}
    m = pw.gerar(_fatores(niveis), forca=2)
    assert _nao_cobertas(m.casos, niveis, 2) == []
    # 3 pares de fatores × 4 combinações = 12 pares; mínimo 2² = 4 casos (arranjo ortogonal L4); o produto tem 8
    assert 4 <= len(m.casos) <= 6
    assert m.impossiveis == []


def test_tres_binarios_3_wise_e_o_produto_completo():
    niveis = {"a": (0, 1), "b": (0, 1), "c": (0, 1)}
    m = pw.gerar(_fatores(niveis), forca=3)
    assert sorted(tuple(c.values()) for c in m.casos) == sorted(itertools.product((0, 1), repeat=3))


def test_trinta_fatores_de_tres_niveis_ficam_na_ordem_de_dezenas_de_casos():
    """Plano, C5: «25 a 45 casos por elemento»; 3^30 seria inviável. Mínimo teórico 3² = 9."""
    niveis = {f"f{i:02d}": (0, 1, 2) for i in range(30)}
    m = pw.gerar(_fatores(niveis), forca=2)
    assert _nao_cobertas(m.casos, niveis, 2) == []
    assert 9 <= len(m.casos) <= 35


def test_grupo_3_wise_de_oito_fatores():
    niveis = {f"g{i}": ("x", "y", "z") for i in range(8)}
    m = pw.gerar(_fatores(niveis), forca=3)
    assert _nao_cobertas(m.casos, niveis, 3) == []
    assert 27 <= len(m.casos) <= 70


def test_restricoes_nunca_sao_violadas_e_os_pares_admitidos_sao_cobertos():
    niveis = {"metodo": ("rigido", "flexivel", "elastico"), "tracao": (True, False), "trelica": ("2d", "3d"),
              "gama": (1.0, 1.4)}
    restricoes = [
        pw.Restricao("método rígido não admite estaca tracionada", ("metodo", "tracao"),
                     lambda m, t: not (m == "rigido" and t)),
        pw.Restricao("treliça 3D só no método elástico", ("metodo", "trelica"),
                     lambda m, tr: tr != "3d" or m == "elastico"),
    ]

    def proibida(c):
        return (c.get("metodo") == "rigido" and c.get("tracao") is True) or \
            (c.get("trelica") == "3d" and "metodo" in c and c["metodo"] != "elastico")

    m = pw.gerar(_fatores(niveis), forca=2, restricoes=restricoes)
    assert all(r.admite(c) for r in restricoes for c in m.casos)
    assert _nao_cobertas(m.casos, niveis, 2, proibida) == []
    assert m.impossiveis == []


def test_combinacao_proibida_so_pelas_restricoes_juntas_e_declarada_impossivel():
    """b = 1 exige c = 1; a = 0 proíbe c = 1. Nenhuma restrição sozinha proíbe o par (a = 0, b = 1), mas nenhum caso
    válido o contém: tem de sair em `impossiveis`, e só ele."""
    niveis = {"a": (0, 1), "b": (0, 1), "c": (0, 1)}
    restricoes = [pw.Restricao("b=1 exige c=1", ("b", "c"), lambda b, c: b != 1 or c == 1),
                  pw.Restricao("a=0 proíbe c=1", ("a", "c"), lambda a, c: not (a == 0 and c == 1))]
    m = pw.gerar(_fatores(niveis), forca=2, restricoes=restricoes)
    assert [dict(t) for t in m.impossiveis] == [{"a": 0, "b": 1}]

    def proibida(c):
        return (c.get("b") == 1 and c.get("c") == 0) or (c.get("a") == 0 and c.get("c") == 1) or \
            (c.get("a") == 0 and c.get("b") == 1)

    assert _nao_cobertas(m.casos, niveis, 2, proibida) == []
    assert all(r.admite(c) for r in restricoes for c in m.casos)


def test_niveis_1_e_true_sao_distintos():
    """True == 1 em Python; o gerador não pode dar um como cobertura do outro."""
    niveis = {"a": (1, True), "b": (0, 1)}
    m = pw.gerar(_fatores(niveis), forca=2)
    assert _nao_cobertas(m.casos, niveis, 2) == []
    assert len(m.casos) == 4


def test_determinismo_mesma_entrada_mesma_matriz_e_semente_muda_a_matriz(tmp_path):
    niveis = {f"f{i}": (0, 1, 2) for i in range(10)}
    a = pw.gerar(_fatores(niveis), semente=7)
    b = pw.gerar(_fatores(niveis), semente=7)
    c = pw.gerar(_fatores(niveis), semente=8)
    assert a.casos == b.casos
    assert a.casos != c.casos
    assert _nao_cobertas(c.casos, niveis, 2) == []
    arq1, arq2 = tmp_path / "m1.json", tmp_path / "m2.json"
    a.gravar(arq1, elemento="teste")
    b.gravar(arq2, elemento="teste")
    assert arq1.read_bytes() == arq2.read_bytes()
    dados = json.loads(arq1.read_text(encoding="utf-8"))
    assert dados["elemento"] == "teste" and dados["forca"] == 2 and dados["semente"] == 7
    assert dados["casos"] == a.casos


REFERENCIA = [
    {"a": 0, "b": "p", "c": False, "d": 1.5}, {"a": 0, "b": "q", "c": True, "d": 1.0},
    {"a": 1, "b": "p", "c": True, "d": 0.5}, {"a": 2, "b": "q", "c": False, "d": 0.5},
    {"a": 1, "b": "q", "c": False, "d": 1.5}, {"a": 2, "b": "p", "c": True, "d": 1.0},
    {"a": 2, "b": "p", "c": True, "d": 1.5}, {"a": 1, "b": "p", "c": False, "d": 1.0},
    {"a": 0, "b": "q", "c": True, "d": 0.5},
]


def test_matriz_de_referencia_igual_no_windows_e_no_linux():
    """Regressão do determinismo entre máquinas (não é oráculo de engenharia): a matriz desta entrada foi gravada no
    Linux (27/11/2026); o CI no Predator (Windows) tem de dar a mesma. Mudança no algoritmo atualiza o valor aqui, com
    a nota no diário."""
    niveis = {"a": (0, 1, 2), "b": ("p", "q"), "c": (False, True), "d": (0.5, 1.0, 1.5)}
    m = pw.gerar(_fatores(niveis), semente=pw.SEMENTE_PADRAO)
    assert _nao_cobertas(m.casos, niveis, 2) == []
    assert m.casos == REFERENCIA


def test_restricao_com_fator_inexistente_e_recusada():
    with pytest.raises(ValueError, match="inexistentes"):
        pw.gerar([pw.Fator("a", (0, 1))], restricoes=[pw.Restricao("x", ("z",), lambda z: True)])


def test_fator_com_niveis_repetidos_e_recusado():
    with pytest.raises(ValueError, match="repetidos"):
        pw.Fator("a", (1, 1))


def test_niveis_do_catalogo_pela_regra_do_plano():
    """Plano, C5: escolha = todas as opções; sim/não = os dois valores; número = mínimo, padrão e máximo admitidos."""
    from estructo.criterios import POR_CHAVE
    alfa = POR_CHAVE["pilares_alfa_b_caso_d"]
    assert pw.niveis_do_criterio(alfa) == alfa.opcoes
    altera = POR_CHAVE["pilares_m1d_min_altera_mb"]
    assert set(pw.niveis_do_criterio(altera)) == {True, False}
    assert pw.niveis_do_criterio(altera)[0] is altera.padrao
    k = POR_CHAVE["pilares_tolerancia_vertice"]          # 1,25 entre 1,0 e 3,0
    assert pw.niveis_do_criterio(k) == (k.minimo, k.padrao, k.maximo) == (1.0, 1.25, 3.0)
    a = POR_CHAVE["pilares_m1d_min_parcela_fixa"]        # padrão igual ao mínimo: não repete
    assert pw.niveis_do_criterio(a) == (0.015, 0.10)
    with pytest.raises(ValueError):
        pw.niveis_do_criterio(POR_CHAVE["pilares_bitolas_longitudinais"])   # lista: à mão no VI.5
    fs = pw.fatores_do_catalogo(["pilares_alfa_b_caso_d", "pilares_bitolas_longitudinais"],
                                niveis_manuais={"pilares_bitolas_longitudinais": [(10.0, 12.5), (16.0, 20.0)]})
    assert [f.nome for f in fs] == ["pilares_alfa_b_caso_d", "pilares_bitolas_longitudinais"]


@pytest.mark.propriedade
@given(st.lists(st.integers(min_value=1, max_value=4), min_size=2, max_size=7),
       st.integers(min_value=2, max_value=3), st.integers(min_value=0, max_value=10_000))
def test_propriedade_cobertura_completa_para_qualquer_conjunto_de_fatores(tamanhos, forca, semente):
    """C6 aplicado ao próprio gerador: qualquer conjunto de fatores, força e semente dá cobertura completa, e nenhum
    caso tem mais casos que o produto completo."""
    forca = min(forca, len(tamanhos))
    niveis = {f"f{i}": tuple(range(n)) for i, n in enumerate(tamanhos)}
    m = pw.gerar(_fatores(niveis), forca=forca, semente=semente, candidatos=5)
    assert _nao_cobertas(m.casos, niveis, forca) == []
    total = 1
    for n in tamanhos:
        total *= n
    assert len(m.casos) <= total
    assert len({tuple(c.values()) for c in m.casos}) == len(m.casos)   # sem caso repetido
