"""M.2b (ADR-0008, 3): o servidor MCP por HTTP só em 127.0.0.1, num thread próprio. Sem Qt.

- Porta livre escolhida na hora (soquete preso em 127.0.0.1:0 antes de subir o uvicorn); nunca outra interface.
- Token aleatório por sessão: o cliente manda `Authorization: Bearer <token>`; sem ele, 401 antes de chegar ao MCP.
- Proteção contra DNS rebinding do SDK (Host e Origin só de 127.0.0.1 e localhost).
- A porta e o token vão para um arquivo na pasta do usuário, legível só por ele (`gravar_conexao`); o arquivo some
  quando o servidor para.

O thread só fala MCP; o que mexe no modelo vai para o dono do modelo pelo `despachar` de `criar_servidor`.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import socket
import threading
import time
from pathlib import Path

CAMINHO_MCP = "/mcp"
NOME_ARQUIVO_CONEXAO = "mcp-sessao.json"


def pasta_do_usuario() -> Path:
    """Pasta de dados do Estructo do usuário (APPDATA no Windows; ~/.estructo nos demais)."""
    base = os.environ.get("APPDATA")
    return (Path(base) / "Estructo") if base else (Path.home() / ".estructo")


class _ExigeToken:
    """Middleware ASGI: só passa pedido HTTP com o token da sessão (comparação em tempo constante)."""

    def __init__(self, app, token: str) -> None:
        self.app, self._esperado = app, f"Bearer {token}".encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            recebido = dict(scope.get("headers") or []).get(b"authorization", b"")
            if not hmac.compare_digest(recebido, self._esperado):
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
                await send({"type": "http.response.body", "body": "token ausente ou inválido".encode()})
                return
        await self.app(scope, receive, send)


class ServidorHTTPLocal:
    """Hospeda um `MCPServer` em http://127.0.0.1:<porta>/mcp num thread de fundo."""

    def __init__(self, servidor, token: str | None = None) -> None:
        self.servidor = servidor
        self.token = token or secrets.token_urlsafe(32)
        self.porta: int | None = None
        self._uvicorn = None
        self._thread: threading.Thread | None = None
        self._arquivo: Path | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.porta}{CAMINHO_MCP}"

    @property
    def ligado(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _app(self):
        from mcp.server.transport_security import TransportSecuritySettings
        seguranca = TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                              allowed_hosts=["127.0.0.1:*", "localhost:*"],
                                              allowed_origins=["http://127.0.0.1:*", "http://localhost:*"])
        return _ExigeToken(self.servidor.streamable_http_app(streamable_http_path=CAMINHO_MCP, json_response=True,
                                                             transport_security=seguranca, host="127.0.0.1"),
                           self.token)

    def iniciar(self, espera: float = 10.0) -> None:
        import uvicorn
        if self.ligado:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        self.porta = sock.getsockname()[1]
        config = uvicorn.Config(self._app(), log_level="warning", lifespan="on")
        self._uvicorn = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._uvicorn.run, kwargs={"sockets": [sock]},
                                        name="estructo-mcp-http", daemon=True)
        self._thread.start()
        limite = time.monotonic() + espera
        while self._thread.is_alive() and not self._uvicorn.started and time.monotonic() < limite:
            time.sleep(0.02)
        if not self._uvicorn.started:
            self.parar()
            raise RuntimeError("o servidor MCP não subiu")

    def parar(self, espera: float = 10.0) -> None:
        if self._uvicorn is not None:
            self._uvicorn.should_exit = True
        if self._thread is not None:
            self._thread.join(espera)
        self._thread = None
        self.apagar_conexao()

    # --- arquivo de conexão ------------------------------------------------------------------------------------------
    def gravar_conexao(self, pasta: Path | None = None) -> Path:
        """{url, token, pid} num arquivo só do usuário (0600 onde o sistema respeita; no Windows, a pasta do perfil)."""
        pasta = Path(pasta or pasta_do_usuario())
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / NOME_ARQUIVO_CONEXAO
        fd = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        if hasattr(os, "fchmod"):                    # arquivo que já existia mantém a permissão antiga sem isto
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"url": self.url, "token": self.token, "pid": os.getpid()}, f)
        self._arquivo = destino
        return destino

    def apagar_conexao(self) -> None:
        """Apaga o arquivo só se ainda for desta instância (outro Estructo aberto pode ter gravado o dele por cima)."""
        if self._arquivo is not None:
            try:
                dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
                if dados.get("token") == self.token:
                    self._arquivo.unlink(missing_ok=True)
            except (OSError, ValueError):
                pass
            self._arquivo = None
