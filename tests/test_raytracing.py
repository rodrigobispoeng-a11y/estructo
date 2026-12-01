"""Ray tracing (30/11/2026). Oráculos à mão: as coordenadas de textura da projeção na caixa, os pontos da curva ACES de
Narkowicz e da sRGB, e um render pequeno de controle (chão iluminado pelo sol mais claro que a sombra de um bloco)."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.render import raytracing as rt


def test_desdobrar_uv_pelo_plano_da_face():
    # um triângulo no chão (normal Z): uv = (x, y) / 2; um na parede x = 1 (normal X): uv = (y, z) / 2
    v = [(0, 0, 0), (2, 0, 0), (0, 4, 0), (1, 0, 0), (1, 2, 0), (1, 0, 6)]
    vv, tt, uv, n = rt.desdobrar(v, [(0, 1, 2), (3, 4, 5)])
    assert tt.tolist() == [[0, 1, 2], [3, 4, 5]] and len(vv) == 6
    assert uv[:3].ravel().tolist() == pytest.approx([0, 0, 1, 0, 0, 2])
    assert uv[3:].ravel().tolist() == pytest.approx([0, 0, 1, 0, 0, 3])
    assert np.abs(n[0]).tolist() == pytest.approx([0, 0, 1]) and np.abs(n[3]).tolist() == pytest.approx([1, 0, 0])


def test_curvas_aces_e_srgb():
    # ACES(1) = (2,51 + 0,03) / (2,43 + 0,59 + 0,14) = 2,54 / 3,16 = 0,80380; ACES(0) = 0; satura em 1
    assert rt.aces([0.0, 1.0, 100.0]).tolist() == pytest.approx([0.0, 2.54 / 3.16, 1.0], abs=1e-3)
    # sRGB: 0,002 → 12,92·0,002 = 0,02584; 0,5 → 1,055·0,5^(1/2,4) − 0,055 = 0,73536
    assert rt.srgb([0.002, 0.5, 1.0]).tolist() == pytest.approx([0.02584, 0.73536, 1.0], abs=1e-5)


def test_revelar_poe_a_mediana_no_alvo():
    hdr = np.full((4, 4, 3), 0.05)
    img = rt.revelar(hdr)
    esperado = round(float(rt.srgb(rt.aces(rt.ALVO_EXPOSICAO))) * 255)
    assert img.dtype == np.uint8 and int(img[0, 0, 0]) == esperado


def test_render_pequeno_chao_ao_sol_e_sombra_do_bloco():
    pytest.importorskip("mitsuba")
    # bloco 2 × 2 × 4 m; sol a −100° e 50°: a sombra cai para +Y (para trás); câmera de cima, olhando para baixo
    cubo = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [0, 0, 4], [2, 0, 4], [2, 2, 4], [0, 2, 4]], float)
    tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                    [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    cam = rt.CameraRender(posicao=(1.0, 3.0, 40.0), alvo=(1.0, 3.0, 0.0), cima=(0.0, 1.0, 0.0), campo_visao=20.0)
    opcoes = rt.OpcoesRender(largura=64, altura=64, amostras=16, passadas=2)
    img = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, opcoes)
    assert img.shape == (64, 64, 3) and img.dtype == np.uint8
    # a comparação vai na imagem linear (física): a exposição do preset satura o chão ao sol na de 8 bits
    lum = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, opcoes, hdr=True)[..., :3] @ rt.LUMINANCIA
    # pixel de chão ao sol (bem à frente, −Y) e de chão na sombra (logo atrás do bloco, +Y): a imagem cresce para baixo
    # em linhas; com «cima» = +Y, +Y fica no alto da imagem. Escala: 2·40·tan(10°) = 14,1 m em 64 px → 0,22 m/px
    px = lambda x, y: (int(round(32 - (y - 3.0) / 0.2204)), int(round(32 + (x - 1.0) / 0.2204)))
    sol, sombra = lum[px(1.0, -2.5)], lum[px(1.0, 4.6)]
    assert sol > 1.5 * sombra


def test_cancelar_antes_da_primeira_passada():
    pytest.importorskip("mitsuba")
    cubo = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    cam = rt.CameraRender(posicao=(0, -5, 3), alvo=(0, 0, 0))
    assert rt.renderizar([rt.MalhaRender(cubo, np.array([[0, 1, 2]]))], cam,
                         rt.OpcoesRender(largura=8, altura=8, amostras=2, passadas=2), cancelado=lambda: True) is None


def test_fundos_dos_presets():
    assert rt.fundo("ceu", 2, 2) is None
    assert rt.fundo("branco", 2, 3).tolist() == np.ones((2, 3, 3)).tolist()
    assert rt.fundo("preto", 1, 1).tolist() == [[[0.0, 0.0, 0.0]]]
    f = rt.fundo("degrade_escuro", 2, 2)
    # (0, 0): g = 0 → 0,06; (1, 1): x = y = 1/2, g = 0,5 → 0,06 + 0,40·0,5^1,3 = 0,06 + 0,40·0,40613 = 0,22245
    assert f[0, 0, 0] == pytest.approx(0.06) and f[1, 1, 1] == pytest.approx(0.22245, abs=1e-4)


def test_revelar_preset_compoe_sobre_o_fundo():
    branco, preto = rt.PRESETS["externo_branco"], rt.PRESETS["externo_preto"]
    import dataclasses
    p = dataclasses.replace(branco, exposicao=("fixa", 0.0))
    # pixel 0: vazio (alfa 0) → o fundo; pixel 1: cheio, cor 1 → sRGB(ACES(1)); pixel 2: meia cobertura com a cor
    # 1 pré-multiplicada (0,5) → metade da cor do edifício + metade do fundo
    hdr = np.array([[[0, 0, 0, 0], [1, 1, 1, 1], [0.5, 0.5, 0.5, 0.5]]], float)
    cheio = float(rt.srgb(rt.aces(1.0)))
    img = rt.revelar_preset(hdr, p)
    assert img[0, 0].tolist() == [255] * 3
    assert int(img[0, 1, 0]) == round(cheio * 255)
    assert int(img[0, 2, 0]) == round((0.5 * cheio + 0.5) * 255)
    q = dataclasses.replace(preto, exposicao=("fixa", 0.0))
    assert rt.revelar_preset(hdr, q)[0, 0].tolist() == [0, 0, 0]
    assert int(rt.revelar_preset(hdr, q)[0, 2, 0]) == round(0.5 * cheio * 255)


def test_luz_presa_a_camera():
    cam = rt.CameraRender(posicao=(10.0, 0.0, 0.0), alvo=(0.0, 0.0, 0.0))
    # da câmera em +X: azimute relativo 0 = luz atrás do observador (+X); 90 = +Y; elevação 90 = zênite
    assert rt.direcao_relativa(cam, 0.0, 0.0).tolist() == pytest.approx([1, 0, 0], abs=1e-12)
    assert rt.direcao_relativa(cam, 90.0, 0.0).tolist() == pytest.approx([0, 1, 0], abs=1e-12)
    assert rt.direcao_relativa(cam, 0.0, 90.0).tolist() == pytest.approx([0, 0, 1], abs=1e-12)
    with pytest.raises(ValueError):
        rt.preset("nenhum")


def test_superamostragem_reduz_a_imagem():
    img = np.zeros((8, 12, 3), np.uint8)
    assert rt.reduzir(img, 2).shape == (4, 6, 3) and rt.reduzir(img, 1) is img


@pytest.mark.parametrize("nome", sorted(rt.PRESETS))
def test_todos_os_presets_renderizam(nome, tmp_path):
    pytest.importorskip("mitsuba")
    cubo = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [0, 0, 2], [2, 0, 2], [2, 2, 2], [0, 2, 2]], float)
    tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                    [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    cam = rt.CameraRender(posicao=(12.0, -14.0, 10.0), alvo=(1.0, 1.0, 1.0))
    img = rt.renderizar([rt.MalhaRender(cubo, tri)], cam,
                        rt.OpcoesRender(largura=24, altura=16, amostras=4, passadas=1, preset=nome, superamostragem=2),
                        cache=tmp_path)
    assert img.shape == (16, 24, 3) and img.dtype == np.uint8
    # sem chão, o canto de cima fica no fundo do preset (com chão, a câmera alta vê o chão até o canto)
    canto = img[0, 0].tolist()
    esperado = {"branco": [255] * 3, "preto": [0] * 3}.get(rt.PRESETS[nome].fundo)
    if esperado is not None and rt.PRESETS[nome].chao is None:
        assert canto == esperado
