"""BE.2 (D-2093): a laje sobre base elástica vai ao TQS na ida (ponte sem perda, pedido do Eng. Rodrigo de 05/12/2026).

No TQS a laje guarda «Laje sobre base elástica» e a mola de translação por nó em tf/m (`Slab.slabGrid`: elstBase,
elstBaseTzSpring, elstBaseTxSpring, elstBaseTySpring; TQSModel.py 2.1.7, classe SlabGrid; o «BEL k, kx, ky» do LDF). A
ajuda do TQS manda converter a rigidez por área em valor por nó pelo espaçamento das barras da grelha.

Oráculos à mão (malha padrão do Estructo, `grelha_espacamento_macica` = 0,35 m → área de um nó interno 0,1225 m²):
- BEL digitado 4903,325 kN/m (500 tf/m), kx = ky = 0: vai 500 tf/m por nó, 0, 0.
- kv digitado 4 kgf/cm³ = 4000 tf/m³: 4000 × 0,1225 = 490 tf/m por nó.
- tensão admissível 2 kgf/cm² (196,133 kPa) pela tabela do escritório (Morrison, 1993: 2,00 kgf/cm² → 4,00 kgf/cm³):
  kv = 4000 tf/m³ → 490 tf/m por nó (o mesmo do anterior).
- kv pelo NSPT sem sondagem no edifício: sem kv; com o BEL digitado vai o BEL, sem ele a laje vai sem base elástica.
"""
from __future__ import annotations

import pytest

from estructo.modelo import elementos as el
from estructo.tqs import ida
from estructo.unidades import KN_POR_TF
from tests.test_tqs_ponte_fundacoes_pb2 import mt
from tests.test_vi5b_mesa_macica import _edificio

KGF_CM3 = 1000.0 * KN_POR_TF       # kN/m³ por kgf/cm³ (1 kgf/cm³ = 1000 tf/m³)
KGF_CM2 = 10.0 * KN_POR_TF         # kPa por kgf/cm² (1 kgf/cm² = 10 tf/m²)


def _ed(**campos):
    _, ed = _edificio("VI")
    piso = ed.pavimentos[1]
    piso.vigas = [v for v in piso.vigas if v.nome != "V6"]
    laje = el.Laje("L1", contorno=[(0., 0.), (8., 0.), (8., 8.), (0., 8.)], espessura=0.12)
    for k, v in campos.items():
        setattr(laje, k, v)
    piso.lajes = [laje]
    return ed


def _laje_no_pacote(ed):
    pac = ida.pacote(ed)
    return next(lj for p in pac["plantas"] for lj in p["lajes"] if lj["nome"] == "L1"), pac


def test_bel_digitado_vai_no_pacote_e_na_montagem():
    lj, pac = _laje_no_pacote(_ed(base_elastica=500.0 * KN_POR_TF, base_elastica_horizontal=[10.0 * KN_POR_TF, 0.0]))
    assert lj["base_elastica"] == pytest.approx([500.0, 10.0, 0.0])
    ops, _ = mt.plano(pac)
    i_laje = next(i for i, op in enumerate(ops) if op[0] == "laje" and op[2] == "L1")
    bel = [(i, op) for i, op in enumerate(ops) if op[0] == "laje_base_elastica"]
    assert len(bel) == 1 and bel[0][0] > i_laje                 # depois da laje criada
    assert bel[0][1][1:3] == ("Piso 1", "L1")
    assert bel[0][1][3:] == pytest.approx((500.0, 10.0, 0.0))
    assert "sobre base elástica, molas por nó Tz 500" in mt.texto_do_plano(ops, [])
    assert not any("ainda não o grava" in a for a in pac["avisos"])


@pytest.mark.parametrize("campos", [{"base_elastica_kv": 4.0 * KGF_CM3},
                                    {"base_elastica_tensao_admissivel": 2.0 * KGF_CM2}])
def test_kv_vira_mola_por_no_pela_malha(campos):
    lj, pac = _laje_no_pacote(_ed(base_elastica=500.0 * KN_POR_TF, **campos))   # o kv manda sobre o BEL
    assert lj["base_elastica"] == pytest.approx([490.0, 0.0, 0.0])
    assert any("L1: base elástica com kv" in a and "490 tf/m por nó" in a for a in pac["avisos"])


def test_nspt_sem_sondagem():
    lj, pac = _laje_no_pacote(_ed(base_elastica_nspt=True))
    assert "base_elastica" not in lj
    assert any("sem base elástica (D-2093)" in a for a in pac["avisos"])
    lj, _ = _laje_no_pacote(_ed(base_elastica_nspt=True, base_elastica=500.0 * KN_POR_TF))
    assert lj["base_elastica"] == pytest.approx([500.0, 0.0, 0.0])


def test_laje_comum_nao_leva_base_elastica():
    lj, pac = _laje_no_pacote(_ed())
    assert "base_elastica" not in lj
    assert not [op for op in mt.plano(pac)[0] if op[0] == "laje_base_elastica"]


class _Grelha:
    elstBase, elstBaseTzSpring, elstBaseTxSpring, elstBaseTySpring = 0, 0.0, 0.0, 0.0


class _Laje:
    def __init__(self):
        self.slabGrid = _Grelha()


def test_montador_grava_na_slabgrid_da_laje():
    laje, log = _Laje(), []
    m = mt.Montador.__new__(mt.Montador)
    m.log = log.append
    m._base_elastica(laje, ("laje_base_elastica", "Piso 1", "L1", 490.0, 1.0, 2.0))
    g = laje.slabGrid
    assert (g.elstBase, g.elstBaseTzSpring, g.elstBaseTxSpring, g.elstBaseTySpring) == (1, 490.0, 1.0, 2.0)
    assert "laje L1 sobre base elástica" in log[0]
    m._base_elastica(None, ("laje_base_elastica", "Piso 1", "L2", 490.0, 0.0, 0.0))   # laje que não nasceu
    assert "AVISO laje L2 sem base elástica" in log[1]


def test_painel_da_laje_mostra_e_grava_a_base_elastica():
    from estructo_ui.janelas import elementos as jel
    chaves = [p.chave for p in jel.DESCRICAO_LAJE.do_grupo("Base elástica")]
    assert chaves == ["base_elastica_adotada", "base_elastica_kv", "base_elastica_tensao_admissivel",
                      "base_elastica_nspt", "base_elastica", "base_elastica_kx", "base_elastica_ky"]
    assert "Base elástica" in jel.DESCRICAO_LAJE_NERVURADA.grupos()
    laje = el.Laje("L1", contorno=[(0., 0.), (8., 0.), (8., 8.), (0., 8.)], espessura=0.12)
    a = jel.AtributosLaje(laje)
    adotada = jel.DESCRICAO_LAJE.do_grupo("Base elástica")[0].calcular
    assert adotada(a) == "Não (laje comum)"
    a["base_elastica"] = 4903.325
    assert adotada(a).startswith("Mola por nó digitada")
    a["base_elastica_nspt"] = True
    assert "NSPT" in adotada(a)
    a["base_elastica_tensao_admissivel"] = 196.133
    assert "tensão admissível" in adotada(a)
    a["base_elastica_kv"] = 40000.0
    assert adotada(a).startswith("kv digitado")
    antes = laje.base_elastica_horizontal
    a["base_elastica_ky"] = 98.0665
    assert laje.base_elastica_horizontal == [0.0, 98.0665] and laje.base_elastica_horizontal is not antes
    assert (a["base_elastica_kx"], a["base_elastica_ky"]) == (0.0, 98.0665)
