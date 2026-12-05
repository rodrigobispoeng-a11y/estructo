"""Pedido de 10/11/2026: o título e a dimensão (seção) são duas partes que se movem separadas. O grip do título leva os
dois; o grip da dimensão (losango) leva só ela. A seleção realça o título e a dimensão; o clique e os dois cliques no
título escolhem o elemento. Oráculos: deslocamentos impostos à mão (m)."""
import pytest
from PySide6.QtCore import QPointF

from estructo import planta as pl
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Laje, Pilar, Viga, problemas_do_titulo, validar_geometria_viga
from estructo_ui.tema import CORES
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _v1(tipo):
    return next(v for v in tipo.vigas if v.nome == "V1")


def _pixel(planta, ponto: QPointF) -> QPointF:
    return QPointF(planta.canvas.mapFromScene(ponto))


def _centro_cena(item) -> QPointF:
    return item.mapToScene(item.boundingRect().center())


def _ampliar(planta, item) -> None:
    """Zoom no título (a planta inteira cabe em 900 px: o título teria menos de 1 px)."""
    planta.canvas.centerOn(_centro_cena(item))
    planta.zoom_em(_pixel(planta, _centro_cena(item)), 150.0)


def test_deslocamento_da_dimensao_validado_e_fora_da_copia():
    assert problemas_do_titulo(Pilar(deslocamento_dimensao=(0.3, -0.2)), "p", "P1") == []
    assert problemas_do_titulo(Pilar(deslocamento_dimensao=(float("inf"), 0.0)), "p", "P1")
    assert problemas_do_titulo(Laje(deslocamento_dimensao=(1.0,)), "l", "L1")
    assert validar_geometria_viga(Viga(pontos=[(0, 0), (5, 0)], deslocamento_dimensao=("a", 0)), "v")
    assert "deslocamento_dimensao" in cm.FORA_DA_COPIA["*"]


def test_espelhar_reflete_o_deslocamento_da_dimensao(janela_planta):  # noqa: F811
    """Espelho no eixo x = 0 (reta vertical): o vetor (0,3; 0,2) vira (−0,3; 0,2), como o do título."""
    _janela, _planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    v1.deslocamento_dimensao = (0.3, 0.2)
    dif = cm.espelhar(ed, [v1.id], (0.0, 0.0), (0.0, 1.0), apagar_originais=True)
    assert dif.alterados[0].depois.deslocamento_dimensao == pytest.approx((-0.3, 0.2))


