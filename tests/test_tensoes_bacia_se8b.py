"""SE.8b: tensões das estacas e bacia de recalques do modelo conjunto. Contas de equilíbrio, de seção cheia e de Mindlin refeitas aqui."""
import math

import numpy as np
import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import tensoes as te
from estructo.modelo import Criterio
from tests.test_modelo_conjunto_se7 import quatro, resolver
from tests.test_portico_blocos_vizinhos_se3d import edificio, furo
from tests.test_portico_molas_reacoes_se3e import PESO

D = 0.40                                  # m, das estacas


def uma(carga):
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    return mc.calcular(projeto, ed, resolver({"PP": [(0.0, carga)], "Variável": [(0.0, 0.0)]}))


def test_atrito_e_ponta_equilibram_a_carga():
    """Σ τ·π·D·h + qp·π·D²/4 = carga da cabeça, com pouca carga (só atrito) e com carga além da resistência lateral (a ponta leva o excesso)."""
    [lugar] = uma(100.0).lugares.values()
    lateral = lugar.fonte.lateral
    for fator, com_ponta in ((0.5, False), (1.3, True)):
        m = uma(fator * lateral)
        [e] = m.elementos
        t = te.da_estaca(m, e.id, 0)
        carga = fator * lateral + PESO
        no_fuste = sum(x.atrito * math.pi * D * (x.ate - x.de) for x in t.trechos)
        assert no_fuste + t.ponta.valor * math.pi * D ** 2 / 4 == pytest.approx(carga, rel=1e-6)
        assert (t.ponta.valor > 0.0) == com_ponta
        if com_ponta:
            assert t.ponta.valor == pytest.approx((carga - lateral) / (math.pi * D ** 2 / 4), rel=1e-6)
            assert all(x.mobilizado == pytest.approx(1.0, rel=1e-6) for x in t.trechos)
        else:
            assert all(x.mobilizado == pytest.approx(carga / lateral, rel=1e-6) for x in t.trechos)


def test_ruptura_soma_a_capacidade():
    m = uma(200.0)
    [e] = m.elementos
    t = te.da_estaca(m, e.id, 0)
    assert sum(x.ruptura * math.pi * D * (x.ate - x.de) for x in t.trechos) == pytest.approx(e.capacidade.atrito, rel=1e-6)
    assert t.ponta_ruptura * math.pi * D ** 2 / 4 == pytest.approx(e.capacidade.ponta, rel=1e-6)


def test_concreto_na_secao_cheia():
    """σ = N/A ± 32·M/(π·D³) em cada nó, com a normal dos trechos vizinhos; a extrema da envoltória é a maior de todas."""
    _ed, _p, m = quatro({"PP": [(150.0, 1000.0)], "Variável": [(40.0, 200.0)]})
    [e] = m.elementos
    esf = m.esforcos(e.id, "CAR1")[0]
    a, w = math.pi * D ** 2 / 4, math.pi * D ** 3 / 32
    momento = [math.hypot(x, y) for x, y in zip(esf.mx, esf.my)]
    maior = max(esf.n[min(max(k + v, 0), len(esf.n) - 1)] / a + momento[k] / w for k in range(len(esf.z)) for v in (-1, 0))
    menor = min(esf.n[min(max(k + v, 0), len(esf.n) - 1)] / a - momento[k] / w for k in range(len(esf.z)) for v in (-1, 0))
    t = te.da_estaca(m, e.id, 0)
    assert (t.concreto_max.valor, t.concreto_min.valor) == pytest.approx((maior, menor), rel=1e-9)
    assert te.da_estaca(m, e.id, 0, "ELU2").concreto_max.combinacao == "ELU2"


def test_estaca_tracionada_so_no_atrito():
    _ed, _p, m = quatro({"PP": [(600.0, 200.0)], "Variável": [(0.0, 0.0)]})
    [e] = m.elementos
    i = min(range(4), key=lambda i: e.estacas[i].nk_min)
    assert e.estacas[i].nk_min < 0.0
    t = te.da_estaca(m, e.id, i)
    assert t.ponta.valor == 0.0 and all(x.atrito < 0.0 for x in t.trechos)
    ruptura = sum(x.ruptura * math.pi * D * (x.ate - x.de) for x in t.trechos)
    # a das molas, com uma leitura do SPT por metro contado da cabeça (D-2796), que não está num metro inteiro da sondagem
    assert ruptura == pytest.approx(0.7 * m.lugares[e.id].fonte.lateral, rel=1e-6)
    assert sum(x.atrito * math.pi * D * (x.ate - x.de) for x in t.trechos) == pytest.approx(e.estacas[i].nk_min, rel=1e-6)


