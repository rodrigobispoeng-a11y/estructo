"""MET.42c: dividir, cortar e unir a peça que tem ligação ou solda, e a de altura variável (D-4402). Oráculo: as chapas e os parafusos não saem do lugar, e
cada um fica no pedaço em que está; as alturas, por semelhança de triângulos."""
import copy
import math

import numpy as np
import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.perfis_metalicos import nome_variavel
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401

W = "W 310 × 38,7"


def _barra(g, nome, a, b, perfil=W, **k):
    x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, funcao="Viga de cobertura", **k)
    g.e.barras_metalicas.append(x)
    return x


def _executar(g, dif):
    g.h.executar(lgm.ajustar_ligacoes(g.e, dif))


def _lugares(g, *fora):
    """Os centros das chapas e os lugares dos parafusos, arredondados: não mudam quando a peça se divide."""
    chapas = [tuple(np.round(np.mean([c.ponto(*p) for p in c.contorno], axis=0), 3) + 0.0) for c in g.e.chapas_metalicas]
    return sorted(chapas), sorted(tuple(np.round(p, 3) + 0.0) for q in g.e.parafusos_metalicos for p in q.lugares)


def _b(g, nome):
    return next(b for b in g.e.barras_metalicas if b.nome == nome)


def _novas(g, havia):
    return [b for b in g.e.barras_metalicas if b.id not in havia]


@pytest.fixture
def viga(g):
    """Uma viga de 6 m, longe do galpão, entre dois pilares."""
    p1 = bm.BarraMetalica("P91", inicio=(40.0, 0.0, 0.0), fim=(40.0, 0.0, 6.0), perfil="HP 250 × 62,0", funcao="Pilar")
    p2 = bm.BarraMetalica("P92", inicio=(46.0, 0.0, 0.0), fim=(46.0, 0.0, 6.0), perfil="HP 250 × 62,0", funcao="Pilar")
    g.e.barras_metalicas += [p1, p2]
    v = _barra(g, "V0", (40.0, 0.0, 4.0), (46.0, 0.0, 4.0))
    return v, p1, p2


def test_cada_ponta_fica_com_a_ligacao_dela(g, viga):
    v, p1, p2 = viga
    a, = fazer(g, lgm.TOPO, v, p1)
    b, = fazer(g, lgm.TOPO, v, p2)
    antes, havia, lugares = copy.deepcopy(g.e), {x.id for x in g.e.barras_metalicas}, _lugares(g)
    _executar(g, ee.dividir(g.e, [v.id], partes=2))
    nova, = _novas(g, havia)
    x, y = (next(q for q in g.e.ligacoes_metalicas if q.id == i.id) for i in (a, b))
    assert (x.pecas, y.pecas) == ([v.id, p1.id], [nova.id, p2.id]) and not x.problema and not y.problema
    assert _lugares(g) == lugares and x.criadas == a.criadas and y.criadas == b.criadas
    # a solda da chapa de topo é na peça que ficou com ela
    assert {s.principal for s in g.e.soldas_metalicas if s.id in y.criadas.values()} & {nova.id, *y.criadas.values()}
    assert not any(v.id in s.ids for s in g.e.soldas_metalicas if s.id in y.criadas.values())
    # e de volta
    _executar(g, ee.unir(g.e, [v.id, nova.id]))
    assert _lugares(g) == lugares and [q.pecas for q in g.e.ligacoes_metalicas if q.id in (a.id, b.id)] == [[v.id, p1.id], [v.id, p2.id]]
    for _ in range(2):
        g.h.desfazer()
    assert g.e.barras_metalicas == antes.barras_metalicas and g.e.ligacoes_metalicas == antes.ligacoes_metalicas and g.e.soldas_metalicas == antes.soldas_metalicas


def test_o_apoio_dividido_fica_com_a_ligacao_no_pedaco_certo(g, viga):
    v, p1, _p2 = viga
    x, = fazer(g, lgm.TOPO, v, p1)
    lugares, havia = _lugares(g), {b.id for b in g.e.barras_metalicas}
    _executar(g, ee.dividir(g.e, [p1.id], distancia=2.0))          # a viga chega a 4 m
    nova, = _novas(g, havia)
    assert next(q for q in g.e.ligacoes_metalicas if q.id == x.id).pecas == [v.id, nova.id] and _lugares(g) == lugares


