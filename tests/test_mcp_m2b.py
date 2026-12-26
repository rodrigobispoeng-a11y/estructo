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


# espera máxima do thread de fundo: o `waitUntil` volta assim que ele termina, então folga não atrasa o teste; 20 s
# estourava com a máquina carregada (processamento global pela IA no M.3b, na suíte em paralelo)
ESPERA_MS = 180_000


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
    qtbot.waitUntil(lambda: not t.is_alive(), timeout=ESPERA_MS)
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



def test_menu_aberto_e_arrasto_recusam(qtbot, ligado, monkeypatch):
    """M.2b2: com menu aberto ou botão do mouse apertado (arrasto), o pedido da IA é recusado e nada muda."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMenu

    from estructo_ui import mcp_sessao
    janela, _ed, tipo, url = ligado
    token = janela.sessao_ia.http.token
    menu = QMenu(janela)
    menu.addAction("x")
    menu.popup(janela.mapToGlobal(janela.rect().center()))
    qtbot.waitUntil(lambda: menu.isVisible())
    try:
        (msg, erro), = _em_thread(qtbot, url, token, [_criar(tipo)])
    finally:
        menu.close()
    assert erro and "menu" in msg and janela.sessao_ia.propostas() == []
    monkeypatch.setattr(mcp_sessao, "_botoes_do_mouse", lambda: Qt.MouseButton.LeftButton)
    (msg, erro), = _em_thread(qtbot, url, token, [_criar(tipo)])
    assert erro and "arrastando" in msg and janela.sessao_ia.propostas() == []
    monkeypatch.setattr(mcp_sessao, "_botoes_do_mouse", lambda: Qt.MouseButton.NoButton)
    (r, erro), = _em_thread(qtbot, url, token, [_criar(tipo)])
    assert not erro and len(janela.sessao_ia.propostas()) == 1


def test_previa_fantasma_e_realce(qtbot, ligado):
    """M.2b2: a proposta selecionada aparece tracejada na planta (caixa 2 × 1 em (21; 3,5): x de 20 a 22, y de 3 a 4,
    à mão); o aceite tira a prévia e deixa o sólido novo selecionado (realce)."""
    janela, _ed, tipo, url = ligado
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    pedido = ("criar_volumetria", {"pavimento_id": tipo.id, "tipo": "Caixa",
                                   "campos": {**CAIXA, "origem": [21.0, 3.5]}})
    _em_thread(qtbot, url, janela.sessao_ia.http.token, [pedido])
    janela.abrir_propostas_ia()
    assert planta.previa_ia.isVisible() and not planta.previa_ia_apagados.isVisible()
    r = planta.previa_ia.path().boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((20.0, 3.0, 22.0, 4.0))
    assert tipo.volumetria == []
    janela.painel_ia.aceitar.click()
    assert not planta.previa_ia.isVisible()
    assert planta.selecao == {tipo.volumetria[0].id}
    # apagar proposto: o contorno que some fica em vermelho
    _em_thread(qtbot, url, janela.sessao_ia.http.token, [("apagar", {"ids": [tipo.volumetria[0].id]})])
    assert planta.previa_ia_apagados.isVisible() and not planta.previa_ia.isVisible()
    janela.painel_ia.recusar.click()
    assert not planta.previa_ia_apagados.isVisible() and len(tipo.volumetria) == 1


def test_opcoes_ia_gravam_e_ligam_ao_abrir(qtbot, tmp_path, monkeypatch):
    """M.2b2: Arquivo › Opções › IA (MCP): as duas opções gravam, voltam ao padrão se inválidas e valem na janela."""
    from dataclasses import replace

    from PySide6.QtCore import QSettings

    from estructo.modelo import Obra, Projeto
    from estructo_ui import preferencias as pref
    from estructo_ui.comandos import RegistroComandos
    from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
    c = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
    assert (pref.ler(c).ia_mcp_ao_abrir, pref.ler(c).ia_mcp_nivel) == (False, "Proposta")    # padrão: desligada
    pref.gravar(c, replace(pref.Preferencias(), ia_mcp_ao_abrir=True, ia_mcp_nivel="Leitura"))
    assert (pref.ler(c).ia_mcp_ao_abrir, pref.ler(c).ia_mcp_nivel) == (True, "Leitura")
    c.setValue("preferencias/ia_mcp_nivel", "Total")
    assert pref.ler(c).ia_mcp_nivel == "Proposta"

    dialogo = JanelaConfiguracoes(pref.Preferencias(), RegistroComandos(QSettings(str(tmp_path / "r.ini"),
                                                                                  QSettings.Format.IniFormat)))
    qtbot.addWidget(dialogo)
    dialogo.ia_ao_abrir.setChecked(True)
    dialogo.ia_nivel.setCurrentIndex(dialogo.ia_nivel.findData("Execução"))
    lidas = dialogo.preferencias()
    assert (lidas.ia_mcp_ao_abrir, lidas.ia_mcp_nivel) == (True, "Execução")

    monkeypatch.setenv("APPDATA", str(tmp_path))          # o arquivo de conexão vai para a pasta do teste
    janela, _planta, ed, _tipo = _janela(qtbot)
    assert not janela.sessao_ia.ligada                    # padrão: abrir projeto não liga
    janela.preferencias = lidas
    janela.sessao_ia.trocar_nivel(lidas.ia_mcp_nivel)
    janela.definir_projeto(Projeto(obra=Obra("Y", autores=["A"]), edificios=[ed]))
    try:
        assert janela.sessao_ia.ligada and janela.sessao_ia.nivel == "Execução"
        assert (tmp_path / "Estructo").is_dir() and any((tmp_path / "Estructo").iterdir())
        assert janela.botao_ia.text().startswith("IA: Execução")
    finally:
        janela.sessao_ia.desligar()


def test_gravar_opcoes_so_aplica_o_que_mudou(qtbot, tmp_path, monkeypatch):
    """Revisor M.2b2: gravar outra opção não sobe o nível escolhido no painel; marcar liga já, desmarcar desliga."""
    from dataclasses import replace

    from estructo_ui import preferencias as pref
    monkeypatch.setenv("APPDATA", str(tmp_path))
    janela, _planta, _ed, _tipo = _janela(qtbot)
    base = replace(pref.Preferencias(), ia_mcp_nivel="Execução")
    janela.sessao_ia.trocar_nivel("Leitura")                             # escolha do engenheiro no painel
    janela._aplicar_opcoes_ia(base, replace(base, vista_escura=not base.vista_escura))
    assert janela.sessao_ia.nivel == "Leitura" and not janela.sessao_ia.ligada
    janela._aplicar_opcoes_ia(base, replace(base, ia_mcp_ao_abrir=True, ia_mcp_nivel="Proposta"))
    try:
        assert janela.sessao_ia.ligada and janela.sessao_ia.nivel == "Proposta"
        ligado = replace(base, ia_mcp_ao_abrir=True)
        janela._aplicar_opcoes_ia(ligado, base)
        assert not janela.sessao_ia.ligada
    finally:
        janela.sessao_ia.desligar()


def test_fechar_painel_tira_a_previa(qtbot, ligado):
    janela, _ed, tipo, url = ligado
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    _em_thread(qtbot, url, janela.sessao_ia.http.token, [_criar(tipo)])
    janela.abrir_propostas_ia()
    janela.show()
    qtbot.waitUntil(lambda: planta.previa_ia.isVisible())
    janela.dock_ia.close()
    qtbot.waitUntil(lambda: not planta.previa_ia.isVisible())
    janela.abrir_propostas_ia()
    qtbot.waitUntil(lambda: planta.previa_ia.isVisible())
