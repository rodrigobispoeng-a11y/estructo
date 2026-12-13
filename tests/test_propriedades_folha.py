"""Propriedades da folha no painel Propriedades (pedido do Eng. Rodrigo, 14/11/2026): com a aba da folha à frente e
nenhuma vista escolhida, o painel mostra formato, carimbo, pavimento, pavimento de referência e elementos detalhados;
embaixo, a marcação vermelha de «Atualizar detalhamento». Oráculo: os valores montados à mão a partir da folha de teste
(A1 = 841 × 594 mm; folha 1 de 1; o S1 inserido a 1:50, do pavimento do térreo)."""
from __future__ import annotations

from estructo.desenho import folha as fl
from estructo.desenho.propriedades_folha import EDIFICIO, propriedades_da_folha
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from estructo.modelo.emissao import Folha
from tests.test_folha_p7a import _doc


def _projeto():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Residencial Aurora", autores=["R. Bispo"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    s1 = _doc("S1")
    s1.pavimento_id = ed.pavimentos[0].id
    ed.documentos.append(s1)
    return projeto, ed, ed.folhas[0], s1


def test_propriedades_montadas_da_folha():
    projeto, ed, folha, s1 = _projeto()
    p = propriedades_da_folha(projeto, ed, folha)
    grupos = dict(p.grupos)
    assert dict(grupos["Folha"]) == {"Formato": "A1 (841 × 594 mm)", "Conteúdo": "Armação de fundações",
                                     "Pavimento": EDIFICIO, "Pavimento de referência": "—", "Status": em.EM_EDICAO}
    carimbo = dict(grupos["Carimbo"])
    assert (carimbo["Obra"], carimbo["Responsáveis"], carimbo["Folha"], carimbo["Revisão"]) == (
        "Residencial Aurora", "R. Bispo", "1/1", "—")
    assert p.elementos == [] and not p.pendente
    hist = cm.Historico(projeto)
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    p = propriedades_da_folha(projeto, ed, folha)
    assert p.elementos == [("S1", 50)]
    assert dict(dict(p.grupos)["Folha"])["Pavimento de referência"] == ed.pavimentos[0].nome
    em.emitir(folha, "14/11/2026")
    em.registrar_alteracao(folha, em.DETALHAMENTO, "armadura_fundacao", "S1")
    p = propriedades_da_folha(projeto, ed, folha)
    assert p.pendente and p.aviso.startswith("● Atualizar detalhamento: a folha R00")
    assert "Alterado detalhamento da fundação S1" in p.aviso
    assert dict(dict(p.grupos)["Folha"])["Status"] == "Atualizar detalhamento"


def test_painel_propriedades_na_janela_e_marcacao_embaixo(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, ed, folha, s1 = _projeto()
    j.definir_projeto(projeto)
    aba = j.abrir_folha(ed.id, folha.id)
    painel = aba.propriedades
    assert j.inspector.painel_externo is painel and j.inspector.conteudo_da_rolagem() is painel
    assert j.inspector.titulo.text() == "Folha Fundações" and j.inspector.barra.isHidden()
    assert painel.textos["Formato"] == "A1 (841 × 594 mm)" and painel.sinal.isHidden()
    assert aba.inserir_documento()                    # a vista nova fica selecionada: o painel mostra a vista
    assert j.inspector.painel_externo is None and "S1" in j.inspector.titulo.text()
    aba.vista.selecionar_vista("")
    assert j.inspector.painel_externo is painel and painel.elementos == ["S1"]
    em.emitir(folha, "14/11/2026")
    assert j._executar_dominio(cm.alterar(ed, s1.id, objetos=list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]))
    j.propriedades_da_folha(aba)
    assert not painel.sinal.isHidden() and "Alterado detalhamento da fundação S1" in painel.sinal_texto.text()
    coluna = j.inspector.layout()                     # a marcação vermelha fica fixa embaixo, fora da rolagem
    assert coluna.indexOf(painel.sinal) == coluna.indexOf(j.inspector.barra) - 1 and painel.sinal.isVisibleTo(j)
    j.abas_centrais.setCurrentIndex(0)                # fora da folha o painel sai, sem ser apagado
    assert j.inspector.painel_externo is None and painel.textos and painel.sinal.parent() is painel
    assert coluna.indexOf(painel.sinal) < 0 and not painel.sinal.isHidden()
    j.abas_centrais.setCurrentWidget(aba)
    assert j.inspector.conteudo_da_rolagem() is painel
