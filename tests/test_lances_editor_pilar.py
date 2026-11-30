"""Lances do pilar no editor de armaduras (pedido do Eng. Rodrigo, 24/11/2026): navegar entre os lances e copiar a
armadura de um lance para outro.

Oráculo (regras do pedido e do caso, sem o código):
- o caso da fatia 2 de pilares (`test_fatia_pilar_2`): P1 50 × 20 com dois lances, «Térreo» de 0 a 3 m e
  «Cobertura» de 3 a 6 m (a mesma seção nos dois);
- no detalhe do pilar a ordenada do desenho é a cota (m): a linha do nível «Térreo» fica em y = 3,00 e a da
  «Cobertura» em y = 6,00 (o nível escrito em cota·100/E cm de papel × E/100 m por cm);
- navegar: do primeiro lance, «Lance acima» mostra o de cima (centro da vista entre 3 e 6 m), outra vez recusa (é o
  último); «Lance abaixo» volta;
- copiar: o arranjo do lance de baixo (o dimensionado para N = 231 kN) vai para o de cima, que passa a ter o mesmo
  arranjo; os grampos do lance de origem vão junto; lances de seções diferentes recusam.
"""
from __future__ import annotations

import copy

import pytest

from estructo.pilares import lances_editor as le


def _docs_do_caso():
    from estructo.aplicacoes import detalhar as dt

    from test_fatia_pilar_2 import caso
    proj, ed = caso()
    docs, _av = dt.gerar(proj, ed, tipos=("pilares",))
    return proj, ed, docs


@pytest.fixture(scope="module")
def caso_docs():
    return _docs_do_caso()


def _linha_do_nivel(doc, nome):
    """A ordenada da linha do nível `nome` (o texto do nome fica logo acima dela)."""
    texto = next(o for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", "") == nome)
    y_txt = texto.anotacao.pontos[0][1]
    ys = [o.primitiva.pontos[0][1] for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Polilinha"
          and len(o.primitiva.pontos) == 2 and abs(o.primitiva.pontos[0][1] - o.primitiva.pontos[1][1]) < 1e-9]
    return min((y for y in ys if y <= y_txt + 1e-9), key=lambda y: y_txt - y)


def test_lances_do_pilar_de_baixo_para_cima_e_na_cota(caso_docs):
    _proj, _ed, docs = caso_docs
    p1 = [d for d in docs if d.tipo == "armadura_pilar" and le.nome_do_pilar(d) == "P1"]
    lista = le.lances_do_pilar(docs, p1[0])
    assert [(la["nivel"], la["base"], la["topo"]) for _d, la in lista] == [("Térreo", 0.0, 3.0),
                                                                           ("Cobertura", 3.0, 6.0)]
    for d_id, la in lista:
        doc = next(d for d in docs if d.id == d_id)
        assert _linha_do_nivel(doc, la["nivel"]) == pytest.approx(la["topo"], abs=1e-9)
    caixa = le.caixa_do_lance(lista[1][1], (-1.0, -2.0, 4.0, 9.0))
    assert caixa[0] == -1.0 and caixa[2] == 4.0 and caixa[1] < 3.0 < 6.0 < caixa[3]


def test_vizinho_e_documento_antigo_sem_a_lista(caso_docs):
    _proj, _ed, docs = caso_docs
    doc = copy.deepcopy(next(d for d in docs if d.tipo == "armadura_pilar" and le.nome_do_pilar(d) == "P1"))
    del doc.aplicacao["lances"]                     # gravado antes de 24/11/2026: pelas barras da seção
    lista = le.lances_do_pilar([], doc)
    assert [la["nivel"] for _d, la in lista] == ["Térreo", "Cobertura"]
    assert le.vizinho(lista, doc.id, None, +1)[1]["nivel"] == "Cobertura"
    assert le.vizinho(lista, doc.id, lista[1][1]["lance"], +1) is None
    assert le.vizinho(lista, doc.id, lista[1][1]["lance"], -1)[1]["nivel"] == "Térreo"


def test_copia_so_entre_secoes_iguais(caso_docs):
    from estructo.modelo import elementos as el
    _proj, ed, _docs = caso_docs
    p = copy.deepcopy(ed.pilares[0])
    a, b = (la.pavimento_id for la in p.lances)
    arr = {"nx": 3, "ny": 2, "bitola": 12.5, "bitola_canto": None}
    p.grampos_editor = {a: {"todas": True}}
    p.secao_editor = {b: [{"tipo": "barras", "pontos": [[0.0, 0.0]], "centro": [0.0, 0.0]}]}
    campos = le.campos_da_copia(p, a, b, arr)
    assert campos["alojamentos"][b] == arr
    assert campos["grampos_editor"] == {a: {"todas": True}, b: {"todas": True}}
    assert campos["secao_editor"] == {}             # a origem não tinha: o destino fica como a origem
    with pytest.raises(ValueError, match="diferentes"):
        le.campos_da_copia(p, a, a, arr)
    p.lances[1] = el.LancePilar(b, b=0.40, h=0.20)
    with pytest.raises(ValueError, match="seções"):
        le.campos_da_copia(p, a, b, arr)


# --- no editor -------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _editor(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_fatia_pilar_2 import caso
    proj, ed = caso()
    janela.definir_projeto(proj)
    janela.dimensionar_pilares(mostrar=False)
    janela.confirmar_detalhar = lambda t: True
    janela.detalhar_elementos(("pilares",))
    p = ed.pilares[0]
    doc = next(d for d in ed.documentos if d.tipo == "armadura_pilar" and le.nome_do_pilar(d) == p.nome)
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    ed_j.show()
    return ed, p, doc, ed_j


def test_navegar_entre_os_lances_no_editor(janela, qtbot):
    _ed, _p, _doc, ed_j = _editor(janela, qtbot)
    for nome in ("lance_anterior", "proximo_lance", "copiar_lance"):
        assert f"editor.{nome}" in ed_j.ribbon.botoes
    assert ed_j.navegar_lance(+1)
    assert ed_j.mensagem.text() == "Lance até Cobertura (2 de 2)"
    assert 3.0 < ed_j.vista._centro()[1] < 6.0
    assert not ed_j.navegar_lance(+1) and "último" in ed_j.mensagem.text()
    assert ed_j.navegar_lance(-1)
    assert ed_j.mensagem.text() == "Lance até Térreo (1 de 2)"
    assert 0.0 < ed_j.vista._centro()[1] < 3.0


def test_copiar_lance_no_editor(janela, qtbot):
    ed, p, _doc, ed_j = _editor(janela, qtbot)
    lances = janela.lances_do_pilar(ed, p)
    (baixo, _rb, arr_b), (cima, _rc, _arr_c) = lances
    p.grampos_editor = {baixo: {"todas": True}}
    escolhas = iter([baixo, cima])
    ed_j.perguntar_lance_grampo = lambda itens, titulo="": next(escolhas)
    assert ed_j.copiar_lance()
    pid, destino, campos = ed_j.copiar_lance_pedido
    assert (pid, destino) == (p.id, cima)
    assert janela.aplicar_copia_de_lance(ed, *ed_j.copiar_lance_pedido)
    from estructo.pilares import alojamento as al
    assert p.alojamentos == {cima: al.como_dict(arr_b)}
    assert p.grampos_editor == {baixo: {"todas": True}, cima: {"todas": True}}
    assert janela.lance_processado(ed, p, cima).resultado.escolha.arranjo == arr_b
