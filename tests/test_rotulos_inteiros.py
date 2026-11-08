"""Pedido do Eng. Rodrigo (08/11/2026, aceite da D.3): títulos cortados ("Pav…to atual", "Compatibilizaç…").

Oráculo: um rótulo não é cortado quando o botão tem pelo menos a largura que o próprio texto pede (sizeHint do
Qt). Nas larguras usuais de tela (1366 e 1920 px), toda aba de toda etapa cabe: os grupos da direita viram um
botão com menu (como no Revit) em vez de encolher os botões.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolButton

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ETAPAS, Ribbon, _Grupo


@pytest.mark.parametrize("largura", [1100, 1366, 1920])
def test_nenhum_rotulo_do_ribbon_cortado(qtbot, largura):
    r = Ribbon()
    qtbot.addWidget(r)
    r.resize(largura, r.height())
    r.show()
    for e in ETAPAS:
        r.mostrar_etapa(e.numero)
        for k in range(r.count()):
            r.setCurrentIndex(k)
            qtbot.wait(1)
            pagina = r.currentWidget()
            pagina.layout().activate()
            assert pagina.sizeHint().width() <= largura, (e.nome, r.tabText(k))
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
    b.layout().activate()
    assert b.titulo.width() >= b.titulo.sizeHint().width()
    assert b.ambiente.text().endswith("Colocar pilar") and b.ambiente.toolTip() == b.ambiente.text()
