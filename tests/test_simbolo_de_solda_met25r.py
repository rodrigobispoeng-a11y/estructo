"""MET.25r: o + da solda, um por conjunto, no ponto clicado; apagar o símbolo separa as peças.

O galpão é o da MET.20c: P1 em (0, 0), HP 250 × 62,0 (h = 246 mm), de 0 a 5 m; quem olha a vista do alinhamento está em y < 0.
"""
from __future__ import annotations

import json
import math

import pytest
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401 (fixture)

from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import simbolos_de_solda as ss
from estructo.geometria import simbolo_de_solda as sb
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps

NA_BORDA = (0.1, -0.123, 1.2)                         # a borda direita da chapa, na face da mesa


def _tres_soltas(obra):  # noqa: F811
    """P1 e duas chapas na face dele, sem solda."""
    a = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    b = _chapa(obra, (-0.1, 2.0), (0.1, 2.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    return obra[1].pilares[0].id, a.id, b.id


def test_o_simbolo_fica_no_ponto_clicado_e_e_um_so_por_conjunto(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    assert ss.marcas(e) == []
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx(NA_BORDA) and set(m.pecas) == {pilar, a} and not m.obra
    h.executar(ps.soldar(e, pilar, [b], ponto=(0.0, -0.123, 2.0)))           # a segunda solda entra no mesmo conjunto
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx((0.0, -0.123, 2.0))                      # vale o último clique
    assert m.soldas == {s.id for s in e.soldas_metalicas} and len(m.soldas) == 2 and set(m.pecas) == {pilar, a, b}
    assert sum(s.simbolo is not None for s in e.soldas_metalicas) == 1
    h.desfazer()
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx(NA_BORDA)                                # desfazer devolve o primeiro


def test_soldar_dois_conjuntos_junta_os_simbolos(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    c = _chapa(obra, (0.1, 2.0), (0.3, 2.3), onde=lp.FACE_DA_FRENTE, soldar=False).id
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    h.executar(ps.soldar(e, b, [c], ponto=(0.1, -0.123, 2.1)))
    assert len(ss.marcas(e)) == 2
    h.executar(ps.soldar(e, pilar, [b], ponto=(-0.1, -0.123, 2.2)))
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx((-0.1, -0.123, 2.2)) and set(m.pecas) == {pilar, a, b, c}


def test_apagar_o_simbolo_separa_todas_as_pecas_e_elas_ficam(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    h.executar(ps.soldar(e, pilar, [b], ponto=NA_BORDA))
    assert ss.separar(e, [pilar]) is None                                    # sem símbolo na escolha
    h.executar(ss.separar(e, [ss.marcas(e)[0].id]))
    assert e.soldas_metalicas == [] and ps.conjuntos(e) == [] and ss.marcas(e) == []
    assert {c.id for c in e.chapas_metalicas} == {a, b} and any(p.id == pilar for p in e.pilares)
    h.desfazer()
    assert len(e.soldas_metalicas) == 2 and len(ss.marcas(e)) == 1


def test_a_solda_de_obra_tem_o_simbolo_dela(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    h.executar(ps.soldar(e, pilar, [b], ps.OBRA, ponto=(0.0, -0.123, 2.0)))
    fabrica, obra_ = sorted(ss.marcas(e), key=lambda m: m.obra)
    assert set(fabrica.pecas) == {pilar, a} and set(obra_.pecas) == {pilar, b}
    h.executar(ss.separar(e, [obra_.id]))
    assert [set(m.pecas) for m in ss.marcas(e)] == [{pilar, a}]              # a solda de fábrica continua


def test_sem_clique_o_simbolo_vai_para_a_borda_junto_da_outra_peca(obra):  # noqa: F811
    """A chapa que nasce soldada, a macro e o arquivo antigo. A chapa de 0,1 a 0,4 m sai da mesa, que vai até 0,128: a borda de dentro é a soldada."""
    _p, e, _h, _v = obra
    _chapa(obra, (0.12, 1.0), (0.4, 1.3), onde=lp.FACE_DA_FRENTE)
    [m] = ss.marcas(e)
    assert e.soldas_metalicas[0].simbolo is None and m.ponto == pytest.approx((0.12, -0.123, 1.15))


def test_o_simbolo_anda_gira_e_copia_com_a_peca(obra):  # noqa: F811
    p, e, h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    h.executar(cm.mover(e, [pilar, a], 1.0, 2.0))
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx((1.1, 1.877, 1.2))
    h.desfazer()
    h.executar(cm.copiar(e, [pilar], 0.0, 9.0))                              # a chapa soldada vai junto
    copia = next(m for m in ss.marcas(e) if pilar not in m.pecas)
    assert len(ss.marcas(e)) == 2 and copia.ponto == pytest.approx((0.1, 8.877, 1.2))
    h.executar(ss.separar(e, [copia.id]))
    assert len(ss.marcas(e)) == 1                                            # a do original não muda


def test_perfil_com_perfil_guarda_da_ponta_mais_proxima(obra):  # noqa: F811
    from estructo.modelo import barras_metalicas as bm
    _p, e, h, _v = obra
    h.executar(cm.criar(e, bm.BarraMetalica("B1", inicio=(0, 2, 1), fim=(6, 2, 1), perfil="CS 150 × 25")))
    h.executar(cm.criar(e, bm.BarraMetalica("B2", inicio=(6, 2, 1), fim=(6, 2, 4), perfil="CS 150 × 25")))
    b1, b2 = (b.id for b in e.barras_metalicas)
    h.executar(ps.soldar(e, b2, [b1]))
    assert ss.marcas(e)[0].ponto == pytest.approx((6.0, 2.0, 1.0))           # onde os eixos se encontram
    h.executar(ss.separar(e, [e.soldas_metalicas[0].id]))
    h.executar(ps.soldar(e, b1, [b2], ponto=(5.9, 2.0, 1.075)))
    s = e.soldas_metalicas[0]
    assert ss.marcas(e)[0].ponto == pytest.approx((5.9, 2.0, 1.075))
    if s.simbolo_em == b1:
        assert s.simbolo_do_fim and s.simbolo[0] == pytest.approx(-0.1)


def test_o_ponto_vai_no_arquivo_e_o_invalido_nao_passa(obra):  # noqa: F811
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_texto
    p, e, h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    lido = de_dicionario(json.loads(para_texto(p))).edificios[0]
    assert lido.soldas_metalicas == e.soldas_metalicas and ss.marcas(lido)[0].ponto == pytest.approx(NA_BORDA)
    lido.soldas_metalicas[0].simbolo = (0.0, math.nan, 0.0)
    assert any("símbolo" in x.mensagem for x in ps.validar_todos(lido, "e"))


def test_a_peca_que_levava_o_simbolo_sai_e_ele_fica_com_as_outras(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a, b], ponto=NA_BORDA))
    assert e.soldas_metalicas[0].simbolo_em == a
    h.executar(ps.separar(e, [a]))
    [m] = ss.marcas(e)
    assert set(m.pecas) == {pilar, b} and 2.0 <= m.ponto[2] <= 2.3


# --- o clique -----------------------------------------------------------------------------------------------------------
def _frente(p):
    """A vista do alinhamento, 100 px por metro."""
    return 100 * p[0], -100 * p[2]


def test_o_clique_prende_no_cordao_e_fora_dele_vale_o_ponto_clicado(obra):  # noqa: F811
    _p, e, _h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    linhas = ss.linhas_de_contato(e, [a, pilar])
    assert linhas and all(q[1] == pytest.approx(-0.123, abs=1e-6) for r in linhas for q in r)

    def no_espaco(q, ref):
        return q[0] / 100, ref[1], -q[1] / 100
    x, y, z = ss.ponto_clicado(linhas, _frente, (14.0, -120.0), no_espaco)   # 4 px à direita da borda, em x = 0,1
    assert (x, z) == pytest.approx((0.1, 1.2), abs=2e-3) and y == pytest.approx(-0.123, abs=1e-6)
    assert ss.ponto_clicado(linhas, _frente, (60.0, -120.0), no_espaco) == pytest.approx((0.6, -0.123, 1.2), abs=1e-6)
    assert ss.ponto_clicado([], _frente, (0, 0), no_espaco) is None


def test_o_simbolo_sob_o_cursor():
    ms = [ss.MarcaDeSolda("a", (0, 0, 0), frozenset("a"), ("x", "y")), ss.MarcaDeSolda("b", (0.1, 0, 0), frozenset("b"), ("x", "z"))]
    assert ss.na_tela(ms, _frente, (8, 0)).id == "b" and ss.na_tela(ms, _frente, (30, 0)) is None


# --- a tela -------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(obra, qtbot):  # noqa: F811
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    p, e, h, v = obra
    j = JanelaVistaTrabalho(p, e, lambda d: (h.executar(d), True)[1])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    j.abrir_vista(v)
    j.usar(qd.SELECIONAR)
    return j


def _perto(j, x: float, y: float, escala: float = 600.0) -> None:
    """O quadro com (x, y) da vista no meio."""
    q = j.quadro
    q._ajuste()
    q._centro, q._escala = (x, y), escala


def _clicar(j, qtbot, ponto, **resto) -> None:
    from PySide6.QtCore import QPoint, Qt
    qtbot.wait(60)                                                           # a instrução e o painel mudam o tamanho do quadro
    x, y = j.quadro.simbolos.projetar(ponto)
    qtbot.mouseMove(j.quadro, QPoint(round(x), round(y)))
    qtbot.mouseClick(j.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)), **resto)


def test_soldar_clicando_nas_pecas_e_no_ponto(obra, janela, qtbot):  # noqa: F811
    from PySide6.QtCore import Qt
    from estructo_ui.vista_trabalho import quadro as qd
    _p, e, _h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    janela.recarregar()
    _perto(janela, 0.0, 1.2)
    janela.definir_selecao(())
    assert not janela.soldar_escolhidas() and janela.soldando
    _clicar(janela, qtbot, (0.05, -0.123, 1.15))                             # a chapa
    assert janela.selecao == {a}
    qtbot.keyClick(janela, Qt.Key.Key_Return)
    assert janela.soldando                                                   # uma só não solda
    _clicar(janela, qtbot, (0.0, 0.0, 0.9))                                  # o pilar
    assert janela.selecao == {a, pilar}
    qtbot.keyClick(janela, Qt.Key.Key_Return)
    assert janela.quadro.ferramenta == qd.SOLDAR and janela.quadro.simbolos.linhas
    _clicar(janela, qtbot, NA_BORDA)
    dialogo = janela.janela_soldar
    assert dialogo.ponto == pytest.approx(NA_BORDA, abs=3e-3) and dialogo.principal == pilar
    assert dialogo.soldar()
    janela.recarregar()
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx(NA_BORDA, abs=3e-3)
    assert janela.quadro.simbolos.visiveis() == [m] and janela.quadro.ferramenta == qd.SELECIONAR and janela.quadro.simbolos.previa is None


def test_esc_desiste_e_a_coordenada_digitada_tambem_marca(obra, janela, qtbot):  # noqa: F811
    from estructo_ui.vista_trabalho import quadro as qd
    _p, e, _h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    janela.recarregar()
    _perto(janela, 0.0, 1.2)
    janela.definir_selecao({a, pilar})
    assert janela.soldar_escolhidas()
    janela._esc()
    assert janela.quadro.ferramenta == qd.SELECIONAR and janela.quadro.simbolos.linhas is None and janela.selecao == {a, pilar}
    janela.soldar_escolhidas()
    janela.coordenada.setText("0,1;1,2")
    janela._ponto_digitado()
    assert janela.janela_soldar.ponto == pytest.approx(NA_BORDA, abs=1e-6)   # a profundidade vem do cordão
    janela.janela_soldar.reject()
    assert not e.soldas_metalicas and janela.quadro.simbolos.previa is None


@pytest.mark.parametrize("em_3d", [False, True])
def test_clicar_no_simbolo_e_apagar_separa(obra, janela, qtbot, em_3d):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    h.executar(ps.soldar(e, pilar, [b], ponto=NA_BORDA))
    if em_3d:
        janela.abrir_3d()
        janela.quadro._camera()
        janela.quadro.ir_ate(NA_BORDA, 0.6)
    else:
        janela.recarregar()
        _perto(janela, 0.0, 1.2)
    _clicar(janela, qtbot, NA_BORDA)
    [m] = ss.marcas(e)
    assert janela.selecao == {m.id} and "P1" in janela.statusBar().currentMessage()
    assert janela.apagar_escolhidos()
    janela.recarregar()
    assert not e.soldas_metalicas and len(e.chapas_metalicas) == 2 and not janela.selecao and janela.quadro.simbolos.visiveis() == []


def test_layer_desligado_esconde_os_simbolos(obra):  # noqa: F811
    from estructo.modelo import layers_modelo as lm
    _p, e, h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a], ponto=NA_BORDA))
    layers = lm.LayersDoEdificio(e)
    s = e.soldas_metalicas[0].id
    assert layers.layer(s) == "soldas" and s not in lm.do_aco(e)
    layers.estado.ocultar({"soldas"})
    assert not layers.ligado("soldas") and layers.visivel(a)


