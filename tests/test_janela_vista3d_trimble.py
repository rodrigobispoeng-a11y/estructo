"""Vista 3D no estilo do Trimble Connect (thread «Visualizador 3D», regra do Eng. Rodrigo de 27/11/2026: o estilo do
Trimble é o padrão de toda vista 3D). Oráculos: cores e câmera medidas nas capturas do mesmo edifício no Trimble
(visualizador-3d/trimble/mesmo-modelo/) e cálculo manual da posição da câmera."""
import math

import pytest

from estructo.modelo import arquivo


@pytest.fixture
def janela(qtbot):
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    return j


def test_renderer_novo_ja_nasce_no_estilo_do_trimble():
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    r = RendererVTK(ssao=False)
    assert r.aparencia_trimble and r.selecao_contorno
    # fundo #EEEEEE (238/255 = 0,933), o padrão do Trimble Connect
    assert r.ren.GetBackground() == pytest.approx((238 / 255,) * 3, abs=1e-3)


def test_cores_padrao_viram_um_concreto_so_e_cor_do_usuario_fica():
    from estructo_ui.vista3d.renderer_vtk import COR_CONCRETO_TRIMBLE, RendererVTK
    r = RendererVTK(ssao=False)
    assert r._cor_do_tipo("Laje") == COR_CONCRETO_TRIMBLE
    assert r._cor_do_tipo("Pilar") == COR_CONCRETO_TRIMBLE
    assert r._cor_do_tipo("Bloco") == COR_CONCRETO_TRIMBLE          # sem cor própria: a da viga, que é padrão
    r.estilo.cores["Pilar"] = (1.0, 0.0, 0.0)
    assert r._cor_do_tipo("Pilar") == (1.0, 0.0, 0.0)
    assert r._cor_do_tipo("Cubeta") != COR_CONCRETO_TRIMBLE         # cores extras (cubeta azul) continuam


def test_luz_medida_no_trimble():
    # oráculo: tons medidos nas capturas do IFC v3 no Trimble (c = 195), com n·v (v = sentido do olho): face de frente
    # 199 (1,00); axonométrica −y 206 (0,71), +x 165 (0,59), topo da cobertura 167 (0,10), topo a meia altura 141
    # (0,39); frontal, topo 165 e fundo 155 (0,14). Cálculo manual de v = 0,605 + 0,444 · max(0, n·L) + 0,8 ·
    # (1 − n·v)^11, L = (−0,239; −0,04; 0,97) / 0,99981: frente n·L = 0,9702 → 1,0358 c = 202,0; −y 0,8538 → 191,9;
    # +x 0,3983 → 152,5; cobertura 0,0572 e brilho 0,8 · 0,9^11 = 0,2510 → 171,9; meia altura 0,3416 e 0,0035 →
    # 148,2; topo da frontal 0,0962 e 0,1523 → 156,0; fundo 0,1754 e 0,1523 → 162,9. Todos a ≤ 15 do medido (antes, sem
    # o brilho rasante, a cobertura ficava 26 a 30 abaixo).
    import numpy as np
    from estructo_ui.vista3d.renderer_vtk import (AMBIENTE_TRIMBLE, BRILHO_RASANTE_TRIMBLE, DIFUSA_TRIMBLE,
                                                  LUZ_TRIMBLE, POTENCIA_RASANTE_TRIMBLE, RendererVTK)
    r = RendererVTK(ssao=False)
    luz = r.ren.GetLights().GetItemAsObject(0)
    assert luz.LightTypeIsCameraLight()
    L = np.asarray(LUZ_TRIMBLE) / np.linalg.norm(LUZ_TRIMBLE)
    casos = [((0, 0, 1), 1.00, 199, 202.0), ((-0.64, -0.30, 0.71), 0.71, 206, 191.9),
             ((0.77, -0.25, 0.59), 0.59, 165, 152.5), ((0, 0.995, 0.10), 0.10, 167, 171.9),
             ((0, 0.92, 0.39), 0.39, 141, 148.2), ((0, 0.99, 0.14), 0.14, 165, 156.0),
             ((0, -0.99, 0.14), 0.14, 155, 162.9)]
    for n, nv, medido, manual in casos:
        calculado = 195 * (AMBIENTE_TRIMBLE + DIFUSA_TRIMBLE * max(0.0, float(np.dot(n, L)))
                           + BRILHO_RASANTE_TRIMBLE * (1 - nv) ** POTENCIA_RASANTE_TRIMBLE)
        assert calculado == pytest.approx(manual, abs=0.1)
        assert abs(calculado - medido) <= 15


