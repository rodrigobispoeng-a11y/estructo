"""D-1744 (Eng. Rodrigo, 11/12/2026 00h42 UTC, Cobertura da OBRA-2: «adicione transparência na hachura de desnível
(50%) cor 9 do autocad»). À mão: ACI 9 = #C0C0C0; 50 % sobre o branco = 0,5·192 + 0,5·255 = 223,5 → 224 = #E0E0E0."""
from types import SimpleNamespace

import ezdxf

from estructo.desenho import saida_folha as sf
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas as validar


def test_criterio_padrao_cor_9_com_50_por_cento():
    c = CriteriosPranchas()
    assert (c.cor_desnivel_planta_pdf, c.transparencia_desnivel_planta_pdf) == ("#C0C0C0", 50)
    assert sf.clarear("#C0C0C0", 50) == "#E0E0E0"
    c.transparencia_desnivel_planta_pdf = 120
    assert any(campo == "transparencia_desnivel_planta_pdf" for campo, _m in validar(c))


def test_hachura_de_desnivel_clareada_no_pdf_da_planta():
    doc = ezdxf.new()
    msp = doc.modelspace()
    hachura = msp.add_hatch(color=256, dxfattribs={"layer": "LAJE-DESNIVEL_NEGATIVO"})
    linha = msp.add_line((0, 0), (1, 0), dxfattribs={"layer": "LAJE-DESNIVEL_NEGATIVO"})
    fundo = sf._FundoReportLab(canvas=None, k=1.0, cinzas=True)
    fundo.penas_camadas = {}
    props = SimpleNamespace(layer="LAJE-DESNIVEL_NEGATIVO", color="#c0c0c0")
    fundo.enter_entity(hachura, props)
    assert fundo._cor_propria == "#E0E0E0"
    fundo.enter_entity(linha, props)                  # só a hachura: a linha do desnível fica como estava
    assert fundo._cor_propria != "#E0E0E0"
    plano = sf._FundoReportLab(canvas=None, k=1.0, cinzas=False)     # fora das plantas: como antes
    plano.penas_camadas = {}
    plano.enter_entity(hachura, props)
    assert plano._cor_propria != "#E0E0E0"


def test_camada_do_desnivel_com_50_por_cento_no_dxf():
    from estructo.desenho import planta_dxf as pd
    tr = pd.Traco("Laje", "desnivel_negativo", "hachura", (((0, 0), (1, 0), (1, 1), (0, 1)),))
    doc, _rel = pd.gravar([tr])
    camadas = [c for c in doc.layers if "DESNIVEL" in c.dxf.name.upper()]
    assert camadas and all(abs(c.transparency - 0.5) < 0.01 for c in camadas)     # o DXF guarda em 1/255


def test_transparencia_da_camada_vai_da_vista_a_folha():
    from ezdxf.addons.importer import Importer
    origem, folha = ezdxf.new(), ezdxf.new()
    origem.layers.add("LAJE-DESNIVEL_NEGATIVO", color=9).transparency = 0.5
    origem.modelspace().add_line((0, 0), (1, 0), dxfattribs={"layer": "LAJE-DESNIVEL_NEGATIVO"})
    imp = Importer(origem, folha)
    imp.import_entities(origem.modelspace(), target_layout=folha.blocks.new("VISTA"))
    imp.finalize()
    sf._transparencias_das_camadas(origem, folha)
    assert abs(folha.layers.get("LAJE-DESNIVEL_NEGATIVO").transparency - 0.5) < 0.01
