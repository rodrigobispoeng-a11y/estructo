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
    assert m.textura == pr.concreto.textura and m.opacidade == 0.25   # translúcido como na vista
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
