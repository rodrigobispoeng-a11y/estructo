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
    """s = 0,8 = 2·D < 2,5·D → aviso; estaca a 0,1 m da borda com raio 0,2 → sai do contorno; eixos a 0,3 < D → erro.
    Uma estaca: η = 1 e sem verificação de grupo."""
    g = gt.efeito_grupo(bloco([(-0.4, 0), (0.4, 0)]))
    assert any("2,5·D" in a for a in g.avisos)
    g = gt.efeito_grupo(bloco([(-1, 0), (2.9, 0)]))
    assert any("E2" in a and "contorno" in a for a in g.avisos)
    with pytest.raises(ValueError):
        gt.efeito_grupo(bloco([(0, 0), (0.3, 0)]))
    um = bloco([(0, 0)], adm=500)
    assert gt.efeito_grupo(um).eta == 1.0 and gt.verificar_grupo(um, {"C": [400.0]})[0] is None
