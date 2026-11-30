"""M.3b (D-870, Eng. Rodrigo 28/11/2026: «roda direto, com andamento» e «rodar pela IA mostra as etapas que estão
sendo executadas passo a passo»): com o Estructo aberto, o `processar` da IA passa pelo mesmo Processar da tela, na
janela de andamento (etapas, Cancelar, cálculo fora da linha da interface), e cada ferramenta chamada aparece na
barra de estado e na atividade do painel da IA.

Sem conta nova: o oráculo é o próprio `processar_global` da janela (o do botão), que o teste espiona.
"""
from __future__ import annotations

from tests.test_mcp_m2b import _em_thread, ligado  # noqa: F401 (fixture)


def test_processar_pela_ia_usa_a_janela_de_andamento(qtbot, ligado, monkeypatch):  # noqa: F811
    janela, ed, _tipo, url = ligado
    chamadas, mensagens = [], []
    original = janela.processar_global

    def espiao(grupos, titulo="Processamento global", edificio=None, detalhar=False):
        chamadas.append((tuple(grupos), titulo, edificio, detalhar))
        return original(grupos, titulo=titulo, edificio=edificio, detalhar=detalhar)

    monkeypatch.setattr(janela, "processar_global", espiao)
    monkeypatch.setattr(janela.statusBar(), "showMessage", lambda texto, *a: mensagens.append(texto))
    (r, erro), = _em_thread(qtbot, url, janela.sessao_ia.http.token, [("processar", {"grupos": ["vigas"]})])
    assert not erro, r
    assert len(chamadas) == 1
    grupos, titulo, edificio, detalhar = chamadas[0]
    assert grupos == ("grelhas", "portico", "vigas") and edificio is ed and detalhar is False
    assert "pela IA" in titulo
    assert r["edificio_id"] == ed.id and "portico" in r["passos"]
    assert "IA: processar (Processamento)" in mensagens
    janela.abrir_propostas_ia()
    atividade = janela.painel_ia.atividade
    assert [atividade.item(i).text() for i in range(atividade.count())][-1] == "IA: processar (Processamento)"
    assert janela.projeto.registro_ia[-1]["resultado"] == "executada"


def test_cancelado_na_janela_volta_como_recusa(qtbot, ligado, monkeypatch):  # noqa: F811
    janela, _ed, _tipo, url = ligado
    monkeypatch.setattr(janela, "processar_global", lambda *a, **k: None)
    (r, erro), = _em_thread(qtbot, url, janela.sessao_ia.http.token, [("processar", {})])
    assert erro and "cancelou" in r
    assert janela.projeto.registro_ia[-1]["resultado"] == "recusada pela validação"
