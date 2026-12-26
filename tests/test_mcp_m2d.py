"""M.2d: `capturar_tela`, o PNG do Estructo aberto como o engenheiro vê (janela, planta do modelador, 3D).

Oráculo: o PNG começa pela assinatura do formato (89 50 4E 47 0D 0A 1A 0A, ISO/IEC 15948) e tem o tamanho do
widget capturado (cabeçalho IHDR: largura e altura em big-endian nos bytes 16 a 24).
"""
from __future__ import annotations

import asyncio
import base64
import struct
import threading

from tests.test_mcp_m2b import ligado  # noqa: F401 (fixture)


async def _imagem(url, token, vista):
    from mcp.client import Client
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client
    cliente = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
    async with Client(streamable_http_client(url, http_client=cliente)) as c:
        r = await c.call_tool("capturar_tela", {"vista": vista})
        return r.content[0], r.is_error


def _chamar(qtbot, url, token, vista):
    saida = {}
    t = threading.Thread(target=lambda: saida.setdefault("r", asyncio.run(_imagem(url, token, vista))), daemon=True)
    t.start()
    qtbot.waitUntil(lambda: not t.is_alive(), timeout=180_000)   # volta assim que termina
    return saida["r"]


def _tamanho(png: bytes) -> tuple[int, int]:
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", png[16:24])


def test_capturar_janela_e_planta(qtbot, ligado):  # noqa: F811
    janela, _ed, _tipo, url = ligado
    token = janela.sessao_ia.http.token
    conteudo, erro = _chamar(qtbot, url, token, "janela")
    assert not erro and conteudo.type == "image" and conteudo.mime_type == "image/png"
    png = base64.b64decode(conteudo.data)
    dpr = janela.devicePixelRatioF()
    assert _tamanho(png) == (round(janela.width() * dpr), round(janela.height() * dpr))
    conteudo, erro = _chamar(qtbot, url, token, "planta")
    assert not erro and _tamanho(base64.b64decode(conteudo.data))[0] > 0
    conteudo, erro = _chamar(qtbot, url, token, "mapa")
    assert erro and "vista: use janela, planta, 3d" in conteudo.text


def test_capturar_3d(qtbot, ligado):  # noqa: F811
    janela, _ed, _tipo, url = ligado
    conteudo, erro = _chamar(qtbot, url, janela.sessao_ia.http.token, "3d")
    if [v for v in janela._vistas_3d() if getattr(v, "renderer", None) is not None]:
        assert not erro and _tamanho(base64.b64decode(conteudo.data))[0] > 0
    else:
        assert erro and "nenhuma vista 3D" in conteudo.text
