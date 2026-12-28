"""MET.41: o + da solda, um por conjunto, no centro de gravidade; apagar o símbolo separa as peças.

O galpão é o da MET.20c: P1 em (0, 0), HP 250 × 62,0 (h = 246 mm), de 0 a 5 m; quem olha a vista do alinhamento está em y < 0.
"""
from __future__ import annotations

import pytest
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401 (fixture)

from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import simbolos_de_solda as ss
from estructo.geometria import simbolo_de_solda as sb
from estructo.geometria.solidos import solidos_do_pilar
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps


def _tres_soltas(obra):  # noqa: F811
    """P1 e duas chapas na face dele, sem solda."""
    a = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    b = _chapa(obra, (-0.1, 2.0), (0.1, 2.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    return obra[1].pilares[0].id, a.id, b.id


def _centro(*partes):
    """Σ m·x / Σ m, das partes (massa, (x, y, z))."""
    return tuple(sum(m * c[k] for m, c in partes) / sum(m for m, _c in partes) for k in range(3))


def _perfis(obra, *linhas):  # noqa: F811
    """Barras CS 150 × 25 pelas pontas, soltas."""
    from estructo.modelo import barras_metalicas as bm
    _p, e, h, _v = obra
    for n, (a, b) in enumerate(linhas):
        h.executar(cm.criar(e, bm.BarraMetalica(f"B{n + 1}", inicio=a, fim=b, perfil="CS 150 × 25")))
    return [b.id for b in e.barras_metalicas[-len(linhas):]]


def test_o_simbolo_fica_no_centro_de_gravidade_e_e_um_so_por_conjunto(obra):  # noqa: F811
    """Chapas de 0,2 × 0,3 m iguais: a meio caminho. O pilar entra com A = 2·256·10,7 + (246 − 2·10,7)·10,5 = 7.837 mm² (a dobra dos raios muda o
    centro em menos de 1 mm)."""
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    assert ss.marcas(e) == []
    alto = sum(s.z1 - s.z0 for s in solidos_do_pilar(e, e.pilares[0]))
    coluna = (7.837e-3 * alto, (0.0, 0.0, alto / 2))
    t = next(c.espessura for c in e.chapas_metalicas if c.id == a) / 1000
    ca, cb = ((0.06 * t, (0.0, -0.123 - t / 2, z)) for z in (1.15, 2.15))
    h.executar(ps.soldar(e, pilar, [a]))
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx(_centro(coluna, ca), abs=1e-3) and set(m.pecas) == {pilar, a} and not m.obra
    h.executar(ps.soldar(e, pilar, [b]))                                     # a segunda solda entra no mesmo conjunto
    [m] = ss.marcas(e)
    assert m.ponto == pytest.approx(_centro(coluna, ca, cb), abs=1e-3)
    assert m.soldas == {s.id for s in e.soldas_metalicas} and len(m.soldas) == 2 and set(m.pecas) == {pilar, a, b}


def test_dois_perfis_em_l(obra):  # noqa: F811
    """6 m deitados em z = 1 e 3 m em pé em x = 6: x = (2·3 + 1·6)/3 = 4, z = (2·1 + 1·2,5)/3 = 1,5."""
    _p, e, h, _v = obra
    b1, b2 = _perfis(obra, ((0, 2, 1), (6, 2, 1)), ((6, 2, 1), (6, 2, 4)))
    h.executar(ps.soldar(e, b1, [b2]))
    assert ss.marcas(e)[0].ponto == pytest.approx((4.0, 2.0, 1.5), abs=1e-6)


def test_secao_variavel_e_tubo():
    """Altura de 0,2 a 0,6 m em 3 m: L (h0 + 2 h1) / 3 (h0 + h1) = 1,75 m. O vazio fora do centro puxa o centro para o outro lado."""
    def ret(b, h, x=0.0):
        return ((x - b / 2, -h / 2), (x + b / 2, -h / 2), (x + b / 2, h / 2), (x - b / 2, h / 2))
    v, m = sb._momentos(ret(0.1, 0.2), ret(0.1, 0.6), (), 0.0, 3.0)
    assert v == pytest.approx(0.1 * 0.4 * 3) and m / v == pytest.approx((1.75, 0.0, 0.0))
    v, m = sb._momentos(ret(0.4, 0.2), (), ret(0.1, 0.1, 0.1)[::-1], 1.0, 2.0)     # 0,08 − 0,01 m²; −0,01·0,1/0,07
    assert v == pytest.approx(0.07) and m / v == pytest.approx((1.5, -0.001 / 0.07, 0.0))


def test_soldar_dois_conjuntos_junta_os_simbolos(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    c = _chapa(obra, (0.1, 2.0), (0.3, 2.3), onde=lp.FACE_DA_FRENTE, soldar=False).id
    h.executar(ps.soldar(e, pilar, [a]))
    h.executar(ps.soldar(e, b, [c]))
    assert len(ss.marcas(e)) == 2
    chapas = next(m for m in ss.marcas(e) if pilar not in m.pecas)
    assert (chapas.ponto[0], chapas.ponto[2]) == pytest.approx((0.1, 2.15))   # duas iguais: a meio caminho
    h.executar(ps.soldar(e, pilar, [b]))
    [m] = ss.marcas(e)
    assert set(m.pecas) == {pilar, a, b, c}


def test_apagar_o_simbolo_separa_todas_as_pecas_e_elas_ficam(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a]))
    h.executar(ps.soldar(e, pilar, [b]))
    assert ss.separar(e, [pilar]) is None                                    # sem símbolo na escolha
    h.executar(ss.separar(e, [ss.marcas(e)[0].id]))
    assert e.soldas_metalicas == [] and ps.conjuntos(e) == [] and ss.marcas(e) == []
    assert {c.id for c in e.chapas_metalicas} == {a, b} and any(p.id == pilar for p in e.pilares)
    h.desfazer()
    assert len(e.soldas_metalicas) == 2 and len(ss.marcas(e)) == 1


def test_a_solda_de_obra_tem_o_simbolo_dela(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a]))
    h.executar(ps.soldar(e, pilar, [b], ps.OBRA))
    fabrica, obra_ = sorted(ss.marcas(e), key=lambda m: m.obra)
    assert set(fabrica.pecas) == {pilar, a} and set(obra_.pecas) == {pilar, b}
    h.executar(ss.separar(e, [obra_.id]))
    assert [set(m.pecas) for m in ss.marcas(e)] == [{pilar, a}]              # a solda de fábrica continua


