"""PRE.16e (24/12/2026, D-2823): a regra adotada nas pontas da viga pré-moldada.

Oráculo: armadura das pontas de vigas detalhadas num programa de mercado, em 10 kN/tf. Vigas de 20 cm de largura, fck 40, cobrimento 2,5, dente
25 × 35, γf 1,4, γn 1,2, H = 0,20·V, fyd = 4,348 tf/cm². Vk em tf, áreas em cm². À mão, para Vk = 14,656:
- suspensão 1,4 × 1,2 × 14,656/4,348 = 5,663;
- tirante 5,663 × (0,8/1,4 + 0,20) = 4,369; mínimo 0,04 × 40/500 × 20 × 30,5 = 1,952.
"""
from dataclasses import replace

import pytest

from estructo.concreto import ancoragem as anc
from estructo.geometria import secoes_pecas as sp
from estructo.vigas import peca_unica as pv
from estructo.vigas import ponta_pre_moldada as pt
from test_viga_peca_unica_pre16c import _dados


def _ponta(vk: float, h: float, dente=(0.25, 0.35), **outros) -> pt.DadosPonta:
    return pt.DadosPonta(1.4 * vk * 10.0, 0.20, 0.20, h, h - 0.045, dente, 40.0, **{"barras": (2, 10.0), **outros})


@pytest.mark.parametrize("vk, suspensao, tirante", [(1.913, 0.739, 1.952), (7.895, 3.051, 2.353)])
def test_dente(vk, suspensao, tirante):
    r = pt.dimensionar(_ponta(vk, 0.70, barras=(2, 20.0)))
    n = r.necessarias
    assert n["suspensao"] == pytest.approx(suspensao, abs=2e-3)
    if vk < 5.0:            # no mínimo, com a altura útil da barra adotada (31,375) em vez de 30,5
        assert n["tirante"] == pytest.approx(tirante * r.d / 0.305, abs=2e-3)
    else:
        assert n["tirante"] == pytest.approx(tirante, abs=2e-3)
    assert n["estribos"] == pytest.approx(max(0.25 * n["tirante"], 0.0015 * 20 * 35))
    assert n["adicionais"] >= 0.25 * n["tirante"] - 1e-9
    assert r.costura.area >= 0.1905 * suspensao and r.tirante.area >= n["tirante"] - 1e-9


@pytest.mark.parametrize("vk, h, tirante, costura, vertical, suspensao", [
    (10.774, 0.50, 3.211, 0.793, 0.803, 4.163), (18.540, 0.50, 5.526, 1.365, 1.382, 7.164), (8.423, 0.70, 4.192, 0.620, 1.048, 3.255)])
def test_ponta_sem_recorte(vk, h, tirante, costura, vertical, suspensao):
    r = pt.dimensionar(_ponta(vk, h, None))
    n = r.necessarias
    assert (n["tirante"], n["costura"]) == pytest.approx((tirante, costura), abs=2e-3)
    # a vertical não fica abaixo de Vd/8 (NBR 9062, 7.5)
    assert n["estribos"] == pytest.approx(max(vertical, suspensao / 8.0), abs=2e-3)
    assert n["suspensao"] == pytest.approx(suspensao, abs=2e-3)
    assert (r.suspensao.s0, r.suspensao.s1) == pytest.approx((0.25, 0.25 + (h - 0.045) / 4.0))
    assert r.fim_dos_verticais == r.suspensao.s1 and r.estribos.s1 == 0.25


