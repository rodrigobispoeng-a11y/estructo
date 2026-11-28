"""G14V.3 (D-940, decisão do Eng. Rodrigo em 28/11/2026: publicar no site EstructoCalc).

Envia o HTML do viewer ao site (`POST /api/viewers`, PR estructocalc-site#8) e devolve o link curto que vai no QR das
pranchas. O código do link fica num arquivo ao lado do viewer (`<viewer>.html.link`): publicar de novo da mesma pasta
reaproveita o código, e o QR já impresso continua valendo na revisão seguinte.

A senha NÃO fica no repositório nem no projeto: vem da variável de ambiente ESTRUCTO_VIEWER_TOKEN do computador.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

SITE_PADRAO = "https://estructocalc.com.br"
VARIAVEL_TOKEN = "ESTRUCTO_VIEWER_TOKEN"
VARIAVEL_SITE = "ESTRUCTO_VIEWER_SITE"


class ErroPublicacao(RuntimeError):
    pass


def arquivo_link(viewer: str | Path) -> Path:
    viewer = Path(viewer)
    return viewer.with_name(viewer.name + ".link")


def codigo_salvo(viewer: str | Path) -> str | None:
    """Código do link publicado antes para este viewer (None se nunca publicado)."""
    caminho = arquivo_link(viewer)
    if not caminho.is_file():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8")).get("codigo") or None
    except (ValueError, OSError):
        return None


def configurado() -> bool:
    return bool(os.environ.get(VARIAVEL_TOKEN, "").strip())


def publicar_viewer(viewer: str | Path, site: str | None = None, token: str | None = None,
                    abrir=urllib.request.urlopen) -> str:
    """Publica o viewer e devolve o link. `abrir` é trocado nos testes (sem rede)."""
    viewer = Path(viewer)
    token = (token if token is not None else os.environ.get(VARIAVEL_TOKEN, "")).strip()
    if not token:
        raise ErroPublicacao(f"Falta a senha de publicação (variável {VARIAVEL_TOKEN} do computador).")
    site = (site or os.environ.get(VARIAVEL_SITE) or SITE_PADRAO).rstrip("/")
    endereco = f"{site}/api/viewers"
    codigo = codigo_salvo(viewer)
    if codigo:
        endereco += f"?codigo={codigo}"
    pedido = urllib.request.Request(endereco, data=viewer.read_bytes(), method="POST", headers={
        "Content-Type": "text/html; charset=utf-8", "x-viewer-token": token, "User-Agent": "Estructo"})
    try:
        with abrir(pedido, timeout=180) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except Exception as erro:  # rede, 401, 413…: a mensagem vai para a barra de estado
        raise ErroPublicacao(f"Não foi possível publicar no site: {erro}") from erro
    arquivo_link(viewer).write_text(json.dumps({"codigo": dados["codigo"], "url": dados["url"]}), encoding="utf-8")
    return dados["url"]
