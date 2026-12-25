"""MET.34: estender, SCU, enrijecedor no SCU, copiar, espelhar e copiar com ajuste (pedido do Eng. Rodrigo de 25/12/2026).

As medidas esperadas são contas de geometria à mão com as seções do catálogo, em mm: HP 250 × 62,0 (d 246, bf 256, tw 10,5, tf 10,7),
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7), W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2).
"""
from __future__ import annotations

import math

import pytest
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401
from test_recorte_no_encontro_met34 import HP, W200, W310, barra, malha  # noqa: F401

from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt

W410 = "W 410 × 38,8"


def chapa(g, nome, origem, u, v, contorno, esp=10.0, posicao=ps.CENTRADA, furos=()):  # noqa: F811
    c = ps.ChapaMetalica(nome, origem=origem, u=u, v=v, contorno=contorno, espessura=esp, posicao=posicao, furos=list(furos))
    g.e.chapas_metalicas.append(c)
    return c


def achar(g, ident):  # noqa: F811
    return cm.localizar(g.e, ident)[3]


def criados(g, dif, tipo):  # noqa: F811
    g.h.executar(dif)
    return [achar(g, e.id) for e in dif.criados if e.tipo == tipo]


def pontos(c):
    return [tuple(round(x, 6) + 0.0 for x in c.ponto(*p)) for p in c.contorno]


