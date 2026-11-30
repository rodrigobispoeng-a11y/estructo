"""M.4a: a IA lista detalhes e folhas e pede o «Detalhar elementos» (D-871).

Sem conta nova: o oráculo é o próprio `aplicacoes.detalhar.detalhar` chamado sozinho com os processamentos das
frentes (pilares e sapatas), conferido detalhe a detalhe (nomes e desenho) contra o que a IA pôs no projeto.
"""
from __future__ import annotations

import pytest
from test_andamento_global import _caso

from estructo.aplicacoes import detalhar as dt
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import comandos as cmd
from tests.test_mcp_m2a import _rodar

TIPOS = ["pilares", "sapatas"]


def _sessao(proj, nivel=ss.NIVEL_EXECUCAO):
    h = cmd.Historico(proj)
    return ss.Sessao(proj, nivel=nivel, historico=h, cliente="Claude"), h


def test_detalhar_com_o_processamento_da_sessao_igual_ao_do_botao():
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    proj, ed = _caso()
    oraculo = dt.detalhar(proj, ed, tuple(TIPOS), pilares=pp.processar(proj, ed), sapatas=ps.processar(proj, ed))
    esperados = {e.objeto.nome: e.objeto for e in oraculo.diferenca.criados}
    sessao, h = _sessao(proj)
    servidor = criar_servidor(sessao)
    (_p, e1), (r, e2), (lista, e3) = _rodar(servidor, ("processar", {}), ("detalhar_elementos", {"tipos": TIPOS}),
                                           ("listar_detalhes", {}))
    assert not (e1 or e2 or e3), (r, lista)
    assert r["resultado"] == ss.EXECUTADA
    itens = lista["itens"]
    assert {d["nome"] for d in itens} == set(esperados) and len(itens) == len(esperados) > 0
    assert all(d["verificacao"] == "Gerada" and not d["desatualizado"] for d in itens)
    for doc in ed.documentos:                                   # o mesmo desenho do Detalhar com o Dimensionar
        assert dt.mesmo_desenho(doc, esperados[doc.nome])
    h.desfazer()                                                # um desfazer tira todos
    assert ed.documentos == []


def test_proposta_e_detalhe_de_folha_emitida_nao_refeito(monkeypatch):
    proj, ed = _caso()
    sessao, h = _sessao(proj)
    servidor = criar_servidor(sessao)
    (r, erro), = _rodar(servidor, ("detalhar_elementos", {"tipos": ["pilares"]}))     # sem processar: de partida
    assert not erro and r["resultado"] == ss.EXECUTADA
    partida = {d.nome: d for d in ed.documentos}
    assert partida
    # o cálculo muda o desenho; com o detalhe em folha emitida, a IA não refaz: marca desatualizado (D-871)
    from estructo.desenho import verificacao as vf
    monkeypatch.setattr(vf, "folhas_emitidas_com", lambda edificio, doc_id: ["F1"])
    (_p, e1), (r2, e2) = _rodar(servidor, ("processar", {}), ("detalhar_elementos", {"tipos": ["pilares"]}))
    assert not e1 and not e2, r2
    mudou = [d for d in ed.documentos if d.desatualizado]
    assert mudou, "o dimensionamento deveria mudar ao menos um pilar de partida"
    for d in mudou:
        assert dt.mesmo_desenho(d, partida[d.nome])                # o desenho ficou o de antes
    # nível Proposta: nada entra até o aceite
    proj2, ed2 = _caso()
    sessao2, _h2 = _sessao(proj2, ss.NIVEL_PROPOSTA)
    (p, erro), = _rodar(criar_servidor(sessao2), ("detalhar_elementos", {"tipos": ["sapatas"]}))
    assert not erro and p["resultado"] == ss.PROPOSTA and ed2.documentos == []
    sessao2.aceitar(p["proposta"])
    assert ed2.documentos


def test_tipos_invalidos_e_folhas():
    proj, ed = _caso()
    sessao, _h = _sessao(proj)
    (r, erro), (folhas, e2) = _rodar(criar_servidor(sessao), ("detalhar_elementos", {"tipos": ["telhado"]}),
                                     ("listar_folhas", {}))
    assert not erro and r["resultado"] == ss.RECUSADA_VALIDACAO and "tipos desconhecidos: telhado" in r["motivo"]
    assert not e2 and len(folhas["itens"]) == len(ed.folhas)


def test_com_tela_entra_pelo_desfazer_do_engenheiro(qtbot):
    from tests.test_mcp_m2b import _em_thread
    from tests.test_cortes_edicao import _janela
    janela, _planta, ed, _tipo = _janela(qtbot)
    url = janela.sessao_ia.ligar(gravar_conexao=False)
    try:
        janela.sessao_ia.trocar_nivel(ss.NIVEL_EXECUCAO)
        antes = len(ed.documentos)
        (r, erro), = _em_thread(qtbot, url, janela.sessao_ia.http.token,
                                [("detalhar_elementos", {"tipos": ["pilares"]})])
        assert not erro and r["resultado"] == ss.EXECUTADA, r
        assert len(ed.documentos) > antes
        assert janela.historico.origem(janela.historico.desfazer_pilha[-1]) == "IA: cliente MCP local"
        assert janela.desfazer_modelo()                       # o Ctrl+Z do engenheiro
        assert len(ed.documentos) == antes
    finally:
        janela.sessao_ia.desligar()
