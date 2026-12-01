"""Recorte das malhas do render pela caixa de corte (01/12/2026). Oráculos à mão: volume pelo teorema da divergência
(V = Σ a·(b × c) / 6 sobre os triângulos de uma malha fechada com normais para fora) e área da tampa."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.cena3d import CaixaCorte, PlanoCorte
from estructo.render import corte as rc

pytest.importorskip("shapely")


def _caixa(x0, y0, z0, x1, y1, z1):
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    t = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                  [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return v, t


def _volume(v, t):
    p = np.asarray(v)[np.asarray(t)]
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def _area_normal(v, t, n):
    p = np.asarray(v)[np.asarray(t)]
    a = 0.5 * np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return float((a @ np.asarray(n, float)).clip(min=0).sum())


def test_cubo_cortado_por_um_plano():
    # cubo unitário, fica x ≥ 0,3: volume 0,7; tampa de 1 × 1 m virada para −x (área 1)
    v, t = _caixa(0, 0, 0, 1, 1, 1)
    assert _volume(v, t) == pytest.approx(1.0)
    vv, tt = rc.recortar(v, t, [PlanoCorte((0.3, 0.0, 0.0), (1.0, 0.0, 0.0))])
    assert _volume(vv, tt) == pytest.approx(0.7)
    assert _area_normal(vv, tt, (-1, 0, 0)) == pytest.approx(1.0)
    assert vv[:, 0].min() == pytest.approx(0.3)


def test_tubo_com_vazio_tampa_so_o_anel():
    # tubo quadrado 2 × 2 com vazio 1 × 1 (paredes como faces), 1 m de altura, cortado em z = 0,5 (fica embaixo):
    # volume (4 − 1)·0,5 = 1,5; tampa só no anel, área 3
    fora_v, fora_t = _caixa(0, 0, 0, 2, 2, 1)
    dentro_v, dentro_t = _caixa(0.5, 0.5, -1, 1.5, 1.5, 2)
    # o vazio: as faces laterais do cubo de dentro, viradas para dentro (normais para o eixo do tubo), aparadas a 0–1
    # pelo jeito mais simples: tubo montado à mão com as 4 paredes externas, 4 internas e o topo e o fundo em anel
    o = np.array([[0, 0], [2, 0], [2, 2], [0, 2]], float)
    i = np.array([[0.5, 0.5], [1.5, 0.5], [1.5, 1.5], [0.5, 1.5]], float)
    pts = []
    for z in (0.0, 1.0):
        pts += [(x, y, z) for x, y in o] + [(x, y, z) for x, y in i]
    v = np.array(pts)                                  # 0–3 fora z0, 4–7 dentro z0, 8–11 fora z1, 12–15 dentro z1
    t = []
    for k in range(4):
        a, b = k, (k + 1) % 4
        t += [[a, b, 8 + b], [a, 8 + b, 8 + a]]                          # parede de fora (normal para fora)
        t += [[4 + a, 12 + b, 4 + b], [4 + a, 12 + a, 12 + b]]           # parede de dentro (normal para o vazio)
        t += [[a, 4 + b, b], [a, 4 + a, 4 + b]]                          # fundo (normal −z)
        t += [[8 + a, 8 + b, 12 + b], [8 + a, 12 + b, 12 + a]]           # topo (normal +z)
    t = np.array(t)
    assert _volume(v, t) == pytest.approx(3.0)
    vv, tt = rc.recortar(v, t, [PlanoCorte((0.0, 0.0, 0.5), (0.0, 0.0, -1.0))])
    assert _volume(vv, tt) == pytest.approx(1.5)
    assert _area_normal(vv, tt, (0, 0, 1)) == pytest.approx(3.0)       # tampa no topo do corte, só o anel
    del fora_v, fora_t, dentro_v, dentro_t


def test_caixa_de_corte_seis_planos():
    # cubo 0–2 cortado pela caixa 0,5–1,5 em x e y e 0–1 em z: sobra 1 × 1 × 1
    v, t = _caixa(0, 0, 0, 2, 2, 2)
    caixa = CaixaCorte((0.5, 0.5, -1.0), (1.5, 1.5, 1.0))
    vv, tt = rc.recortar(v, t, caixa.planos())
    assert _volume(vv, tt) == pytest.approx(1.0)
    assert rc.fora_da_caixa(_caixa(5, 5, 5, 6, 6, 6)[0], caixa.planos())
    assert rc.dentro_da_caixa(_caixa(0.6, 0.6, 0.1, 0.9, 0.9, 0.5)[0], caixa.planos())
    assert not rc.dentro_da_caixa(v, caixa.planos()) and not rc.fora_da_caixa(v, caixa.planos())


def test_marca_a_face_cortada():
    # cubo 0–2 na caixa de seis planos: as tampas são as 4 faces laterais (x = 0,5 e 1,5; y = 0,5 e 1,5) e o topo
    # z = 1, área 4·(1·1) + 1 = 5; o fundo z = 0 é face original (não cortada)
    v, t = _caixa(0, 0, 0, 2, 2, 2)
    vv, tt, tampa = rc.recortar(v, t, CaixaCorte((0.5, 0.5, -1.0), (1.5, 1.5, 1.0)).planos(), com_tampa=True)
    p = vv[tt]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    assert area[tampa].sum() == pytest.approx(5.0) and area[~tampa].sum() == pytest.approx(1.0)
