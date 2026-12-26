"""J.24 (pedido do Eng. Rodrigo, 11/11/2026 22h35/22h36): mais funções de acesso rápido na barra flutuante do 3D; a barra
se expande ao passar o mouse e recolhe sozinha ao afastá-lo. Item só de tela (CLAUDE.md): sem oráculo de cálculo; os
testes conferem os botões, o que cada um faz, a expansão sem mover os botões fixos e o recolhimento."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent

from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo

RAPIDOS = ("topo", "frente", "iso", "ortogonal", "ocultar", "isolar", "mostrar_tudo", "transparencia", "estilos",
           "distancia", "limpar_medicoes")


@pytest.fixture
def vista(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    v.resize(1000, 600)
    v.show()
    qtbot.waitExposed(v)
    v.carregar(edificio_exemplo())
    yield v
    v.fechar()


def _entrar(vista, qtbot):
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(vista.barra_flutuante, QEvent(QEvent.Type.Enter))
    qtbot.wait(Vista3D.ATRASO_EXPANDIR_MS + 50)


def _sair(vista, qtbot, esperar=True):
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(vista.barra_flutuante, QEvent(QEvent.Type.Leave))
    if esperar:
        qtbot.wait(Vista3D.ATRASO_RECOLHER_MS + 100)


def test_recolhida_mostra_so_os_grupos(vista):
    assert tuple(vista.botoes_rapidos) == RAPIDOS
    assert not vista.barra_expandida()
    assert all(not b.isVisible() for b in vista.botoes_rapidos.values())
    assert all(b.isVisible() for b in vista.botoes_flutuantes.values())
    for chave, b in vista.botoes_rapidos.items():
        assert not b.icon().isNull() and b.toolTip(), chave


def test_passar_o_mouse_expande_sem_mover_os_botoes_fixos(vista, qtbot):
    antes = {k: b.mapTo(vista, b.rect().topLeft()) for k, b in vista.botoes_flutuantes.items()}
    largura = vista.barra_flutuante.width()
    _entrar(vista, qtbot)
    assert vista.barra_expandida()
    assert all(b.isVisible() for b in vista.botoes_rapidos.values())
    assert vista.barra_flutuante.width() > largura
    depois = {k: b.mapTo(vista, b.rect().topLeft()) for k, b in vista.botoes_flutuantes.items()}
    assert depois == antes                                  # o botão sob o mouse não foge
    g = vista.barra_flutuante.geometry()
    assert g.right() < vista.width() and g.left() >= 0      # cabe na vista
    assert vista.height() - g.bottom() - 1 == Vista3D.MARGEM_BARRA_FLUTUANTE


def test_afastar_o_mouse_recolhe_e_voltar_cancela(vista, qtbot):
    _entrar(vista, qtbot)
    _sair(vista, qtbot, esperar=False)
    qtbot.wait(Vista3D.ATRASO_RECOLHER_MS // 3)
    _entrar(vista, qtbot)                                    # voltou antes do prazo: continua aberta
    qtbot.wait(Vista3D.ATRASO_RECOLHER_MS + 100)
    assert vista.barra_expandida()
    _sair(vista, qtbot)
    assert not vista.barra_expandida()
    assert all(not b.isVisible() for b in vista.botoes_rapidos.values())
    g = vista.barra_flutuante.geometry()
    assert abs(g.center().x() - vista.width() / 2) <= 1     # recolhida, volta ao meio


def test_botoes_rapidos_agem(vista, qtbot):
    _entrar(vista, qtbot)
    r = vista.botoes_rapidos
    r["topo"].click()
    assert vista.renderer.camera().ortogonal and r["ortogonal"].isChecked()
    r["iso"].click()
    assert not vista.renderer.camera().ortogonal and not r["ortogonal"].isChecked()
    r["ortogonal"].click()
    assert vista.ortogonal.isChecked() and vista.renderer.camera().ortogonal
    pilar = vista.cena.edificio.pilares[0].id
    vista.selecionar([pilar])
    r["ocultar"].click()
    assert pilar in vista.cena.escondidos()
    r["mostrar_tudo"].click()
    assert pilar not in vista.cena.escondidos()
    r["isolar"].click()
    outro = vista.cena.edificio.pilares[1].id
    assert outro in vista.cena.escondidos() and pilar not in vista.cena.escondidos()
    r["mostrar_tudo"].click()
    pedidos = []
    vista.pedirEstilos.connect(pedidos.append)
    r["estilos"].click()
    assert pedidos == [vista]
    r["distancia"].click()
    assert vista.modo_medicao == "Distância" and r["distancia"].isChecked()
    r["distancia"].click()
    assert vista.modo_medicao is None and not r["distancia"].isChecked()
    vista.medicoes.append(object())
    r["limpar_medicoes"].click()
    assert vista.medicoes == []


def test_menu_de_medir_e_botao_rapido_concordam(vista, qtbot):
    vista.modos_medicao["Distância"].setChecked(True)
    assert vista.botoes_rapidos["distancia"].isChecked()
    vista.definir_modo_medicao(None)
    assert not vista.botoes_rapidos["distancia"].isChecked()


def test_redimensionar_expandida_nao_move_os_grupos_do_meio(vista, qtbot):
    _entrar(vista, qtbot)
    vista.resize(1100, 600)
    qtbot.wait(20)
    b = vista.botoes_flutuantes
    esquerda = b["vista"].mapTo(vista, b["vista"].rect().topLeft()).x()
    direita = b["enquadrar"].mapTo(vista, b["enquadrar"].rect().topRight()).x()
    assert abs((esquerda + direita) / 2 - 550) <= 12            # os grupos continuam no meio da vista
