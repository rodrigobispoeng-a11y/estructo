"""P.7k (DOC-18): folha vazia, puxar os detalhes por pavimento e categoria, tabela geral de aço e salvar como
«aguardando emissão».

Oráculo à mão, no edifício de teste (pavimentos de cima para baixo: Cobertura, Tipo, Térreo, Fundação):
- puxar tudo dá a ordem Tipo (lajes L1, PU1; vigas V2, V10), Térreo (V1), Fundação (S1) e, no fim, o sem pavimento (X);
- os documentos de teste têm 2 × 1 m a 1:50 = 40 × 20 mm de papel; com 20 mm de espaçamento horizontal, o primeiro
  entra em (35, 554) mm (P.7a) e os seguintes 60 mm à direita: V2 em (35, 554) e V10 em (95, 554).
"""
from __future__ import annotations

import pytest

from estructo.desenho import arvore_detalhes as ad
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_detalhes_arvore_p7i import _com_detalhes, _pav


def _com_folha():
    projeto, e, s1 = _com_detalhes()
    e.folhas.append(em.Folha("Vigas do Tipo", "Armação de vigas", "A1", _pav(e, "Tipo").id))
    return projeto, e, e.folhas[0]


def test_detalhes_para_puxar_por_pavimento_e_categoria():
    projeto, e, folha = _com_folha()
    nomes = lambda *a, **k: [d.nome for d in ad.detalhes_para_puxar(e, *a, **k)]   # noqa: E731
    assert nomes() == ["L1", "PU1", "V2", "V10", "V1", "S1", "X"]
    tipo = _pav(e, "Tipo").id
    assert nomes(tipo, "vigas") == ["V2", "V10"]
    assert nomes(tipo) == ["L1", "PU1", "V2", "V10"]
    assert nomes(ad.TODOS, "vigas") == ["V2", "V10", "V1", "X"]
    assert nomes("") == ["X"]


def test_puxar_coloca_na_ordem_e_some_da_lista():
    projeto, e, folha = _com_folha()
    hist = cm.Historico(projeto)
    tipo = _pav(e, "Tipo").id
    ids = [d.documento_id for d in ad.detalhes_para_puxar(e, tipo, "vigas")][::-1]    # pedidos fora de ordem
    r = ad.puxar(e, folha.id, ids)
    hist.executar(r.diferenca)
    nomes = {d.id: d.nome for d in e.documentos}
    assert [(nomes[v.documento_id], v.posicao) for v in e.vistas_folha] == [
        ("V2", pytest.approx((35.0, 554.0))), ("V10", pytest.approx((95.0, 554.0)))]
    assert ad.detalhes_para_puxar(e, tipo, "vigas") == []                          # já estão na folha
    assert [d.nome for d in ad.detalhes_para_puxar(e, tipo, "vigas", so_livres=False)] == ["V2", "V10"]
    hist.desfazer()
    assert e.vistas_folha == []                                                    # uma diferença só


def test_salvar_folha_aguardando_emissao():
    f = em.Folha("F", "Armação de vigas")
    assert em.salvar_folha(f) and f.status == em.AGUARDANDO
    assert not em.salvar_folha(f)                                  # já aguarda
    em.emitir(f, "14/11/2026")
    assert not em.salvar_folha(f) and f.status == em.EMITIDA       # a emitida segue a revisão


def test_aba_puxa_salva_e_desfaz(qtbot):
    from estructo_ui.folha.vista_folha import DialogoPuxarDetalhes
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e, folha = _com_folha()
    j.definir_projeto(projeto)
    aba = j.abrir_folha(e.id, folha.id)
    assert not aba.salvar_folha() and "vazia" in aba.avisos.text()
    dialogo = DialogoPuxarDetalhes(e, folha.pavimento_id)
    qtbot.addWidget(dialogo)
    assert dialogo.pavimento.currentData() == folha.pavimento_id
    dialogo.categoria.setCurrentIndex(dialogo.categoria.findData("vigas"))
    assert [dialogo.lista.item(k).text().split()[0] for k in range(dialogo.lista.count())] == ["V2", "V10"]
    dialogo.lista.item(1).setCheckState(dialogo.lista.item(1).checkState().Unchecked)
    escolhidos = dialogo.escolhidos()
    assert aba.puxar_detalhes(escolhidos) and len(e.vistas_folha) == 1
    assert aba.salvar_folha() and e.folhas[0].status == em.AGUARDANDO and "aguardando" in aba.avisos.text()
    assert not aba.salvar_folha()
    j.pilha_configuracoes.undo()                  # como a lista de emissão grava (configuração)
    assert e.folhas[0].status == em.EM_EDICAO
    j.pilha_desfazer.undo()
    assert e.vistas_folha == []