def test_o_simbolo_da_solda_de_obra_fica_na_emenda(obra):  # noqa: F811
    """A chapa de 0,12 a 0,4 m sai da mesa, que vai até 0,128: a borda de dentro é a soldada."""
    _p, e, h, _v = obra
    a = _chapa(obra, (0.12, 1.0), (0.4, 1.3), onde=lp.FACE_DA_FRENTE, soldar=False)
    h.executar(ps.soldar(e, e.pilares[0].id, [a.id], ps.OBRA))
    [m] = ss.marcas(e)
    assert m.obra and m.ponto == pytest.approx((0.12, -0.123, 1.15))
    b1, b2 = _perfis(obra, ((0, 2, 1), (6, 2, 1)), ((6, 2, 1), (6, 2, 4)))
    h.executar(ps.soldar(e, b2, [b1], ps.OBRA))
    assert next(m for m in ss.marcas(e) if b1 in m.pecas).ponto == pytest.approx((6.0, 2.0, 1.0))      # onde os eixos se encontram


def test_o_simbolo_anda_e_copia_com_o_conjunto(obra):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a]))
    x, y, z = ss.marcas(e)[0].ponto
    h.executar(cm.mover(e, [pilar, a], 1.0, 2.0))
    assert ss.marcas(e)[0].ponto == pytest.approx((x + 1.0, y + 2.0, z))
    h.desfazer()
    h.executar(cm.copiar(e, [pilar], 0.0, 9.0))                              # a chapa soldada vai junto
    copia = next(m for m in ss.marcas(e) if pilar not in m.pecas)
    assert len(ss.marcas(e)) == 2 and copia.ponto == pytest.approx((x, y + 9.0, z))
    h.executar(ss.separar(e, [copia.id]))
    assert len(ss.marcas(e)) == 1                                            # a do original não muda


# --- a tela, por baixo ---------------------------------------------------------------------------------------------------
def _frente(p):
    """A vista do alinhamento, 100 px por metro."""
    return 100 * p[0], -100 * p[2]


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