def test_o_corte_por_dentro_da_ligacao_e_recusado(g, viga):
    v, p1, _p2 = viga
    x, = fazer(g, lgm.TOPO, v, p1)
    with pytest.raises(cm.ComandoRecusado, match=f"o corte passa por {x.nome}"):
        ee.dividir(g.e, [p1.id], distancia=4.05)


def test_os_enrijecedores_se_repartem(g, viga):
    v = viga[0]
    x, = fazer(g, lgm.ENRIJECEDORES, v, posicao=1000.0, quantidade=5, passo=900.0)          # 1,0 1,9 2,8 3,7 4,6
    lugares, havia = _lugares(g), {b.id for b in g.e.barras_metalicas}
    _executar(g, ee.dividir(g.e, [v.id], distancia=2.5))
    nova, = _novas(g, havia)
    dela = {q.pecas[0]: (q.parametros["posicao"], q.parametros["quantidade"]) for q in g.e.ligacoes_metalicas if q.tipo == lgm.ENRIJECEDORES}
    assert dela == {v.id: (1000.0, 2), nova.id: (pytest.approx(300.0), 3)} and _lugares(g) == lugares
    with pytest.raises(cm.ComandoRecusado, match="o corte passa por"):
        ee.dividir(g.e, [v.id], distancia=1.0)


def test_o_enrijecedor_do_meio_continua_onde_estava(g, viga):
    """Sem posição dita ele fica no meio da peça: no pedaço, tem de ganhar a dele."""
    v = viga[0]
    x, = fazer(g, lgm.ENRIJECEDORES, v)
    lugares = _lugares(g)
    _executar(g, ee.dividir(g.e, [v.id], distancia=4.0))
    assert _lugares(g) == lugares
    assert next(q for q in g.e.ligacoes_metalicas if q.id == x.id).parametros["posicao"] == pytest.approx(3000.0)


def test_cortar_na_emenda_e_unir_sem_ela(g, viga):
    v = viga[0]
    x, = fazer(g, lgm.TALAS, v, posicao=2000.0)
    lugares, havia = _lugares(g), {b.id for b in g.e.barras_metalicas}
    with pytest.raises(cm.ComandoRecusado, match="o corte passa por"):
        ee.dividir(g.e, [v.id], distancia=2.1)
    _executar(g, ee.dividir(g.e, [v.id], distancia=2.0))
    nova, = _novas(g, havia)
    assert next(q for q in g.e.ligacoes_metalicas if q.id == x.id).pecas == [v.id, nova.id] and _lugares(g) == lugares
    dif = ee.unir(g.e, [v.id, nova.id])
    assert f"saiu a ligação {x.nome}" in dif.descricao
    _executar(g, dif)
    assert not g.e.ligacoes_metalicas and not g.e.chapas_metalicas and not g.e.parafusos_metalicos and v.fim == (46.0, 0.0, 4.0)


def test_o_trecho_cortado_leva_a_ligacao(g, viga):
    v, p1, p2 = viga
    a, = fazer(g, lgm.TOPO, v, p1)
    b, = fazer(g, lgm.TOPO, v, p2)
    dif = ee.cortar_por_linha(g.e, [v.id], (44.0, -1.0), (44.0, 1.0), (45.0, 0.0))
    assert dif.descricao.endswith(f"saiu a ligação {b.nome}")
    _executar(g, dif)
    assert [q.id for q in g.e.ligacoes_metalicas] == [a.id] and v.fim == (44.0, 0.0, 4.0)
    assert {c.id for c in g.e.chapas_metalicas} <= set(a.criadas.values())
    g.h.desfazer()
    assert {q.id for q in g.e.ligacoes_metalicas} == {a.id, b.id}


def test_cortar_o_comeco_a_peca_assume_o_resto(g, viga):
    v, _p1, p2 = viga
    b, = fazer(g, lgm.TOPO, v, p2)
    lugares = _lugares(g)
    _executar(g, ee.cortar_por_linha(g.e, [v.id], (42.0, -1.0), (42.0, 1.0), (41.0, 0.0)))
    assert v.inicio == (42.0, 0.0, 4.0) and _lugares(g) == lugares and g.e.ligacoes_metalicas[0].pecas == [v.id, p2.id]


