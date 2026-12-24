"""EM.30 (24/12/2026): as retas e as polilinhas retas dos blocos (as cubetas da planta) desenhadas no PDF pelo núcleo
Rust, a página comprimida no nível mais leve e o DXF guardado lido num laço só.

Oráculos: o próprio ezdxf (o `Frontend` entidade por entidade e o `ezdxf.read`), com o mesmo texto de saída."""
import io
import random
import re
import zlib

import ezdxf
import pytest
from ezdxf import xclip

from estructo.desenho import blocos_fixos as bf
from estructo.desenho import leitura_dxf
from estructo.desenho import saida_folha as sf
from estructo.geometria import nucleo


def _com_nucleo() -> bool:
    return hasattr(nucleo.modulo(), "polilinha_pdf")


def _codigo(dxf) -> str:
    from reportlab.pdfgen.canvas import Canvas
    c = Canvas(io.BytesIO())
    bf._PDF.clear()
    sf.desenhar_no_canvas(c, dxf)
    return "\n".join(c._code)


def _os_dois(dxf, monkeypatch) -> tuple[str, str]:
    """(pelo núcleo, pelo ezdxf)."""
    rapido = _codigo(dxf)
    with monkeypatch.context() as m:
        m.setattr(nucleo, "modulo", lambda: None)
        return rapido, _codigo(dxf)


def _atributos(r) -> dict:
    a = {"layer": r.choice(["0", "CHEIA", "TRACO", "OCULTA", "FERRO"])}
    if r.random() < 0.3:
        a["linetype"] = r.choice(["DASHED", "CENTER", "BYBLOCK", "CONTINUOUS", "DOT"])
        a["ltscale"] = r.choice([0.1, 1.0, 3.0])
    if r.random() < 0.3:
        a["color"] = r.choice([0, 1, 7, 160])
    if r.random() < 0.2:
        a["lineweight"] = r.choice([13, 50])
    if r.random() < 0.05:
        a["invisible"] = 1
    return a


def _retas(r, bloco, n: int, so_polilinhas: bool = False) -> None:
    q = lambda: r.choice([0.0, r.uniform(-400, 400), float(r.randint(-50, 50))])      # noqa: E731
    for _ in range(n):
        if r.random() < 0.5 and not so_polilinhas:
            a = (q(), q())
            bloco.add_line(a, a if r.random() < 0.1 else (q(), q()), dxfattribs=_atributos(r))
            continue
        pontos = [(q(), q()) for _ in range(r.randint(2, 9))]
        if r.random() < 0.3:
            pontos.append(pontos[0])
        bloco.add_lwpolyline(pontos, close=r.random() < 0.6, dxfattribs=_atributos(r))


def _insercao(r) -> dict:
    s = r.choice([1.0, 0.02, 1.7])
    a = {"xscale": s, "yscale": s, "zscale": s, "rotation": r.choice([0.0, 90.0, -88.15238973399892, r.uniform(0, 360)]),
         "layer": r.choice(["0", "TRACO", "CHEIA"])}
    if r.random() < 0.15:
        a["xscale"] = -s                                     # espelhada
    elif r.random() < 0.15:
        a["yscale"] = 2 * s
    if r.random() < 0.1:
        a.update(column_count=2, row_count=2, column_spacing=30, row_spacing=20)
    return a


def _desenho(semente: int):
    r = random.Random(semente)
    dxf = ezdxf.new("R2018", setup=True)
    for nome, tipo, cor in (("CHEIA", "CONTINUOUS", 3), ("TRACO", "DASHED", 5), ("OCULTA", "HIDDEN2", 8), ("FERRO", "DASHDOT", 160)):
        dxf.layers.add(nome, linetype=tipo, color=cor)
    if r.random() < 0.3:
        dxf.layers.get("OCULTA").off()
    cubeta = dxf.blocks.new("CUBETA", base_point=(r.choice([0, 3]), 0))
    _retas(r, cubeta, r.randint(1, 3), so_polilinhas=True)
    planta = dxf.blocks.new("PLANTA")
    for _ in range(12):
        _retas(r, planta, r.randint(0, 4))
        planta.add_blockref("CUBETA", (r.uniform(-900, 900), r.uniform(-900, 900)), dxfattribs=_insercao(r))
        planta.add_circle((r.uniform(-9, 9), 0), 3, dxfattribs=_atributos(r))
    planta.add_lwpolyline([(0, 0), (5, 1, 0, 0, 0.5), (6, 6)], dxfattribs=_atributos(r))
    planta.add_lwpolyline([(0, 0, 2, 2), (50, 1, 2, 2)], dxfattribs=_atributos(r))
    planta.add_lwpolyline([(0, 0), (50, 1)], dxfattribs={"elevation": 2.0, "extrusion": (0, 0, -1)})
    planta.add_text("V12", height=5)
    msp = dxf.modelspace()
    for _ in range(3):
        ins = msp.add_blockref("PLANTA", (r.uniform(0, 500), r.uniform(0, 500)), dxfattribs=_insercao(r))
        if r.random() < 0.3:
            xclip.XClip(ins).set_block_clipping_path([(-200, -200), (200, 300)])
    _retas(r, msp, 3)
    return dxf


@pytest.mark.parametrize("semente", range(30))
def test_as_retas_pelo_nucleo_sao_as_do_ezdxf(semente, monkeypatch):
    if not _com_nucleo():
        pytest.skip("sem o núcleo Rust com polilinha_pdf nesta máquina: vale o ezdxf")
    rapido, do_ezdxf = _os_dois(_desenho(semente), monkeypatch)
    assert rapido == do_ezdxf and rapido.count(" l") > 100


