"""P.3a: geometria da barra (pino de dobra, comprimento por convenção, massa). Oráculos calculados à mão abaixo.

Pino mínimo: NBR 6118:2023 item 9.4.2.3 (ganchos, Tabela 9.1) e item 9.4.6.1 (estribos, Tabela 9.2), em múltiplos
de ø. Raio de dobra no eixo r = D/2 + ø/2. Comprimento no eixo: soma dos trechos retos, menos 2·r·tan(θ/2) e mais r·θ
em cada dobra de deflexão θ (arco no lugar do canto). Medidas externas: soma dos trechos do eixo mais ø·tan(θ/2) por
dobra (cada lado ganha ø/2·tan(θ/2) até a face externa). Massa: NBR 7480, 7850 kg/m³ × π·ø²/4.
"""
import math

import pytest

from estructo.desenho import barra as br


def test_pino_tabelas():
    # CA-50: ganchos 5ø (ø<20) e 8ø (ø≥20); estribos 3ø (ø≤10), 5ø (10<ø<20), 8ø (ø≥20); CA-60: 6ø e 3ø
    assert br.pino_minimo(10.0, "50A", "longitudinal") == pytest.approx(50.0)
    assert br.pino_minimo(20.0, "50A", "longitudinal") == pytest.approx(160.0)
    assert br.pino_minimo(5.0, "60A", "estribo") == pytest.approx(15.0)
    assert br.pino_minimo(12.5, "50A", "estribo") == pytest.approx(62.5)
    assert br.pino_minimo(10.0, "50A", "estribo") == pytest.approx(30.0)
    assert br.pino_minimo(25.0, "50A", "estribo") == pytest.approx(200.0)
    assert br.pino_minimo(8.0, "60A", "longitudinal") == pytest.approx(48.0)


def test_barra_em_l():
    # ø10 CA-50: D = 5·10 = 50 mm, r = 25 + 5 = 30 mm. Trechos 1,0 + 0,5 = 1,5 m; uma dobra de 90°:
    # eixo = 1,5 − 2·0,03·tan45° + 0,03·π/2 = 1,5 − 0,06 + 0,0471239 = 1,4871239 m; externas = 1,5 + 0,01 = 1,51 m
    b = br.Barra(pontos=((0, 0), (1, 0), (1, 0.5)), bitola=10.0, aco="50A")
    assert br.raio_eixo(b) == pytest.approx(0.030)
    assert br.comprimento(b, "eixo") == pytest.approx(1.4871239, abs=1e-7)
    assert br.comprimento(b, "externas") == pytest.approx(1.51, abs=1e-9)
    assert br.comprimento(b, "simples") == pytest.approx(1.5, abs=1e-9)
    # massa: 7850·π·0,01²/4 = 0,6165375 kg/m × 1,51 m = 0,9309716 kg
    assert br.massa(b, "externas") == pytest.approx(0.6165375 * 1.51, rel=1e-6)
    assert br.verificar(b) == []


def test_estribo_fechado():
    # ø5 CA-60, estribo: D = 3·5 = 15 mm, r = 7,5 + 2,5 = 10 mm. Retângulo 0,20 × 0,50 no eixo = 1,40 m, 4 dobras de 90°:
    # eixo = 1,40 − 4·0,02 + 4·0,01·π/2 = 1,3828319 m; externas = 1,40 + 4·0,005 = 1,42 m
    b = br.Barra(pontos=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), bitola=5.0, aco="60A", uso="estribo", fechada=True)
    assert br.comprimento(b, "eixo") == pytest.approx(1.3828319, abs=1e-7)
    assert br.comprimento(b, "externas") == pytest.approx(1.42, abs=1e-9)
    assert br.comprimento(b, "simples") == pytest.approx(1.40, abs=1e-9)


def test_dobra_45():
    # ø12,5 CA-50: D = 62,5 mm, r = 37,5 mm. θ = π/4: −2·0,0375·tan(π/8) + 0,0375·π/4 = −0,0310660 + 0,0294524
    c = math.sqrt(0.5) * 0.5
    b = br.Barra(pontos=((0, 0), (1, 0), (1 + c, c)), bitola=12.5, aco="50A")
    assert br.comprimento(b, "eixo") == pytest.approx(1.49838641, abs=1e-7)


def test_pino_informado_e_trecho_curto():
    b = br.Barra(pontos=((0, 0), (1, 0), (1, 0.5)), bitola=10.0, aco="50A", pino=40.0)
    assert any("pino" in m for m in br.verificar(b))
    maior = br.Barra(pontos=((0, 0), (1, 0), (1, 0.5)), bitola=10.0, aco="50A", pino=100.0)
    assert br.verificar(maior) == []
    assert br.raio_eixo(maior) == pytest.approx(0.055)
    # trecho de 2 cm com tangente de 3 cm (ø10, 90°): não cabe a dobra
    curta = br.Barra(pontos=((0, 0), (1, 0), (1, 0.02)), bitola=10.0, aco="50A")
    assert any("trecho" in m for m in br.verificar(curta))


@pytest.mark.parametrize("kw", [
    dict(pontos=((0, 0),), bitola=10.0, aco="50A"),
    dict(pontos=((0, 0), (0, 0)), bitola=10.0, aco="50A"),
    dict(pontos=((0, 0), (1, 0)), bitola=11.0, aco="50A"),
    dict(pontos=((0, 0), (1, 0)), bitola=10.0, aco="25A"),
    dict(pontos=((0, 0), (1, 0)), bitola=10.0, aco="50A", uso="outro"),
    dict(pontos=((0, 0), (1, 0)), bitola=10.0, aco="50A", fechada=True),
    dict(pontos=((0, 0), (1, float("nan"))), bitola=10.0, aco="50A"),
    dict(pontos=((None, 0), (1, 0)), bitola=10.0, aco="50A"),
    dict(pontos=((0, 0, 0), (1, 0)), bitola=10.0, aco="50A"),
    dict(pontos=((0, 0), (1, 0)), bitola=10.0, aco="50A", pino=-1.0),
    dict(pontos=((0, 0), (1, 0), (2, 0), (1, 0)), bitola=10.0, aco="50A"),   # volta de 180°
])
def test_barra_invalida(kw):
    with pytest.raises(ValueError):
        br.Barra(**kw)


def test_convencao_invalida():
    b = br.Barra(pontos=((0, 0), (1, 0)), bitola=10.0, aco="50A")
    with pytest.raises(ValueError):
        br.comprimento(b, "outra")
    assert br.comprimento(b, "eixo") == pytest.approx(1.0)
