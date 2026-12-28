"""MET.40: a caixa cinza da ligação no 3D, como no Advance Steel (pedido do Eng. Rodrigo de 27/12/2026)."""
import math
from dataclasses import replace

import numpy as np
import pytest
from test_ligar_por_cliques_met36 import vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import fazer, g, tela  # noqa: F401 — fixtures

from estructo.aplicacoes import caixa_da_ligacao as cx
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps


def _eixos(caixa):
    """(canto, 3 lados) da caixa, pelas arestas que saem do primeiro canto."""
    o = np.array(caixa.arestas[0][0])
    return o, [np.array(b) - o for a, b in caixa.arestas if a == caixa.arestas[0][0]]


def _dentro(caixa, pontos) -> bool:
    o, lados = _eixos(caixa)
    return all(-1e-9 <= t.min() and t.max() <= 1 + 1e-9 for d in lados for t in [(np.array(pontos) - o) @ d / (d @ d)])


def _solidos(e, x):
    ids = set(x.criadas.values())
    for c in e.chapas_metalicas:
        if c.id in ids:
            yield from (s.vertices for s in pa.solidos_da_chapa(e, c))
    for q in e.parafusos_metalicos:
        if q.id in ids:
            yield from (s.vertices for s in pa.solidos_dos_parafusos(e, q))


@pytest.mark.parametrize("tipo, pecas, valores", [
    (lgm.TOPO, "v1 p1", {}), (lgm.SIMPLES, "v3 v1", {}), (lgm.CANTONEIRAS, "v3 v1", {}), (lgm.NO, "d1 p1", {}),
    *((lgm.BASE, "p1", {"chumbador": t}) for t in ps.CHUMBADORES)])
def test_a_caixa_envolve_as_pecas_de_perto(g, tipo, pecas, valores):  # noqa: F811
    """Os sólidos que o 3D desenha cabem na caixa, e ela tem 12 arestas em 3 direções perpendiculares."""
    x = fazer(g, tipo, *(getattr(g, i) for i in pecas.split()), **valores)[0]
    [caixa] = cx.das_pecas(g.e, [next(iter(x.criadas.values()))])
    assert (caixa.ligacao, caixa.nome, len(caixa.arestas)) == (x.id, x.nome, 12)
    _o, (a, b, c) = _eixos(caixa)
    assert max(abs(a @ b), abs(b @ c), abs(a @ c)) < 1e-9
    solidos = list(_solidos(g.e, x))
    assert solidos and all(_dentro(caixa, v) for v in solidos)
    v = np.vstack([np.array(s) for s in solidos])
    for d in (a, b, c):                                      # sem sobrar mais do que a folga e a ponta do parafuso
        u = d / np.linalg.norm(d)
        assert np.linalg.norm(d) - np.ptp(v @ u) < 0.20


def test_so_a_ligacao_da_peca(g):  # noqa: F811
    a, b = fazer(g, lgm.TOPO, g.v1, g.p1)[0], fazer(g, lgm.BASE, g.p1)[0]
    assert not cx.das_pecas(g.e, []) and not cx.das_pecas(g.e, [g.p1.id, g.v1.id])          # o perfil sozinho não mostra
    assert [c.ligacao for c in cx.das_pecas(g.e, [a.criadas["CH"]])] == [a.id]
    assert {c.ligacao for c in cx.das_pecas(g.e, [a.criadas["PF"], b.id])} == {a.id, b.id}


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("em_3d", [True, False])
def test_aparece_com_a_ligacao_e_escolhe_ela_inteira(vista, em_3d):  # noqa: F811
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    e, v = vista
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    v.usar(lgm.TOPO)
    v._peca_clicada(p1.id, False)
    v._peca_clicada(v1.id, False)
    assert v.aplicar_ligacao()
    x = e.ligacoes_metalicas[0]
    if not em_3d:
        v._trocar_quadro(False)
        v._mostrar(enquadrar=True)
    q = v.quadro
    q.resize(900, 600)
    v._peca_clicada("", False)
    assert not q.editor.caixas                                                         # sem nada escolhido, não aparece
    v._peca_clicada(x.criadas["CH"], False)
    [caixa] = q.editor.caixas
    assert caixa.nome == x.nome
    q.grab()

    def livre():
        """O meio de uma aresta que não está sob uma alça, uma cota ou uma solda."""
        for a, b in caixa.arestas:
            m = (q.editor.na_tela(a) + q.editor.na_tela(b)) / 2
            achado = q.editor._debaixo(m)
            if q.rect().contains(m.toPoint()) and achado is not None and achado[0] == "caixa":
                return m.toPoint()
        return None
    if not em_3d:
        assert livre() is None                                                         # na vista inteira ela é pequena, e o clique é do perfil
        q._ajustar, q._centro, q._escala = False, q.no_plano(q.editor.na_tela(np.mean(caixa.arestas, axis=(0, 1)))), 6 * q._escala
        q.grab()
    ponto = livre()
    assert isinstance(ponto, QPoint)
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=ponto)
    assert v.selecao == {x.criadas["CH"], x.criadas["PF"]} and v.ligacao.id == x.id and q.editor.caixas == [caixa]
    assert v.apagar_escolhidos() and not e.ligacoes_metalicas                          # e Delete a apaga
    v.recarregar()
    assert not q.editor.caixas


