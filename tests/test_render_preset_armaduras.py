"""Preset de render «Armaduras» (Eng. Rodrigo, 10/12/2026: «estilo de render específico para armaduras: textura de aço
realista e concreto»)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from estructo.render import raytracing as rt


def test_preset_armaduras_com_aco_e_concreto_texturizados():
    pr = rt.PRESETS["armaduras"]
    assert pr.aco is not None and pr.concreto_nas_pecas
    for mat, nome in ((pr.aco, "aco_laminado"), (pr.concreto, "concreto_granular")):
        pasta = Path(mat.textura)
        assert pasta.name == nome
        assert (pasta / "cor.jpg").exists() and (pasta / "normal.png").exists() and (pasta / "rugosidade.png").exists()
    assert pr.aco.metalico > 0.5 and pr.aco.cor_propria == 1.0      # a cor da textura (carepa e óxido) fica


def test_material_da_malha_troca_aco_e_concreto_translucido_so_no_preset_armaduras():
    v, t = np.zeros((3, 3)), np.array([[0, 1, 2]])
    barra = rt.MalhaRender(v, t, material=rt.Material(cor=(0.1, 0.6, 0.1), rugosidade=0.35, metalico=0.2))
    concreto = rt.MalhaRender(v, t, material=rt.Material(cor=(0.7, 0.7, 0.7), opacidade=0.25))
    enchimento = rt.MalhaRender(v, t, material=rt.Material(cor=(0.9, 0.9, 0.9)))
    pr = rt.PRESETS["armaduras"]
    assert rt.material_da_malha(barra, pr) == pr.aco
    m = rt.material_da_malha(concreto, pr)
    assert m.textura == pr.concreto.textura
    assert m.opacidade == 0.25 * pr.fator_opacidade_concreto < 0.25    # mais transparente que na vista (10/12/2026)
    assert rt.material_da_malha(enchimento, pr) is enchimento.material
    # nos outros presets nada muda (a barra fica com a cor dela)
    outro = rt.PRESETS["externo_branco"]
    assert rt.material_da_malha(barra, outro) is barra.material
    assert rt.material_da_malha(concreto, outro) is concreto.material
    assert rt.material_da_malha(rt.MalhaRender(v, t), outro) == outro.concreto
    assert rt.material_da_malha(rt.MalhaRender(v, t, papel="aco"), pr) == pr.aco


def test_textura_do_aco_repete_sem_emenda():
    """A textura é periódica: a diferença entre a última e a primeira coluna (e linha) é da ordem da diferença entre
    duas colunas vizinhas quaisquer."""
    from PIL import Image
    im = np.asarray(Image.open(Path(rt.PRESETS["armaduras"].aco.textura) / "cor.jpg"), dtype=float)
    vizinhas = np.abs(np.diff(im, axis=1)).mean()
    assert np.abs(im[:, 0] - im[:, -1]).mean() < 2.0 * vizinhas
    assert np.abs(im[0] - im[-1]).mean() < 2.0 * np.abs(np.diff(im, axis=0)).mean()


def test_trecho_exposto_passa_pelo_alvo_e_tira_o_concreto_de_cima():
    """Pilar de 0 a 9 m: com o alvo a 4 m, o plano corta em z = 4 e mantém o lado de baixo (normal −z); alvo fora da
    peça: tira 35 % da ponta de cima (z = 9 − 0,35 · 9 = 5,85). Barras não contam na caixa."""
    import pytest
    pytest.importorskip("PySide6")
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderizar import FRACAO_EXPOSTA, planos_trecho_exposto
    pilar = Prisma(id="P1", elemento_id="P1", tipo="Hospedeiro", pavimento_id="", ocorrencia=0,
                   contorno=((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)), z0=0.0, z1=9.0)
    barra = Prisma(id="N1", elemento_id="N1", tipo="Ferro", pavimento_id="", ocorrencia=0,
                   contorno=((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)), z0=-1.0, z1=12.0)
    (pl,) = planos_trecho_exposto([pilar, barra], (0.0, 0.0, 4.0))
    assert pl.ponto[2] == pytest.approx(4.0) and pl.normal == (0.0, 0.0, -1.0)
    (pl,) = planos_trecho_exposto([pilar, barra], (0.0, 0.0, 20.0))
    assert pl.ponto[2] == pytest.approx(9.0 - FRACAO_EXPOSTA * 9.0)
    assert planos_trecho_exposto([barra], (0.0, 0.0, 4.0)) == ()
    assert rt.PRESETS["armaduras"].trecho_exposto and not rt.PRESETS["externo_branco"].trecho_exposto
