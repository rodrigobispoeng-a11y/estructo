"""Central de critérios por elemento e comparação de um edifício com o padrão (pedidos de 08/11/2026)."""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto


def test_categorias_pedidas_existem_e_cobrem_o_catalogo():
    for nome in ("Vigas", "Pilares", "Lajes", "Formas", "Desenho", "Plotagem", "Armações"):
        assert nome in cr.CATEGORIAS
    # todo critério aparece em pelo menos uma categoria conhecida
    assert all(d.elementos and set(d.elementos) <= set(cr.CATEGORIAS) for d in cr.CATALOGO)


def test_criterio_aparece_em_cada_elemento_que_afeta():
    """C2 (revisão do código, 10/12/2026): a regra, não uma lista copiada à mão. Antes o teste guardava a lista inteira
    de Pilares e Análise; todo PR que criava um critério editava as mesmas linhas e dois PRs na fila sempre colidiam.

    Regra: cada categoria mostra exatamente os critérios do catálogo que a declaram, na ordem do catálogo e sem repetir.
    Âncoras pela própria definição: γc e γs ponderam concreto e aço das vigas e dos pilares (NBR 6118, 12.4.1); a
    redução de rigidez dos pilares (15.7.3) é da análise global e do pilar; γf e os ψ são da análise (11.7)."""
    for cat in cr.CATEGORIAS:
        chaves = cr.da_categoria(cat)
        assert chaves == [d.chave for d in cr.CATALOGO if cat in d.elementos]
        assert len(chaves) == len(set(chaves))
    assert len({d.chave for d in cr.CATALOGO}) == len(cr.CATALOGO)       # chave única no catálogo
    for chave in ("gama_c", "gama_s"):
        assert chave in cr.da_categoria("Vigas") and chave in cr.da_categoria("Pilares")
    assert "inercia_pilares" in cr.da_categoria("Pilares") and "inercia_pilares" in cr.da_categoria("Análise")
    assert {"gama_f", "psi0_variavel", "psi1_variavel", "psi2_variavel"} <= set(cr.da_categoria("Análise"))
    assert cr.da_categoria("Plotagem") == []
    with pytest.raises(ValueError):
        cr.da_categoria("Escadas inexistentes")


def test_comparar_edificio_com_padrao():
    a, b = Edificio("Torre A"), Edificio("Torre B")
    sobrescritas = [Criterio("gama_c", 1.5, "escritório"), Criterio("gama_c", 1.4, "edifício", a.id),
                    Criterio("flecha_denominador", 350.0, "edifício", a.id)]
    # Torre A: γc volta ao padrão (1,4) pela sobrescrita do edifício; flecha L/350 difere do padrão L/250
    assert cr.comparar_com_padrao(sobrescritas, "NBR 6118:2023", a.id) == {"flecha_denominador": (250.0, 350.0)}
    # Torre B: herda o escritório, γc 1,5 contra o padrão 1,4
    assert cr.comparar_com_padrao(sobrescritas, "NBR 6118:2023", b.id) == {"gama_c": (1.4, 1.5)}


# --- janela -----------------------------------------------------------------------------
from estructo_ui.janelas.criterios import JanelaCriterios  # noqa: E402


def _janela(qtbot, projeto):
    j = JanelaCriterios(projeto)
    qtbot.addWidget(j)
    j.show()
    return j


def _projeto_dois_edificios():
    a, b = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)]), Edificio("Torre B")
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[a, b],
                   criterios=[Criterio("gama_c", 1.5, "edifício", a.id)])


def test_arvore_separa_por_elemento(qtbot):
    j = _janela(qtbot, _projeto_dois_edificios())
    textos = [j.itens_categoria[c].text(0) for c in cr.CATEGORIAS]
    # C2: a contagem vem do catálogo (antes «Vigas (81)», «Pilares (84)» escritos à mão)
    for cat, texto in zip(cr.CATEGORIAS, textos):
        n = len(cr.da_categoria(cat))
        assert texto == (f"{cat} ({n})" if n else f"{cat} (vazio)")
    assert "Plotagem (vazio)" in textos
    j.mostrar_categoria("Pilares")
    assert j.visiveis() == cr.da_categoria("Pilares")                  # a árvore mostra a lista da categoria
    assert j.chave_atual() in j.visiveis()
    j.mostrar_categoria("Plotagem")
    assert j.visiveis() == [] and "ainda sem critérios" in j.grupo_sobrescritas.title()
    j.mostrar_categoria("Todos os critérios")
    assert len(j.visiveis()) == len(cr.CATALOGO)


def test_mais_edificio_compara_lado_a_lado_com_o_padrao(qtbot):
    projeto = _projeto_dois_edificios()
    a, b = projeto.edificios
    j = _janela(qtbot, projeto)
    assert j.lista.columnCount() == 7
    j.comparar_edificio(a.id)
    j.comparar_edificio(b.id)
    assert j.colunas()[2:5] == ["Padrão", "Edifício: Torre A", "Edifício: Torre B"]
    r = [d.chave for d in cr.CATALOGO].index("gama_c")
    linha = [j.lista.item(r, k).text() for k in range(j.lista.columnCount())]
    # oráculo: padrão 1,4; Torre A sobrescreveu 1,5; Torre B segue o padrão
    assert linha[2:5] == ["1,400", "1,500", "1,400"]
    assert j.lista.item(r, 3).font().bold() and not j.lista.item(r, 4).font().bold()
    assert "Torre A: 1 critério(s) diferente(s)" in j.resumo_comparacao.text()
    assert "Torre B: igual ao padrão" in j.resumo_comparacao.text()
    # sobrescrita feita na janela aparece na comparação antes de aplicar
    j.lista.selectRow(r)
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(1, 0), "edifício")
    m.setData(m.index(1, 1), "Torre B")
    m.setData(m.index(1, 2), "1,6")
    assert j.lista.item(r, 4).text() == "1,600"
    j.tirar_da_comparacao(a.id)
    assert j.colunas()[3] == "Edifício: Torre B" and j.lista.columnCount() == 8
