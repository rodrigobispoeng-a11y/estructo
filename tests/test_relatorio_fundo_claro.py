"""Eng. Rodrigo (22/12/2026): no tema escuro, as páginas dos relatórios continuam com o fundo claro (as cores delas são
fixas, as mesmas do PDF); o resto da janela segue o tema."""
import pytest

from estructo.relatorios_resultados import COR


@pytest.fixture
def escuro(qapp):
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(qapp, "escuro")
    yield
    aplicar_tema(qapp, "claro")


def _claro_e_escuro(widget):
    """(cor de um canto vazio da página, luminosidade do ponto mais escuro do texto sem cor própria)."""
    img = widget.viewport().grab().toImage()
    tons = [img.pixelColor(x, y).lightness() for x in range(0, 120) for y in range(0, 40)]
    return img.pixelColor(img.width() - 3, img.height() - 3).name(), min(tons)


def _janela(qtbot):
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    j = JanelaRelatorioGlobal([])
    qtbot.addWidget(j)
    j.navegador.setHtml("<pre>MMMM MMMM</pre>")          # como as listagens: texto sem cor na página
    j.show()
    return j


def test_pagina_do_relatorio_clara_no_tema_escuro(qtbot, escuro):
    fundo, texto = _claro_e_escuro(_janela(qtbot).navegador)
    assert fundo == "#ffffff" and texto < 90


def test_trocar_o_tema_com_a_janela_aberta(qtbot, qapp):
    from estructo_ui.tema.qt import aplicar_tema
    j = _janela(qtbot)
    try:
        aplicar_tema(qapp, "escuro")
        fundo, texto = _claro_e_escuro(j.navegador)
        assert fundo == "#ffffff" and texto < 90
    finally:
        aplicar_tema(qapp, "claro")


def test_titulo_da_trilha_legivel_no_escuro(qtbot, escuro):
    """O nome da página atual fica na barra da janela, que segue o tema: não pode usar o azul-marinho do relatório."""
    assert COR["cabecalho"] not in _janela(qtbot).trilha.text()
