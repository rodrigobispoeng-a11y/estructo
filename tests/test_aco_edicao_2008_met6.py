"""MET.6: edição de 2008 da NBR 8800 (I e H) e mesas diferentes. Oráculo: conta à mão, em mm e MPa, com as chapas da seção."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aco import barras, edicao_2008, secoes
from estructo.aco.materiais import Aco

ACO = Aco("fy 345", 345, 450)
W310 = secoes.secao_i(0.310, 0.165, 0.0058, 0.0097)
VS_FINA = replace(secoes.secao_i(0.500, 0.300, 0.0063, 0.0063), soldado=True)
VSM = replace(secoes.secao_i(0.500, 0.250, 0.008, 0.0125, 0.0, 0.150, 0.0095), soldado=True)


def test_compressao_do_laminado_com_alma_esbelta():
    """W 310 × 38,7 sem raio, L = 2 m: Qs = 1 (b/t = 8,5 < 13,5) e a alma perde largura (h/tw = 50,1 > 35,9)."""
    area = 2 * 165 * 9.7 + 290.6 * 5.8
    iy = 2 * 9.7 * 165 ** 3 / 12 + 290.6 * 5.8 ** 3 / 12
    ne = math.pi ** 2 * 200_000 * iy / 2000 ** 2
    hef = 1.92 * 5.8 * 24.077 * (1 - 0.34 / 50.103 * 24.077)                        # √(E/fy) = 24,077
    q = (area - (290.6 - hef) * 5.8) / area
    chi = 0.658 ** (q * area * 345 / ne)
    r = edicao_2008.compressao(W310, ACO, 2.0, 2.0)
    assert r.passo("Qa") == pytest.approx(q, rel=1e-4)
    assert r.rd == pytest.approx(chi * q * area * 345 / 1.1 / 1000, rel=1e-4)
    assert r.modo == "Flexão em y"


def test_mesa_esbelta_do_soldado():
    """Mesa 300 × 6,3: kc = 4/√(487,4/6,3) = 0,4548 e b/t = 23,8 passa de 1,17·√(E·kc/fy) = 19,0; Qs no regime elástico."""
    kc = 4 / math.sqrt(487.4 / 6.3)
    assert edicao_2008.fator_qs(VS_FINA, ACO) == pytest.approx(0.90 * 200_000 * kc / (345 * (150 / 6.3) ** 2), rel=1e-6)
    # chapa de 300 × 10: b/t = 15, entre os dois limites
    media = replace(secoes.secao_i(0.500, 0.300, 0.0063, 0.010), soldado=True)
    kc = 4 / math.sqrt(480 / 6.3)
    assert edicao_2008.fator_qs(media, ACO) == pytest.approx(1.415 - 0.65 * 15 * math.sqrt(345 / (kc * 200_000)), rel=1e-6)


def test_cb_multiplica_a_resistencia_inteira_ate_a_plastificacao():
    """Em 2008 a FLT de Cb = 1,3 é 1,3 vezes a de Cb = 1,0; em 3 m chega a Mpl, onde a edição de 2024 fica na transição."""
    um, com = (edicao_2008.flexao_x(W310, ACO, 6.0, cb).rd for cb in (1.0, 1.3))
    assert com == pytest.approx(1.3 * um)
    zx = 165 * 9.7 * 300.3 + 5.8 * 290.6 ** 2 / 4
    assert edicao_2008.flexao_x(W310, ACO, 3.0, 1.3).rd == pytest.approx(zx * 345 / 1.1 / 1e6)
    assert barras.flexao_x(W310, ACO, 3.0, 1.3).rd < 0.9 * zx * 345 / 1.1 / 1e6
    assert barras.flexao_x(W310, ACO, 3.0, 1.0).rd == pytest.approx(edicao_2008.flexao_x(W310, ACO, 3.0, 1.0).rd)


def test_cortante_com_kv_5():
    """Alma 487,4 × 6,3 (h/tw = 77,4) sem enrijecedor: λp = 1,10·√(5·E/fy) = 59,2 e λr = 73,8; regime elástico."""
    lp = 1.10 * math.sqrt(5 * 200_000 / 345)
    vrd = 1.24 * (lp / (487.4 / 6.3)) ** 2 * 0.60 * 500 * 6.3 * 345 / 1.1 / 1000
    assert edicao_2008.cortante_y(VS_FINA, ACO).rd == pytest.approx(vrd)
    # enrijecedor a cada 1,0·h: kv = 5 + 5/1² = 10
    assert edicao_2008.cortante_y(VS_FINA, ACO, 0.4874).passo("kv") == pytest.approx(10)


@pytest.mark.parametrize("s", [VSM, secoes.secao_t(0.2, 0.15, 0.0063, 0.0095)])
def test_fora_da_dupla_simetria_nao_ha_numero(s):
    with pytest.raises(barras.NaoPrevisto):
        edicao_2008.compressao(s, ACO, 3.0, 3.0)


def test_mesas_diferentes_no_eixo_fraco():
    """Mesas 250 × 12,5 e 150 × 9,5: o cortante soma as duas áreas, e a mesa mais esbelta manda na flambagem local."""
    assert barras.cortante_x(VSM, ACO).rd == pytest.approx(0.60 * 345 * (250 * 12.5 + 150 * 9.5) / 1.1 / 1000)
    fina_embaixo = replace(secoes.secao_i(0.500, 0.200, 0.008, 0.016, 0.0, 0.200, 0.0063), soldado=True)
    assert barras.flexao_y(fina_embaixo, ACO).passo("λ FLM") == pytest.approx(100 / 6.3)