def test_terreno_na_borda_da_estaca_isolada():
    """Uma estaca só no atrito: o recalque do terreno na borda da ponta é o da cabeça, pela mola, menos o encurtamento do fuste."""
    m = uma(150.0)
    [e] = m.elementos
    q, fonte, s = 150.0 + PESO, m.lugares[e.id].fonte, e.estacas[0]
    assert q < fonte.lateral
    w = ba.do_terreno(m, [(s.x + D / 2, s.y), (s.x, s.y)], ba.cargas(m, [("CAR1", mbl.MINIMO)]), ba.cota_das_pontas(m))
    assert w[0] == pytest.approx([e.recalque - q * fonte.encurtamento()[0]] * 2, rel=1e-4)


@pytest.mark.parametrize("horizontal, tracao", [(20.0, False), (100.0, True)])
def test_terreno_soma_as_quatro_estacas_por_mindlin(horizontal, tracao):
    """Num ponto a 3 m de uma estaca: Σ Pi·(recalque direto da estaca i, sem a curva interpolada); a tracionada não levanta o terreno."""
    _ed, _p, m = quatro({"PP": [(horizontal, 500.0)], "Variável": [(0.0, 0.0)]})
    [e] = m.elementos
    fonte, ponto = m.lugares[e.id].fonte, (e.estacas[0].x + 3.0, e.estacas[0].y + 0.4)
    esperado = 0.0
    for s, v in zip(e.estacas, m.esforcos(e.id, "CAR1")):
        assert v.n[0] < fonte.lateral
        esperado += max(v.n[0], 0.0) * fonte.recalques([math.dist(ponto, (s.x, s.y))])[0][0]
    assert (min(v.n[0] for v in m.esforcos(e.id, "CAR1")) < 0.0) == tracao
    w = ba.do_terreno(m, [ponto], ba.cargas(m, [("CAR1", mbl.MINIMO)]), ba.cota_das_pontas(m))
    assert w[0, 0] == pytest.approx(esperado, rel=1e-4)


def test_recalque_no_eixo_do_bloco_rigido():
    """O bloco é rígido: no eixo do pilar, a média das quatro cabeças; numa cabeça, o recalque dela."""
    _ed, _p, m = quatro({"PP": [(100.0, 1000.0)], "Variável": [(0.0, 200.0)]})
    [e] = m.elementos
    cabecas = [float(v.recalque[0]) for v in m.esforcos(e.id, "CAR1")]
    b = ba.calcular(m)
    assert b.pilares[0].ponto.w == pytest.approx(sum(cabecas) / 4, rel=1e-6) and max(cabecas) > 1.05 * min(cabecas)
    for s, w in zip(e.estacas, cabecas):
        assert m.recalque_em(e.id, (s.x, s.y), "CAR1") == pytest.approx(w, rel=1e-9)
    assert b.distorcoes == () and b.w.shape == (31, 31) and b.w.max() < max(cabecas)
    assert ba.calcular(m) is b


def test_curvas_de_nivel():
    assert [ba.passo_das_curvas(v) for v in (6.0, 7.0, 0.47, 0.0)] == pytest.approx([1.0, 2.0, 0.1, 1.0])
    _ed, _p, m = quatro()
    b = ba.calcular(m)
    curvas, casas = ba.curvas(b)
    assert 2 <= len(curvas) <= 6 and all(1000 * b.w.min() < k < 1000 * b.w.max() for k in curvas) and casas >= 0
    for nivel, segmentos in curvas.items():                      # sobre a curva, o recalque é o nível dela
        (x, y), _q = segmentos[0]
        em_x = [np.interp(x, b.xs, linha) for linha in b.w]
        assert 1000 * np.interp(y, b.ys, em_x) == pytest.approx(nivel, rel=1e-6)


def test_distorcao_entre_dois_blocos():
    """Dois blocos de uma estaca a 3 m: β = |w1 − w2| ÷ 3 na combinação que dá o maior, com w das cabeças; o limite é o do critério."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 3.0)
    projeto.criterios.append(Criterio("fundacoes_distorcao_limite", 1000.0, "edifício", ed.id))
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 400.0), (0.0, 50.0)], "Variável": [(0.0, 100.0), (0.0, 0.0)]}))
    w = [float(m.esforcos(e.id, "CAR1")[0].recalque[0]) for e in m.elementos]
    [d] = ba.calcular(m).distorcoes
    assert (d.combinacao, d.distorcao.distancia) == ("CAR1", pytest.approx(3.0)) and {d.a, d.b} == {"P1", "P2"}
    assert d.distorcao.dw == pytest.approx(abs(w[0] - w[1]), rel=1e-6) and d.distorcao.beta == pytest.approx(abs(w[0] - w[1]) / 3.0, rel=1e-6)
    assert ba.calcular(m).limite == pytest.approx(1 / 1000) and d.distorcao.ok == (d.distorcao.beta <= 1 / 1000)
    elu = ba.calcular(m, "ELU1")
    assert ba.calcular(m).servico and not elu.servico and elu.distorcoes[0].distorcao.dw > d.distorcao.dw
