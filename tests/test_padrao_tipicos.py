"""DT.1: detalhes típicos nas camadas e alturas de texto da planta de fôrmas (pedido do Eng. Rodrigo de 07/12/2026).

Oráculos escritos à mão: a tabela de níveis do TQS-Fôrmas (VIGAS 1, COTAS 221, COTEXTOS 21...), a legenda de níveis
do escritório (154 hachura de concreto, 157 solo, 170 texto, 220 ferro, 105 títulos) e a série de alturas da fôrma em
1:50 (20, 16, 12, 10 e 9 cm → 4,0; 3,2; 2,4; 2,0 e 1,8 mm). DXFs sintéticos, em cm.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import importar_dxf_detalhe as imp
from estructo.desenho import padrao_tipicos as pt


@pytest.mark.parametrize("camada, texto, cor, tipo_linha, hachura, nivel", [
    ("VIGAS", False, 256, "", False, 1),
    ("cotas", True, 256, "", False, 221),           # nome sem caixa
    ("154", False, 256, "", False, 154),            # número da legenda
    ("170", True, 256, "", False, 170),
    ("LINHACOTA", False, 256, "", False, 221),      # apelido → COTAS
    ("TEXTARM", True, 256, "", False, 170),
    ("HACHURA_SOLO", False, 256, "", False, 157),
    ("FERROLONG", False, 256, "", False, 220),
    ("ESTACA_30", False, 256, "", False, 36),
    ("0", True, 256, "", False, 170),               # camada 0: pela entidade
    ("0", False, 154, "", False, 154),
    ("0", False, 256, "", False, 1),
    ("204", False, 256, "ESTILO_TQS_0003", False, 175),   # número fora da legenda, traço-ponto
    ("200", False, 256, "ESTILO_TQS_0002", False, 176),
    ("120", False, 256, "CONTINUOUS", True, 23),    # camada só de linhas soltas: hachura
    ("231", False, 256, "CONTINUOUS", False, 1),
    # DT.2 (D-1313): a linha tracejada do TQS numa camada contínua vai para o nível tracejado do estilo
    ("ESTACA_30", False, 256, "ESTILO_TQS_0003", False, 175),
    ("ESTACA_30", False, 256, "ESTILO_TQS_0001", False, 177),
    ("INDICACAO", False, 256, "ESTILO_TQS_0002", False, 176),
    ("220", False, 256, "ESTILO_TQS_0001", False, 177),
    ("FERROLONG", False, 256, "ESTILO_TQS_0001", False, 177),
    ("DETALHES", False, 256, "ESTILO_TQS_0003", False, 175),
    ("COTAS", False, 256, "ESTILO_TQS_0001", False, 177),
    ("185", False, 256, "ESTILO_TQS_0004", False, 205),
    ("183", False, 256, "ESTILO_TQS_0005", False, 177),
    ("EIXOS", False, 256, "ESTILO_TQS_0004", False, 205),    # já tracejado: fica
    ("176", False, 256, "ESTILO_TQS_0002", False, 176),
    ("VIGAINV", False, 256, "ESTILO_TQS_0001", False, 201),
    ("170", True, 256, "ESTILO_TQS_0001", False, 170),       # texto não muda
    ("VIGAS", False, 256, "DASHED", False, 1),               # só os estilos do TQS
])
def test_nivel_da_camada(camada, texto, cor, tipo_linha, hachura, nivel):
    assert pt.nivel_da_camada(camada, texto=texto, cor=cor, tipo_linha=tipo_linha, hachura=hachura) == nivel


@pytest.mark.parametrize("altura, nivel, esperado", [
    (4.0, 170, 4.0), (3.6, 170, 4.0), (6.0, 170, 4.0),     # 20 cm em 1:50 e maiores: título
    (3.2, 170, 3.2), (2.7, 170, 2.4), (2.4, 11, 2.4),
    (2.0, 170, 2.0), (1.8, 21, 1.8), (1.76, 170, 1.8),
    (1.2, 170, 1.2), (1.6, 170, 1.6),                       # croquis de armadura: ficam
    (1.2, 221, 2.0), (2.4, 221, 2.0), (4.0, 221, 2.0),      # texto de cota: sempre 2 mm
])
def test_altura_padrao(altura, nivel, esperado):
    assert pt.altura_padrao(altura, nivel) == pytest.approx(esperado)


def test_nome_do_nivel():
    assert pt.nome_do_nivel(1) == "VIGAS" and pt.nome_do_nivel(154) == "HACHURA CONCRETO"
    assert pt.nome_do_nivel(99) == "NÍVEL 99"


def _dxf():
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    for nome in ("VIGAS", "COTAS", "154", "TEXTARM", "FERROLONG"):
        doc.layers.add(nome)
    msp.add_lwpolyline([(0, 0), (100, 0), (100, 50), (0, 50)], close=True, dxfattribs={"layer": "VIGAS"})
    msp.add_line((10, 5), (20, 15), dxfattribs={"layer": "154"})
    msp.add_line((5, 10), (95, 10), dxfattribs={"layer": "FERROLONG"})
    msp.add_text("100", height=6, dxfattribs={"layer": "COTAS", "insert": (40, 60)})       # 1,2 mm → cota 2 mm
    msp.add_text("DETALHE", height=20, dxfattribs={"layer": "TEXTARM", "insert": (0, 80)})  # 4 mm → título
    # chamada do TQS palavra por palavra: «N2», «ø6.3», «C/15» separadas por espaços
    for x, palavra in ((0, "N2"), (14, "%%c6.3"), (38, "C/15")):
        msp.add_text(palavra, height=6, dxfattribs={"layer": "TEXTARM", "insert": (x, -20)})
    return doc


def test_importar_no_padrao_de_formas():
    det, _rel = imp.importar(_dxf(), "Teste", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    niveis = dict((n, nome) for n, nome in det.niveis)
    assert niveis == {1: "VIGAS", 105: "TÍTULOS", 154: "HACHURA CONCRETO", 170: "TEXTO 01", 220: "FERRO", 221: "COTAS"}
    assert dt.validar_detalhe(det) == []
    textos = {a.texto: (a, n) for a, n in zip(det.anotacoes, det.nivel_objetos[len(det.primitivas):])}
    cota, n_cota = textos["100"]
    assert n_cota == 221 and cota.altura_texto == pytest.approx(2.0)
    titulo, n_titulo = textos["DETALHE"]
    assert n_titulo == 105 and titulo.altura_texto == pytest.approx(4.0)
    chamada, n_chamada = textos["N2 Ø6.3 C/15"]                 # as três palavras num texto só, 1,2 mm (croqui)
    assert n_chamada == 170 and chamada.altura_texto == pytest.approx(1.2)
    assert len(det.anotacoes) == 3
    # a cota que cresceu de 1,2 para 2,0 mm continua centrada: o centro do texto fica onde estava
    from estructo.desenho.fonte_romans import largura_do_texto
    u_por_mm = 50 / 10.0                                         # cm do desenho por mm de papel em 1:50
    centro_antes = 40 + largura_do_texto("100", 1.2) * u_por_mm / 2
    x_cota_m = cota.pontos[0][0]                                 # m, com o canto (0, -20) da geometria na origem
    centro_depois = x_cota_m * 100 + largura_do_texto("100", 2.0) * u_por_mm / 2
    assert centro_depois == pytest.approx(centro_antes)


def test_sem_padrao_fica_como_antes():
    det, _rel = imp.importar(_dxf(), "Teste", "Gerais", escala=50, unidade="cm")
    assert det.niveis == [] and det.nivel_objetos == []
    assert sorted(round(a.altura_texto, 2) for a in det.anotacoes) == [1.2, 1.2, 1.2, 1.2, 4.0]


def test_biblioteca_grava_e_le_as_camadas(tmp_path):
    det, _rel = imp.importar(_dxf(), "Teste", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    bib = dt.BibliotecaDetalhes(detalhes=[det], camadas={"154": {"camada": "154", "cor": 8, "tipo_linha": "CONTINUOUS"}})
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(bib, caminho)
    lida = dt.abrir(caminho)
    assert lida.camadas == bib.camadas and lida.detalhes[0].niveis == det.niveis
    bib.camadas = {"999": {"camada": "X", "cor": 8, "tipo_linha": ""}}
    with pytest.raises(ValueError):
        dt.gravar(bib, caminho)


def test_prancha_poe_o_tipico_nas_camadas_da_forma(tmp_path):
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import saida_folha as sf
    det, _rel = imp.importar(_dxf(), "Teste", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[det], camadas={
        "154": {"camada": "154", "cor": 8, "tipo_linha": "CONTINUOUS"},
        "221": {"camada": "COTAS", "cor": 7, "tipo_linha": "CONTINUOUS"}}), caminho)
    dt.definir_biblioteca_do_escritorio(caminho)
    try:
        doc = dd.de_detalhe(det)
        assert pt.e_padronizado(doc)
        origem, _ = dx.exportar(doc, unidade="mm")
        sf._cores_da_folha(origem, doc, None)
    finally:
        dt.definir_biblioteca_do_escritorio(None)
    camadas = {e.dxf.layer for e in origem.modelspace()}
    assert {"VIGAS", "154", "COTAS", "170", "105", "220"} <= camadas
    assert "TEXTARM" not in camadas                            # o padrão de armaduras não vale para o típico
    assert origem.layers.get("154").color == 8 and origem.layers.get("COTAS").color == 7
    assert all(e.dxf.get("color", 256) == 256 for e in origem.modelspace())
    penas = sf.penas_das_camadas(origem)
    assert penas["154"] == ("#808080", pytest.approx(0.13))     # a pena da cor 8 no esquema da fôrma


def test_detalhe_antigo_segue_o_padrao_de_armaduras():
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import saida_folha as sf
    det, _rel = imp.importar(_dxf(), "Teste", "Gerais", escala=50, unidade="cm")
    doc = dd.de_detalhe(det)
    assert not pt.e_padronizado(doc)
    origem, _ = dx.exportar(doc, unidade="mm")
    sf._cores_da_folha(origem, doc, None)
    assert {e.dxf.layer for e in origem.modelspace()} == {"TEXTARM"}


def _det(nome, categoria="Gerais", ident=None):
    d = dt.DetalheTipico(nome=nome, categoria=categoria, primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])])
    if ident:
        d.id = ident
    return d


def test_atualizar_pela_padrao_traz_novos_e_troca_os_de_mesmo_nome():
    usuario = dt.BibliotecaDetalhes(detalhes=[_det("MEU"), _det("ESTACA", "Fundações", "id-usuario")])
    padrao = dt.BibliotecaDetalhes(detalhes=[_det("ESTACA", "Fundações", "id-padrao"), _det("PISO", "Pisos")],
                                   camadas={"154": {"camada": "154", "cor": 8, "tipo_linha": "CONTINUOUS"}})
    padrao.detalhes[0].descricao = "padrão"
    assert dt.atualizar_pela_padrao(usuario, padrao) == (1, 1)
    nomes = {d.nome: d for d in usuario.detalhes}
    assert set(nomes) == {"MEU", "ESTACA", "PISO"}
    assert nomes["ESTACA"].id == "id-usuario" and nomes["ESTACA"].descricao == "padrão"   # o id do usuário fica
    assert "Pisos" in usuario.categorias and usuario.camadas == padrao.camadas
    assert padrao.detalhes[0].id == "id-padrao"                  # a padrão não muda


def test_caminho_da_padrao_pela_variavel(tmp_path, monkeypatch):
    arquivo = tmp_path / dt.NOME_PADRAO
    monkeypatch.setenv(dt.VARIAVEL_PADRAO, str(arquivo))
    assert dt.caminho_da_padrao() != arquivo                     # ainda não existe
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[_det("X")]), arquivo)
    assert dt.caminho_da_padrao() == arquivo


def test_tracejados_da_legenda_saem_tracejados_na_prancha(tmp_path):
    """DT.2: as linhas tracejadas do TQS (ESTACA_30 em traço-ponto, eixo traço-dois-pontos, tracejada curta) vão para os
    níveis tracejados da legenda e saem na prancha com o padrão de papel do TQS (0004 e 0005 saíam cheias no DT.1)."""
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import saida_folha as sf
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    doc.linetypes.add("ESTILO_TQS_0003", pattern=[0.91, 0.5, -0.2, 0.01, -0.2])
    doc.linetypes.add("ESTILO_TQS_0004", pattern=[1.12, 0.5, -0.2, 0.01, -0.2, 0.01, -0.2])
    doc.linetypes.add("ESTILO_TQS_0005", pattern=[0.4, 0.3, -0.1])
    doc.layers.add("ESTACA_30")
    doc.layers.add("EIXOS", linetype="ESTILO_TQS_0004")
    doc.layers.add("183", linetype="ESTILO_TQS_0005")
    msp.add_circle((0, 0), 15, dxfattribs={"layer": "ESTACA_30", "linetype": "ESTILO_TQS_0003"})
    msp.add_line((-50, 0), (50, 0), dxfattribs={"layer": "EIXOS"})
    msp.add_line((-50, 30), (50, 30), dxfattribs={"layer": "183"})
    det, _rel = imp.importar(doc, "Teste", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    assert {n for n, _ in det.niveis} == {175, 177, 205}
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[det], camadas={
        "175": {"camada": "175", "cor": 7, "tipo_linha": "ESTILO_TQS_0003"},
        "177": {"camada": "177", "cor": 7, "tipo_linha": "ESTILO_TQS_0005"},
        "205": {"camada": "EIXOS", "cor": 170, "tipo_linha": "ESTILO_TQS_0004"}}), caminho)
    dt.definir_biblioteca_do_escritorio(caminho)
    try:
        documento = dd.de_detalhe(det)
        origem, _ = dx.exportar(documento, unidade="mm")
        sf._cores_da_folha(origem, documento, None)
    finally:
        dt.definir_biblioteca_do_escritorio(None)
    tipos = {e.dxf.layer: e.dxf.linetype for e in origem.modelspace()}
    assert tipos == {"175": "ESTILO_TQS_0003", "177": "ESTILO_TQS_0005", "EIXOS": "ESTILO_TQS_0004"}
    # padrão de papel do TQS (cm de papel × 10): 0005 = 3 mm de traço e 1 de vão; 0004 = 5, vão 2, ponto, vão 2...
    def padrao(nome):
        return [t.value for t in origem.linetypes.get(nome).pattern_tags.tags if t.code == 49]
    assert padrao("ESTILO_TQS_0005") == pytest.approx([3.0, -1.0])
    assert padrao("ESTILO_TQS_0004") == pytest.approx([5.0, -2.0, 0.1, -2.0, 0.1, -2.0])
    assert all(e.dxf.ltscale == 50 for e in origem.modelspace())


def test_organizar_nomes_categorias_e_ordem():
    """DT.3: FOR-FURO-VIGA (cópia da junta) vira FOR-JUNTA-01, telas de piso em Pisos, legenda em Gerais, categorias na
    ordem da emissão e nomes em ordem natural."""
    detalhes = [_det("ESTACA-Ø100", "Fundações"), _det("FOR-FURO-VIGA", "Fôrmas"), _det("TELA-PISO-Q92A", "Lajes"),
                _det("ESTACA-Ø30", "Fundações"), _det("PADRÃO-PENAS", "Fôrmas"), _det("DET-PISO_02-TELA", "Pisos"),
                _det("DET-PISO_02", "Pisos"), _det("ARM-ARRIMO-100CM", "Muros de arrimo"), _det("X", "Minha")]
    ordenados, categorias = pt.organizar(detalhes, ["Vigas", "Minha", "Fundações"])
    assert categorias == ["Fundações", "Muros de arrimo", "Vigas", "Escadas", "Pisos", "Fôrmas", "Gerais", "Minha"]
    assert [(d.categoria, d.nome) for d in ordenados] == [
        ("Fundações", "ESTACA-Ø30"), ("Fundações", "ESTACA-Ø100"), ("Muros de arrimo", "ARM-ARRIMO-100CM"),
        ("Pisos", "DET-PISO_02"), ("Pisos", "DET-PISO_02-TELA"), ("Pisos", "TELA-PISO-Q92A"),
        ("Fôrmas", "FOR-JUNTA-01"), ("Gerais", "PADRÃO-PENAS"), ("Minha", "X")]


def test_montar_guarda_o_id_do_detalhe_renomeado(tmp_path):
    """DT.3: o FOR-FURO-VIGA da biblioteca atual (já inserido em projetos) continua com o mesmo id como FOR-JUNTA-01."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("padronizar_tipicos",
                                                  Path(__file__).parents[1] / "tools" / "padronizar_tipicos.py")
    ferramenta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ferramenta)
    pasta = tmp_path / "DETALHES-FÔRMAS"
    pasta.mkdir()
    _dxf().saveas(pasta / "FOR-FURO-VIGA.DXF")
    legenda = tmp_path / "legenda.dxf"
    ezdxf.new("R2018").saveas(legenda)
    atual = dt.BibliotecaDetalhes(detalhes=[_det("FOR-FURO-VIGA", "Fôrmas", "id-antigo"), _det("MEU", "Gerais")])
    nova, _linhas = ferramenta.montar(tmp_path, legenda, atual)
    nomes = {d.nome: d for d in nova.detalhes}
    assert set(nomes) == {"FOR-JUNTA-01", "MEU"}
    assert nomes["FOR-JUNTA-01"].id == "id-antigo" and nomes["FOR-JUNTA-01"].categoria == "Fôrmas"
