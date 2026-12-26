"""Regra 14 (Eng. Rodrigo, 27/11/2026): o estilo do Trimble Connect é o padrão de TODA vista 3D. Aplicada em
28/11/2026 às janelas 3D fora do visualizador do modelo: o bloco isolado (bielas e tirantes), a análise da cortina no
claro e os ferros em 3D (o concreto do detalhe).

Oráculos (medidas do Trimble já registradas em `renderer_vtk`, conferidas aqui pelos números):
- fundo #EEEEEE = 238/255 = 0,9333 nos três canais, sem degradê;
- concreto: ambiente 0,529, difusa 0,484, especular 0 (mínimos quadrados sobre as capturas do Trimble, 28/11);
- luz única presa à câmera, na direção (−0,056; 0,067; 0,996).
- ferros em 3D: sem o FXAA (com o concreto translúcido, o desenho fora da tela saía preto, sem o concreto).
"""
from __future__ import annotations

import pytest

FUNDO = (238 / 255,) * 3


def test_bloco_isolado_no_estilo_do_trimble(qtbot):
    from vtkmodules.vtkRenderingCore import vtkActor
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    qtbot.addWidget(v)
    ren = v.vista3d.ren
    # os tokens do tema no claro: topo e base #EEEEEE (o degradê fica chapado)
    assert ren.GetBackground() == pytest.approx(FUNDO, abs=1e-3)
    assert ren.GetBackground2() == pytest.approx(FUNDO, abs=1e-3)
    luzes = ren.GetLights()
    assert luzes.GetNumberOfItems() == 1
    luz = luzes.GetItemAsObject(0)
    assert luz.LightTypeIsCameraLight() and luz.GetPosition() == pytest.approx((-0.056, 0.067, 0.996))
    # o bloco translúcido: o cinza do concreto do Trimble (195/195/190 = 0,765; 0,765; 0,745) com o material medido
    atores = [a for a in v.vista3d._atores(v.vista3d.cena) if isinstance(a, vtkActor)]
    bloco = [a for a in atores if a.GetProperty().GetColor() == pytest.approx((195 / 255, 195 / 255, 190 / 255))]
    assert bloco
    pr = bloco[0].GetProperty()
    assert (pr.GetAmbient(), pr.GetDiffuse(), pr.GetSpecular()) == pytest.approx((0.529, 0.484, 0.0))


def test_cortina_no_claro_com_o_fundo_do_trimble(qtbot):
    from estructo_ui.janelas.analise_cortina import VistaCortina3D
    v = VistaCortina3D()
    qtbot.addWidget(v)
    v.definir_fundo(False)
    assert v.ren.GetBackground() == pytest.approx(FUNDO, abs=1e-3) and not v.ren.GetGradientBackground()
    v.definir_fundo(True)                                   # o escuro continua o do tema
    assert v.ren.GetBackground() == pytest.approx((0.11, 0.12, 0.13))


def test_ferros_em_3d_concreto_do_trimble_e_sem_fxaa(qtbot):
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.colisao import cena as cn
    from estructo.colisao import colocacao as co
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    from tests.test_armadura_3d_viga import _biap
    res, arm = _biap()
    c = co.do_documento(vd.documento(res, arm, "V1"))
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="V1", contatos=c.contatos, pecas=c.pecas, nos=c.nos)
    qtbot.addWidget(j)
    r = j.vista.renderer
    if not hasattr(r, "definir_realista"):
        pytest.skip("renderer sem VTK")
    assert r.realista and r.aparencia_trimble and not r.ren.GetUseFXAA()
    assert r.ren.GetBackground() == pytest.approx(FUNDO, abs=1e-3)
    r.atualizar()
    # o concreto translúcido vai no lote de contexto (o clique atravessa até a barra)
    assert r.lote_contexto.solido is not None
    pr = r.lote_contexto.solido.GetProperty()
    assert (pr.GetAmbient(), pr.GetDiffuse(), pr.GetSpecular()) == pytest.approx((0.529, 0.484, 0.0))
    ferro = next(l for k, l in r.lotes.items() if k[1] == cn.TIPO_BARRA and l.solido is not None)
    assert ferro.solido.GetProperty().GetSpecular() > 0.1        # o aço continua com brilho (pedido de 23/11)


def test_miniatura_do_3d_com_o_fundo_do_trimble(qtbot):
    # a miniatura 3D do edifício nos «Itens da pasta»: o canto (sem edifício) tem o fundo #EEEEEE = (238, 238, 238)
    from estructo_ui.principal import miniaturas_modelo as mm
    from tests.test_cena3d import _edificio
    img = mm.imagem_3d(_edificio(), escuro=False)
    if img is None:
        pytest.skip("sem VTK")
    c = img.pixelColor(1, 1)
    assert (c.red(), c.green(), c.blue()) == (238, 238, 238)
