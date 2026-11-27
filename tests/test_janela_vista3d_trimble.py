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
