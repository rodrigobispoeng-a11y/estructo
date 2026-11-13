"""Q.6c: efeito de grupo (Converse-Labarre) e espaçamento. Oráculo: conta à mão no cabeçalho de cada teste; a forma
η = 1 − (θ/90)·[(n−1)·m + (m−1)·n]/(m·n) é a clássica para m filas de n estacas."""
import math

import pytest

from estructo.fundacoes.blocos import geotecnia as gt
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo

PILAR = (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),)
CONT = ((-3, -3), (3, -3), (3, 3), (-3, 3))


def bloco(pts, d=0.4, adm=None, cont=CONT):
    return Bloco("B", cont, 1.0, tuple(Estaca(f"E{i}", x, y, d, adm_compressao=adm) for i, (x, y) in enumerate(pts, 1)),
                 PILAR)


def test_quatro_estacas_em_quadrado():
    """2 × 2, s = 1,5, D = 0,4: m = n = 2, [(1)·2 + (1)·2]/4 = 1 → 4 pares; θ = arctg(0,4/1,5) = 14,9314°;
    η = 1 − 14,9314/90 = 0,83410. Com admissível 500 kN e 450 kN em cada estaca: ΣR = 1800 > η·2000 = 1668,2;
    taxa = 1800/1668,2 = 1,0790."""
    a = 0.75
    b = bloco([(-a, -a), (a, -a), (a, a), (-a, a)], adm=500)
    g = gt.efeito_grupo(b)
    assert (g.n, g.pares, g.s) == (4, 4, pytest.approx(1.5))
    assert g.theta == pytest.approx(14.9314, abs=1e-4) and g.eta == pytest.approx(0.83410, abs=1e-5)
    taxa, comb, avisos = gt.verificar_grupo(b, {"CAR1": [450.0] * 4, "CAR2": [300.0] * 4})
    assert taxa == pytest.approx(1800 / (0.834095 * 2000), rel=1e-5) and comb == "CAR1"
    assert any("Converse-Labarre" in a for a in avisos)


def test_seis_estacas_e_triangulo():
    """2 filas de 3, s = 1,2, D = 0,4: [(3−1)·2 + (2−1)·3]/6 = 7/6, 7 pares; θ = arctg(1/3) = 18,4349°;
    η = 1 − 18,4349/90·7/6 = 0,76103. Triângulo equilátero de lado 1,2: 3 pares em 3 estacas; η = 1 − 18,4349/90 =
    0,79517."""
    s = 1.2
    g = gt.efeito_grupo(bloco([(x * s, y * s) for y in (0, 1) for x in (-1, 0, 1)]))
    assert g.pares == 7 and g.eta == pytest.approx(0.76103, abs=1e-5)
    h = s * math.sqrt(3) / 2
    g = gt.efeito_grupo(bloco([(-s / 2, 0), (s / 2, 0), (0, h)]))
    assert g.pares == 3 and g.eta == pytest.approx(0.79517, abs=1e-5)


def test_avisos_e_recusas():
    """s = 0,8 = 2·D < 3·D → aviso; s = 1,2 = 3·D → sem aviso; estaca a 0,1 m da borda com raio 0,2 → sai do contorno; eixos a 0,3 < D → aviso.
    Uma estaca: η = 1 e sem verificação de grupo."""
    g = gt.efeito_grupo(bloco([(-0.4, 0), (0.4, 0)]))
    assert any("3·D" in a for a in g.avisos)
    assert not any("3·D" in a for a in gt.efeito_grupo(bloco([(-0.6, 0), (0.6, 0)])).avisos)
    g = gt.efeito_grupo(bloco([(-1, 0), (2.9, 0)]))
    assert any("E2" in a and "contorno" in a for a in g.avisos)
    assert any("sem folga" in a for a in gt.efeito_grupo(bloco([(0, 0), (0.3, 0)])).avisos)
    um = bloco([(0, 0)], adm=500)
    assert gt.efeito_grupo(um).eta == 1.0 and gt.verificar_grupo(um, {"C": [400.0]})[0] is None


def test_espacamentos_diferentes_e_vizinhanca():
    """2 filas de 3, sx = 1,2, sy = 1,5, D = 0,4: 4 pares em x com θx = arctg(1/3) = 18,43495° e 3 pares em y com
    θy = arctg(0,4/1,5) = 14,93142°; Σθ = 73,73980 + 44,79425 = 118,53405; η = 1 − 118,53405/540 = 0,78049.
    Com sy = 1,206 (0,5 % acima de sx): θy = 18,34939°, η = 1 − (73,73980 + 55,04817)/540 = 0,76150, contínuo com
    os 0,76103 da malha uniforme. Três estacas alinhadas: só os 2 pares vizinhos (θ = 18,43495°), η = 1 −
    36,86990/270 = 0,86344. Quatro cantos (lado 1,6) e uma central: só os 4 pares canto-centro (a 1,13137 m);
    θ = arctg(0,4/1,13137) = 19,47122°; η = 1 − 4·19,47122/450 = 0,82692. Tração não alivia: Σmax(R, 0)."""
    g = gt.efeito_grupo(bloco([(x * 1.2, y * 1.5) for y in (0, 1) for x in (-1, 0, 1)]))
    assert g.pares == 7 and g.eta == pytest.approx(0.78049, abs=1e-5)
    g = gt.efeito_grupo(bloco([(x * 1.2, y * 1.206) for y in (0, 1) for x in (-1, 0, 1)]))
    assert g.pares == 7 and g.eta == pytest.approx(0.76150, abs=1e-5)
    g = gt.efeito_grupo(bloco([(-1.2, 0), (0, 0), (1.2, 0)]))
    assert g.pares == 2 and g.eta == pytest.approx(0.86344, abs=1e-5)
    g = gt.efeito_grupo(bloco([(-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8), (0, 0)]))
    assert g.pares == 4 and g.eta == pytest.approx(0.82692, abs=1e-5)
    a = 0.75
    b = bloco([(-a, -a), (a, -a), (a, a), (-a, a)], adm=500)
    taxa, comb, _ = gt.verificar_grupo(b, {"C1": [900.0, 900.0, -100.0, -100.0], "C2": [400.0] * 4})
    assert comb == "C1" and taxa == pytest.approx(1800 / (0.834095 * 2000), rel=1e-5)


def test_distancia_a_borda():
    """Regra do FundaCalc/Nokkentved: eixo a pelo menos D/2 + 0,15 m da borda. D = 0,4 → 0,35 m. Bloco ±3: estaca em
    x = 2,70 fica a 0,30 m → aviso; em x = 2,65, a 0,35 m → sem aviso."""
    g = gt.efeito_grupo(bloco([(-1, 0), (2.7, 0)]))
    assert any("E2" in a and "borda" in a for a in g.avisos)
    g = gt.efeito_grupo(bloco([(-1, 0), (2.65, 0)]))
    assert not any("borda" in a for a in g.avisos)
