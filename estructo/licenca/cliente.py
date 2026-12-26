"""Conversa com o site EstructoCalc (rotas de `estructocalc-site/app/licenca_estructo.py`), só com a biblioteca padrão.

Endereço: https://estructocalc.com.br; a variável ESTRUCTO_LICENCA_URL troca (teste contra o site local).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

URL_PADRAO = "https://estructocalc.com.br"
TEMPO_LIMITE = 15        # segundos


class SemConexao(OSError):
    """Sem internet ou site fora do ar: vale o comprovante guardado (tolerância de 30 dias)."""


class Recusado(Exception):
    """O site respondeu e recusou (senha errada, sem assinatura, limite de computadores, máquina liberada)."""

    def __init__(self, status: int, mensagem: str, dados: dict | None = None):
        super().__init__(mensagem)
        self.status = status
        self.dados = dados or {}


def url_base() -> str:
    return (os.environ.get("ESTRUCTO_LICENCA_URL") or URL_PADRAO).rstrip("/")


def _post(rota: str, corpo: dict, *, base: str | None = None, abrir=urllib.request.urlopen) -> dict:
    pedido = urllib.request.Request(f"{base or url_base()}/api/estructo/licenca/{rota}",
                                    data=json.dumps(corpo).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "application/json", "User-Agent": "Estructo"})
    try:
        with abrir(pedido, timeout=TEMPO_LIMITE) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        try:
            dados = json.loads(erro.read().decode("utf-8"))
        except (ValueError, OSError):
            dados = {}
        if erro.code >= 500:
            raise SemConexao(dados.get("erro") or f"site indisponível ({erro.code})") from erro
        raise Recusado(erro.code, dados.get("erro") or f"recusado ({erro.code})", dados) from erro
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as erro:
        raise SemConexao(f"sem conexão com o site ({erro})") from erro


def ativar(email: str, senha: str, maquina: str, nome_maquina: str, versao: str, **kw) -> dict:
    return _post("ativar", {"email": email, "senha": senha, "maquina": maquina, "nome_maquina": nome_maquina,
                            "versao": versao}, **kw)


def renovar(maquina: str, token: str, versao: str, **kw) -> dict:
    return _post("renovar", {"maquina": maquina, "token": token, "versao": versao}, **kw)


def liberar(maquina: str, token: str, **kw) -> dict:
    return _post("liberar", {"maquina": maquina, "token": token}, **kw)