def test_no_3d_principal_o_clique_marca_seleciona_e_apaga(obra, qtbot):  # noqa: F811
    from estructo_ui.janela_principal import JanelaPrincipal
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(obra[0])
    e = j.projeto.edificios[0]
    h.executar(ps.soldar(e, pilar, [b], ponto=(0.0, -0.123, 2.0)))
    [m] = ss.marcas(e)
    j._selecionar_do_3d({m.id})
    assert j._selecao_3d == {m.id} and "Une " in j.inspector.dica.text()
    assert j.apagar_selecao() and not e.soldas_metalicas and len(e.chapas_metalicas) == 2
    assert "separadas" in j.statusBar().currentMessage()
    j.desfazer_modelo()
    assert len(ss.marcas(e)) == 1


def test_o_simbolo_da_macro_sobrevive_ao_refazer_e_apagado_nao_volta():
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import ligacoes_modelo as lgm
    g = galpao()
    fazer(g, lgm.TOPO, g.v1, g.p1)
    [antes] = ss.marcas(g.e)
    assert set(antes.pecas) == {g.v1.id, g.e.chapas_metalicas[0].id}
    # clicar em outro lugar: 0,05 m para o lado da marca automática, na mesma chapa
    ponto = (antes.ponto[0], antes.ponto[1] + 0.05, antes.ponto[2])
    s = g.e.soldas_metalicas[0]
    em, local, do_fim = sb.guardar(g.e, s, ponto)
    g.h.executar(cm.alterar(g.e, s.id, simbolo=local, simbolo_em=em, simbolo_do_fim=do_fim))
    [marca] = ss.marcas(g.e)
    assert marca.ponto == pytest.approx(ponto)
    [x] = g.e.ligacoes_metalicas
    g.h.executar(cm.alterar(g.e, x.id, parametros={**x.parametros, "espessura": 25.0}))
    if dif := lgm.refazer(g.e, [g.v1.id]):
        g.h.executar(dif)
    assert g.e.chapas_metalicas[0].espessura == 25.0
    [refeita] = ss.marcas(g.e)
    assert refeita.ponto[1:] == pytest.approx(ponto[1:])
    g.h.executar(ss.separar(g.e, refeita.soldas))
    assert not ss.marcas(g.e) and g.e.chapas_metalicas and g.e.ligacoes_metalicas
    g.h.desfazer()
    assert len(ss.marcas(g.e)) == 1
