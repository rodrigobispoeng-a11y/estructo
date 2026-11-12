"""M.2b (ADR-0008, 3 e 4): borda Qt do servidor MCP.

O cliente MCP roda num thread à parte, por HTTP em 127.0.0.1 com o token da sessão, como um cliente de IA de verdade;
o teste confere que o pedido chega ao thread da interface, vira proposta no painel, entra pela pilha de desfazer do
pavimento no aceite (Ctrl+Z desfaz) e leva a origem "IA: <cliente>" no `Historico`.
Caixa 2 × 1 × 1 m na planta Tipo: um sólido a mais depois do aceite, nenhum antes (contagem à mão).
"""
import asyncio
import json
import os
import stat
import threading

import pytest

from tests.test_cortes_edicao import _janela

CAIXA = {"largura": 2.0, "profundidade": 1.0, "altura": 1.0}


async def _chamar(url, token, chamadas):
    from mcp.client import Client
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client
    cliente = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
    async with Client(streamable_http_client(url, http_client=cliente)) as c:
        res = []
        for nome, args in chamadas:
            r = await c.call_tool(nome, args)
            texto = r.content[0].text if r.content else ""
            try:
                res.append((json.loads(texto), r.is_error))
            except json.JSONDecodeError:
                res.append((texto, r.is_error))
        return res


def _em_thread(qtbot, url, token, chamadas):
    """Chama as ferramentas num thread de fundo (o laço de eventos do Qt segue rodando no principal)."""
    saida = {}

    def rodar():
        try:
            saida["r"] = asyncio.run(_chamar(url, token, chamadas))
        except BaseException as erro:  # noqa: BLE001
            saida["erro"] = erro

    t = threading.Thread(target=rodar, daemon=True)
    t.start()
    qtbot.waitUntil(lambda: not t.is_alive(), timeout=20000)
    if "erro" in saida:
        raise saida["erro"]
    return saida["r"]


def _criar(tipo):
    return ("criar_volumetria", {"pavimento_id": tipo.id, "tipo": "Caixa", "campos": dict(CAIXA)})


