"""IU.F19 (06/12/2026): a Central de critérios abre sem criar as 353 tabelas de sobrescritas; cada uma nasce quando
é mostrada ou editada, e as que não nasceram entram no resultado com as linhas de origem."""
from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import JanelaCriterios


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    criterios = [Criterio("gama_c", 1.5, "escritório", ""), Criterio("flecha_denominador", 300.0, "edifício", e.id)]
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=criterios)


def test_abre_so_com_a_tabela_mostrada_e_devolve_o_mesmo(qtbot):
    p = _projeto()
    j = JanelaCriterios(p)
    qtbot.addWidget(j)
    assert j.pilha.count() == 1 and len(cr.CATALOGO) > 300          # só a do critério da linha atual
    feitos = [(c.chave, c.valor, c.escopo, c.alvo, c.id) for c in j.criterios()]
    assert feitos == [(c.chave, c.valor, c.escopo, c.alvo, c.id) for c in p.criterios]
    assert j.chaves_alteradas() == set() and not j.barra.botao_aplicar.isEnabled()


def test_tabela_nasce_ao_mostrar_com_as_linhas_de_origem(qtbot):
    p = _projeto()
    j = JanelaCriterios(p)
    qtbot.addWidget(j)
    r = [d.chave for d in cr.CATALOGO].index("flecha_denominador")
    j.lista.selectRow(r)
    t = j.tabelas["flecha_denominador"]
    assert j.pilha.currentWidget() is t and j.pilha.count() == 2
    assert [(x["escopo"], x["alvo"], x["valor"]) for x in t.modelo.linhas] == [("edifício", "Torre A", 300.0)]
    m = t.modelo
    m.setData(m.index(0, 2), "350")
    assert j.chaves_alteradas() == {"flecha_denominador"} and j.barra.botao_aplicar.isEnabled()
