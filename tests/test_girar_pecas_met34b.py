"""MET.34b: girar as peças de aço e copiá-las em volta de um eixo, também no espaço. As coordenadas esperadas são giros de 90° e 60° feitos à mão."""
from __future__ import annotations

import math

import pytest
from test_ajuste_de_pecas_met34 import achar, chapa, criados, pontos
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra, malha

from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps


def perto(a, b):
    return sorted(tuple(round(c, 5) + 0.0 for c in p) for p in a) == sorted(tuple(round(c, 5) + 0.0 for c in p) for p in b)


def test_girar_em_torno_de_um_eixo_horizontal(g):  # noqa: F811
    """90° em torno de X por (0, 0, 10): (x, y, z) vai para (x, −(z − 10), 10 + y)."""
    b = barra(g, "B9", (20.0, 1.0, 10.0), (20.0, 5.0, 11.0), W310, angulo=0.3)
    c = chapa(g, "CH1", (20.0, 3.0, 10.7), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [(0, 0), (0.2, 0), (0.2, 0.1), (0, 0.1)], posicao=ps.FRENTE)
    g.h.executar(ps.soldar(g.e, b.id, [c.id]))
    antes, cantos = malha(g, b), pontos(c)
    eixo = aj.eixo_por_pontos((0.0, 0.0, 10.0), (7.0, 0.0, 10.0))
    assert eixo.normal == pytest.approx((1.0, 0.0, 0.0))
    g.h.executar(aj.girar(g.e, [b.id], eixo, math.pi / 2))

    def rodado(ps_):
        return [(x, -(z - 10), 10 + y) for x, y, z in ps_]
    b, c = achar(g, b.id), achar(g, c.id)
    assert perto(malha(g, b), rodado(antes))                                         # a seção também gira
    assert perto(pontos(c), rodado(cantos)) and c.normal == pytest.approx((0.0, -1.0, 0.0)) and c.posicao == ps.FRENTE
    g.h.desfazer()
    assert achar(g, b.id).inicio == (20.0, 1.0, 10.0)


def test_girar_guarda_a_posicao_do_perfil_em_relacao_a_linha(g):  # noqa: F811
    b = barra(g, "B9", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), W310)
    b.pos_altura, b.desloc_lateral = bm.ABAIXO, 0.05
    antes = malha(g, b)
    g.h.executar(aj.girar(g.e, [b.id], aj.eixo_por_pontos((20.0, 0.0, 10.0), (20.0, 1.0, 10.0)), -math.pi / 2))
    # −90° em torno de Y: X passa a Z, Z passa a −X
    assert perto(malha(g, achar(g, b.id)), [(20 - (z - 10), y, 10 + (x - 20)) for x, y, z in antes])


def test_copiar_em_volta_com_avanco_e_a_ligacao(g):  # noqa: F811
    """Três cópias a cada 60° em volta do eixo vertical por (20, 0), subindo 0,20 m por degrau."""
    a, b = barra(g, "B9", (21.0, 0.0, 10.0), (24.0, 0.0, 10.0), W310), barra(g, "B10", (22.5, 0.2, 10.0), (22.5, 2.0, 10.0))
    [x] = fazer(g, lgm.ENCONTRO, b, a)
    n = len(g.e.ligacoes_metalicas)
    novas = criados(g, aj.girar(g.e, [a.id, b.id], aj.eixo_por_pontos((20.0, 0.0, 0.0), (20.0, 0.0, 1.0)), math.pi / 3, 3, 0.2), "BarraMetalica")
    das_vigas = [q for q in novas if q.perfil == W310]
    r3 = math.sqrt(3) / 2
    assert [q.fim for q in das_vigas] == [pytest.approx(p) for p in ((22.0, 4 * r3, 10.2), (18.0, 4 * r3, 10.4), (16.0, 0.0, 10.6))]
    assert len({q.nome for q in g.e.barras_metalicas}) == len(g.e.barras_metalicas) and len(g.e.ligacoes_metalicas) == n + 3
    # o corte da última: em volta de 180°, o que estava a y = +0,0029 fica a −0,0029
    ultima = next(q for q in novas if q.perfil != W310 and abs(q.inicio[2] - 10.6) < 1e-6)
    assert max(v[1] for v in malha(g, ultima)) == pytest.approx(-0.0029, abs=1e-5)
    assert x.pecas[0] == b.id


def test_girar_pilar_so_em_planta_e_recusas(g):  # noqa: F811
    em_pe, deitado = aj.eixo_por_pontos((50.0, 0.0, 0.0), (50.0, 0.0, 1.0)), aj.eixo_por_pontos((50.0, 0.0, 0.0), (51.0, 0.0, 0.0))
    [novo] = [p for p in criados(g, aj.girar(g.e, [g.p1.id], em_pe, math.pi, 1), "Pilar")]
    assert (novo.x, novo.y) == pytest.approx((100.0 - g.p1.x, -g.p1.y))
    for eixo, avanco in ((deitado, 0.0), (em_pe, 0.3)):
        with pytest.raises(cm.ComandoRecusado, match="só gira em planta"):
            aj.girar(g.e, [g.p1.id], eixo, 1.0, 1, avanco)
    b = barra(g, "B9", (21.0, 0.0, 10.0), (24.0, 0.0, 10.0), W310)
    with pytest.raises(cm.ComandoRecusado, match="já existe uma peça"):
        aj.girar(g.e, [b.id], em_pe, math.pi / 2, 4)                                 # a quarta cai na original
    with pytest.raises(cm.ComandoRecusado, match="ângulo"):
        aj.girar(g.e, [b.id], em_pe, 0.0)
    with pytest.raises(cm.ComandoRecusado, match="mesmo"):
        aj.eixo_por_pontos((1.0, 1.0, 1.0), (1.0, 1.0, 1.0))


def test_comando_da_ia(g):  # noqa: F811
    from estructo.aplicacao import catalogo as ct
    b = barra(g, "B9", (21.0, 0.0, 10.0), (24.0, 0.0, 10.0), W310)
    dif = ct.girar_pecas_de_aco(g.e, [b.id], [20.0, 0.0, 10.0], 90.0, [0.0, 1.0, 0.0], vezes=1)
    [novo] = criados(g, dif, "BarraMetalica")
    assert novo.fim == pytest.approx((20.0, 0.0, 6.0))                               # em volta de +Y, X vai para −Z
