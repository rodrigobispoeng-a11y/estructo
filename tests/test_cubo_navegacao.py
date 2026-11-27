"""Cubo de navegação único das janelas 3D (Eng. Rodrigo, 26/11/2026, thread «Padronizar view cube nas janelas 3D").

Oráculos por cálculo manual:
- cubo chanfrado com vértices nas permutações com sinal de (1, P, Q): 6 faces de 8 vértices, 12 arestas de 4 e 8
  quinas de 6, cada uma plana (face: |x| = 1; aresta: x + y = 1 + P; quina: x + y + z = 1 + P + Q);
- vista frontal (câmera em −Y, Z para cima): o centro do quadro cai na face FRENTE, e a face é a única de frente;
- giro no plano da tela no sentido anti-horário: a projeção do Z do modelo na tela inclina para a esquerda (x < 0);
- transparência de 70 % = opacidade 0,30 do ator do cubo."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo_ui.vista3d import cubo_navegacao as cn


def test_geometria_do_cubo_chanfrado():
    tipos = {1: [], 2: [], 3: []}
    for d, pts in cn.POLIGONOS:
        tipos[sum(1 for c in d if c)].append(pts)
        n = np.asarray(d, float)
        # plano: n·p constante (1 na face, 1 + P na aresta, 1 + P + Q na quina)
        k = {1: 1.0, 2: 1 + cn.P, 3: 1 + cn.P + cn.Q}[int(abs(n).sum())]
        assert np.allclose(pts @ n, k)
    assert [len(tipos[1]), len(tipos[2]), len(tipos[3])] == [6, 12, 8]
    assert {len(p) for p in tipos[1]} == {8} and {len(p) for p in tipos[2]} == {4} and {len(p) for p in tipos[3]} == {6}
    assert set(cn.ROTULOS.values()) == {"TOPO", "FRENTE", "DIREITA", "ESQUERDA", "TRÁS", "FUNDO"}


def test_escolha_pela_posicao_na_vista_frontal_e_na_isometrica():
    d = cn.DesenhoCubo(150)
    frente = cn.base_da_camera((0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
    assert d.alvo(0.5, 0.5, frente) == ("cubo", (0, -1, 0))
    assert d.visiveis(frente)[-1][0] == (0, -1, 0)                       # a face da frente fica por cima
    # a quina de cima à direita da frente: centro do hexágono, (1 + P + Q)/3 em cada eixo, projetado na tela
    c = (1 + cn.P + cn.Q) / 3
    q = d.projetar(np.array([[c, -c, c]]), frente)[0]
    assert d.alvo(*q, frente) == ("cubo", (1, -1, 1))
    iso = cn.base_da_camera((1.0, -1.0, 1.0), (0.0, 0.0, 1.0))
    assert d.alvo(0.5, 0.5, iso) == ("cubo", (1, -1, 1))                  # de frente para a quina
    # botões em volta do cubo
    for nome, (x, y) in {"cima": (0.5, 0.08), "baixo": (0.5, 0.92), "esquerda": (0.08, 0.5),
                         "direita": (0.92, 0.5), "oposta": (0.915, 0.085), "menu": (0.88, 0.90)}.items():
        assert d.alvo(x, y, frente) == ("botao", nome), nome
    assert d.alvo(0.04, 0.04, frente) is None                           # canto vazio
    assert d.alvo(0.5 + 0.38 * math.cos(math.radians(125)), 0.5 - 0.38 * math.sin(math.radians(125)), frente) == \
        ("botao", "anti_horario")
    assert d.alvo(0.5 + 0.38 * math.cos(math.radians(55)), 0.5 - 0.38 * math.sin(math.radians(55)), frente) == \
        ("botao", "horario")
    assert d.alvo(1.2, 0.5, frente) is None


def test_imagem_transparente_fora_e_brilho_amarelo_no_destaque(qtbot):
    d = cn.DesenhoCubo(150)
    frente = cn.base_da_camera((0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
    img = d.imagem(frente)
    assert img.width() == img.height() == 150
    assert img.pixelColor(2, 75).alpha() == 0                                          # vazio
    # ponto da face sem letra (perto da borda de cima da face)
    x, y = (d.projetar(np.array([[0.0, -1.0, 0.7]]), frente)[0] * 150).astype(int)
    normal = img.pixelColor(x, y)
    assert normal.alpha() == 255 and abs(normal.red() - normal.blue()) < 4          # cinza
    acesa = d.imagem(frente, ("cubo", (0, -1, 0))).pixelColor(x, y)
    assert acesa.red() > acesa.blue() + 40 and acesa.green() > acesa.blue() + 30     # amarelo claro
    assert acesa.red() >= normal.red()


@pytest.fixture
def janela_vtk(qtbot):
    pytest.importorskip("vtkmodules.vtkRenderingOpenGL2")
    from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindow
    from vtkmodules.vtkRenderingUI import vtkGenericRenderWindowInteractor
    from vtkmodules.vtkFiltersSources import vtkCubeSource
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    j = vtkRenderWindow()
    j.SetOffScreenRendering(1)
    j.SetSize(400, 300)
    ren = vtkRenderer()
    j.AddRenderer(ren)
    m = vtkPolyDataMapper()
    fonte = vtkCubeSource()
    m.SetInputConnection(fonte.GetOutputPort())
    a = vtkActor()
    a.SetMapper(m)
    ren.AddActor(a)
    ren.ResetCamera()
    it = vtkGenericRenderWindowInteractor()
    it.SetRenderWindow(j)
    cubo = cn.CuboNavegacao(j, ren, it)
    cubo._fonte = fonte
    return j, ren, it, cubo


def _direcao(ren):
    c = ren.GetActiveCamera()
    d = np.subtract(c.GetPosition(), c.GetFocalPoint())
    return d / np.linalg.norm(d)


def test_transparencia_e_canto_superior_direito(janela_vtk):
    j, _ren, _it, cubo = janela_vtk
    from estructo.criterios import POR_CHAVE
    assert POR_CHAVE["vista3d_cubo_transparencia"].padrao == pytest.approx(0.70)
    assert cubo.ator.GetProperty().GetOpacity() == pytest.approx(0.30)
    x0, y0, s = cubo.quadro()
    assert (x0 + s, y0 + s) == (400 - 4, 300 - 4) and s == 150
    assert cubo.ren_cubo.GetLayer() == 1
    j.Render()


def test_clique_na_face_e_na_quina_orienta_e_nao_chega_a_janela(janela_vtk):
    j, ren, it, cubo = janela_vtk
    chegou = []
    it.AddObserver("LeftButtonPressEvent", lambda *_: chegou.append(1), 0.0)
    cubo.orientar((0.0, -1.0, 0.0))
    assert np.allclose(_direcao(ren), (0, -1, 0)) and ren.GetActiveCamera().GetParallelProjection()
    x0, y0, s = cubo.quadro()

    def clicar(fx, fy):
        x, y = int(x0 + fx * s), int(y0 + (1 - fy) * s)
        it.SetEventInformation(x, y)
        it.InvokeEvent("LeftButtonPressEvent")
        it.InvokeEvent("LeftButtonReleaseEvent")

    c = (1 + cn.P + cn.Q) / 3
    q = cubo.desenho.projetar(np.array([[c, -c, c]]), cubo.base())[0]
    clicar(*q)                                                     # quina de cima à direita da frente
    assert np.allclose(_direcao(ren), np.array([1, -1, 1]) / math.sqrt(3))
    assert not ren.GetActiveCamera().GetParallelProjection()
    clicar(0.5, 0.5)                                               # agora de frente para a quina
    assert np.allclose(_direcao(ren), np.array([1, -1, 1]) / math.sqrt(3))
    q = cubo.desenho.projetar(np.array([[0.0, 0.0, 1.0]]), cubo.base())[0]
    clicar(*q)                                                     # face TOPO → planta, Y para cima
    assert np.allclose(_direcao(ren), (0, 0, 1)) and np.allclose(ren.GetActiveCamera().GetViewUp(), (0, 1, 0))
    assert chegou == []                                           # nenhum clique do cubo chegou à janela
    it.SetEventInformation(5, 5)
    it.InvokeEvent("LeftButtonPressEvent")
    it.InvokeEvent("LeftButtonReleaseEvent")
    assert chegou == [1]                                          # fora do cubo segue normal


def test_mouse_sobre_o_cubo_acende_e_arrasto_de_fora_nao(janela_vtk):
    _j, _ren, it, cubo = janela_vtk
    x0, y0, s = cubo.quadro()
    it.SetEventInformation(int(x0 + s / 2), int(y0 + s / 2))
    it.InvokeEvent("MouseMoveEvent")
    assert cubo.destaque is not None and cubo.destaque[0] == "cubo"
    it.InvokeEvent("LeaveEvent")
    assert cubo.destaque is None
    it.SetEventInformation(5, 5)
    it.InvokeEvent("LeftButtonPressEvent")                       # órbita começada fora do cubo
    it.SetEventInformation(int(x0 + s / 2), int(y0 + s / 2))
    it.InvokeEvent("MouseMoveEvent")
    assert cubo.destaque is None
    it.InvokeEvent("LeftButtonReleaseEvent")


def test_setas_giram_um_passo_e_circulo_vai_ao_lado_oposto(janela_vtk):
    _j, ren, _it, cubo = janela_vtk
    from estructo.criterios import POR_CHAVE
    passo = POR_CHAVE["vista3d_cubo_passo_giro"].padrao
    assert passo == 15.0
    cubo.orientar((0.0, -1.0, 0.0))
    cubo.acionar(("botao", "esquerda"))           # o modelo gira para a esquerda: a câmera vai para a direita (+X)
    d = _direcao(ren)
    assert d[0] == pytest.approx(math.sin(math.radians(passo))) and d[2] == pytest.approx(0.0, abs=1e-9)
    cubo.orientar((0.0, -1.0, 0.0))
    cubo.acionar(("botao", "cima"))               # o modelo sobe: a câmera desce (vê por baixo)
    assert _direcao(ren)[2] == pytest.approx(-math.sin(math.radians(passo)))
    cubo.orientar((0.0, -1.0, 0.0))
    cubo.acionar(("botao", "anti_horario"))       # o Z do modelo, na tela, inclina para a esquerda
    r, up, _d = cubo.base()
    zx, zy = r[2], up[2]
    assert zx < 0 and math.degrees(math.atan2(-zx, zy)) == pytest.approx(passo)
    cubo.orientar((1.0, -1.0, 1.0))
    cubo.acionar(("botao", "oposta"))
    assert np.allclose(_direcao(ren), np.array([-1, 1, -1]) / math.sqrt(3))


def test_lista_de_vistas_padrao(janela_vtk, qtbot):
    _j, ren, _it, cubo = janela_vtk
    m = cubo.menu()
    nomes = [a.text() for a in m.actions() if a.text()]
    assert nomes[:7] == ["Planta", "Frontal", "Direita", "Esquerda", "Posterior", "Fundo", "Isométrica"]
    for chave, _r, d in cn.VISTAS_PADRAO:
        next(a for a in m.actions() if a.objectName() == f"cubo_vista_{chave}").trigger()
        assert np.allclose(_direcao(ren), np.asarray(d) / np.linalg.norm(d))
    next(a for a in m.actions() if a.text() == "Ortogonal").trigger()
    assert ren.GetActiveCamera().GetParallelProjection()


@pytest.mark.parametrize("qual", ["bloco", "campo", "interacao"])
def test_todas_as_janelas_3d_usam_o_cubo_unico(qtbot, qual):
    if qual == "bloco":
        from estructo_ui.blocos.vista3d_bloco import Vista3DBloco as Classe
    elif qual == "campo":
        from estructo_ui.blocos.campo_tensoes import Vista3DCampo as Classe
    else:
        from estructo_ui.pilares.superficie3d import Vista3DInteracao as Classe
    v = Classe()
    qtbot.addWidget(v)
    assert isinstance(v.cubo_navegacao, cn.CuboNavegacao)
    assert v.cubo_navegacao.ator.GetProperty().GetOpacity() == pytest.approx(0.30)
