"""G14V.12 (08/12/2026): pranchas do viewer no site só com login e senha; o 3D continua aberto.

Pedido do Eng. Rodrigo (08/12/2026 17h39 Cuiabá): «adicionar um sistema de login para que somente pessoas autorizadas
com um login e senha gerado tenham acesso [...] e manter o 3D aberto». Sem rede: o envio ao site é trocado nos testes.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from estructo.bim.viewer import Prancha
from estructo.bim.viewer import publicar as pub

PDF = b"%PDF-1.7\n%%EOF"


class _Resposta:
    def __init__(self, corpo=b"{}"):
        self.corpo = corpo

    def read(self):
        return self.corpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _publicado(tmp_path) -> Path:
    viewer = tmp_path / "obra.html"
    viewer.write_text("<!doctype html>", encoding="utf-8")
    pub.arquivo_link(viewer).write_text(json.dumps({"codigo": "abcdefghijklmnopqr", "url": "https://s/v/abcdefghijklmnopqr"}))
    return viewer


def test_envia_so_os_pdf_e_os_acessos_e_guarda_as_senhas(tmp_path):
    viewer = _publicado(tmp_path)
    (tmp_path / "001 PER.pdf").write_bytes(PDF)
    (tmp_path / "foto.png").write_bytes(b"\x89PNG")
    pedidos = []

    def abrir(pedido, timeout):
        pedidos.append(pedido)
        return _Resposta()
    pranchas = [Prancha("001 PER", tmp_path / "001 PER.pdf"), Prancha("foto", tmp_path / "foto.png")]
    acessos = pub.publicar_pranchas(viewer, pranchas, ["Cliente", "obra"], "https://s", "senha", abrir)
    assert [p.full_url for p in pedidos] == ["https://s/api/viewers/abcdefghijklmnopqr/pranchas/001-PER",
                                             "https://s/api/viewers/abcdefghijklmnopqr/acesso"]
    assert pedidos[0].data == PDF and pedidos[1].get_method() == "PUT"
    corpo = json.loads(pedidos[1].data)
    assert corpo["pranchas"] == [{"nome": "001-PER", "titulo": "001 PER"}]
    assert {u["login"] for u in corpo["usuarios"]} == {"cliente", "obra"}
    assert all(len(s) == 10 and not set(s) & set("0o1li") for s in acessos.values())
    assert pub.acessos_salvos(viewer) == acessos
    # republicar: quem já tinha acesso mantém a senha; o login retirado sai
    acessos2 = pub.publicar_pranchas(viewer, pranchas, ["cliente", "arquiteto"], "https://s", "senha", abrir)
    assert acessos2["cliente"] == acessos["cliente"] and set(acessos2) == {"cliente", "arquiteto"}
    # republicar o 3D mantém os acessos no .link
    pub.publicar_viewer(viewer, "https://s", "senha", lambda p, timeout: _Resposta(json.dumps(
        {"codigo": "abcdefghijklmnopqr", "url": "https://s/v/abcdefghijklmnopqr"}).encode()))
    assert pub.acessos_salvos(viewer) == acessos2


def test_login_invalido_e_sem_codigo_recusam(tmp_path):
    viewer = _publicado(tmp_path)
    with pytest.raises(pub.ErroPublicacao):
        pub.publicar_pranchas(viewer, [], ["com espaço"], "https://s", "senha", lambda p, timeout: _Resposta())
    with pytest.raises(pub.ErroPublicacao):
        pub.publicar_pranchas(tmp_path / "outro.html", [], ["cliente"], "https://s", "senha",
                              lambda p, timeout: _Resposta())


def test_viewer_com_pranchas_no_site_nao_embute_as_folhas(tmp_path):
    from estructo.bim.viewer import html_do_viewer
    from estructo.modelo.arquivo import abrir
    projeto = abrir("exemplos/Edificio-exemplo-3D.estr")
    (tmp_path / "001.pdf").write_bytes(PDF)
    html = html_do_viewer(projeto.edificios[0], [Prancha("Perspectivas", tmp_path / "001.pdf")],
                          projeto=projeto, pranchas_no_site=True)
    dados = json.loads(re.search(r"const D=(\{.*?\});\n", html, re.S).group(1))
    assert dados["login_obra"] == pub.LOGIN_OBRA
    assert dados["pranchas_site"] is True and dados["pranchas"] == [{"titulo": "Perspectivas", "nome": "001",
                                                                     "pdf": True}]
    assert "data:application/pdf" not in html and "pedirLogin" in html
    assert "Carregando as pranchas" in html   # G14V.12b: nada de «Nenhuma prancha» enquanto o site responde


def test_gerar_viewer_com_login_publica_as_pranchas(qtbot, tmp_path, monkeypatch):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO))
    (tmp_path / "001.pdf").write_bytes(PDF)
    monkeypatch.setenv(pub.VARIAVEL_TOKEN, "senha")
    monkeypatch.setattr(pub, "publicar_viewer", lambda c: "https://s/v/abcdefghijklmnopqr")
    chamadas, mostrados = [], []
    monkeypatch.setattr(pub, "publicar_pranchas",
                        lambda c, pr, lg: chamadas.append(([p.caminho.name for p in pr], lg)) or {pub.LOGIN_OBRA: "x" * 10})
    jp.mostrar_acessos_viewer = mostrados.append
    caminho = tmp_path / "obra.html"
    jp.pedir_arquivo_viewer = lambda _s: str(caminho)
    jp.pedir_opcoes_viewer = lambda: {"armaduras": False, "ifc": False, "logins": [pub.LOGIN_OBRA]}
    jp.gerar_viewer(jp.projeto.edificios[0])
    assert chamadas == [(["001.pdf"], [pub.LOGIN_OBRA])]
    assert "data:application/pdf" not in caminho.read_text(encoding="utf-8")
    assert "Senha das pranchas (aba «Pranchas»): xxxxxxxxxx" in mostrados[0]
    from PySide6.QtWidgets import QApplication
    assert "https://s/v/abcdefghijklmnopqr" in QApplication.clipboard().text()