def test_no_3d_principal(g, qtbot):  # noqa: F811
    from estructo_ui.vista3d.widget import Vista3D
    x = fazer(g, lgm.TOPO, g.v1, g.p1)[0]
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.selecionar([g.v1.id])
    assert not v.caixas and v.renderer._caixas is None
    v.selecionar([x.criadas["PF"]])
    [caixa] = v.caixas
    assert v.renderer._caixas.GetMapper().GetInput().GetNumberOfLines() == 12
    (a, b), escolhidas = caixa.arestas[0], []
    v.enquadrar(v.cena.selecao)
    v.areaEscolhida.connect(lambda ids, soma: escolhidas.append((ids, soma)))
    meio = v.renderer.ponto_na_tela([(p + q) / 2 for p, q in zip(a, b)])
    assert v.clicar(*map(round, meio)) == x.id
    assert escolhidas == [(frozenset(caixa.pecas), False)] and math.dist(a, b) > 0.05
    v.ocultar_selecao()
    assert not v.caixas and v.renderer._caixas is None                                 # oculta a peça, a caixa some
    v.mostrar_tudo()
    assert v.caixas == [caixa]
    v.cena.ocultar(caixa.pecas)                                                        # pelo painel de camadas ou pelas categorias
    v.desenhar()
    assert not v.caixas and v.renderer._caixas is None
    v.mostrar_tudo()
    camera = v.renderer.camera()
    longe = replace(camera, posicao=tuple(a + 60 * (p - a) for a, p in zip(camera.alvo, camera.posicao)), escala_ortogonal=60 * camera.escala_ortogonal)
    v.renderer.definir_camera(longe)
    meio = v.renderer.ponto_na_tela([(p + q) / 2 for p, q in zip(a, b)])
    assert v.caixa_no_pixel(*meio) is None                                             # de longe, o clique é do perfil
    costas = tuple(3 * p - 2 * o for p, o in zip(a, camera.posicao))
    v.renderer.definir_camera(replace(camera, ortogonal=False, posicao=costas, alvo=tuple(2 * c - p for c, p in zip(costas, a))))
    largura, altura = v.renderer.ren.GetSize()
    assert all(v.caixa_no_pixel(x, y) is None for x in range(0, largura, 8) for y in range(0, altura, 8))
    v.selecionar([])
    assert not v.caixas


def test_o_clique_que_nao_e_da_caixa(vista):  # noqa: F811
    e, v = vista
    v.usar(lgm.TOPO)
    v._peca_clicada(e.pilares[0].id, False)
    v._peca_clicada(e.pavimentos[1].vigas[0].id, False)
    assert v.aplicar_ligacao()
    x = e.ligacoes_metalicas[0]
    v._peca_clicada(x.criadas["CH"], False)
    editor = v.quadro.editor
    assert editor.caixas and editor._cabe_caixa()
    v.quadro.alca = 0
    assert not editor._cabe_caixa()                                                    # a ponta na mão espera o destino
    v.quadro.alca = None
    v.mudar_layers("ocultar_pecas", list(x.criadas.values()))
    assert not editor.caixas
    v.mudar_layers("reexibir_pecas")
    assert editor.caixas
    c = editor.caixas[0]
    assert cx.no_ponto([replace(c, pecas=())], lambda p: (1000 * p[0], 1000 * p[2]), (1000 * c.arestas[0][0][0], 1000 * c.arestas[0][0][2]), 4) is None


