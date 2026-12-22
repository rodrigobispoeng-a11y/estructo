"""Pedido do Eng. Rodrigo (08/11/2026, aceite da D.3): títulos cortados ("Pav…to atual", "Compatibilizaç…").

Oráculo: um rótulo não é cortado quando o botão tem pelo menos a largura que o próprio texto pede (sizeHint do
Qt). Nas larguras usuais de tela (1366 e 1920 px), toda aba de toda etapa cabe: os grupos da direita viram um botão
com menu (como no Revit) em vez de encolher os botões. Em 500 e 1100 px, aba que não cabe tem todos os grupos
recolhidos e o que sobra passa da borda direita, sem espremer botão.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolButton

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ETAPAS, Ribbon, _Grupo


@pytest.mark.parametrize("largura", [500, 1100, 1366, 1920])
def test_nenhum_rotulo_do_ribbon_cortado(qtbot, largura):
    r = Ribbon()
    qtbot.addWidget(r)
    # no Windows a janela não fica mais estreita que a largura mínima pedida: o ribbon não pode impor a dele
    assert r.minimumSizeHint().width() <= largura
    r.resize(largura, r.height())
    r.show()
    for e in ETAPAS:
        r.mostrar_etapa(e.numero)
        for k in range(r.count()):
            r.setCurrentIndex(k)
            qtbot.wait(1)
            pagina = r.currentWidget()
            pagina.layout().activate()
            grupos = pagina.findChildren(_Grupo)
            diagnostico = (r.width(), [(g.objectName(), g.recolhido, g.sizeHint().width()) for g in grupos])
            if largura >= 1366:       # larguras usuais: toda aba cabe
                assert pagina.sizeHint().width() <= largura, (e.nome, r.tabText(k), diagnostico)
            elif pagina.sizeHint().width() > largura:
                # tela estreita: se não cabe, é porque o ribbon já recolheu tudo o que podia (no Windows os botões
                # recolhidos medem o dobro do Linux); os botões continuam inteiros (conferido abaixo)
                assert all(g.recolhido for g in grupos), (e.nome, r.tabText(k), diagnostico)
            for b in pagina.findChildren(QToolButton):
                if b.isVisibleTo(pagina):
                    assert b.width() >= b.sizeHint().width(), (e.nome, r.tabText(k), b.text())


def test_grupo_recolhido_tem_os_comandos_no_menu(qtbot):
    r = Ribbon()
    qtbot.addWidget(r)
    r.mostrar_etapa(2)
    r.ajustar_grupos(900)
    recolhidos = [g for g in r.currentWidget().findChildren(_Grupo) if g.recolhido]
    assert recolhidos, "a aba Modelo não cabe em 900 px: algum grupo recolhe"
    g = recolhidos[-1]
    g._montar_menu()
    textos = [a.text() for a in g.menu_recolhido.actions()]
    assert textos == [b.text().replace("\n", " ") for b in g.botoes.values()]
    acionados = []
    r.comandoAcionado.connect(acionados.append)
    g.menu_recolhido.actions()[0].trigger()
    assert acionados == [next(iter(g.botoes))]
    r.ajustar_grupos(4000)
    assert not any(x.recolhido for x in r.currentWidget().findChildren(_Grupo))


def test_arvore_nao_corta_nomes(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.arvore.textElideMode() == Qt.TextElideMode.ElideNone


def test_titulo_da_obra_inteiro_na_barra_azul(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    b = j.barra_topo
    b.titulo.setText("ESTRUCTO | Residencial exemplo com nome longo")
    b.ambiente.setText("Protensão › Vigas protendidas › Modificar | Colocar pilar")
    # versão publicada, como no escritório: fora da main o número leva «+<commit>», de largura diferente a cada commit, e
    # a folga da barra em 1366 px dependia dele (22/12/2026: 366 × 367 px no pré-teste do #1980)
    b.versao.setText("0.1.2297")
    b.layout().activate()
    assert b.titulo.width() >= b.titulo.sizeHint().width()
    assert b.ambiente.text().endswith("Colocar pilar") and b.ambiente.toolTip() == b.ambiente.text()


def test_caminho_da_pasta_sem_corte_no_comeco(qtbot):
    """Revisão: o caminho não pode sumir pela esquerda ("difícios › Torre"). As pastas do começo que não cabem vão para
    o menu "…" e todo botão visível do caminho fica inteiro dentro do painel."""
    from estructo_ui.navegador import PainelItens
    p = PainelItens()
    qtbot.addWidget(p)
    caminho = [(n, n) for n in ("Edifícios", "Torre", "Tipo (×8)", "Fundação e infraestrutura", "Compatibilização (2)")]
    p.resize(260, 300)
    p.show()
    p._montar_caminho(caminho)
    qtbot.wait(1)
    p.layout().activate()
    p._linha_caminho.activate()
    assert p.ocultas_no_caminho() > 0 and p.botao_reticencias.isVisible()
    assert p.botoes_caminho[-1].isVisible()
    for b in [p.botao_reticencias, *p.botoes_caminho]:
        if b.isVisible():
            assert b.x() >= 0 and b.x() + b.width() <= p.caminho.width(), b.text()
            assert b.width() >= b.sizeHint().width(), b.text()
    escolhidas = []
    p.pastaEscolhida.connect(escolhidas.append)
    menu = p.botao_reticencias.menu()
    assert [a.text() for a in menu.actions()] == [n for n, _ in caminho[:p.ocultas_no_caminho()]]
    menu.actions()[0].trigger()
    assert escolhidas == ["Edifícios"]
    p.resize(p.minimumWidth(), 300)   # estreito: até a pasta atual encurta, com o nome inteiro na dica
    qtbot.wait(1)
    p._montar_caminho(caminho + [("Pasta com um nome realmente comprido demais para o painel", "x")])
    ultimo = p.botoes_caminho[-1]
    assert ultimo.isVisible() and ultimo.text().endswith("…")
    assert ultimo.toolTip() == "Pasta com um nome realmente comprido demais para o painel"
    p._linha_caminho.activate()
    assert ultimo.x() + ultimo.width() <= p.caminho.width()
    assert p.caminho_texto().endswith("comprido demais para o painel")
    p._montar_caminho(caminho)
    p.resize(1200, 300)               # largo: caminho inteiro, sem "…"
    qtbot.wait(1)
    assert p.ocultas_no_caminho() == 0 and not p.botao_reticencias.isVisible()


def test_menu_do_grupo_recolhido_copia_marcacao_e_ancora(qtbot):
    r = Ribbon()
    qtbot.addWidget(r)
    r.mostrar_etapa(2)
    r.ajustar_grupos(900)
    g = [g for g in r.currentWidget().findChildren(_Grupo) if g.recolhido][-1]
    chave, botao = next(iter(g.botoes.items()))
    botao.setCheckable(True)
    botao.setChecked(True)
    g._montar_menu()
    acao = g.menu_recolhido.actions()[0]
    assert acao.isCheckable() and acao.isChecked()
    assert r.ancora(chave) is g.recolhido_botao
    r.ajustar_grupos(4000)
    assert r.ancora(chave) is botao


def test_aba_com_poucos_comandos_usa_botoes_grandes(qtbot):
    """Pedido de 08/11/2026: aba vazia (Pilares, 9 comandos) mostra os comandos grandes, como a aba Modelo."""
    from estructo_ui.ribbon import GRANDE, ITENS_ABA_ESPACOSA, LIMITES, tamanhos_na_tela
    aba = next(a for e in ETAPAS for a in e.abas if a.nome == "Pilares")
    from estructo_ui.ribbon import COMANDOS_EM_VARIAS_ABAS     # 07/12/2026: o grupo Editar repetido não conta
    assert sum(i.id not in COMANDOS_EM_VARIAS_ABAS for g in aba.grupos for i in g.itens) <= ITENS_ABA_ESPACOSA
    tamanhos = tamanhos_na_tela(aba)
    for g, t in zip(aba.grupos, tamanhos):
        if len(g.itens) <= LIMITES["grandes_por_grupo"]:
            assert t == [GRANDE] * len(g.itens), g.nome
    # aba cheia (Modelo) fica como está declarada
    cheia = next(a for e in ETAPAS for a in e.abas if a.nome == "Modelo")
    assert tamanhos_na_tela(cheia) == [[i.tamanho for i in g.itens] for g in cheia.grupos]
    r = Ribbon()
    qtbot.addWidget(r)
    botao = r.botoes[aba.grupos[0].itens[-1].id]
    assert botao.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
