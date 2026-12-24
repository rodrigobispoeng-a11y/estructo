"""MF.8 e MF.5: o consolo da calculadora no MEF e a malha de aço nas áreas."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.concreto import consolo as cs
from estructo.mef import analise as an
from estructo.mef import armar, csfm
from estructo.mef import consolo as mc
from estructo.mef import exemplos_csfm as xc
from estructo.mef import modelo as mo


def test_malha_na_area_desvia_da_abertura():
    """Parede de 3 × 2 m com abertura de 1 × 1 m no meio e 5 cm até o eixo. Horizontais nas cotas 0,05 a 1,95 a cada 19 cm (11
    linhas); as cinco que cruzam a abertura com a folga (z de 0,45 a 1,55: as de 0,62 a 1,38) ficam em dois pedaços de 0,95 − 0,05 = 0,90 m. Comprimento: 6 · 2,90 + 5 · 2 · 0,90 = 26,4 m."""
    m = mo.Modelo(tipo=mo.PLANO)
    a = m.nova_area([(0, 0, 0), (3, 0, 0), (3, 0, 2), (0, 0, 2)])
    m.nova_area([(1, 0, .5), (2, 0, .5), (2, 0, 1.5), (1, 0, 1.5)], abertura=True)
    novas = armar.malha_nas_areas(m, [a.id], 8.0, 0.19, 0.05)
    retas = [r for x in novas for r in csfm.linhas(x)]
    horizontais = [(p, q) for p, q in retas if p[1] == q[1]]
    assert sum(q[0] - p[0] for p, q in horizontais) == pytest.approx(26.4, abs=1e-3)
    assert len({round(p[1], 4) for p, _ in horizontais}) == 11
    for p, q in retas:                                          # nada dentro da abertura com a folga
        for t in np.linspace(0.01, 0.99, 25):
            x, z = p + t * (q - p)
            assert not (0.951 < x < 2.049 and 0.451 < z < 1.549)
    with pytest.raises(mo.ModeloInvalido):
        armar.malha_nas_areas(m, [a.id], 8.0, 0.19, 1.2)


def test_malha_atravessa_a_divisa_entre_areas():
    """Duas áreas de 1,5 × 1 m coladas levam as mesmas barras de uma de 3 × 1 m."""
    def retas(*cortes):
        m = mo.Modelo(tipo=mo.PLANO)
        ids = [m.nova_area([(a, 0, 0), (b, 0, 0), (b, 0, 1), (a, 0, 1)]).id for a, b in zip(cortes, cortes[1:])]
        armar.malha_nas_areas(m, ids, 10.0, 0.20, 0.05)
        return sorted(tuple(np.round([*p, *q], 4)) for x in m.armaduras for p, q in csfm.linhas(x))
    assert retas(0, 3) == retas(0, 1.5, 3) and retas(0, 3)[0][2] == pytest.approx(0.05)


def test_replicar_leva_as_armaduras_da_area():
    m = mo.Modelo(tipo=mo.PLANO)
    a = m.nova_area([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)])
    m.nova_armadura((.05, 0, .05), (.95, 0, .05), 10.0, 2, 3, (0, 0, .2))
    m.nova_armadura((3, 0, .05), (4, 0, .05), 10.0)                 # fora da área: fica
    m.replicar(set(), {a.id}, (0, 0, 2.0), 2)
    assert [(x.p[2], x.vezes) for x in m.armaduras[2:]] == [(2.05, 3), (4.05, 3)]


@pytest.mark.parametrize("dados", [cs.DadosConsolo(), cs.DadosConsolo(h_misula=0.0, h_ponta=0.5, almofada=None, hg=20.0)])
def test_consolo_leva_as_cargas_e_o_aco_do_dimensionamento(dados):
    r = cs.calcular(dados)
    m = mc.modelo(r)
    lin = an.calcular(m)
    rx, _ry, rz, *_ = lin.reacao(mc.ULTIMA)[lin.apoiados].sum(axis=0)
    assert rz == pytest.approx(r.vd, rel=1e-6) and -rx == pytest.approx(r.hd, rel=1e-6)
    tirante = m.armaduras[0]
    assert tirante.n * math.pi * tirante.phi ** 2 / 400 == pytest.approx(r.as_ef, rel=1e-6)
    assert tirante.p[2] == pytest.approx(r.d) and tirante.q[0] == pytest.approx(dados.comprimento - dados.cobrimento)
    nos_estribos = [a for a in m.armaduras if a.phi == r.phi_transv and a.p[0] == a.q[0] and a.p[0] > 0]
    assert len(nos_estribos) >= r.n_transv


def test_consolo_que_atende_passa_da_combinacao_e_o_tirante_manda():
    """Dimensionado pelo limite do tirante, o consolo aguenta a combinação; com metade do tirante e sem costura, a carga última
    cai. No estado último o tirante escoa: σs ≥ fyd = 434,8 MPa."""
    r = cs.calcular(cs.DadosConsolo())
    m = mc.modelo(r)
    m.malha.tamanho = 0.05
    a = csfm.calcular(m, mc.ULTIMA)
    assert r.ok and 1.0 <= a.fator < 1.6
    e = csfm.EstadoArmado(a, len(a.fatores) - 1)
    s = [v for (b, _p, _q), v in zip(a.plana.segmentos, e.aco[1]) if b.dono == 1]
    assert max(s) >= 500 / 1.15
    m.armaduras[0].n = 1
    m.armaduras = [x for x in m.armaduras if x.phi != r.phi_cost or x.p[2] != x.q[2] or not 0 < x.p[2] < r.d]
    assert csfm.calcular(m, mc.ULTIMA).fator < 0.8 * a.fator


def test_estado_armado_mostra_o_campo_sem_passar_da_resistencia():
    m = xc.consolo_duplo("S1")
    r = csfm.calcular(m, "Referência")
    e = csfm.EstadoArmado(r, len(r.fatores) - 1)
    assert e.campo("uso").max() <= 100.0 + 1e-6 and e.campo("sc3").min() >= -31.2 - 1e-9 and e.campo("sc3").max() <= 1e-9
    assert len(e.campo("u")) == len(e.no) and e.principais()[1].min() < 0
    p, s = e.aco
    assert len(p) == len(s) == len(r.plana.segmentos)
    # ensaio de Geevar e Menon: 556 kN por placa; e a compressão na área da placa não passa de fc (13 · 13 cm · 31,2 MPa)
    P = 100.0 * r.fator
    assert 0.90 * 556 <= P <= 1.02 * 0.13 * 0.13 * 31200
