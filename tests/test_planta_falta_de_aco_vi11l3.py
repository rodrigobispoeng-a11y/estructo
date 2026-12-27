"""VI.11l3: a planta de lajes mostra as barras que não cobrem o aço necessário, e não só os avisos da laje.

À mão: ø 20 a cada 10 cm dá 3,1416/0,10 = 31,4 cm²/m; ø 12,5 a cada 10 cm, 1,2272/0,10 = 12,3 cm²/m."""
from __future__ import annotations

from types import SimpleNamespace as Obj

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import dimensionamento as dm
from estructo.lajes import lisa


def _laje(as_pilar, as_borda):
    pilar = lisa.FaixaPilar("P6", "x", "pilar", 4.72, 6.80, 7.8, 8.2,
                            dm.Camada(dm.NEGATIVA_PILAR, "x", dm.SUPERIOR, as_calc=as_pilar, bitola=20.0, espacamento=0.10), (5.0, 11.0))
    borda = lisa.FaixaPilar("borda x1", "x", "borda", 5.0, 6.0, 20.9, 21.1,
                            dm.Camada(dm.NEGATIVA_BORDA, "x", dm.SUPERIOR, "x1", as_calc=as_borda, bitola=12.5, espacamento=0.10), (18.0, 21.0))
    posicoes = lisa.posicoes([pilar, borda])
    posicoes[1].faixas[0].chave = "x1:5.000"            # como a planta grava a faixa de borda
    return Obj(nome="L1", faixas_pilar=[pilar, borda], armacao=Obj(posicoes=posicoes),
               dimensionamento=Obj(camadas=[pilar.camada, borda.camada]))


def test_so_as_barras_que_nao_cobrem_o_necessario():
    lp = _laje(68.4, 25.1)
    pilar, borda = (ld.faltas_de_aco(lp)[id(p.faixas[0])] for p in lp.armacao.posicoes)
    assert pilar[0] == "P6, direção x" and pilar[1:] == pytest.approx((68.4, 31.4), abs=0.05)
    assert borda[0] == "borda da direita, direção x" and borda[1:] == pytest.approx((25.1, 12.3), abs=0.05)
    assert ld.faltas_de_aco(_laje(31.4, 12.2)) == {}


@pytest.fixture(scope="module")
def negativa(lajes_padrao_tqs_d2463):
    from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50
    proj = projeto_lajes_c50()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    docs, _avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    return {d.nome: d for d in docs}


@pytest.mark.lento
def test_marca_na_chamada_e_quadro_abaixo_da_planta(negativa):
    doc = negativa["Tipo - Armadura negativa"]
    textos = {o.anotacao.texto: o.anotacao for o in doc.objetos if o.anotacao is not None}
    assert textos[ld.TITULO_FALTA].altura_texto == 4.0
    linha = next(t for t in textos if t.startswith("(*) L1, P6, direção x"))
    assert "com 31,4 cm²/m, necessário 68," in linha
    marcados = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.texto_adicional == ld.MARCA_FALTA]
    assert {f.bitola for f in marcados} == {20.0, 12.5}
    base = min(p[1] for f in (o.ferro for o in doc.objetos if o.ferro is not None) for p in f.pontos)
    assert textos[ld.TITULO_FALTA].pontos[0][1] < base


@pytest.mark.lento
def test_sem_falta_a_planta_nao_ganha_quadro(negativa):
    doc = negativa["Tipo - Armadura positiva"]
    assert not any(o.anotacao is not None and o.anotacao.texto == ld.TITULO_FALTA for o in doc.objetos)
