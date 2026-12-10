"""G14V.13 (pedido do Eng. Rodrigo, 09/12/2026): «Gerar viewer» leva também os IFC da coordenação escolhidos numa lista,
e o viewer deixa mostrar, esconder, pintar e deixar transparente cada um.

Oráculos à mão:
- Parede do IFC de teste (`test_ifc_disciplinas.IFC_PAREDE_MM`): caixa 2000 × 1000 × 3000 mm em x = 10 000 mm, arquivo em
  MILÍMETROS. Em m a caixa vai de (9; −0,5; 0) a (11; 0,5; 3). Uma caixa soldada tem 8 vértices, 12 triângulos (6 faces ×
  2) e 12 arestas vivas (as 6 diagonais ficam em faces planas, ângulo 0°). A quantização em 16 bits reproduz cada canto
  com erro ≤ meio passo = lado / 65 535 / 2 (2 m / 131 070 ≈ 1,5e-5 m em x). A cor é a que a leitura do IFC dá ao
  elemento (a parede não tem estilo; o IfcOpenShell põe o material padrão dele); malha sem cor nenhuma sai no cinza
  0,8 → round(0,8 × 255) = 204 = #CCCCCC, com trechos juntando as malhas seguidas da mesma cor.
- Arestas vivas: quadrado plano partido em 2 triângulos → 4 arestas (a diagonal é dobra de 0°). Dobrado a 90° na
  diagonal → 5. Dobrado 10° (< 30°) → 4.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("ifcopenshell")

from tests.test_ifc_disciplinas import IFC_PAREDE_MM  # noqa: E402


def _dados(html: str) -> dict:
    return json.loads(re.search(r"const D=(\{.*?\});\n", html, re.S).group(1))


def _desgz(s: str, tipo) -> np.ndarray:
    import base64
    import gzip
    return np.frombuffer(gzip.decompress(base64.b64decode(s)), dtype=tipo)


@pytest.fixture
def ifc_arq(tmp_path):
    caminho = tmp_path / "Projeto-ARQ-R01.ifc"
    caminho.write_text(IFC_PAREDE_MM, encoding="ascii")
    return caminho


def test_arestas_vivas_do_quadrado_plano_e_dobrado():
    from estructo.bim.viewer.coordenacao import arestas_vivas
    tri = np.array([(0, 1, 2), (0, 2, 3)])
    plano = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], float)
    assert len(arestas_vivas(plano, tri)) == 4
    dobrado = plano.copy()
    dobrado[3] = (0.5, 0.5, math.sqrt(0.5))          # 4º canto girado 90° em torno da diagonal 0–2
    assert len(arestas_vivas(dobrado, tri)) == 5
    pouco = plano.copy()
    th = math.radians(10)                             # o mesmo canto girado só 10° em torno da diagonal
    pouco[3] = (0.5 - 0.5 * math.cos(th), 0.5 + 0.5 * math.cos(th), math.sqrt(0.5) * math.sin(th))
    assert len(arestas_vivas(pouco, tri)) == 4


def test_codificacao_volta_ao_original():
    from estructo.bim.viewer import coordenacao as co
    rng = np.random.default_rng(7)
    q = rng.integers(0, 65536, size=(500, 3)).astype(np.uint16)
    assert (co.decodificar_vertices(co.codificar_vertices(q), 500) == q).all()
    ix = rng.integers(0, 2**31 - 1, size=999)
    assert (co.decodificar_indices(co.codificar_indices(ix)) == ix).all()
    assert co.decodificar_indices(co.codificar_indices([0, 1, 2, 2, 3, 1])).tolist() == [0, 1, 2, 2, 3, 1]


def test_soldar_tira_repetidos_e_degenerados():
    from estructo.bim.viewer.coordenacao import soldar_e_quantizar
    v = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0), (1, 1, 0), (0, 1, 0), (1, 0, 0)], float)
    t = np.array([(0, 1, 2), (3, 4, 5), (1, 6, 2)])          # o 3º tem dois cantos no mesmo ponto
    q, tri, manter, lo, passo = soldar_e_quantizar(v, t)
    assert len(q) == 4 and len(tri) == 2 and manter.tolist() == [True, True, False]
    assert tri.tolist() == [[0, 1, 2], [0, 2, 3]]          # numerados na ordem da 1ª aparição
    assert q.tolist() == [[0, 0, 0], [65535, 0, 0], [65535, 65535, 0], [0, 65535, 0]]


def test_camada_da_parede_bate_com_a_caixa(ifc_arq):
    from estructo.bim.leitura_ifc import ler_ifc
    from estructo.bim.viewer.coordenacao import camada
    from estructo.modelo.modelos_ifc import novo_modelo
    m = novo_modelo(str(ifc_arq), "EST × ARQ", "Arquitetura")
    c = camada(m, ler_ifc(str(ifc_arq)))
    assert (c["nv"], c["nt"], c["na"], c["elementos"]) == (8, 12, 12, 1)
    from estructo.bim.viewer.coordenacao import decodificar_indices, decodificar_vertices
    q = decodificar_vertices(_desgz(c["v"], "<u2"), c["nv"]).astype(float)
    pts = np.array(c["lo"]) + q * np.array(c["passo"])
    assert pts.min(axis=0) == pytest.approx((9.0, -0.5, 0.0), abs=2e-5)
    assert pts.max(axis=0) == pytest.approx((11.0, 0.5, 3.0), abs=5e-5)
    ix = decodificar_indices(_desgz(c["i"], np.uint8))
    assert len(ix) == 36 and ix.min() == 0 and ix.max() == 7 and len(decodificar_indices(_desgz(c["a"], np.uint8))) == 24
    cor = ler_ifc(str(ifc_arq))[0].cor
    assert c["cores"] == [[12, "#" + "".join(f"{round(x * 255):02X}" for x in cor)]]
    # estilo do ModeloIFC como estado inicial: arquitetura 35 % opaca, cor da disciplina, visível, com arestas
    assert (c["cor"], c["op"], c["visivel"], c["arestas"]) == ("#D9CBB0", 0.35, True, True)


def test_trechos_de_cor_sem_estilo_e_juntados():
    from estructo.bim.leitura_ifc import MalhaIFC
    from estructo.bim.viewer.coordenacao import camada
    from estructo.modelo.modelos_ifc import ModeloIFC
    v = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0)], float)
    t = np.array([(0, 1, 2)])
    malhas = [MalhaIFC("IfcWall", "a", "a", v, t), MalhaIFC("IfcWall", "b", "b", v + 2, t),
              MalhaIFC("IfcPipeSegment", "c", "c", v + 4, t, (1.0, 0.0, 0.0))]
    c = camada(ModeloIFC(id="x", caminho="x.ifc"), malhas)
    assert c["cores"] == [[2, "#CCCCCC"], [1, "#FF0000"]] and c["nt"] == 3


def test_viewer_leva_so_os_ifc_escolhidos(ifc_arq, tmp_path):
    from estructo.bim.viewer import html_do_viewer
    from estructo.modelo import arquivo
    from estructo.modelo.modelos_ifc import ModeloIFC
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    ed = projeto.edificios[0]
    ed.modelos_ifc = [ModeloIFC(id="arq", caminho=ifc_arq.name, disciplina="EST × ARQ", nome="ARQ"),
                      ModeloIFC(id="hid", caminho=str(ifc_arq), disciplina="EST × HID", nome="HID", cor="#3D8BD9"),
                      ModeloIFC(id="sumiu", caminho="nao-existe.ifc", disciplina="EST × ELE", nome="ELE")]
    avisos: list = []
    d = _dados(html_do_viewer(ed, projeto=projeto, coordenacao=["arq", "sumiu"], pasta_projeto=str(tmp_path),
                              avisos=avisos))
    assert [c["id"] for c in d["coordenacao"]] == ["arq"]           # caminho relativo resolvido pela pasta do projeto
    assert any("ELE" in a for a in avisos)
    assert _dados(html_do_viewer(ed, projeto=projeto))["coordenacao"] == []
    html = html_do_viewer(ed, projeto=projeto, coordenacao=["hid"], pasta_projeto=str(tmp_path))
    assert _dados(html)["coordenacao"][0]["cor"] == "#3D8BD9"
    assert 'id="p-coord"' in html and "carregarCoord" in html
    assert 'class="botao ver"' in html          # «Aproximar» de cada IFC (09/12, modelos fora da estrutura)


def test_publicar_recusa_acima_do_limite_sem_enviar(tmp_path, monkeypatch):
    from estructo.bim.viewer import coordenacao, publicar
    viewer = tmp_path / "obra.html"
    viewer.write_text("x" * 2000, encoding="utf-8")
    monkeypatch.setattr(coordenacao, "LIMITE_SITE", 1000)
    enviados = []
    with pytest.raises(publicar.ErroPublicacao, match="acima do limite"):
        publicar.publicar_viewer(viewer, token="t", abrir=lambda *a, **k: enviados.append(a))
    assert not enviados


def test_dialogo_lista_os_ifc_com_botoes_grandes(qtbot, ifc_arq):
    from PySide6.QtCore import Qt

    from estructo.bim.viewer.coordenacao import IFCDaCoordenacao
    from estructo_ui.janelas.opcoes_viewer import DialogoOpcoesViewer
    ifcs = [IFCDaCoordenacao("arq", "ARQ", "EST × ARQ", str(ifc_arq), True, 2 * 1048576),
            IFCDaCoordenacao("hid", "HID", "EST × HID", str(ifc_arq), True, 1048576),
            IFCDaCoordenacao("ele", "ELE", "EST × ELE", "x.ifc", False, 0)]
    d = DialogoOpcoesViewer(ifcs, False, visiveis={"arq"})
    qtbot.addWidget(d)
    assert d.escolhidos() == ["arq"]                                  # marca os visíveis na vista 3D
    assert not d.lista.item(2).flags() & Qt.ItemFlag.ItemIsEnabled     # arquivo ausente: não dá para marcar
    d.botao_todos.click()
    assert d.escolhidos() == ["arq", "hid"] and "2 de 2" in d.resumo.text() and "3,0 MB" in d.resumo.text()
    d.botao_nenhum.click()
    assert d.opcoes()["coordenacao"] == [] and not d.senha.isEnabled()
    for b in (d.botao_todos, d.botao_nenhum, d.botao_gerar, d.botao_cancelar):
        assert not b.icon().isNull() and b.iconSize().width() >= 24
        assert b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon


def test_gerar_viewer_com_os_ifc_escolhidos(qtbot, ifc_arq, tmp_path):
    from estructo.modelo import arquivo
    from estructo.modelo.modelos_ifc import ModeloIFC
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    ed = jp.projeto.edificios[0]
    ed.modelos_ifc = [ModeloIFC(id="arq", caminho=str(ifc_arq), disciplina="EST × ARQ", nome="ARQ")]
    caminho = str(tmp_path / "saida" / "obra.html")
    Path(caminho).parent.mkdir()
    jp.pedir_arquivo_viewer = lambda _s: caminho
    vistos = []

    def opcoes():
        vistos.append(jp._edificio_do_viewer)
        return {"armaduras": False, "ifc": False, "coordenacao": ["arq"]}
    jp.pedir_opcoes_viewer = opcoes
    assert jp.gerar_viewer(ed) == caminho
    assert vistos == [ed]
    d = _dados(Path(caminho).read_text(encoding="utf-8"))
    assert [c["nome"] for c in d["coordenacao"]] == ["ARQ"]
    assert "1 IFC da coordenação" in jp.statusBar().currentMessage()
