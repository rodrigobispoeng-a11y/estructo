"""DIN.4: vento sintético de Franco. Oráculos à mão.

1. Pesos: f1 = 0,2 Hz e U0 = 24,4 m/s dão x = 1220·n/24,4 = 50·n, 10 na ressonante. Limites da faixa: 10·√2 e 10/√2, isto é,
   x² = 200 e 50. C4² = 2·6·(51^(−1/3) − 201^(−1/3)) = 12·(0,269655 − 0,170713) = 1,187308; C4 = 1,089637. Na mais lenta
   (k = 11, x = 10/128): x² = 0,0061035, limites 0,0122070 e 0,0030518: 12·(0,998985 − 0,995964) = 0,036252; C11 = 0,190400.
2. Um nível, um modo (m = 100 t, f = 0,2 Hz, ζ = 2 %), F' = 10 kN, correlação 1 no centro: na ressonância a aceleração tem amplitude
   P/(2·ζ·m) = 10·c4/(0,04·100) = 2,5·c4 m/s²; no harmônico mais lento é quase estática, u = P/(m·ω²).
"""
import math

import numpy as np
import pytest

from estructo.cargas import vento_sintetico as vs
from estructo.modelo import Criterio
from test_vento_dinamico_din import _modelo


def test_frequencias_e_pesos_a_mao():
    f = vs.frequencias(0.2)
    assert f[3] == pytest.approx(0.2) and f[0] == pytest.approx(1.6) and f[10] == pytest.approx(0.2 / 128)
    c = vs.pesos(0.2, 24.4)
    assert len(c) == 11 and c.sum() == pytest.approx(1.0)
    # sem a redução: o ressonante dobrado sobre o mais lento é C4/C11
    assert 2.0 * c[3] / c[10] == pytest.approx(1.089637 / 0.190400, rel=1e-4)


def test_correlacoes_tem_a_mesma_area():
    z = np.linspace(0.0, 4000.0, 400001)
    for tipo in (vs.LINEAR, vs.EXPONENCIAL):
        rho = vs.correlacao(z, 0.0, [0.2], 28.0, tipo)[:, 0]
        assert rho[0] == 1.0 and np.sum(rho[1:] + rho[:-1]) * 0.005 == pytest.approx(28.0 / (7 * 0.2), rel=1e-4)
    assert vs.correlacao([40.0], 0.0, [0.2], 28.0)[0, 0] == 0.0          # Δz0 = 2·28/(7·0,2) = 40 m


def test_um_grau_de_liberdade_a_mao():
    c = vs.pesos(0.2, 24.4)
    r = vs.resposta([30.0], [10.0], (1.0, 0.0), [(0.2, 100.0, [(1.0, 0.0)])], 0.02, 24.4)
    assert r.centro == 30.0 and r.aceleracao[1] == 0.0
    w = 2 * math.pi * 0.2
    fk = np.array(r.frequencias) / 0.2
    amp = 10.0 * c / 100.0 * fk ** 2 / np.sqrt((1 - fk ** 2) ** 2 + (0.04 * fk) ** 2)          # m/s², cada harmônico
    assert amp[3] == pytest.approx(2.5 * c[3])
    picos = [a for a, _b in r.maximos]
    # cada pico fica entre o do maior harmônico menos o resto e a soma das amplitudes (fases quaisquer)
    assert all(2 * amp.max() - amp.sum() <= p <= amp.sum() for p in picos)
    assert r.aceleracao[0] == pytest.approx(np.mean(picos) + 1.65 * np.std(picos, ddof=1))
    assert r.deslocamento[0] <= 1.3 * (10.0 / 100.0 / w ** 2) * (1.0 + 25.0 * c[3])
    # as mesmas fases dão o mesmo resultado
    assert vs.resposta([30.0], [10.0], (1.0, 0.0), [(0.2, 100.0, [(1.0, 0.0)])], 0.02, 24.4) == r


def test_edificio_so_com_o_criterio():
    from estructo.analitico import dinamica_vento as dv
    from estructo.analitico import vento as vt
    proj, ed, snap = _modelo()
    casos, _a = vt.casos_do_edificio(proj, ed)
    assert dv.calcular(proj, ed, snap, casos).casos[0].sintetico is None
    proj.criterios.append(Criterio("vento_sintetico", "linear", "edifício", ed.id))
    r = dv.calcular(proj, ed, snap, casos).casos[0]
    assert r.sintetico.aceleracao[0] > 0.0 and r.sintetico.aceleracao[1] < 1e-9 * r.sintetico.aceleracao[0]


def test_varios_modos_contra_a_integracao_no_tempo():
    """Oráculo: as duas equações modais integradas no tempo (lsim), com as mesmas fases, depois do transiente."""
    from scipy.signal import lsim
    z, F, d, zeta, u0 = [5.0, 10.0], np.array([3.0, 4.0]), np.array([0.6, 0.8]), 0.05, 20.0
    modos = [(0.5, 20.0, [(0.5, 0.2), (1.0, 0.3)]), (0.8, 30.0, [(-0.4, 1.0), (0.2, 0.9)])]
    r = vs.resposta(z, F, d, modos, zeta, u0, sorteios=1, semente=7)
    fase = np.random.default_rng(7).uniform(0.0, 2 * math.pi, 11)
    f, c, rho = vs.frequencias(0.5), vs.pesos(0.5, u0), vs.correlacao(z, r.centro, vs.frequencias(0.5), u0)
    t = np.arange(0.0, 256.0 + 60.0, 1.0 / 128.0)
    forca = [sum(F[i] * rho[i, k] * c[k] * np.cos(2 * math.pi * f[k] * t - fase[k]) for k in range(11)) for i in range(2)]
    acel = np.zeros((2, 2, len(t)))
    for fj, massa, forma in modos:
        w = 2 * math.pi * fj
        p = sum((forma[i][0] * d[0] + forma[i][1] * d[1]) * forca[i] for i in range(2)) / massa
        _t, a, _x = lsim(([[0, 1], [-w * w, -2 * zeta * w]], [[0], [1]], [[-w * w, -2 * zeta * w]], [[1]]), p, t)
        for i in range(2):
            for e in range(2):
                acel[i, e] += forma[i][e] * a
    fim = np.abs(acel[:, :, t >= 60.0]).max(axis=(0, 2))
    assert r.aceleracao == pytest.approx(tuple(fim), rel=0.01)


def test_modo_da_direcao_acoplado_com_a_torcao():
    """O modo da direção com mais torção que translação continua o fundamental, e os outros não o trocam."""
    from dataclasses import replace

    from estructo.analitico import dinamica_vento as dv
    from estructo.analitico import vento as vt
    proj, ed, snap = _modelo()
    proj.criterios.append(Criterio("vento_sintetico", "linear", "edifício", ed.id))
    casos, _a = vt.casos_do_edificio(proj, ed)
    original = dv.modos_do_edificio
    antes = dv.calcular(proj, ed, snap, casos).casos[0]

    def torcidos(*a, **k):
        m = original(*a, **k)
        return replace(m, modos=tuple(replace(x, participacao=(*x.participacao[:2], 1.0)) for x in m.modos))
    dv.modos_do_edificio = torcidos
    try:
        depois = dv.calcular(proj, ed, snap, casos).casos[0]
    finally:
        dv.modos_do_edificio = original
    assert depois.sintetico.frequencias[3] == pytest.approx(depois.frequencia)
    assert depois.sintetico == antes.sintetico
