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
    # G14V.13 (09/12/2026): com os IFC da coordenação o arquivo cresce; acima do limite do site (45 MB), avisar antes
    # de enviar, em vez do 413 do site
    from estructo.bim.viewer.coordenacao import LIMITE_SITE, tamanho_mb
    if viewer.stat().st_size > LIMITE_SITE:
        raise ErroPublicacao(f"O viewer tem {tamanho_mb(viewer.stat().st_size)}, acima do limite de "
                             f"{tamanho_mb(LIMITE_SITE)} do site: ficou só no arquivo. Tire algum IFC da coordenação "
                             "ou as armaduras e gere de novo.")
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
    usuarios = [{"login": k, "senha": v} for k, v in acessos_salvos(viewer).items()]   # G14V.12: guarda os acessos
    arquivo_link(viewer).write_text(json.dumps({"codigo": dados["codigo"], "url": dados["url"], "usuarios": usuarios},
                                               ensure_ascii=False), encoding="utf-8")
    return dados["url"]


# --- G14V.12 (08/12/2026): pranchas no site só com login e senha; o 3D continua aberto ------------------------------
# Pedido do Eng. Rodrigo (08/12/2026 17h39 Cuiabá): «adicionar um sistema de login para que somente pessoas
# autorizadas com um login e senha gerado tenham acesso [...] e manter o 3D aberto». O viewer publicado leva só o 3D;
# as folhas PDF vão uma a uma para o depósito privado do site (estructocalc-site#10), com a lista de logins. O site
# guarda só o hash das senhas; as senhas em claro ficam no arquivo `.link` ao lado do viewer, no computador do
# escritório, para o engenheiro repassá-las (e para a mesma pessoa manter a senha nas próximas publicações).
import re as _re
import secrets as _secrets

# Decisão do Eng. Rodrigo (08/12/2026, cartão): UMA senha por obra. O site aceita uma lista de logins (o login por
# pessoa fica pronto para depois); com a senha por obra, o login é sempre este e o viewer pede só a senha.
LOGIN_OBRA = "obra"
LOGIN_VALIDO = _re.compile(r"[a-z0-9._@-]{1,64}")
_LETRAS_SENHA = "abcdefghjkmnpqrstuvwxyz23456789"     # sem 0/o, 1/l/i: a senha é ditada ou digitada do papel


def gerar_senha(n: int = 10) -> str:
    return "".join(_secrets.choice(_LETRAS_SENHA) for _ in range(n))


def nome_no_site(caminho: str | Path) -> str:
    """O nome da prancha no site (letras, números, ponto, hífen e sublinhado; até 120)."""
    nome = _re.sub(r"[^A-Za-z0-9._-]+", "-", Path(caminho).stem).strip("-._") or "prancha"
    return nome[:120]


def pranchas_no_site(pranchas) -> list[tuple]:
    """[(prancha, nome no site)] das folhas PDF, com os nomes repetidos desfeitos (o viewer e o site usam os mesmos)."""
    saida, usados = [], set()
    for pr in pranchas:
        if Path(pr.caminho).suffix.lower() != ".pdf":
            continue
        nome = nome_no_site(pr.caminho)
        while nome in usados:
            nome += "-2"
        usados.add(nome)
        saida.append((pr, nome))
    return saida


def acessos_salvos(viewer: str | Path) -> dict[str, str]:
    """{login: senha} gravados no `.link` do viewer (vazio se nunca publicado com login)."""
    caminho = arquivo_link(viewer)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}
    except (ValueError, OSError):
        return {}
    return {str(u["login"]): str(u["senha"]) for u in dados.get("usuarios", []) if u.get("login") and u.get("senha")}


def acessos_para(viewer: str | Path, logins) -> dict[str, str]:
    """Os logins pedidos com a senha que já tinham (a pessoa não perde o acesso) ou uma senha nova."""
    salvos = acessos_salvos(viewer)
    saida = {}
    for login in logins:
        login = str(login).strip().lower()
        if not login:
            continue
        if not LOGIN_VALIDO.fullmatch(login):
            raise ErroPublicacao(f"Login inválido: «{login}» (letras, números, ponto, hífen, @ e sublinhado).")
        saida[login] = salvos.get(login) or gerar_senha()
    return saida


def _pedido(endereco: str, dados: bytes, metodo: str, tipo: str, token: str):
    return urllib.request.Request(endereco, data=dados, method=metodo, headers={
        "Content-Type": tipo, "x-viewer-token": token, "User-Agent": "Estructo"})


def publicar_pranchas(viewer: str | Path, pranchas, logins, site: str | None = None, token: str | None = None,
                      abrir=urllib.request.urlopen) -> dict[str, str]:
    """Envia as folhas PDF do viewer já publicado e a lista de acessos; devolve {login: senha}. `pranchas`: a lista
    de `Prancha` (título, caminho); só os PDF vão ao site."""
    viewer = Path(viewer)
    token = (token if token is not None else os.environ.get(VARIAVEL_TOKEN, "")).strip()
    site = (site or os.environ.get(VARIAVEL_SITE) or SITE_PADRAO).rstrip("/")
    codigo = codigo_salvo(viewer)
    if not token or not codigo:
        raise ErroPublicacao("Publique o viewer antes das pranchas (falta a senha do site ou o código do link).")
    acessos = acessos_para(viewer, logins)
    lista = []
    try:
        for pr, nome in pranchas_no_site(pranchas):
            with abrir(_pedido(f"{site}/api/viewers/{codigo}/pranchas/{nome}", Path(pr.caminho).read_bytes(),
                               "POST", "application/pdf", token), timeout=180) as r:
                r.read()
            lista.append({"nome": nome, "titulo": pr.titulo})
        corpo = json.dumps({"pranchas": lista, "usuarios": [{"login": k, "senha": v} for k, v in acessos.items()]})
        with abrir(_pedido(f"{site}/api/viewers/{codigo}/acesso", corpo.encode("utf-8"), "PUT", "application/json",
                           token), timeout=60) as r:
            r.read()
    except Exception as erro:  # rede, 401, 413, 422…: a mensagem vai para a barra de estado
        raise ErroPublicacao(f"Não foi possível publicar as pranchas no site: {erro}") from erro
    dados = json.loads(arquivo_link(viewer).read_text(encoding="utf-8"))
    dados["usuarios"] = [{"login": k, "senha": v} for k, v in acessos.items()]
    arquivo_link(viewer).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return acessos
