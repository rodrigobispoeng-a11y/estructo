"""DT.4 (08/12/2026, frente «DET. TÍPICOS»): a janela Detalhes típicos no padrão da frente «Aparência e botões».

Item de tela (sem cálculo): confere o caminho na tela.
- As ferramentas são botões grandes (ícone de 32 px, rótulo embaixo) em grupos, com desenho próprio para cada uma.
- A prévia é o desenho do editor (fundo do CAD, traços coloridos), do tamanho da área, e não o esboço de traço único.
- A busca procura em todas as categorias e o título mostra quantos detalhes há.
- A janela cabe em 1366 px e nenhum texto dela sai cortado (mesma medida do tests/test_texto_cortado_ab5.py).
"""
from __future__ import annotations

from PySide6.QtWidgets import QGraphicsPixmapItem, QToolButton

from tests.test_detalhes_tipicos_tela import _biblioteca
from tests.test_texto_cortado_ab5 import _cortados

FERRAMENTAS = ("atualizarBibliotecaPadrao", "importarDxfDetalhe", "importarPastaDetalhes", "separarFolhaDxf",
               "detalheDaSelecao", "editarDetalhe", "apagarDetalhe")


def _janela(qtbot, tmp_path):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    j = JanelaDetalhesTipicos(_biblioteca(tmp_path), pode_inserir=True)
    qtbot.addWidget(j)
    j.resize(1240, 720)
    j.show()
    qtbot.waitExposed(j)
    nomes = [j.categorias.item(k).text() for k in range(j.categorias.count())]
    j.categorias.setCurrentRow(nomes.index("Vigas"))
    return j


def test_ferramentas_em_botoes_grandes_com_icone_proprio(qtbot, tmp_path):
    from PySide6.QtCore import Qt
    j = _janela(qtbot, tmp_path)
    botoes = [j.findChild(QToolButton, n) for n in FERRAMENTAS]
    assert all(b is not None for b in botoes)
    for b in botoes:
        assert b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon and b.property("grande")
        assert not b.icon().isNull() and b.iconSize().width() == 32
    chaves = [b.icon().cacheKey() for b in botoes]
    assert len(set(chaves)) == len(chaves)                          # um desenho para cada ferramenta


def test_previa_e_o_desenho_do_editor_do_tamanho_da_area(qtbot, tmp_path):
    from PySide6.QtGui import QColor
    j = _janela(qtbot, tmp_path)
    figuras = [i for i in j.cena.items() if isinstance(i, QGraphicsPixmapItem)]
    assert len(figuras) == 1
    area = j.previa.viewport().size()
    caixa = figuras[0].boundingRect()
    assert (round(caixa.width()), round(caixa.height())) == (area.width(), area.height())
    img = figuras[0].pixmap().toImage()
    fundo = QColor("#000000")
    assert img.pixelColor(2, 2) == fundo                            # fundo do CAD
    tinta = sum(1 for y in range(0, img.height(), 3) for x in range(0, img.width(), 3)
                if img.pixelColor(x, y) != fundo)
    assert tinta > 20                                               # o gancho, o texto e a cota aparecem


def test_busca_em_todas_as_categorias_e_quantidade_no_titulo(qtbot, tmp_path):
    j = _janela(qtbot, tmp_path)
    assert j.titulo_detalhes.text() == "Detalhes (1)"
    nomes = [j.categorias.item(k).text() for k in range(j.categorias.count())]
    j.categorias.setCurrentRow(nomes.index("Gerais"))
    assert j.detalhes.count() == 0 and j.titulo_detalhes.text() == "Detalhes (0)"
    j.busca.setText("ganc")                                         # acha o da categoria Vigas estando em Gerais
    assert j.detalhes.count() == 1 and j.detalhe_atual().nome == "Gancho"
    assert "Vigas" in j.detalhes.item(0).text() and "(1)" in j.titulo_detalhes.text()
    j.busca.clear()
    assert j.detalhes.count() == 0


def test_cabe_em_1366_sem_texto_cortado(qtbot, tmp_path):
    j = _janela(qtbot, tmp_path)
    assert j.minimumSizeHint().width() <= 1366
    j.resize(1366, 728)
    qtbot.wait(10)
    assert not _cortados(j)