def _assentar(j, qtbot) -> None:
    """A instrução e o painel mudam o tamanho do quadro em mais de uma volta da fila de eventos, e com a máquina carregada um tempo fixo acaba antes delas: o clique caía fora do
    símbolo. Espera o tamanho ficar igual por cinco voltas."""
    from PySide6.QtWidgets import QApplication
    iguais, antes = 0, None

    def parado() -> bool:
        nonlocal iguais, antes
        QApplication.sendPostedEvents()
        agora = j.quadro.size()
        iguais, antes = iguais + 1 if agora == antes else 0, agora
        return iguais >= 5
    qtbot.waitUntil(parado, timeout=10000)


def _clicar(j, qtbot, ponto, **resto) -> None:
    from PySide6.QtCore import QPoint, Qt
    qtbot.wait(60)
    _assentar(j, qtbot)
    x, y = j.quadro.simbolos.projetar(ponto)
    qtbot.mouseMove(j.quadro, QPoint(round(x), round(y)))
    qtbot.mouseClick(j.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)), **resto)


def test_soldar_clicando_nas_pecas(obra, janela, qtbot):  # noqa: F811
    from PySide6.QtCore import Qt
    from estructo_ui.vista_trabalho import quadro as qd
    _p, e, _h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    janela.recarregar()
    _perto(janela, 0.0, 1.2)
    janela.definir_selecao(())
    assert janela.soldar_escolhidas() is None and janela.soldando
    _clicar(janela, qtbot, (0.05, -0.123, 1.15))                             # a chapa
    assert janela.selecao == {a}
    qtbot.keyClick(janela, Qt.Key.Key_Return)
    assert janela.soldando                                                   # uma só não solda
    _clicar(janela, qtbot, (0.0, 0.0, 0.9))                                  # o pilar
    assert janela.selecao == {a, pilar}
    janela._esc()
    assert not janela.soldando and not e.soldas_metalicas
    janela.definir_selecao({a, pilar})
    dialogo = janela.soldar_escolhidas()                                     # com as peças já escolhidas, abre na hora
    assert dialogo.principal == pilar and dialogo.soldar()
    janela.recarregar()
    assert janela.quadro.simbolos.visiveis() == ss.marcas(e) and janela.quadro.ferramenta == qd.SELECIONAR


@pytest.mark.parametrize("em_3d", [False, True])
def test_clicar_no_simbolo_e_apagar_separa(obra, janela, qtbot, em_3d):  # noqa: F811
    _p, e, h, _v = obra
    pilar, a, b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a]))
    h.executar(ps.soldar(e, pilar, [b]))
    [m] = ss.marcas(e)
    if em_3d:
        janela.abrir_3d()
        janela.quadro._camera()
        janela.quadro.ir_ate(m.ponto, 0.6)
    else:
        janela.recarregar()
        _perto(janela, m.ponto[0], m.ponto[2])
    _clicar(janela, qtbot, m.ponto)
    assert janela.selecao == {m.id} and "P1" in janela.statusBar().currentMessage()
    assert janela.apagar_escolhidos()
    janela.recarregar()
    assert not e.soldas_metalicas and len(e.chapas_metalicas) == 2 and not janela.selecao and janela.quadro.simbolos.visiveis() == []


def test_layer_desligado_esconde_os_simbolos(obra):  # noqa: F811
    from estructo.modelo import layers_modelo as lm
    _p, e, h, _v = obra
    pilar, a, _b = _tres_soltas(obra)
    h.executar(ps.soldar(e, pilar, [a]))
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
    h.executar(ps.soldar(e, pilar, [b]))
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
    [marca] = ss.marcas(g.e)
    assert set(marca.pecas) == {g.v1.id, g.e.chapas_metalicas[0].id}
    [x] = g.e.ligacoes_metalicas
    g.h.executar(cm.alterar(g.e, x.id, parametros={**x.parametros, "espessura": 25.0}))
    if dif := lgm.refazer(g.e, [g.v1.id]):
        g.h.executar(dif)
    [refeita] = ss.marcas(g.e)
    assert g.e.chapas_metalicas[0].espessura == 25.0 and refeita.ponto[0] < marca.ponto[0]      # a chapa, na ponta de cá, ficou mais pesada
    g.h.executar(ss.separar(g.e, refeita.soldas))
    assert not ss.marcas(g.e) and g.e.chapas_metalicas and g.e.ligacoes_metalicas
    g.h.desfazer()
    assert len(ss.marcas(g.e)) == 1
