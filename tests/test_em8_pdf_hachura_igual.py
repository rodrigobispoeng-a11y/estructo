"""EM.8 (11/12/2026): o PDF da folha sai igual a cada emissão. O ezdxf desloca a origem das linhas da hachura com
padrão de um valor sorteado (`ezdxf.render.hatching._jiggle_factor`); com o sorteio global, as hachuras do corte
esquemático da folha de fôrmas saíam em outro lugar a cada emissão (540 linhas diferentes em milésimos de ponto na
OBRA-7). Durante o PDF o sorteio vem de um gerador com semente fixa.

Oráculo: o mesmo DXF desenhado duas vezes dá os mesmos bytes (canvas `invariant`, sem data); o sorteio global do
Python fica como estava (o PDF não o consome nem o troca).
"""
import io
import random


def _dxf():
    import ezdxf
    doc = ezdxf.new("R2018", setup=True)
    msp = doc.modelspace()
    for i, padrao in enumerate(("ANSI31", "EARTH", "AR-CONC")):
        h = msp.add_hatch(color=7, dxfattribs={"layer": "CORTE-HACHURA"})
        h.set_pattern_fill(padrao, scale=0.5)
        x = i * 40.0
        h.paths.add_polyline_path([(x, 0), (x + 30, 0), (x + 30, 20), (x + 10, 25), (x, 20)])
    return doc


def _pdf(dxf) -> bytes:
    from reportlab.pdfgen.canvas import Canvas

    from estructo.desenho import saida_folha as sf
    saida = io.BytesIO()
    c = Canvas(saida, pagesize=(400, 200), invariant=1)
    sf.desenhar_no_canvas(c, dxf)
    c.showPage()
    c.save()
    return saida.getvalue()


def test_mesmo_desenho_mesmo_pdf():
    dxf = _dxf()
    random.seed(1)
    estado = random.getstate()
    a = _pdf(dxf)
    assert random.getstate() == estado
    random.random()                                   # outro estado do sorteio global: nada muda no PDF
    b = _pdf(_dxf())
    assert a == b


def test_sorteio_do_ezdxf_volta_ao_global():
    from ezdxf.render import hatching
    antes = hatching.random
    _pdf(_dxf())
    assert hatching.random is antes
