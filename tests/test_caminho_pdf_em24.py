"""EM.24: o caminho do PDF pelo núcleo Rust igual, texto a texto, ao da referência em Python; o carimbo e a tarja
repetidos do guardado iguais aos desenhados e gravados de novo; as cópias rápidas das hachuras e das polilinhas."""
import io
import random
from types import SimpleNamespace

import ezdxf
import pytest
from ezdxf.npshapes import NumpyPath2d
from ezdxf.path import Path

from estructo.desenho import blocos_fixos as bf
from estructo.desenho import saida_folha as sf
from estructo.geometria import nucleo
from tests.test_template_escritorio_07_12 import com_template  # noqa: F401 (fixture)


def _canvas():
    from reportlab.pdfgen.canvas import Canvas
    return Canvas(io.BytesIO())


def _numero(r):
    return r.choice([0.0, 1e-8, r.uniform(-1, 1), r.uniform(-900, 900), float(r.randint(-50, 50)), r.uniform(-1e5, 1e5),
                     10.0 ** r.randint(-7, 6), round(r.uniform(-300, 300), r.randint(0, 4))])


def _caminho_sorteado(r):
    q = lambda: (_numero(r), _numero(r))        # noqa: E731
    p = Path(q())
    for _ in range(r.randint(0, 7)):
        op = r.randint(0, 9)
        if op < 5:
            p.line_to(q())
        elif op < 7:
            p.curve3_to(q(), q())
        elif op < 9:
            p.curve4_to(q(), q(), q())
        elif len(p):
            p.move_to(q())
    if len(p) and r.random() < 0.4:
        p.close()
    return NumpyPath2d(p)


def test_o_caminho_do_nucleo_e_igual_ao_da_referencia():
    n = nucleo.modulo()
    if n is None or not hasattr(n, "caminho_pdf"):
        pytest.skip("sem o núcleo Rust com caminho_pdf nesta máquina: vale a referência em Python")
    r, fundo = random.Random(24), sf._FundoReportLab(_canvas(), 1.0 / sf.MM_POR_PONTO)
    for _ in range(3000):
        caminhos = [_caminho_sorteado(r) for _ in range(r.randint(1, 3))]
        texto = n.caminho_pdf([(p._vertices.tobytes(), p._commands.tobytes()) for p in caminhos], fundo.k, 0.01)
        assert texto == fundo._caminho(caminhos).getCode()


def test_o_que_o_nucleo_nao_resolve_fica_com_a_referencia(monkeypatch):
    """Sem núcleo ou com recusa (None), o canvas recebe o caminho da referência."""
    p = NumpyPath2d(Path((1.0, 2.0)))
    q = Path((1.0, 2.0))
    q.line_to((3.0, 4.0))
    saidas = []
    for modulo in (None, SimpleNamespace(caminho_pdf=lambda *a: None), nucleo.modulo()):
        monkeypatch.setattr(nucleo, "modulo", lambda m=modulo: m)
        c = _canvas()
        fundo = sf._FundoReportLab(c, 2.0)
        antes = len(c._code)
        fundo._desenhar_caminho([NumpyPath2d(q)], 1, 0)
        fundo._desenhar_caminho([NumpyPath2d(q)], 0, 1, 0)
        fundo._desenhar_caminho([p], 1, 0)
        saidas.append(c._code[antes:])
    assert saidas[0] == saidas[1] == saidas[2]
    assert saidas[0][:2] == ["n 2 4 m 6 8 l", "S"]


# --- blocos fixos -----------------------------------------------------------------------------------------------------
def _documento(texto="NÃO LIBERADO", cor_layer=1, onde=(5.0, 5.0), vazio=True):
    dxf = ezdxf.new("R2018", setup=True)
    dxf.layers.add("CARIMBO", color=cor_layer, linetype="DASHED")
    b = dxf.blocks.new(bf.nomes_fixos()[0])
    a = {"layer": "CARIMBO"}
    b.add_solid([(0, 0), (9, 0), (0, 4), (9, 4)], dxfattribs=a)
    b.add_line((0, 0), (40, 0), dxfattribs=a)
    b.add_circle((3, 3), 2, dxfattribs=a)
    b.add_text(texto, height=2.5, dxfattribs=a)
    b.add_lwpolyline([(0, 0), (5, 1, 0, 0, 0.5), (6, 6)], dxfattribs=a)
    h = b.add_hatch(color=3, dxfattribs=a)
    h.paths.add_polyline_path([(0, 0), (4, 0), (4, 4)], is_closed=True)
    h.paths.add_edge_path().add_arc((10, 10), 2, 0, 360)
    if vazio:                                               # como as sólidas do template do escritório
        from ezdxf.entities.gradient import Gradient
        h.gradient = Gradient(kind=0, num=0)
    dxf.modelspace().add_line((0, 0), (1, 1))
    dxf.modelspace().add_blockref(b.name, onde)
    dxf.modelspace().add_line((2, 0), (1, 1))
    return dxf


def _pdf(dxf):
    c = _canvas()
    sf.desenhar_no_canvas(c, dxf)
    return c._code


