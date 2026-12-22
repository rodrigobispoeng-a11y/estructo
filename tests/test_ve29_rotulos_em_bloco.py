"""VE.29 (22/12/2026): os valores dos diagramas num desenho só. Oráculo: a imagem do posicionador de rótulos do VTK
(`vtkLabelPlacementMapper`, o de antes) com os mesmos pontos, textos, prioridades e câmera, pixel a pixel."""
import os

import numpy as np
import pytest
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy

from estructo_ui.janelas import visualizador_esforcos as vz
from estructo_ui.vista3d import rotulos_em_bloco as rb
from test_ve24_limites_da_cena import janela  # noqa: F401  (fixture)
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)

COR = vz.COR_VALORES


def _tem_nucleo():
    from estructo.geometria import nucleo
    return getattr(nucleo.modulo(), "RotulosEmBloco", None) is not None


if not _tem_nucleo() and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise AssertionError("núcleo compilado sem RotulosEmBloco")
com_nucleo = pytest.mark.skipif(not _tem_nucleo(), reason="núcleo compilado sem RotulosEmBloco")


def _do_vtk(pontos, prioridade, textos, tamanho):
    """Os rótulos pelo posicionador do VTK, como em `atores_diagramas` sem `dpi`."""
    from vtkmodules.vtkCommonCore import vtkPoints, vtkStringArray
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor2D
    from vtkmodules.vtkRenderingLabel import vtkLabelPlacementMapper, vtkPointSetToLabelHierarchy
    pts, txt = vtkPoints(), vtkStringArray()
    pts.SetData(numpy_to_vtk(pontos, deep=True))
    txt.SetName("rotulos")
    for t in textos:
        txt.InsertNextValue(t)
    pri = numpy_to_vtk(prioridade, deep=True)
    pri.SetName("prioridade")
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.GetPointData().AddArray(txt)
    poly.GetPointData().AddArray(pri)
    hier = vtkPointSetToLabelHierarchy()
    hier.SetInputData(poly)
    hier.SetLabelArrayName("rotulos")
    hier.SetPriorityArrayName("prioridade")
    tp = hier.GetTextProperty()
    tp.SetFontSize(tamanho)
    tp.SetColor(*COR)
    tp.SetBold(False)
    tp.SetShadow(False)
    m = vtkLabelPlacementMapper()
    m.SetInputConnection(hier.GetOutputPort())
    a = vtkActor2D()
    a.SetMapper(m)
    return a


class _Tela:
    """Uma janela do VTK fora da tela, com os atores postos nela."""

    def __init__(self, atores, tela=(700, 500), dpi=72, paralela=False):
        import vtkmodules.vtkRenderingFreeType  # noqa: F401
        import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
        from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindow
        self.ren, self.jan = vtkRenderer(), vtkRenderWindow()
        self.jan.SetOffScreenRendering(1)
        self.jan.SetSize(*tela)
        self.jan.SetDPI(dpi)
        self.jan.AddRenderer(self.ren)
        self.ren.SetBackground(*vz.COR_FUNDO_TQS)
        self.ren.GetActiveCamera().SetParallelProjection(paralela)
        self.ren.GetActiveCamera().SetParallelScale(9.0)
        self.atores = []
        self.trocar(atores)
        self.ren.AddObserver("StartEvent", self._antes)
        self.jan.Render()                               # o posicionador do VTK não desenha no 1º quadro da janela

    def _antes(self, ren, _evento):
        for a in self.atores:
            if hasattr(a, "em_bloco"):
                assert a.em_bloco.atualizar(ren, a)

    def trocar(self, atores):
        for a in self.atores:
            self.ren.RemoveViewProp(a)
        self.atores = list(atores)
        for a in atores:
            self.ren.AddViewProp(a)

    def foto(self, vista):
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        pos, alvo, abertura = vista
        cam = self.ren.GetActiveCamera()
        cam.SetPosition(*pos)
        cam.SetFocalPoint(*alvo)
        cam.SetViewUp(0, 0, 1)
        cam.SetViewAngle(abertura)
        cam.SetClippingRange(0.5, 500.0)
        self.jan.Render()
        f = vtkWindowToImageFilter()
        f.SetInput(self.jan)
        f.ReadFrontBufferOff()
        f.Update()
        im = f.GetOutput()
        w, h, _ = im.GetDimensions()
        return vtk_to_numpy(im.GetPointData().GetScalars()).reshape(h, w, -1).copy()

    def fechar(self):
        self.jan.Finalize()


