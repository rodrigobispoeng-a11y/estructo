"""FA.4 (Eng. Rodrigo, 17/12/2026 8h41 Cuiabá): «navegar com a seta entre os desenhos na árvore deve também alternar a
prévia na tela principal». Oráculo: lista com V1, V2, V3; clique em V1 e duas setas para baixo mostram V1 e depois só
V3 (a seta presa mostra o último item em que parou); a lista carregada pelo programa não mostra nada."""
from PySide6.QtCore import Qt


def test_seta_na_lista_troca_a_previa(qtbot):
    from estructo_ui.navegador import ATRASO_PREVIA_SETA, Alvo, PainelItens, Produto, Secao
    painel = PainelItens()
    qtbot.addWidget(painel)
    vistos = []
    painel.itemEscolhido.connect(lambda alvo: vistos.append(alvo.titulo))
    produtos = [Produto(n, "", Alvo(n, "", "Editor de armaduras", 6, "documento", n)) for n in ("V1", "V2", "V3")]
    painel.mostrar([], [Secao("Armação de vigas", produtos)])
    painel.show()
    qtbot.waitExposed(painel)
    qtbot.wait(2 * ATRASO_PREVIA_SETA)
    assert vistos == []                                     # carregar a lista não troca a prévia
    cab = painel.lista.topLevelItem(0)
    rect = painel.lista.visualItemRect(cab.child(0))
    qtbot.mouseClick(painel.lista.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    assert vistos == ["V1"]
    qtbot.keyClick(painel.lista, Qt.Key.Key_Down)
    qtbot.keyClick(painel.lista, Qt.Key.Key_Down)
    qtbot.waitUntil(lambda: vistos[-1] == "V3", timeout=2000)
    assert vistos == ["V1", "V3"]
    qtbot.keyClick(painel.lista, Qt.Key.Key_Up)
    qtbot.waitUntil(lambda: vistos[-1] == "V2", timeout=2000)
