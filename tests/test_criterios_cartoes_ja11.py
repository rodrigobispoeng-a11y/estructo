"""JA.11 (20/12/2026, OBRA-7): os cartões da Central de critérios que faltam entram só quando a rolagem chega a menos
de uma altura da área visível do fim do que já existe; parada, a janela não monta mais nada (antes: 30 cartões em
~4,3 s, cada um refazendo o layout do conteúdo inteiro, com 32 travadas de 50–260 ms). Oráculos de comportamento:
- aberta e parada, sobram cartões por montar e o fim do montado passa da área visível;
- rolando até o fim, todos entram, e as linhas são as mesmas da montagem completa (`linhas`) de outra janela;
- editar um critério no cartão não monta os que faltam."""
from PySide6.QtWidgets import QApplication

from estructo.modelo import Edificio, Obra, Pavimento, Projeto


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e])


def _voltas(n=20):
    for _ in range(n):
        QApplication.processEvents()


def test_cartoes_seguintes_so_com_a_rolagem(qtbot):
    from estructo_ui.janelas.criterios import JanelaCriterios
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    j.resize(900, 600)
    j.show()
    painel = j.cartoes
    qtbot.waitUntil(lambda: painel._pintado, timeout=5000)
    _voltas(60)
    montadas = len(painel._linhas)
    assert painel._pendentes and montadas > 0
    barra = painel.verticalScrollBar()
    assert painel.widget().height() > barra.value() + painel.viewport().height()   # há o que rolar
    _voltas(60)
    assert len(painel._linhas) == montadas                                         # parada: nada entra
    for _ in range(400):
        if not painel._pendentes:
            break
        barra.setValue(barra.maximum())
        _voltas(3)
    assert not painel._pendentes
    j2 = JanelaCriterios(_projeto())
    qtbot.addWidget(j2)
    assert list(painel._linhas) == list(j2.cartoes.linhas)


def test_editar_no_cartao_nao_monta_os_que_faltam(qtbot):
    from estructo_ui.janelas.criterios import JanelaCriterios
    from estructo_ui.janelas.criterios_cartoes import Chave
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    j.resize(900, 600)
    j.show()
    painel = j.cartoes
    qtbot.waitUntil(lambda: painel._pintado, timeout=5000)
    _voltas(30)
    for _ in range(40):          # JA.26: menos linhas na abertura; rola até montar uma linha com chave
        if any(isinstance(lc.controle, Chave) for lc in painel._linhas.values()):
            break
        painel.verticalScrollBar().setValue(painel.verticalScrollBar().maximum())
        _voltas(10)
    faltam = len(painel._pendentes)
    chave, linha = next((k, lc) for k, lc in painel._linhas.items() if isinstance(lc.controle, Chave))
    linha.controle.click()
    _voltas(10)
    assert faltam and len(painel._pendentes) == faltam
    assert j.valor_projeto(chave) == linha.controle.isChecked()
