"""P.7g: «atualizar detalhamento» e revisão automática (DOC-20, DOC-21; pedidos de 07/11 e 13/11/2026).

Oráculos escritos à mão a partir do pedido: a descrição do exemplo do Eng. Rodrigo («Alterado detalhamento das vigas
V101, V110 e V115»), a primeira linha «Emissão inicial da prancha», e o estado de cada folha depois de cada ação.
"""
from __future__ import annotations

import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.emissao import AGUARDANDO, ATUALIZAR, EMITIDA, Folha, RevisaoFolha
from tests.test_folha_p7a import _doc, _projeto


def test_descricao_do_pedido():
    d = em.DETALHAMENTO
    assert em.descricao_das_alteracoes([[d, "armadura_viga", "V115"], [d, "armadura_viga", "V101"],
                                        [d, "armadura_viga", "V110"]]) == "Alterado detalhamento das vigas V101, V110 e V115"
    assert em.descricao_das_alteracoes([[d, "armadura_pilar", "P3"]]) == "Alterado detalhamento do pilar P3"
    assert em.descricao_das_alteracoes([[em.FORMA, "Viga", "V2"], [em.FORMA, "Viga", "V10"], [em.FORMA, "Laje", "L1"],
                                        [em.ANOTACAO, "DesenhoPlanta", ""], [em.DISPOSICAO, "VistaFolha", ""]]) == (
        "Alterada a fôrma das vigas V2 e V10; Alterada a fôrma da laje L1; Alteradas as anotações da planta; "
        "Alterada a disposição dos detalhes na folha")
    assert em.descricao_das_alteracoes([[d, "armadura_fundacao", "S1"], [d, "armadura_fundacao", "S1"]]) == (
        "Alterado detalhamento da fundação S1")
    assert em.descricao_das_alteracoes([]) == ""


def test_ciclo_emitir_alterar_atualizar_emitir():
    f = Folha("Armação — V1", "Armação de vigas")
    assert not em.registrar_alteracao(f, em.DETALHAMENTO, "armadura_viga", "V1")      # nunca emitida: nada a revisar
    assert f.status == em.EM_EDICAO and f.alteracoes == []
    em.emitir(f, "14/11/2026")
    assert f.revisoes == [RevisaoFolha(0, "14/11/2026", "Emissão inicial da prancha", True)] and f.status == EMITIDA
    with pytest.raises(ValueError):
        em.atualizar_detalhamento(f, "15/11/2026")                                      # emitida em dia
    for nome in ("V115", "V101", "V110", "V101"):
        assert em.registrar_alteracao(f, em.DETALHAMENTO, "armadura_viga", nome)
    assert f.status == ATUALIZAR and len(f.alteracoes) == 3
    r = em.atualizar_detalhamento(f, "15/11/2026")
    assert r == RevisaoFolha(1, "15/11/2026", "Alterado detalhamento das vigas V101, V110 e V115", False,
                             ["V101", "V110", "V115"])                  # P.7p: os elementos, para a nuvem
    assert (f.status, f.revisao, f.alteracoes) == (AGUARDANDO, 1, [])
    assert em.validar_folha(f) == []
    em.emitir(f, "16/11/2026")                                                          # emite a pendente, sem subir
    assert (f.status, f.revisao, f.data_emissao) == (EMITIDA, 1, "16/11/2026")
    assert [(x.rotulo, x.data, x.emitida) for x in f.revisoes] == [("R00", "14/11/2026", True), ("R01", "16/11/2026", True)]
    em.registrar_alteracao(f, em.FORMA, "Pilar", "P3")
    em.emitir(f, "17/11/2026")                                                          # emitir direto também descreve
    assert f.revisoes[-1] == RevisaoFolha(2, "17/11/2026", "Alterada a fôrma do pilar P3", True, ["P3"])
    f.revisoes[1].numero = 5
    assert any("fora de ordem" in e for e in em.validar_folha(f))


