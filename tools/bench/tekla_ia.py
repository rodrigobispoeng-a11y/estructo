"""TK.6 no Tekla de verdade: a IA pede pelo servidor MCP local, com o Estructo fora da tela, e o roteiro faz o papel da pessoa na janela.
Só num modelo de teste (EST-...) com o edifício-exemplo; não salva o modelo nem mexe na conexão, nas preferências e na tela do usuário.

    python tools/bench/tekla_ia.py [saida.json]
"""
import asyncio
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="estructo-tk6-")

from PySide6.QtCore import QSettings                                     # noqa: E402
from PySide6.QtWidgets import QApplication                               # noqa: E402


async def _chamar(url, token, nome, parametros):
    from mcp.client import Client
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client
    http = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"}, timeout=600.0)
    async with Client(streamable_http_client(url, http_client=http)) as c:
        r = await c.call_tool(nome, parametros)
        return r.content[0].text, bool(r.is_error)


def main():
    app = QApplication([])
    from estructo.modelo import arquivo
    from estructo.tekla import pedido_ia, ponte_windows
    from estructo_ui import comandos_tekla, janela_principal
    from estructo_ui.janelas.tekla import DialogoTekla
    modelo = pedido_ia.nome_do_modelo(ponte_windows.estado())
    if not modelo.startswith("EST-"):
        sys.exit(f"abra um modelo de teste (EST-...); aberto: {modelo or 'nenhum'}")
    pasta = os.environ["APPDATA"]
    janela_principal.QSettings = lambda *_a: QSettings(str(Path(pasta) / "teste.ini"), QSettings.Format.IniFormat)
    j = janela_principal.JanelaPrincipal()
    j.definir_projeto(arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr"))
    j.show()
    resposta, janelas, saida = [True], [], []

    def pessoa(d):
        janelas.append((d.modo, d.modelo.text(), d.pecas.text(), d.concluir.isEnabled()))
        return resposta[0] and d.modelo.text() == modelo and d.concluir.isEnabled()
    DialogoTekla.exec = pessoa
    comandos_tekla.confirmar = lambda _j, _titulo, _plano: set() if resposta[0] else None
    comandos_tekla.mostrar_solta = lambda *_a: None
    url = j.sessao_ia.ligar(gravar_conexao=False)
    j.sessao_ia.trocar_nivel("Execução")

    def pedir(rotulo, nome, **parametros):
        feito, inicio, antes = {}, time.monotonic(), len(janelas)

        def rodar():
            try:
                feito["r"] = asyncio.run(_chamar(url, j.sessao_ia.http.token, nome, parametros))
            except BaseException as erro:  # noqa: BLE001
                feito["r"] = (repr(erro), True)
        t = threading.Thread(target=rodar, daemon=True)
        t.start()
        while t.is_alive():
            app.processEvents()
            time.sleep(0.005)
        texto, erro = feito["r"]
        saida.append({"passo": rotulo, "s": round(time.monotonic() - inicio, 1), "recusado": erro, "janelas": janelas[antes:], "resposta": texto})
        print(f"--- {rotulo}: {saida[-1]['s']} s, recusado: {erro}, janelas: {janelas[antes:]}\n{texto[:1500]}", flush=True)
    try:
        pedir("estado", "tekla_estado")
        pedir("comparar antes", "tekla_comparar")
        resposta[0] = False
        pedir("enviar, a pessoa cancela", "tekla_enviar")
        pedir("estado depois do cancelar", "tekla_estado")
        resposta[0] = True
        protegidos, pedido_ia.MODELOS_PROTEGIDOS = pedido_ia.MODELOS_PROTEGIDOS, (modelo,)
        pedir("enviar a modelo protegido", "tekla_enviar")
        pedido_ia.MODELOS_PROTEGIDOS = protegidos
        gravar = ponte_windows.gravar
        ponte_windows.gravar = lambda d: gravar({**d, "esperado": {"modelo": "OUTRO.db1", "pasta": ""}})
        pedir("enviar com outro modelo confirmado", "tekla_enviar")
        ponte_windows.gravar = gravar
        pedir("enviar", "tekla_enviar")
        pedir("comparar depois", "tekla_comparar")
        pedir("atualizar", "tekla_atualizar")
        pedir("estado no fim", "tekla_estado")
    finally:
        j.sessao_ia.desligar()
        if len(sys.argv) > 1:
            Path(sys.argv[1]).write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    j.pode_descartar_alteracoes = lambda *_a, **_k: True                 # sem a pergunta de salvar o projeto
    j.close()
    app.processEvents()


if __name__ == "__main__":
    main()
