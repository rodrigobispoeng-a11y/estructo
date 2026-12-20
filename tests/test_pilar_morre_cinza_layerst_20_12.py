"""Pilar que morre em cinza escuro no PDF também com a layer renomeada (pedido do Eng. Rodrigo, 20/12/2026: na obra
real, com o LAYERST do escritório, P1/P7/P8 saíam pretos). Oráculo: a cor do critério, #727272, na hachura sólida
da layer do preenchimento do pilar, qualquer que seja o nome dela; a hachura sólida de outra layer segue preta."""
from __future__ import annotations

import copy

from ezdxf.addons.drawing.properties import RenderContext

from estructo.desenho import config_dwg as cd
from estructo.desenho import planta_dxf as pd
from estructo.desenho import saida_folha as sf

QUADRADO = (((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)),)


def _planta(nome_layer: str):
    config = copy.deepcopy(cd.padrao())
    config.partes["Pilar"]["preenchimento"].layer = nome_layer          # como o LAYERST faz (config_com_layerst)
    tracos = [pd.Traco("Pilar", "preenchimento", "hachura", QUADRADO, padrao="SOLID"),
              pd.Traco("Viga", "contorno", "hachura", QUADRADO, padrao="SOLID")]
    dxf, _rel = pd.gravar(tracos, config, unidade="cm", escala=50.0)
    return dxf


def _cores(dxf):
    regra = sf.regra_da_impressao(dxf, cinzas=True)
    ctx = RenderContext(dxf)
    saida = {}
    for e in dxf.modelspace().query("HATCH"):
        props = ctx.resolve_all(e)
        regra.enter_entity(e, props)
        saida[e.dxf.layer.upper()] = regra.cor_e_largura(props)[0].upper()
    return saida


def test_layer_padrao_continua_cinza():
    dxf = _planta("PILAR-PREENCHIMENTO")
    assert pd.camada_pilar_morre(dxf) == "PILAR-PREENCHIMENTO"
    assert _cores(dxf)["PILAR-PREENCHIMENTO"] == "#727272"


def test_layer_renomeada_pelo_layerst_sai_cinza():
    dxf = _planta("PILHACH")
    assert pd.camada_pilar_morre(dxf) == "PILHACH"
    cores = _cores(dxf)
    assert cores["PILHACH"] == "#727272"
    assert "#727272" not in [c for k, c in cores.items() if k != "PILHACH"]


def test_folha_da_planta_leva_a_layer_ao_pdf():
    from tests.test_carimbo_p7b import _projeto
    projeto, ed, _ = _projeto()
    folha, n = sf.dxf_da_folha_planta(projeto, ed, ed.folhas[0], _planta("PILHACH"), 50.0)
    assert pd.camada_pilar_morre(folha) == "PILHACH"
