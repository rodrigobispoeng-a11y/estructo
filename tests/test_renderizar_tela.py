"""Janela «Renderizar» da vista 3D (ray tracing, 30/11/2026): botão com ícone e dica, câmera da vista passada ao
render, render fora da linha da tela até o PNG gravado, e cancelar."""
from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("mitsuba")


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    qtbot.addWidget(j)
    j.resize(1000, 700)
    j.show()
    qtbot.waitExposed(j)
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    return j


def test_botao_renderizar_com_icone_e_dica(janela):
    b = janela.botoes["renderizar"]
    assert b.toolTip().startswith("Renderizar") and not b.icon().isNull()


def test_camera_da_vista_vai_para_o_render():
    from estructo.cena3d import Camera
    from estructo_ui.vista3d.renderizar import camera_do_vtk
    c = camera_do_vtk(Camera(alvo=(1, 2, 3), posicao=(11, 2, 3), campo_visao=math.radians(30)), 800, 600)
    assert c.posicao == (11, 2, 3) and c.alvo == (1, 2, 3) and c.campo_visao == pytest.approx(30.0)
    # ortogonal com 20 m visíveis: perspectiva de 10° recuada a 10 / tan 5° = 114,30 m, na mesma direção
    o = camera_do_vtk(Camera(alvo=(0, 0, 0), posicao=(5, 0, 0), ortogonal=True, escala_ortogonal=20.0), 800, 600)
    assert o.campo_visao == 10.0 and o.posicao[0] == pytest.approx(10 / math.tan(math.radians(5)), rel=1e-9)


def test_renderiza_e_grava_png(janela, qtbot, tmp_path, monkeypatch):
    from estructo.render import raytracing as rt
    d = janela.renderizar()
    assert d.preset.count() == len(rt.PRESETS)
    d.preset.setCurrentIndex(d.preset.findData("externo_branco"))
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=64, altura=36, amostras=4, passadas=2,
                                                              preset="externo_branco"))
    d.iniciar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is not None and d.imagem.shape == (36, 64, 3) and d.b_salvar.isEnabled()
    # o edifício aparece (pixels mais escuros que o fundo branco) e o canto fica no fundo
    assert d.imagem[0, 0].tolist() == [255, 255, 255] and int(d.imagem.min()) < 200
    from PIL import Image
    caminho = d.salvar(str(tmp_path / "r.png"))
    assert np.asarray(Image.open(caminho)).shape == (36, 64, 3)


def test_cancelar_render(janela, qtbot, monkeypatch):
    from estructo.render import raytracing as rt
    d = janela.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=32, altura=32, amostras=4, passadas=4))
    d.iniciar()
    d.cancelar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is None and not d.b_cancelar.isEnabled() and d.b_render.isEnabled()


def test_ferros_em_3d_renderiza_barras_coloridas_e_concreto_translucido(qtbot, monkeypatch):
    from estructo.colisao import cena as cn
    from estructo.render import raytracing as rt
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.vista3d.renderizar import _linear, malhas_dos_prismas
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    j.estilo.setCurrentIndex(j.estilo.findData("bim"))
    b = j.botao_renderizar
    assert b.toolTip().startswith("Renderizar") and not b.icon().isNull()
    solidos = list(j.vista.cena.mostrados())
    malhas = malhas_dos_prismas(solidos)
    # cada cor de barra da vista vira um material (albedo linear da cor da tela); o concreto translúcido mantém a
    # opacidade da vista
    cores_barras = {_linear(s.cor) for s in solidos if s.tipo == cn.TIPO_BARRA}
    assert cores_barras <= {m.material.cor for m in malhas if m.material is not None}
    op_vista = {round(s.opacidade, 6) for s in solidos if s.tipo == cn.TIPO_HOSPEDEIRO and s.opacidade < 1}
    op_render = {round(m.material.opacidade, 6) for m in malhas if m.material is not None and m.material.opacidade < 1}
    assert op_vista == op_render
    # sRGB → linear: 0,5 → ((0,5 + 0,055) / 1,055)^2,4 = 0,21404
    assert _linear((0.5, 0.0, 1.0)) == pytest.approx((0.21404, 0.0, 1.0), abs=1e-5)
    d = j.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=48, altura=48, amostras=4, passadas=1))
    d.iniciar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is not None and d.imagem.shape == (48, 48, 3)
