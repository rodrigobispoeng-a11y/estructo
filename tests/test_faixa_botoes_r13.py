"""R.13 (24/12/2026): faixa de botões enxuta. As larguras e as contagens vêm do levantamento do edifício-exemplo
(`tools/bench/faixa_botoes.py`): antes, em 1366 px, a aba Modelo virava seis menus com 376 px sobrando."""
import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ETAPAS, Ribbon, _Grupo


def _grupos(r):
    return [g for g in r.currentWidget().findChildren(_Grupo) if not g.isHidden()]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


@pytest.mark.parametrize("largura", [700, 1100, 1366, 1920])
def test_nenhum_grupo_encolhido_com_espaco_sobrando(qtbot, largura):
    r = Ribbon()
    qtbot.addWidget(r)
    r.resize(largura, r.height())
    r.show()
    for e in ETAPAS:
        r.mostrar_etapa(e.numero)
        for k in range(r.count()):
            r.setCurrentIndex(k)                 # 1ª visita à aba, sem esperar outro ciclo de layout
            sobra = largura - r.currentWidget().sizeHint().width()
            for g in _grupos(r):
                inteiro, compacto, recolhido = g.larguras()
                if g.recolhido:
                    assert compacto - recolhido > sobra, (e.nome, r.tabText(k), g.objectName(), sobra)
                elif g.compacto:
                    assert inteiro - compacto > sobra, (e.nome, r.tabText(k), g.objectName(), sobra)


def test_menu_so_depois_de_todos_so_no_icone(qtbot):
    r = Ribbon()
    qtbot.addWidget(r)
    r.resize(1920, r.height())
    r.show()
    r.mostrar_etapa(2)
    inteiros, compactos = (sum(g.larguras()[k] for g in _grupos(r)) for k in (0, 1))
    r.ajustar_grupos((inteiros + compactos) // 2)
    assert any(g.compacto for g in _grupos(r)) and not any(g.recolhido for g in _grupos(r))
    g = next(g for g in _grupos(r) if g.compacto)
    assert all(b.toolTip() for b in g.botoes.values())          # sem o nome à vista, a dica diz qual é
    r.ajustar_grupos(2 * inteiros)                              # largura de sobra, por mais botões que a faixa ganhe
    assert not any(g.compacto or g.recolhido for g in _grupos(r))


def test_toda_etapa_abre_numa_aba_com_comando_pronto(janela):
    """Só a Protensão (casca até o G13) não tem nenhum comando pronto."""
    r = janela.ribbon
    sem = []
    for e in ETAPAS:
        janela.trocar_etapa(e.numero)
        if not any(r.implementado(i.id) for g in e.abas[0].grupos for i in g.itens):
            sem.append(e.nome)
    assert sem == ["Protensão"]
    janela.trocar_etapa(5)
    dicas = {r.tabText(i): r.tabToolTip(i) for i in range(r.count())}
    assert "em construção" in dicas["Lajes"] and "em construção" in dicas["Outros"]
    assert dicas["Vigas"] == dicas["Ver"] == ""


def _projeto(n_edificios=1):
    return Projeto(obra=Obra("Faixa"), edificios=[
        Edificio(nome=f"Torre {k}", pavimentos=[Pavimento("Térreo", 0.0), Pavimento("Tipo", 3.0)])
        for k in range(n_edificios)])


def test_um_so_seletor_de_pavimento_a_vista(janela, qtbot):
    janela.definir_projeto(_projeto())
    topo = janela.barra_topo.pavimento
    janela.abas_centrais.setCurrentIndex(0)
    assert topo.isVisible()
    ed = janela.projeto.edificios[0]
    janela.abrir_modelador(("pavimento", ed.id, ed.pavimentos[0].id))
    qtbot.waitUntil(lambda: not topo.isVisible())
    da_planta = janela._seletor_a_vista
    assert da_planta.objectName() == "pavimentoModelador" and da_planta.isVisible()
    janela.registro.executar("modelo.pavimento_acima")           # o do topo, escondido, segue sendo o que manda
    assert topo.currentData() == da_planta.currentData() == ed.pavimentos[1].id
    janela.abas_centrais.setCurrentIndex(0)
    assert topo.isVisible() and janela._seletor_a_vista is topo


def test_com_dois_edificios_o_seletor_do_topo_fica(janela, qtbot):
    janela.definir_projeto(_projeto(2))
    ed = janela.projeto.edificios[0]
    janela.abrir_modelador(("pavimento", ed.id, ed.pavimentos[0].id))
    qtbot.wait(20)
    assert janela.barra_topo.pavimento.isVisible() and janela.barra_topo.pavimento.count() == 4