def _pixel_do_centro(r, janela):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    r.desenhar()
    janela.Render()
    f = vtkWindowToImageFilter()
    f.SetInput(janela)
    f.ReadFrontBufferOff()
    f.Update()
    img = f.GetOutput()
    w, h, _ = img.GetDimensions()
    return vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[h // 2, w // 2, :3].astype(float)


def test_topo_visto_de_raspao_clareia_como_no_trimble():
    # laje de 200 × 200 m, projeção paralela. Oráculo manual (canal vermelho, concreto 0,765):
    # de cima (n·v = 1, n na câmera (0; 0; 1)): n·L = 0,97 / 0,99981 = 0,9702 → 0,605 + 0,444 · 0,9702 = 1,0358 →
    # 255 · 0,765 · 1,0358 = 202,1.
    # de raspão, elevação com sen e = 0,2 (n·v = 0,2; n na câmera (0; cos e; sen e) = (0; 0,9798; 0,2)):
    # n·L = (−0,04 · 0,9798 + 0,97 · 0,2) / 0,99981 = 0,1548; brilho 0,8 · 0,8^11 = 0,0687 → 0,605 + 0,0687 + 0,0687 =
    # 0,7425 → 144,8 (sem o brilho rasante seria 131,4).
    import math
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    from estructo.cena3d import Camera
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(0)
    janela.SetSize(120, 120)
    r = RendererVTK(janela, ssao=False)
    r.adicionar(Prisma("L1:0", "L1", "Laje", "pav", 1, ((-100.0, -100.0), (100.0, -100.0), (100.0, 100.0),
                                                       (-100.0, 100.0)), (), -0.1, 0.0))
    r.definir_camera(Camera((0.0, 0.0, 0.0), (0.0, 0.0, 50.0), (0.0, 1.0, 0.0), True, 0.6, 4.0))
    assert _pixel_do_centro(r, janela)[0] == pytest.approx(202.1, abs=1.5)
    e = math.asin(0.2)
    r.definir_camera(Camera((0.0, 0.0, 0.0), (0.0, -50.0 * math.cos(e), 50.0 * math.sin(e)), (0.0, 0.0, 1.0),
                            True, 0.6, 4.0))
    assert _pixel_do_centro(r, janela)[0] == pytest.approx(144.8, abs=1.5)
    janela.Finalize()


def test_estilo_trimble_sem_ssao_e_aresta_de_um_pixel_e_meio():
    # a oclusão de ambiente do VTK desenha as faces sem o deslocamento de profundidade e quebra as arestas
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import LARGURA_ARESTA_TRIMBLE, RendererVTK
    r = RendererVTK(ssao=True)
    assert not r.ren.GetUseSSAO()
    r.adicionar(Prisma("L1:0", "L1", "Laje", "pav", 1, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), (), 0.0, 0.1))
    r.atualizar()
    lote = next(iter(r.lotes.values()))
    assert lote.linhas.GetProperty().GetLineWidth() == LARGURA_ARESTA_TRIMBLE == 1.5
    r.definir_aparencia_trimble(False)
    assert r.ren.GetUseSSAO()


def test_cubeta_fora_do_estilo_trimble():
    # a cubeta (fôrma recuperável) é vazio depois da desforma: o Trimble mostra só as nervuras
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    r = RendererVTK(ssao=False)
    ret = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    r.adicionar(Prisma("C1:0", "L1#cubeta:1", "Cubeta", "pav", 1, ret, (), 0.0, 0.2))
    r.adicionar(Prisma("E1:0", "L2#cubeta:1", "Enchimento", "pav", 1, ret, (), 0.0, 0.2))
    lotes = {lote.chave[1]: lote for lote in r.lotes.values()}
    assert r._desenhados(lotes["Cubeta"]) == []
    assert len(r._desenhados(lotes["Enchimento"])) == 1
    r.definir_aparencia_trimble(False)
    assert len(r._desenhados(lotes["Cubeta"])) == 1


def test_axonometrica_com_a_camera_medida_no_trimble(janela):
    from estructo_ui.vista3d.janela import AXON_AZIMUTE, AXON_CAMPO, AXON_DISTANCIA, AXON_ELEVACAO
    janela.vista_padrao(None)
    cam = janela.vista.cena.camera
    caixa = janela.vista.cena.caixa(janela.vista.cena.mostrados())
    diagonal = math.dist(caixa[:3], caixa[3:])
    d = [p - a for p, a in zip(cam.posicao, cam.alvo)]
    # manual: distância = 1,601 × diagonal; elevação = asen(dz/dist) = 18°; azimute = atan2(dy, dx) = −41°
    assert math.hypot(*d) == pytest.approx(AXON_DISTANCIA * diagonal)
    assert math.degrees(math.asin(d[2] / math.hypot(*d))) == pytest.approx(AXON_ELEVACAO)
    assert math.degrees(math.atan2(d[1], d[0])) == pytest.approx(AXON_AZIMUTE)
    assert math.degrees(cam.campo_visao) == pytest.approx(AXON_CAMPO)
    assert (AXON_AZIMUTE, AXON_ELEVACAO, AXON_CAMPO, AXON_DISTANCIA) == (-41.0, 18.0, 35.0, 1.601)
    assert not janela.vista.ortogonal.isChecked()


def test_paineis_acham_a_janela_por_referencia_fraca(janela):
    # sem ciclo painel ↔ janela: a janela fechada sai da memória na hora (o pytest-qt a fecha de novo no fim)
    paineis = [w for w in janela.findChildren(object) if hasattr(w, "_ref_janela")]
    assert len(paineis) >= 4
    assert all(p.janela is janela for p in paineis)
