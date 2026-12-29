"""MET.34b: a boca de lobo do tubo que chega em outro tubo redondo (pedido do Eng. Rodrigo de 25/12/2026, D-3460).

As medidas esperadas são contas à mão, em mm, com os tubos TC 141,30 × 3,75 (raio 70,65) e TC 88,90 × 2,65 (raios 44,45 por fora e 41,80 por
dentro). A geratriz a uma distância u do plano dos eixos encontra o tubo grande a √(70,65² − u²) do eixo dele.
"""
from __future__ import annotations

import math

import pytest
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra, fabricada, fechada, malha

from estructo.aco.conjuntos_soldados import faces_do_perfil
from estructo.aplicacoes.metalica_folha import _arestas
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo.arquivo_provisorio import abrir, salvar

GRANDE, PEQUENO, QUADRADO = "TC 141,30 × 3,75", "TC 88,90 × 2,65", "TQ 90 × 2,65"
R, RO, RI = 70.65, 44.45, 41.80


def em_y(vertices, y0=0.0):
    """Os vértices da ponta do lado de y0, em mm: (x − 23000, y, z − 10000)."""
    return [(1000 * x - 23000, 1000 * y, 1000 * z - 10000) for x, y, z in vertices if abs(y - y0) < 0.5]


def test_no_esquadro_a_sela_e_a_coroa(g):  # noqa: F811
    grande, pequeno = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (23.0, 0.0, 10.0), (23.0, 3.0, 10.0), PEQUENO)
    [x] = fazer(g, lgm.ENCONTRO, pequeno, grande)
    assert x.pecas == [pequeno.id, grande.id] and len(x.bocas) == 1
    ponta = em_y(malha(g, pequeno))
    assert len(ponta) == 48
    # a coroa, no plano dos eixos (z = 0), encosta no raio; a sela (z = ±44,45) toca com a aresta de dentro da parede: √(70,65² − 41,80²)
    assert [y for _x, y, z in ponta if abs(z) < 0.01] == pytest.approx([R, R], abs=1e-3)
    sela = math.sqrt(R ** 2 - RI ** 2)
    assert sela == pytest.approx(56.957, abs=1e-3)
    assert [y for _x, y, z in ponta if abs(abs(z) - RO) < 0.01] == pytest.approx([sela, sela], abs=1e-3)
    # a peça vai para a fábrica com a geratriz mais comprida
    f = fabricada(g, pequeno)
    assert f.comprimento == pytest.approx(3000.0 - sela, abs=1e-3)
    assert all(math.hypot(y, z * RI / RO) >= R - 0.01 for _x, y, z in ponta)                      # a parede não entra no outro tubo
    [s] = solidos_do_elemento(g.e, pequeno.id)
    assert fechada(s)
    # o aço: a área do polígono de 48 lados vezes o comprimento médio, que fica entre o da sela e o da coroa
    area = 24 * math.sin(math.pi / 24) * (RO ** 2 - RI ** 2) * 1e-6
    assert area * (3.0 - R / 1000) < s.volume_exato < area * (3.0 - sela / 1000)