@pytest.mark.parametrize("em_3d", [True, False])
def test_o_mouse_sobre_a_ligacao_mostra_a_caixa(vista, em_3d):  # noqa: F811
    from PySide6.QtCore import QEvent
    from PySide6.QtTest import QTest
    e, v = vista
    v.usar(lgm.TOPO)
    v._peca_clicada(e.pilares[0].id, False)
    v._peca_clicada(e.pavimentos[1].vigas[0].id, False)
    assert v.aplicar_ligacao()
    x = e.ligacoes_metalicas[0]
    if not em_3d:
        v._trocar_quadro(False)
        v._mostrar(enquadrar=True)
    v._peca_clicada("", False)
    q, editor = v.quadro, v.quadro.editor
    QTest.qWait(50)                                                                    # o arranjo da janela acerta o tamanho do quadro
    q.grab()
    centro = np.mean(cx.das_pecas(e, [x.id])[0].arestas, axis=(0, 1))
    pontos = np.random.default_rng(0).uniform(-5, 5, (6, 3))
    assert np.allclose(editor._projetar(pontos), [editor.na_tela(p).toTuple() for p in pontos])
    assert not editor.caixas and editor.apontada is None
    onde = editor.na_tela(centro).toPoint()
    QTest.mouseMove(q, onde)
    assert editor.apontada.ligacao == x.id and not v.selecao                           # só aponta: nada foi escolhido
    QTest.mouseMove(q, onde + type(onde)(200, 120))
    assert editor.apontada is None
    QTest.mouseMove(q, onde)
    v.mudar_layers("ocultar_pecas", list(x.criadas.values()))
    QTest.mouseMove(q, onde + type(onde)(1, 0))
    assert editor.apontada is None                                                     # as peças estão ocultas
    v.mudar_layers("reexibir_pecas")
    q.grab()                                                                           # a vista plana se ajusta de novo ao desenho
    QTest.mouseMove(q, editor.na_tela(centro).toPoint())
    assert editor.apontada is not None
    q.leaveEvent(QEvent(QEvent.Type.Leave))
    assert editor.apontada is None


def test_o_mouse_no_3d_principal(g, qtbot):  # noqa: F811
    from estructo_ui.vista3d.widget import Vista3D
    x = fazer(g, lgm.TOPO, g.v1, g.p1)[0]
    outra = fazer(g, lgm.BASE, g.p1)[0]
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.enquadrar([x.criadas["CH"]])
    caixa = cx.das_pecas(g.e, [x.id])[0]
    centro = np.mean(caixa.arestas, axis=(0, 1))
    r = v.renderer
    pontos = centro + np.random.default_rng(0).uniform(-0.3, 0.3, (6, 3))
    assert np.allclose(r.pontos_na_tela(pontos), [r.ponto_na_tela(p) for p in pontos], atol=1.0)
    assert caixa.perto(centro, 0.0) and not caixa.perto(centro + (2.0, 0, 0), 0.3)
    v._pedir_caixa(*map(round, r.ponto_na_tela(centro)))
    qtbot.waitUntil(lambda: v.apontada is not None, timeout=2000)
    assert v.apontada.ligacao == x.id and not v.cena.selecao and r._caixas is not None
    escolhidas = []
    v.areaEscolhida.connect(lambda ids, soma: escolhidas.append(ids))
    a, b = v.apontada.arestas[0]
    assert v.clicar(*map(round, r.ponto_na_tela((np.array(a) + b) / 2))) == x.id and escolhidas == [frozenset(caixa.pecas)]
    grande = replace(caixa, ligacao="outra", arestas=tuple((tuple(centro + 3 * (np.array(p) - centro)), tuple(centro + 3 * (np.array(q) - centro))) for p, q in caixa.arestas))
    sob = v._todas_as_caixas
    sob._caixas, sob._pontos = [grande, caixa], np.array([grande.arestas, caixa.arestas]).reshape(-1, 3)
    v.apontada = grande
    v.apontar_caixa(*map(round, r.ponto_na_tela(centro)))
    assert v.apontada == caixa                                                         # a menor toma o lugar da grande que a cobre
    v._largar_caixa()
    assert v.apontada is None and r._caixas is None
    v.apontar_caixa(2, 2)
    assert v.apontada is None or v.apontada.ligacao != outra.id
    v.cena.ocultar(caixa.pecas)
    v.desenhar()
    v.apontar_caixa(*map(round, r.ponto_na_tela(centro)))
    assert v.apontada is None                                                          # oculta a ligação, a caixa não aparece


