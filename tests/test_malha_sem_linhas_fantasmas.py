"""Malha da vista 3D sem linhas fantasmas (pedido do Eng. Rodrigo de 27/11/2026, print da vista 3D com traços na borda
da laje e linhas duplas): aresta só onde a superfície do elemento dobra. Oráculo: contagem manual das arestas."""
import numpy as np
import pytest

from estructo.geometria.encontros import recortar_encontros
from estructo.geometria.solidos import Prisma
from estructo_ui.vista3d.malha import _peca, malha_de_prismas


def _malha(prismas):
    """Como a vista: recorte dos encontros (que marca as emendas) e depois a malha."""
    return malha_de_prismas([p for lista in recortar_encontros(prismas).values() for p in lista])


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _p(ident, elemento, tipo, contorno, z0, z1, **kw):
    return Prisma(ident, elemento, tipo, "pav", 1, contorno, (), z0, z1, **kw)


def _verticais(v, a):
    return [(i, j) for i, j in a if abs(v[i][2] - v[j][2]) > 1e-9]


def test_vertice_alinhado_nao_ganha_aresta_vertical():
    # retângulo 4 × 1 com um vértice no meio do lado de baixo (como o recorte deixa na borda da laje):
    # 5 vértices, 4 quinas → 4 arestas verticais (antes 5); anéis de baixo e de cima com 5 lados cada
    contorno = ((0.0, 0.0), (2.0, 0.0), (4.0, 0.0), (4.0, 1.0), (0.0, 1.0))
    v, _t, a = _peca(_p("L1:0", "L1", "Laje", contorno, 0.0, 0.12))
    assert len(_verticais(v, a)) == 4
    assert len(a) - 4 == 10


def test_estaca_circular_sem_verticais_e_quina_viva_com():
    # 28/11/2026: polígono de 48 lados (a estaca e o pilar circular) muda 360/48 = 7,5° por vértice, abaixo dos 20° de
    # dobra → nenhuma aresta vertical; ficam os anéis de baixo e de cima (2 × 48 = 96). Octógono: 45° → 8 verticais.
    import math
    from estructo.geometria.solidos import circulo_pilar
    v, _t, a = _peca(_p("E1:0", "B1", "Estaca", circulo_pilar(0.0, 0.0, 0.4), -8.0, 0.0))
    assert len(_verticais(v, a)) == 0 and len(a) == 96
    octo = tuple((math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) for k in range(8))
    v, _t, a = _peca(_p("P1:0", "P1", "Pilar", octo, 0.0, 3.0))
    assert len(_verticais(v, a)) == 8


def test_estaca_ganha_silhueta_da_camera(renderer):
    # estaca de 0,40 m de 0 a −8 m vista de lado (câmera em +x, projeção paralela): a silhueta são as 2 geratrizes
    # extremas (y = ±raio), verticais de 8 m; as arestas montadas da estaca são só os 2 anéis (nenhuma vertical), e o
    # que a silhueta acrescenta na horizontal fica sobre esses anéis (z = 0 ou −8)
    from estructo.cena3d import Camera
    from estructo.geometria.solidos import circulo_pilar
    from vtkmodules.util.numpy_support import vtk_to_numpy
    renderer.adicionar(_p("E1:0", "B1", "Estaca", circulo_pilar(0.0, 0.0, 0.4), -8.0, 0.0))
    renderer.definir_camera(Camera((0.0, 0.0, -4.0), (20.0, 0.0, -4.0), (0.0, 0.0, 1.0), True, 0.6, 10.0))
    renderer.desenhar()
    lote = next(iter(renderer.lotes.values()))
    saida = lote.linhas.GetMapper().GetInput()
    pts = vtk_to_numpy(saida.GetPoints().GetData())
    linhas = vtk_to_numpy(saida.GetLines().GetConnectivityArray()).reshape(-1, 2)
    verticais = [(i, j) for i, j in linhas if abs(pts[i][2] - pts[j][2]) > 1e-9]
    assert len(verticais) == 2
    assert all(abs(pts[i][2]) < 1e-9 or abs(pts[i][2] + 8.0) < 1e-9 for par in linhas for i in par)
    ys = sorted(float(pts[i][1]) for i, _j in verticais)
    assert ys[0] < -0.19 and ys[1] > 0.19


def test_lances_do_mesmo_pilar_sem_linha_na_emenda():
    # pilar 20 × 50 em dois lances (0..3 e 3..6): na emenda a face continua plana → os 4 lados do anel de cima do
    # lance de baixo e os 4 do anel de baixo do lance de cima somem. Manual: 2 × 12 = 24 arestas → 24 − 8 = 16
    sec = _ret(-0.1, -0.25, 0.1, 0.25)
    m = _malha([_p("P1:a", "P1", "Pilar", sec, 0.0, 3.0), _p("P1:b", "P1", "Pilar", sec, 3.0, 6.0)])
    assert len(m.arestas) == 16
    z = m.pontos[m.arestas][:, :, 2]
    horizontais_na_emenda = np.all(np.isclose(z, 3.0), axis=1).sum()
    assert horizontais_na_emenda == 0


def test_pilares_diferentes_empilhados_mantem_a_linha():
    # elementos diferentes (pilar que nasce sobre outro): a linha entre objetos fica, como no Trimble
    sec = _ret(-0.1, -0.25, 0.1, 0.25)
    m = _malha([_p("P1:a", "P1", "Pilar", sec, 0.0, 3.0), _p("P2:a", "P2", "Pilar", sec, 3.0, 6.0)])
    assert len(m.arestas) == 24