def test_a_45_graus_o_bico_e_o_calcanhar(g):  # noqa: F811
    grande = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE)
    pequeno = barra(g, "B2", (23.0, 0.0, 10.0), (25.0, 0.0, 12.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, pequeno, grande)
    c = math.cos(math.pi / 4)
    ponta = [((x - 23) * c * 1000 + (z - 10) * c * 1000, y * 1000, (z - 10) * 1000) for x, y, z in malha(g, pequeno) if z < 11]
    # no plano dos eixos, a geratriz a v do eixo sai do tubo grande a 70,65 / sen 45° ± v · cot 45°, com a parede inteira para fora
    no_plano = sorted(s for s, y, _z in ponta if abs(y) < 0.01)
    assert no_plano == pytest.approx([R / c - RI, R / c + RO], abs=1e-3)
    # e na sela, com a aresta de dentro
    assert [s for s, y, _z in ponta if abs(abs(y) - RO) < 0.01] == pytest.approx([math.sqrt(R ** 2 - RI ** 2) / c] * 2, abs=1e-3)


def test_folga_mesmo_diametro_e_tubo_quadrado(g):  # noqa: F811
    grande, igual = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), GRANDE)
    fazer(g, lgm.ENCONTRO, igual, grande, folga=2.0)
    ys = [1000 * v[1] for v in malha(g, igual) if v[1] < 0.5]
    # na sela, com a folga de 2 mm no raio: √(72,65² − 66,90²)
    assert (min(ys), max(ys)) == pytest.approx((math.sqrt(72.65 ** 2 - 66.90 ** 2), 72.65), abs=1e-3)
    quadrado = barra(g, "B3", (24.0, 0.0, 10.0), (24.0, 3.0, 10.0), QUADRADO)
    fazer(g, lgm.ENCONTRO, quadrado, grande)
    ponta = [(1000 * y, 1000 * z - 10000) for _x, y, z in malha(g, quadrado) if y < 0.5]
    assert len(ponta) > 16                                                                       # a curva aparece também nas faces planas
    canto = math.sqrt(R ** 2 - (45.0 - 2.65) ** 2)
    assert min(y for y, _z in ponta) == pytest.approx(canto, abs=1e-3) and max(y for y, _z in ponta) == pytest.approx(R, abs=0.05)
    [s] = solidos_do_elemento(g.e, quadrado.id)
    assert fechada(s) and len(s.arestas) == 2 * len(ponta) + 8          # ao longo do tubo, as linhas em que cada canto arredondado começa e acaba


def test_no_no_cada_tubo_se_corta_no_banzo(g):  # noqa: F811
    banzo = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE)
    a, b = barra(g, "B2", (23.0, 0.0, 10.0), (23.0, 0.0, 12.0), PEQUENO), barra(g, "B3", (23.0, 0.0, 10.0), (25.0, 0.0, 12.0), PEQUENO)
    feitas = fazer(g, lgm.ENCONTRO, a, b, banzo)
    assert sorted(x.pecas for x in feitas) == sorted([[a.id, banzo.id], [b.id, banzo.id]])
    # as duas sozinhas ainda se cortam uma na outra
    assert len(fazer(g, lgm.ENCONTRO, a, b)) == 1


def test_a_fabrica_desenha_a_curva_e_junta_as_iguais(g):  # noqa: F811
    from estructo.aco import fabricacao as fb
    grande = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE)
    a, b = (barra(g, n, (x, 0.0, 10.0), (x, 3.0, 10.0), PEQUENO) for n, x in (("B2", 22.0), ("B3", 24.0)))
    fazer(g, lgm.ENCONTRO, a, grande)
    fazer(g, lgm.ENCONTRO, b, grande)
    f = fabricada(g, a)
    sela = math.sqrt(R ** 2 - RI ** 2)
    assert f.s_na_ponta(0, 0.0, RO) - f.s0 == pytest.approx(0.0, abs=1e-3)
    assert f.s_na_ponta(0, RO, 0.0) - f.s0 == pytest.approx(R - sela, abs=1e-3)
    curva = [q for p in _arestas(f) for q in p[:2] if q[0] < 100]
    assert max(q[0] for q in curva) == pytest.approx(R - sela, abs=1e-3)
    assert min(float(q[:, 0].min()) for q in faces_do_perfil(f)) == pytest.approx(0.0, abs=1e-3)
    [marca] = [m for m in fb.fabricacao(g.e).barras if a.id in {p.elemento_id for p in m.pecas}]
    assert {p.elemento_id for p in marca.pecas} == {a.id, b.id}
    assert marca.peca.uma_ponta and marca.peca.eixo_a_eixo
    assert not next(m.peca for m in fb.fabricacao(g.e).barras if m.peca.elemento_id == grande.id).uma_ponta


