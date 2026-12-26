"""P.10: botão de comando ainda em construção fica bloqueado para clique (pedido do Eng. Rodrigo, 13/11/2026)."""
from estructo_ui.janela_principal import JanelaPrincipal


def test_botoes_sem_acao_ficam_bloqueados_e_os_com_acao_liberados(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    r, rb = j.registro, j.ribbon
    # todo botão do ribbon (inclusive as cópias das abas contextuais) segue o registro
    for g in rb._grupos:
        for id_, botao in g.botoes.items():
            menu = g.listas.get(id_)
            alguma = menu is not None and any(r.implementado(a.data()) for a in menu.actions())
            assert botao.isEnabled() == (r.implementado(id_) or alguma), id_
            if not botao.isEnabled():
                assert botao.toolTip().endswith("em construção")
    assert rb.botoes["geotecnia.muro_arrimo"].isEnabled()          # P.6c2
    assert not rb.botoes["cargas.reservatorios"].isEnabled()


def test_opcao_de_lista_em_construcao_e_liberacao_ao_ganhar_acao(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    r, rb = j.registro, j.ribbon
    id_ = "cargas.reservatorios"
    assert not r.implementado(id_)
    chamadas = []
    r.definir_acao(id_, lambda: chamadas.append(1))      # uma frente entrega o comando: o botão libera sozinho
    botao = rb.botoes[id_]
    assert botao.isEnabled() and "em construção" not in botao.toolTip()
    botao.click()
    assert chamadas == [1]
    # opções de lista: as sem ação ficam desligadas e marcadas no texto
    for g in rb._grupos:
        for dono, menu in g.listas.items():
            for acao in menu.actions():
                assert acao.isEnabled() == r.implementado(acao.data())
                assert acao.text().endswith("(em construção)") == (not r.implementado(acao.data()))
