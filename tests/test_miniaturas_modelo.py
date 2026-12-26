"""Miniaturas estáticas do modelo nos «Itens da pasta» (pedido do Eng. Rodrigo, 26/11/2026): o item «Estrutura 3D»
mostra o 3D do edifício e a «Planta de formas» mostra a planta do pavimento; nascem quando o 3D ou a planta é aberto e
são refeitas ao salvar. Teste de tela, sem cálculo; oráculos: pixels do fundo nos cantos e do modelo no meio, arquivos
gravados na pasta do projeto, a lista com o ícone novo."""
from __future__ import annotations

from PySide6.QtGui import QColor, QImage

from estructo_ui.principal import miniaturas_modelo as mm


def _modelo():
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    return p, p.edificios[0]


def _espera_miniatura(qtbot, j, chave):
    """Espera a miniatura; se o prazo acaba, diz o que segurou (lotes do CI, 29/11/2026)."""
    import pytestqt.exceptions
    from estructo_ui.mcp_sessao import interface_ocupada
    try:
        qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None, timeout=20000)
    except pytestqt.exceptions.TimeoutError as erro:
        raise AssertionError(f"miniatura {chave} não saiu: ocupada={interface_ocupada()!r}, "
                             f"barra={j.statusBar().currentMessage()!r}, pedidas={j._miniaturas_pedidas!r}") from erro


def _difere(a: QColor, b: QColor, tol: int = 24) -> bool:
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) > tol


def test_guarda_na_memoria_e_na_pasta_do_projeto_salvo(qtbot, tmp_path):
    g = mm.MiniaturasModelo()
    img = QImage(mm.LARGURA, mm.ALTURA, QImage.Format.Format_RGB32)
    img.fill(QColor(10, 200, 30))
    g.definir_projeto(None)                          # projeto ainda sem arquivo: só a memória
    g.guardar(mm.chave_edificio("E1"), img)
    assert g.obter(mm.chave_edificio("E1"), 72, 54) is not None and g.obter("outra", 72, 54) is None
    obra = tmp_path / "Obra.estr"
    g.projeto_salvo_em(str(obra))                    # o primeiro Salvar leva as da memória para a pasta
    pasta = mm.MiniaturasModelo.pasta_do_projeto(str(obra))
    assert (pasta / "edificio-E1.png").is_file()
    h = mm.MiniaturasModelo()                        # reabrir o projeto: lê da pasta
    h.definir_projeto(str(obra))
    lida = h.obter_imagem(mm.chave_edificio("E1"))
    assert lida is not None and lida.pixelColor(5, 5) == QColor(10, 200, 30)
    pix = h.obter(mm.chave_edificio("E1"), 72, 54)
    assert pix.devicePixelRatio() == 2 and pix.width() == 144 and pix.height() == 108
    assert mm.chave_da_origem(("pavimento", "E1", "P2")) == "pavimento-E1-P2"
    assert mm.chave_da_origem(("folha", "x")) is None


def test_planta_do_pavimento_sem_grade_e_enquadrada(qtbot):
    _p, e = _modelo()
    pav = e.pavimentos[1]
    img = mm.imagem_planta(e, pav.id)
    assert (img.width(), img.height()) == (mm.LARGURA, mm.ALTURA)
    fundo = img.pixelColor(2, 2)
    assert all(img.pixelColor(x, y) == fundo for x, y in ((mm.LARGURA - 3, 2), (2, mm.ALTURA - 3)))   # sem grade
    # o modelo ocupa o quadro: há desenho em mais de um terço das colunas
    colunas = sum(1 for x in range(0, mm.LARGURA, 4)
                  if any(_difere(img.pixelColor(x, y), fundo) for y in range(0, mm.ALTURA, 4)))
    assert colunas > mm.LARGURA / 4 / 3
    assert mm.imagem_planta(e, "nao-existe") is None