def test_lacos_do_dente():
    """Viga detalhada (Vk 1,913): tirante 1 ø 12,5 com perna 109; costura 4 ø 5; grampos 4 ø 5; suspensão 4 ø 5. lb do tirante em má
    aderência 39,34 × 1,25 = 49,2: 25 + 35 + 49,2 = 109,2 (aqui sobe ao cm). O CA-60 do escritório é entalhado (D-572), 47,2 × 2,25/1,4 =
    75,9 ø: lb = 37,9; costura 25 + 56,9 = 81,9 e grampos 56,9 (na viga detalhada, com barra nervurada, 60 e 35)."""
    r = pt.dimensionar(_ponta(1.913, 0.70))
    assert 1000 * pt._lb(40.0, 12.5, False) / 12.5 == pytest.approx(39.34, abs=0.05)
    assert anc.lb(40.0, 5.0, "CA-60", False) / 5.0 == pytest.approx(75.9, abs=0.1)
    assert (r.tirante.camadas, r.tirante.phi, r.tirante.perna_cm) == (1, 12.5, 110)
    assert (r.costura.camadas, r.costura.phi, r.costura.perna_cm) == (4, 5.0, 82)
    assert (r.adicionais.camadas, r.adicionais.phi, r.adicionais.perna_cm) == (4, 5.0, 57)
    assert (r.suspensao.quantidade, r.suspensao.phi) == (4, 5.0)
    assert r.suspensao.espacamento_cm == 5.0            # 16,4 cm em três vãos, como na viga detalhada (4 ø 5 c/5)
    assert r.estribos.quantidade == 5


def test_lacos_sem_recorte():
    """Viga detalhada (Vk 8,423, h 70): 2 ø 12,5 com perna 74 (25 + 49,2) e 7 ø 5; 5 estribos ø 5 em 25 cm."""
    r = pt.dimensionar(_ponta(8.423, 0.70, None))
    assert (r.tirante.camadas, r.tirante.phi, r.tirante.perna_cm) == (2, 12.5, 75)
    assert (r.costura.camadas, r.costura.phi, r.costura.perna_cm) == (7, 5.0, 82)
    assert (r.estribos.quantidade, r.estribos.phi, r.suspensao.phi) == (5, 5.0, 8.0)
    assert r.adicionais is None


def test_grampos_que_completam_a_ancoragem():
    """d 66, zona 16,5; Vd/fyd = 2,2080; 2 ø 10 ancoram 1,141 (ver a PRE.16c): com aℓ/d = 1 faltam 1,067 cm², mais que 0,25 do tirante.
    A perna passa da suspensão e ancora."""
    base = pt.DadosPonta(80.0, 0.20, 0.20, 0.70, 0.66, (0.25, 0.35), 40.0, barras=(2, 10.0), al_d=1.0)
    r = pt.dimensionar(base)
    assert r.necessarias["adicionais"] == pytest.approx(1.067, abs=5e-3)
    assert r.adicionais.perna_cm >= 100 * (0.165 - 0.025 + pt._lb(40.0, r.adicionais.phi, True)) - 1e-6


def test_tirante_que_a_norma_pediria():
    """Vk 7,895 com d 65,5: a/d = (12,5 + 2,5 + 8,1875)/31,375 = 0,7391; 3,0505 × (0,8391 + 0,20) = 3,170 cm² pela norma, mais que os 2 ø 12,5
    (2,454): sai o aviso. Pela norma, o tirante atende."""
    d = _ponta(7.895, 0.70)
    r, na_norma = pt.dimensionar(d), pt.dimensionar(replace(d, pela_norma=True))
    assert r.tirante.area == pytest.approx(2.454, abs=1e-3)
    assert r.necessarias["tirante_norma"] == pytest.approx(3.170, abs=3e-3)
    (aviso,) = pv._tirantes_da_norma((r, na_norma))
    assert "ponta inicial, 2,45 cm² de 3,17" in aviso and "final" not in aviso
    assert na_norma.tirante.area >= na_norma.necessarias["tirante_norma"]
    assert pv._tirantes_da_norma((na_norma, na_norma)) == []


def test_ponta_sem_recorte_menor_que_a_da_norma():
    """7.5: Vd/1,2 + Hd = 5,663 × (0,8333 + 0,20) = 5,852 cm² para Vk 14,656; a regra adotada dá 4,369."""
    r = pt.dimensionar(_ponta(14.656, 0.70, None))
    assert r.necessarias["tirante"] == pytest.approx(4.369, abs=2e-3)
    assert r.necessarias["tirante_norma"] == pytest.approx(5.852, abs=2e-3)