def test_segue_a_peca_grava_e_desliga(g, tmp_path):  # noqa: F811
    from estructo.modelo import ajuste_de_pecas as aj
    from estructo.modelo import vistas_trabalho as vt
    grande, pequeno = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (23.0, 0.0, 10.0), (23.0, 3.0, 10.0), PEQUENO)
    [x] = fazer(g, lgm.ENCONTRO, pequeno, grande)
    salvar(g.projeto, tmp_path / "a.estructo")
    lido = abrir(tmp_path / "a.estructo").edificios[0]
    assert lido.ligacoes_metalicas[-1].bocas == x.bocas
    # a cópia espelhada leva a boca: o outro lado do plano y = 5
    dif = aj.espelhar(g.e, [grande.id, pequeno.id], vt.VistaTrabalho("E", (0.0, 5.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
    g.h.executar(dif)
    copia = next(e.objeto for e in dif.criados if e.tipo == "BarraMetalica" and e.objeto.perfil == PEQUENO)
    assert min(10.0 - v[1] for v in malha(g, copia)) == pytest.approx(math.sqrt(R ** 2 - RI ** 2) / 1000, abs=1e-6)
    [y] = [e for e in g.e.ligacoes_metalicas if e.id == x.id]
    from dataclasses import replace
    g.h.executar(lgm.lancar(g.e, replace(y, parametros={**y.parametros, "boca": False})))
    assert not next(e for e in g.e.ligacoes_metalicas if e.id == x.id).bocas
    assert {round(1000 * v[1], 2) for v in malha(g, pequeno) if v[1] < 0.5} == {70.65}            # plana, na face


def test_recusas_e_perfil_aberto(g):  # noqa: F811
    grande, maior = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), PEQUENO), barra(g, "B2", (23.0, 0.0, 10.0), (23.0, 3.0, 10.0), GRANDE)
    from estructo.geometria import ligacoes_metalicas as gl
    with pytest.raises(lgm.LigacaoInvalida, match="passa ao lado"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENCONTRO, pecas=[maior.id, grande.id], parametros=lgm.padroes(lgm.ENCONTRO)))
    aberto = barra(g, "B3", (21.0, 0.0, 10.0), (21.0, 3.0, 10.0), W310)
    f = gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENCONTRO, pecas=[aberto.id, grande.id], parametros=lgm.padroes(lgm.ENCONTRO)))
    assert f.cortes and not f.bocas                                                              # o perfil aberto segue com a ponta plana


def test_boca_de_lobo_com_rasgo_na_outra_ponta(g):  # noqa: F811
    """MET.22b10: o rasgo da chapa de nó não desfaz a boca. Ele tira da parede 12 mm × 100 mm, entre os círculos de 44,45 e 41,80."""
    grande, pequeno = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (23.0, 0.0, 10.0), (23.0, 3.0, 10.0), PEQUENO)
    [x] = fazer(g, lgm.ENCONTRO, pequeno, grande)
    [antes] = solidos_do_elemento(g.e, pequeno.id)
    x.rasgos = [(pequeno.id, (23.0, 2.9, 10.0 + RO / 1000), (23.0, 3.0, 10.0 + RO / 1000), (1.0, 0.0, 0.0), 12.0)]
    [s] = solidos_do_elemento(g.e, pequeno.id)
    assert fechada(s) and len(s.vertices) > len(antes.vertices)

    com = em_y(s.vertices)                                    # as bordas do rasgo correm o tubo todo: a ponta ganha vértices e não perde nenhum
    assert all(min(math.dist(p, q) for q in com) < 2e-3 for p in em_y(antes.vertices))

    def faixa(raio):
        return 6 * math.sqrt(raio ** 2 - 36) + raio ** 2 * math.asin(6 / raio)
    assert antes.volume_exato - s.volume_exato == pytest.approx((faixa(RO) - faixa(RI)) * 100 * 1e-9, rel=0.02)


@pytest.mark.parametrize("plano, giro", [(60.0, 15.0), (75.0, 30.0)])
def test_tubos_finos_do_mesmo_diametro_vao_para_a_fabrica(g, plano, giro):  # noqa: F811
    """A geratriz do lado encosta na borda do outro tubo: o arredondamento da fabricação não pode tirá-la de lá (AS.11n)."""
    fino, t = "TC 42,20 × 3,00", math.radians(plano)
    grande = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), fino)
    chega = barra(g, "B2", (23.0, 0.0, 10.0), (23.0 + 2.5 * math.cos(t), 2.5 * math.sin(t), 10.0), fino)
    cm.aplicar(g.e, cm.alterar(g.e, chega.id, angulo=math.radians(giro)))
    fazer(g, lgm.ENCONTRO, chega, grande)
    # a ponta mais comprida para, no máximo, onde a parede toca o tubo; a peça tem de caber entre o eixo e a ponta livre
    assert 2500.0 - 2 * 21.1 / math.sin(t) < fabricada(g, chega).comprimento < 2500.0
