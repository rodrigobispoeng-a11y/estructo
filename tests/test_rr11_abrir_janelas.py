"""RR.11 (15/12/2026, OBRA-3): janelas de configuração que demoravam a aparecer (pedido do Eng. Rodrigo: «verifique os
tempos de abertura dos menus e configurações»). Medida: `tools/bench/medir_janelas.py` (critérios 1,2–1,4 → 0,6–0,9 s;
estilos de plotagem 1,6–1,9 → 0,6–0,9 s até a 1ª pintura).

Oráculos (comportamento, sem número de tempo):
- Central de critérios: os cartões além dos imediatos só entram depois da 1ª pintura do painel; ler `linhas` continua
  montando todos na hora (os mesmos de antes). Desde o JA.11 (20/12/2026) os seguintes só entram com a rolagem
  chegando perto do fim (`test_criterios_cartoes_ja11.py`): aqui o painel fica do tamanho do conteúdo inteiro.
- A janela de critérios fechada não fica viva como filha da principal.
- Estilos de plotagem: a tabela se monta uma vez na abertura; trocar de estilo reaproveita as caixas e mostra os
  valores do estilo novo, iguais aos de uma janela aberta direto nele."""
from PySide6.QtWidgets import QApplication

from estructo.modelo import Edificio, Obra, Pavimento, Projeto


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e])


def test_cartoes_restantes_so_depois_da_primeira_pintura(qtbot):
    from estructo_ui.janelas.criterios import JanelaCriterios
    from estructo_ui.janelas.criterios_cartoes import LINHAS_POR_VOLTA
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    painel = j.cartoes
    assert painel._pendentes and not painel._pintado        # o catálogo passa das linhas imediatas
    for _ in range(30):
        QApplication.processEvents()
    assert painel._pendentes                                # janela não mostrada: nada entrou
    faltam = sum(len(lista) - inicio for _assunto, lista, inicio in painel._pendentes)
    j.resize(900, 30000)                                    # JA.11: a área visível cabe todos os cartões
    j.show()
    qtbot.waitUntil(lambda: painel._pintado, timeout=10000)  # 1ª pintura (offscreen: Show + 300 ms)
    # Sem relógio (21/12/2026): cada volta da tela monta LINHAS_POR_VOLTA linhas e pede a seguinte por QTimer 0, que
    # no Qt 6 é um evento postado; logo o número de voltas é limitado pelo que falta. A espera de 10 s por ~70 voltas
    # (~3 s parado, layout de ~33 000 px a cada volta) estourava no CI com 4 processos e derrubava lotes.
    voltas = 2 * (faltam // LINHAS_POR_VOLTA + 1) + 10
    for _ in range(voltas):
        if not painel._pendentes:
            break
        QApplication.processEvents()
    assert not painel._pendentes
    j2 = JanelaCriterios(_projeto())                        # oráculo: ler `linhas` monta tudo na hora
    qtbot.addWidget(j2)
    assert set(j2.cartoes.linhas) == set(painel.linhas)


def test_janela_de_criterios_fechada_sai_da_principal(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.criterios import JanelaCriterios
    principal = JanelaPrincipal()
    qtbot.addWidget(principal)
    principal.definir_projeto(_projeto(), None)
    monkeypatch.setattr(JanelaCriterios, "exec", lambda self: 0)
    principal.editar_criterios()
    principal.editar_criterios()
    qtbot.waitUntil(lambda: not principal.findChildren(JanelaCriterios), timeout=5000)


def test_estilos_monta_a_tabela_uma_vez_e_reaproveita_as_caixas(qtbot, monkeypatch):
    from estructo_ui.janelas import estilos_plotagem as jep
    contagem = []
    original = jep.JanelaEstilosPlotagem._montar_tabela
    monkeypatch.setattr(jep.JanelaEstilosPlotagem, "_montar_tabela",
                        lambda self: contagem.append(1) or original(self))
    j = jep.JanelaEstilosPlotagem({}, "Planta de fôrmas")
    qtbot.addWidget(j)
    assert len(contagem) == 1
    t = j.tabela
    caixas = [(t.cellWidget(i, 3), t.cellWidget(i, 4), t.cellWidget(i, 5)) for i in range(t.rowCount())]
    nomes = j.nomes()
    outro = next(n for n in nomes if n != j.estilo_atual())
    j.lista.setCurrentRow(nomes.index(outro))
    assert [(t.cellWidget(i, 3), t.cellWidget(i, 4), t.cellWidget(i, 5)) for i in range(t.rowCount())] == caixas
    direto = jep.JanelaEstilosPlotagem({}, outro)             # oráculo: aberta direto no estilo
    qtbot.addWidget(direto)
    assert j.estilo_atual() == direto.estilo_atual() == outro
    assert j.estilo_da_tabela() == direto.estilo_da_tabela()
    for i in range(t.rowCount()):
        for k in (3, 4):
            assert t.cellWidget(i, k).currentText() == direto.tabela.cellWidget(i, k).currentText()
            assert t.cellWidget(i, k).isEnabled() == direto.tabela.cellWidget(i, k).isEnabled()
        assert t.cellWidget(i, 5).value() == direto.tabela.cellWidget(i, 5).value()
        assert t.item(i, 2).checkState() == direto.tabela.item(i, 2).checkState()
