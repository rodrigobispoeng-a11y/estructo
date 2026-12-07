"""M.4b (D-872): a IA pede a emissão das folhas.

Sem conta nova: o oráculo é o próprio Emitir (`desenho.emitir`, testado em test_emitir_p7l com as regras da
PLANEJAMENTO 13.6): a folha montada e nunca emitida sai como R00, código_título_revisão no nome do arquivo.
"""
from __future__ import annotations

from pathlib import Path

from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import emissao as em
from tests.test_emitir_p7l import _montado
from tests.test_mcp_m2a import _rodar


def test_sem_tela_so_no_nivel_execucao_e_em_pasta_nova(tmp_path):
    projeto, e, _s1 = _montado()
    folha = e.folhas[0]
    pedido = ("emitir_folhas", {"folha_ids": [folha.id], "pasta": str(tmp_path / "emissao")})
    for nivel, motivo in ((ss.NIVEL_LEITURA, "nível Leitura"), (ss.NIVEL_PROPOSTA, "só vale no nível Execução")):
        (r, erro), = _rodar(criar_servidor(ss.Sessao(projeto, nivel=nivel)), pedido)
        assert erro and motivo in r and folha.status == em.AGUARDANDO
    assert projeto.registro_ia[-1]["resultado"] == ss.NEGADA_NIVEL
    sessao = ss.Sessao(projeto, nivel=ss.NIVEL_EXECUCAO, cliente="Claude")
    servidor = criar_servidor(sessao)
    (r, erro), = _rodar(servidor, pedido)
    assert not erro, r
    assert sorted(Path(p).name for p in r["arquivos"]) == ["001-SCO-LO-OBR-ARM-FUN-GER-R00.dxf",
                                                           "001-SCO-LO-OBR-ARM-FUN-GER-R00.pdf"]
    assert r["emitidas"] == ["Fundações"] and (folha := e.folhas[0]).status == em.EMITIDA
    assert folha.rotulo_revisao == "R00" and projeto.registro_ia[-1]["resultado"] == ss.EXECUTADA
    # pasta com arquivos: nunca grava por cima
    (r, erro), = _rodar(servidor, pedido)
    assert erro and "pasta nova ou vazia" in r
    # folha de planta e folha inexistente
    (r, erro), (r2, erro2) = _rodar(servidor, ("emitir_folhas", {"folha_ids": [e.folhas[1].id],
                                                                  "pasta": str(tmp_path / "p")}),
                                    ("emitir_folhas", {"folha_ids": ["x"], "pasta": str(tmp_path / "q")}))
    assert erro and "Estructo aberto" in r and erro2 and "não existem x" in r2


def test_com_tela_abre_a_janela_emitir_com_o_pedido(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_mcp_m2b import _em_thread
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e, _s1 = _montado()
    j.definir_projeto(projeto)
    monkeypatch.setattr(j, "_gravar_planta", lambda ed, pav, caminho: open(caminho, "w").close())
    vistas = []

    def engenheiro(janela):                         # o engenheiro confere o pedido e emite
        vistas.append((janela.escolhidas(), janela.formatos(), janela.findChild(type(janela.aviso), "pedidoIA")))
        janela.pasta.setText(str(tmp_path))
        janela.subpasta.setChecked(False)
        return True
    monkeypatch.setattr(j, "executar_janela_emitir", engenheiro)
    url = j.sessao_ia.ligar(gravar_conexao=False)
    try:                                            # nível Proposta (o padrão): a janela é o aceite
        (r, erro), = _em_thread(qtbot, url, j.sessao_ia.http.token,
                                [("emitir_folhas", {"folha_ids": [e.folhas[0].id], "formatos": ["dxf"]})])
        assert not erro, r
        (escolhidas, formatos, aviso), = vistas
        assert escolhidas == [e.folhas[0].id] and formatos == ["dxf"] and "Pedido da IA" in aviso.text()
        assert [Path(p).name for p in r["arquivos"]] == ["001-SCO-LO-OBR-ARM-FUN-GER-R00.dxf"]
        assert e.folhas[0].status == em.EMITIDA
        j.pilha_configuracoes.undo()                # a revisão volta pelo desfazer da lista de emissão
        assert e.folhas[0].status == em.AGUARDANDO
        monkeypatch.setattr(j, "executar_janela_emitir", lambda janela: False)        # fechou sem emitir
        (r, erro), = _em_thread(qtbot, url, j.sessao_ia.http.token,
                                [("emitir_folhas", {"folha_ids": [e.folhas[0].id]})])
        assert erro and "não emitiu" in r
    finally:
        j.sessao_ia.desligar()
