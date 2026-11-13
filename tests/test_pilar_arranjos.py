"""U.10b — catálogo de arranjos retangulares e busca do arranjo de menor peso no lance (D-228).

Oráculos:
- posições das barras e área do arranjo à mão;
- caso governado pelo As,mín e pelo espaçamento máximo, resolvido à mão (contas no teste);
- propriedade de mínimo: o escolhido passa e cada arranjo mais leve do catálogo falha em alguma verificação.
"""
import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.pilares.arranjos import (
    ArranjoRetangular,
    catalogo_retangular,
    menor_arranjo,
)
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_CURVATURA

B, H = 0.20, 0.50


def lance(le=2.0):
    return LancePilar("L1", 3.0, 0.0, le, le, SecaoConcreto.retangular(Concreto(30), B, H))


def esf(comb, n, mx_t, my_t, mx_b, my_b):
    # rotação 0: Mx do núcleo = −Mx global
    return [EsforcoPilar("P1", "L1", "topo", 3.0, comb, N=n, Mx=-mx_t, My=my_t),
            EsforcoPilar("P1", "L1", "base", 0.0, comb, N=n, Mx=-mx_b, My=my_b)]


def test_arranjo_a_mao():
    """6 φ 16, 2 por face em x e 3 por face em y, c = 3 cm e estribo 5 mm: eixo a 0,03 + 0,005 + 0,008 = 0,043 m
    das faces → x = ±0,057, y = ±0,207 e 0; área 6·π·0,016²/4 = 12,06 cm²."""
    a = ArranjoRetangular(2, 3, 16.0)
    assert a.n_barras == 6 and a.area == pytest.approx(6 * math.pi * 0.016 ** 2 / 4)
    pos = sorted((round(b.x, 6), round(b.y, 6)) for b in a.barras(B, H, cobrimento=0.03, estribo_mm=5.0))
    assert pos == sorted([(-0.057, -0.207), (0.057, -0.207), (-0.057, 0.207), (0.057, 0.207),
                          (-0.057, 0.0), (0.057, 0.0)])
    cat = catalogo_retangular(B, H)
    assert [round(c.area, 12) for c in cat] == sorted(round(c.area, 12) for c in cat)
    # φ 32 em b = 0,20: distância entre eixos dos cantos 0,20 − 2·(0,035 + 0,016) = 0,098 ≥ 0,032 + 0,032 (livre mín. = φ) → cabe com 2 por face em x (o φ ≤ bmín/8 da 18.4.2.1 é da verificação)
    assert any(c.bitola_mm == 32.0 for c in cat)


def test_menor_arranjo_pelo_as_minimo_a_mao():
    """N = 600 kN, momentos pequenos (5 kN·m), ℓe = 2 m. Contas à mão:
    - λx = 2·√12/0,50 = 13,9 e λy = 2·√12/0,20 = 34,6 < 35 ≤ λ1: sem 2ª ordem; envoltória mínima com
      M1d,mín,x = 600·0,030 = 18 e M1d,mín,y = 600·0,021 = 12,6 kN·m (pequenos para a seção 20×50);
    - As,mín = máx(0,15·600/434 783 = 2,07 cm²; 0,004·1000 cm² = 4,00 cm²) = 4,00 cm² (17.3.5.3.1);
    - espaçamento máximo entre eixos = mín(2·200; 400) = 400 mm (18.4.2.2): com φ 10 os cantos ficam em
      y = ±(0,25 − 0,035 − 0,005) = ±0,21 m, a 420 mm > 400 mm → 3 barras por face em y;
    - arranjos em ordem de área: 4 φ 10 (3,14 cm², As,mín e espaçamento), 6 φ 10 (4,71 cm²) passa.
    Logo 6 φ 10 (2 por face em x, 3 por face em y)."""
    e = esf("C1", 600.0, 5.0, 5.0, -5.0, 5.0)
    r = menor_arranjo(lance(), e, 0.0, metodo=METODO_CURVATURA, n_pontos_envoltoria=8)
    assert (r.arranjo.nx, r.arranjo.ny, r.arranjo.bitola_mm) == (2, 3, 10.0)
    assert r.resultado.ok
    (rec, razao), = r.recusados
    assert (rec.nx, rec.ny, rec.bitola_mm) == (2, 2, 10.0) and "17.3.5.3.1" in razao


def test_menor_arranjo_e_minimo_com_flexao():
    """Momento grande em x: o escolhido passa em tudo e cada arranjo mais leve do catálogo falha em algo."""
    from dataclasses import replace

    from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao

    e = esf("C1", 900.0, 120.0, 10.0, -60.0, 8.0) + esf("C2", 1300.0, 40.0, 4.0, 30.0, 3.0)
    r = menor_arranjo(lance(), e, 0.0, metodo=METODO_CURVATURA, n_pontos_envoltoria=8)
    assert r.resultado.ok and r.recusados
    cat = catalogo_retangular(B, H)
    mais_leves = cat[:cat.index(r.arranjo)]
    assert len(mais_leves) == len(r.recusados)
    # confere de novo, por fora da busca, um dos mais leves que caiu na flexão
    caiu = [a for a, razao in r.recusados if "aproveitamento" in razao]
    assert caiu
    a = caiu[-1]
    s = replace(lance().secao, barras=a.barras(B, H, cobrimento=0.03, estribo_mm=5.0))
    _, res = analisar_lance_pilar_padrao(replace(lance(), secao=s), e, 0.0, metodo=METODO_CURVATURA,
                                         n_pontos_envoltoria=8)
    assert not res.ok


def test_menor_arranjo_com_nm1r_e_recusas():
    """N-M-1/r (a 2ª ordem depende da armadura, refeita por arranjo), só φ 10: o escolhido passa e os mais leves
    caem; b e h vêm da seção (contorno que não é retângulo centrado é recusado)."""
    from estructo.pilares.obliqua import METODO_NM1R

    e = esf("C1", 900.0, 40.0, 10.0, -20.0, 8.0)
    r = menor_arranjo(lance(le=3.0), e, 0.0, metodo=METODO_NM1R, bitolas=(10.0,), n_pontos_envoltoria=8)
    assert r.resultado.ok and r.arranjo.bitola_mm == 10.0
    cat = catalogo_retangular(B, H, bitolas=(10.0,))
    assert len(r.recusados) == cat.index(r.arranjo)
    torto = SecaoConcreto(Concreto(30), [[(-0.1, -0.25), (0.15, -0.25), (0.15, 0.25), (-0.1, 0.25)]])
    with pytest.raises(ValueError):
        menor_arranjo(LancePilar("L1", 3.0, 0.0, 2.0, 2.0, torto), e, 0.0, metodo=METODO_CURVATURA)