# --- SCU ----------------------------------------------------------------------------------------------------------------
def test_scu_na_peca_girado_e_movido(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    s = aj.scu_na_peca(g.e, b.id, (22.0, 0.4, 10.3))
    assert s.origem == (22.0, 0.0, 10.0) and [abs(x) for x in s.normal] == pytest.approx([1.0, 0.0, 0.0])
    assert s.v == pytest.approx((0.0, 0.0, 1.0))                                     # Y na altura
    girado = aj.girar_scu(vt.VistaTrabalho("SCU", (1.0, 2.0, 3.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), "X", math.radians(30))
    assert girado.v == pytest.approx((0.0, math.cos(math.pi / 6), 0.5)) and girado.normal == pytest.approx((0.0, -0.5, math.cos(math.pi / 6)))
    assert aj.mover_scu(girado, dz=2.0).origem == pytest.approx((1.0, 1.0, 3.0 + math.sqrt(3)))


# --- enrijecedor --------------------------------------------------------------------------------------------------------
def test_enrijecedor_no_plano_do_scu(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    # um plano em pé, a 2 m do começo, inclinado de 30° na altura: x − 22 = tan 30° · (z − 10)
    c, s = math.cos(math.pi / 6), math.sin(math.pi / 6)
    scu = vt.VistaTrabalho("SCU", (22.0, 0.0, 10.0), (0.0, 1.0, 0.0), (s, 0.0, c))
    [x] = criados(g, aj.enrijecer_no_scu(g.e, [b.id], scu), "LigacaoMetalica")
    assert x.tipo == lgm.ENRIJECEDORES and x.parametros["posicao"] == pytest.approx(2000.0)
    chapas = [achar(g, i) for i in x.criadas.values() if i in {q.id for q in g.e.chapas_metalicas}]
    assert len(chapas) == 2
    for q in chapas:                                                                 # todos os cantos no plano do SCU
        for p in q.contorno:
            d = [a - o for a, o in zip(q.ponto(*p), scu.origem)]
            assert sum(a * n for a, n in zip(d, scu.normal)) == pytest.approx(0.0, abs=1e-6)
        zs = [q.ponto(*p)[2] for p in q.contorno]
        assert (min(zs), max(zs)) == pytest.approx((10 - 0.142625, 10 + 0.142625), abs=1e-6)
        # entre as mesas cabem 290 (2 × 145,3); a face da chapa de 9,5 encosta antes do meio dela: 145 − 4,75 · sen 30° = 142,625
    [reto] = criados(g, aj.enrijecer_no_scu(g.e, [b.id], aj.mover_scu(scu, dy=0.0, dx=0.0, dz=1.0), no_esquadro=True), "LigacaoMetalica")
    q = achar(g, next(iter(reto.criadas.values())))
    assert abs(q.normal[0]) == pytest.approx(1.0)
    # o plano que correu 1 m na normal corta o eixo em 1/cos 30° m adiante, para um lado ou para o outro
    assert abs(reto.parametros["posicao"] - 2000.0) == pytest.approx(1000 / c, abs=1e-2)


def test_scu_ao_longo_ou_fora_da_peca_recusa(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    with pytest.raises(cm.ComandoRecusado, match="ao longo"):
        aj.enrijecer_no_scu(g.e, [b.id], vt.VistaTrabalho("SCU", (22.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    with pytest.raises(cm.ComandoRecusado, match="não passa"):
        aj.enrijecer_no_scu(g.e, [b.id], vt.VistaTrabalho("SCU", (30.0, 0.0, 10.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))


# --- estender -----------------------------------------------------------------------------------------------------------
def test_estender_barra_ate_a_face_da_outra(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.50, 10.0), (23.0, 4.0, 10.0))
    g.h.executar(aj.estender(g.e, chega.id, 0, apoio.id, folga=0.002))
    x = achar(g, chega.id)
    assert x.ponta_inicio == pytest.approx(0.50 - 0.0029 - 0.002) and x.inicio == (23.0, 0.50, 10.0)     # meia alma e a folga
    assert min(v[1] for v in malha(g, x)) == pytest.approx(0.0049)
    with pytest.raises(cm.ComandoRecusado, match="já acaba aí"):
        aj.estender(g.e, chega.id, 0, apoio.id, folga=0.002)
    # e apara: a ponta que passou da outra volta para a face
    g.h.desfazer()
    passou = barra(g, "T2", (24.0, 0.001, 10.0), (24.0, 4.0, 10.0))
    g.h.executar(aj.estender(g.e, passou.id, 0, apoio.id))
    assert achar(g, passou.id).ponta_inicio == pytest.approx(-0.0019)


def test_estender_barra_ate_o_plano_e_por_distancia(g):  # noqa: F811
    b = barra(g, "T1", (20.0, 0.0, 10.0), (23.0, 4.0, 10.0))                         # 5 m, cosseno 0,6 em X
    plano = vt.VistaTrabalho("SCU", (24.2, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    g.h.executar(aj.estender(g.e, b.id, 1, plano=plano))
    assert achar(g, b.id).ponta_fim == pytest.approx(1.2 / 0.6)
    g.h.executar(aj.estender(g.e, b.id, 1, distancia=-0.5))
    assert achar(g, b.id).ponta_fim == pytest.approx(1.5)
    with pytest.raises(cm.ComandoRecusado, match="não encontra"):
        aj.estender(g.e, b.id, 0, g.p1.id)
    with pytest.raises(cm.ComandoRecusado, match="pilar"):
        aj.estender(g.e, g.p1.id, 0, distancia=0.1)


def test_estender_chapa_ate_a_mesa_inclinada(g):  # noqa: F811
    # chapa em pé no plano XZ, 200 × 200, com o lado de cima até o plano inclinado z = 10,3 + (x − 20)/2
    c = chapa(g, "C1", (20.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [(0.0, 0.0), (0.2, 0.0), (0.2, 0.2), (0.0, 0.2)])
    r = math.hypot(1.0, 0.5)
    plano = vt.VistaTrabalho("SCU", (20.0, 0.0, 10.3), (1.0 / r, 0.0, 0.5 / r), (0.0, 1.0, 0.0))
    g.h.executar(aj.estender(g.e, c.id, 2, plano=plano))
    assert achar(g, c.id).contorno == [pytest.approx(p) for p in [(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.3)]]
    g.h.desfazer()
    # até a mesa de uma barra que passa por cima: a face de baixo do W 310 com o eixo em 10,6 fica em 10,6 − 0,155
    alvo = barra(g, "L1", (18.0, 0.0, 10.6), (24.0, 0.0, 10.6), W310)
    g.h.executar(aj.estender(g.e, c.id, 2, alvo.id, folga=0.005))
    assert achar(g, c.id).contorno[2] == pytest.approx((0.2, 0.44)) and achar(g, c.id).contorno[3] == pytest.approx((0.0, 0.44))


def test_estender_chapa_segue_o_lado_vizinho(g):  # noqa: F811
    # trapézio: o lado direito sobe para fora com 1 na horizontal para 2 na vertical; +100 no topo leva o canto 50 para fora
    c = chapa(g, "C1", (0.0, 9.0, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), [(0.0, 0.0), (0.2, 0.0), (0.3, 0.2), (0.0, 0.2)])
    g.h.executar(aj.estender(g.e, c.id, 2, distancia=0.1))
    assert achar(g, c.id).contorno == [pytest.approx(p) for p in [(0.0, 0.0), (0.2, 0.0), (0.35, 0.3), (0.0, 0.3)]]
    with pytest.raises(cm.ComandoRecusado):
        aj.estender(g.e, c.id, 2, distancia=-0.5)


def test_estender_varias_de_uma_vez_pela_ponta_mais_perto(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    a = barra(g, "T1", (21.0, 0.4, 10.0), (21.0, 4.0, 10.0))
    b = barra(g, "T2", (22.0, 4.0, 10.0), (22.0, 0.3, 10.0))
    longe = barra(g, "T3", (40.0, 0.4, 10.0), (40.0, 4.0, 10.0))
    fora: list = []
    g.h.executar(aj.estender_varias(g.e, [a.id, b.id, longe.id, apoio.id], alvo=apoio.id, puladas=fora))
    assert achar(g, a.id).ponta_inicio == pytest.approx(0.4 - 0.0029) and achar(g, b.id).ponta_fim == pytest.approx(0.3 - 0.0029)
    assert len(fora) == 1 and "não encontra" in fora[0]
    g.h.desfazer()
    assert achar(g, a.id).ponta_inicio == achar(g, b.id).ponta_fim == 0.0


# --- copiar -------------------------------------------------------------------------------------------------------------
def test_copiar_leva_chapas_soldas_e_macros_tambem_na_altura(g):  # noqa: F811
    b = barra(g, "B9", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    c = chapa(g, "C9", (23.0, 0.0, 10.155), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [(0.0, -0.05), (0.2, -0.05), (0.2, 0.05), (0.0, 0.05)], posicao=ps.FRENTE)
    g.h.executar(ps.soldar(g.e, b.id, [c.id]))
    [x] = fazer(g, lgm.ENRIJECEDORES, b)
    n = len(x.criadas)
    dif = nm.copiar(g.e, [b.id], (0.0, 0.0, 1.5), 2)
    g.h.executar(dif)
    novas = [e.objeto for e in dif.criados]
    barras = [o for o in novas if isinstance(o, bm.BarraMetalica)]
    macros = [o for o in novas if isinstance(o, lgm.LigacaoMetalica)]
    assert [o.inicio[2] for o in barras] == [11.5, 13.0] and [m.pecas for m in macros] == [[o.id] for o in barras]
    assert all(len(m.criadas) == n for m in macros)
    assert sum(isinstance(o, ps.ChapaMetalica) and o.origem[2] == pytest.approx(11.655) for o in novas) == 1
    for lista in (g.e.barras_metalicas, g.e.chapas_metalicas, g.e.soldas_metalicas, g.e.ligacoes_metalicas):
        nomes = [o.nome for o in lista]
        assert len(set(nomes)) == len(nomes)
    antes = [(m.id, dict(m.criadas)) for m in g.e.ligacoes_metalicas]
    g.h.desfazer()
    g.h.refazer()
    assert [(m.id, dict(m.criadas)) for m in g.e.ligacoes_metalicas] == antes
    with pytest.raises(cm.ComandoRecusado, match="só se copiam em planta"):
        nm.copiar(g.e, [g.v1.id], (0.0, 0.0, 1.0))


def test_copiar_na_altura_leva_os_parafusos_e_a_chapa_soldada(g):  # noqa: F811
    b = barra(g, "B9", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    # chapa de 12,5 sobre a mesa (topo em 10,155), soldada na barra, e um parafuso que atravessa a chapa e a mesa
    c = chapa(g, "CH1", (23.0, 0.0, 10.155), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [(0.0, -0.08), (0.2, -0.08), (0.2, 0.08), (0.0, 0.08)], esp=12.5, posicao=ps.FRENTE)
    g.h.executar(ps.soldar(g.e, b.id, [c.id]))
    f = ps.ParafusosMetalicos("PF1", lugares=[(23.1, 0.05, 10.155)], direcao=(0.0, 0.0, 1.0))
    g.e.parafusos_metalicos.append(f)
    g.h.executar(nm.copiar(g.e, [b.id], (0.0, 0.0, 1.5), 3))
    assert [round(x.origem[2], 6) for x in g.e.chapas_metalicas] == [10.155, 11.655, 13.155, 14.655]
    assert [round(x.lugares[0][2], 6) for x in g.e.parafusos_metalicos] == [10.155, 11.655, 13.155, 14.655]
    barras = [x.id for x in g.e.barras_metalicas if x.perfil == W310 and x.inicio[0] == 20.0]
    assert [(s.principal, s.secundarias) for s in g.e.soldas_metalicas] == [(i, [x.id]) for i, x in zip(barras, g.e.chapas_metalicas)]
    for lista in (g.e.chapas_metalicas, g.e.parafusos_metalicos, g.e.soldas_metalicas):
        assert len({x.nome for x in lista}) == 4


# --- espelhar -----------------------------------------------------------------------------------------------------------
def _nuvem(vs):
    return sorted({tuple(round(x, 5) + 0.0 for x in v) for v in vs})


@pytest.mark.parametrize("perfil", ["U 200 × 17,1", 'L 2" × 1/4"', "W 200 × 15,0"])
@pytest.mark.parametrize("posicao", ["", "Acima"])
@pytest.mark.parametrize("plano", ["em pé", "inclinado"])
def test_espelho_e_a_figura_refletida(g, perfil, posicao, plano):  # noqa: F811
    from estructo.modelo.perfis_metalicos import catalogo
    perfil = perfil if perfil in catalogo() else next(p for p in catalogo() if p.startswith(perfil.split(" ")[0] + " "))
    b = barra(g, "B9", (20.0, 0.0, 10.0), (22.0, 1.0, 10.5), perfil, angulo=0.3)
    if posicao:
        b.altura = posicao
        b.afastamento_altura = 0.0
    v = (0.0, 0.0, 1.0) if plano == "em pé" else (math.sin(0.4), 0.0, math.cos(0.4))
    espelho = vt.VistaTrabalho("SCU", (23.0, 0.0, 9.0), (0.0, 1.0, 0.0), v)
    n = espelho.normal

    def reflete(p):
        d = 2 * sum((a - o) * k for a, o, k in zip(p, espelho.origem, n))
        return tuple(a - d * k for a, k in zip(p, n))
    antes = [reflete(p) for p in malha(g, b)]
    [x] = criados(g, aj.espelhar(g.e, [b.id], espelho), "BarraMetalica")
    assert _nuvem(malha(g, x)) == _nuvem(antes)
    g.h.desfazer()
    g.h.executar(aj.espelhar(g.e, [b.id], espelho, apagar_originais=True))
    assert _nuvem(malha(g, achar(g, b.id))) == _nuvem(antes)


def test_espelhar_leva_a_chapa_e_a_ligacao(g):  # noqa: F811
    b = barra(g, "B9", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    [x] = fazer(g, lgm.ENRIJECEDORES, b, posicao=1000.0)
    espelho = vt.VistaTrabalho("SCU", (30.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    [m] = criados(g, aj.espelhar(g.e, [b.id], espelho), "LigacaoMetalica")
    xs = [p[0] for i in m.criadas.values() if i in {c.id for c in g.e.chapas_metalicas} for p in pontos(achar(g, i))]
    assert xs == pytest.approx([39.0] * len(xs))                                     # a 1 m do começo em 21; do outro lado de 30, em 39
    antes = sorted(p for i in m.criadas.values() if i in {c.id for c in g.e.chapas_metalicas} for p in pontos(achar(g, i)))
    from estructo.geometria.ligacoes_metalicas import gerar
    f = gerar(g.e, m)                                                                # refeita, dá as mesmas chapas
    assert sorted(p for c in f.chapas.values() if isinstance(c, ps.ChapaMetalica) for p in pontos(c)) == [pytest.approx(p, abs=1e-6) for p in antes]
    with pytest.raises(cm.ComandoRecusado, match="não está de pé"):
        aj.espelhar(g.e, [g.p1.id], vt.VistaTrabalho("SCU", (0.0, 0.0, 9.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))


# --- copiar com ajuste --------------------------------------------------------------------------------------------------
def test_copiar_com_ajuste_a_nervura_cresce_com_a_secao(g):  # noqa: F811
    a = barra(g, "A", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    b = barra(g, "B", (20.0, 5.0, 12.0), (30.0, 5.0, 12.0), W410)                    # d 399, bf 140, tw 6,4, tf 8,8
    # nervura do lado +Y, a 1 m do fim: da alma (2,9) a 5 da borda da mesa (82,5), entre as mesas (±145,3)
    c = chapa(g, "C9", (25.0, 0.0, 10.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), [(0.0029, -0.1453), (0.0775, -0.1453), (0.0775, 0.1453), (0.0029, 0.1453)])
    g.h.executar(ps.soldar(g.e, a.id, [c.id]))
    dif = aj.copiar_com_ajuste(g.e, [c.id], a.id, [b.id])
    [n] = criados(g, dif, "ChapaMetalica")
    ys, zs = [p[1] for p in pontos(n)], [p[2] for p in pontos(n)]
    assert {p[0] for p in pontos(n)} == {29.0}                                       # 1 m do fim da outra, que tem 10 m
    assert (min(ys), max(ys)) == pytest.approx((5.0032, 5.065)) and (min(zs), max(zs)) == pytest.approx((12 - 0.1907, 12 + 0.1907))
    solda = g.e.soldas_metalicas[-1]
    assert solda.principal == b.id and solda.secundarias == [n.id]
    [n2] = criados(g, aj.copiar_com_ajuste(g.e, [c.id], a.id, [b.id], medir=aj.DO_INICIO), "ChapaMetalica")
    assert {p[0] for p in pontos(n2)} == {25.0}


def test_copiar_com_ajuste_chapa_na_mesa_com_furos_e_parafusos(g):  # noqa: F811
    a = barra(g, "A", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    b = barra(g, "B", (40.0, 0.0, 10.0), (40.0, 6.0, 10.0), W410)                    # girada de 90° em planta
    c = chapa(g, "C9", (20.5, 0.0, 10.155), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [(0.0, -0.05), (0.2, -0.05), (0.2, 0.05), (0.0, 0.05)], esp=12.5,
              posicao=ps.FRENTE, furos=[(0.1, 0.0, 18.0)])
    [n] = criados(g, aj.copiar_com_ajuste(g.e, [c.id], a.id, [b.id]), "ChapaMetalica")
    assert {p[2] for p in pontos(n)} == {round(10 + 0.1995, 6)} and n.normal[2] == pytest.approx(1.0)      # encostada na mesa de cima
    assert sorted(p[1] for p in pontos(n)) == pytest.approx([0.5, 0.5, 0.7, 0.7])
    x, y, _d = n.furos[0]
    assert n.ponto(x, y) == pytest.approx((40.0, 0.6, 10.1995))


def test_copiar_com_ajuste_refaz_a_macro_de_uma_peca(g):  # noqa: F811
    a = barra(g, "A", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    b = barra(g, "B", (20.0, 5.0, 12.0), (30.0, 5.0, 12.0), W410)
    [x] = fazer(g, lgm.ENRIJECEDORES, a, posicao=5000.0)
    [m] = criados(g, aj.copiar_com_ajuste(g.e, [next(iter(x.criadas.values()))], a.id, [b.id]), "LigacaoMetalica")
    assert m.pecas == [b.id] and m.parametros["posicao"] == 9000.0 and len(m.criadas) == len(x.criadas)
    with pytest.raises(cm.ComandoRecusado, match="tubo|cantoneira"):
        tubo = barra(g, "T", (20.0, 9.0, 12.0), (30.0, 9.0, 12.0), 'L 2" × 1/4"')
        c = chapa(g, "C9", (21.0, 0.0, 10.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), [(0.0029, -0.1), (0.07, -0.1), (0.07, 0.1)])
        aj.copiar_com_ajuste(g.e, [c.id], a.id, [tubo.id])


# --- pela IA ------------------------------------------------------------------------------------------------------------
def test_ferramentas_da_ia(g):  # noqa: F811
    from estructo.aplicacao import catalogo as cat

    def pedir(nome, **args):
        g.h.executar(cat.CATALOGO[nome].funcao(g.e, **args))
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.5, 10.0), (23.0, 4.0, 10.0))
    pedir("estender_perfis", ids=[chega.id], limite_id=apoio.id, folga=0.1)
    assert achar(g, chega.id).ponta_inicio == pytest.approx(0.3971)
    pedir("recortar_no_encontro", ids=[chega.id, apoio.id])
    assert g.e.ligacoes_metalicas[-1].pecas == [chega.id, apoio.id]
    em_pe = {"eixo_x": [0.0, 1.0, 0.0], "eixo_y": [0.0, 0.0, 1.0]}
    pedir("enrijecer_no_plano", ids=[apoio.id], origem=[21.0, 0.0, 0.0], **em_pe)
    assert g.e.ligacoes_metalicas[-1].parametros["posicao"] == 1000.0
    pedir("copiar_pecas_de_aco", ids=[apoio.id], dz=2.0)
    outra = g.e.barras_metalicas[-1]
    assert outra.inicio[2] == 12.0
    n = len(g.e.chapas_metalicas)
    pedir("copiar_com_ajuste", ids=[g.e.ligacoes_metalicas[-1].id], de_id=outra.id, para_ids=[chega.id])
    assert len(g.e.chapas_metalicas) == n + 2
    pedir("espelhar_pecas_de_aco", ids=[outra.id], origem=[30.0, 0.0, 0.0], **em_pe)
    assert g.e.barras_metalicas[-1].inicio == (40.0, 0.0, 12.0)
