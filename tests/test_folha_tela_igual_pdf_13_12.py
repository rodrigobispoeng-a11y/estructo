"""Pedido do Eng. Rodrigo de 13/12/2026, 00h11 (Cuiabá): «na edição das folhas, os desenhos devem apresentar a mesma
cor e espessura de linhas de como irá sair no PDF».

Oráculo à mão (regra do PDF da folha, `saida_folha._FundoReportLab`): numa vista a 1:50, a barra (camada FERRO, ACI 1,
lineweight 0,50) sai vermelha com 0,40 mm de papel; a linha comum (lineweight 0,25, pena padrão) preta com 0,20 mm; a
cota da planta (folha de fôrmas) na cor `COR_COTA_PLANTA_PDF` (ACI 12). No grupo do Qt (mm do modelo, a
vista reduz a 1/50) as penas valem 0,40 × 50 = 20 e 0,20 × 50 = 10, não cosméticas (engrossam com o zoom, como o
papel); o preenchimento da hachura cheia sai sem contorno, na cor do PDF."""
from __future__ import annotations

import pytest


def _dxf():
    import ezdxf
    doc = ezdxf.new("R2018", setup=True)
    doc.layers.add("FERRO", color=1, lineweight=50)
    doc.layers.add("CONTORNO", color=7, lineweight=25)
    doc.layers.add("COTA-PLANTA", color=7, lineweight=25)
    msp = doc.modelspace()
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "FERRO"})
    msp.add_line((0, 100), (1000, 100), dxfattribs={"layer": "CONTORNO"})
    msp.add_line((0, 200), (1000, 200), dxfattribs={"layer": "COTA-PLANTA"})
    h = msp.add_hatch(color=7, dxfattribs={"layer": "CONTORNO"})
    h.paths.add_polyline_path([(0, 300), (100, 300), (100, 400), (0, 400)])
    return doc


class _Doc:
    id, revisao, objetos, aplicacao = "d", 0, (), {}


def _itens(monkeypatch, cinzas: bool):
    from PySide6.QtWidgets import QGraphicsLineItem

    from estructo_ui.folha import desenho_vista as dv
    monkeypatch.setattr(dv, "dxf_da_vista", lambda *a, **k: _dxf())
    grupo = dv.grupo_do_documento(_Doc(), escala=50, cinzas=cinzas)
    linhas = {}
    preenchidos = []
    for item in grupo.childItems():
        if isinstance(item, QGraphicsLineItem):
            linhas[round(item.line().y1())] = item.pen()
        else:
            preenchidos.append(item)
    return linhas, preenchidos, grupo


def test_folha_na_tela_com_as_cores_e_penas_do_pdf(qtbot, monkeypatch):
    from estructo.desenho import saida_folha as sf
    linhas, preenchidos, _grupo = _itens(monkeypatch, cinzas=True)
    ferro, contorno, cota = linhas[0], linhas[100], linhas[200]
    assert ferro.color().name() == "#ff0000" and ferro.widthF() == pytest.approx(0.40 * 50)
    assert not ferro.isCosmetic()
    assert contorno.color().name() == "#000000" and contorno.widthF() == pytest.approx(0.20 * 50)
    assert cota.color().name().upper() == sf.COR_COTA_PLANTA_PDF.upper()
    assert preenchidos and all(p.pen().style().name == "NoPen" for p in preenchidos)
    assert all(p.brush().color().name() == "#000000" for p in preenchidos)
    linhas, _p, _g = _itens(monkeypatch, cinzas=False)         # detalhe de armadura: a cota em preto, como no PDF
    assert linhas[200].color().name() == "#000000"


def test_pdf_e_tela_pela_mesma_regra():
    from types import SimpleNamespace

    from estructo.desenho import saida_folha as sf
    regra = sf.regra_da_impressao(_dxf(), cinzas=False)
    ferro = _dxf().modelspace()[0]
    regra.enter_entity(ferro, SimpleNamespace(layer="FERRO", color="#ff0000", lineweight=0.5))
    assert regra.cor_e_largura(SimpleNamespace(layer="FERRO", color="#ff0000", lineweight=0.5)) == \
        ("#ff0000", pytest.approx(sf.ESPESSURA_FERRO_PDF))


def test_folha_na_tela_com_a_fonte_do_pdf(qtbot, monkeypatch):
    """O texto de estilo romans.shx sai na tela com os traços da Romans, como no PDF (a fonte do PDF fica registrada
    no ezdxf ao desenhar a folha; antes, só ao exportar o PDF)."""
    from estructo.desenho import fonte_romans as fr
    from estructo_ui.folha import desenho_vista as dv
    monkeypatch.setattr(fr, "_registrado", False)
    monkeypatch.setattr(dv, "dxf_da_vista", lambda *a, **k: _dxf())
    _grupo = dv.grupo_do_documento(_Doc(), escala=50)
    assert fr._registrado
