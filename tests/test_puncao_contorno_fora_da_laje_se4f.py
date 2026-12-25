"""SE.4f (D-2852): o contorno C″ do pilar de canto do radier com um furo por perto. Oráculo: o contorno aberto montado aqui ponto a ponto, com a regra da
D-2815 (cortes a meia dimensão do pilar de cada bordo), o setor do furo (NBR 6118:2023, 19.5.2.6) e τSd = F/(u·d) + ΣK·F·e*/(Wp·d) (19.5.2)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pp

D = 54.6                                       # cm
F = 57.0                                       # tf, de cálculo
KN = 9.80665
LAJE = ((-100.0, -100.0), (1100.0, -100.0), (1100.0, 600.0), (-100.0, 600.0))        # radier de 12 × 7 m; pilar 40 × 40 a 1 m dos dois bordos
FURO = geo.Furo(275.0, 250.0, 150.0, 120.0)    # o shaft de `capturar_radier.py ... furos`


def _entrada(laje=LAJE, furos=(FURO,), f=F) -> calc.Entrada:
    return calc.Entrada(calc.Pilar("P1", 40.0, 40.0), calc.Laje(h=60.0, dx=D, fck=30.0, rho_x=0.184, rho_y=0.184), [calc.Carregamento("1", f, 0.0, 0.0)],
                        calc.ArmaduraPuncao(pp.ESTRIBO, 8.0), list(furos), pp.Criterios(rho_das_barras=False, gama_f=1.0, kn_por_tf=KN, momento_em_C=False),
                        contorno_laje=laje)


def _a_mao(r: float) -> tuple[float, float]:
    """(u, τSd) do contorno a r das faces, somando pedaços de 0,1 cm ou menos."""
    pontos, pesos = [], []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        n = int(r * math.pi / 2 / 0.1) + 1
        ang = k * math.pi / 2 + (np.arange(n) + 0.5) / n * math.pi / 2
        pontos.append(np.c_[sx * 20.0 + r * np.cos(ang), sy * 20.0 + r * np.sin(ang)])
        pesos.append(np.full(n, r * math.pi / 2 / n))
    t = (np.arange(400) + 0.5) / 10.0 - 20.0
    for x, y in ((t, 0 * t + 20 + r), (t, 0 * t - 20 - r), (0 * t + 20 + r, t), (0 * t - 20 - r, t)):
        pontos.append(np.c_[x, y])
        pesos.append(np.full(400, 0.1))
    q, w = np.concatenate(pontos), np.concatenate(pesos)
    # tangentes ao furo de 200 a 350 em x e de 190 a 310 em y, pelo centro do pilar
    ang = np.arctan2(q[:, 1], q[:, 0])
    sombra = (ang > math.atan2(190.0, 350.0)) & (ang < math.atan2(310.0, 200.0))
    fica = (q[:, 0] > -80) & (q[:, 0] < 1080) & (q[:, 1] > -80) & (q[:, 1] < 580) & ~sombra
    q, w = q[fica], w[fica]
    u = float(w.sum())
    if u == 0.0:
        return 0.0, math.inf
    tau = F * KN * 10.0 / (u * D)
    for c in (0, 1):
        e = float((q[:, c] * w).sum()) / u
        tau += 0.60 * F * KN * 10.0 * abs(e) / (float((np.abs(q[:, c] - e) * w).sum()) * D)       # K = 0,60 com C1 = C2
    return u, tau


def test_o_mais_favoravel_dentro_da_laje():
    r = calc.calcular(_entrada())
    arm = r.armadura
    linhas = [_a_mao(arm.so + k * arm.sr + 2.0 * D) for k in range(30)]
    melhor = min(range(30), key=lambda k: linhas[k][1])
    assert linhas[-1][0] == 0.0 and linhas[melhor][1] > r.tau_rd1          # a 30ª linha cai fora da laje; nenhuma dispensa armadura
    assert len(arm.contornos) == arm.n_linhas == melhor + 1
    for c, (u, tau) in zip(arm.contornos, linhas):
        assert c.u == pytest.approx(u, abs=0.5) and c.tau_sd == pytest.approx(tau, rel=0.002)
    assert not arm.ok and arm.linhas_calculo == 0
    (erro,) = [e for e in r.erros if "C″" in e]
    assert "dentro da laje" in erro and f"linha {melhor + 1}," in erro and "inf" not in erro


def test_carga_menor_passa_na_mesma_linha():
    """Com a carga 5 % menor que a do limite da linha mais favorável, ela dispensa armadura: a reprovação é da tensão, e não da busca."""
    r = calc.calcular(_entrada())
    c = r.armadura.contornos[-1]
    menor = calc.calcular(_entrada(f=0.95 * F * r.tau_rd1 / c.tau_sd))
    assert menor.armadura.ok and menor.armadura.contornos[-1].tau_sd <= menor.tau_rd1


def test_linhas_minimas_alem_do_bordo_oposto():
    """Faixa de 2,95 m com o pilar de borda e 83 tf: a 1ª linha já dispensa armadura, e a 2ª, que só existe pela regra das três linhas, tem o
    contorno além do outro bordo, com tensão maior. Vale o que dispensou: antes, a verificação lia o último e reprovava o radier."""
    faixa = ((-3000.0, -100.0), (3000.0, -100.0), (3000.0, 195.0), (-3000.0, 195.0))
    e = _entrada(faixa, (), 83.0)
    r = calc.calcular(e)
    arm = r.armadura
    assert arm.ok and (arm.linhas_calculo, arm.n_linhas, len(arm.contornos)) == (1, 3, 1)
    assert arm.contornos[-1].tau_sd <= r.tau_rd1 and not [z for z in r.erros if "C″" in z]
    g = calc.montar_contorno(e, "C''", arm.so + arm.sr + 2.0 * D, D)
    assert max(calc.avaliar_contorno(e, g, z, D, r.tau_rd1, "TRd1").tau_sd for z in r.esforcos) > r.tau_rd1


def test_contorno_fechado_continua_pelas_linhas():
    """Pilar longe dos bordos: a tensão só cai, e a mensagem e o último contorno são os de sempre."""
    longe = tuple((1e5 * math.copysign(1, x), 1e5 * math.copysign(1, y)) for x, y in LAJE)
    e = _entrada(longe, (), 400.0)
    e.criterios = e.criterios.com(max_linhas=4)
    r = calc.calcular(e)
    assert "Com 4 linhas o contorno C″ ainda exige armadura." in r.erros and len(r.armadura.contornos) == 4