def test_folha_emitida_antes_do_historico_continua_valida():
    f = Folha("Formas", status=EMITIDA, revisao=0, data_emissao="10/11/2026")         # arquivo de antes da P.7g
    assert em.validar_folha(f) == []
    em.registrar_alteracao(f, em.FORMA, "Viga", "V1")
    em.atualizar_detalhamento(f, "14/11/2026")
    assert em.validar_folha(f) == [] and [r.rotulo for r in f.revisoes] == ["R01"]


def _com_folhas_emitidas():
    projeto, ed, folha, hist = _projeto()
    outra = Folha("Outra", "Armação de fundações", "A1")
    ed.folhas.append(outra)
    s1, s2 = _doc("S1"), _doc("S2")
    for d in (s1, s2):
        hist.executar(fl.documento_no_projeto(ed, d))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    hist.executar(fl.inserir_vista(ed, outra.id, s2.id))
    for f in ed.folhas:
        em.emitir(f, "14/11/2026")
    return projeto, ed, folha, outra, hist, s1


def test_detalhe_alterado_marca_so_a_folha_que_o_mostra():
    projeto, ed, folha, outra, hist, s1 = _com_folhas_emitidas()
    objetos = list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]
    hist.executar(cm.alterar(ed, s1.id, objetos=objetos))
    inv = hist.invalidacoes[-1]
    assert inv.folhas_para_atualizar == (folha.id,) and inv.plantas == ()
    assert (folha.status, outra.status) == (ATUALIZAR, EMITIDA)
    assert folha.alteracoes == [[em.DETALHAMENTO, "armadura_fundacao", "S1"]]
    hist.executar(fl.mover_vista(ed, ed.vistas_folha[0].id, 10.0, 0.0))
    assert folha.alteracoes[-1] == [em.DISPOSICAO, "VistaFolha", ""]
    r = em.atualizar_detalhamento(folha, "15/11/2026")
    assert r.descricao == "Alterado detalhamento da fundação S1; Alterada a disposição dos detalhes na folha"
    dados = cb.dados_do_carimbo(projeto, ed, folha)
    assert dados["revisoes"] == [("R00", "14/11/2026", "Emissão inicial da prancha"), ("R01", "15/11/2026", r.descricao)]
    assert dados["revisao"] == "R01"


