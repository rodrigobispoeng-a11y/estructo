"""Contornos críticos: perímetros, centroides e Wp contra as expressões fechadas."""

import math

import pytest

from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm


def wp_nbr_retangular(c1, c2, d):
    """19.5.2.2: Wp = C1²/2 + C1·C2 + 4·C2·d + 16·d² + 2π·d·C1."""
    return c1 ** 2 / 2 + c1 * c2 + 4 * c2 * d + 16 * d ** 2 + 2 * math.pi * d * c1


@pytest.mark.parametrize("b,h,d", [(50, 20, 15), (30, 30, 12), (20, 80, 20), (40, 25, 17.5)])
def test_interno_igual_a_formula_da_norma(b, h, d):
    c = geo.contorno_retangular(b, h, 2 * d)
    assert c.comprimento == pytest.approx(2 * (b + h) + 4 * math.pi * d)
    assert c.wp("x") == pytest.approx(wp_nbr_retangular(b, h, d))
    assert c.wp("y") == pytest.approx(wp_nbr_retangular(h, b, d))
    assert c.centroide == pytest.approx((0, 0), abs=1e-9)


@pytest.mark.parametrize("diametro,d", [(40, 15), (60, 20)])
def test_circular(diametro, d):
    c = geo.contorno_circular(diametro, 2 * d)
    assert c.comprimento == pytest.approx(math.pi * (diametro + 4 * d))
    assert c.wp("x") == pytest.approx((diametro + 4 * d) ** 2)      # 19.5.2.2


def test_borda_wp_paralelo_formula_ec2():
    """Wp na direção paralela à borda: C2²/4 + C1·C2 + 4·C1·d + 8d² + π·d·C2 (EC2 6.4.3)."""
    b, h, d = 50, 20, 15
    c = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES["borda_superior"])
    c1, c2 = h, b
    assert c.wp("x") == pytest.approx(c2 ** 2 / 4 + c1 * c2 + 4 * c1 * d + 8 * d ** 2
                                      + math.pi * d * c2)


def test_perimetro_reduzido_borda_e_canto():
    b, h, d = 50, 20, 15
    for pos, u0, u in [("borda_superior", 70, 70 + 2 * math.pi * d),
                       ("borda_esquerda", 65, 65 + 2 * math.pi * d),
                       ("canto_sup_esq", 32.5, 32.5 + math.pi * d)]:
        livres = pm.POSICOES[pos]
        red = geo.reducao_borda(b, h, livres, d)
        assert geo.contorno_retangular(b, h, 0, livres, red).comprimento == pytest.approx(u0)
        assert geo.contorno_retangular(b, h, 2 * d, livres, red).comprimento == pytest.approx(u)


def test_simetria_das_posicoes():
    """Bordas e cantos espelhados dão o mesmo perímetro e excentricidades simétricas."""
    b, h, d = 50, 20, 15
    ref = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES["borda_esquerda"],
                                  geo.reducao_borda(b, h, pm.POSICOES["borda_esquerda"], d))
    esp = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES["borda_direita"],
                                  geo.reducao_borda(b, h, pm.POSICOES["borda_direita"], d))
    assert esp.comprimento == pytest.approx(ref.comprimento)
    assert esp.centroide[0] == pytest.approx(-ref.centroide[0])
    for pos in ("canto_sup_dir", "canto_inf_esq", "canto_inf_dir"):
        c = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES[pos])
        base = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES["canto_sup_esq"])
        assert c.comprimento == pytest.approx(base.comprimento)
        cx, cy = c.centroide
        bx, by = base.centroide
        assert (abs(cx), abs(cy)) == pytest.approx((abs(bx), abs(by)))
        assert c.wp("x", cx) == pytest.approx(base.wp("x", bx))


def test_wp_integracao_numerica():
    """Integração exata × soma numérica em um contorno de canto (eixo cortando os arcos)."""
    b, h, d = 50, 20, 15
    c = geo.contorno_retangular(b, h, 2 * d, pm.POSICOES["canto_sup_esq"])
    xc, yc = c.centroide
    n = 20000
    soma_x = soma_y = 0.0
    for p in c.pecas:
        ds = p.comprimento / n
        for i in range(n):
            x, y = p.ponto((i + 0.5) / n)
            soma_x += abs(x - xc) * ds
            soma_y += abs(y - yc) * ds
    assert c.wp("x", xc) == pytest.approx(soma_x, rel=1e-6)
    assert c.wp("y", yc) == pytest.approx(soma_y, rel=1e-6)


def test_abertura_retira_setor_tangente():
    b, h, d = 50, 20, 15
    c = geo.contorno_retangular(b, h, 2 * d)
    furo = geo.Furo(xc=60.0, yc=0.0, largura=20.0, altura=40.0)
    meio, meia = furo.setor()
    assert meio == pytest.approx(0.0)
    assert meia == pytest.approx(math.atan(20 / 50))
    r = geo.aplicar_furos(c, [furo], b, h, d)
    # trecho reto em x = 55 entre as retas tangentes some (y = ±10 do lado) e parte dos arcos
    for p in r.pecas:
        for t in (0.0, 0.5, 1.0):
            x, y = p.ponto(t)
            assert abs(math.atan2(y, x)) >= meia - 1e-6
    assert r.comprimento < c.comprimento


def test_abertura_longe_nao_muda():
    b, h, d = 50, 20, 15
    c = geo.contorno_retangular(b, h, 2 * d)
    furo = geo.Furo(xc=200.0, yc=0.0, largura=20.0, altura=20.0)    # 165 cm > 8d = 120 cm
    assert geo.aplicar_furos(c, [furo], b, h, d).comprimento == pytest.approx(c.comprimento)
