"""Viga inclinada (rampa), pedido do Eng. Rodrigo (18/11/2026) com o exemplo VR3 do escritório (fora do repositório,
`privado/REF-PRANCHAS/EXEMPLO-VIGA-INCLINADA-18-11.dxf`): rampa 25/50 descendo 6,29°, a elevação inteira inclinada.

Oráculo à mão:
- desnível do topo: dfs = 0 no início e dfs_fim = 1,0 m (para baixo) em 10 m de planta → α = atan(−1/10) = −5,7106°;
- verdadeira grandeza: k = 1/cos α = √(1 + 0,1²) = 1,0049876; a face s = 4,9 m da planta vai a 4,92444 m; o diagrama
  em x = 2,5 vai a 2,51247;
- desenho (VR3: textos a 353,71° com α = −6,29°; pilares e linhas auxiliares na vertical; x da projeção): os textos das
  barras a α, o nome do pilar a 0°, as linhas auxiliares das faces verticais, o trecho reto da barra rebatida com a
  inclinação tan α = −0,1 e com a projeção horizontal = comprimento · cos α.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import entrada as en
from estructo.vigas import esforcos as esf
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

ALFA = math.atan(-0.1)
K = math.sqrt(1.01)


def test_inclinacao_pelo_desnivel_das_pontas():
    assert en.inclinacao_da_viga(SimpleNamespace(dfs=0.0, dfs_fim=1.0), 10.0) == pytest.approx(math.radians(-5.7106),
                                                                                                abs=1e-6)
    assert en.inclinacao_da_viga(SimpleNamespace(dfs=0.3, dfs_fim=None), 10.0) == 0.0


def test_verdadeira_grandeza_da_entrada_e_dos_esforcos():
    e = en.em_verdadeira_grandeza(_viga([0.0, 5.0]), ALFA)
    assert e.inclinacao == ALFA
    assert e.apoios[1].s0 == pytest.approx(4.9 * K)
    assert e.vaos[0].s1 == pytest.approx(4.9 * K) and e.comprimento == pytest.approx(5.0 * K)
    assert any("D-417" in a for a in e.avisos)
    es = esf.em_verdadeira_grandeza(EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), K)
    d0 = _biapoiada(20.0, 5.0)
    i = d0.x.index(2.5)
    assert es.diagramas[0].x[i] == pytest.approx(2.51247, abs=1e-5) and es.diagramas[0].m[i] == d0.m[i]


@pytest.fixture(scope="module")
def desenho():
    from estructo.aplicacoes import viga_desenho as vd
    ent = en.em_verdadeira_grandeza(_viga([0.0, 5.0]), ALFA)
    res = dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0 * K),)), _par())
    arm = am.armar_viga(res)
    return vd, vd.documento(res, arm), arm


def test_textos_das_barras_inclinados_e_nome_do_pilar_na_horizontal(desenho):
    _vd, doc, _arm = desenho
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    chamadas = [t for t in textos if t.texto.startswith("C=") and t.pontos[0][0] < 5.5]
    assert chamadas and all(t.angulo == pytest.approx(ALFA) for t in chamadas)
    assert all(t.angulo == pytest.approx(0.0) for t in textos if t.texto in ("P1", "P2", "Corte A"))


def test_faces_verticais_e_barra_rebatida_na_inclinacao(desenho):
    vd, doc, arm = desenho
    faces = [o.primitiva for o in doc.objetos if o.nivel == vd.N_FACES and o.primitiva is not None]
    assert faces and all(abs(p.pontos[0][0] - p.pontos[1][0]) < 1e-9 for p in faces)
    rebatidas = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"]
    assert rebatidas
    for f in rebatidas:
        pts = f.pontos
        k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        assert (y1 - y0) / (x1 - x0) == pytest.approx(-0.1, abs=1e-9)


def test_detalhe_guarda_a_inclinacao_para_os_diagramas_do_editor(desenho):
    """V.8a: a face de dentro do apoio da direita, em s no cálculo, sai em s·cos α no desenho."""
    vd, doc, _arm = desenho
    assert doc.aplicacao["inclinacao"] == pytest.approx(ALFA)
    xs = [p[0] for o in doc.objetos if o.nivel == vd.N_FACES and o.primitiva is not None for p in o.primitiva.pontos]
    s = doc.aplicacao["apoios_elevacao"][1]["s0"]
    assert abs(s - s * math.cos(ALFA)) > 0.01 and min(abs(x - s * math.cos(ALFA)) for x in xs) < 1e-3
