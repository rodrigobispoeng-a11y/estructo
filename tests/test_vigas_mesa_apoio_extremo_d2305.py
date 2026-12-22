"""VI.11k (D-2305, 14/12/2026): mesa do negativo no apoio extremo pela zona de negativos, como o CAD/Vigas do TQS V26.

Achado (RELGER da obra-padrão, 4 plantas, 70 pontas extremas): o «M[-]Min» da ponta extrema usa uma mesa «BCs» menor que
a do vão. A largura sai de 14.6.2.2 com «a» = o dobro da zona de negativos lida nos 13 pontos do vão (de eixo a eixo):
k = o 1º ponto (contado do apoio extremo) com momento mínimo da envoltória não negativo, a = 2·k·L/12, e cada aba =
mín(aba do vão; 0,1·a). Ex.: Transição V5 vão 1 (L = 5,00, bw = 0,20, mesa do vão 0,95): M MN nos pontos −2,15; −1,19;
+0,71 tf·m → k = 2, a = 1,667, aba = 0,1667 → BCs = 0,20 + 2·0,1667 = 0,53 (RELGER: 53).

Caso de cálculo (oráculo à mão, kN, m e cm): viga 20 × 50 biapoiada, eixos em 0 e 6,00 (P1 −0,10 a 0,10; P2 5,90 a
6,10), mesa de 0,40 de cada lado com hf = 0,10. ELU digitado M(x) = 20·x·(6 − x) − 100·(1 − x/6) (kN·m): negativo só no
apoio P1 (M(0) = −100), nulo em P2.
1. Pontos de 0,50 m a partir de P1: M(0,50) = 55 − 91,667 = −36,667 < 0; M(1,00) = 100 − 83,333 = 16,667 > 0 → k = 2,
   a = 2·2·0,50 = 2,00 m → aba = mín(0,40; 0,20) = 0,20 → bf = 0,20 + 0,40 = 0,60 m.
2. P2: M(5,50) = 55 − 8,333 > 0 → k = 1, a = 1,00 → aba 0,10 → bf = 0,40 m.
3. Md,mín (17.3.5.2.1) em P1 com bf = 60, hf = 10, W0 da fibra de cima: A = 1000 + 400 = 1400 cm²;
   y = (1000·25 + 400·5)/1400 = 19,2857 cm; I = 20·50³/12 + 1000·(25 − y)² + 40·10³/12 + 400·(y − 5)² = 325 952 cm⁴;
   W0 = I/y = 16 901 cm³; fctk,sup = 1,3·0,3·25^(2/3) = 3,3345 MPa; Md,mín = 0,8·W0·fctk,sup = 4 508,6 kN·cm.
   Com a mesa do vão (bf = 100, D-1631) o W0 é maior.
4. Apoio intermediário (dois vãos): não é extremo, fica a mesa do vizinho (D-1631).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def _entrada():
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]),),
                       mesas=((0.0, 6.0, 0.40, 0.10, 0.40, 0.10),))


def _m(x):
    return 20.0 * x * (6.0 - x) - 100.0 * (1.0 - x / 6.0)


def _esforco():
    xs = [i * PASSO for i in range(int(round(6.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(_m(x) for x in xs), tuple(0.0 for _x in xs))
    return EsforcoViga("V1", DIGITADO, (diag,))


def _par(ligado=True):
    par = dm.ParametrosViga(fck=25.0)
    return replace(par, crit=replace(par.crit, mesa_apoio_extremo_tqs=ligado))


def test_zona_de_negativos_pelos_13_pontos():
    ent = _entrada()
    env = _esforco().envoltoria(ELU)
    assert _m(0.5) == pytest.approx(-36.667, abs=1e-3) and _m(1.0) == pytest.approx(16.667, abs=1e-3)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0]) == pytest.approx(2.0)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[1]) == pytest.approx(1.0)
    assert ent.mesa_apoio_extremo(ent.apoios[0], 2.0) == pytest.approx((0.40, 0.10, 0.20))
    assert ent.mesa_apoio_extremo(ent.apoios[1], 1.0) == pytest.approx((0.20, 0.10, 0.10))


def test_minima_do_negativo_com_a_mesa_da_ponta():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par())
    sf = min((s for s in res.flexao if s.md < 0), key=lambda s: abs(s.s))
    r = sf.resultado
    assert (r.sec.bw, r.sec.bf, r.sec.hf) == pytest.approx((20.0, 60.0, 10.0))
    y = (1000.0 * 25.0 + 400.0 * 5.0) / 1400.0
    inercia = 20 * 50 ** 3 / 12 + 1000 * (25 - y) ** 2 + 40 * 10 ** 3 / 12 + 400 * (y - 5) ** 2
    assert inercia == pytest.approx(325952, abs=1)
    w0 = inercia / y
    fctk_sup = 1.3 * 0.3 * 25.0 ** (2.0 / 3.0)
    assert r.w0 == pytest.approx(w0, rel=1e-9)
    assert r.md_min == pytest.approx(0.8 * w0 * fctk_sup / 10.0, rel=1e-9)
    assert r.md_min == pytest.approx(4508.6, abs=0.5)


def test_criterio_desligado_volta_a_mesa_do_vao():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par(ligado=False))
    sf = min((s for s in res.flexao if s.md < 0), key=lambda s: abs(s.s))
    assert sf.resultado.sec.bf == pytest.approx(100.0)


def test_apoio_intermediario_nao_e_extremo():
    a = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.9, a[0], a[1]), VaoViga(2, 5.1, 9.9, a[1], a[2]))
    ent = VigaEntrada("V", "V", 0.20, 0.50, 10.0, a, vaos, mesas=((0.0, 10.0, 0.40, 0.10, 0.40, 0.10),))
    assert ent.vao_extremo(a[1]) is None
    assert ent.mesa_apoio_extremo(a[1], 1.0) is None
    assert ent.vao_extremo(a[0]) is vaos[0]