def test_a_cubeta_repetida_sai_sem_passar_pelo_ezdxf(monkeypatch):
    if not _com_nucleo():
        pytest.skip("sem o núcleo Rust com polilinha_pdf nesta máquina: vale o ezdxf")
    dxf = ezdxf.new("R2018", setup=True)
    b = dxf.blocks.new("CUBETA")
    b.add_lwpolyline([(0, 0), (40, 0), (40, 40), (0, 40)], close=True)
    b.add_lwpolyline([(5, 5), (35, 5), (35, 35), (5, 35)], close=True, dxfattribs={"linetype": "DASHED"})
    planta = dxf.blocks.new("PLANTA")
    for i in range(50):
        planta.add_blockref("CUBETA", (50 * i, 0), dxfattribs={"rotation": 12.0})
    dxf.modelspace().add_blockref("PLANTA", (0, 0))
    from ezdxf.addons.drawing.frontend import UniversalFrontend
    pelo_ezdxf = []
    original = UniversalFrontend.draw_polyline_entity
    monkeypatch.setattr(UniversalFrontend, "draw_polyline_entity",
                        lambda self, e, p: pelo_ezdxf.append(1) or original(self, e, p))
    rapido = _codigo(dxf)
    assert not pelo_ezdxf and rapido.count(" S") > 50 * 4
    monkeypatch.setattr(nucleo, "modulo", lambda: None)
    assert _codigo(dxf) == rapido and len(pelo_ezdxf) == 100


# --- a página do PDF --------------------------------------------------------------------------------------------------
def test_a_pagina_comprimida_tem_o_mesmo_conteudo(tmp_path, monkeypatch):
    dxf = _desenho(3)
    sf._desenhar_pdf(dxf, tmp_path / "leve.pdf", 841.0, 594.0, "Folha")
    monkeypatch.setattr(sf, "_comprimir_paginas", lambda c: None)
    bf._PDF.clear()
    sf._desenhar_pdf(dxf, tmp_path / "padrao.pdf", 841.0, 594.0, "Folha")
    from pypdf import PdfReader
    a, b = (PdfReader(tmp_path / f"{n}.pdf").pages[0] for n in ("leve", "padrao"))
    assert a.get_contents().get_data() == b.get_contents().get_data() and a.mediabox == b.mediabox
    bruto = (tmp_path / "leve.pdf").read_bytes()
    assert b"ASCII85Decode" not in bruto and len(bruto) < (tmp_path / "padrao.pdf").stat().st_size
    fluxo = re.search(rb"/FlateDecode.*?stream\r?\n(.*?)endstream", bruto, re.DOTALL).group(1)
    assert zlib.decompressobj().decompress(fluxo) == b.get_contents().get_data()


# --- a leitura do DXF guardado ----------------------------------------------------------------------------------------
def _texto(dxf) -> str:
    s = io.StringIO()
    dxf.write(s)
    return s.getvalue()


def _etiquetas(secoes) -> list:
    return [(nome, [[(type(t).__name__, t.code, repr(t.value)) for t in g] for g in grupos]) for nome, grupos in secoes.items()]


def _completo():
    dxf = _desenho(5)
    msp = dxf.modelspace()
    h = msp.add_hatch(color=3)
    h.set_pattern_fill("ANSI31")
    h.paths.add_polyline_path([(0, 0), (4, 0), (4, 4)], is_closed=True)
    msp.add_mtext("linha 1\nlinha 2 é ø10")
    msp.add_linear_dim(base=(0, 3), p1=(0, 0), p2=(9, 0)).render()
    msp.add_line((0, 0), (1, 1)).set_xdata("ACAD", [(1000, "x"), (1010, (1.0, 2.0, 3.0)), (1070, 5)])
    return dxf


def test_as_etiquetas_lidas_sao_as_do_ezdxf():
    from ezdxf.lldxf.loader import load_dxf_structure
    from ezdxf.lldxf.tagger import ascii_tags_loader, tag_compiler
    texto = _texto(_completo())
    do_ezdxf = load_dxf_structure(tag_compiler(ascii_tags_loader(io.StringIO(texto))))
    assert _etiquetas(leitura_dxf._secoes(texto)) == _etiquetas(do_ezdxf)


def test_o_documento_lido_grava_o_mesmo_texto():
    texto = _texto(_completo())
    sem_datas = lambda t: re.sub(r"(\$TD\w+\n +40\n)[^\n]*|\$VERSIONGUID\n +2\n[^\n]*|[^\n]* @ [^\n]*", r"\1", t)  # noqa: E731
    assert sem_datas(_texto(leitura_dxf.ler(texto))) == sem_datas(_texto(ezdxf.read(io.StringIO(texto))))


def test_o_texto_fora_do_comum_volta_ao_ezdxf(monkeypatch):
    texto = _texto(_completo())
    comentado = "999\ncomentário\n" + texto
    chamadas = []
    original = ezdxf.read
    monkeypatch.setattr(ezdxf, "read", lambda s: chamadas.append(1) or original(s))
    assert len(leitura_dxf.ler(comentado).modelspace()) == len(leitura_dxf.ler(texto).modelspace())
    assert chamadas == [1]
    with pytest.raises(ezdxf.DXFStructureError):             # sem o fim: o erro é o do ezdxf
        leitura_dxf.ler(texto[:len(texto) // 2])
