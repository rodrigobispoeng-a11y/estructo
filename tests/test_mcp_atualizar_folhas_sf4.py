"""SF.4 (23/12/2026): a IA pede o «Atualizar folhas» (`atualizar_folhas`) e vê em `listar_folhas` o que ficou para trás.

Sem conta nova: o oráculo é a marca `Folha.desatualizada` (SF.1) posta à mão e o «Atualizar folhas» da tela (SF.2).
"""
from __future__ import annotations

from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import emissao as em
from tests.test_emitir_p7l import _montado
from tests.test_mcp_m2a import _rodar


def _marcado():
    projeto, e, _s1 = _montado()
    em.marcar_desatualizada(e.folhas[0], em.DETALHAMENTO, "sapata", "S1")
    return projeto, e


def test_listar_diz_o_que_mudou_e_sem_tela_recusa():
    projeto, e = _marcado()
    pedido = ("atualizar_folhas", {})
    servidor = criar_servidor(ss.Sessao(projeto, nivel=ss.NIVEL_EXECUCAO))
    (lista, erro), (r, erro2), (r3, erro3) = _rodar(servidor, ("listar_folhas", {}), pedido,
                                                    ("atualizar_folhas", {"folha_ids": ["x"]}))
    assert not erro
    itens = lista["itens"] if isinstance(lista, dict) else lista
    assert [f["desatualizada"] for f in itens] == ["Alterado detalhamento da sapata S1", *[""] * (len(e.folhas) - 1)]
    assert erro2 and "Estructo aberto" in r and erro3 and "não existem x" in r3
    (r, erro), = _rodar(criar_servidor(ss.Sessao(projeto, nivel=ss.NIVEL_LEITURA)), pedido)
    assert erro and "nível Leitura" in r and e.folhas[0].desatualizada


def test_com_tela_confirma_na_proposta_e_vai_direto_na_execucao(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_mcp_m2b import _em_thread
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e = _marcado()
    j.definir_projeto(projeto)
    pedidos, aceita = [], [False, True]
    monkeypatch.setattr(j, "confirmar_atualizar_folhas_ia", lambda t, c: pedidos.append(t) or aceita.pop(0))
    url = j.sessao_ia.ligar(gravar_conexao=False)

    def pedir():
        (r, erro), = _em_thread(qtbot, url, j.sessao_ia.http.token, [("atualizar_folhas", {})])
        return r, erro
    try:
        r, erro = pedir()
        assert erro and "não aceitou" in r and e.folhas[0].desatualizada
        r, erro = pedir()
        assert not erro and r == {"atualizadas": [e.folhas[0].titulo], "esperam_processamento": []}
        assert pedidos == [[e.folhas[0].titulo]] * 2 and not e.folhas[0].desatualizada
        r, erro = pedir()                       # tudo em dia: não pergunta
        assert not erro and r["atualizadas"] == [] and len(pedidos) == 2
        j.sessao_ia.trocar_nivel(ss.NIVEL_EXECUCAO)
        em.marcar_desatualizada(e.folhas[0], em.FORMA, "Pilar", "P1")       # fôrma mudada sem processamento global
        r, erro = pedir()
        assert not erro and r == {"atualizadas": [], "esperam_processamento": [e.folhas[0].titulo]}
        assert len(pedidos) == 2
    finally:
        j.sessao_ia.desligar()
