"""I.3: malha dos prismas e renderer VTK da Cena3D (ADR-0005). Sem janela: VTK fora da tela.

Oráculos por contagem manual:
- Caixa (prisma de base com 4 vértices): 8 pontos, 2·2 + 2·4 = 12 triângulos, 4·3 = 12 arestas.
- Laje 5 × 4 com furo 1 × 1: planta com 8 vértices e 1 furo → 8 + 2 − 2 = 8 triângulos por tampa; paredes
  2·(4 + 4) = 16; total 2·8 + 16 = 32 triângulos; arestas 3·(4 + 4) = 24.
- Volume pelo teorema da divergência (soma de det(v0, v1, v2)/6 sobre os triângulos, normais para fora):
  caixa 0,2 × 0,4 × 3 = 0,24 m³; laje (20 − 1) × 0,12 = 2,28 m³.
- Lotes: um por (pavimento, tipo). Edifício de teste da I.1: pilar em 2 pavimentos, viga e laje em um cada
  → pilar no térreo, pilar no tipo, viga no tipo, laje no térreo = 4 lotes.
"""
import math

import pytest

np = pytest.importorskip("numpy")
from estructo.cena3d import Camera, Cena3D, PlanoCorte  # noqa: E402
from estructo.geometria.solidos import Prisma  # noqa: E402
from estructo_ui.vista3d.malha import malha_de_prismas  # noqa: E402

from tests.test_cena3d import _edificio  # noqa: E402


def _volume(m):
    v = m.pontos[m.triangulos]
    return float(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6)


def test_malha_da_caixa():
    p = Prisma("a", "e", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), z0=0.0, z1=3.0)
    m = malha_de_prismas([p])
    assert (len(m.pontos), len(m.triangulos), len(m.arestas)) == (8, 12, 12)
    assert _volume(m) == pytest.approx(0.24)
    # contorno horário dá a mesma malha para fora
    q = Prisma("b", "e", "Pilar", "pav", 1, ((0, 0.4), (0.2, 0.4), (0.2, 0), (0, 0)), z0=0.0, z1=3.0)
    assert _volume(malha_de_prismas([q])) == pytest.approx(0.24)


def test_malha_da_laje_com_furo_e_varios_prismas():
    laje = Prisma("l", "L1", "Laje", "pav", 1, ((0, 0), (5, 0), (5, 4), (0, 4)),
                  furos=(((1, 1), (2, 1), (2, 2), (1, 2)),), z0=2.88, z1=3.0)
    m = malha_de_prismas([laje])
    assert (len(m.triangulos), len(m.arestas)) == (32, 24)
    assert _volume(m) == pytest.approx(19 * 0.12)
    caixa = Prisma("a", "e", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), z0=0.0, z1=3.0)
    m2 = malha_de_prismas([laje, caixa])
    assert list(np.bincount(m2.elemento)) == [32, 12]
    assert _volume(m2) == pytest.approx(19 * 0.12 + 0.24)
    assert malha_de_prismas([]).triangulos.shape == (0, 3)


def test_malha_em_coordenadas_utm_fica_exata():
    x0, y0 = 500_000.0, 7_400_000.0
    p = Prisma("a", "e", "Pilar", "pav", 1, ((x0, y0), (x0 + 0.2, y0), (x0 + 0.2, y0 + 0.4), (x0, y0 + 0.4)),
               z0=0.0, z1=3.0)
    m = malha_de_prismas([p])
    assert m.pontos.dtype == np.float64
    assert m.pontos[:, 0].max() - m.pontos[:, 0].min() == pytest.approx(0.2, abs=1e-9)


vtk = pytest.importorskip("vtkmodules")


@pytest.fixture
def renderer():
    from estructo_ui.vista3d.renderer_vtk import RendererVTK      # registra a fábrica do OpenGL antes da janela
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(320, 200)
    r = RendererVTK(janela, ssao=False)
    yield r
    janela.Finalize()


def test_lotes_por_pavimento_e_tipo_e_atualizacao_por_diferenca(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    assert renderer.atualizar() == 4 and len(renderer.lotes) == 4
    assert {k[1] for k in renderer.lotes} == {"Pilar", "Viga", "Laje"}
    assert renderer.atualizar() == 0                          # nada mudou: nada refeito
    # tirar a viga: só o lote da viga muda (e some, porque ficou vazio)
    viga = next(p for p in cena.prismas() if p.tipo == "Viga")
    for p in cena.por_elemento.pop(viga.elemento_id):
        renderer.remover(p.id)
    assert renderer.atualizar() == 1 and len(renderer.lotes) == 3
    n_atores = renderer.ren.GetActors().GetNumberOfItems()
    assert n_atores == 2 * 3                                  # sólido e arestas por lote
    renderer.desenhar()


def test_estados_selecao_corte_e_camera(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    renderer.atualizar()
    terreo, tipo = sorted(e.pavimentos, key=lambda p: p.cota)
    cena.definir_modo("isolado", terreo.id)
    for (pav, _), lote in renderer.lotes.items():
        assert bool(lote.solido.GetVisibility()) == (pav == terreo.id)
    cena.definir_modo("vizinhos", terreo.id)
    for (pav, _), lote in renderer.lotes.items():
        assert lote.solido.GetVisibility()
        assert lote.solido.GetProperty().GetOpacity() == pytest.approx(1.0 if pav == terreo.id else 0.25)
    pilar = e.pilares[0].id
    cena.selecionar([pilar])
    renderer.atualizar()
    assert set(renderer.lote_selecao.prismas) == {p.id for p in cena.por_elemento[pilar]}
    cena.cortar(PlanoCorte((1.0, 0.0, 0.0), (1.0, 0.0, 0.0)))
    for lote in (*renderer.lotes.values(), renderer.lote_selecao):
        assert lote.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 1
    cena.cortar(None)
    assert all(l.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 0 for l in renderer.lotes.values())
    cam = Camera((1.0, 2.0, 3.0), (11.0, -8.0, 13.0), (0.0, 0.0, 1.0), True, math.radians(30.0), 12.0)
    renderer.definir_camera(cam)
    lida = renderer.camera()
    assert lida.alvo == pytest.approx(cam.alvo) and lida.posicao == pytest.approx(cam.posicao)
    assert lida.ortogonal and lida.escala_ortogonal == pytest.approx(12.0)
    assert lida.campo_visao == pytest.approx(cam.campo_visao)
    renderer.desenhar()


def test_selecao_mantem_furos_e_some_no_pavimento_oculto(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    laje = e.pavimentos[0].lajes[0]
    cena.selecionar([laje.id])
    renderer.atualizar()
    (p,) = renderer.lote_selecao.prismas.values()
    assert p.furos and p is cena.por_elemento[laje.id][0]           # mesma geometria, furo e abertura incluídos
    tipo = sorted(e.pavimentos, key=lambda q: q.cota)[1]
    cena.definir_modo("isolado", tipo.id)                          # laje do térreo fica oculta
    renderer.atualizar()
    assert renderer.lote_selecao.prismas == {} and renderer.lote_selecao.solido is None
