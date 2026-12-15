"""JA.7 (15/12/2026): as normais das nervuras saem do filtro trecho a trecho, guardadas, e a camada junta as prontas.
Oráculo: o filtro de antes na camada inteira (os trechos concatenados); cada triângulo tem de sair com os mesmos três
vértices e as mesmas normais, na mesma ordem (o quadro na tela é o mesmo)."""
import numpy as np
import pytest

from estructo.colisao import barra3d as b3


def _triangulos(poly):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    pts = vtk_to_numpy(poly.GetPoints().GetData())
    tri = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    nrm = vtk_to_numpy(poly.GetPointData().GetNormals())
    return pts[tri], nrm[tri]


@pytest.mark.parametrize("realista", [False, True])
def test_mesmas_normais_da_camada_inteira(realista):
    pytest.importorskip("vtkmodules")
    from vtkmodules.vtkRenderingCore import vtkRenderWindow

    from estructo.colisao import cena as cn
    from estructo_ui.vista3d import renderer_vtk as rv
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(400, 300)
    r = rv.RendererVTK(janela, ssao=False)
    r.realista = realista
    try:
        barras = [b3.Barra3D("N1", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), 16.0),
                  b3.Barra3D("N2", ((0.2, 0.05, 0.0), (0.8, 0.05, 0.0), (0.8, 0.05, 0.3)), 12.5),
                  b3.Barra3D("N3", ((0.4, -0.04, -0.02), (0.4, -0.04, 0.4)), 10.0)]
        for x in cn.solidos(barras):
            r.adicionar(x)
        r.definir_nervuras(barras)
        cam = r.ren.GetActiveCamera()
        cam.SetFocalPoint(0.5, 0.0, 0.0)
        cam.SetPosition(0.5, -0.25, 0.08)
        cam.SetViewUp(0, 0, 1)
        r.desenhar()
        solido = r.lote_nervuras.solido
        assert solido is not None and len(set(r.lote_nervuras.elementos)) >= 2
        novo = solido.GetMapper().GetInput()
        # a camada de antes: as malhas cruas concatenadas e o filtro de normais nela inteira
        trechos = [t for t in r.nervuras._malhas]
        malhas = [r.nervuras._malhas[k] for k in r._normais_nervuras if k in trechos
                  and r._normais_nervuras[k][0] is r.nervuras._malhas[k][0]]
        usados = [k for k in r._normais_nervuras if k in trechos]
        ordem = [(e, k) for e, k in zip(r.lote_nervuras.elementos, usados)]
        assert len(ordem) == len(r.lote_nervuras.elementos)
        nv_ = [len(v) for v, _f in malhas]
        base = np.concatenate(([0], np.cumsum(nv_)[:-1]))
        pontos = np.concatenate([v for v, _f in malhas])
        tri = np.concatenate([f + b for (_v, f), b in zip(malhas, base)])
        antigo = rv._normais_por_vertice(rv._poly(pontos, tri, "polys")).GetOutput()
        pa, na = _triangulos(antigo)
        pn, nn = _triangulos(novo)
        assert np.array_equal(pa, pn) and np.array_equal(na, nn)
        cam.SetPosition(0.5, -0.22, 0.12)                       # mexer a câmera reaproveita as guardadas
        guardadas = dict(r._normais_nervuras)
        r.desenhar()
        assert all(r._normais_nervuras[k] is guardadas[k] for k in guardadas if k in r._normais_nervuras)
    finally:
        janela.Finalize()
