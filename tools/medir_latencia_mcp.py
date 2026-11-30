"""M.2d3: latência por chamada do servidor MCP no hardware de referência (ADR-0008, condição de revisão: abaixo de
100 ms por chamada na passagem para o thread da interface).

Mede o tempo de ida e volta de cada chamada, visto pelo cliente MCP, em dois caminhos:
1. **com tela**: o cliente num thread à parte fala por HTTP em 127.0.0.1 (com o token), e o pedido passa pelo
   `Despachante` para o thread da interface da `JanelaPrincipal`, como um cliente de IA de verdade;
2. **HTTP sem tela**: o mesmo servidor e o mesmo HTTP local, sem Qt (separa o custo do HTTP do da interface);
3. **sem tela**: o mesmo servidor em memória, sem HTTP e sem Qt (a parte do domínio e do SDK).

As chamadas são as de uso comum: consulta (`listar_pavimentos`, `listar_elementos`, `ler_elemento`, `consistencia`,
`capturar_vista`) e modelagem no nível Execução (`criar_volumetria`, `mover`), que entram pela pilha de desfazer.
Cada uma roda `--repeticoes` vezes depois de 3 de aquecimento, numa conexão só; a tabela dá mediana, p95 e máximo.

Uso (no Predator, na pasta do repositório, sem QT_QPA_PLATFORM e com o CI parado, porque o pytest dos runners
contamina a medida):
    .venv\\Scripts\\python tools\\medir_latencia_mcp.py [--repeticoes 50]
Grava `medidas-latencia-mcp-<máquina>-<data>.json` na pasta atual e imprime a tabela.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import statistics
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

META_MS = 100.0          # ADR-0008, condição de revisão
AQUECIMENTO = 3


def _maquina() -> dict:
    return {"nome": platform.node(), "sistema": platform.platform(), "python": platform.python_version(),
            "processadores": os.cpu_count()}


def resumo(tempos_ms: list[float]) -> dict:
    """Mediana, p95 (posição ceil(0,95 n) na lista ordenada, sem interpolação) e máximo, em ms."""
    ordenados = sorted(tempos_ms)
    n = len(ordenados)
    p95 = ordenados[max(0, -(-95 * n // 100) - 1)]
    return {"n": n, "mediana": statistics.median(ordenados), "p95": p95, "maximo": ordenados[-1]}


def chamadas(edificio, pavimento) -> list[tuple[str, dict]]:
    """As chamadas medidas, com os argumentos do edifício-modelo."""
    alvo = pavimento.pilares[0].id if getattr(pavimento, "pilares", None) else (edificio.pilares[0].id
                                                                               if edificio.pilares else "")
    caixa = {"pavimento_id": pavimento.id, "tipo": "Caixa",
             "campos": {"largura": 0.5, "profundidade": 0.5, "altura": 0.5}}
    lista = [("listar_pavimentos", {}), ("listar_elementos", {"pavimento_id": pavimento.id}),
             ("consistencia", {}), ("capturar_vista", {"pavimento_id": pavimento.id, "largura_px": 800}),
             ("criar_volumetria", caixa)]
    if alvo:
        lista.insert(2, ("ler_elemento", {"id": alvo}))
    return lista


async def _medir(cliente_fabrica, lista, repeticoes, ids_criados):
    from mcp.client import Client
    tempos: dict[str, list[float]] = {nome: [] for nome, _ in lista}
    tempos["mover"] = []
    erros: dict[str, str] = {}
    async with Client(cliente_fabrica()) as c:
        for nome, args in lista:
            for k in range(AQUECIMENTO + repeticoes):
                t0 = time.perf_counter()
                r = await c.call_tool(nome, args)
                dt = (time.perf_counter() - t0) * 1000.0
                if r.is_error:
                    erros[nome] = (r.content[0].text if r.content else "erro")[:300]
                    break
                if nome == "criar_volumetria":
                    try:
                        dados = json.loads(r.content[0].text)
                        ids_criados.extend((dados.get("ids") or {}).get("criados", []) or [])
                    except (ValueError, IndexError, AttributeError):
                        pass
                if k >= AQUECIMENTO:
                    tempos[nome].append(dt)
        if ids_criados:
            for k in range(AQUECIMENTO + repeticoes):
                t0 = time.perf_counter()
                r = await c.call_tool("mover", {"ids": ids_criados[:1], "dx": 0.01, "dy": 0.0})
                dt = (time.perf_counter() - t0) * 1000.0
                if r.is_error:
                    erros["mover"] = (r.content[0].text if r.content else "erro")[:300]
                    break
                if k >= AQUECIMENTO:
                    tempos["mover"].append(dt)
    return {n: resumo(t) for n, t in tempos.items() if t}, erros


def medir_sem_tela(repeticoes: int) -> tuple[dict, dict]:
    from tools.exemplo_3d import edificio_exemplo

    from estructo.mcp import sessao as ss
    from estructo.mcp.servidor import criar_servidor
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cmd
    ed = edificio_exemplo()
    proj = Projeto(obra=Obra("Latência", autores=["Medida"]), edificios=[ed])
    servidor = criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=cmd.Historico(proj),
                                        cliente="medida"))
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo") if any(p.nome == "Tipo" for p in ed.pavimentos) \
        else ed.pavimentos[0]
    return asyncio.run(_medir(lambda: servidor, chamadas(ed, pav), repeticoes, []))


def medir_http_sem_tela(repeticoes: int) -> tuple[dict, dict]:
    from tools.exemplo_3d import edificio_exemplo

    from estructo.mcp import sessao as ss
    from estructo.mcp.http_local import ServidorHTTPLocal
    from estructo.mcp.servidor import criar_servidor
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cmd
    ed = edificio_exemplo()
    proj = Projeto(obra=Obra("Latência", autores=["Medida"]), edificios=[ed])
    http = ServidorHTTPLocal(criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=cmd.Historico(proj),
                                                      cliente="medida")))
    http.iniciar()
    pav = next((p for p in ed.pavimentos if p.nome == "Tipo"), ed.pavimentos[0])
    try:
        return asyncio.run(_medir(lambda: _cliente_http(http.url, http.token), chamadas(ed, pav), repeticoes, []))
    finally:
        http.parar()


def _cliente_http(url, token):
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client
    return streamable_http_client(url, http_client=create_mcp_http_client(headers={"Authorization": f"Bearer {token}"}))


def medir_com_tela(repeticoes: int, perfil: str = "") -> tuple[dict, dict]:
    from PySide6.QtWidgets import QApplication
    from tools.exemplo_3d import edificio_exemplo

    from estructo.mcp.sessao import NIVEL_EXECUCAO
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    app = QApplication.instance() or QApplication(sys.argv)
    janela = JanelaPrincipal()
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("Latência", autores=["Medida"]), edificios=[ed]))
    janela.show()
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    pav = next((p for p in ed.pavimentos if p.nome == "Tipo"), ed.pavimentos[0])
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(pav.id))
    for _ in range(20):
        app.processEvents()
    janela.sessao_ia.trocar_nivel(NIVEL_EXECUCAO)
    url = janela.sessao_ia.ligar(gravar_conexao=False)
    token = janela.sessao_ia.http.token

    def fabrica():
        return _cliente_http(url, token)

    perfilador = None
    if perfil:                             # o que roda no thread da interface em cada chamada (cProfile)
        import cProfile
        perfilador = cProfile.Profile()
        original = janela.sessao_ia.despachar._rodar

        def rodar_com_perfil(caixa):
            perfilador.enable()
            try:
                original(caixa)
            finally:
                perfilador.disable()
        janela.sessao_ia.despachar._rodar = rodar_com_perfil

    saida: dict = {}

    def rodar():
        try:
            saida["r"] = asyncio.run(_medir(fabrica, chamadas(ed, pav), repeticoes, []))
        except BaseException as erro:  # noqa: BLE001
            saida["erro"] = erro

    t = threading.Thread(target=rodar, daemon=True)
    t.start()
    while t.is_alive():                    # o laço de eventos do Qt segue no thread principal, como no uso
        app.processEvents()
        t.join(0.001)
    janela.sessao_ia.desligar()
    if perfilador is not None:
        import io
        import pstats
        texto = io.StringIO()
        pstats.Stats(perfilador, stream=texto).sort_stats("cumulative").print_stats(60)
        Path(perfil).write_text(texto.getvalue(), encoding="utf-8")
        print(f"\nPerfil do thread da interface em {perfil}", flush=True)
    janela.hide()                          # sem close: o close pergunta se descarta as alterações da medida
    if "erro" in saida:
        raise saida["erro"]
    return saida["r"]


def tabela(titulo: str, medidas: dict) -> str:
    linhas = [titulo, f"{'chamada':<20}{'n':>5}{'mediana':>10}{'p95':>10}{'máximo':>10}  meta {META_MS:.0f} ms"]
    for nome, m in medidas.items():
        ok = "ok" if m["p95"] < META_MS else "ACIMA"
        linhas.append(f"{nome:<20}{m['n']:>5}{m['mediana']:>10.1f}{m['p95']:>10.1f}{m['maximo']:>10.1f}  {ok}")
    return "\n".join(linhas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repeticoes", type=int, default=50)
    ap.add_argument("--perfil", default="", help="arquivo .txt para o cProfile do thread da interface (com tela)")
    ap.add_argument("--so-sem-tela", action="store_true", help="sem a medida com a JanelaPrincipal")
    a = ap.parse_args(argv)
    import logging
    logging.disable(logging.INFO)              # o httpx e o SDK escrevem uma linha por pedido HTTP: poluem a tabela
    resultado = {"maquina": _maquina(), "data": time.strftime("%Y-%m-%d %H:%M"), "repeticoes": a.repeticoes,
                 "meta_ms": META_MS}
    resultado["sem_tela"], resultado["erros_sem_tela"] = medir_sem_tela(a.repeticoes)
    print(tabela("Sem tela (servidor em memória, sem HTTP e sem Qt), ms:", resultado["sem_tela"]), flush=True)
    resultado["http_sem_tela"], resultado["erros_http_sem_tela"] = medir_http_sem_tela(a.repeticoes)
    print(tabela("\nHTTP sem tela (HTTP 127.0.0.1, sem Qt), ms:", resultado["http_sem_tela"]), flush=True)
    if not a.so_sem_tela:
        resultado["com_tela"], resultado["erros_com_tela"] = medir_com_tela(a.repeticoes, a.perfil)
        print(tabela("\nCom tela (HTTP 127.0.0.1 → thread da interface), ms:", resultado["com_tela"]), flush=True)
    for chave in ("erros_sem_tela", "erros_http_sem_tela", "erros_com_tela"):
        if resultado.get(chave):
            print(f"\n{chave}: {resultado[chave]}", flush=True)
    destino = Path.cwd() / f"medidas-latencia-mcp-{platform.node()}-{time.strftime('%Y%m%d-%H%M')}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nGravado em {destino}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
