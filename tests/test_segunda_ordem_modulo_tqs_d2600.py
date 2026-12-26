"""D-2600 (VI.11d3c11, 23/12/2026): γz, FAVt e P-Δ com o módulo do concreto como o TQS (E em tf/m² com 1 tf = 10 kN e as
cargas em tf de 9,80665 kN): os deslocamentos da 2ª ordem global × 10/9,80665 = 1,019716.

Oráculos:
- Leitura do TQS (EST-OP-CARGAS-16B, FOR0001.POR/.RSX e PORALF.LST, 21/12/2026): E das vigas C30 2,952E6 e dos pilares C40
  3,506E6 tf/m²; vento a 90° com topo 320,565 mm, M2 = 805,6 e M1 = 7230,2 tf·m, γz 1,165; a 0°, 299,5 e 2826,3, γz 1,156.
  O Estructo, com o módulo da 8.2.8 no mesmo pórtico: topo 314,677 mm; M2 791,10 e 294,15; M1 7232,44 e 2827,31.
- Conta à mão no pilar em balanço de `test_estabilidade_favt` (P no topo, vento F): M2 = 1,019716·P·F·L³/(3·EI). No P-Δ
  com a matriz «corda» e só o vento horizontal, K + KG(k·N) no balanço dá u = u1/(1 − k·N·u1/(F·L)) e RM2M1 = 1 + k·N·u/(F·L)
  = 1/(1 − k·N·u1/(F·L)): o de E dividido por k.
"""
from dataclasses import replace

import pytest
from test_estabilidade_favt import EI, G, L, _modelo

from estructo import criterios as cr
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.analitico import p_delta as pd
from estructo.fundacoes.blocos import cargas as cb
from estructo.normas.materiais_6118 import modulo_secante

K = 10.0 / 9.80665


def _com(ligado, **kw):
    s, _r = _modelo(**kw)
    s = ct.com_hash(replace(s, parametros=tuple(x for x in s.parametros if x.chave != "segunda_ordem_modulo_tf_tqs")
                            + (ct.Parametro("segunda_ordem_modulo_tf_tqs", float(ligado), "teste"),)))
    return s, cm.resolver_casos(s)


def test_modulo_do_tqs_e_o_da_norma_em_tf_de_10_kn():
    # .POR do TQS, Secante+10% (NBR 6118, 8.2.8): 1,1·Ecs em MPa × 1000/10
    assert 1.1 * modulo_secante(30.0) * 100.0 == pytest.approx(2.952e6, rel=2e-4)
    assert 1.1 * modulo_secante(40.0) * 100.0 == pytest.approx(3.506e6, rel=2e-4)


@pytest.mark.parametrize("m2, m1, m2_tqs, m1_tqs, gz_tqs", [(791.10, 7232.44, 805.6, 7230.2, 1.165),
                                                            (294.15, 2827.31, 299.5, 2826.3, 1.156)])
def test_leituras_do_poralf(m2, m1, m2_tqs, m1_tqs, gz_tqs):
    assert 1 / (1 - G * m2_tqs / m1_tqs) == pytest.approx(gz_tqs, abs=6e-4)
    assert abs(1 / (1 - G * m2 / m1) - gz_tqs) > 2.5e-3               # com o módulo da 8.2.8
    assert K * m2 == pytest.approx(m2_tqs, rel=2e-3)
    assert 1 / (1 - G * K * m2 / m1) == pytest.approx(gz_tqs, abs=6e-4)


@pytest.mark.norma("NBR 6118", "15.5.3")
@pytest.mark.parametrize("ligado", [True, False])
def test_gama_z_do_balanco_a_mao(ligado):
    s, r = _com(ligado)
    k = K if ligado else 1.0
    u = 10.0 * L ** 3 / (3 * EI)
    g, gz, _av = es.gama_z_do_caso(s, r, "Vento 0°", ["Permanente"])
    assert g.m1 == pytest.approx(10.0 * L, rel=1e-9)                  # o tombamento não muda
    assert g.delta_m == pytest.approx(k * 400.0 * u, rel=1e-9)
    assert gz == pytest.approx(1 / (1 - G * k * 400.0 * u / (10.0 * L)), rel=1e-9)


@pytest.mark.norma("NBR 6118", "15.7.2")
@pytest.mark.parametrize("ligado", [True, False])
def test_p_delta_do_balanco_a_mao(ligado):
    s, r = _com(ligado, M=0.0)
    k = K if ligado else 1.0
    c = cm.CombinacaoAnalise("ELU", cb.ELU, (("Permanente", 1.4), ("Vento 0°", 1.4)))
    p = pd.resolver_combinacao(s, r, c)
    n = 1.4 * 400.0
    # «corda» numa barra só: rigidez lateral do topo 3EI/L³ com o giro livre, e KG tira k·N/L dela
    theta = k * n * L ** 2 / (3 * EI)
    assert p.rm2m1 == pytest.approx(1 / (1 - theta), rel=1e-6)


def test_sem_o_parametro_no_snapshot_fica_o_modulo_da_norma():
    s, _r = _com(True)
    assert dp.fator_modulo_tf_tqs(s) == pytest.approx(1.019716, abs=1e-6)
    assert dp.fator_modulo_tf_tqs(replace(s, parametros=())) == 1.0


def test_padrao_do_criterio_e_memoria():
    d = cr.POR_CHAVE["segunda_ordem_modulo_tf_tqs"]
    assert d.padrao == 1.0

    def textos(n):
        yield n.texto
        for f in n.filhos:
            yield from textos(f)
    ln = es.LinhaEstabilidade("V1", 90.0, 1.0, 1.0, 1.0, 0.1, 1.1, None, (), K)
    assert any("× 1,0197" in t and "1,9 %" in t for t in textos(es.explicar_caso(ln)))
    assert not any("tf/m²" in t for t in textos(es.explicar_caso(replace(ln, fator_u=1.0))))
