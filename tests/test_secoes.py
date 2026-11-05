"""C.5: propriedades de seções. Oráculos calculados à mão, passo a passo."""
import math

import pytest

from estructo.geometria.secoes import SecaoInvalida, j_retangulo, propriedades


def test_retangulo_20x60():
    p = propriedades("retangular", {"b": 0.20, "h": 0.60})
    assert p.area == pytest.approx(0.12)                       # 0,20 × 0,60
    assert (p.yc, p.zc) == pytest.approx((0.10, 0.30))
    assert p.iy == pytest.approx(0.0036)                       # 0,20 × 0,60³ / 12 = 0,0036
    assert p.iz == pytest.approx(0.0004)                       # 0,60 × 0,20³ / 12 = 0,0004
    assert p.iyz == pytest.approx(0.0, abs=1e-15)
    # J = 0,6 × 0,2³ × [1/3 − 0,21 × (1/3) × (1 − (1/3)⁴/12)]
    #   = 0,0048 × [0,333333 − 0,07 × 0,998971] = 0,0048 × 0,263405 = 0,00126434
    assert p.j == pytest.approx(0.00126434, rel=1e-5)
    assert not p.j_aproximado


def test_j_quadrado_perto_da_solucao_exata():
    # solução exata de Saint-Venant para o quadrado: J = 0,1406 a⁴ (Timoshenko & Goodier)
    assert j_retangulo(1.0, 1.0) == pytest.approx(0.1406, rel=0.002)


def test_circulo_d40():
    p = propriedades("circular", {"d": 0.40})
    assert p.area == pytest.approx(math.pi * 0.16 / 4)          # 0,125664 m²
    assert p.iy == pytest.approx(math.pi * 0.0256 / 64)          # 0,00125664 m⁴
    assert p.j == pytest.approx(2 * p.iy)


def test_secao_t():
    # bf = 0,80, hf = 0,10, bw = 0,20, h = 0,60
    # mesa: A1 = 0,08, z1 = 0,05; alma: A2 = 0,20 × 0,50 = 0,10, z2 = 0,10 + 0,25 = 0,35
    # A = 0,18; zc = (0,08 × 0,05 + 0,10 × 0,35) / 0,18 = 0,039 / 0,18 = 0,216667
    # Iy = 0,8 × 0,1³/12 + 0,08 × (0,216667 − 0,05)² + 0,2 × 0,5³/12 + 0,10 × (0,35 − 0,216667)²
    #    = 0,0000666667 + 0,00222222 + 0,00208333 + 0,00177778 = 0,00615000
    # Iz = 0,1 × 0,8³/12 + 0,5 × 0,2³/12 = 0,00426667 + 0,000333333 = 0,00460000
    p = propriedades("T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10})
    assert p.area == pytest.approx(0.18)
    assert p.zc == pytest.approx(0.216667, rel=1e-5)
    assert p.yc == pytest.approx(0.40)
    assert p.iy == pytest.approx(0.00615, rel=1e-5)
    assert p.iz == pytest.approx(0.0046, rel=1e-5)
    assert p.iyz == pytest.approx(0.0, abs=1e-12)
    assert p.j_aproximado


def test_secao_l_tem_produto_de_inercia():
    # bf = 0,50, hf = 0,10 (mesa no topo, para a direita), bw = 0,20, h = 0,60
    # mesa: A1 = 0,05, y1 = 0,25, z1 = 0,05; alma abaixo: A2 = 0,20 × 0,50 = 0,10, y2 = 0,10, z2 = 0,35
    # A = 0,15; yc = (0,05 × 0,25 + 0,10 × 0,10)/0,15 = 0,0225/0,15 = 0,15
    # zc = (0,05 × 0,05 + 0,10 × 0,35)/0,15 = 0,0375/0,15 = 0,25
    # Iyz = Σ A·(y − yc)(z − zc) = 0,05 × 0,10 × (−0,20) + 0,10 × (−0,05) × 0,10 = −0,001 − 0,0005 = −0,0015
    p = propriedades("L", {"bw": 0.20, "h": 0.60, "bf": 0.50, "hf": 0.10})
    assert p.area == pytest.approx(0.15)
    assert (p.yc, p.zc) == pytest.approx((0.15, 0.25))
    assert p.iyz == pytest.approx(-0.0015, rel=1e-6)


@pytest.mark.parametrize("forma,par,msg", [
    ("retangular", {"b": 0.2, "h": 0.0}, "maior que zero"),
    ("T", {"bw": 0.2, "h": 0.6, "bf": 0.1, "hf": 0.1}, "mais larga"),
    ("L", {"bw": 0.2, "h": 0.6, "bf": 0.5, "hf": 0.6}, "mais fina"),
    ("circular", {}, "faltam"),
    ("oval", {}, "desconhecida"),
])
def test_parametros_invalidos(forma, par, msg):
    with pytest.raises(SecaoInvalida, match=msg):
        propriedades(forma, par)


def test_secao_l_inercias_e_torcao():
    # Mesmas partes do teste anterior (yc = 0,15; zc = 0,25).
    # Iy = Σ (b·h³/12 + A·(z − zc)²):
    #   mesa 0,5 × 0,1³/12 = 0,0000416667 + 0,05 × (−0,20)² = 0,002     → 0,00204167
    #   alma 0,2 × 0,5³/12 = 0,00208333   + 0,10 × 0,10² = 0,001        → 0,00308333
    #   Iy = 0,005125
    # Iz = Σ (h·b³/12 + A·(y − yc)²):
    #   mesa 0,1 × 0,5³/12 = 0,00104167   + 0,05 × 0,10² = 0,0005       → 0,00154167
    #   alma 0,5 × 0,2³/12 = 0,000333333  + 0,10 × (−0,05)² = 0,00025   → 0,000583333
    #   Iz = 0,002125
    # J (soma de retângulos, Roark tab. 10.7: J = a·b³·[1/3 − 0,21·(b/a)·(1 − b⁴/(12a⁴))]):
    #   mesa 0,50 × 0,10: b/a = 0,2; b⁴/(12a⁴) = 0,000133333; 0,21 × 0,2 × 0,999866667 = 0,0419944
    #        J1 = 0,5 × 0,001 × (0,333333333 − 0,0419944) = 0,000145669
    #   alma 0,50 × 0,20: b/a = 0,4; b⁴/(12a⁴) = 0,00213333; 0,084 × 0,99786667 = 0,0838208
    #        J2 = 0,5 × 0,008 × (0,333333333 − 0,0838208) = 0,000998050
    #   J = 0,001143720
    p = propriedades("L", {"bw": 0.20, "h": 0.60, "bf": 0.50, "hf": 0.10})
    assert p.iy == pytest.approx(0.005125, rel=1e-5)
    assert p.iz == pytest.approx(0.002125, rel=1e-5)
    assert p.j == pytest.approx(0.001143720, rel=1e-5)
    assert p.j_aproximado


def test_secao_t_torcao():
    # mesa 0,80 × 0,10: b/a = 0,125; b⁴/(12a⁴) = 0,0001/4,9152 = 0,0000203451
    #   0,21 × 0,125 × 0,9999796549 = 0,0262494659; J1 = 0,8 × 0,001 × 0,3070838674 = 0,000245667
    # alma 0,50 × 0,20: J2 = 0,000998050 (teste da seção L)
    # J = 0,001243717
    p = propriedades("T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10})
    assert p.j == pytest.approx(0.001243717, rel=1e-5)
