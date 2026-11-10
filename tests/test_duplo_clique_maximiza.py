"""Pedido do Eng. Rodrigo (10/11/2026): dois cliques no modelador ou na vista 3D maximizam a vista; dois cliques num
elemento da planta abrem as propriedades."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent

from tests.test_vista_planta import _pav, _pixel


def _duplo(planta, x, y):
    pos = _pixel(planta, x, y)
    ev = QMouseEvent(QMouseEvent.Type.MouseButtonDblClick, pos, pos, Qt.MouseButton.LeftButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    planta.canvas.mouseDoubleClickEvent(ev)


def test_dois_cliques_no_vazio_maximizam_e_no_elemento_abrem_propriedades(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import edificio_exemplo
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    assert len(editor.janelas) >= 2 and editor.maximizada() is None
    planta = editor.plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    janela.resize(1600, 1000)
    janela.show()
    qtbot.waitExposed(janela)
    planta.enquadrar()
    _duplo(planta, 60.0, 60.0)                               # longe do edifício: vazio
    assert editor.maximizada() == "Planta"
    _duplo(planta, 60.0, 60.0)
    assert editor.maximizada() is None
    janela.painel_propriedades.hide()
    planta.enquadrar()
    assert planta.elemento_em(_pixel(planta, 2.25, 0.0))
    _duplo(planta, 2.25, 0.0)                                # no meio da V1
    assert editor.maximizada() is None and not janela.painel_propriedades.isHidden()
    for vista in editor.vistas3d.values():
        vista.fechar()


def test_dois_cliques_no_vazio_do_3d(qtbot):
    from estructo_ui.navegador import EditorEmConstrucao
    from estructo_ui.vista3d.widget import Vista3D
    vista = Vista3D()
    qtbot.addWidget(vista)
    vezes = []
    vista.duploCliqueVazio.connect(lambda: vezes.append(1))
    vista.clicar(5, 5)
    vista.clicar(6, 5)
    assert vezes == [1]
    vista.clicar(5, 5)                                       # terceiro clique começa outro par
    assert vezes == [1]
    vista.fechar()
    assert EditorEmConstrucao.alternar_maximizada
