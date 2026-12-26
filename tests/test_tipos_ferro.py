"""P.3b: tipos paramétricos do ferro. Oráculos montados à mão por partes (retos entre os pontos de tangência + arcos +
pontas), independentes da fórmula por vértice do `barra.comprimento`.

Ponta reta mínima depois da curva (NBR 6118:2023): ganchos das barras (9.4.2.3) semicircular 2ø, 45° interno (135°
de dobra) 4ø, ângulo reto 8ø; ganchos de estribo (9.4.6.1) semicircular ou 45° interno 5ø e 5 cm, ângulo reto 10ø
e 7 cm.
"""
import math

import pytest

from estructo.desenho import barra as br
from estructo.desenho import tipos_ferro as tf


def _plano(pts):
    return [c for p in pts for c in p]


def test_pontas_minimas():
    assert tf.ponta_minima(10.0, 90, "longitudinal") == pytest.approx(0.08)
    assert tf.ponta_minima(10.0, 135, "longitudinal") == pytest.approx(0.04)
    assert tf.ponta_minima(10.0, 180, "longitudinal") == pytest.approx(0.02)
    assert tf.ponta_minima(5.0, 135, "estribo") == pytest.approx(0.05)      # 5ø = 2,5 cm < 5 cm
    assert tf.ponta_minima(12.5, 180, "estribo") == pytest.approx(0.0625)   # 5ø = 6,25 cm
    assert tf.ponta_minima(5.0, 90, "estribo") == pytest.approx(0.07)       # 10ø = 5 cm < 7 cm
    assert tf.ponta_minima(8.0, 90, "estribo") == pytest.approx(0.08)
    with pytest.raises(ValueError):
        tf.ponta_minima(10.0, 45, "longitudinal")


def test_reto_sem_gancho():
    b = tf.reto(2.0, 10.0, "50A")
    assert b.pontos == ((0.0, 0.0), (2.0, 0.0))
    assert br.comprimento(b, "eixo") == pytest.approx(2.0)


def test_reto_com_ganchos_retos():
    # ø10 CA-50: r = 0,03 m; ponta 8ø = 0,08 m. Partes: reto 2 − 2·0,03 = 1,94; dois quartos de arco 2·0,03·π/2;
    # duas pontas de 0,08 → 1,94 + 0,0942478 + 0,16 = 2,1942478 m
    b = tf.reto(2.0, 10.0, "50A", gancho_inicio=90, gancho_fim=90)
    assert _plano(b.pontos) == pytest.approx(_plano(((0, 0.11), (0, 0), (2, 0), (2, 0.11))))
    oraculo = 1.94 + 2 * 0.03 * math.pi / 2 + 0.16
    assert br.comprimento(b, "eixo") == pytest.approx(oraculo, abs=1e-9)
    assert br.verificar(b) == []


def test_reto_com_gancho_semicircular_e_lado():
    # ponta semicircular no fim, para baixo: reto 2 − 0,03 = 1,97; meia volta π·0,03; ponta 2ø = 0,02
    b = tf.reto(2.0, 10.0, "50A", gancho_fim=180, lado=-1)
    assert _plano(b.pontos[-2:]) == pytest.approx(_plano(((2, -0.06), (1.95, -0.06))))
    assert br.comprimento(b, "eixo") == pytest.approx(1.97 + math.pi * 0.03 + 0.02, abs=1e-9)
    assert br.verificar(b) == []


def test_reto_com_gancho_45():
    # ø12,5: r = 0,0375; dobra de 135°: tangente r·tan(67,5°); ponta 4ø = 0,05; arco r·3π/4
    b = tf.reto(1.0, 12.5, "50A", gancho_inicio=135)
    t = 0.0375 * math.tan(math.radians(67.5))
    x, y = b.pontos[0]
    assert x == pytest.approx(y) and x > 0                       # sobe para dentro, a 45°
    assert math.hypot(x, y) == pytest.approx(t + 0.05)
    assert br.comprimento(b, "eixo") == pytest.approx((1.0 - t) + 0.0375 * 3 * math.pi / 4 + 0.05, abs=1e-9)


def test_estribo_retangular_135():
    # 20×50 externo, ø5 CA-60: eixo 0,195 × 0,495; r = 0,01; ponta max(5ø, 5 cm) = 0,05; tangente a 135°
    # t = 0,01·tan(67,5°). Lado de cima e o esquerdo perdem t (canto dos ganchos) e r; os outros dois perdem 2r.
    b = tf.estribo_retangular(0.20, 0.50, 5.0, "60A")
    assert b.uso == "estribo" and not b.fechada
    r, t = 0.01, 0.01 * math.tan(math.radians(67.5))
    retos = (0.195 - t - r) + (0.495 - 2 * r) + (0.195 - 2 * r) + (0.495 - r - t) + 2 * 0.05
    arcos = 3 * r * math.pi / 2 + 2 * r * 3 * math.pi / 4
    assert br.comprimento(b, "eixo") == pytest.approx(retos + arcos, abs=1e-9)
    assert br.verificar(b) == []
    # as duas pontas entram no núcleo, a 45°, a partir do canto de cima à esquerda (0,0025; 0,4975)
    for p in (b.pontos[0], b.pontos[-1]):
        assert p[0] > 0.0025 and p[1] < 0.4975
        assert p[0] - 0.0025 == pytest.approx(0.4975 - p[1])


