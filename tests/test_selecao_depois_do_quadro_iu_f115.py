"""IU.F115 (15/12/2026, selecionar com um clique ≤ 50 ms): o clique na planta mostra a seleção (realce e grips) no quadro
do clique, e a árvore, a aba do ribbon e o painel de propriedades vêm logo depois do quadro. Oráculo: o caminho de
sempre (ESTRUCTO_SELECAO_DEPOIS_DO_QUADRO=0, tudo na hora): depois do quadro, a mesma seleção na janela, na planta e
na árvore, e o mesmo título no painel. Também: os itens do pixel consultados uma vez por clique, os vãos guardados no
polígono do trecho (o mesmo resultado da conta inteira) e o quadro pedido no pixel do mouse."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRect

from tests.test_cortes_edicao import _janela
from tests.test_laje_sem_contorno import _viga


def _estado(janela, planta):
    sel = [i.data() for i in (janela.modelo_arvore.itemFromIndex(x)
                              for x in janela.arvore.selectionModel().selectedIndexes())]
    return janela._selecao_3d, planta.selecao, sel, janela.inspector.titulo.text()


def _clicar(planta, x, y):
    p = planta.canvas.mapFromScene(QPointF(x, y))
    pos = QPointF(p.x(), p.y())
    planta.clique(pos)
    planta.soltar_caixa(pos)


def _meio(v):
    (ax, ay), (bx, by) = v.pontos[0], v.pontos[1]
    return (ax + bx) / 2, (ay + by) / 2


def _preparar(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    planta.enquadrar()
    qtbot.wait(50)
    return janela, planta, ed, tipo


def test_clique_igual_ao_de_sempre_depois_do_quadro(qtbot, monkeypatch):
    janela, planta, ed, tipo = _preparar(qtbot)
    v1 = _viga(tipo, "V1")
    x, y = _meio(v1)
    assert not type(janela).SELECAO_DEPOIS_DO_QUADRO       # os testes: na hora (conftest)
    _clicar(planta, x, y)
    sempre = _estado(janela, planta)
    assert v1.id in sempre[0] and sempre[2] and sempre[3]
    janela._selecionar_do_3d(frozenset())
    qtbot.wait(20)
    vazio = _estado(janela, planta)
    assert not vazio[0]

    monkeypatch.setattr(type(janela), "SELECAO_DEPOIS_DO_QUADRO", True)
    _clicar(planta, x, y)
    agora = _estado(janela, planta)
    assert agora[0] == sempre[0] and agora[1] == sempre[1]   # o realce e os comandos: já a nova seleção
    assert agora[2] == vazio[2] and agora[3] == vazio[3]     # árvore e painel: ainda os de antes do clique
    assert janela._selecao_pendente is not None
    qtbot.waitUntil(lambda: janela._selecao_pendente is None, timeout=2000)
    assert _estado(janela, planta) == sempre


def test_outra_selecao_antes_do_quadro_fica(qtbot, monkeypatch):
    janela, planta, ed, tipo = _preparar(qtbot)
    monkeypatch.setattr(type(janela), "SELECAO_DEPOIS_DO_QUADRO", True)
    v1, v3 = _viga(tipo, "V1"), _viga(tipo, "V3")
    _clicar(planta, *_meio(v1))
    assert janela._selecao_pendente is not None
    janela._selecionar_do_3d(frozenset({v3.id}))           # outra seleção (árvore, 3D) antes do quadro
    assert janela._selecao_pendente is None
    qtbot.wait(300)
    assert janela._selecao_3d == frozenset({v3.id})
    assert planta.selecao == frozenset({v3.id})
    assert janela.inspector.titulo.text() == "V3"


def test_selecao_do_3d_continua_na_hora(qtbot, monkeypatch):
    janela, planta, ed, tipo = _preparar(qtbot)
    monkeypatch.setattr(type(janela), "SELECAO_DEPOIS_DO_QUADRO", True)
    v1 = _viga(tipo, "V1")
    janela._ao_clicar_no_3d(v1.id, False)                  # sem o clique da planta: o painel na hora
    assert janela._selecao_pendente is None
    assert janela.inspector.titulo.text() == "V1"


def test_itens_do_pixel_uma_consulta_por_clique(qtbot, monkeypatch):
    janela, planta, ed, tipo = _preparar(qtbot)
    v1 = _viga(tipo, "V1")
    p = planta.canvas.mapFromScene(QPointF(*_meio(v1)))
    pedidos = []
    from PySide6.QtWidgets import QGraphicsView
    original = QGraphicsView.items

    def contar(self, *a):
        pedidos.append(a)
        return original(self, *a)

    monkeypatch.setattr(QGraphicsView, "items", contar)
    fora = planta.canvas.items(p.x(), p.y())
    assert len(pedidos) == 1
    pedidos.clear()
    with planta.canvas.uma_consulta_por_pixel():
        a = planta.canvas.items(p.x(), p.y())
        b = planta.canvas.items(p.x(), p.y())
        planta.canvas.items(QRect(p.x() - 2, p.y() - 2, 5, 5))     # outra consulta: sempre na cena
    assert a == b == fora
    assert len(pedidos) == 2
    assert planta.canvas._itens_do_pixel is None
    pedidos.clear()
    _clicar(planta, *_meio(v1))
    pixel = [x for x in pedidos if len(x) == 2 and all(isinstance(k, int) for k in x)]
    assert len(pixel) == len(set(pixel))                   # cada pixel uma vez no clique


def test_vaos_dados_dao_o_mesmo_poligono(qtbot):
    from estructo.modelo import trechos_viga as tv
    janela, planta, ed, tipo = _preparar(qtbot)
    for v in tipo.vigas:
        vaos = tv.vaos_da_viga(ed, v)
        for k in range(len(vaos)):
            assert tv.extremos_do_vao(ed, v, k, vaos) == tv.extremos_do_vao(ed, v, k)
            assert tv.secao_do_vao(ed, v, k, vaos) == tv.secao_do_vao(ed, v, k)


def test_quadro_pedido_no_pixel_do_mouse(qtbot, monkeypatch):
    janela, planta, ed, tipo = _preparar(qtbot)
    cv = planta.canvas
    pedidos = []
    vp = cv.viewport()
    monkeypatch.setattr(vp, "update", lambda *a: pedidos.append(a))
    cv.pixel_do_mouse = (40, 30)
    cv.depois_de_pintar(lambda: None)
    assert pedidos[-1] == (QRect(40, 30, 1, 1),)
    cv.pixel_do_mouse = (10 ** 6, 5)                       # fora da vista: o canto, como antes
    cv.depois_de_pintar(lambda: None)
    assert pedidos[-1] == (QRect(0, 0, 1, 1),)
