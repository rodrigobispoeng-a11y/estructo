"""Detalhamento da passiva da viga protendida pelo motor e o diagrama decalado (18.3.2.3.1)."""

import numpy as np
import pytest

from estructo.protensao.vigacalc import armacao as am
from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import flexao as fx
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.protensao.vigacalc import protensao_passiva as pp


def test_decalar_desloca_o_diagrama_para_os_dois_lados():
    """Diagrama triangular com pico 4 em x = 50 e aℓ = 10: o decalado fica com o pico de 40 a
    60 e cada rampa deslocada de 10 para fora (conta à mão)."""
    x = np.arange(0.0, 101.0, 1.0)
    a = np.maximum(0.0, 4.0 - abs(x - 50.0) * 0.1)
    d = pp.decalar(x, a, np.full(len(x), 10.0))
    assert d[45] == pytest.approx(4.0) and d[60] == pytest.approx(4.0)
    assert d[30] == pytest.approx(a[40]) and d[75] == pytest.approx(a[65])
    assert np.all(d >= a)


def _tres_vaos():
    m = ef.Modelo([ef.Tramo(9.0, 2.5, 1.0), ef.Tramo(11.0, 2.5, 1.0), ef.Tramo(8.0, 2.5, 1.0)],
                  (ef.SIMPLES, ef.SIMPLES))
    return pc.dimensionar(m, fx.secao(25.0, 70.0), 35.0)


def test_barras_cobrem_o_diagrama_decalado():
    r = _tres_vaos()
    p = pp.detalhar(r, "V1", [("P1", 25.0), ("P2", 30.0), ("P3", 30.0), ("P4", 25.0)],
                    fck=35.0)
    assert p.cobre
    a = p.arm
    assert a.comprimento_total == pytest.approx(12.5 + 2800.0 + 12.5)
    # 18.3.2.4 a: pelo menos 2 barras de cada positivo chegam aos apoios
    inf = [q for q in a.posicoes if q.face == am.INFERIOR and "até os apoios" in q.descricao]
    assert len(inf) == 3 and all(q.qtd >= 2 for q in inf)
    # um trecho de estribos por tramo, entre as faces dos apoios
    assert [round(e.trecho, 1) for e in a.estribos] == [round(l0, 1) for l0 in a.vaos_livres]
    # h = 70 > 60: armadura de pele
    assert any(q.face == am.PELE for q in a.posicoes)
    assert a.cortes and all(c.barras for c in a.cortes)


def test_decalagem_aumenta_o_comprimento_das_barras():
    """Com aℓ maior, as barras cortadas ficam mais longas (o diagrama se abre)."""
    r = _tres_vaos()
    apo = [("P1", 25.0), ("P2", 30.0), ("P3", 30.0), ("P4", 25.0)]
    p1 = pp.detalhar(r, "V1", apo, fck=35.0)
    r.cortante.al[:] = [x * 0.5 for x in r.cortante.al]
    p2 = pp.detalhar(r, "V1", apo, fck=35.0)
    soma = lambda p: sum(q.reto * q.qtd for q in p.arm.posicoes if q.face == am.SUPERIOR
                         and "negativo" in q.descricao)
    assert soma(p1) > soma(p2)