@pytest.fixture
def ligado(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    url = janela.sessao_ia.ligar(gravar_conexao=False)
    yield janela, ed, tipo, url
    janela.sessao_ia.desligar()


def test_despachante_roda_no_thread_da_interface(qtbot):
    from estructo_ui.mcp_sessao import Despachante
    d = Despachante()
    d.iniciar()
    visto = {}

    def worker():
        visto["pediu"] = threading.get_ident()
        visto["rodou"] = d(threading.get_ident)

    t = threading.Thread(target=worker)
    t.start()
    qtbot.waitUntil(lambda: "rodou" in visto, timeout=20000)
    t.join()
    assert visto["rodou"] == threading.main_thread().ident != visto["pediu"]
    with pytest.raises(ValueError):
        d(lambda: (_ for _ in ()).throw(ValueError("x")))
    # interface ocupada: o pedido é cancelado antes de rodar e volta como recusa
    from estructo.modelo.comandos import ComandoRecusado
    lento = Despachante(espera=0.05)
    lento.iniciar()
    rodou, recusa = [], {}

    def pedir():
        try:
            lento(lambda: rodou.append(1))
        except ComandoRecusado as erro:
            recusa["msg"] = str(erro)

    t = threading.Thread(target=pedir)
    t.start()
    t.join()                                      # o thread principal não processa eventos enquanto espera
    qtbot.wait(50)
    assert "não respondeu" in recusa["msg"] and rodou == []


def test_proposta_pelo_http_aceite_no_painel_e_ctrl_z(qtbot, ligado):
    janela, ed, tipo, url = ligado
    assert url.startswith("http://127.0.0.1:") and janela.botao_ia.text() == "IA: Proposta"
    (r, erro), = _em_thread(qtbot, url, janela.sessao_ia.http.token, [_criar(tipo)])
    assert not erro and r["resultado"] == "proposta" and tipo.volumetria == []
    janela.abrir_propostas_ia()
    painel = janela.painel_ia
    assert painel.lista.count() == 1 and painel.lista.item(0).text() == f"{r['proposta']} · Criar VOL1"
    assert janela.botao_ia.text() == "IA: Proposta · 1 proposta"
    painel.aceitar.click()
    assert [v.nome for v in tipo.volumetria] == ["VOL1"] and painel.lista.count() == 0
    assert "aceita" in painel.mensagem.text()
    pilha = janela.pilha_da_chave((ed.id, tipo.id))
    assert pilha.canUndo() and pilha.undoText() == "IA: Criar VOL1"
    assert janela.historico.origem(janela.historico.desfazer_pilha[-1]) == "IA: cliente MCP local"
    pilha.undo()                                     # o Ctrl+Z do engenheiro desfaz a ação da IA
    assert tipo.volumetria == []


def test_recusar_e_execucao_direta(qtbot, ligado):
    janela, ed, tipo, url = ligado
    token = janela.sessao_ia.http.token
    _em_thread(qtbot, url, token, [_criar(tipo)])
    janela.abrir_propostas_ia()
    janela.painel_ia.recusar.click()
    assert tipo.volumetria == [] and janela.painel_ia.lista.count() == 0
    assert janela.projeto.registro_ia[-1]["resultado"] == "recusada pelo usuário"
    janela.painel_ia.botoes_nivel["Execução"].setChecked(True)      # escolha do engenheiro
    assert janela.sessao_ia.nivel == "Execução" and janela.botao_ia.text() == "IA: Execução"
    (r, erro), (d, erro_d) = _em_thread(qtbot, url, token, [_criar(tipo), ("desfazer", {})])
    assert not erro and r["resultado"] == "executada" and [v.nome for v in tipo.volumetria] == ["VOL1"]
    assert erro_d and "Ctrl+Z" in d                                  # com tela, o desfazer é do engenheiro
    janela.pilha_da_chave((ed.id, tipo.id)).undo()
    assert tipo.volumetria == []


def test_nivel_leitura_recusa_e_token_errado(qtbot, ligado):
    janela, _ed, tipo, url = ligado
    janela.sessao_ia.trocar_nivel("Leitura")
    (msg, erro), (pavs, erro2) = _em_thread(qtbot, url, janela.sessao_ia.http.token,
                                            [_criar(tipo), ("listar_pavimentos", {})])
    assert erro and "nível Leitura" in msg and not erro2 and pavs["itens"]
    with pytest.raises(BaseException):
        _em_thread(qtbot, url, "token-errado", [("listar_pavimentos", {})])
    assert tipo.volumetria == []


def test_desligado_por_padrao_e_arquivo_de_conexao(qtbot, tmp_path):
    janela, _planta, _ed, _tipo = _janela(qtbot)
    assert not janela.sessao_ia.ligada and janela.botao_ia.text() == "IA: desligada"
    janela.sessao_ia.ligar(gravar_conexao=False)
    arq = janela.sessao_ia.http.gravar_conexao(tmp_path)
    dados = json.loads(arq.read_text(encoding="utf-8"))
    assert dados["url"] == janela.sessao_ia.http.url and dados["token"] == janela.sessao_ia.http.token
    if os.name != "nt":
        assert stat.S_IMODE(arq.stat().st_mode) == 0o600
    janela.sessao_ia.desligar()
    assert not arq.exists() and janela.botao_ia.text() == "IA: desligada"


def test_desligar_com_pedido_pendente_nao_trava(qtbot, ligado):
    """O pedido da IA está na fila do Qt e a interface desliga o servidor sem processar eventos: o pedido é cancelado,
    o modelo não muda, o cliente recebe a recusa e o desligar não espera o tempo do join (10 s)."""
    import time
    janela, _ed, tipo, url = ligado
    janela.sessao_ia.trocar_nivel("Execução")
    token = janela.sessao_ia.http.token
    saida = {}

    def cliente():
        try:
            saida["r"] = asyncio.run(_chamar(url, token, [_criar(tipo)]))
        except BaseException as erro:  # noqa: BLE001
            saida["erro"] = erro

    t = threading.Thread(target=cliente, daemon=True)
    t.start()
    limite = time.monotonic() + 10
    while not janela.sessao_ia.despachar._caixas and time.monotonic() < limite:
        time.sleep(0.01)                            # sem processar eventos: o pedido fica na fila
    assert janela.sessao_ia.despachar._caixas
    t0 = time.monotonic()
    janela.sessao_ia.desligar()
    assert time.monotonic() - t0 < 3.0
    qtbot.wait(50)
    t.join(10)
    assert not t.is_alive() and tipo.volumetria == []
    if "r" in saida:                                 # a resposta chegou antes de a conexão fechar: é a recusa
        (msg, erro), = saida["r"]
        assert erro and "nada foi feito" in msg
    else:                                            # senão o cliente perdeu a conexão com o servidor parando
        assert "erro" in saida


def test_troca_de_projeto_descarta_propostas(qtbot, ligado):
    from estructo.modelo import Obra, Projeto
    janela, _ed, tipo, url = ligado
    _em_thread(qtbot, url, janela.sessao_ia.http.token, [_criar(tipo)])
    assert len(janela.sessao_ia.propostas()) == 1
    janela.definir_projeto(Projeto(obra=Obra("Y", autores=["A"])))
    assert janela.sessao_ia.propostas() == [] and janela.botao_ia.text() == "IA: Proposta"


def test_host_e_origin_de_fora_recusados(ligado):
    import http.client
    import urllib.parse
    janela, _ed, _tipo, url = ligado
    u = urllib.parse.urlparse(url)
    token = janela.sessao_ia.http.token
    corpo = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})

    def post(cabecalhos):
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
        c.request("POST", u.path, corpo, {"Content-Type": "application/json",
                                          "Accept": "application/json, text/event-stream", **cabecalhos})
        return c.getresponse().status

    assert post({"Authorization": "Bearer x"}) == 401
    assert post({"Authorization": f"Bearer {token}", "Host": "evil.com"}) == 421
    assert post({"Authorization": f"Bearer {token}", "Origin": "http://evil.com"}) == 403


def test_dialogo_modal_aberto_recusa(qtbot, ligado):
    from PySide6.QtWidgets import QDialog
    janela, _ed, tipo, url = ligado
    dialogo = QDialog(janela)
    dialogo.setModal(True)
    dialogo.show()
    qtbot.waitUntil(lambda: dialogo.isVisible())
    try:
        (msg, erro), = _em_thread(qtbot, url, janela.sessao_ia.http.token, [_criar(tipo)])
    finally:
        dialogo.close()
    assert erro and "diálogo" in msg and janela.sessao_ia.propostas() == []
