"""IU.6 (thread «Melhorar interface e usabilidade», 28/11/2026): defeitos de janelas, tema e ícones."""
from estructo.modelo import Projeto


def test_etapas_tem_icones_proprios():
    from estructo_ui.ribbon import ETAPAS
    icones = [e.icone for e in ETAPAS]
    assert len(set(icones)) == len(icones), icones          # antes: Dimensionamento, Armaduras e Protensão = viga


def test_aba_contextual_usa_o_tom_legivel_do_tema(qtbot):
    from estructo_ui.ribbon import Ribbon
    from estructo_ui.tema import CORES
    r = Ribbon()
    qtbot.addWidget(r)
    r.mostrar_contexto("pilar")
    indice = r.count() - 1
    assert r.tabBar().tabTextColor(indice).name().upper() == CORES.petroleo_aba.upper()


def test_ribbon_da_tela_inicial_nao_recolhe_tudo(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import _Grupo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.setGeometry(0, 0, 1920, 1040)
    j.show()
    qtbot.wait(150)
    grupos = j.ribbon.currentWidget().findChildren(_Grupo)
    assert not grupos[0].recolhido                         # antes: todos viravam menu sem projeto aberto


def test_corte_esquematico_botoes_no_rodape(qtbot):
    from estructo_ui.corte_esquematico import ALTURA_TITULO, MARGEM, CorteEsquematico
    c = CorteEsquematico()
    qtbot.addWidget(c)
    c.resize(320, 600)
    c.show()
    qtbot.wait(50)
    for b in (c.botao_enquadrar, c.botao_dxf):
        assert b.geometry().top() > MARGEM + ALTURA_TITULO   # não cobrem o título «CORTE ESQUEMÁTICO»


def test_materiais_vazio_orienta(qtbot):
    from estructo_ui.janelas.materiais import JanelaMateriais
    j = JanelaMateriais(Projeto())
    qtbot.addWidget(j)
    j.show()
    assert j.orientacao.isVisible() and "biblioteca padrão" in j.orientacao.text()
    j.incluir_biblioteca_padrao()
    assert not j.orientacao.isVisible()


def test_recentes_aviso_logo_abaixo_dos_botoes(qtbot):
    from estructo_ui.recentes import PaginaRecentes
    p = PaginaRecentes()
    qtbot.addWidget(p)
    p.resize(1200, 800)
    p.mostrar([])
    p.show()
    qtbot.wait(50)
    assert p.vazio.isVisible() and p.vazio.geometry().top() < p.grade.geometry().top()
