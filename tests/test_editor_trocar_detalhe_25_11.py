"""Lista dos detalhes da pasta no editor de armaduras, com ▲/▼ (pedido do Eng. Rodrigo, 24/11/2026 22h47 Cuiabá).

«Um botão (lista suspensa) com os detalhes de elementos disponíveis naquela pasta (lista de vigas, se estiver na pasta
vigas de um pavimento) e um botão para mover para cima ou para baixo na lista (igual o de alternar pavimentos) [...]
vai alternar o detalhe em edição; se modificações tiverem sido feitas, caixa de diálogo perguntando se quer salvar.»

Oráculo: viga calculada de `test_juntar_ferros` (detalhe V1) mais uma cópia «V2» e uma «V10» na mesma pasta do mesmo
pavimento, e um detalhe de pilar (outra pasta). A lista mostra V1, V2, V10 (ordem natural), sem o pilar; ▼ vai a V2,
▲ volta a V1; no fim da lista ▼ não troca. Com um objeto apagado: «Cancelar» fica em V1 com a edição; «Não» troca sem
gravar; «Sim» grava (gancho chamado uma vez) e troca.
"""
from __future__ import annotations

import copy

import pytest


@pytest.fixture
def editor(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal

    from test_juntar_ferros import caso
    proj, ed, _ter, _v = caso(q=20.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j.detalhar_elementos(("vigas",))
    v1 = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    for nome, ident in (("V10", "doc-v10"), ("V2", "doc-v2")):
        outra = copy.deepcopy(v1)
        outra.id, outra.nome = ident, nome
        ed.documentos.append(outra)
    pilar = copy.deepcopy(v1)
    pilar.id, pilar.nome, pilar.tipo = "doc-p1", "P1", "armadura_pilar"
    ed.documentos.append(pilar)
    janela = JanelaDocumentoProjeto(v1, None, projeto=proj, edificio=ed)
    qtbot.addWidget(janela)
    return janela, v1


def _itens(combo):
    return [combo.itemText(k) for k in range(combo.count())]


def test_lista_da_pasta_e_setas(editor):
    j, v1 = editor
    assert j.seletor_detalhe is not None
    assert _itens(j.seletor_detalhe) == [v1.nome, "V2", "V10"] and j.seletor_detalhe.currentData() == v1.id
    assert set(j.botoes_detalhe) == {-1, 1}
    j.botoes_detalhe[1].click()                                   # ▼
    assert j.original.id == "doc-v2" and j.seletor_detalhe.currentText() == "V2"
    assert j.vista.doc.id == "doc-v2"
    j.botoes_detalhe[-1].click()                                  # ▲
    assert j.original.id == v1.id
    assert not j.navegar_detalhe(-1) and "primeiro" in j.mensagem.text()
    assert j.trocar_detalhe("doc-v10") and not j.navegar_detalhe(1) and j.original.id == "doc-v10"


def test_com_edicao_pergunta_se_salva(editor):
    j, v1 = editor
    gravados, respostas = [], []
    j.gravar_para_trocar = lambda janela: gravados.append(janela.original.id) or True
    ferro = next(o for o in j.vista.doc.objetos if o.ferro is not None)
    n = len(j.vista.doc.objetos)
    j.vista.doc.objetos.remove(ferro)
    assert j.alterado()

    j.perguntar_salvar_alteracoes = lambda nome: respostas.append(nome) or None      # Cancelar
    assert not j.navegar_detalhe(1)
    assert j.original.id == v1.id and j.alterado() and j.seletor_detalhe.currentData() == v1.id
    assert respostas == [v1.nome] and gravados == []

    j.perguntar_salvar_alteracoes = lambda nome: "sim"
    assert j.navegar_detalhe(1) and gravados == [v1.id] and j.original.id == "doc-v2"
    assert not j.alterado() and len(j.vista.doc.objetos) == n     # V2 entra inteira

    j.vista.doc.objetos.pop()
    j.perguntar_salvar_alteracoes = lambda nome: "nao"
    assert j.navegar_detalhe(-1) and gravados == [v1.id] and j.original.id == v1.id


def test_sem_outro_detalhe_na_pasta_nao_mostra_a_lista(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_editor_capturas_ordem_25_11 import _doc
    j = JanelaDocumentoProjeto(_doc(), None)
    qtbot.addWidget(j)
    assert j.seletor_detalhe is None
