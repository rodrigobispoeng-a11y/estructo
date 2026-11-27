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