def _imagens(atores, vistas, **k):
    """Uma imagem por vista (posição, alvo, ângulo de abertura) com os atores na cena."""
    tela = _Tela(atores, **k)
    saida = [tela.foto(v) for v in vistas]
    tela.fechar()
    return saida


def _caso(n, semente, repetidos=0):
    g = np.random.default_rng(semente)
    pontos = (g.uniform(-1, 1, (n, 3)) * (20.0, 12.0, 1.5)).astype(np.float32)
    if repetidos:                                       # no mesmo ponto: o VTK os afasta numa espiral
        pontos[-repetidos:] = pontos[g.integers(0, 8, repetidos)]
    valores = g.choice([1.0, 30.0, 4000.0], n) * g.uniform(-1, 1, n)
    prioridade = (1000 * np.abs(valores) / np.abs(valores).max()).astype(np.int32)       # com muitos empates
    return pontos, prioridade, vz._fmt_lista(valores.tolist())


VISTAS = [((0, -60, 40), (0, 0, 0), 30), ((35, -30, 25), (2, 1, 0), 30), ((35, -30, 25), (2, 1, 0), 9),
          ((0, 0, 70), (0, 0.01, 0), 25), ((3, -2, 1.5), (12, 8, 0), 60)]


@com_nucleo
@pytest.mark.parametrize("n, repetidos, tamanho", [(1, 0, 11), (5, 0, 11), (40, 6, 14), (900, 60, 11), (2500, 0, 9)])
def test_mesma_imagem_do_vtk(n, repetidos, tamanho):
    pontos, prioridade, textos = _caso(max(n, 2), n, repetidos)
    novo = rb.criar(pontos, prioridade, textos, tamanho, COR, 72)
    assert novo is not None and novo.n_rotulos == len(textos)
    esperado = _imagens([_do_vtk(pontos, prioridade, textos, tamanho)], VISTAS)
    obtido = _imagens([novo], VISTAS)
    vazio = _imagens([], VISTAS[:1])[0]
    assert (esperado[0] != vazio).any()                 # há valores na imagem
    for a, b in zip(esperado, obtido):
        assert np.array_equal(a, b)


@com_nucleo
@pytest.mark.parametrize("dpi, paralela", [(108, False), (90, True)])
def test_mesma_imagem_noutra_resolucao_e_projecao(dpi, paralela):
    pontos, prioridade, textos = _caso(300, 5, 80)
    k = {"dpi": dpi, "paralela": paralela}
    esperado = _imagens([_do_vtk(pontos, prioridade, textos, 11)], VISTAS, **k)
    for a, b in zip(esperado, _imagens([rb.criar(pontos, prioridade, textos, 11, COR, dpi)], VISTAS, **k)):
        assert np.array_equal(a, b)


@com_nucleo
def test_duas_janelas_abertas_trocar_e_fechar_uma():
    """A textura das letras é de cada ator: a de uma janela não serve na placa para a outra."""
    casos = [_caso(200, s) for s in (1, 2, 3)]
    v = VISTAS[0]
    certo = [_imagens([_do_vtk(*c, 11)], [v])[0] for c in casos]
    a, b = (_Tela([rb.criar(*c, 11, COR, 72)]) for c in casos[:2])
    assert np.array_equal(a.foto(v), certo[0]) and np.array_equal(b.foto(v), certo[1])
    a.trocar([rb.criar(*casos[2], 11, COR, 72)])
    assert np.array_equal(a.foto(v), certo[2]) and np.array_equal(b.foto(v), certo[1])
    b.fechar()
    assert np.array_equal(a.foto(v), certo[2])
    a.trocar([rb.criar(*casos[0], 11, COR, 72)])
    assert np.array_equal(a.foto(v), certo[0])
    a.fechar()


@com_nucleo
def test_resolucao_que_muda_com_a_janela_aberta():
    """O QVTK acerta a resolução (escala do Windows) só quando a janela aparece, depois de os valores estarem na cena."""
    caso, v = _caso(200, 4), VISTAS[0]
    tela = _Tela([rb.criar(*caso, 11, COR, 72)])
    tela.foto(v)
    tela.jan.SetDPI(108)
    assert np.array_equal(tela.foto(v), _imagens([_do_vtk(*caso, 11)], [v], dpi=108)[0])
    tela.fechar()


