"""A tabela de consumo da planta de fôrmas sobre o carimbo (pedido do Eng. Rodrigo, 07/12/2026 12h53 Cuiabá: «deixe a
tabela de quantitativos alinhada sobre o carimbo», com a folha da locação marcada).

Oráculo (cálculo à mão): a planta sintética é um retângulo de 10 × 6 m e a tabela, um retângulo de 4 000 × 1 500 mm do
modelo nas camadas NOTA-CAIXA/NOTA-TEXTO, à direita da planta. Na escala 1:50 a tabela tem 80 mm de largura e, com o título (base em 6 100, 50 de altura), 1 650 mm do
modelo = 33 mm de altura no papel e fica
com o canto inferior direito em (direita do carimbo, topo do carimbo + afastamento/2).
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo


def _planta_com_tabela(desloc: float = 0.0):
    dxf = ezdxf.new("R2018")
    for camada in ("FORMA", "NOTA-CAIXA", "NOTA-TEXTO"):
        dxf.layers.add(camada)
    msp = dxf.modelspace()
    msp.add_lwpolyline([(0, 0), (10000, 0), (10000, 6000), (0, 6000)], close=True, dxfattribs={"layer": "FORMA"})
    x0 = 11000 + desloc
    msp.add_lwpolyline([(x0, 4500), (x0 + 4000, 4500), (x0 + 4000, 6000), (x0, 6000)], close=True,
                       dxfattribs={"layer": "NOTA-CAIXA"})
    msp.add_text("CONSUMO", dxfattribs={"layer": "NOTA-TEXTO", "height": 100, "insert": (x0 + 100, 5000)})
    msp.add_text("CONSUMO PREVISTO DE MATERIAIS", dxfattribs={"layer": "NOTA-TEXTO", "height": 50,
                                                            "insert": (x0 + 200, 6100)})
    # uma nota da planta nas mesmas camadas, longe da tabela: fica na planta (07/12/2026, folha do Tipo)
    msp.add_text("Modelo de teste", dxfattribs={"layer": "NOTA-TEXTO", "height": 100, "insert": (500, 500)})
    return dxf


def _gerar(ed, hist, pav, c):
    r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=lambda pid, n=None: (_planta_com_tabela(), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    return r.novas[0]


def test_separar_tabela():
    planta, tabela = plf.separar_tabela(_planta_com_tabela())
    assert {e.dxf.layer for e in planta.modelspace()} == {"FORMA", "NOTA-TEXTO"}
    assert [t.dxf.text for t in planta.modelspace().query("TEXT")] == ["Modelo de teste"]
    assert {e.dxf.layer for e in tabela.modelspace()} == {"NOTA-CAIXA", "NOTA-TEXTO"}
    so_planta = _retangulo(100, 100)
    assert plf.separar_tabela(so_planta) == (so_planta, None)


def test_tabela_vai_para_cima_do_carimbo_alinhada_pela_direita():
    projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    folha = _gerar(ed, hist, pav, c)
    docs = {d.id: d for d in ed.documentos}
    vistas = {docs[v.documento_id].tipo: v for v in fl.vistas_da_folha(ed, folha.id)}
    assert set(vistas) == {"planta_formas", "corte_esquematico", plf.TIPO_TABELA}
    planta = docs[vistas["planta_formas"].documento_id]
    assert {e.dxf.layer for e in plf.dxf_do_documento(planta).modelspace()} == {"FORMA", "NOTA-TEXTO"}
    v = vistas[plf.TIPO_TABELA]
    caixa = fl.caixa_no_papel(v, docs[v.documento_id])
    p = fl.papel_da_folha(folha, c)
    a = c.afastamento_moldura / 2
    assert caixa[2] == pytest.approx(p.carimbo[2])
    assert caixa[1] == pytest.approx(p.carimbo[3] + a)
    # 13h20 («mantenha a largura da tabela na mesma largura do carimbo»): 80 mm esticados à largura do carimbo
    assert caixa[0] == pytest.approx(p.carimbo[0]) and caixa[3] - caixa[1] == pytest.approx(33.0)   # 1 500 + título até 6 150: 1 650/50
    assert not [x for x in fl.problemas_da_folha(ed, folha, c) if "Consumo" in x]


def test_esticar_tabela_mantem_as_letras_e_centra_os_textos():
    from estructo.desenho.fonte_romans import largura_do_texto
    _p, tabela = plf.separar_tabela(_planta_com_tabela())
    txt = tabela.modelspace().query("TEXT")[0]
    centro = txt.dxf.insert.x + largura_do_texto("CONSUMO", 100) / 2          # 11 100 + meia largura
    plf.esticar_tabela(tabela, 8000.0)                                         # 4 000 → 8 000: fator 2 a partir de 11 000
    x0, _y0, x1, _y1 = plf._caixa_mm(tabela)
    assert (x0, x1) == pytest.approx((11000.0, 19000.0))
    assert txt.dxf.height == 100
    assert txt.dxf.insert.x + largura_do_texto("CONSUMO", 100) / 2 == pytest.approx(11000.0 + (centro - 11000.0) * 2)


def test_planta_refeita_atualiza_a_tabela():
    projeto, ed, pav, hist = _edificio()
    folha = _gerar(ed, hist, pav, CriteriosPranchas())
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    tabela = plf.tabela_da_planta(ed, planta)
    antes = plf.dxf_do_documento(tabela)
    hist.executar(plf.trocar_dxf(ed, planta.id, _planta_com_tabela(desloc=500.0)))
    assert {e.dxf.layer for e in plf.dxf_do_documento(planta).modelspace()} == {"FORMA", "NOTA-TEXTO"}
    depois = plf.dxf_do_documento(plf.tabela_da_planta(ed, planta))
    assert plf._caixa_mm(depois)[0] == pytest.approx(plf._caixa_mm(antes)[0] + 500.0)
    assert plf.mesmo_desenho(planta, _planta_com_tabela(desloc=500.0))
