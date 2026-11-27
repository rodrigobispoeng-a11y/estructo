"""Q.6f (E13, D-653): embutimento mínimo da estaca e altura mínima do bloco, como avisos da geometria (BLO-13)."""
from __future__ import annotations

from dataclasses import replace

from estructo.fundacoes.blocos import geotecnia as gt
from tests.test_blocos_bielas import bloco_quatro


def _avisos(b, **k):
    return gt.efeito_grupo(b, **k).avisos


def test_embutimento_e_altura_dentro_do_minimo_sem_aviso():
    b = bloco_quatro()                                    # embutimento 5 cm, h = 1,10 m
    assert not any("D-653" in a for a in _avisos(b))


def test_embutimento_abaixo_do_minimo():
    b = replace(bloco_quatro(), embutimento=0.03)
    (a,) = [a for a in _avisos(b) if "embutimento" in a]
    assert "3 cm" in a and "5 cm" in a
    assert any("embutimento" in a for a in _avisos(bloco_quatro(), embutimento_min=0.10))   # critério de 10 cm


def test_altura_abaixo_do_minimo():
    b = replace(bloco_quatro(), altura=0.35)
    (a,) = [a for a in _avisos(b) if "altura do bloco" in a]
    assert "0.35" in a and "0.40" in a
    assert not any("altura do bloco" in a for a in _avisos(b, altura_min=0.30))


def test_vai_para_os_avisos_e_nao_para_os_erros_da_central():
    from types import SimpleNamespace

    from estructo.fundacoes.blocos import central
    g = gt.efeito_grupo(replace(bloco_quatro(), embutimento=0.0, altura=0.30))
    erros, avisos = central._geometria(SimpleNamespace(grupo=g))
    assert not erros and sum("D-653" in a for a in avisos) == 2


def test_limites_pelos_criterios_de_fundacoes():
    """Decisão do Eng. Rodrigo (27/11/2026, D-653): 5 cm de embutimento, configurável nos critérios de Fundações; a
    altura mínima também. O cálculo do bloco usa os valores efetivos."""
    from estructo import criterios as cr
    from estructo.fundacoes.blocos.calculo import calcular_bloco
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo import Criterio
    assert (parametros().embutimento_min, parametros().altura_min) == (0.05, 0.40)
    assert "Fundações" in cr.POR_CHAVE["blocos_embutimento_min"].elementos
    crit = parametros([Criterio("blocos_embutimento_min", 0.10)])
    assert crit.embutimento_min == 0.10
    r = calcular_bloco(bloco_quatro(), [], crit)                 # embutimento 5 cm < 10 cm do critério
    assert any("embutimento" in a and "10 cm" in a for a in r.grupo.avisos)
