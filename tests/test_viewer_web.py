"""G14V.1: pacote HTML do visualizador leve. Oráculos por cálculo manual no próprio teste."""
from __future__ import annotations

import base64
import json
import re
import struct
from pathlib import Path

import pytest

from estructo.bim.viewer import Prancha, _nome_da_peca, exportar_viewer, malha_do_solido
from estructo.geometria.solidos import Prisma

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _prisma(contorno, furos=(), z0=0.0, z1=1.0):
    return Prisma("x:p:0", "x", "Pilar", "p", 0, tuple(contorno), tuple(tuple(f) for f in furos), z0, z1)


def test_cubo_unitario_12_triangulos_e_volume_1():
    # cubo 1×1×1: 2 triângulos em cada uma das 6 faces = 12; volume = 1 m³ (cálculo manual)
    m = malha_do_solido(_prisma([(0, 0), (1, 0), (1, 1), (0, 1)]))
    assert len(m.triangulos) == 12
    assert m.volume() == pytest.approx(1.0)


def test_contorno_horario_sai_com_normais_para_fora():
    # mesmo prisma 2×3×0,5 com o contorno horário: volume positivo 2·3·0,5 = 3 m³ só se as faces apontam para fora
    m = malha_do_solido(_prisma([(0, 0), (0, 3), (2, 3), (2, 0)], z0=1.0, z1=1.5))
    assert m.volume() == pytest.approx(3.0)


def test_laje_com_furo_desconta_o_vazio():
    # laje 4×4×0,1 com furo 1×1: (16 − 1)·0,1 = 1,5 m³ (cálculo manual); o furo ganha 4 lados = 8 triângulos
    m = malha_do_solido(_prisma([(0, 0), (4, 0), (4, 4), (0, 4)], [[(1, 1), (1, 2), (2, 2), (2, 1)]], 0, 0.1))
    assert m.volume() == pytest.approx(1.5)
    assert len(m.triangulos) == 2 * 8 + 2 * (4 + 4) * 1


def test_nome_da_peca_legivel():
    assert _nome_da_peca("abc", {"abc": "L3"}) == "L3"
    assert _nome_da_peca("abc#cubeta:17", {"abc": "L3"}) == "L3 · cubeta 17"