def test_o_recorte_na_ponta_segue_a_ponta(g, viga):
    v = viga[0]
    x, = fazer(g, lgm.NA_PONTA, v, ponta=lgm.NAS_DUAS, recorte_cima=40.0)
    havia = {b.id for b in g.e.barras_metalicas}
    _executar(g, ee.dividir(g.e, [v.id], partes=3))
    novas = _novas(g, havia)
    ultima = next(b for b in novas if b.fim == (46.0, 0.0, 4.0))
    assert sorted((q.pecas[0], q.parametros["ponta"]) for q in g.e.ligacoes_metalicas) == sorted([(v.id, lgm.NO_INICIO), (ultima.id, lgm.NO_FIM)])
    assert all(q.recortes and not q.problema for q in g.e.ligacoes_metalicas)
    _executar(g, ee.unir(g.e, [v.id, *(b.id for b in novas)]))
    assert sorted((q.pecas[0], q.parametros["ponta"]) for q in g.e.ligacoes_metalicas) == sorted([(v.id, lgm.NO_INICIO), (v.id, lgm.NO_FIM)])


def test_a_solda_fica_com_o_pedaco_da_chapa(g, viga):
    v = viga[0]
    chapas = []
    for k, x in enumerate((41.0, 45.0)):                                 # em pé, sobre a mesa de cima
        c = ps.ChapaMetalica(f"CH9{k}", espessura=10.0, origem=(x, -0.05, 4.155), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0),
                             contorno=[(0.0, 0.0), (0.1, 0.0), (0.1, 0.1), (0.0, 0.1)])
        chapas.append(c)
    g.e.chapas_metalicas += chapas
    s = ps.SoldaMetalica("S91", principal=v.id, secundarias=[c.id for c in chapas], manda=v.id)
    g.e.soldas_metalicas.append(s)
    havia = {b.id for b in g.e.barras_metalicas}
    with pytest.raises(cm.ComandoRecusado, match="o corte passa por S91"):
        ee.dividir(g.e, [v.id], distancia=1.0)
    _executar(g, ee.dividir(g.e, [v.id], partes=2))
    nova, = _novas(g, havia)
    assert sorted((q.principal, q.secundarias, q.manda) for q in g.e.soldas_metalicas) == sorted([(v.id, [chapas[0].id], v.id), (nova.id, [chapas[1].id], nova.id)])
    assert len({q.nome for q in g.e.soldas_metalicas}) == 2
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S95", principal=v.id, secundarias=[nova.id], tipo=ps.TOTAL))         # a do encontro
    _executar(g, ee.unir(g.e, [v.id, nova.id]))
    assert sorted((q.principal, q.secundarias) for q in g.e.soldas_metalicas) == sorted([(v.id, [chapas[0].id]), (v.id, [chapas[1].id])])


def test_a_solda_em_que_a_peca_e_secundaria(g, viga):
    v, p1, p2 = viga
    g.e.soldas_metalicas += [ps.SoldaMetalica("S91", principal=p1.id, secundarias=[v.id]), ps.SoldaMetalica("S92", principal=p2.id, secundarias=[v.id])]
    havia = {b.id for b in g.e.barras_metalicas}
    _executar(g, ee.dividir(g.e, [v.id], partes=2))
    nova, = _novas(g, havia)
    assert [s.secundarias for s in g.e.soldas_metalicas] == [[v.id], [nova.id]]


def test_a_viga_do_pavimento_com_ligacao(g):
    """V1 vai de pilar a pilar no mezanino e recebe a V3, que chega a 3 m."""
    x, = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    lugares, havia = _lugares(g), {v.id for v in g.mez.vigas}
    _executar(g, ee.dividir(g.e, [g.v1.id], distancia=2.0))
    nova, = (v for v in g.mez.vigas if v.id not in havia)
    y = next(q for q in g.e.ligacoes_metalicas if q.id == x.id)
    assert y.pecas == [g.v3.id, nova.id] and _lugares(g) == lugares and not y.problema
    _executar(g, ee.unir(g.e, [g.v1.id, nova.id]))
    assert next(q for q in g.e.ligacoes_metalicas if q.id == x.id).pecas == [g.v3.id, g.v1.id] and _lugares(g) == lugares


def test_a_viga_de_aco_do_pavimento_se_divide_e_so_se_une_com_o_mesmo_perfil(g):
    """A de aço era recusada até sem ligação nenhuma."""
    havia, total = {v.id for v in g.mez.vigas}, ee.comprimento(g.v1)
    _executar(g, ee.dividir(g.e, [g.v1.id], partes=2))
    nova, = (v for v in g.mez.vigas if v.id not in havia)
    assert ee.comprimento(g.v1) == ee.comprimento(nova) == pytest.approx(total / 2) and nova.perfil == g.v1.perfil and (nova.b, nova.h) == (g.v1.b, g.v1.h)
    nova.perfil = "W 200 × 15,0"
    with pytest.raises(cm.ComandoRecusado, match="perfis diferentes"):
        ee.unir(g.e, [g.v1.id, nova.id])


