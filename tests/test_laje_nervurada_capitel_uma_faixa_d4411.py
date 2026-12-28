"""D-4411 (VI.11l11): quando as nervuras que cruzam o capitel ficam na mesma faixa das outras, como o TQS V26.8.

Oráculo: FOR0006.FAP da EST-OP-LAJES-C50 (Cobertura, laje lisa de 21 × 13 m, capitéis de 2,40 m). As 19 nervuras em x formam uma faixa só, com
Mk = 12,3656 tf·m/m e As = 2,4031 cm² por nervura; as 33 em y, As = 1,8157. À mão, em kN·m por nervura (Mk × 0,1605 × 1,4 × 9,80665):
0,80 × 15,4570 × 2,20352 = 27,248, acima da média das 19 (22,8) e igual a 12,3656 × 2,20352 = 27,248.
O caso em que o TQS separa (EST-OP-GEOMETRIA-2) está em test_laje_nervurada_faixas_d2641.py.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import esforcos as es
from estructo.lajes import faixas as fxs
from estructo.lajes import nervurada as nv

KNM = 0.1605 * 1.4 * 9.80665
MK_X = [4.9113, 6.2695, 7.7440, 9.3169, 10.9641, 12.5579, 13.9537, 14.9703, 15.4570, 15.3534, 14.6733, 13.5425, 12.1693, 10.6962, 9.2450, 7.9334,
        6.7564, 5.6857, 4.7253]                                                  # tf·m/m, o de cada nervura no FAP
CAPITEL = (6.8, 4.8, 9.2, 7.2)
INTEREIXO = 0.6095


def test_a_regra_da_faixa_unica_com_os_momentos_do_tqs():
    linhas = [(i, i * INTEREIXO, m * KNM, None) for i, m in enumerate(MK_X)]
    (ids, a), = nv.agrupar_nervuras(linhas, "x", INTEREIXO, 0.80, 0.30, fxs.DEMAIS_MEDIA, 7.611)
    assert len(ids) == 19
    assert nv.md_da_nervura(a, 0.0) == pytest.approx(12.3656 * KNM, rel=1e-4)


def _cruz(x, y, a=0.7, b=1.4):
    return [(x - a, y - b), (x + a, y - b), (x + a, y - a), (x + b, y - a), (x + b, y + a), (x + a, y + a), (x + a, y + b), (x - a, y + b),
            (x - a, y + a), (x - b, y + a), (x - b, y - a), (x - a, y - a)]


def _cobertura(caso=""):
    """A Cobertura da EST-OP-LAJES-C50, ou uma variante dela que o TQS não tem."""
    import tools.obra_padrao_lajes_c50_tqs as op
    from estructo.lajes import processamento as pl
    from estructo.modelo.elementos import Abertura
    proj = op.projeto_lajes_c50()
    ed = proj.edificios[0]
    pav = ed.pavimentos[-1]
    laje = pav.lajes[0]
    if caso == "furo":                                        # 2 × 2 cubetas entre a borda e o primeiro capitel
        vazios = laje.nervura.vazios
        xs, ys = (sorted({round(v.centro[k], 4) for v in vazios}) for k in (0, 1))
        xs, ys = xs[4:6], ys[8:10]
        laje.nervura.vazios = [v for v in vazios if not (round(v.centro[0], 4) in xs and round(v.centro[1], 4) in ys)]
        pav.aberturas.append(Abertura(laje_id=laje.id, contorno=op._retangulo(xs[0] - 0.2, ys[0] - 0.2, xs[1] + 0.2, ys[1] + 0.2)))
    elif caso:
        if caso == "pilar girado":
            p7 = next(p for p in ed.pilares if p.nome == "P7")
            p7.angulo = math.radians(60)
            for lance in p7.lances:
                lance.b, lance.h = 0.25, 0.50
        capiteis = [_cruz(8.0, 6.0), _cruz(13.0, 6.0)] if caso == "cruz" else op._capiteis(ed)
        op._nervurar(laje, *op._obstaculos(ed, pav), capiteis)
    lp, = pl.processar_pavimento(proj, ed, pav.id).lajes.values()
    return lp


@pytest.fixture(scope="module")
def nervurada(lajes_padrao_tqs_d2463):
    return _cobertura().nervurada


@pytest.mark.lento
@pytest.mark.parametrize("direcao, quantas, as_tqs", [("x", 19, 2.4031), ("y", 33, 1.8157)])
def test_aco_das_nervuras_como_o_fap(nervurada, direcao, quantas, as_tqs):
    ns = [n for n in nervurada.nervuras[direcao] if not n.faixa and n.grupo is not None]
    assert [len(n.grupo.faixas) for n in ns] == [quantas] * quantas
    assert max(n.as_necessaria for n in ns) == pytest.approx(as_tqs, rel=0.02)


def _separa(monkeypatch, *barras):
    """`barras`: (coordenada, meio, largura em m ou None para a seção T, M+ de cálculo em kN·m), todas em x."""
    obj = [SimpleNamespace(id=i, tipo="grelha_laje", origem=[SimpleNamespace(elemento_id="L")], secao_id=i) for i in range(len(barras))]
    secoes = [SimpleNamespace(id=i, dimensoes=(("largura", 0.6095), ("h", 0.30)) if q[2] is None else (("b", q[2]), ("h", 0.30)))
              for i, q in enumerate(barras)]
    monkeypatch.setattr(es, "_direcao", lambda _b: "x")
    monkeypatch.setattr(es, "_alinhamento", lambda _s, b, *_a: barras[b.id][0])
    monkeypatch.setattr(cm, "estacoes", lambda *_a: [0, 1])
    monkeypatch.setattr(cm, "pontos_da_barra", lambda _s, i, _e: [(barras[i][1] - 0.1, barras[i][0]), (barras[i][1] + 0.1, barras[i][0])])
    monkeypatch.setattr(cm, "esforco_nas_combinacoes",                              # −My: positivo traciona embaixo
                        lambda _s, _r, _c, pedidos, _k: [[v for i, _e in pedidos for v in (20.0, -barras[i][3])]])
    proc = SimpleNamespace(snapshot=SimpleNamespace(secoes=secoes, barras=obj), resultados={}, combinacoes=[SimpleNamespace(finalidade=cb.ELU)])
    return nv.capitel_separa_nervuras(proc, SimpleNamespace(laje_id="L"), "x", [5.9, 6.5], [CAPITEL], INTEREIXO)


BOAS = [(5.9, 8.0, 0.348, -5.0), (6.5, 8.0, 0.348, -5.0)]


def test_junta_so_com_os_dois_sinais_medidos(monkeypatch):
    assert not _separa(monkeypatch, *BOAS)                                         # EST-OP-LAJES-C50: 34,8 cm, só momento negativo
    assert not _separa(monkeypatch, BOAS[0], (6.5, 8.0, 0.3657, 0.0))              # a mais larga lida sem separar
    assert _separa(monkeypatch, BOAS[0], (6.5, 8.0, 0.417, -5.0))                  # EST-OP-GEOMETRIA-2: 41,7 cm
    assert _separa(monkeypatch, BOAS[0], (6.5, 8.0, 0.348, 15.1))                  # momento positivo dentro do capitel


def test_linha_entre_as_nervuras_conta_no_momento_e_nao_na_largura(monkeypatch):
    assert not _separa(monkeypatch, *BOAS, (6.2, 8.0, 0.449, -5.0))
    assert _separa(monkeypatch, *BOAS, (6.2, 8.0, 0.348, 17.5))
    assert not _separa(monkeypatch, *BOAS, (6.2, 10.0, 0.348, 17.5))               # fora do capitel não conta


def test_sem_medida_fica_a_parte(monkeypatch):
    """Sem a grelha, com uma nervura sem barra maciça no capitel ou com a seção T dentro dele: a favor da segurança."""
    assert nv.capitel_separa_nervuras(None, None, "x", [6.0], [CAPITEL], INTEREIXO)
    assert _separa(monkeypatch, BOAS[0])
    assert _separa(monkeypatch, *BOAS, (6.5, 9.0, None, -5.0))


@pytest.mark.lento
@pytest.mark.parametrize("caso", ["cruz", "furo", "pilar girado"])
def test_fora_do_caso_lido_no_tqs_continua_a_parte(lajes_padrao_tqs_d2463, caso):
    """Capitel em cruz, furo na laje e pilar girado com momento positivo numa linha entre as nervuras: não há leitura do TQS que as junte."""
    alcance = 1.4 if caso == "cruz" else 1.2                  # m, meio capitel, em volta de y = 6
    ns = [n for n in _cobertura(caso).nervurada.nervuras["x"] if not n.faixa and n.grupo is not None]
    cruzam = [n for n in ns if abs(n.coord - 6.0) <= alcance]
    assert len(cruzam) >= 4
    assert all(abs(f.coord - 6.0) <= alcance for n in cruzam for f in n.grupo.faixas)
