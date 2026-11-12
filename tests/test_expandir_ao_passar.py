"""J.25 (pedido do Eng. Rodrigo, 11/11/2026 22h37): botões com opções extras (a seta, como Cota linear no ribbon) abrem
a lista ao passar o mouse e a fecham sozinhos quando o mouse se afasta do botão e da lista. Item só de tela
(CLAUDE.md): sem oráculo de cálculo; os testes conferem abrir após a pausa, não abrir de passagem, fechar ao afastar e
continuar aberta com o mouse em cima da lista."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint
from PySide6.QtWidgets import QApplication, QMenu, QToolButton, QWidget

from estructo_ui import expandir_ao_passar as exp


@pytest.fixture
def botao(qtbot):
    janela = QWidget()
    janela.resize(400, 300)
    b = QToolButton(janela)
    b.setText("Cota linear")
    b.move(20, 20)
    menu = QMenu(b)
    menu.addAction("Cota linear")
    menu.addAction("Cota alinhada")
    b.setMenu(menu)
    b.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    qtbot.addWidget(janela)
    janela.show()
    qtbot.waitExposed(janela)
    exp.ligar(b)
    cursor = {"pos": QPoint(-1000, -1000)}
    exp.posicao_do_cursor = lambda: cursor["pos"]
    yield b, cursor
    menu.close()
    exp.posicao_do_cursor = exp._cursor_real


def _entrar(b):
    QApplication.sendEvent(b, QEvent(QEvent.Type.Enter))


def _sair(b):
    QApplication.sendEvent(b, QEvent(QEvent.Type.Leave))


def test_pausa_sobre_o_botao_abre_a_lista_embaixo_dele(botao, qtbot):
    b, cursor = botao
    cursor["pos"] = b.mapToGlobal(b.rect().center())
    _entrar(b)
    qtbot.waitUntil(lambda: b.menu().isVisible(), timeout=exp.ATRASO_ABRIR_MS + 1000)
    canto = b.mapToGlobal(b.rect().bottomLeft())
    assert abs(b.menu().geometry().top() - canto.y()) <= 2 and abs(b.menu().geometry().left() - canto.x()) <= 2


def test_so_passar_por_cima_nao_abre(botao, qtbot):
    b, cursor = botao
    _entrar(b)
    qtbot.wait(exp.ATRASO_ABRIR_MS // 3)
    _sair(b)
    qtbot.wait(exp.ATRASO_ABRIR_MS + 100)
    assert not b.menu().isVisible()


def test_afastar_o_mouse_fecha_e_em_cima_da_lista_fica(botao, qtbot):
    b, cursor = botao
    cursor["pos"] = b.mapToGlobal(b.rect().center())
    _entrar(b)
    qtbot.waitUntil(lambda: b.menu().isVisible(), timeout=exp.ATRASO_ABRIR_MS + 1000)
    cursor["pos"] = b.menu().geometry().center()                     # desceu para a lista
    qtbot.wait(exp.ATRASO_FECHAR_MS + 300)
    assert b.menu().isVisible()
    cursor["pos"] = QPoint(b.menu().geometry().right() + 200, b.menu().geometry().bottom() + 200)
    qtbot.waitUntil(lambda: not b.menu().isVisible(), timeout=exp.ATRASO_FECHAR_MS + 1000)


def test_desligado_nao_abre(botao, qtbot):
    b, cursor = botao
    exp.ATIVO = False
    try:
        cursor["pos"] = b.mapToGlobal(b.rect().center())
        _entrar(b)
        qtbot.wait(exp.ATRASO_ABRIR_MS + 200)
        assert not b.menu().isVisible()
    finally:
        exp.ATIVO = True


def test_botoes_com_opcoes_do_programa_estao_ligados(qtbot):
    """Os botões com seta do ribbon (Cota linear…), os grupos da barra flutuante do 3D e Corte/Exibir da planta."""
    from estructo_ui.ribbon import Ribbon
    r = Ribbon()
    qtbot.addWidget(r)
    r.mostrar_etapa(2)                                    # modelagem: a aba Desenho tem as cotas
    donos = [b for b in r.findChildren(QToolButton)
             if b.menu() is not None and b.popupMode() == QToolButton.ToolButtonPopupMode.MenuButtonPopup]
    assert donos and all(exp.ligado(b) for b in donos)
    assert any("cota" in b.objectName().lower() for b in donos)
    assert all(exp.ligado(b) for b in r.findChildren(QToolButton) if b.objectName().startswith("grupoRecolhido_"))
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    for chave in ("vista", "visibilidade", "corte", "medir"):
        assert exp.ligado(v.botoes_flutuantes[chave]), chave
    v.fechar()
    from estructo_ui.planta.vista import VistaPlanta
    p = VistaPlanta()
    qtbot.addWidget(p)
    assert exp.ligado(p.botao_corte) and exp.ligado(p.botao_exibir)