def test_a_ligacao_apagada_nao_deixa_caixa(vista):  # noqa: F811
    e, v = vista
    v.usar(lgm.TOPO)
    v._peca_clicada(e.pilares[0].id, False)
    v._peca_clicada(e.pavimentos[1].vigas[0].id, False)
    assert v.aplicar_ligacao()
    v._peca_clicada("", False)
    sob, editor = v._todas_as_caixas, v.quadro.editor
    centro = np.mean(cx.das_pecas(e, [e.ligacoes_metalicas[0].id])[0].arestas, axis=(0, 1))
    v.quadro.grab()
    editor.apontar_caixa(editor.na_tela(centro))
    v._escolher_pela_caixa(editor.apontada, False)
    assert v.apagar_escolhidos()
    v.recarregar()
    assert editor.apontada is None and not sob.achar(e, editor._projetar, editor.na_tela(centro).toTuple(), 4)


def test_a_caixa_guardada_acompanha_a_mudanca(g):  # noqa: F811
    x = fazer(g, lgm.TOPO, g.v1, g.p1)[0]
    antes = cx.das_pecas(g.e, [x.id])
    assert cx.das_pecas(g.e, [x.id])[0] is antes[0]
    chapa = next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"])
    chapa.espessura += 200.0                                                           # no próprio objeto, como num comando
    depois = cx.das_pecas(g.e, [x.id])
    cx._FEITAS.limpar()
    assert depois != antes and depois == cx.das_pecas(g.e, [x.id])


def test_a_face_debaixo_do_pixel_pelo_indice(g, qtbot):  # noqa: F811
    """Oráculo: o raio do pixel contra todos os triângulos à vista (Möller e Trumbore, Journal of Graphics Tools 2(1), 1997)."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkCommonDataModel import vtkPlane

    from estructo_ui.vista3d.widget import Vista3D
    x = fazer(g, lgm.TOPO, g.v1, g.p1)[0]
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.enquadrar([x.criadas["CH"]])
    r = v.renderer
    corte = None

    def confere() -> int:
        r.atualizar()
        faces = []
        for lote in (*r.lotes.values(), r.lote_transparente, r.lote_contexto, r.lote_selecao, *r.lotes_corte):
            if lote.solido is not None and lote.solido.GetVisibility():
                poly = lote.solido.GetMapper().GetInput()
                assert poly.GetPolys().GetMaxCellSize() == 3
                faces.append(vtk_to_numpy(poly.GetPoints().GetData()).astype(float)[vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)])
        a, b, c = np.concatenate(faces).transpose(1, 0, 2)
        largura, altura = r.ren.GetSize()
        acertos = 0
        for px in range(7, largura, largura // 14):
            for py in range(5, altura, altura // 14):
                o, d = (np.array(q) for q in r.raio_no_pixel(px, py))
                e1, e2 = b - a, c - a
                h = np.cross(d, e2)
                det = (e1 * h).sum(1)
                com = np.abs(det) > 1e-12
                f = np.divide(1.0, det, out=np.zeros_like(det), where=com)
                s = o - a
                u, q = f * (s * h).sum(1), np.cross(s, e1)
                w, t = f * (q @ d), f * (e2 * q).sum(1)
                borda = np.minimum.reduce([u, w, 1 - u - w])
                p = o + t[:, None] * d
                a_vista = com & (t > 0) & (t < 1) & ((p @ corte.GetNormal() >= np.dot(corte.GetOrigin(), corte.GetNormal())) if corte else True)
                if (a_vista & (np.abs(borda) < 1e-4)).any():
                    continue                                                           # em cima de uma aresta tanto faz
                dentro, achado = a_vista & (borda > 0), r.ponto_na_superficie(px, py, com_folga=False)
                assert (achado is not None) == dentro.any()
                if achado:
                    acertos += 1
                    assert np.allclose(achado[0], o + t[dentro].min() * d, atol=1e-3)
        return acertos
    assert confere() > 20
    v.cena.ocultar(x.criadas.values())
    v.desenhar()
    assert confere() > 5                                                               # as faces mudaram: o índice se refaz
    v.mostrar_tudo()
    corte = vtkPlane()
    corte.SetOrigin(*(np.mean(cx.das_pecas(g.e, [x.id])[0].arestas, axis=(0, 1)) + 0.003))
    corte.SetNormal(1.0, 0.0, 0.0)
    for lote in r._todos_os_lotes():
        if lote.solido is not None:
            lote.solido.GetMapper().AddClippingPlane(corte)
    assert confere() > 5