def test_grampo():
    # grampo de 30 cm externos, ø6,3 CA-50 (regras de estribo): eixo 0,3 − 0,0063; ganchos de 135° para o mesmo lado
    b = tf.grampo(0.30, 6.3, "50A")
    assert b.uso == "estribo"
    assert b.pontos[1] == pytest.approx((0.0, 0.0)) and b.pontos[2] == pytest.approx((0.3 - 0.0063, 0.0))
    assert b.pontos[0][1] > 0 and b.pontos[-1][1] > 0
    assert br.verificar(b) == []


@pytest.mark.parametrize("chamada", [
    lambda: tf.reto(0.0, 10.0, "50A"),
    lambda: tf.reto(1.0, 10.0, "50A", gancho_fim=45),
    lambda: tf.reto(1.0, 10.0, "50A", lado=0),
    lambda: tf.estribo_retangular(0.004, 0.5, 5.0, "60A"),
    lambda: tf.estribo_retangular(0.2, 0.5, 5.0, "60A", gancho=0),
    lambda: tf.grampo(-1.0, 6.3, "50A"),
])
def test_parametros_invalidos(chamada):
    with pytest.raises(ValueError):
        chamada()


def test_generico():
    b = tf.generico([(0, 0), (1, 0), (1, 1)], 8.0, "50A")
    assert isinstance(b, br.Barra) and len(b.pontos) == 3


def test_generico_com_gancho():
    # L (0,0)-(1,0)-(1,0,5) ø10 CA-50 com gancho de 90° no fim, à esquerda do sentido (para −x): r = 0,03, ponta 0,08.
    # Partes: 1 − r; 0,5 − 2r; ponta 0,08; dois quartos de arco
    b = tf.generico([(0, 0), (1, 0), (1, 0.5)], 10.0, "50A", gancho_fim=90)
    assert _plano(b.pontos[-1:]) == pytest.approx([1 - 0.11, 0.5])
    assert br.comprimento(b, "eixo") == pytest.approx(0.97 + 0.44 + 0.08 + 2 * 0.03 * math.pi / 2, abs=1e-9)
    # gancho no início, para a direita do sentido (lado −1): a direita de (1,0) é −y
    c = tf.generico([(0, 0), (1, 0)], 10.0, "50A", gancho_inicio=90, lado=-1)
    assert _plano(c.pontos[:1]) == pytest.approx([0.0, -0.11])
    with pytest.raises(ValueError):
        tf.generico([(0, 0), (1, 0), (1, 1)], 10.0, "50A", fechada=True, gancho_fim=90)


def test_estribo_generico_triangulo():
    # eixo (0,0)-(0,4,0)-(0,0,4), anti-horário, ø8 CA-50, fecho no ângulo reto. Estribo: D = 3ø = 24 mm, r = 16 mm;
    # ponta max(5ø, 5 cm) = 0,05. Quatro dobras, todas de 135°: os dois cantos de 45° e os dois ganchos no fecho (o
    # canto de 90° do fecho não é dobra: a barra começa e termina nele pelos ganchos). Cada um dos três lados perde as
    # tangentes t = r·tan(67,5°) das suas duas pontas (6t); quatro arcos de r·3π/4; as duas pontas retas de 0,05.
    b = tf.estribo_generico([(0, 0), (0.4, 0), (0, 0.4)], 8.0, "50A")
    r, t = 0.016, 0.016 * math.tan(math.radians(67.5))
    oraculo = 0.4 + 0.4 * math.sqrt(2) + 0.4 - 6 * t + 2 * 0.05 + 4 * r * 3 * math.pi / 4
    assert br.comprimento(b, "eixo") == pytest.approx(oraculo, abs=1e-9)
    assert br.verificar(b) == []
    for x, y in (b.pontos[0], b.pontos[-1]):          # pontas para dentro, a 45°
        assert x == pytest.approx(y) and 0 < x and x + y < 0.4


def test_estribo_generico_sentido_e_vertice():
    # o mesmo retângulo do estribo_retangular, percorrido no sentido anti-horário: mesmo comprimento
    m = 0.0025
    ret = tf.estribo_retangular(0.20, 0.50, 5.0, "60A")
    anti = tf.estribo_generico([(m, 0.5 - m), (m, m), (0.2 - m, m), (0.2 - m, 0.5 - m)], 5.0, "60A")
    assert br.comprimento(anti, "eixo") == pytest.approx(br.comprimento(ret, "eixo"), abs=1e-12)
    for p in (anti.pontos[0], anti.pontos[-1]):
        assert p[0] > m and p[1] < 0.5 - m
    with pytest.raises(ValueError):
        tf.estribo_generico([(0, 0), (1, 0), (0, 1)], 8.0, "50A", vertice=3)
    with pytest.raises(ValueError):
        tf.estribo_generico([(0, 0), (1, 0), (2, 0)], 8.0, "50A")


def test_lado_e_bitola_invalidos():
    with pytest.raises(ValueError):
        tf.reto(1.0, 10.0, "50A", lado=True)
    with pytest.raises(ValueError):
        tf.ponta_minima(float("nan"), 90)
    with pytest.raises(ValueError):
        tf.ponta_minima(-5.0, 90)
