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
    """Sem internet ou site fora do ar: vale o comprovante guardado (24 horas; D-923)."""


class Recusado(Exception):
    """O site respondeu e recusou (senha errada, licença ocupada, bloqueada, desinstalada, teste já usado). `codigo` vem
    do site; sem ele, a recusa pode ser de um proxy da rede, não da licença."""

    def __init__(self, status: int, mensagem: str, dados: dict | None = None):
        super().__init__(mensagem)
        self.status = status
        self.dados = dados or {}
        self.codigo = str(self.dados.get("codigo") or "")


def url_base() -> str:
    return (os.environ.get("ESTRUCTO_LICENCA_URL") or URL_PADRAO).rstrip("/")


def _post(rota: str, corpo: dict, *, base: str | None = None, abrir=urllib.request.urlopen,
          tempo: float = TEMPO_LIMITE) -> dict:
    pedido = urllib.request.Request(f"{base or url_base()}/api/estructo/licenca/{rota}",
                                    data=json.dumps(corpo).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "application/json", "User-Agent": "Estructo"})
    try:
        with abrir(pedido, timeout=tempo) as resposta:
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


def entrar(email: str, senha: str, maquina: str, **kw) -> dict:
    """{sessao, email, licencas, teste}; a senha só passa por aqui, nunca é guardada."""
    return _post("entrar", {"email": email, "senha": senha, "maquina": maquina}, **kw)


def listar(sessao: str, maquina: str, **kw) -> dict:
    return _post("listar", {"sessao": sessao, "maquina": maquina}, **kw)


def instalar(sessao: str, serie: str, maquina: str, nome_maquina: str, versao: str, assumir: bool, **kw) -> dict:
    """`assumir`: a licença está aberta em outro computador e a pessoa escolheu usar aqui."""
    return _post("instalar", {"sessao": sessao, "serie": serie, "maquina": maquina, "nome_maquina": nome_maquina,
                              "versao": versao, "assumir": assumir}, **kw)


def testar(sessao: str, maquina: str, nome_maquina: str, **kw) -> dict:
    return _post("testar", {"sessao": sessao, "maquina": maquina, "nome_maquina": nome_maquina}, **kw)


def desinstalar(sessao: str, serie: str, maquina: str | None, **kw) -> dict:
    """`maquina` None: de todos os computadores."""
    return _post("desinstalar", {"sessao": sessao, "serie": serie, "maquina": maquina}, **kw)


def renovar(maquina: str, token: str, versao: str, assumir: bool, **kw) -> dict:
    return _post("renovar", {"maquina": maquina, "token": token, "versao": versao, "assumir": assumir}, **kw)


def fechar(maquina: str, token: str, **kw) -> dict:
    """O programa fechou: a licença fica livre para outro computador."""
    return _post("fechar", {"maquina": maquina, "token": token}, **kw)
