"""Pedido do Eng. Rodrigo de 05/12/2026, 23h (Cuiabá): caixas, quadros e cartões não podem variar a largura dependendo
do botão clicado. A varredura abriu as janelas dos testes de tela, clicou cada botão e mediu a janela e os quadros;
estes são os casos achados e corrigidos."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLineEdit, QVBoxLayout


def _largura_depois(qtbot, janela, mudar) -> tuple[int, int]:
    janela.show()
    qtbot.waitExposed(janela)
    antes = janela.width()
    mudar()
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    return antes, janela.width()


def test_motivo_longo_da_barra_aplicar_nao_alarga_a_janela(qtbot):
    from estructo_ui.entrada import BarraAplicarCancelar
    d = QDialog()
    qtbot.addWidget(d)
    col = QVBoxLayout(d)
    col.addWidget(QLineEdit())
    barra = BarraAplicarCancelar()
    col.addWidget(barra)
    antes, depois = _largura_depois(qtbot, d, lambda: barra.motivo.setText(
        "Um motivo bem comprido para o botão Aplicar estar desligado, maior que a largura da janela inteira, " * 2))
    assert depois == antes
    assert barra.motivo.wordWrap()


def test_info_da_sapata_corrida_quebra_linha(qtbot):
    from estructo_ui.sapatas.lancamento import DialogoCorrida
    d = DialogoCorrida()
    qtbot.addWidget(d)
    antes, depois = _largura_depois(qtbot, d, lambda: d.das_paredes.click())
    assert depois == antes
    assert d.info.wordWrap()


def test_paineis_com_secoes_recolhiveis_reservam_a_barra_de_rolagem(qtbot):
    from PySide6.QtWidgets import QScrollArea
    from estructo_ui.janelas.alavanca import JanelaAlavanca
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
    for cls in (JanelaAlavanca, JanelaCalculadoraPilar, JanelaCalculadoraViga, JanelaSecaoObliqua):
        j = cls()
        qtbot.addWidget(j)
        rolagens = [r for r in j.findChildren(QScrollArea)
                    if r.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff]
        assert rolagens, cls.__name__
        assert all(r.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOn for r in rolagens), cls.__name__


def test_pedido_do_comando_no_editor_nao_dita_a_largura():
    import inspect
    from estructo_ui.folha import edicao_documento
    fonte = inspect.getsource(edicao_documento)
    assert "self.pedido.setSizePolicy(QSizePolicy.Policy.Ignored" in fonte


def test_interacao_da_calculadora_de_pilar_rola_em_vez_de_alargar():
    import inspect
    from estructo_ui.janelas import calculadora_pilar
    fonte = inspect.getsource(calculadora_pilar.JanelaCalculadoraPilar._montar_interacao)
    assert "rolagem.setWidget(self._interacao)" in fonte
