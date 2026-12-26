"""Pedido do Eng. Rodrigo (29/11/2026): a prévia da planta do pavimento na janela principal aparece como a planta do
modelador (zoom e arrasto), não como imagem estática. Só olha: nada no modelo muda pelo mouse; dois cliques abrem o
modelador em Verificação."""
import copy

from PySide6.QtCore import QPoint, Qt

from estructo.modelo import Obra, Projeto
from tools.exemplo_3d import edificio_exemplo


def _janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.setGeometry(0, 0, 1600, 900)
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    j.show()
    qtbot.wait(100)
    return j


def _tipo(j):
    e = j.projeto.edificios[0]
    return e, next(p for p in e.pavimentos if p.nome == "Tipo")


def test_pavimento_escolhido_aparece_na_planta_do_modelador(qtbot):
    j = _janela(qtbot)
    e, tipo = _tipo(j)
    assert j.selecionar_na_arvore(("pavimento", e.id, tipo.id))
    qtbot.wait(50)
    vp = j.vista_principal
    assert vp.planta is not None and vp.planta.isVisible() and not vp.corpo.isVisible()
    assert vp.planta.pavimento_ativo == tipo.id and vp.planta.edificio is e
    assert vp.planta.itens                                    # pilares, vigas e lajes desenhados
    assert all(vp.acoes[n].isEnabled() for n in ("zoom_mais", "zoom_menos", "enquadrar"))
    # o edifício volta ao 3D e a planta some
    assert j.selecionar_na_arvore(("edificio", e.id))
    qtbot.wait(50)
    assert not vp.planta.isVisible() and not vp.acoes["zoom_mais"].isEnabled()


def test_previa_so_olha_zoom_arrasto_e_dois_cliques_abrem(qtbot):
    j = _janela(qtbot)
    e, tipo = _tipo(j)
    j.selecionar_na_arvore(("pavimento", e.id, tipo.id))
    qtbot.wait(50)
    vp = j.vista_principal
    antes = copy.deepcopy(e)
    escala = vp.planta._escala
    vp.acoes["zoom_mais"].trigger()
    assert vp.planta._escala > escala
    centro = vp.planta._centro()
    alvo = vp.planta.canvas.viewport()
    meio = alvo.rect().center()
    qtbot.mousePress(alvo, Qt.MouseButton.LeftButton, pos=meio)
    qtbot.mouseMove(alvo, meio + QPoint(80, 40))
    qtbot.mouseRelease(alvo, Qt.MouseButton.LeftButton, pos=meio + QPoint(80, 40))
    assert vp.planta._centro() != centro                     # arrastou a vista
    assert not vp.planta.selecao and e == antes              # e não selecionou nem mexeu no modelo
    abertos = []
    vp.abrirEmModeloVista.connect(lambda a, m: abertos.append((a, m)))
    qtbot.mouseDClick(alvo, Qt.MouseButton.LeftButton, pos=meio)
    assert abertos and abertos[0][0].origem == ("pavimento", e.id, tipo.id) and abertos[0][1] == "Verificação"


def test_previa_no_estilo_formas_com_fundo_preto_e_dois_cliques_abrem_o_modelador_em_verificacao(qtbot):
    """Eng. Rodrigo (29/11/2026): «mostre a prévia com o estilo de visualização de fôrmas, mas com o fundo preto»,
    «ao clicar, entra no modo de verificação» e «isso mesmo, abrir o modelador em verificação», «na verdade, dois cliques abre o modelador», «um clique não faz
    nada»."""
    from PySide6.QtWidgets import QApplication
    from estructo_ui.navegador import EditorEmConstrucao
    j = _janela(qtbot)
    e, tipo = _tipo(j)
    j.selecionar_na_arvore(("pavimento", e.id, tipo.id))
    qtbot.wait(50)
    vp = j.vista_principal
    assert vp.planta.modelo_vista.nome == "Fôrmas"
    assert vp.planta.fundo_pintado().name() == "#000000"
    vp.definir_fundo_escuro(False)                            # o tema claro não clareia a prévia
    assert vp.planta.fundo_pintado().name() == "#000000"
    alvo = vp.planta.canvas.viewport()
    meio = alvo.rect().center()
    # arrastar não abre
    qtbot.mousePress(alvo, Qt.MouseButton.LeftButton, pos=meio)
    qtbot.mouseMove(alvo, meio + QPoint(60, 0))
    qtbot.mouseRelease(alvo, Qt.MouseButton.LeftButton, pos=meio + QPoint(60, 0))
    qtbot.wait(QApplication.doubleClickInterval() + 100)
    assert j.abas_centrais.count() == 1
    # um clique não faz nada
    qtbot.mouseClick(alvo, Qt.MouseButton.LeftButton, pos=meio)
    qtbot.wait(QApplication.doubleClickInterval() + 100)
    assert j.abas_centrais.count() == 1 and vp.planta.modelo_vista.nome == "Fôrmas"
    # dois cliques abrem o modelador no pavimento, com a planta em Verificação
    qtbot.mouseDClick(alvo, Qt.MouseButton.LeftButton, pos=meio)
    qtbot.waitUntil(lambda: isinstance(j.abas_centrais.currentWidget(), EditorEmConstrucao), timeout=2000)
    editor = j.abas_centrais.currentWidget()
    assert editor.alvo.modelador
    assert editor.plantas["Planta"].modelo_vista.nome == "Verificação"
    assert editor.plantas["Planta"].pavimento_ativo == tipo.id and j.pavimento_atual == tipo.id
    assert j.abas_centrais.count() == 2
