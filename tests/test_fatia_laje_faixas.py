"""Fatia 4 de lajes (22/11/2026, escolha do Eng. Rodrigo: «faixas como o TQS»): faixas da grelha, agrupamento dos
positivos por %M1/%M2 e memória passo a passo.

Oráculos (sem o código do Estructo):

1. Agrupamento, exemplo numérico do TQS (docs.tqs.com.br id 3598, leitura da D-444): faixas de 0,50 m com
   m = 1,80; 2,50; 3,20; 3,10; 2,95 (na ordem da coordenada).
   Mmáx = 3,20; média = (1,80 + 2,50 + 3,20 + 3,10 + 2,95)/5 = 13,55/5 = 2,71;
   M̄ = máx(0,90 × 3,20; 2,71) = 2,88; Mlim = 2,88 × 1,05 = 3,024.
   Acima de Mlim: 3,20 e 3,10 → zona do máximo = essas duas, Md = 3,20; demais 1,80; 2,50; 2,95 → Md = 2,95.
2. Média governando: b = 1; 1; 1; 0,1 e m = 1; 1; 1; 0,5 → média = 3,05/3,1 = 0,98387 > 0,90;
   Mlim = 1,03306 > todas → zona = as três de m = 1, demais = a de 0,5.
3. Pico de uma faixa: refeito no teste pela superposição da biblioteca de combinações (`esforcos_combinados`, que
   combina caso a caso, outro caminho), m = −My/b, máximo entre as estações das barras do alinhamento e as ELU.
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import memoria as me
from estructo.lajes import processamento as lp

from test_fatia_laje_continuidade import caso_duas


def _f(coord, m, b=0.5):
    return fx.Faixa("x", coord, b, m)


def test_agrupamento_exemplo_tqs():
    g = fx.agrupar([_f(0, 1.80), _f(1, 2.50), _f(2, 3.20), _f(3, 3.10), _f(4, 2.95)], 0.90, 0.05)
    assert g.m_max == pytest.approx(3.20)
    assert g.media == pytest.approx(2.71)
    assert g.m_barra_media == pytest.approx(2.88)
    assert g.m_lim == pytest.approx(3.024)
    assert [f.m for f in g.zona_max] == [3.20, 3.10] and g.md_zona_max == pytest.approx(3.20)
    assert sorted(f.m for f in g.demais) == [1.80, 2.50, 2.95] and g.md_demais == pytest.approx(2.95)
    assert g.faixa_zona() == pytest.approx((1.75, 3.25))


def test_agrupamento_zona_continua_e_media_governando():
    g = fx.agrupar([_f(0, 3.2), _f(1, 2.0), _f(2, 3.1)])
    assert len(g.zona_max) == 3 and not g.demais          # a do meio entra na zona
    g = fx.agrupar([_f(0, 1, 1), _f(1, 1, 1), _f(2, 1, 1), _f(3, 0.5, 0.1)])
    assert g.m_barra_media == pytest.approx(3.05 / 3.1)
    assert g.m_lim == pytest.approx(3.05 / 3.1 * 1.05)
    assert [f.m for f in g.zona_max] == [1, 1, 1] and [f.m for f in g.demais] == [0.5]


@pytest.fixture(scope="module")
def duas():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    return proj, ed, ter, lp.processar_pavimento(proj, ed, ter.id)


def test_pico_das_faixas_contra_superposicao(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    snap, elu = res.grelha.snapshot, [c for c in res.grelha.combinacoes if c.finalidade == "ELU"]
    for d in ("x", "y"):
        g = l1.momentos.agrupamentos[d]
        assert g.m_max == pytest.approx(l1.momentos.positivo[d])          # o pico das faixas é o da laje
        pico = g.pico
        b = next(x for x in snap.barras if x.id == pico.barra_id)
        oraculo = max(-cm.esforcos_combinados(snap, res.grelha.resultados, c, e)[4] / b.largura_tributaria
                      for c in elu for e in cm.estacoes(snap, b.id))
        assert pico.m == pytest.approx(oraculo, rel=1e-9)
        assert pico.m_barra == pytest.approx(pico.m * pico.largura)
    # alinhamentos sem repetição e em ordem
    cs = [f.coord for f in l1.momentos.faixas["x"]]
    assert cs == sorted(set(cs))


def test_memoria_mostra_o_caminho_ate_a_armadura(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    itens = me.memoria_laje(l1, res.lajes)
    assert itens[0].titulo == "L1: dados"
    p = next(i for i in itens if i.papel == dm.PRINCIPAL)
    cam = l1.dimensionamento.camada(dm.PRINCIPAL)
    txt = "\n".join(p.linhas)
    assert "D-444" in txt and l1.momentos.agrupamentos[cam.direcao].pico.barra_id in txt
    assert f"As,ef = {cam.as_efetiva:.2f}".replace(".", ",") in txt and "OK" in txt
    cont = next(i for i in itens if i.papel == dm.NEGATIVA_CONTINUIDADE)
    assert "L2" in cont.titulo and "D-443" in "\n".join(cont.linhas)
    assert len([i for i in itens if i.papel]) == len(l1.dimensionamento.camadas)


def test_desenho_das_faixas(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    regs = fx.desenho_da_laje(l1, 0.25)
    cam = l1.dimensionamento.camada(dm.PRINCIPAL)
    g = l1.momentos.agrupamentos[cam.direcao]
    zmax = next(r for r in regs if r.chave == cam.direcao and r.zona == "máximo")
    assert zmax.md == pytest.approx(g.m_max) and zmax.d == cam.d
    assert zmax.as_ == pytest.approx(cam.as_necessaria)       # a camada usa o Md da zona do máximo
    demais = [r for r in regs if r.chave == cam.direcao and r.zona == "demais"]
    assert demais and all(r.md == pytest.approx(g.md_demais) and r.as_ <= zmax.as_ + 1e-9 for r in demais)
    # as regiões de uma direção cobrem as faixas sem sobrepor
    assert sum(len(r.alinhamentos) for r in regs if r.chave == cam.direcao) == len(g.faixas)
    assert {r.chave for r in regs if r.zona == "negativo"} == {c.lado for c in l1.dimensionamento.camadas
                                                                if c.face == dm.SUPERIOR}