def test_suspensao_que_nao_cabe_sai_pela_norma():
    """60 × 60, d 55, reação 600 kN sem recorte: 1,2 × 600/43,478 = 16,56 cm²; em 13,75 cm cabem 4 ø 12,5 (9,82). O 7.5 não pede a suspensão."""
    d = pt.DadosPonta(600.0, 0.60, 0.60, 0.60, 0.55, None, 40.0, barras=(4, 25.0))
    r = pt.dimensionar(d)
    assert r.suspensao is None and r.tirante == pt.dimensionar(replace(d, pela_norma=True)).tirante
    assert r.tirante.area >= r.necessarias["tirante_norma"]


@pytest.mark.parametrize("altura", [k / 100 for k in range(22, 46)])
def test_costura_cabe_em_qualquer_altura_de_dente(altura):
    """Os laços ficam entre 5 e 10 cm, seja qual for a altura; 2/3 de 21,4 = 14,3 cm no dente de 25: 2 laços."""
    r = pt.dimensionar(pt.DadosPonta(40.0, 0.20, 0.20, 0.70, 0.65, (0.15, altura), 40.0))
    passos = [b - a for a, b in zip(r.costura.y, r.costura.y[1:])]
    assert all(0.05 - 1e-9 <= s <= 0.10 + 1e-9 for s in passos)
    if altura == 0.25:
        assert r.costura.camadas == 2


def test_costura_do_dente_nunca_menor_que_a_da_norma():
    """Dente 30 × 30, h 60, fck 50, 230 kN: Vd/fyd = 276 × 10/434,78 = 6,348; a/d perto de 1: 0,4 × (0,1 + a/d) × 6,348."""
    r = pt.dimensionar(pt.DadosPonta(230.0, 0.40, 0.40, 0.60, 0.55, (0.30, 0.30), 50.0, barras=(4, 20.0)))
    assert r.a / r.d > 0.9
    assert r.necessarias["costura"] == pytest.approx(0.4 * (0.1 + r.a / r.d) * 6.348, abs=2e-3)
    assert r.costura.area >= r.necessarias["costura"]


@pytest.mark.parametrize("ate, com_suspensao", [(0.30, False), (0.40, False), (1.20, True)])
def test_suspensao_nao_sai_da_parte_engrossada(ate, com_suspensao):
    """I 40 × 80 com alma de 12 engrossada até `ate`: a suspensão iria de 25 a 25 + d/4 ≈ 44 cm; só entra com a parte engrossada até lá."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    d = _dados(s, q=10.0, vao=8.0, dentes=(None, None), larguras=((0.40, 0.40), (0.40, 0.40)), engrossada=(ate, ate))
    ponta = pv.armar(d).pontas[0]
    assert (ponta.suspensao is not None) == com_suspensao
    if com_suspensao:
        assert ponta.suspensao.s1 <= ate


def test_tirante_mais_pesado_quando_a_biela_pede():
    """Viga 20 × 50, dente 25 × 35, 200 kN: Vd = 240. Com 2 ø 12,5 em duas camadas d = 35 − 2,5 − 0,5 − 0,625 − 1,625 = 29,75 cm e
    τwd = 240/(0,2 × 0,2975) = 4,03 MPa, que não passa; com um ø 20, d = 31,0 cm e τwd = 3,87."""
    r = pt.dimensionar(pt.DadosPonta(200.0, 0.20, 0.20, 0.50, 0.455, (0.25, 0.35), 40.0, barras=(3, 16.0)))
    assert (r.tirante.camadas, r.tirante.phi) == (1, 20.0)
    assert r.d == pytest.approx(0.31)
    assert r.tau_wd == pytest.approx(3.871, abs=2e-3) and r.tau_wd <= r.tau_wu
