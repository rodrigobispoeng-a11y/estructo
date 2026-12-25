"""G14V.1: pacote HTML do visualizador leve. Oráculos por cálculo manual no próprio teste."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest

import numpy as np

from estructo.bim.viewer import Prancha, _nome_da_peca, exportar_viewer, malha_do_solido, pecas_da_geometria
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
    for v, ix, _a in pecas_da_geometria(dados):
        assert len(ix) % 3 == 0 and max(ix) < len(v)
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
    emitir = next(a for et in ETAPAS for a in et.abas if a.nome == "Documentação")   # R.13: era a aba Emitir
    assert "documentacao.gerar_viewer" in [i.id for g in emitir.grupos for i in g.itens]
    assert jp.registro.implementado("documentacao.gerar_viewer") and DICAS_BOTOES["documentacao.gerar_viewer"]
    assert caminho_icone("gerar_viewer").exists()
    (tmp_path / "EST-01.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    caminho = str(tmp_path / "obra.html")
    jp.pedir_arquivo_viewer = lambda _s: caminho
    jp.pedir_opcoes_viewer = lambda: {"armaduras": False, "ifc": False}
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
    jp.pedir_opcoes_viewer = lambda: {"armaduras": False, "ifc": False}
    jp.gerar_viewer(jp.projeto.edificios[0])
    from PySide6.QtWidgets import QApplication
    assert QApplication.clipboard().text() == "https://site/v/abcdefghijklmnopqr"
    # o link vai para o QR da folha de perspectivas (G.10b4); publicar de novo com o mesmo link não muda nada
    from estructo import perspectiva as pv

    def link():
        return pv.EstiloPerspectiva.de_dict(jp.projeto.criterios_pranchas.estilo_perspectiva or None).link_modelo
    assert link() == "https://site/v/abcdefghijklmnopqr"
    assert jp.ligar_qr_ao_viewer("https://site/v/abcdefghijklmnopqr") is False


# ------------------------------------------------------------------ 04/12/2026: viewer igual à vista 3D, fichas e opções
def _dados(caminho):
    return json.loads(re.search(r"const D=(\{.*?\});\n", Path(caminho).read_text(encoding="utf-8"), re.S).group(1))


@pytest.fixture(scope="module")
def exemplo():
    from estructo.modelo.arquivo import abrir
    return abrir(EXEMPLO)


def test_viewer_tem_as_pecas_e_as_arestas_da_vista_3d(exemplo):
    # oráculo: a própria cena da vista 3D (mesmos sólidos recortados) e a regra de arestas do renderer VTK
    # (`malha3d._peca`); a cubeta é vazio depois da desforma e fica de fora nos dois (TIPOS_FORA_DO_TRIMBLE)
    from estructo.bim.viewer import TIPOS_FORA, dados_do_modelo
    from estructo.cena3d import Cena3D
    from estructo.geometria.malha3d import _peca
    ed = exemplo.edificios[0]
    cena = Cena3D()
    cena.carregar(ed)
    esperadas = {p.id: p for p in cena.exibidos.values() if p.tipo not in TIPOS_FORA}
    dados = dados_do_modelo(ed, projeto=exemplo)
    assert {p["id"] for p in dados["pecas"]} == set(esperadas)
    for peca, (v, ix, ar) in zip(dados["pecas"], pecas_da_geometria(dados)):
        m, t, a = _peca(esperadas[peca["id"]])
        # G14V.6: o bloco compactado devolve o float32 e os índices de cada peça sem perda nenhuma
        assert np.array_equal(v, np.asarray(m, dtype=np.float32).reshape(-1, 3))
        assert np.array_equal(ix, np.asarray(t).reshape(-1)) and np.array_equal(ar, np.asarray(a).reshape(-1))


def test_aparencia_e_camera_iguais_as_da_vista_3d():
    from estructo.bim.viewer import APARENCIA, CAMERA, TIPOS_FORA
    from estructo_ui.vista3d import janela, renderer_vtk as r
    assert TIPOS_FORA == r.TIPOS_FORA_DO_TRIMBLE
    assert (APARENCIA["ambiente"], APARENCIA["difusa"], APARENCIA["luz"], APARENCIA["rasante"],
            APARENCIA["potencia"], APARENCIA["fator_aresta"]) == (
        r.AMBIENTE_TRIMBLE, r.DIFUSA_TRIMBLE, r.LUZ_TRIMBLE, r.BRILHO_RASANTE_TRIMBLE, r.POTENCIA_RASANTE_TRIMBLE,
        r.FATOR_ARESTA_TRIMBLE)
    assert APARENCIA["fundo"] == r.COR_FUNDO and APARENCIA["face_selecao"] == r.COR_SELECAO_FACE
    assert APARENCIA["contorno_selecao"] == r.COR_SELECAO_CONTORNO
    assert (CAMERA["azimute"], CAMERA["elevacao"], CAMERA["campo"], CAMERA["distancia"]) == (
        janela.AXON_AZIMUTE, janela.AXON_ELEVACAO, janela.AXON_CAMPO, janela.AXON_DISTANCIA)


def test_cor_do_estilo_do_projeto_vai_para_o_viewer(exemplo):
    import copy

    from estructo.bim.viewer import dados_do_modelo
    projeto = copy.deepcopy(exemplo)
    projeto.estilo_3d.cores["Pilar"] = (1.0, 0.0, 0.0)
    projeto.estilo_3d.opacidades["Laje"] = 0.5
    dados = dados_do_modelo(projeto.edificios[0], projeto=projeto)
    assert all(p["cor"] == [1.0, 0.0, 0.0] for p in dados["pecas"] if p["tipo"] == "Pilar")
    assert all(p["op"] == 0.5 for p in dados["pecas"] if p["tipo"] == "Laje")


def test_ficha_do_pilar_com_concreto_e_forma(exemplo):
    # cálculo manual: P1 do Tipo, 20 × 40 cm, lance de 3,00 m (o pilar vence o encontro, fica inteiro):
    # concreto 0,20 · 0,40 · 3,00 = 0,240 m³; fôrma = perímetro · altura = 2 · (0,20 + 0,40) · 3,00 = 3,60 m²
    from estructo.bim.viewer import dados_do_modelo
    dados = dados_do_modelo(exemplo.edificios[0], projeto=exemplo)
    ficha = next(f for f in dados["fichas"].values() if f["nome"] == "P1" and f["tipo"] == "Pilar"
                 and dict(f["grupos"][-1][1])["Pavimento"] == "Tipo")
    assert ficha["descricao"] == "Pilar retangular 20 × 40 cm"
    quant = dict(ficha["grupos"][0][1])
    assert quant["Volume de concreto"] == "0,240 m³" and quant["Área de fôrma"] == "3,60 m²"
    assert dict(ficha["grupos"][1][1])["Concreto"].startswith("C30")
    # toda peça aponta para uma ficha
    assert all(p["e"] in dados["fichas"] for p in dados["pecas"])


def test_projeto_mostra_o_cliente_sem_cpf():
    from estructo.bim.viewer.informacoes import projeto as cartoes
    from estructo.modelo import Edificio, Obra, Projeto
    proj = Projeto(obra=Obra(nome="Residencial X", clientes=["Fulano de Tal | 123.456.789-09"], cidade="Cuiabá",
                             uf="MT", autores=["Eng. Fulano | CREA 1234/D"]))
    texto = json.dumps(cartoes(Edificio(), proj), ensure_ascii=False)
    assert "Fulano de Tal" in texto and "123.456.789-09" not in texto
    assert "Cuiabá - MT" in texto and "CREA 1234/D" in texto


@pytest.mark.lento
def test_armaduras_e_ifc_embutidos(exemplo, tmp_path):
    import gzip
    destino = exportar_viewer(exemplo.edificios[0], tmp_path / "v.html", projeto=exemplo, armaduras=True, ifc=True)
    dados = _dados(destino)
    b = dados["barras"]
    assert b and len(b["n"]) == len(b["d"]) == len(b["k"]) == len(b["pos"])
    assert len(base64.b64decode(b["p"])) == 12 * sum(b["n"])
    assert set(b["chaves"]) <= set(dados["fichas"])
    assert any(g[0] == "Armadura" for f in dados["fichas"].values() for g in f["grupos"])
    ifc = gzip.decompress(base64.b64decode(dados["ifc"]["gz"]))
    assert ifc.startswith(b"ISO-10303-21") and len(ifc) == dados["ifc"]["tamanho"]
    assert b"IfcReinforcingBar".upper() in ifc.upper()


def test_gerar_viewer_pede_as_opcoes(qtbot, tmp_path):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    caminho = str(tmp_path / "obra.html")
    jp.pedir_arquivo_viewer = lambda _s: caminho
    jp.pedir_opcoes_viewer = lambda: None                  # cancelou: nada gravado
    assert jp.gerar_viewer(jp.projeto.edificios[0]) is None and not Path(caminho).exists()
    jp.pedir_opcoes_viewer = lambda: {"armaduras": False, "ifc": True}
    assert jp.gerar_viewer(jp.projeto.edificios[0]) == caminho
    dados = _dados(caminho)
    assert dados["ifc"]["nome"].endswith(".ifc") and dados["barras"] is None