def _arquivo(dxf, caminho, rapida=True):
    from contextlib import nullcontext
    with bf.gravacao_rapida(dxf) if rapida else nullcontext():
        dxf.saveas(caminho)
    linhas = [x for x in caminho.read_text(encoding="utf-8").splitlines() if " @ " not in x]      # a data da gravação
    i = linhas.index("BLOCKS")
    return linhas[i:]


@pytest.fixture(autouse=True)
def _sem_guardado():
    bf._PDF.clear()
    bf._TEXTOS.clear()


def test_o_bloco_repetido_no_pdf_e_o_mesmo_desenho():
    primeiro = _pdf(_documento())
    assert len(bf._PDF) == 1
    segundo = _pdf(_documento())
    assert len(bf._PDF) == 1 and segundo == primeiro


@pytest.mark.parametrize("mudanca", [{"texto": "R01"}, {"cor_layer": 5}, {"onde": (6.0, 5.0)}, {"vazio": False}])
def test_o_bloco_que_mudou_e_desenhado_de_novo(mudanca):
    _pdf(_documento())
    com_guardado = _pdf(_documento(**mudanca))
    assert len(bf._PDF) == 2
    bf._PDF.clear()
    assert com_guardado == _pdf(_documento(**mudanca))


def test_o_bloco_que_a_chave_nao_descreve_segue_o_caminho_normal():
    dxf = _documento()
    dxf.blocks.get(bf.nomes_fixos()[0]).add_ellipse((0, 0), (3, 0), 0.5)
    _pdf(dxf)
    assert not bf._PDF


def test_o_dxf_do_bloco_repetido_e_o_mesmo_texto(tmp_path):
    dxf = _documento()
    linha = next(iter(dxf.blocks.get(bf.nomes_fixos()[0])))
    linha.set_xdata("ACAD", [(1000, "x")])                  # com anexo: sai pelo ezdxf
    _arquivo(_documento(), tmp_path / "antes.dxf")          # enche o guardado com outro documento
    assert bf._TEXTOS
    rapido = _arquivo(dxf, tmp_path / "a.dxf")
    assert rapido == _arquivo(dxf, tmp_path / "b.dxf", rapida=False)


# --- cópias -----------------------------------------------------------------------------------------------------------
def test_as_copias_rapidas_sao_iguais_e_independentes():
    from copy import deepcopy

    from estructo.desenho import copias_ezdxf
    copias_ezdxf.acelerar()
    bloco = _documento().blocks.get(bf.nomes_fixos()[0])
    h = bloco.query("HATCH").first
    e = h.paths.paths[1]
    e.add_line((0, 0), (1, 1))
    e.add_ellipse((0, 0), (2, 0), 0.5)
    e.add_spline(control_points=[(0, 0), (1, 1), (2, 0), (3, 1)], degree=3)
    h.set_pattern_fill("ANSI31")
    retrato = lambda x: [(type(p).__name__, {k: v for k, v in vars(p).items() if k != "edges"},      # noqa: E731
                          [(type(a).__name__, vars(a)) for a in getattr(p, "edges", [])]) for p in x.paths.paths]
    antes, copia = deepcopy(retrato(h)), h.copy()
    assert retrato(copia) == antes
    copia.translate(5, 5, 0)
    copia.paths.paths[0].vertices.pop()
    assert retrato(h) == antes and retrato(copia) != antes
    p = bloco.query("LWPOLYLINE").first
    q = p.copy()
    assert q.lwpoints.values.tolist() == p.lwpoints.values.tolist()
    q.translate(1, 0, 0)
    assert q.lwpoints.values.tolist() != p.lwpoints.values.tolist()


# --- o código no nome do arquivo --------------------------------------------------------------------------------------
@pytest.mark.parametrize("manuais", [{}, {"codigo": "X-01"}, {"data": "01/01/2026"}])
def test_o_codigo_do_carimbo_e_o_dos_dados_do_carimbo(manuais):
    from estructo.desenho import carimbo as cb
    from tests.test_carimbo_p7b import _projeto
    p, e, _ = _projeto()
    for f in e.folhas:
        f.carimbo_manual = dict(manuais)
        codigo = cb.codigo_do_carimbo(p, e, f)
        assert codigo and codigo == cb.dados_do_carimbo(p, e, f)["codigo"]


def test_o_carimbo_do_template_entra_no_guardado(com_template):  # noqa: F811
    """O carimbo montado pela folha (template sintético), não só o bloco deste arquivo."""
    from estructo.desenho import template_escritorio as te
    from tests.test_carimbo_p7b import _projeto
    p, e, _ = _projeto()
    paginas = []
    for _i in range(2):
        dxf = sf.dxf_da_folha(p, e, e.folhas[0])
        te.fontes_substitutas(dxf)
        paginas.append(_pdf(dxf))
    assert te.NOME_BLOCO_CARIMBO in dxf.blocks
    assert len(bf._PDF) == len([n for n in bf.nomes_fixos() if n in dxf.blocks])
    assert paginas[0] == paginas[1]
