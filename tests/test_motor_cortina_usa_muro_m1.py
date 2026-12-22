"""Revisão do código, item M1 (resto, 10/12/2026): onde as duas cópias do motor do MuroCalc eram iguais (unidades,
armadura, empuxo), a cortina usa o módulo do muro; depois, também secao, estacas, bloco_estacas, ancoragem,
esforcos, estabilidade e dimensionamento (a cópia do muro é a da cortina mais as peças no topo, com os ramos de
contrafortes e de troca para cortina de volta). Os testes dos dois motores (oráculos de livro do app, intactos)
continuam passando; aqui só se confere que é um módulo só e que um resultado de empuxo não mudou.
"""

import importlib

import pytest


@pytest.mark.parametrize("nome", ["unidades", "armadura", "empuxo", "secao", "estacas", "bloco_estacas", "ancoragem",
                                  "esforcos", "estabilidade", "dimensionamento"])
def test_cortina_e_muro_tem_um_modulo_so(nome):
    da_cortina = importlib.import_module(f"estructo.fundacoes.cortinas.motor.{nome}")
    do_muro = importlib.import_module(f"estructo.fundacoes.muros.motor.{nome}")
    assert da_cortina is do_muro


def test_rankine_ativo_pelo_caminho_da_cortina():
    """Ka de Rankine para φ = 30°, terrapleno horizontal e paramento vertical: tan²(45° − 15°) = 1/3 (Das, Fundamentos
    de Engenharia Geotécnica, cap. de empuxo de terra)."""
    from estructo.fundacoes.cortinas.motor import empuxo
    assert empuxo.ka_rankine(30.0) == pytest.approx(1.0 / 3.0, rel=1e-12)


def test_contrafortes_pelo_modulo_unico():
    """O ramo dos contrafortes (item 8.51) que a cópia do muro tinha cortado volta a funcionar pelo módulo único: o
    peso médio por metro entra nas forças verticais com o grupo dos contrafortes."""
    import copy

    from estructo.fundacoes.cortinas.motor import estabilidade, exemplos, project
    seg = copy.deepcopy(exemplos.projeto_exemplo("lint")["segments"][0])
    seg["section"]["contrafortes"] = dict(project.new_contrafortes(), enabled=True)
    grupos = [f["grupo"] for f in estabilidade.forcas_verticais(seg)]
    assert "concreto_contrafortes" in grupos


@pytest.mark.parametrize("nome", ["exigir_muro", "new_key", "new_drainage", "new_reinforcement", "new_foundation_soil",
                                  "new_foundation", "new_piles", "new_materials", "new_travamento", "BITOLAS",
                                  "FCK_MIN", "COVER_MIN_FREE", "COVER_MIN_SOIL", "REINFORCEMENT_POSITIONS"])
def test_construtores_do_trecho_vem_do_muro(nome):
    """O modelo da cortina usa os construtores e as tabelas do trecho do muro (uma cópia só); o que é da cortina, da
    planta e da validação do projeto inteiro continua no `project` dela."""
    from estructo.fundacoes.cortinas.motor import project
    from estructo.fundacoes.muros.motor import trecho
    assert getattr(project, nome) is getattr(trecho, nome)


def test_trecho_da_cortina_e_o_do_muro_mais_o_bloco_da_cortina():
    """`new_segment` e `new_criteria` da cortina são os do muro com o bloco `cortina` a mais, nada além disso."""
    from estructo.fundacoes.cortinas.motor import project
    from estructo.fundacoes.muros.motor import trecho
    seg = project.new_segment("T1")
    assert seg.pop("cortina") == project.new_cortina()
    crit = seg["criteria"]
    assert crit.pop("cortina") == project.new_criteria_cortina()
    assert seg == trecho.new_segment("T1")