@com_nucleo
def test_resolucao_em_que_so_o_vtk_serve_refaz_os_valores(janela, qtbot, monkeypatch):  # noqa: F811
    from vtkmodules.vtkRenderingLabel import vtkLabelPlacementMapper
    j = janela
    assert hasattr(j._atores["valores"][0], "em_bloco")
    monkeypatch.setattr(rb, "letras", lambda *_a: None)
    j.vista.renderer.ren.GetRenderWindow().SetDPI(100)
    j.vista._antes_do_quadro(j.vista.renderer.ren, "StartEvent")
    qtbot.waitUntil(lambda: isinstance(j._atores["valores"][0].GetMapper(), vtkLabelPlacementMapper), timeout=3000)


def test_fica_com_o_vtk_quando_nao_serve(monkeypatch):
    pontos, prioridade, textos = _caso(30, 7)
    # letras que se encostam (8 pt a 72 ppp): a imagem do par não é a soma das duas
    assert rb.criar(pontos, prioridade, textos, 8, COR, 72) is None
    # todos na mesma cota: o VTK usa outra árvore
    plano = pontos.copy()
    plano[:, 2] = 1.0
    assert rb.criar(plano, prioridade, textos, 11, COR, 72) is None
    assert rb.criar(pontos, prioridade, ["nan", *textos[1:]], 11, COR, 72) is None
    from estructo.geometria import nucleo
    monkeypatch.setattr(nucleo, "modulo", lambda: None)
    assert rb.criar(pontos, prioridade, textos, 11, COR, 72) is None


@com_nucleo
def test_entradas_recusadas_pelo_nucleo():
    from estructo.geometria import nucleo
    rs = nucleo.modulo().RotulosEmBloco
    p, pri = np.array([[0, 0, 0], [1, 1, 1]], dtype=np.float32), np.array([1, 2], dtype=np.int32)
    medidas = [(6, 6, 0.0, 0.5)]
    a = rs(p, pri, "0\n00", "0", medidas, 12, 0.5, 32, 5)
    assert len(a) == 2 and a.n_letras == 3
    for ruim in ((p[:1], pri, "0\n0", "0", medidas, 12, 0.5, 32, 5), (p, pri, "0", "0", medidas, 12, 0.5, 32, 5),
                 (p, pri, "0\n1", "0", medidas, 12, 0.5, 32, 5), (p, pri, "0\n0", "0", medidas, 0, 0.5, 32, 5),
                 (p * np.float32(np.nan), pri, "0\n0", "0", medidas, 12, 0.5, 32, 5)):
        with pytest.raises(ValueError):
            rs(*ruim)
    curto = np.empty((4, 3), dtype=np.float32)
    with pytest.raises(ValueError):
        a.colocar((0.0,) * 16, (0.0,) * 3, (0.0,) * 3, (0.0,) * 24, (10, 10), curto, np.empty((12, 2), dtype=np.float32))


@com_nucleo
def test_na_janela_somem_no_giro_e_acompanham_a_camera(janela):  # noqa: F811
    j = janela
    ator = j._atores["valores"][0]
    assert ator.n_rotulos == len(ator.em_bloco.arvore)
    assert j.vista._atores_de_rotulos() == [ator]       # escondidos durante o giro, como antes (VE.7)
    ren = j.vista.renderer.ren
    j.vista._antes_do_quadro(ren, "StartEvent")
    vista, malha = ator.em_bloco.vista, ator.em_bloco.malha
    assert vista is not None
    hora = malha.GetMTime()
    j.vista._antes_do_quadro(ren, "StartEvent")
    assert malha.GetMTime() == hora                     # nada mudou: nada refeito
    ren.GetActiveCamera().Azimuth(20)
    ator.SetVisibility(False)
    j.vista._antes_do_quadro(ren, "StartEvent")
    assert ator.em_bloco.vista == vista                 # escondido: não gasta tempo
    ator.SetVisibility(True)
    j.vista._antes_do_quadro(ren, "StartEvent")
    assert ator.em_bloco.vista != vista
