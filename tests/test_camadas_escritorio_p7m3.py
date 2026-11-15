"""P.7m3: camadas e cores do DXF da folha no padrão do escritório (pedido do Eng. Rodrigo de 15/11/2026 01h38
Cuiabá, referência 004-SCO-PE-ARM-FUN-EMB-R00.DXF em privado/REF-PRANCHAS, que não entra no repositório).

Oráculo: o levantamento da referência 004 (camada → cor; todas as entidades com cor BYLAYER):
TEXTARM 50 (contornos, cotas, textos, folha e carimbo), FERRO 160 (barras), FERROLONG 4 (arranques), LINHACOTA 3
(círculos das barras cortadas), INDICACAO 1 (hachura do lastro), HACHURA 9 (pilar), TITULOS 124 (título do detalhe).
Na sapata padrão da janela: os níveis 220/239 (ferros) vão para FERRO, 211 (arranques ocultos) para FERROLONG, 224
(barras cortadas) para LINHACOTA, 227 (lastro) para INDICACAO, a hachura do 254 para HACHURA, o 222 (título) para
TITULOS e o resto para TEXTARM.
"""
import pytest

from estructo.desenho import saida_folha as sf
from estructo.modelo.pranchas import CriteriosPranchas

REFERENCIA = {"TEXTARM": 50, "FERRO": 160, "FERROLONG": 4, "LINHACOTA": 3, "INDICACAO": 1, "HACHURA": 9,
              "TITULOS": 124}


@pytest.mark.parametrize("nome, categoria", [
    ("Ferros", "ferro"), ("Barras na planta e no corte", "ferro"), ("Armaduras", "ferro"),
    ("Barras superiores e arranques (ocultas)", "arranques"), ("Barras cortadas", "barras_cortadas"),
    ("Círculos das barras", "barras_cortadas"), ("Lastro de concreto magro", "indicacao"),
    ("Terreno e aterro", "indicacao"), ("Pilares", "pilar"), ("Título", "titulos"), ("Forma", "textos"),
    ("Distribuição e cotas", "textos"), ("Tabela de ferros", "textos"), ("Marcas e títulos de corte", "textos")])
def test_categoria_do_nivel(nome, categoria):
    assert sf.categoria_do_nivel(nome) == categoria


def test_folha_com_as_camadas_e_cores_da_referencia():
    from tests.test_saida_folha_p7f import _folha_com_sapata
    projeto, ed, folha, _ = _folha_com_sapata()
    dxf = sf.dxf_da_folha(projeto, ed, folha)
    for camada, cor in REFERENCIA.items():
        assert dxf.layers.get(camada).dxf.color == cor
    bloco = list(dxf.blocks.get(dxf.modelspace().query("INSERT")[0].dxf.name))
    por_camada = {}
    for e in bloco:
        por_camada.setdefault(e.dxf.layer, set()).add(e.dxftype())
    assert set(por_camada) <= set(REFERENCIA)                      # nenhuma camada N2xx sobra
    assert all(e.dxf.get("color", 256) == 256 and not e.dxf.hasattr("true_color") for e in bloco)
    assert por_camada["HACHURA"] == {"HATCH"}
    assert "CIRCLE" in por_camada["LINHACOTA"]
    assert {"TEXT", "MTEXT"} & por_camada["TITULOS"]
    assert {"LINE"} <= por_camada["INDICACAO"]
    assert por_camada["FERROLONG"] and por_camada["FERRO"]
    # a folha e o carimbo em TEXTARM; a moldura em INDICACAO e a faixa «PROJETO ESTRUTURAL» como SOLID na camada 22
    # (P.7m5), como na referência 004
    folha_e_carimbo = {e.dxf.layer for e in dxf.modelspace() if e.dxftype() != "INSERT"}
    assert folha_e_carimbo == {"TEXTARM", "INDICACAO", "22"}
    assert dxf.layers.get("22").dxf.color == 1
    assert {e.dxftype() for e in dxf.modelspace() if e.dxf.layer == "22"} == {"SOLID"}


def test_camadas_configuraveis_e_desligaveis():
    from tests.test_saida_folha_p7f import _folha_com_sapata
    projeto, ed, folha, _ = _folha_com_sapata()
    c = CriteriosPranchas(camada_textos="TEXTOS", cor_textos=7, camada_titulos="TIT", cor_titulos=2)
    dxf = sf.dxf_da_folha(projeto, ed, folha, c)
    assert dxf.layers.get("TEXTOS").dxf.color == 7 and dxf.layers.get("TIT").dxf.color == 2
    sem = sf.dxf_da_folha(projeto, ed, folha, CriteriosPranchas(camadas_do_escritorio=False))
    assert {sf.CAMADA_MOLDURA, sf.CAMADA_CARIMBO} <= {e.dxf.layer for e in sem.modelspace()}


def test_pdf_continua_preto_com_ferro_azul_e_pilar_claro(tmp_path):
    """Referência 006 (PDF): tudo em preto, as barras FERRO em azul e o pilar em RGB (235, 242, 242); arranques e
    barras cortadas em preto; a faixa «PROJETO ESTRUTURAL» do carimbo (P.7m5) em RGB (169, 169, 169)."""
    import re

    from ezdxf.colors import DXF_DEFAULT_COLORS, int2rgb

    from tests.test_saida_folha_p7f import _conteudo_pdf, _folha_com_sapata, _mesma
    projeto, ed, folha, _ = _folha_com_sapata()
    sf.exportar_pdf(projeto, ed, folha, tmp_path / "f.pdf")
    corpo = _conteudo_pdf(tmp_path / "f.pdf")
    r, g, b = int2rgb(DXF_DEFAULT_COLORS[160])
    azul = f"{r / 255:.6g} {g / 255:.6g} {b / 255:.6g}".encode()
    pilar = f"{235 / 255:.6g} {242 / 255:.6g} {242 / 255:.6g}".encode()
    faixa = f"{169 / 255:.6g} {169 / 255:.6g} {169 / 255:.6g}".encode()
    tracos = set(re.findall(rb"([\d.]+ [\d.]+ [\d.]+) RG", corpo))
    assert any(_mesma(c, azul) for c in tracos)
    assert all(any(_mesma(c, x) for x in (azul, pilar, faixa, b"0 0 0")) for c in tracos)
    assert any(_mesma(c, faixa) for c in set(re.findall(rb"([\d.]+ [\d.]+ [\d.]+) rg", corpo)))
    assert any(_mesma(c, pilar) for c in set(re.findall(rb"([\d.]+ [\d.]+ [\d.]+) rg", corpo)))


def test_chamadas_das_barras_em_textarm_e_tabela_so_com_as_camadas_da_referencia():
    from tests.test_saida_folha_p7f import _folha_com_sapata
    projeto, ed, folha, _ = _folha_com_sapata()
    dxf = sf.dxf_da_folha(projeto, ed, folha)
    bloco = list(dxf.blocks.get(dxf.modelspace().query("INSERT")[0].dxf.name))
    assert not any(e.dxftype() in ("TEXT", "MTEXT") and e.dxf.layer in ("FERRO", "FERROLONG", "LINHACOTA")
                   for e in bloco)
    assert {l.dxf.name for l in dxf.layers} <= set(REFERENCIA) | {"0", "Defpoints", "22"}
