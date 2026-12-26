"""N.4c1: extrusão ao longo de caminho (varredura) criada por cliques na planta e no 3D, com o Enter.

Oráculos à mão (seção padrão 20 × 20 cm centrada no caminho, D-108, área 0,04 m², ū = 0: o volume é 0,04 × o
comprimento do caminho, as esquadrias não mudam nada):
- planta: (30; 0) → (34; 0) → (34; 3), comprimento 4 + 3 = 7 → 0,28 m³;
- 3D: (20; 2) → (22; 2) → (20; 5), comprimento 2 + √(2² + 3²) = 2 + √13 → 0,04·(2 + √13) m³.
"""
from __future__ import annotations

import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import volumetria as vol
from tests.test_cortes_edicao import _janela
from tests.test_volumetria_n2b import _vista_com_cliques


def test_campos_dos_pontos_da_varredura():
    campos = vol.campos_dos_pontos("Varredura", [(30.0, 0.0), (34.0, 0.0), (34.0, 3.0)])
    assert campos["origem"] == (30.0, 0.0) and campos["caminho"] == [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    assert campos["secao"] == vol.SECAO_PADRAO
    assert vol.campos_dos_pontos("Varredura", [(0.0, 0.0)]) is None                       # um ponto só
    assert vol.campos_dos_pontos("Varredura", [(0.0, 0.0), (2.0, 0.0), (1.0, 0.0)]) is None   # volta sobre si


def test_varredura_pela_planta_com_enter_e_desfazer(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.varredura")
    assert planta.comando == "vol_varredura"
    for p in ((30.0, 0.0), (34.0, 0.0), (34.0, 3.0)):
        planta.ponto_escolhido(p)
    assert tipo.volumetria == []                                     # espera o Enter
    planta.ponto_cursor = (36.0, 3.0)
    assert planta.previa_do_lancamento()[0] == "Volumetria:Varredura"
    planta._desenhar_previa()
    # caminho até o cursor (36; 3), faixa de 0,1 m para cada lado: x de 30 a 36 (pontas retas), y de −0,1 a 3,1
    r = planta.previa.path().boundingRect()
    assert (r.width(), r.height()) == pytest.approx((6.0, 3.2), abs=0.01)
    assert planta.concluir_e_selecionar()
    obj, = tipo.volumetria
    assert obj.tipo == "Varredura" and obj.origem == (30.0, 0.0) and gv.volume(obj) == pytest.approx(0.28)
    assert planta.comando is None                                    # volta ao Selecionar
    janela._selecionar_do_3d(frozenset({obj.id}))
    janela._aplicar_propriedades({"secao_texto": "-20;0 | 20;0 | 20;10 | -20;10"})   # 40 × 10 cm: 0,04 m² também
    assert obj.secao[1] == pytest.approx((0.2, 0.0)) and gv.volume(obj) == pytest.approx(0.28)
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert tipo.volumetria == []


def test_enter_com_um_ponto_continua_pedindo(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.varredura")
    planta.ponto_escolhido((30.0, 0.0))
    assert not planta.concluir_e_selecionar() and planta.comando == "vol_varredura" and tipo.volumetria == []


def test_varredura_no_3d_com_enter(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.varredura")
    vista = _vista_com_cliques(monkeypatch, janela, tipo, tipo.cota)
    assert vista.modo_volumetria == "Varredura"
    vista.clicar(1, 1)
    vista.clicar(3, 3)
    assert tipo.volumetria == [] and vista.previa_de_volumetria(4, 4)
    vista.clicar(4, 4)
    assert tipo.volumetria == []                                     # a varredura espera o Enter
    assert vista.concluir_volumetria()
    obj, = tipo.volumetria
    assert obj.tipo == "Varredura" and gv.volume(obj) == pytest.approx(0.04 * (2 + math.sqrt(13)))


def test_botao_no_ribbon():
    from estructo_ui.ribbon import ETAPAS
    ids = [i.id for etapa in ETAPAS for aba in etapa.abas for g in aba.grupos for i in g.itens]
    assert "volumetria.varredura" in ids
