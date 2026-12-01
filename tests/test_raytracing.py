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
    img = rt.renderizar([rt.MalhaRender(cubo, tri)], cam,
                        rt.OpcoesRender(largura=64, altura=64, amostras=16, passadas=2))
    assert img.shape == (64, 64, 3)
    lum = img.astype(float) @ rt.LUMINANCIA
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