def test_modelador_marca_so_as_folhas_que_dependem_da_planta():
    """D-345 (Eng. Rodrigo, 14/11/2026: «marcar todas as folhas em que houve alteração»): a viga do Tipo muda a folha de
    fôrmas do Tipo e a de fôrmas do edifício; a de fôrmas do Térreo e a de armação ficam emitidas (a de armação muda
    quando o redimensionamento refaz o detalhe dela)."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _modelo
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    formas_tipo = Folha("Formas — Tipo", pavimento_id=tipo.id)
    formas_terreo = Folha("Formas — Térreo", pavimento_id=terreo.id)
    geral = Folha("Formas — edifício")
    armacao = Folha("Armação — V1", "Armação de vigas", pavimento_id=tipo.id)
    ed.folhas += [formas_tipo, formas_terreo, geral, armacao]
    for f in ed.folhas:
        em.emitir(f, "14/11/2026")
    hist = cm.Historico(projeto)
    viga = tipo.vigas[0]
    hist.executar(cm.alterar(ed, viga.id, h=viga.h + 0.1))
    assert [f.status for f in ed.folhas] == [ATUALIZAR, EMITIDA, ATUALIZAR, EMITIDA]
    assert hist.invalidacoes[-1].folhas_para_atualizar == (formas_tipo.id, geral.id)
    assert formas_tipo.alteracoes == [[em.FORMA, "Viga", viga.nome]]
    assert em.descricao_das_alteracoes(formas_tipo.alteracoes) == f"Alterada a fôrma da viga {viga.nome}"


def test_historico_vai_e_volta_do_arquivo():
    projeto, ed, folha, outra, hist, s1 = _com_folhas_emitidas()
    em.registrar_alteracao(folha, em.DETALHAMENTO, "armadura_fundacao", "S1")
    em.registrar_alteracao(outra, em.FORMA, "Viga", "V1")
    em.atualizar_detalhamento(outra, "15/11/2026")
    volta = de_dicionario(para_dicionario(projeto))
    assert volta.edificios[0].folhas == ed.folhas
    assert isinstance(volta.edificios[0].folhas[1].revisoes[-1], RevisaoFolha)


# --- tela ----------------------------------------------------------------------------------------------------------
def test_aba_mostra_o_sinal_vermelho_e_atualiza(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, folha, outra, hist, s1 = _com_folhas_emitidas()

    def executar(dif):
        hist.executar(dif)
        return True
    aba = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(aba)
    aba.show()
    assert aba.sinal.isHidden()                                              # emitida em dia: sem sinal
    assert not aba.atualizar_detalhamento(confirmar=False)
    hist.executar(cm.alterar(ed, s1.id, objetos=list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]))
    aba._atualizar()
    assert not aba.sinal.isHidden() and "Atualizar detalhamento" in aba.sinal_texto.text()
    assert "Alterado detalhamento da fundação S1" in aba.sinal_texto.text()
    assert aba.atualizar_detalhamento("15/11/2026", confirmar=False)
    assert aba.sinal.isHidden() and folha.status == AGUARDANDO and folha.revisoes[-1].rotulo == "R01"


def test_lista_de_emissao_em_vermelho_e_botao_atualizar(qtbot):
    from estructo_ui.janelas.emissao import COLUNAS, VERMELHO, JanelaListaEmissao
    projeto, ed, folha, outra, hist, s1 = _com_folhas_emitidas()
    em.registrar_alteracao(folha, em.DETALHAMENTO, "armadura_fundacao", "S1")
    j = JanelaListaEmissao(projeto, ed)
    qtbot.addWidget(j)
    col_folha, col_status = COLUNAS.index("Folha"), COLUNAS.index("Status")   # 07/12/2026: Nº e código na frente
    linhas = {j.tabela.item(r, col_folha).text(): r for r in range(j.tabela.rowCount())}
    item = j.tabela.item(linhas[folha.titulo], col_status)
    assert item.text() == "● Atualizar detalhamento" and item.foreground().color().name().upper() == VERMELHO
    assert item.toolTip() == "Alterado detalhamento da fundação S1"
    assert j.tabela.item(linhas[outra.titulo], col_status).text() == EMITIDA
    j.tabela.selectRow(linhas[outra.titulo])
    assert not j.botao_atualizar.isEnabled()
    j.tabela.selectRow(linhas[folha.titulo])
    assert j.botao_atualizar.isEnabled()
    j.atualizar_escolhidas("15/11/2026")
    nova = next(f for f in j.folhas if f.id == folha.id)
    assert (nova.status, nova.revisoes[-1].descricao) == (AGUARDANDO, "Alterado detalhamento da fundação S1")
    assert folha.status == ATUALIZAR                                         # a janela só grava no OK


def test_janela_principal_grava_a_revisao_e_o_desfazer_volta(qtbot):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    s1 = _doc("S1")
    ed.documentos.append(s1)
    j.definir_projeto(projeto)
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    assert aba.inserir_documento()
    em.emitir(ed.folhas[0], "14/11/2026")
    assert j._executar_dominio(cm.alterar(ed, s1.id, objetos=list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]))
    aba._atualizar()
    assert not aba.sinal.isHidden()
    assert aba.atualizar_detalhamento("15/11/2026", confirmar=False)
    folha = ed.folhas[0]
    assert (folha.status, folha.revisao, folha.revisoes[-1].descricao) == (
        AGUARDANDO, 1, "Alterado detalhamento da fundação S1")
    assert aba.sinal.isHidden()
