"""MET.42: recorte livre na ponta do perfil e corte no plano do SCU (pedido do Eng. Rodrigo de 27/12/2026).

As medidas esperadas são contas de geometria à mão com as seções do catálogo, em mm: W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2) e
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from test_macros_de_ligacao_met28 import fazer, g, galpao  # noqa: F401
from test_recorte_no_encontro_met34 import W200, W310, _com, barra, fabricada, fechada, malha

from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.poligonos import area
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.perfis_metalicos import contorno, perfil


def solta(g, **k):  # noqa: F811
    return barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), **k)


def scu(o, u, v):
    return vt.VistaTrabalho(aj.SCU, o, u, v)


# --- o dente das mesas --------------------------------------------------------------------------------------------------
def test_o_dente_em_cima_no_3d_e_na_fabricacao(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.NA_PONTA, b, recorte_raio=0.0)
    s = solidos_do_elemento(g.e, b.id)[0]
    # tira 30 mm de cima em 100 mm: a mesa, 100 × 5,2, e a alma até ela, 4,3 × 24,8 (o raio da concordância não existe nesta seção soldada ou é o do catálogo)
    tirado = _faixa(W200, 0.07, 0.10) * 0.1
    assert fechada(s) and s.volume_exato == pytest.approx(area(contorno(perfil(W200))) * 4.0 - tirado, rel=1e-6)
    assert min(v[0] for v in malha(g, b) if v[2] > 10.0701) == pytest.approx(20.1) and min(v[0] for v in malha(g, b)) == pytest.approx(20.0)
    assert not x.cortes                                       # não é ligação: só tira o dente
    [(a, c, v0, v1, raio)] = fabricada(g, b).recortes
    assert (a, c, v0, v1, raio) == pytest.approx((0.0, 100.0, 70.0, 100.0, 0.0), abs=1e-6)
    g.h.desfazer()
    assert not g.e.ligacoes_metalicas and min(v[0] for v in malha(g, b) if v[2] > 10.0701) == pytest.approx(20.0)


def _faixa(nome, v0, v1) -> float:
    from shapely.geometry import Polygon, box
    return Polygon(contorno(perfil(nome))).intersection(box(-1, v0, 1, v1)).area


def test_o_canto_do_dente_nasce_com_raio(g):  # noqa: F811
    # o maior até 20 que cabe entre a alma cortada e a mesa: 30 − 5,2 = 24,8, e 20 entra; com 20 de altura, 14,8, de 5 em 5: 10
    b = solta(g)
    [x] = fazer(g, lgm.NA_PONTA, b)
    assert x.recortes[0][5] == pytest.approx(0.020)
    g.h.executar(lgm.lancar(g.e, _com(x, recorte_cima=20.0)))
    assert g.e.ligacoes_metalicas[-1].recortes[0][5] == pytest.approx(0.010)
    with pytest.raises(cm.ComandoRecusado, match="o maior é 14 mm"):
        lgm.lancar(g.e, _com(x, recorte_cima=20.0, recorte_raio=15.0))


def test_dentes_diferentes_em_cima_e_embaixo_nas_duas_pontas(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.NA_PONTA, b, ponta=lgm.NAS_DUAS_PONTAS, recorte_baixo=40.0, recorte_comprimento_baixo=150.0)
    rs = fabricada(g, b).recortes
    assert sorted((round(r[0]), round(r[1]), round(r[2]), round(r[3])) for r in rs) == [
        (0, 100, 70, 100), (0, 150, -100, -60), (3850, 4000, -100, -60), (3900, 4000, 70, 100)]


# --- encurtar, esticar e inclinar ---------------------------------------------------------------------------------------
def test_encurtar_e_esticar_a_barra(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.NA_PONTA, b, ponta=lgm.NO_FIM, recuo=250.0, recorte_cima=0.0)
    assert max(v[0] for v in malha(g, b)) == pytest.approx(23.75) and (fabricada(g, b).s1 - fabricada(g, b).s0) == pytest.approx(3750.0)
    g.h.executar(lgm.lancar(g.e, _com(x, recuo=-120.0)))
    assert max(v[0] for v in malha(g, b)) == pytest.approx(24.12) and (fabricada(g, b).s1 - fabricada(g, b).s0) == pytest.approx(4120.0)
    assert (b.inicio, b.fim) == ((20.0, 0.0, 10.0), (24.0, 0.0, 10.0))         # a linha do pórtico não muda


@pytest.mark.parametrize("ponta, sinal, de", [(lgm.NO_INICIO, -1.0, 20.0), (lgm.NO_FIM, 1.0, 24.0)])
def test_ponta_inclinada_na_altura(g, ponta, sinal, de):  # noqa: F811
    # a 45° e com 200 mm de altura, a quina de cima avança 100 e a de baixo recua 100, nas duas pontas
    b = solta(g)
    fazer(g, lgm.NA_PONTA, b, ponta=ponta, inclina_altura=math.radians(45.0), recorte_cima=0.0)
    pts = malha(g, b)
    beirada = max if sinal > 0 else min
    assert beirada(v[0] for v in pts if v[2] > 10.0999) == pytest.approx(de + sinal * 0.1)
    assert beirada(v[0] for v in pts if v[2] < 9.9001) == pytest.approx(de - sinal * 0.1)
    p = fabricada(g, b)
    assert p.s1 - p.s0 == pytest.approx(4100.0) and any(p.pontas)               # o comprimento da peça é o da quina mais comprida


def test_dente_na_ponta_inclinada_conta_da_quina_mais_comprida(g):  # noqa: F811
    b = solta(g)
    # a mesa de cima passa 100 mm do eixo; o dente de 180 vai dela até 80 mm para dentro
    [x] = fazer(g, lgm.NA_PONTA, b, inclina_altura=math.radians(45.0), recorte_comprimento=180.0, recorte_raio=0.0)
    assert min(v[0] for v in malha(g, b) if v[2] > 10.0701) == pytest.approx(20.08)
    # a alma que sobra, até 70 acima do eixo, avança 70
    assert min(v[0] for v in malha(g, b)) == pytest.approx(19.93)
    assert fechada(solidos_do_elemento(g.e, b.id)[0])
    with pytest.raises(cm.ComandoRecusado, match="pelo menos 105 mm"):          # até o eixo, mais 5
        lgm.lancar(g.e, _com(x, recorte_comprimento=60.0))


def test_o_que_nao_se_corta(g):  # noqa: F811
    b = solta(g)
    [x] = gl.candidatas(g.e, lgm.NA_PONTA, [b.id])
    for valores, motivo in (({"recorte_cima": 0.0}, "diga quanto encurtar"), ({"recorte_cima": 100.0, "recorte_baixo": 90.0}, "quase toda a alma"),
                            ({"recuo": 3950.0}, "quase toda a peça"), ({"recorte_comprimento": 4500.0}, "mais comprido que a peça")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            lgm.lancar(g.e, _com(x, **valores))
    with pytest.raises(cm.ComandoRecusado, match="pilar"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.NA_PONTA, [g.p1.id]))
    with pytest.raises(cm.ComandoRecusado, match="não passa da linha"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.NA_PONTA, [g.v3.id], {"recuo": -50.0}))
    with pytest.raises(cm.ComandoRecusado, match="não é um perfil I ou U"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.NA_PONTA, [g.d1.id]))


# --- junto das outras ligações ------------------------------------------------------------------------------------------
def test_conta_de_onde_a_outra_ligacao_deixa_a_ponta(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.0, 10.0), (23.0, 4.0, 10.0))
    [x] = fazer(g, lgm.NA_PONTA, chega, recorte_cima=0.0, recorte_baixo=30.0)
    assert x.recortes[0][1][1] == pytest.approx(0.0)

    def executar(dif):                                       # como a janela executa
        g.h.executar(lgm.ajustar_ligacoes(g.e, dif))
        [r] = next(q for q in g.e.ligacoes_metalicas if q.id == x.id).recortes
        return r[1][1], r[2][1]
    # o corte para na ponta da mesa, a 82,5 do eixo, e o dente vai atrás dele
    assert executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.ENCONTRO, [chega.id, apoio.id], {"onde": lgm.ANTES_DAS_MESAS}))) == pytest.approx((0.0825, 0.1825))
    e = g.e.ligacoes_metalicas[-1]
    assert executar(lgm.lancar(g.e, _com(e, folga=10.0))) == pytest.approx((0.0925, 0.1925))
    assert executar(cm.alterar(g.e, apoio.id, perfil=W200)) == pytest.approx((0.06, 0.16))              # bf 100: 50 + 10
    assert executar(cm.apagar(g.e, [e.id])) == pytest.approx((0.0, 0.1))


def test_o_dente_que_a_outra_ligacao_ja_fez_se_muda_nela(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.15, 10.055), (23.0, 4.0, 10.055))
    [e] = fazer(g, lgm.ENCONTRO, chega, apoio)
    with pytest.raises(cm.ComandoRecusado, match=f"{e.nome} já recorta esta ponta em cima"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.NA_PONTA, [chega.id]))
    fazer(g, lgm.NA_PONTA, chega, recorte_cima=0.0, recorte_baixo=30.0)          # embaixo é dela


def test_a_viga_com_dente_continua_com_a_ligacao_tipica(g):  # noqa: F811
    antes = fabricada(g, g.v3)
    fazer(g, lgm.NA_PONTA, g.v3, ponta=lgm.NO_FIM, recorte_cima=25.0, recorte_comprimento=70.0)
    depois = fabricada(g, g.v3)
    assert (antes.s0, antes.s1, len(antes.furos)) == (depois.s0, depois.s1, len(depois.furos)) and antes.furos
    assert len(depois.recortes) == len(antes.recortes) + (0 if any(r[1] > antes.s1 - 1 for r in antes.recortes) else 1)


# --- espelhar -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", [W200, "U 100 × 50 × 3,00"])
@pytest.mark.parametrize("plano", [scu((30.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), scu((0.0, 0.0, 12.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))])
def test_a_espelhada_se_refaz_no_mesmo_lugar(g, nome, plano):  # noqa: F811
    b = barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 1.0, 10.5), perfil(nome).nome, angulo=0.2)
    fazer(g, lgm.NA_PONTA, b, recuo=20.0, inclina_altura=0.3, inclina_largura=-0.2, recorte_comprimento=150.0)
    g.h.executar(aj.espelhar(g.e, [b.id], plano))
    x = g.e.ligacoes_metalicas[-1]
    assert x.pecas != [b.id]
    novo = gl.gerar(g.e, replace(x))
    for antigos, novos in ((x.cortes, novo.cortes), (x.recortes, novo.recortes)):
        assert len(antigos) == len(novos) == 1
        for p, q in zip(antigos[0][1:], novos[0][1:]):
            assert p == pytest.approx(q, abs=2e-6)


def test_o_enrijecedor_espelhado_se_refaz_no_mesmo_lado(g):  # noqa: F811
    b = barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), W310)
    fazer(g, lgm.ENRIJECEDORES, b, lado=lgm.UM_LADO, posicao=1000.0, inclina_largura=0.3)
    g.h.executar(aj.espelhar(g.e, [b.id], scu((30.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))))
    x = g.e.ligacoes_metalicas[-1]
    c = next(c for c in g.e.chapas_metalicas if c.id in x.criadas.values())
    [nova] = gl.gerar(g.e, x).chapas.values()
    meio = lambda q: [sum(q.ponto(*p)[k] for p in q.contorno) / len(q.contorno) for k in range(3)]  # noqa: E731
    assert meio(nova) == pytest.approx(meio(c), abs=1e-5)


# --- cortar no SCU ------------------------------------------------------------------------------------------------------
def test_cortar_no_plano_inclinado_do_scu(g):  # noqa: F811
    b = solta(g)
    r = math.sqrt(0.5)
    # o plano passa em x = 23,5 na altura do eixo e deita 45°, com o alto para o fim: x = 23,5 + (z − 10)
    g.h.executar(aj.cortar_no_scu(g.e, [b.id], scu((23.5, 0.0, 10.0), (0.0, 1.0, 0.0), (r, 0.0, r))))
    [x] = g.e.ligacoes_metalicas
    assert (x.tipo, x.parametros["ponta"], x.parametros["recuo"]) == (lgm.NA_PONTA, lgm.NO_FIM, 500.0)
    pts = [v for v in malha(g, b) if v[0] > 22.0]
    assert pts and all(v[0] == pytest.approx(23.5 + v[2] - 10.0) for v in pts)
    # de novo na mesma ponta, noutro plano: é o mesmo recorte, mudado, e a barra volta a crescer
    g.h.executar(aj.cortar_no_scu(g.e, [b.id], scu((24.2, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))))
    assert len(g.e.ligacoes_metalicas) == 1 and max(v[0] for v in malha(g, b)) == pytest.approx(24.2)
    assert max(v[0] for v in malha(g, b) if v[2] < 9.91) == pytest.approx(24.2)


def test_cortar_no_scu_pelo_inicio_e_de_lado(g):  # noqa: F811
    b = solta(g)
    c, s = math.cos(0.4), math.sin(0.4)
    g.h.executar(aj.cortar_no_scu(g.e, [b.id], scu((20.3, 0.0, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))))
    pts = [v for v in malha(g, b) if v[0] < 21.0]
    assert pts and all(v[0] == pytest.approx(20.3 + v[1] * math.tan(0.4)) for v in pts)


def test_cortar_no_scu_recusa(g):  # noqa: F811
    b = solta(g)
    with pytest.raises(cm.ComandoRecusado, match="corre ao longo"):
        aj.cortar_no_scu(g.e, [b.id], scu((22.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    with pytest.raises(cm.ComandoRecusado, match="já acaba no plano"):
        aj.cortar_no_scu(g.e, [b.id], scu((24.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
    fora: list[str] = []
    aj.cortar_no_scu(g.e, [b.id, g.p1.id], scu((23.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), fora)
    assert len(fora) == 1


def test_pela_ia(g):  # noqa: F811
    from estructo.aplicacao import catalogo as ct
    b = solta(g)
    g.h.executar(ct.recortar_a_ponta(g.e, [b.id], "duas", encurtar=10.0, altura_embaixo=40.0))
    [x] = g.e.ligacoes_metalicas
    assert len(x.cortes) == len(x.recortes) == 2 and min(v[0] for v in malha(g, b)) == pytest.approx(20.01)
    with pytest.raises(cm.ComandoRecusado, match="início, fim ou duas"):
        ct.recortar_a_ponta(g.e, [b.id], "meio")


def test_a_ficha_do_u_desenha_o_dente_na_alma_das_costas(g):  # noqa: F811
    """A alma do U está nas costas, na borda da largura de 50: de cima, as linhas do dente correm ali, e não no meio."""
    from estructo.aplicacoes.metalica_folha import _arestas
    b = barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), "U 100 × 50 × 3,00")
    fazer(g, lgm.NA_PONTA, b, recorte_raio=0.0)
    us = {round(abs(a[1]), 2) for a, c, *_x in _arestas(fabricada(g, b)) if a[2] == c[2] == pytest.approx(20.0) and abs(a[0] - c[0]) > 50}
    assert us == {25.0, 22.0}                                # 50/2 e 50/2 − 3


# --- da revisão ---------------------------------------------------------------------------------------------------------
def trechos_da_viga(g, viga):  # noqa: F811
    from estructo.geometria.solidos_metalicos import das_vigas
    return [(round(min(v[1] for v in s.vertices), 4), round(max(v[1] for v in s.vertices), 4)) for s in das_vigas(g.e, {viga.id})[viga.id]]


@pytest.mark.parametrize("ponta, fica", [(lgm.NO_INICIO, (0.2, 5.0)), (lgm.NO_FIM, (0.0, 4.8)), (lgm.NAS_DUAS_PONTAS, (0.2, 4.8))])
def test_em_todas_as_repeticoes_do_pavimento(g, ponta, fica):  # noqa: F811
    g.mez.repeticoes = 3
    [x] = fazer(g, lgm.NA_PONTA, g.v3, ponta=ponta, recuo=200.0)
    assert trechos_da_viga(g, g.v3) == [fica] * 3 and len(x.cortes) == (6 if ponta == lgm.NAS_DUAS_PONTAS else 3)


def test_os_furos_da_tipica_descem_para_a_alma_que_sobra(g):  # noqa: F811
    fazer(g, lgm.NA_PONTA, g.v3, recorte_cima=80.0, recorte_comprimento=150.0)
    p = fabricada(g, g.v3)
    # o dente tira de 20 a 100 mm acima do eixo; nenhum furo do começo da viga fica a menos de 1,25 d da borda nova
    perto = [f for f in p.furos if f.s < 200.0]
    assert perto and all(f.v + f.d / 2 < 20.0 for f in perto) and any(f.v > 20.0 for f in p.furos if f.s > 4000.0)
    [r] = [r for r in p.recortes if r[0] < 200.0 and r[3] > 0]
    assert (r[0], r[1], r[2]) == (p.s0, pytest.approx(150.0), pytest.approx(20.0))


def test_o_dente_do_usuario_manda_na_mesa_dele(g):  # noqa: F811
    fazer(g, lgm.NA_PONTA, g.v3, recorte_cima=10.0, recorte_comprimento=600.0, recorte_raio=0.0)
    [r] = [r for r in fabricada(g, g.v3).recortes if r[0] < 200.0 and r[3] > 0]
    assert (r[1], r[3] - r[2]) == pytest.approx((600.0, 10.0))


def test_viga_do_pavimento_com_ponta_inclinada_e_dente(g):  # noqa: F811
    fazer(g, lgm.NA_PONTA, g.v3, inclina_altura=0.5, recorte_comprimento=200.0)
    p = fabricada(g, g.v3)
    # a quina de cima passa 100·tan 0,5 = 54,6 do eixo, e o dente começa nela
    [r] = [r for r in p.recortes if r[0] < 200.0]
    assert (p.s0, r[0], r[1]) == pytest.approx((-54.63, -54.63, 145.37), abs=0.01)


def test_viga_do_pavimento_espelhada_se_refaz_na_mesma_ponta(g):  # noqa: F811
    from estructo.modelo import elementos as el
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(30.0, 0.0), (30.0, 5.0)], perfil=W200))
    v9 = g.mez.vigas[-1]
    fazer(g, lgm.NA_PONTA, v9, recuo=500.0, inclina_altura=0.2, inclina_largura=0.3, recorte_comprimento=150.0)
    g.h.executar(cm.espelhar(g.e, [v9.id], (40.0, 0.0), (40.0, 1.0)))
    x = g.e.ligacoes_metalicas[-1]
    assert x.pecas != [v9.id] and x.parametros["ponta"] == lgm.NO_FIM
    novo = gl.gerar(g.e, replace(x))
    for antigos, novos in ((x.cortes, novo.cortes), (x.recortes, novo.recortes)):
        for p, q in zip(antigos[0][1:], novos[0][1:]):
            assert p == pytest.approx(q, abs=2e-6)


def test_o_enrijecedor_do_pilar_espelhado_fica_no_lado_dele(g):  # noqa: F811
    fazer(g, lgm.ENRIJECEDORES, g.p1, lado=lgm.UM_LADO, posicao=1000.0)
    g.h.executar(cm.espelhar(g.e, [g.p1.id], (30.0, 0.0), (30.0, 1.0)))
    x = g.e.ligacoes_metalicas[-1]
    c = next(c for c in g.e.chapas_metalicas if c.id in x.criadas.values())
    [nova] = gl.gerar(g.e, x).chapas.values()
    assert sum(nova.ponto(*p)[0] for p in nova.contorno) == pytest.approx(sum(c.ponto(*p)[0] for p in c.contorno), abs=1e-3)


def test_um_recorte_so_por_ponta(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.NA_PONTA, b)
    for ponta in (lgm.NO_INICIO, lgm.NAS_DUAS_PONTAS):
        with pytest.raises(cm.ComandoRecusado, match=f"{x.nome} já recorta"):
            lgm.lancar(g.e, gl.candidatas(g.e, lgm.NA_PONTA, [b.id], {"ponta": ponta}))
    [y] = fazer(g, lgm.NA_PONTA, b, ponta=lgm.NO_FIM)
    with pytest.raises(cm.ComandoRecusado, match=f"{x.nome} já recorta"):
        lgm.lancar(g.e, _com(y, ponta=lgm.NO_INICIO))


def test_o_scu_tira_o_lado_mais_curto_da_peca_como_ela_esta(g):  # noqa: F811
    b = solta(g)
    em = lambda x: scu((x, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))  # noqa: E731
    g.h.executar(aj.cortar_no_scu(g.e, [b.id], em(21.5)))
    g.h.executar(aj.cortar_no_scu(g.e, [b.id], em(22.2)))
    xs = [v[0] for v in malha(g, b)]
    assert (min(xs), max(xs)) == pytest.approx((22.2, 24.0))


def test_o_dente_conta_da_quina_da_mesa_tambem_com_o_lado_de_baixo_mais_comprido(g):  # noqa: F811
    b = solta(g)
    # a −45° a quina de cima recua 100 e a face de dentro da mesa, 94,8: o dente de 180 acaba a 94,8 + 180 do eixo
    fazer(g, lgm.NA_PONTA, b, inclina_altura=math.radians(-45.0), recorte_comprimento=180.0, recorte_raio=0.0)
    assert min(v[0] for v in malha(g, b) if v[2] > 10.0701) == pytest.approx(20.2748)


def test_o_dente_na_ponta_que_outra_ligacao_cortou_obliqua(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.0, 10.0), (26.0, 3.0, 10.0))
    fazer(g, lgm.ENCONTRO, chega, apoio, onde=lgm.ANTES_DAS_MESAS)
    [x] = fazer(g, lgm.NA_PONTA, chega, recorte_comprimento=150.0)
    # a mesa de 100 cortada a 45°: a quina comprida passa 50 do eixo, e o dente entra 150 − 50 = 100
    [(_i, a, c, *_v)] = x.recortes
    assert 1000 * math.dist(a, c) == pytest.approx(100.0)


def test_o_dente_na_viga_inclinada_do_pavimento_mede_o_mesmo_nas_duas_pontas(g):  # noqa: F811
    from estructo.aplicacoes.metalica_conjuntos import _da_quina
    from estructo.modelo import elementos as el
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(30.0, 0.0), (30.0, 5.0)], perfil=W200, dfs=0.0, dfs_fim=1.5))
    # desce 1,5 m em 5, e a ponta natural é a prumo: de um lado a quina de cima passa 0,3 × 100 = 30 do eixo; do outro, recua
    [x] = fazer(g, lgm.NA_PONTA, g.mez.vigas[-1], ponta=lgm.NAS_DUAS_PONTAS, recorte_comprimento=150.0, recorte_raio=0.0)
    assert not x.cortes
    p = fabricada(g, g.mez.vigas[-1])
    [r, s] = p.recortes
    assert (r[0], r[1]) == pytest.approx((-30.0, 120.0)) and [_da_quina(p, q[0], q[1], True) for q in (r, s)] == pytest.approx([150.0, 150.0])


def test_a_opcao_das_duas_pontas_diz_o_que_faz(g):
    """O texto da opção é o que a tela mostra e o que fica gravado na ligação."""
    ponta = next(p for p in lgm.PARAMETROS[lgm.NA_PONTA] if p.chave == "ponta")
    assert ponta.opcoes == ("No início da peça", "No fim da peça", "Nas duas pontas")
    [x] = fazer(g, lgm.NA_PONTA, g.v3, ponta="Nas duas pontas", recorte_cima=40.0, recorte_comprimento=150.0)
    assert x.parametros["ponta"] == "Nas duas pontas" and not x.problema


def test_nenhum_nome_das_ligacoes_e_definido_duas_vezes():
    """O segundo valeria também para quem usa o primeiro, sem erro nenhum."""
    import ast
    from collections import Counter
    from pathlib import Path
    nomes = Counter(e.id for n in ast.parse(Path(lgm.__file__).read_text(encoding="utf-8")).body if isinstance(n, ast.Assign)
                    for t in n.targets for e in ast.walk(t) if isinstance(e, ast.Name) and isinstance(e.ctx, ast.Store))
    assert not [n for n, vezes in nomes.items() if vezes > 1]
