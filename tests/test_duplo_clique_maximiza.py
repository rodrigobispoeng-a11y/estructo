"""Pedido do Eng. Rodrigo (10/11/2026): dois cliques na vista 3D maximizam a vista; dois cliques num elemento da planta
abrem as propriedades. Pedido de 16/11/2026 (substitui o ciclo de 11/11/2026): dois cliques no vazio do modelador
alternam entre a planta com o 3D ao lado e só a planta; dois cliques no 3D maximizam o 3D e, de novo, voltam à vista
dividida."""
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
    from estructo.vistas import ARRANJO_PADRAO
    janela.definir_arranjo(ARRANJO_PADRAO)
    assert editor.nomes_das_janelas() == ("Planta", "3D")
    vistos = []
    for _ in range(2):
        planta = editor.plantas["Planta"]
        planta.enquadrar()
        _duplo(planta, 60.0, 60.0)                           # longe do edifício: vazio
        qtbot.waitUntil(lambda: editor.plantas.get("Planta") is not planta)
        vistos.append(editor.nomes_das_janelas())
        assert editor.maximizada() is None
    assert vistos == [("Planta",), ("Planta", "3D")]
    assert janela.arranjo_modelador() == ARRANJO_PADRAO
    vista3d = editor.vistas3d["3D"]
    vista3d.duploCliqueVazio.emit()                          # 3D maximizado
    assert editor.maximizada() == "3D" and editor.janelas["Planta"].isHidden()
    vista3d.duploCliqueVazio.emit()                          # de novo: planta e 3D divididos
    assert editor.maximizada() is None and not editor.janelas["Planta"].isHidden()
    planta = editor.plantas["Planta"]
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    assert planta.pavimento_ativo == tipo.id
    janela.painel_propriedades.hide()
    planta.enquadrar()
    assert planta.elemento_em(_pixel(planta, 2.25, 0.0))
    _duplo(planta, 2.25, 0.0)                                # no meio da V1
    assert editor.maximizada() is None and not janela.painel_propriedades.isHidden()
    assert janela.painel_propriedades.isFloating()           # J.16 (18h43): flutua no centro
    janela._devolver_propriedades()                          # o OK devolve à lateral (sem janela solta no fim)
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


def test_proximo_arranjo_alterna_so_planta_e_planta_com_3d():
    from estructo_ui.navegador import proximo_arranjo
    assert proximo_arranjo("Só planta") == "Planta e 3D"
    assert proximo_arranjo("Planta e 3D") == "Só planta"
    assert proximo_arranjo("Planta e elevação") == "Só planta"
    assert proximo_arranjo("Planta, 3D e elevação") == "Só planta"
