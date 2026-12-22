"""U.10b2b — arranjo retangular com bitolas mistas: cantos com bitola maior que as intermediárias.

Oráculos à mão (18.4.2.2 e 18.4.3, NBR 6118:2023 + Emenda 1:2026): cada barra encosta no estribo, com o eixo a
c + φt + φ/2 da face; As = 4·Acanto + (n − 4)·Aint; espaçamento livre mínimo máx(20 mm, φ, 1,2·dmáx); estribo com
φt ≥ máx(5, φℓ,máx/4) e s ≤ mín(200 mm, bmín, 12·φℓ,mín).
"""
import math

import pytest

from estructo.pilares.arranjos import ArranjoRetangular, catalogo_retangular
from estructo.pilares.transversal import estribo_18_4_3


def _a(phi_mm):
    return math.pi * (phi_mm / 1000) ** 2 / 4


def test_barras_e_area_a_mao():
    """20 × 50, c = 3 cm, φt = 5 mm, 4 φ 16 nos cantos + 4 φ 12,5 (2 por face em x, 4 por face em y).
    Cantos: recuo 0,03 + 0,005 + 0,008 = 0,043 → (±0,057; ±0,207). Intermediárias nas faces x = ±b/2: recuo
    0,03 + 0,005 + 0,00625 = 0,04125 → x = ±0,05875; y em 4 partes iguais entre ±0,207 → ±0,069.
    As = 4·2,0106 + 4·1,2272 = 12,951 cm²."""
    arr = ArranjoRetangular(2, 4, 12.5, 16.0)
    barras = arr.barras(0.20, 0.50, cobrimento=0.03, estribo_mm=5.0)
    assert len(barras) == arr.n_barras == 8
    cantos = sorted((round(b.x, 6), round(b.y, 6)) for b in barras if b.bitola_mm == 16.0)
    assert cantos == [(-0.057, -0.207), (-0.057, 0.207), (0.057, -0.207), (0.057, 0.207)]
    meio = sorted((round(b.x, 6), round(b.y, 6)) for b in barras if b.bitola_mm == 12.5)
    assert meio == [(-0.05875, -0.069), (-0.05875, 0.069), (0.05875, -0.069), (0.05875, 0.069)]
    assert arr.area == pytest.approx(4 * _a(16) + 4 * _a(12.5), rel=1e-12)
    assert arr.area * 1e4 == pytest.approx(12.951, abs=5e-4)
    assert arr.descricao() == "4 φ 16 nos cantos + 4 φ 12,5 (2 por face em x, 4 por face em y)"
    assert (arr.bitola_max_mm, arr.bitola_min_mm) == (16.0, 12.5)
    # bitola única: o mesmo de antes (U.10b1), todas a c + φt + φ/2
    uni = ArranjoRetangular(2, 3, 10.0)
    assert uni.descricao() == "6 φ 10 (2 por face em x, 3 por face em y)" and uni.phi_canto == 10.0
    assert {round(abs(b.x), 6) for b in uni.barras(0.20, 0.50, cobrimento=0.03, estribo_mm=5.0)} == {0.06}


def test_catalogo_com_cantos_maiores_a_mao():
    """20 × 50 com 12,5 e 16 mm. Com φ 16 (o maior do par): recuo 0,043, vão 0,114 em x e 0,414 em y; livre
    máx(20; 16; 22,8) = 22,8 mm → passo 38,8 mm → em x ⌊0,114/0,0388⌋ + 1 = 3 barras, em y ⌊0,414/0,0388⌋ + 1 = 11.
    Misto só com intermediárias: nx = 2 e ny = 2 não entra (seria 4 φ 16)."""
    sem = catalogo_retangular(0.20, 0.50, bitolas=(12.5, 16.0), saltos_canto=0)
    assert all(a.bitola_canto_mm is None for a in sem)
    com = catalogo_retangular(0.20, 0.50, bitolas=(12.5, 16.0), saltos_canto=1)
    mistos = [a for a in com if a.bitola_canto_mm is not None]
    assert {(a.bitola_mm, a.bitola_canto_mm) for a in mistos} == {(12.5, 16.0)}
    assert max(a.nx for a in mistos) == 3 and max(a.ny for a in mistos) == 11
    assert all(a.nx > 2 or a.ny > 2 for a in mistos)
    assert len(com) == len(sem) + 2 * 10 - 1           # nx 2..3 × ny 2..11 sem o (2, 2)
    areas = [round(a.area, 12) for a in com]
    assert areas == sorted(areas)
    # dois saltos com a lista 10/12,5/16: cantos de 12,5 ou 16 sobre intermediárias de 10
    dois = catalogo_retangular(0.20, 0.50, bitolas=(10.0, 12.5, 16.0), saltos_canto=2)
    assert {(a.bitola_mm, a.bitola_canto_mm) for a in dois if a.bitola_canto_mm} == {(10.0, 12.5), (10.0, 16.0),
                                                                                       (12.5, 16.0)}


def test_estribo_com_bitolas_mistas_a_mao():
    """Cantos φ 16 e intermediárias φ 10, bmín = 20 cm: φt ≥ máx(5; 16/4 = 4) = 5 mm; s ≤ mín(200; 200; 12·10 = 120)
    = 120 mm (a barra mais fina governa). Com φt = 5 e 18.4.3 na alternativa não se entra (5 ≥ 4)."""
    e = estribo_18_4_3(16.0, 0.20, phi_t_mm=5.0, phi_long_min_mm=10.0)
    assert (e.phi_t_min, e.s_max) == (5.0, 120.0) and "12φℓ,mín = 120" in e.porque and "φℓ,máx/4" in e.porque
    assert estribo_18_4_3(16.0, 0.20, phi_t_mm=5.0).s_max == 192.0      # bitola única: 12·16


def test_calculadora_escolhe_canto_maior_mais_leve():
    """20 × 30, N = 500, Mx = −45 no topo e 22,5 na base (fck 30, curvatura aproximada), bitolas 10 e 12,5 com um salto.
    Sai um misto, e todos os arranjos do catálogo mais leves que ele foram recusados (menor peso). O estribo segue o
    12·φℓ,mín. Caso pequeno de propósito: a busca verifica cada arranjo em todas as seções do lance."""
    from estructo.pilares.calculadora import DadosPilar, calcular
    from estructo.pilares.opcoes import OpcoesPilar

    # D-1081: caso montado com o M1d,mín na seção intermediária (critério `pilares_minimo_so_envoltoria` = não) e,
    # D-1760, com o piso «≥ M1d,A» nela (critério `pilares_intermediaria_alfa_b` = não), como antes do #1314
    op = OpcoesPilar(saltos_canto=1, bitolas=(10.0, 12.5), minimo_so_envoltoria=False, intermediaria_alfa_b=False)
    r = calcular(DadosPilar(b=0.20, h=0.30, n=500.0, mx_topo=-45.0, mx_base=22.5, opcoes=op))
    arr = r.escolha.arranjo
    assert r.ok and arr.bitola_canto_mm == 12.5 and arr.bitola_mm == 10.0
    cat = catalogo_retangular(0.20, 0.30, bitolas=op.bitolas, saltos_canto=1)
    assert len(r.escolha.recusados) == cat.index(arr)
    assert any(a.bitola_canto_mm is None and a.area > arr.area for a in cat)    # o próximo uniforme é mais pesado
    assert r.estribo.s_max == min(200.0, 12.0 * arr.bitola_min_mm)
