"""DT.2b: linhas de chamada dos DXFs dos detalhes típicos viram chamadas nativas (pedido do Eng. Rodrigo de 07/12/2026:
«substitua por linhas de chamada nativas do estructo»). DXFs sintéticos com as formas da biblioteca do escritório."""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import importar_dxf_detalhe as imp


def _doc():
    doc = ezdxf.new("R2018")
    for nome in ("170", "COTAS", "VIGAS"):
        doc.layers.add(nome)
    return doc


def _chamadas(doc):
    det, _rel = imp.importar(doc, "T", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    return det, [a for a in det.anotacoes if a.tipo == "Chamada"]


def test_seta_aberta_na_polilinha_e_texto_em_duas_linhas():
    """Forma do FUN-BLOCO: polilinha do texto até a dobra, desce até a ponta e desenha a seta (ponta, aba, ponta, aba);
    o texto em dois TEXT. Vira uma chamada com a ponta na seta e as duas linhas juntas; a polilinha e os TEXT somem."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(391.0, -132.6), (185.3, -132.6), (185.3, -164.0), (184.4, -156.6), (185.3, -164.0),
                        (186.3, -156.6)], dxfattribs={"layer": "170"})
    msp.add_text("TÍTULO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -137.3)})
    msp.add_text("DO BLOCO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -152.3)})
    msp.add_lwpolyline([(0, 0), (100, 0), (100, -100), (0, -100)], close=True, dxfattribs={"layer": "VIGAS"})
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    c = chamadas[0]
    assert c.texto == "TÍTULO\nDO BLOCO" and c.altura_texto == pytest.approx(2.0)
    assert c.pontos[0] == pytest.approx(((185.3 - 0) * 0.01, (-164.0 + 164.0) * 0.01 + c.pontos[0][1]))
    assert c.pontos[1][0] > c.pontos[0][0]                   # texto à direita da ponta
    assert not [a for a in det.anotacoes if a.tipo == "Texto"]
    assert len(det.primitivas) == 1                          # só o contorno ficou


def test_seta_cheia_e_texto_sobre_a_linha():
    """Forma das juntas: a linha passa sob o texto, segue até a ponta e a seta é um SOLID."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((43.8, -165.2), (138.5, -165.2), dxfattribs={"layer": "COTAS"})
    msp.add_line((138.5, -165.2), (138.5, -236.8), dxfattribs={"layer": "COTAS"})
    msp.add_solid([(138.5, -244.2), (137.5, -236.8), (139.5, -236.8)], dxfattribs={"layer": "COTAS"})
    msp.add_text("REGULARIZAÇÃO", height=10, dxfattribs={"layer": "COTAS", "insert": (41.2, -162.8)})
    msp.add_lwpolyline([(0, -300), (200, -300)], dxfattribs={"layer": "VIGAS"})
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    (ax, ay), (bx, _by) = chamadas[0].pontos
    assert (ax, ay) == pytest.approx(((138.5 - 0) * 0.01, (-244.2 + 300) * 0.01))
    assert bx <= ax and ax - bx < 0.01                       # o texto passa da ponta: chamada em pé, texto à esquerda
    assert not [a for a in det.anotacoes if a.tipo == "Hachura"]


def test_sem_seta_so_com_dobra_em_camada_de_texto():
    """Forma dos pisos: duas linhas na camada de texto, com dobra e ponta solta, viram chamada; uma linha reta de
    contorno junto de um texto fica como desenho."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((320.7, -472.6), (494.6, -472.6), dxfattribs={"layer": "170"})
    msp.add_line((320.7, -277.6), (320.7, -472.6), dxfattribs={"layer": "170"})
    msp.add_text("ESPAÇADOR", height=9, dxfattribs={"layer": "170", "insert": (499.9, -476.0)})
    msp.add_line((0, -600), (300, -600), dxfattribs={"layer": "VIGAS"})
    msp.add_text("VIGA", height=9, dxfattribs={"layer": "170", "insert": (305, -603)})
    _det, chamadas = _chamadas(doc)
    assert [c.texto for c in chamadas] == ["ESPAÇADOR"]


def test_marca_de_interrupcao_nao_e_seta():
    """Cota «50» do corte do reforço de furos: a linha termina na marca de interrupção «//», não numa seta."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((0, 0), (60, 0), dxfattribs={"layer": "VIGAS"})
    msp.add_line((60, 0), (60, 30), dxfattribs={"layer": "VIGAS"})
    msp.add_line((60, 30), (57, 36), dxfattribs={"layer": "VIGAS"})       # «//» perpendicular ao fim
    msp.add_line((60, 30), (63, 24), dxfattribs={"layer": "VIGAS"})
    msp.add_text("50", height=10, dxfattribs={"layer": "170", "insert": (-30, 3)})
    _det, chamadas = _chamadas(doc)
    assert chamadas == []


def test_sem_padrao_nada_muda():
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(391.0, -132.6), (185.3, -132.6), (185.3, -164.0), (184.4, -156.6), (185.3, -164.0),
                        (186.3, -156.6)], dxfattribs={"layer": "170"})
    msp.add_text("TÍTULO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -137.3)})
    det, _rel = imp.importar(doc, "T", "Gerais", escala=50, unidade="cm")
    assert not [a for a in det.anotacoes if a.tipo == "Chamada"]
