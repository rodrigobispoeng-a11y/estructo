"""Revisão do código, item M1 (resto, 10/12/2026): onde as duas cópias do motor do MuroCalc eram iguais (unidades,
armadura, empuxo), a cortina usa o módulo do muro. Os testes dos dois motores (oráculos de livro do app, intactos)
continuam passando; aqui só se confere que é um módulo só e que um resultado de empuxo não mudou.
"""

import importlib

import pytest


@pytest.mark.parametrize("nome", ["unidades", "armadura", "empuxo"])
def test_cortina_e_muro_tem_um_modulo_so(nome):
    da_cortina = importlib.import_module(f"estructo.fundacoes.cortinas.motor.{nome}")
    do_muro = importlib.import_module(f"estructo.fundacoes.muros.motor.{nome}")
    assert da_cortina is do_muro


def test_rankine_ativo_pelo_caminho_da_cortina():
    """Ka de Rankine para φ = 30°, terrapleno horizontal e paramento vertical: tan²(45° − 15°) = 1/3 (Das, Fundamentos
    de Engenharia Geotécnica, cap. de empuxo de terra)."""
    from estructo.fundacoes.cortinas.motor import empuxo
    assert empuxo.ka_rankine(30.0) == pytest.approx(1.0 / 3.0, rel=1e-12)
