"""D-1745 (Eng. Rodrigo, 11/12/2026 00h43 UTC, folha 003 da OBRA-2: «Tabela de consumo de materiais deve ocupar a
largura do carimbo»). Na tabela da fundação (só blocos e total) o título passa das linhas: as linhas 0–4 600, o título
centrado em 2 300 com 4 900 de largura (−150 a 4 750). Esticada a 8 750 (175 mm × 50), à mão: as linhas vão de 0 a
8 750 (fator 8 750/4 600); pela caixa com o título, mais larga que as linhas, ficavam mais curtas que o carimbo."""
import ezdxf
import pytest

from estructo.desenho import planta_folha as plf


def _tabela():
    doc = ezdxf.new()
    msp = doc.modelspace()
    for y in (0.0, 500.0, 1000.0):
        msp.add_line((0.0, y), (4600.0, y), dxfattribs={"layer": "NOTA-CAIXA"})
    for x in (0.0, 2700.0, 3800.0, 4600.0):
        msp.add_line((x, 0.0), (x, 1000.0), dxfattribs={"layer": "NOTA-CAIXA"})
    t = msp.add_text("TITULO", height=150, dxfattribs={"layer": "NOTA-TEXTO"})
    t.dxf.insert = (-150.0, 1100.0)
    return doc


def test_tabela_estica_pelas_linhas_mesmo_com_titulo_mais_largo():
    tabela = _tabela()
    texto = tabela.modelspace().query("TEXT")[0]
    texto.dxf.text = "X" * 60                                  # bem mais largo que as linhas
    assert plf._caixa_mm(tabela)[0] < 0.0                      # a caixa com o título passa das linhas
    plf.esticar_tabela(tabela, 8750.0)
    xs = [p for e in tabela.modelspace().query("LINE") for p in (e.dxf.start.x, e.dxf.end.x)]
    assert (min(xs), max(xs)) == pytest.approx((0.0, 8750.0))
    assert sorted({round(e.dxf.start.x, 3) for e in tabela.modelspace().query("LINE")
                   if e.dxf.start.x == e.dxf.end.x}) == pytest.approx([0.0, 2700 * 8750 / 4600, 3800 * 8750 / 4600,
                                                                       8750.0])
