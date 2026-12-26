"""JA.9 (15/12/2026): com a câmera andando, a camada das nervuras sai de vista e não é refeita; ao parar, volta e se
refaz para a câmera nova (as barras lisas ficam o tempo todo)."""
import pytest

from estructo.colisao import barra3d as b3


def _renderer():
    from vtkmodules.vtkRenderingCore import vtkRenderWindow

    from estructo.colisao import cena as cn
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(400, 300)
    r = RendererVTK(janela, ssao=False)
    b = b3.Barra3D("N1", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), 16.0)
    for x in cn.solidos([b]):
        r.adicionar(x)
    r.definir_nervuras([b])
    cam = r.ren.GetActiveCamera()
    cam.SetFocalPoint(0.5, 0.0, 0.0)
    cam.SetPosition(0.5, -0.15, 0.05)
    cam.SetViewUp(0, 0, 1)
    return janela, r, cam


def test_pausa_esconde_e_nao_refaz():
    pytest.importorskip("vtkmodules")
    janela, r, cam = _renderer()
    try:
        r.desenhar()
        antes = r.lote_nervuras.solido
        assert antes is not None and antes.GetVisibility()
        r.pausar_nervuras(True)
        assert not antes.GetVisibility()
        cam.SetPosition(0.2, -0.12, 0.05)                         # a câmera anda: nada é refeito
        r.desenhar()
        assert r.lote_nervuras.solido is antes and not antes.GetVisibility()
        r.pausar_nervuras(False)                                  # parou: volta e se refaz para a câmera nova
        assert antes.GetVisibility()
        r.desenhar()
        assert r.lote_nervuras.solido is not None and r.lote_nervuras.solido.GetVisibility()
    finally:
        janela.Finalize()


def test_vista_pausa_ao_andar_e_volta_ao_parar(qtbot):
    pytest.importorskip("vtkmodules")
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    pausas = []
    v.renderer.pausar_nervuras = lambda p: pausas.append(p)
    from estructo.colisao import nervuras as nv
    v.renderer.nervuras = nv.Nervuras()                       # há nervuras na cena
    v._camera_andando()                                       # o que o arrasto, a roda e o andar chamam
    assert pausas == [True] and v._relogio_nervuras.isActive()
    qtbot.waitUntil(lambda: pausas == [True, False], timeout=3000)