def test_unir_por_dentro_de_uma_ligacao_e_recusado(g, viga):
    """Duas vigas que chegam ao mesmo pilar, uma de cada lado: a peça unida atravessaria o pilar."""
    v, _p1, p2 = viga
    w = _barra(g, "V92", (46.0, 0.0, 4.0), (50.0, 0.0, 4.0))
    fazer(g, lgm.TOPO, v, p2)
    with pytest.raises(cm.ComandoRecusado, match="CT1"):
        ee.unir(g.e, [v.id, w.id])


# --- altura variável ----------------------------------------------------------------------------------------------------
def test_dividir_e_unir_a_barra_de_altura_variavel(g):
    """De 400 a 1000 em 6 m: 100 mm por metro."""
    b = _barra(g, "V0", (40.0, 9.0, 4.0), (46.0, 9.0, 4.0), nome_variavel(400, 1000, 200, 8, 12.5))
    havia, antes = {x.id for x in g.e.barras_metalicas}, copy.deepcopy(b)
    _executar(g, ee.dividir(g.e, [b.id], partes=3))
    assert [x.perfil for x in sorted([b, *_novas(g, havia)], key=lambda x: x.inicio)] == [nome_variavel(p, q, 200, 8, 12.5) for p, q in ((400, 600), (600, 800), (800, 1000))]
    novas = _novas(g, havia)
    x = novas[0]                                             # uma lançada ao contrário une do mesmo jeito
    x.inicio, x.fim, x.perfil = x.fim, x.inicio, nome_variavel(800, 600, 200, 8, 12.5) if x.inicio[0] == 42.0 else nome_variavel(1000, 800, 200, 8, 12.5)
    _executar(g, ee.unir(g.e, [b.id, *(x.id for x in novas)]))
    assert (b.perfil, b.inicio, b.fim) == (antes.perfil, antes.inicio, antes.fim)


def test_altura_variavel_com_o_perfil_alem_da_linha(g):
    """O perfil vai de −1 a 7 m, 8 m ao todo, de 400 a 1200: em 2 m, a 3 m da ponta, 700."""
    b = _barra(g, "V0", (40.0, 9.0, 4.0), (46.0, 9.0, 4.0), nome_variavel(400, 1200, 200, 8, 12.5), ponta_inicio=1.0, ponta_fim=1.0)
    havia = {x.id for x in g.e.barras_metalicas}
    _executar(g, ee.dividir(g.e, [b.id], distancia=2.0))
    nova, = _novas(g, havia)
    assert (b.perfil, nova.perfil) == (nome_variavel(400, 700, 200, 8, 12.5), nome_variavel(700, 1200, 200, 8, 12.5))
    assert (b.ponta_inicio, b.ponta_fim, nova.ponta_inicio, nova.ponta_fim) == (1.0, 0.0, 0.0, 1.0)
    _executar(g, ee.unir(g.e, [b.id, nova.id]))
    assert b.perfil == nome_variavel(400, 1200, 200, 8, 12.5) and (b.ponta_inicio, b.ponta_fim) == (1.0, 1.0)


def test_unir_altura_variavel_que_faz_bico_e_recusado(g):
    a = _barra(g, "V0", (40.0, 9.0, 4.0), (43.0, 9.0, 4.0), nome_variavel(400, 800, 200, 8, 12.5))
    b = _barra(g, "V94", (43.0, 9.0, 4.0), (46.0, 9.0, 4.0), nome_variavel(800, 400, 200, 8, 12.5))
    with pytest.raises(cm.ComandoRecusado, match="outra forma|são iguais"):
        ee.unir(g.e, [a.id, b.id])
    b.perfil = nome_variavel(800, 1000, 200, 8, 12.5)
    with pytest.raises(cm.ComandoRecusado, match="não segue reta"):
        ee.unir(g.e, [a.id, b.id])
    b.perfil = W
    with pytest.raises(cm.ComandoRecusado, match="perfis diferentes"):
        ee.unir(g.e, [a.id, b.id])


