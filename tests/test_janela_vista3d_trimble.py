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
    # oráculo: tons medidos nas capturas do IFC v3 no Trimble (c = 195): face de frente 199, axonométrica −y 206 e
    # +x 165, topo 140–150. Cálculo manual de v = 0,77 + 0,28 · max(0, n·L), L = (−0,44; −0,27; 0,86) / 1,00305,
    # n no referencial da câmera: frente (0; 0; 1) → n·L = 0,8574 → 1,0101 c = 197,0; −y (−0,64; −0,30; 0,71) →
    # 0,9702 → 1,0417 c = 203,1; +x (0,77; −0,25; 0,59) → 0,2354 → 0,8359 c = 163,0; topo (0; 0,92; 0,39) → 0,0867 →
    # 0,7943 c = 154,9. Todos a ≤ 15 do medido.
    import numpy as np
    from estructo_ui.vista3d.renderer_vtk import AMBIENTE_TRIMBLE, DIFUSA_TRIMBLE, LUZ_TRIMBLE, RendererVTK
    r = RendererVTK(ssao=False)
    luz = r.ren.GetLights().GetItemAsObject(0)
    assert luz.LightTypeIsCameraLight()
    L = np.asarray(LUZ_TRIMBLE) / np.linalg.norm(LUZ_TRIMBLE)
    medido = {(0, 0, 1): 199, (-0.64, -0.30, 0.71): 206, (0.77, -0.25, 0.59): 165, (0, 0.92, 0.39): 145}
    manual = {(0, 0, 1): 197.0, (-0.64, -0.30, 0.71): 203.1, (0.77, -0.25, 0.59): 163.0, (0, 0.92, 0.39): 154.9}
    for n, v in medido.items():
        calculado = 195 * (AMBIENTE_TRIMBLE + DIFUSA_TRIMBLE * max(0.0, float(np.dot(n, L))))
        assert calculado == pytest.approx(manual[n], abs=0.1)
        assert abs(calculado - v) <= 15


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
    # manual: distância = 1,155 × diagonal; elevação = asen(dz/dist) = 23°; azimute = atan2(dy, dx) = −50°
    assert math.hypot(*d) == pytest.approx(AXON_DISTANCIA * diagonal)
    assert math.degrees(math.asin(d[2] / math.hypot(*d))) == pytest.approx(AXON_ELEVACAO)
    assert math.degrees(math.atan2(d[1], d[0])) == pytest.approx(AXON_AZIMUTE)
    assert math.degrees(cam.campo_visao) == pytest.approx(AXON_CAMPO)
    assert not janela.vista.ortogonal.isChecked()


def test_paineis_acham_a_janela_por_referencia_fraca(janela):
    # sem ciclo painel ↔ janela: a janela fechada sai da memória na hora (o pytest-qt a fecha de novo no fim)
    paineis = [w for w in janela.findChildren(object) if hasattr(w, "_ref_janela")]
    assert len(paineis) >= 4
    assert all(p.janela is janela for p in paineis)