def test_grip_da_dimensao_move_so_ela_e_o_titulo_leva_os_dois(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert planta.grip.isVisible() and planta.grip_dim.isVisible()
    titulo = planta.rotulos[v1.id]
    dim = planta.rotulos_dim[v1.id][0]
    _ampliar(planta, titulo)
    t0, d0 = titulo.pos(), _centro_cena(dim)
    # arrasta o losango da dimensão 0,4 m para a direita e 0,6 m para cima
    a = _pixel(planta, planta.grip_dim.pos())
    b = _pixel(planta, planta.grip_dim.pos() + QPointF(0.4, 0.6))
    planta.clique(a)
    planta.arrastar_rotulo(b)
    planta.soltar_rotulo(b)
    tol = 2 / planta.escala()
    assert v1.deslocamento_dimensao == pytest.approx((0.4, 0.6), abs=tol)
    assert v1.deslocamento_titulo is None
    titulo, dim = planta.rotulos[v1.id], planta.rotulos_dim[v1.id][0]
    d1 = _centro_cena(dim)
    assert (titulo.pos().x(), titulo.pos().y()) == pytest.approx((t0.x(), t0.y()))         # o título ficou
    assert (d1.x() - d0.x(), d1.y() - d0.y()) == pytest.approx((0.4, 0.6), abs=tol)       # só a dimensão andou
    # o título movido 1 m em x leva a dimensão junto
    planta.rotuloMovido.emit(v1.id, (1.0, 0.0))
    titulo, dim = planta.rotulos[v1.id], planta.rotulos_dim[v1.id][0]
    d2 = _centro_cena(dim)
    assert (titulo.pos().x() - t0.x(), d2.x() - d1.x()) == pytest.approx((1.0, 1.0), abs=tol)
    assert d2.y() == pytest.approx(d1.y(), abs=tol)
    # desfaz o título e depois a dimensão: volta tudo ao automático
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert v1.deslocamento_dimensao is None and v1.deslocamento_titulo is None
    d3 = _centro_cena(planta.rotulos_dim[v1.id][0])
    assert (d3.x(), d3.y()) == pytest.approx((d0.x(), d0.y()), abs=1e-9)
    # Ctrl + clique no losango com a dimensão movida: volta ao automático
    planta.rotuloMovido.emit(v1.id + pl.SUFIXO_DIMENSAO, (0.2, 0.2))
    planta.clique(_pixel(planta, planta.grip_dim.pos()), aditivo=True)
    assert v1.deslocamento_dimensao is None


def test_selecao_realca_titulo_e_dimensao_e_clique_no_titulo_escolhe(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    titulo = planta.rotulos[v1.id]
    dim = planta.rotulos_dim[v1.id][0]
    _ampliar(planta, titulo)
    normal = titulo.brush().color().name()
    assert normal != CORES.selecao_vista
    # o clique no título (e os dois cliques, pelo mesmo elemento_em) escolhe a viga
    assert planta.elemento_em(_pixel(planta, _centro_cena(titulo))) == v1.id
    assert planta.elemento_em(_pixel(planta, _centro_cena(dim))) == v1.id
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert titulo.brush().color() == dim.brush().color() == pl_cor(CORES.selecao_vista)
    janela._selecionar_do_3d(frozenset())
    assert planta.rotulos[v1.id].brush().color().name() == normal


def pl_cor(nome):
    from PySide6.QtGui import QColor
    return QColor(nome)


def test_dois_cliques_no_titulo_pedem_as_propriedades_do_elemento(janela_planta, qtbot):  # noqa: F811
    from PySide6.QtCore import Qt
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    titulo = planta.rotulos[v1.id]
    _ampliar(planta, titulo)
    with qtbot.waitSignal(planta.duploClique) as sinal:
        qtbot.mouseDClick(planta.canvas.viewport(), Qt.MouseButton.LeftButton,
                          pos=_pixel(planta, _centro_cena(titulo)).toPoint())
    assert sinal.args == [v1.id]
    assert not janela.painel_propriedades.isHidden()        # o fim do caminho: o painel de Propriedades aberto


def test_dois_cliques_abrem_o_painel_de_propriedades_escondido(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    janela.painel_propriedades.hide()
    planta.duploClique.emit(v1.id)
    assert not janela.painel_propriedades.isHidden()


def test_circulo_do_desnivel_acompanha_a_dimensao(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    janela._executar_dominio(cm.alterar(ed, v1.id, dfs=0.10))       # desnível −10 cm: círculo depois da seção
    circulo = next(c for c in planta.rotulos[v1.id].childItems() if c.data(1) == "circulo_desnivel")
    c0, d0 = _centro_cena(circulo), _centro_cena(planta.rotulos_dim[v1.id][0])
    planta.rotuloMovido.emit(v1.id + pl.SUFIXO_DIMENSAO, (0.5, 0.3))
    circulo = next(c for c in planta.rotulos[v1.id].childItems() if c.data(1) == "circulo_desnivel")
    c1, d1 = _centro_cena(circulo), _centro_cena(planta.rotulos_dim[v1.id][0])
    assert (c1.x() - c0.x(), c1.y() - c0.y()) == pytest.approx((0.5, 0.3), abs=1e-6)
    assert (d1.x() - d0.x(), d1.y() - d0.y()) == pytest.approx((0.5, 0.3), abs=1e-6)


def test_dimensao_movida_acompanha_a_escala(janela_planta):  # noqa: F811
    """Pedido de 04/12/2026 20h10 («ao aumentar a escala para 1:25, os textos ficam separados»): o deslocamento da
    dimensão fica gravado em 1:50 e vale N/50 na vista 1:N. Gravado (0,4; 0,6) m: em 1:50 a dimensão anda (0,4; 0,6) m
    do lugar automático; em 1:25, (0,2; 0,3) m, metade, como o texto."""
    janela, planta, ed, tipo = janela_planta
    v1 = _v1(tipo)
    assert pl.deslocamento_na_escala((0.4, 0.6), 25) == pytest.approx((0.2, 0.3))
    assert pl.deslocamento_gravado((0.2, 0.3), 25) == pytest.approx((0.4, 0.6))
    deslocamentos = {}
    for n in (50, 25):
        planta.definir_escala(n)
        planta.rotuloMovido.emit(v1.id + pl.SUFIXO_DIMENSAO, None)
        d0 = _centro_cena(planta.rotulos_dim[v1.id][0])
        planta.rotuloMovido.emit(v1.id + pl.SUFIXO_DIMENSAO, (0.4, 0.6))
        d1 = _centro_cena(planta.rotulos_dim[v1.id][0])
        deslocamentos[n] = (d1.x() - d0.x(), d1.y() - d0.y())
    assert deslocamentos[50] == pytest.approx((0.4, 0.6), abs=1e-6)
    assert deslocamentos[25] == pytest.approx((0.2, 0.3), abs=1e-6)
