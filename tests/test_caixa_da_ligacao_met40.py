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
