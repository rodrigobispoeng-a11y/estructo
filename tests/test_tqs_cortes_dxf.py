"""EO.2: cortes do edifício lidos das pranchas de fôrmas do TQS (blocos `_CORTEA` com a letra ao lado)."""
import ezdxf
import pytest


def _prancha(caminho):
    doc = ezdxf.new("R2010")
    blk = doc.blocks.new("_CORTEA")
    blk.add_line((0, 0), (-1.2, 0))
    msp = doc.modelspace()
    # corte A horizontal em y = −210 cm, de x = −640 a 1130 cm, seta sem rotação (olha para +y)
    msp.add_blockref("_CORTEA", (-640, -210), dxfattribs={"xscale": 50, "layer": "226"})
    msp.add_blockref("_CORTEA", (1130, -210), dxfattribs={"xscale": -50, "layer": "226"})
    msp.add_text("A", dxfattribs={"insert": (-670, -205), "height": 20, "layer": "226"})
    msp.add_text("A", dxfattribs={"insert": (1140, -205), "height": 20, "layer": "226"})
    # corte B vertical em x = −80 cm, seta com rotação 270° (olha para +x)
    msp.add_blockref("_CORTEA", (-80, 1110), dxfattribs={"xscale": 50, "rotation": 270, "layer": "226"})
    msp.add_blockref("_CORTEA", (-80, -1350), dxfattribs={"xscale": -50, "rotation": 270, "layer": "226"})
    msp.add_text("B", dxfattribs={"insert": (-55, 1125), "height": 20, "rotation": 90, "layer": "226"})
    msp.add_text("B", dxfattribs={"insert": (-55, -1375), "height": 20, "rotation": 90, "layer": "226"})
    doc.saveas(caminho)


def test_cortes_da_prancha_de_formas(tmp_path):
    """Oráculo à mão: A olha para +y, então a → b vai para +x (a esquerda de +x é +y): a = (−6,40; −2,10),
    b = (11,30; −2,10). B (ρ = 270°) olha para v = (−sen 270°, cos 270°) = (1; 0); d = (0; −1): a = (−0,80; 11,10),
    b = (−0,80; −13,50)."""
    from estructo.tqs.cortes_dxf import cortes_do_dxf
    arq = tmp_path / "008-X-FOR-TER-R00.DXF"
    _prancha(arq)
    a, b = cortes_do_dxf(arq)
    assert a.titulo == "A" and a.tipo == "edificio"
    assert a.a == pytest.approx((-6.40, -2.10)) and a.b == pytest.approx((11.30, -2.10))
    assert b.titulo == "B"
    assert b.a == pytest.approx((-0.80, 11.10)) and b.b == pytest.approx((-0.80, -13.50))


def test_importar_cortes_nao_troca_os_do_edificio(tmp_path):
    from types import SimpleNamespace
    from estructo.modelo import CortePlanta
    from estructo.tqs.cortes_dxf import importar_cortes
    _prancha(tmp_path / "008-X-FOR-TER-R00.DXF")
    pav = SimpleNamespace(id="p", cota=0.0)
    ed = SimpleNamespace(cortes=[], pavimentos=[pav])
    assert importar_cortes(ed, {"p": tmp_path}) and [c.titulo for c in ed.cortes] == ["A", "B"]
    ja = CortePlanta("X", (0, 0), (1, 0), "edificio", 1.0)
    ed2 = SimpleNamespace(cortes=[ja], pavimentos=[pav])
    assert importar_cortes(ed2, {"p": tmp_path}) == [] and ed2.cortes == [ja]


def test_importar_cortes_da_prancha_com_mais_cortes_d1476(tmp_path):
    """D-1476: a locação (planta de baixo) marca só o corte A; a fôrma de cima marca A e B: entram A e B."""
    import ezdxf
    from types import SimpleNamespace
    from estructo.tqs.cortes_dxf import importar_cortes
    baixo, cima = tmp_path / "fund", tmp_path / "ter"
    baixo.mkdir()
    cima.mkdir()
    doc = ezdxf.new("R2010")
    doc.blocks.new("_CORTEA").add_line((0, 0), (-1.2, 0))
    msp = doc.modelspace()
    for x in (-640, 1130):
        msp.add_blockref("_CORTEA", (x, -210), dxfattribs={"xscale": 50})
        msp.add_text("A", dxfattribs={"insert": (x + 10, -205), "height": 20})
    doc.saveas(baixo / "002-X-PLA-FOR-LOC-R00.DXF")
    _prancha(cima / "010-X-PLA-FOR-TER-R00.DXF")
    pavs = [SimpleNamespace(id="f", cota=-0.6), SimpleNamespace(id="t", cota=0.0)]
    ed = SimpleNamespace(cortes=[], pavimentos=pavs)
    avisos = importar_cortes(ed, {"f": baixo, "t": cima})
    assert [c.titulo for c in ed.cortes] == ["A", "B"] and "010-X-PLA-FOR-TER-R00.DXF" in avisos[0]


def test_encurtar_so_encurta_d1477():
    """D-1477, oráculo à mão: caixa (0; 0)–(10; 5). Horizontal y = 2 de x = −8 a 13 → (0; 2)–(10; 2). Vertical x = 4
    de y = 1 a 4, dentro: fica. Diagonal (−5; −5)–(15; 15): entra em t = 0,25 (0; 0) e sai em y = 5, t = 0,5 (5; 5).
    Fora da caixa (y = 9): fica."""
    from estructo.tqs.cortes_dxf import encurtar
    caixa = (0.0, 0.0, 10.0, 5.0)

    def plano(par):
        return [v for ponto in par for v in ponto]
    assert plano(encurtar((-8, 2), (13, 2), caixa)) == pytest.approx([0, 2, 10, 2])
    assert plano(encurtar((4, 1), (4, 4), caixa)) == pytest.approx([4, 1, 4, 4])
    assert plano(encurtar((-5, -5), (15, 15), caixa)) == pytest.approx([0, 0, 5, 5])
    assert encurtar((-1, 9), (11, 9), caixa) == ((-1, 9), (11, 9))


def test_importar_cortes_encurta_a_linha_longe_do_predio_d1477(tmp_path):
    """D-1477 (OBRA-2): a ponta da linha a mais de 2,7 m dos centros dos pilares vem para 2,7 m. Pilares de (0; 0) a
    (8; −12): caixa (−2,7; −14,7)–(10,7; 2,7). A (y = −2,10, de x = −6,40 a 11,30) → x de −2,70 a 10,70. B (x = −0,80,
    de y = 11,10 a −13,50) → y de 2,70 a −13,50 (a ponta de baixo já está dentro)."""
    from types import SimpleNamespace
    from estructo.tqs.cortes_dxf import importar_cortes
    _prancha(tmp_path / "008-X-FOR-TER-R00.DXF")
    pilares = [SimpleNamespace(x=0.0, y=0.0), SimpleNamespace(x=8.0, y=-12.0)]
    ed = SimpleNamespace(cortes=[], pavimentos=[SimpleNamespace(id="p", cota=0.0)], pilares=pilares)
    importar_cortes(ed, {"p": tmp_path})
    a, b = ed.cortes
    assert a.a == pytest.approx((-2.70, -2.10)) and a.b == pytest.approx((10.70, -2.10))
    assert b.a == pytest.approx((-0.80, 2.70)) and b.b == pytest.approx((-0.80, -13.50))
