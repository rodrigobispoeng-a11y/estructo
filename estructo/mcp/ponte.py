"""M.2c4 (ADR-0008, A): `estructo-mcp-ponte`, stdio → HTTP local da sessão aberta no Estructo. Sem Qt, sem lógica.

Para clientes de IA que só sabem lançar um servidor por stdio. Lê o arquivo de conexão que o Estructo grava ao ligar
a IA (`mcp-sessao.json` na pasta do usuário: url e token) e repassa cada mensagem JSON-RPC, uma por linha, como POST
para o HTTP local, com o token e o id de sessão MCP; a resposta (o servidor responde em JSON, `json_response=True`) vai
de volta para a saída, uma por linha. Notificações (sem id) recebem 202 e nada volta.

Uso: `python -m estructo.mcp.ponte [--conexao caminho]` (ou `tools\\estructo-mcp-ponte.cmd`).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from estructo.mcp.http_local import NOME_ARQUIVO_CONEXAO, pasta_do_usuario

CABECALHO_SESSAO = "mcp-session-id"
CABECALHO_VERSAO = "mcp-protocol-version"


class SemSessao(RuntimeError):
    """O Estructo não está com a IA ligada (sem arquivo de conexão, ou o servidor não responde)."""


def ler_conexao(caminho: Path | None = None) -> dict:
    caminho = Path(caminho or pasta_do_usuario() / NOME_ARQUIVO_CONEXAO)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        raise SemSessao(f"sem sessão do Estructo em {caminho}: abra o projeto e ligue a IA "
                        "(barra de estado › IA › Ligar)") from erro
    if not isinstance(dados.get("url"), str) or not isinstance(dados.get("token"), str):
        raise SemSessao(f"arquivo de conexão inválido: {caminho}")
    if not url_local(dados["url"]):
        raise SemSessao("a ponte só conversa com o Estructo desta máquina (127.0.0.1)")
    return dados


def url_local(url: str) -> bool:
    """http://127.0.0.1:<porta>/... e nada mais: sem usuário ou senha antes do @ (http://127.0.0.1:80@outro/ tem outro
    host), sem outro esquema, porta inteira."""
    from urllib.parse import urlsplit
    try:
        partes = urlsplit(url)
        porta = partes.port
    except ValueError:
        return False
    return (partes.scheme == "http" and partes.hostname == "127.0.0.1" and partes.username is None
            and partes.password is None and porta is not None and "@" not in partes.netloc)



def _erro_jsonrpc(ident, mensagem: str) -> dict:
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32000, "message": mensagem}}


class Ponte:
    """Uma conversa: repassa mensagens para a sessão HTTP do Estructo guardando o id de sessão MCP."""

    def __init__(self, conexao: dict, tempo: float = 90.0) -> None:
        import urllib.request
        self.url, self.tempo = conexao["url"], tempo
        if not url_local(self.url):
            raise SemSessao("a ponte só conversa com o Estructo desta máquina (127.0.0.1)")

        class SemRedirecionar(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):     # 3xx volta como resposta, não é seguido
                return None
        self.abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}), SemRedirecionar())
        self.cabecalhos = {"Authorization": f"Bearer {conexao['token']}", "Content-Type": "application/json",
                           "Accept": "application/json, text/event-stream"}

    def _post(self, corpo: bytes) -> tuple[int, dict, bytes]:
        import urllib.error
        import urllib.request
        pedido = urllib.request.Request(self.url, data=corpo, headers=self.cabecalhos, method="POST")
        try:
            with self.abridor.open(pedido, timeout=self.tempo) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
        except urllib.error.HTTPError as r:
            return r.code, {k.lower(): v for k, v in r.headers.items()}, r.read()

    def repassar(self, linha: str) -> list[dict]:
        """Uma linha da entrada → as mensagens que voltam para a saída (nenhuma, para notificação)."""
        try:
            mensagem = json.loads(linha)
        except ValueError:
            return [_erro_jsonrpc(None, "mensagem que não é JSON")]
        ident = mensagem.get("id") if isinstance(mensagem, dict) else None
        try:
            status, cabecalhos, corpo = self._post(linha.encode("utf-8"))
        except OSError as erro:
            return [_erro_jsonrpc(ident, f"o Estructo não respondeu ({erro.__class__.__name__}); a IA está ligada?")]
        if status == 200 and CABECALHO_SESSAO in cabecalhos:     # só de resposta aceita: um pedido recusado (ex.: o
            self.cabecalhos[CABECALHO_SESSAO] = cabecalhos[CABECALHO_SESSAO]   # `server/discover` antes do
            #                                                                    initialize) abre e fecha uma sessão
        if status == 202:
            return []
        if status != 200:
            return [_erro_jsonrpc(ident, f"HTTP {status} do Estructo: {corpo[:200].decode('utf-8', 'replace')}")]
        if not corpo:
            return []
        try:
            dados = json.loads(corpo)
        except ValueError:
            return [_erro_jsonrpc(ident, "resposta do Estructo que não é JSON")]
        if isinstance(mensagem, dict) and mensagem.get("method") == "initialize" and isinstance(dados, dict):
            versao = (dados.get("result") or {}).get("protocolVersion")
            if versao:
                self.cabecalhos[CABECALHO_VERSAO] = versao
        return dados if isinstance(dados, list) else [dados]

    def rodar(self, entrada=None, saida=None) -> None:
        entrada, saida = entrada or sys.stdin, saida or sys.stdout
        for linha in entrada:
            if not linha.strip():
                continue
            for resposta in self.repassar(linha.strip()):
                saida.write(json.dumps(resposta, ensure_ascii=False) + "\n")
                saida.flush()


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(prog="estructo-mcp-ponte", description=__doc__.splitlines()[0])
    args.add_argument("--conexao", help="arquivo de conexão (padrão: o da pasta do usuário)")
    ns = args.parse_args(argv)
    try:
        conexao = ler_conexao(Path(ns.conexao) if ns.conexao else None)
    except SemSessao as erro:
        print(f"estructo-mcp-ponte: {erro}", file=sys.stderr)
        return 2
    Ponte(conexao).rodar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
