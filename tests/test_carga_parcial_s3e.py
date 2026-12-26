"""S.3e (D-184): carga distribuída parcial na barra (CargaBarra.trecho) e a parede sobre a viga levada ao pórtico como
carga distribuída no trecho exato, como o TQS (CT-D1, V26.8.42: a carga sobre a viga vira FUZLL na barra da viga,
com as distâncias exatas ao início e ao fim).

Oráculo do solver (conta à mão, viga em balanço de Euler-Bernoulli; Timoshenko & Gere, *Mecânica dos Sólidos*,
superposição de cargas concentradas): pilar 20 × 60 engastado na base, L = 3 m, q em X no trecho x ∈ [a, b] medido da
base. Reação: R = q·(b − a); momento na base: q·(b² − a²)/2; flecha no topo:
δ = ∫ q·x²·(3L − x)/(6EI) dx de a a b = q/(6EI)·[L·x³ − x⁴/4] de a a b.
"""
from dataclasses import replace

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import contrato as ct
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from test_cargas_k4d import _Barra, _Geo
from test_solver_snapshot import E_POR, _pilar_isolado
from test_transferencia_s3b import _modelo


@pytest.mark.parametrize("a, b", [(0.5, 2.0), (0.0, 3.0), (1.2, 1.7)])
def test_balanco_com_carga_parcial(a, b):
    s = _pilar_isolado()
    barra = s.barras[0]
    q, L = 2.0, 3.0
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", barra.id, (q, 0.0, 0.0), (), (a, b)),))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    ei = E_POR * 0.60 * 0.20 ** 3 / 12
    flecha = q / (6 * ei) * ((L * b ** 3 - b ** 4 / 4) - (L * a ** 3 - a ** 4 / 4))
    assert r.deslocamentos[topo][0] == pytest.approx(flecha, rel=1e-9)
    assert r.reacoes[base][0] == pytest.approx(-q * (b - a), rel=1e-9)
    assert abs(r.reacoes[base][4]) == pytest.approx(q * (b * b - a * a) / 2, rel=1e-9)


def test_trecho_fora_da_barra_bloqueia():
    s = _pilar_isolado()
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", s.barras[0].id, (1.0, 0.0, 0.0), (), (1.0, 3.5)),))
    erros, _avisos = ss.capacidades(s, "Lateral")
    assert any(e.codigo == "S2-CARGA" for e in erros)


def test_parede_sobre_a_viga_vai_ao_portico_distribuida_no_trecho():
    """Parede de 4 kN/m sobre o eixo da V1, de (1; 0) a (3; 0): no pórtico, carga uniforme de 4 kN/m na barra da V1
    exatamente de x = 1 a x = 3 (a e b medidos do início do trecho deformável da barra), em vez da resultante no meio
    das barras da grelha; balanço: 8 kN em (2; 0)."""
    paredes = ((((1.0, 0.0), (3.0, 0.0)), 4.0),)
    _proj, _ed, cob, g, p = _modelo(paredes=paredes)
    t = tr.transferir(p, [g])
    assert t.diagnosticos == ()
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    barras = {b.id: b for b in t.portico.barras}
    offsets = {o.id: o.vetor for o in t.portico.offsets}
    parciais = [c for c in t.portico.cargas if c.caso == "Permanente" and c.trecho is not None]
    assert parciais and all(barras[c.barra_id].origem[0].elemento_id == v1.id for c in parciais)
    cobertos = []
    for c in parciais:
        b = barras[c.barra_id]
        n = t.portico.no(b.no_i)
        x0 = n.x + (offsets[b.offset_i][0] if b.offset_i else 0.0)
        cobertos.append((round(x0 + c.trecho[0], 9), round(x0 + c.trecho[1], 9)))
        assert c.q == pytest.approx((0.0, 0.0, -4.0))
    assert min(x for x, _ in cobertos) == pytest.approx(1.0) and max(y for _, y in cobertos) == pytest.approx(3.0)
    assert sum(y - x for x, y in cobertos) == pytest.approx(2.0)
    assert not [c for c in t.portico.cargas_concentradas if c.caso == "Permanente" and abs(c.forca[2]) > 1e-9
                and barras[c.barra_id].origem[0].elemento_id == v1.id and c.origem[0].elemento_id != cob.lajes[0].id]
    entrada, saida = t.balanco[(cob.id, 1, 0, "Permanente")]
    assert entrada == pytest.approx((8.0, 0.0, 16.0), abs=1e-9)
    assert saida == pytest.approx((8.0, 0.0, 16.0), abs=1e-9)
    r = ss.resolver_snapshot(t.portico, "Permanente")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(8.0, rel=1e-6)