def test_lance_mais_largo_mantem_o_degrau():
    # lance de cima 20 × 40 sobre o de baixo 20 × 50 (variação de seção). Na emenda, os 2 lados de x = ±0,10 do anel
    # de baixo do lance de cima (0,40 m) estão contidos nos lados do de baixo (0,50 m), com o lance de baixo do mesmo
    # lado → somem. Os lados do de baixo não cabem nos do de cima (sobra o degrau de 5 cm) → ficam, e os lados de
    # y = ±0,20 do de cima ficam (dobra real sobre o topo do de baixo). Manual: 24 − 2 = 22.
    m = _malha([_p("P1:a", "P1", "Pilar", _ret(-0.1, -0.25, 0.1, 0.25), 0.0, 3.0),
                          _p("P1:b", "P1", "Pilar", _ret(-0.1, -0.20, 0.1, 0.20), 3.0, 6.0)])
    assert len(m.arestas) == 22


# --- profundidade das arestas e seção de costas (27/11/2026: os traços que ainda sobravam no print do corte) ---------

@pytest.fixture
def renderer():
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(320, 200)
    r = RendererVTK(janela, ssao=False)
    yield r
    janela.Finalize()


def _deslocamentos(mapper, poligono: bool):
    from vtkmodules.vtkCommonCore import reference
    from vtkmodules.vtkRenderingCore import vtkMapper
    f, u, fs, us = reference(0.0), reference(0.0), reference(0.0), reference(0.0)
    if poligono:
        mapper.GetRelativeCoincidentTopologyPolygonOffsetParameters(f, u)
        vtkMapper.GetResolveCoincidentTopologyPolygonOffsetParameters(fs, us)
    else:
        mapper.GetRelativeCoincidentTopologyLineOffsetParameters(f, u)
        vtkMapper.GetResolveCoincidentTopologyLineOffsetParameters(fs, us)
    return float(f) + float(fs), float(u) + float(us)


def test_aresta_sem_puxao_e_face_recua_menos_que_a_capa(renderer):
    # o VTK aplica as unidades no shader: 1 unidade = 1,6e-5 de profundidade normalizada, que em perspectiva vale
    # Δd = 1,6e-5 · u · d² / near. Manual, a 20 m do olho com near = 0,05 m (o do edifício-modelo, 0,0516):
    # antes (aresta −4, face +2) → 1,6e-5 · 6 · 400 / 0,05 = 0,77 m, mais que a laje inteira; agora a aresta fica na
    # própria profundidade e a face recua 0,1 unidade → 1,6e-5 · 0,1 · 400 / 0,05 = 0,0128 m, menos que a capa de 5 cm
    renderer.adicionar(_p("L1:0", "L1", "Laje", _ret(0, 0, 4, 4), 2.95, 3.0))
    renderer.atualizar()
    lote = next(iter(renderer.lotes.values()))
    assert _deslocamentos(lote.linhas.GetMapper(), False) == pytest.approx((0.0, 0.0))
    fator, unidades = _deslocamentos(lote.solido.GetMapper(), True)
    assert 1.6e-5 * unidades * 20.0 ** 2 / 0.05 < 0.05
    # recua pela inclinação: aresta de face rasante não sai tracejada (0,5 já falha); com 1 pixel inteiro a capa de 5 cm
    # de laje distante (pixel do tamanho da capa) recuava atrás das nervuras e saía pontilhada no antisserrilhado
    assert 0.5 < fator < 1.0


def test_secao_cortada_de_costas_nao_aparece(renderer):
    # pilar 0,20 × 0,50 de 0 a 3 m; caixa de x = 0 a 1 (corta o pilar em x = 0, normal +x, fica o lado de x > 0)
    # e de z até 1,5 (corta em z = 1,5, normal −z). Câmera em +x e acima: a face cortada em x = 0 olha para −x, de
    # costas → escondida (ela fica atrás do próprio pilar); a de z = 1,5 olha para cima, de frente → aparece.
    # Câmera em −x: as duas de frente.
    from estructo.cena3d import CaixaCorte, Camera
    renderer.adicionar(_p("P1:0", "P1", "Pilar", _ret(-0.1, -0.25, 0.1, 0.25), 0.0, 3.0))
    renderer.definir_corte(CaixaCorte((0.0, -1.0, -1.0), (1.0, 1.0, 1.5)))
    renderer.definir_camera(Camera((0.0, 0.0, 1.0), (10.0, 0.0, 6.0), (0.0, 0.0, 1.0), False, 0.6, 0.0))
    renderer.desenhar()
    por_normal = {tuple(lote.plano.normal): lote for lote in renderer.lotes_corte}
    assert set(por_normal) == {(1.0, 0.0, 0.0), (0.0, 0.0, -1.0)}
    assert not por_normal[(1.0, 0.0, 0.0)].solido.GetVisibility()
    # caixa no estilo Trimble (regra do Eng. Rodrigo de 28/11/2026, «todas as arestas em contato com a caixa recebem
    # o destaque verde»): a face cheia de trás some, mas o contorno dela fica (aresta da face lateral que encosta na
    # caixa); fora do estilo Trimble o contorno de trás também some
    assert por_normal[(1.0, 0.0, 0.0)].linhas.GetVisibility() == renderer.aparencia_trimble
    assert por_normal[(0.0, 0.0, -1.0)].solido.GetVisibility()
    renderer.definir_camera(Camera((0.0, 0.0, 1.0), (-10.0, 0.0, 6.0), (0.0, 0.0, 1.0), False, 0.6, 0.0))
    renderer.desenhar()
    assert all(lote.solido.GetVisibility() and lote.linhas.GetVisibility() for lote in renderer.lotes_corte)
