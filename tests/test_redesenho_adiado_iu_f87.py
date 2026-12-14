"""IU.F87 (14/12/2026, pedido do Eng. Rodrigo, como o TQS): com a tela parada, o Mover só mexe no elemento movido.

- durante o Mover, uma cópia idêntica dos itens do elemento acompanha o cursor (na camada transitória);
- no clique final, os itens do elemento andam o deslocamento do comando e a origem fica em linha pontilhada; os demais
  itens da planta são os mesmos objetos de antes (nada foi refeito);
- no zoom (ou arrasto, Enquadrar, troca de pavimento) a planta inteira é refeita: os pontilhados somem e as figuras
  são as do modelo (oráculo: `figuras_da_planta` calculada do zero);
- desfazer antes do zoom refaz pelo caminho de sempre e devolve o elemento ao lugar.
"""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture()
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _esperar(qtbot, ms: int = 30) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _ponto(vista, x: float, y: float):
    from PySide6.QtCore import QPoint, QPointF
    p = vista.canvas.mapFromScene(QPointF(x, y))
    return QPoint(round(p.x()), round(p.y()))


def _montar(qtbot, obra):
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    _esperar(qtbot)
    h = cm.Historico(obra)
    pedidos = []

    def mover(a, b):
        ids = sorted(vista.elementos_escolhidos())
        pedidos.append((a, b))
        vista.aplicar(h.executar(cm.mover(ed, ids, b[0] - a[0], b[1] - a[1])))

    vista.moverPedido.connect(mover)
    return ed, pav, vista, h, pedidos


def _caixa(itens):
    from PySide6.QtCore import QRectF
    r = QRectF()
    for i in itens:
        r = r.united(i.sceneBoundingRect())
    return r


def _mover_pilar(qtbot, ed, vista, pedidos):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    vp = vista.canvas.viewport()
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    vista.selecionar(frozenset({pilar.id}))
    QTest.mouseMove(vp, _ponto(vista, pilar.x, pilar.y))
    assert vista.iniciar_mover()
    copia = vista._copia_mover
    assert copia is not None and len(copia) > 0, "a cópia idêntica do pilar acompanha o cursor"
    destino = (pilar.x + 0.73, pilar.y + 0.41)
    for i in range(1, 6):
        QTest.mouseMove(vp, _ponto(vista, pilar.x + 0.73 * i / 5, pilar.y + 0.41 * i / 5))
    _esperar(qtbot)
    assert copia.isVisible() and copia.scene() is vista.canvas.camada
    assert vista.previa.path().isEmpty(), "no Mover, a cópia substitui os contornos tracejados"
    assert not vista.elastico.isVisible(), "IU.F88: no Mover, sem a linha elástica presa à origem (TQS)"
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, *destino))
    _esperar(qtbot)
    assert pedidos, "o clique final pede o Mover"
    assert vista._copia_mover is None and copia.scene() is None
    a, b = pedidos[-1]
    return pilar, (b[0] - a[0], b[1] - a[1])


def test_mover_so_desloca_o_elemento_e_deixa_a_origem_pontilhada(qtbot, obra):
    from estructo import planta as pl
    ed, pav, vista, _h, pedidos = _montar(qtbot, obra)
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    proprios = vista._itens_dos_ids({pilar.id})
    caixa_antes = _caixa(proprios)
    outros = [i for i in vista.cena.items() if i.parentItem() is None and i not in proprios]
    _pilar, (dx, dy) = _mover_pilar(qtbot, ed, vista, pedidos)
    assert abs(dx) > 0.1 and abs(dy) > 0.1
    assert vista._planta_desatualizada
    caixa_depois = _caixa(proprios)
    assert caixa_depois.center().x() - caixa_antes.center().x() == pytest.approx(dx, abs=1e-6)
    assert caixa_depois.center().y() - caixa_antes.center().y() == pytest.approx(dy, abs=1e-6)
    fantasmas = [i for i in vista.cena.items() if i.data(1) == "fantasma_mover"]
    assert fantasmas, "a origem fica em linha pontilhada"
    assert all(f.pen().style().name == "DotLine" for f in fantasmas)
    assert _caixa(fantasmas).intersects(caixa_antes)
    # o resto da planta não foi refeito: os mesmos itens, no mesmo lugar
    vivos = [i for i in outros if i.scene() is vista.cena]
    assert len(vivos) == len(outros)
    # snaps e caixas pelas figuras deslocadas até o redesenho
    f = next(f for f in vista.figuras if f.elemento_id == pilar.id and f.camada == "ativo")
    assert f.eixo[0][0] == pytest.approx(ed.pilares[[p.id for p in ed.pilares].index(pilar.id)].x, abs=1e-6)

    # o zoom refaz a planta inteira: sem pontilhados, figuras iguais às do modelo
    from PySide6.QtCore import QPointF
    vista.zoom_em(QPointF(vista.canvas.viewport().rect().center()), 1.2)
    _esperar(qtbot)
    assert not vista._planta_desatualizada
    assert not [i for i in vista.cena.items() if i.data(1) == "fantasma_mover"]
    zero = [pl.figura_na_escala(g, vista.escala_vista) for g in pl.figuras_da_planta(ed, pav.id, vista.vizinhos)]
    zero += pl.figuras_das_cubetas(ed, pav.id)
    assert vista.figuras == zero


def test_desfazer_antes_do_zoom_devolve_o_elemento(qtbot, obra):
    from estructo import planta as pl
    ed, pav, vista, h, pedidos = _montar(qtbot, obra)
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    caixa_antes = _caixa(vista._itens_dos_ids({pilar.id}))
    figuras_antes = list(vista.figuras)
    _mover_pilar(qtbot, ed, vista, pedidos)
    vista.aplicar(h.desfazer())
    _esperar(qtbot)
    assert not [i for i in vista.cena.items() if i.data(1) == "fantasma_mover"]
    assert not vista._planta_desatualizada
    caixa = _caixa(vista._itens_dos_ids({pilar.id}))
    assert caixa.center().x() == pytest.approx(caixa_antes.center().x(), abs=1e-6)
    assert caixa.center().y() == pytest.approx(caixa_antes.center().y(), abs=1e-6)
    assert vista.figuras == figuras_antes
    del pl


def test_troca_de_pavimento_leva_a_planta_atualizada(qtbot, obra):
    ed, pav, vista, _h, pedidos = _montar(qtbot, obra)
    outro = next(p for p in ed.pavimentos if p.id != pav.id and p.vigas)
    _mover_pilar(qtbot, ed, vista, pedidos)
    vista.definir_pavimento(outro.id)
    vista.definir_pavimento(pav.id)
    _esperar(qtbot)
    assert not [i for i in vista.cena.items() if i.data(1) == "fantasma_mover"]
    assert not vista._planta_desatualizada


def test_esc_no_mover_larga_a_copia(qtbot, obra):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    ed, _pav, vista, _h, _pedidos = _montar(qtbot, obra)
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    vista.selecionar(frozenset({pilar.id}))
    QTest.mouseMove(vista.canvas.viewport(), _ponto(vista, pilar.x, pilar.y))
    assert vista.iniciar_mover()
    copia = vista._copia_mover
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    assert vista._copia_mover is None and copia.scene() is None
