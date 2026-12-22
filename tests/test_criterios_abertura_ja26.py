"""JA.26 (20/12/2026): a Central de critérios monta na abertura só as linhas da 1ª tela (até `LINHAS_IMEDIATAS`, um
cartão grande entra em partes) em vez de cartões inteiros até 40 linhas (48 na Central aberta em «Todos»); o resto
entra com a rolagem, como no JA.11. Item de desempenho, sem cálculo. Oráculos de comportamento:
- o construtor monta no máximo `LINHAS_IMEDIATAS` linhas;
- aberta numa tela de 1080 px de altura, a parte montada passa do fim da área visível (nada em branco na abertura);
- rolando até o fim, as linhas são as mesmas e na mesma ordem da montagem completa (`linhas`) de outra janela."""
from PySide6.QtWidgets import QApplication

from tests.test_criterios_cartoes_ja11 import _projeto


def _voltas(n=20):
    for _ in range(n):
        QApplication.processEvents()


def test_abertura_monta_so_a_primeira_tela(qtbot):
    from estructo_ui.janelas import criterios_cartoes as cc
    from estructo_ui.janelas.criterios import JanelaCriterios
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    painel = j.cartoes
    assert 0 < len(painel._linhas) <= cc.LINHAS_IMEDIATAS and painel._pendentes
    j.resize(1240, 1040)
    j.show()
    qtbot.waitUntil(lambda: painel._pintado, timeout=5000)
    _voltas(30)
    assert painel.widget().height() > painel.verticalScrollBar().value() + painel.viewport().height()
    barra = painel.verticalScrollBar()
    for _ in range(400):
        if not painel._pendentes:
            break
        barra.setValue(barra.maximum())
        _voltas(3)
    assert not painel._pendentes
    j2 = JanelaCriterios(_projeto())
    qtbot.addWidget(j2)
    assert list(painel._linhas) == list(j2.cartoes.linhas)