def test_3d_do_edificio(qtbot):
    _p, e = _modelo()
    img = mm.imagem_3d(e)
    assert img is not None and (img.width(), img.height()) == (mm.LARGURA, mm.ALTURA)
    fundo = img.pixelColor(1, 1)
    meio = [img.pixelColor(mm.LARGURA // 2 + dx, mm.ALTURA // 2 + dy) for dx in (-20, 0, 20) for dy in (-20, 0, 20)]
    assert any(_difere(c, fundo) for c in meio)


def test_janela_abre_o_3d_e_a_planta_e_a_lista_mostra_as_miniaturas(qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.navegador import Produto
    p, e = _modelo()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    j.selecionar_na_arvore(("edificio", e.id))                       # Início com o 3D do edifício
    _espera_miniatura(qtbot, j, mm.chave_edificio(e.id))
    lista = j.itens.lista
    item = next(lista.topLevelItem(i).child(k) for i in range(lista.topLevelItemCount())
                for k in range(lista.topLevelItem(i).childCount())
                if isinstance(lista.topLevelItem(i).child(k).data(0, Qt.ItemDataRole.UserRole), Produto))
    assert item.data(0, Qt.ItemDataRole.UserRole).alvo.origem == ("edificio", e.id)
    # o ícone deixou de ser o esquema fixo do edifício: é o desenho do 3D
    from estructo_ui.navegador import miniatura
    icone = item.icon(0).pixmap(72, 54).toImage()
    esquema = miniatura("edificio", 72).toImage().scaled(icone.size())
    diferentes = sum(1 for x in range(0, icone.width(), 3) for y in range(0, icone.height(), 3)
                     if _difere(icone.pixelColor(x, y), esquema.pixelColor(x, y)))
    assert diferentes > 0.05 * (icone.width() // 3) * (icone.height() // 3)
    # a planta aberta no modelador vira a miniatura do pavimento
    pav = e.pavimentos[0]
    j.pedir_miniatura(("pavimento", e.id, pav.id))
    _espera_miniatura(qtbot, j, mm.chave_pavimento(e.id, pav.id))
    # salvar grava as miniaturas na pasta do projeto e as refaz
    obra = tmp_path / "Obra.estr"
    j.caminho_projeto = str(obra)
    assert j.salvar_projeto()
    pasta = mm.MiniaturasModelo.pasta_do_projeto(str(obra))
    qtbot.waitUntil(lambda: (pasta / f"pavimento-{e.id}-{pav.id}.png").is_file(), timeout=20000)
    assert (pasta / f"edificio-{e.id}.png").is_file()
    j.close()


def test_miniatura_espera_o_menu_aberto_fechar(qtbot):
    """O desenho da planta abre uma janela fora da tela: com menu aberto ele espera, e o menu continua aberto."""
    from PySide6.QtWidgets import QApplication, QMenu

    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _modelo()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    menu = QMenu(j)
    menu.addAction("x")
    menu.popup(j.mapToGlobal(j.rect().center()))
    qtbot.waitUntil(lambda: menu.isVisible())
    pav = e.pavimentos[0]
    j.pedir_miniatura(("pavimento", e.id, pav.id))
    qtbot.wait(800)
    assert QApplication.activePopupWidget() is menu
    assert j.miniaturas_modelo().obter_imagem(mm.chave_pavimento(e.id, pav.id)) is None
    menu.close()
    _espera_miniatura(qtbot, j, mm.chave_pavimento(e.id, pav.id))
    j.close()


def test_pedido_parado_na_fila_nao_segura_os_seguintes(qtbot):
    """29/11/2026 (lotes do CI): com um pedido já na fila sem desenho agendado, o pedido seguinte esperava para sempre
    (só o primeiro da fila agendava). Agora qualquer pedido religa o desenho, e o pedido sem edifício é descartado."""
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _modelo()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    qtbot.wait(1000)                                               # o que a abertura pediu já foi desenhado
    j._miniaturas_pedidas.append(("edificio", "nao-existe"))       # pedido parado, sem temporizador
    pav = e.pavimentos[0]
    j.pedir_miniatura(("pavimento", e.id, pav.id))
    _espera_miniatura(qtbot, j, mm.chave_pavimento(e.id, pav.id))
    assert j._miniaturas_pedidas == []
    j.close()


def test_3d_do_edificio_pela_vista_aberta_igual_e_sem_recortar(qtbot, monkeypatch):
    """Fluidez (11/12/2026): com uma vista 3D aberta do mesmo edifício, a miniatura usa os prismas já recortados dela
    (`Cena3D.carregar_como`): a mesma imagem, sem `recortar_encontros` (15 s no OBRA-7 depois de salvar)."""
    from unittest.mock import MagicMock

    from estructo import cena3d
    _p, e = _modelo()
    aberta = cena3d.Cena3D(MagicMock())
    aberta.carregar(e)
    antes = mm.imagem_3d(e)
    contas = []
    original = cena3d.recortar_encontros
    monkeypatch.setattr(cena3d, "recortar_encontros", lambda *a, **k: (contas.append(1), original(*a, **k))[1])
    pronta = mm.imagem_3d(e, cena_pronta=aberta)
    assert contas == []
    assert pronta == antes
    _q, outro = _modelo()
    mm.imagem_3d(outro, cena_pronta=aberta)            # outro edifício: faz a conta como antes
    assert contas


def test_planta_empresta_as_figuras_da_planta_aberta_e_sai_igual(qtbot, monkeypatch):
    """Fluidez (11/12/2026): a miniatura do pavimento usa as figuras da planta aberta do mesmo pavimento (mesma
    configuração): a mesma imagem, sem `figuras_da_planta`; outra configuração (vizinhos) faz a conta."""
    from estructo import planta as pl
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    # IU.F42: as miniaturas que a janela pediu ao abrir saem antes (o 3D vai para outra linha e as plantas da fila
    # seguiam desenhando dentro do processEvents de `imagem_planta`, contando aqui as figuras delas)
    qtbot.waitUntil(lambda: not janela._miniaturas_pedidas and getattr(janela, "_desenho_3d", None) is None,
                    timeout=20000)
    antes = mm.imagem_planta(ed, tipo.id)
    contas = []
    original = pl.figuras_da_planta
    monkeypatch.setattr(pl, "figuras_da_planta", lambda *a, **k: (contas.append(1), original(*a, **k))[1])
    pronta = mm.imagem_planta(ed, tipo.id, plantas_abertas=[planta])
    assert contas == []
    assert pronta == antes
    assert mm.imagem_planta(ed, tipo.id, plantas_abertas=janela._plantas_abertas()) == antes
    planta.vizinhos = "Nenhum" if planta.vizinhos != "Nenhum" else "Abaixo"
    mm.imagem_planta(ed, tipo.id, plantas_abertas=[planta])
    assert contas
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