def test_dividir_a_altura_variavel_com_ligacao_na_ponta(g):
    p = bm.BarraMetalica("P91", inicio=(40.0, 0.0, 0.0), fim=(40.0, 0.0, 6.0), perfil="HP 250 × 62,0", funcao="Pilar")
    g.e.barras_metalicas.append(p)
    v = _barra(g, "V0", (40.0, 0.0, 4.0), (46.0, 0.0, 4.0), nome_variavel(800, 400, 200, 8, 12.5))
    x, = fazer(g, lgm.TOPO, v, p)
    lugares = _lugares(g)
    _executar(g, ee.dividir(g.e, [v.id], partes=2))
    assert _lugares(g) == lugares and math.isclose(v.fim[0], 43.0) and next(q for q in g.e.ligacoes_metalicas if q.id == x.id).pecas == [v.id, p.id]


# --- cada tipo de ligação: dividir a 30 e a 52 % e unir, sem nada sair do lugar -------------------------------------------
def _ida_e_volta(g, peca, partes=(0.3, 0.52)):
    lugares, ligacoes, tamanho = _lugares(g), [(x.tipo, len(x.pecas)) for x in g.e.ligacoes_metalicas], ee.comprimento(peca)
    assert not any(x.problema for x in g.e.ligacoes_metalicas)
    for t in partes:
        havia = {b.id for b in g.e.barras_metalicas}
        _executar(g, ee.dividir(g.e, [peca.id], distancia=round(tamanho * t, 3)))
        nova, = _novas(g, havia)
        assert _lugares(g) == lugares and not any(x.problema for x in g.e.ligacoes_metalicas)
        _executar(g, ee.unir(g.e, [peca.id, nova.id]))
        peca, = (b for b in g.e.barras_metalicas if b.id in (peca.id, nova.id))
        assert _lugares(g) == lugares and [(x.tipo, len(x.pecas)) for x in g.e.ligacoes_metalicas] == ligacoes
        assert peca.comprimento == pytest.approx(tamanho)


@pytest.mark.parametrize("tipo, quem", [(lgm.BASE, "p"), (lgm.TOPO, "vp"), (lgm.VIGA_SOLDADA, "vp"), (lgm.SIMPLES, "wv"), (lgm.CANTONEIRAS, "wv"), (lgm.NO, "dv")])
def test_ida_e_volta_de_cada_ligacao(g, viga, tipo, quem):
    v, p, _p2 = viga
    pecas = {"v": v, "p": p, "w": _barra(g, "V1", (43.0, 0.0, 4.0), (43.0, 5.0, 4.0), "W 200 × 15,0"), "d": _barra(g, "D1", (40.0, 0.0, 0.5), (43.0, 0.0, 4.0), 'L 2" × 1/4"')}
    fazer(g, tipo, *[pecas[q] for q in quem])
    for q in quem:
        _ida_e_volta(g, pecas[q])


@pytest.mark.parametrize("tipo, quem", [(lgm.JOELHO, ("V1", "C1")), (lgm.CUMEEIRA, ("V1", "V2"))])
def test_ida_e_volta_no_portico(tipo, quem):
    from test_joelho_e_cumeeira_as4h import portico
    g = portico()
    fazer(g, tipo, *[getattr(g, q) for q in quem])
    for q in quem:
        _ida_e_volta(g, getattr(g, q))


def test_ida_e_volta_do_reforco_da_alma():
    from test_macro_reforco_da_alma_met25j import _no
    g, viga, pilar = _no()
    fazer(g, lgm.REFORCO, pilar)
    _ida_e_volta(g, viga)


def test_ida_e_volta_da_terca_e_da_viga_com_os_suportes():
    from types import SimpleNamespace

    from test_suporte_da_terca_met9m import _nas_vigas, _por, _tercas, _viga
    p, e = _nas_vigas()
    h, _macros = _por(p, e)
    for o in (_tercas(e)[0], _viga(e, 2)):
        _ida_e_volta(SimpleNamespace(e=e, h=h), o)


def test_o_pedaco_novo_leva_o_prefixo_da_peca_e_unir_devolve_o_nome(g, viga):
    v = viga[0]
    v.nome = "V10"
    _executar(g, ee.dividir(g.e, [v.id], partes=3))
    assert {"V10", "V11", "V12"} <= {b.nome for b in g.e.barras_metalicas}
    _executar(g, ee.unir(g.e, [b.id for b in g.e.barras_metalicas if b.nome in ("V10", "V11", "V12")]))
    assert _b(g, "V10").comprimento == pytest.approx(6.0) and not {"V11", "V12"} & {b.nome for b in g.e.barras_metalicas}