def test_parede_fora_dos_nos_da_grelha_chega_so_no_trecho():
    """Revisão do S.3e: parede de 4 kN/m de (0,7; 0) a (1,3; 0), fora dos nós da malha (x = 1, 2, 3): 4 × 0,6 =
    2,4 kN em (1; 0). Na grelha, carga parcial de x = 0,7 a 1,0 na barra de 0 a 1 e de 0 a 0,3 na barra de 1 a 2; no
    pórtico (V1 de x = 0 a 4, sem offset), de 0,7 a 1,0 e de 1,0 a 1,3, nada além disso."""
    _proj, _ed, cob, g, p = _modelo(paredes=((((0.7, 0.0), (1.3, 0.0)), 4.0),))
    t = tr.transferir(p, [g])
    assert t.diagnosticos == ()
    entrada, saida = t.balanco[(cob.id, 1, 0, "Permanente")]
    assert entrada == pytest.approx((2.4, 0.0, 2.4), abs=1e-9)
    assert saida == pytest.approx((2.4, 0.0, 2.4), abs=1e-9)
    parciais = sorted((c.trecho, c.q) for c in t.portico.cargas if c.caso == "Permanente")
    assert [x for x, _q in parciais] == [pytest.approx((0.7, 1.0)), pytest.approx((1.0, 1.3))]
    assert all(q == pytest.approx((0.0, 0.0, -4.0)) for _x, q in parciais)
    r = ss.resolver_snapshot(t.portico, "Permanente")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(2.4, rel=1e-6)


@pytest.mark.parametrize("pontos", [[(0.5, 0.0), (4.05, 0.0)], [(-0.05, 0.0), (4.05, 0.0)]])
def test_parede_que_passa_da_ponta_da_viga_nao_perde_carga(pontos):
    """Revisão do S.3e: a parede que vai até a face externa do pilar passa da ponta das barras de viga (que acabam no
    eixo, x = 0 e 4). A parte sobre as barras fica exata; o que passa da ponta segue para o resto (D-111) e a soma das
    frações continua 1."""
    geo = _Geo({"V1a": ((0.0, 0.0), (2.0, 0.0)), "V1b": ((2.0, 0.0), (4.0, 0.0))})
    partes, _avisos = cg._partes_da_linha(geo, [], {"V1a": 0.1, "V1b": 0.1}, pontos, "L1", "l1")
    assert sum(f for _b, f, _t in partes) == pytest.approx(1.0, rel=1e-12)
    total = pontos[1][0] - pontos[0][0]
    exatas = [(b, f, x) for b, f, x in partes if x is not None]
    for _b, f, (a, b) in exatas:
        assert f == pytest.approx((b - a) / total, rel=1e-9)        # 1 m de parede no trecho = 1/total da carga
    assert sum(b - a for _b, _f, (a, b) in exatas) == pytest.approx(min(pontos[1][0], 4.0) - max(pontos[0][0], 0.0))


def test_pedaco_minusculo_sobre_a_viga_nao_vira_trecho_nulo():
    """Revisão do S.3e: um pedaço de 1e-10 m sobre a ponta da viga arredondaria a um trecho (4; 4), de largura zero;
    vai ao resto com o restante da parede."""
    geo = _Geo({"V1": ((0.0, 0.0), (4.0, 0.0)), "L1": ((4.0, 1.0), (6.0, 1.0)), "L2": ((4.0, -1.0), (6.0, -1.0))})
    partes, _avisos = cg._partes_da_linha(geo, [_Barra("L1"), _Barra("L2")], {"V1": 0.1},
                                          [(3.9999999999, 0.0), (5.0, 0.0)], "L1", "l1")
    assert all(x is None or x[1] - x[0] > 1e-9 for _b, _f, x in partes)
    assert sum(f for _b, f, _x in partes) == pytest.approx(1.0, rel=1e-12)


def test_parede_inclinada_na_quina_nao_conta_duas_vezes():
    """Revisão do S.3e (2ª rodada): VX de (0; 0) a (4; 0) e VY de (4; 0) a (4; 4), meia largura 0,10; parede de
    (3,9; −0,05) a (4,05; 0,10), em 45°, toda dentro da largura das duas vigas. Parâmetro s de 0 a 1 ao longo dela:
    x = 3,9 + 0,15·s, y = −0,05 + 0,15·s. A VX (primeira na ordem) leva o que se projeta sobre ela, x de 3,9 a 4,0, ou
    seja s de 0 a 2/3 → fração 2/3, trecho (3,9; 4,0); a VY leva o resto, s de 2/3 a 1 → y de 0,05 a 0,10, fração 1/3,
    trecho (0,05; 0,10). Soma 1: a interseção das duas larguras não conta duas vezes."""
    geo = _Geo({"VX": ((0.0, 0.0), (4.0, 0.0)), "VY": ((4.0, 0.0), (4.0, 4.0))})
    partes, _avisos = cg._partes_da_linha(geo, [], {"VX": 0.1, "VY": 0.1}, [(3.9, -0.05), (4.05, 0.10)], "L1", "l1")
    assert sorted(partes) == [("VX", pytest.approx(2 / 3), pytest.approx((3.9, 4.0))),
                              ("VY", pytest.approx(1 / 3), pytest.approx((0.05, 0.10)))]