def test_pacote_autocontido_com_modelo_e_prancha(tmp_path):
    from estructo.modelo.arquivo import abrir
    png = tmp_path / "EST-01.png"
    png.write_bytes(base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="))
    edificio = abrir(EXEMPLO).edificios[0]
    destino = exportar_viewer(edificio, tmp_path / "viewer.html", [Prancha("EST-01", png)], obra="Obra teste")
    texto = destino.read_text(encoding="utf-8")
    # sem dependência externa: nenhum script, folha ou imagem de fora do arquivo
    assert not re.search(r'<(script|link|img)[^>]+(src|href)="https?:', texto)
    dados = json.loads(re.search(r"const D=(\{.*?\});\n", texto, re.S).group(1))
    assert dados["obra"] == "Obra teste"
    assert dados["pranchas"][0]["uri"].startswith("data:image/png;base64,")
    assert len(dados["pecas"]) > 50
    tipos = {p["tipo"] for p in dados["pecas"]}
    assert {"Pilar", "Viga", "Laje"} <= tipos
    # malha decodificável: índices dentro dos vértices e múltiplos de 3
    for p in dados["pecas"]:
        v = base64.b64decode(p["v"])
        ix = struct.unpack(f"<{len(base64.b64decode(p['i'])) // 4}I", base64.b64decode(p["i"]))
        assert len(ix) % 3 == 0 and max(ix) < len(v) // 12
    # nomes legíveis (P1, V1…), não identificadores internos
    assert not any(re.fullmatch(r"[0-9a-f-]{36}", p["elemento"]) for p in dados["pecas"])


def test_pranchas_da_pasta_em_ordem_e_pdf_vence_imagem(tmp_path):
    from estructo.bim.viewer import pranchas_da_pasta
    for nome in ("EST-02.pdf", "EST-01.pdf", "EST-01.png", "foto.jpg", "notas.txt", "viewer.html"):
        (tmp_path / nome).write_bytes(b"x")
    pr = pranchas_da_pasta(tmp_path)
    assert [(p.titulo, p.caminho.suffix) for p in pr] == [("EST-01", ".pdf"), ("EST-02", ".pdf"), ("foto", ".jpg")]
    assert pranchas_da_pasta(tmp_path / "nao-existe") == []


def test_botao_emitir_gera_viewer_com_as_folhas_da_pasta(qtbot, tmp_path):
    from estructo.modelo import arquivo
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    from estructo_ui.tema import caminho_icone
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    emitir = next(a for et in ETAPAS for a in et.abas if a.nome == "Emitir")
    assert "documentacao.gerar_viewer" in [i.id for g in emitir.grupos for i in g.itens]
    assert jp.registro.implementado("documentacao.gerar_viewer") and DICAS_BOTOES["documentacao.gerar_viewer"]
    assert caminho_icone("gerar_viewer").exists()
    (tmp_path / "EST-01.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    caminho = str(tmp_path / "obra.html")
    jp.pedir_arquivo_viewer = lambda _s: caminho
    assert jp.gerar_viewer(jp.projeto.edificios[0]) == caminho
    dados = json.loads(re.search(r"const D=(\{.*?\});\n", Path(caminho).read_text(encoding="utf-8"), re.S).group(1))
    assert [p["titulo"] for p in dados["pranchas"]] == ["EST-01"] and dados["pranchas"][0]["pdf"]
    assert dados["pecas"]


def test_arestas_vivas_sem_diagonais():
    # cubo: 12 arestas (cálculo manual); as 6 diagonais das faces são coplanares e ficam de fora
    assert len(malha_do_solido(_prisma([(0, 0), (1, 0), (1, 1), (0, 1)])).arestas_vivas()) == 12
    # laje com furo quadrado: 12 arestas do contorno + 12 do furo = 24
    m = malha_do_solido(_prisma([(0, 0), (4, 0), (4, 4), (0, 4)], [[(1, 1), (1, 2), (2, 2), (2, 1)]], 0, 0.1))
    assert len(m.arestas_vivas()) == 24


class _Resposta:
    def __init__(self, corpo):
        self.corpo = corpo

    def read(self):
        return self.corpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_publicar_no_site_guarda_o_codigo_e_reaproveita_o_link(tmp_path):
    from estructo.bim.viewer.publicar import ErroPublicacao, codigo_salvo, publicar_viewer
    viewer = tmp_path / "obra.html"
    viewer.write_text("<!doctype html><p>x</p>", encoding="utf-8")
    pedidos = []

    def abrir(pedido, timeout):
        pedidos.append(pedido)
        return _Resposta(json.dumps({"codigo": "abcdefghijklmnopqr", "url": "https://site/v/abcdefghijklmnopqr"})
                         .encode())

    assert publicar_viewer(viewer, "https://site/", "senha", abrir) == "https://site/v/abcdefghijklmnopqr"
    assert pedidos[0].full_url == "https://site/api/viewers" and pedidos[0].get_header("X-viewer-token") == "senha"
    assert codigo_salvo(viewer) == "abcdefghijklmnopqr"
    publicar_viewer(viewer, "https://site", "senha", abrir)
    assert pedidos[1].full_url == "https://site/api/viewers?codigo=abcdefghijklmnopqr"
    with pytest.raises(ErroPublicacao):
        publicar_viewer(viewer, "https://site", "", abrir)


def test_gerar_viewer_publica_quando_ha_senha(qtbot, tmp_path, monkeypatch):
    from estructo.bim.viewer import publicar as pub
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    monkeypatch.setenv(pub.VARIAVEL_TOKEN, "senha")
    monkeypatch.setattr(pub, "publicar_viewer", lambda c: "https://site/v/abcdefghijklmnopqr")
    caminho = str(tmp_path / "obra.html")
    jp.pedir_arquivo_viewer = lambda _s: caminho
    jp.gerar_viewer(jp.projeto.edificios[0])
    from PySide6.QtWidgets import QApplication
    assert QApplication.clipboard().text() == "https://site/v/abcdefghijklmnopqr"
    # o link vai para o QR da folha de perspectivas (G.10b4); publicar de novo com o mesmo link não muda nada
    from estructo import perspectiva as pv

    def link():
        return pv.EstiloPerspectiva.de_dict(jp.projeto.criterios_pranchas.estilo_perspectiva or None).link_modelo
    assert link() == "https://site/v/abcdefghijklmnopqr"
    assert jp.ligar_qr_ao_viewer("https://site/v/abcdefghijklmnopqr") is False
