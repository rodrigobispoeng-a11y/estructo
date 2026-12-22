"""VI.11z2 (D-2323, 15/12/2026): a zona de negativos do apoio extremo (D-2305) lida nos 13 pontos entre os EIXOS
EFETIVOS dos apoios (a mín(t/2; 0,3·h) da face, NBR 6118 14.6.2.4), como os pontos da VGESFS do TQS; o «a» segue com o
vão de eixo a eixo.

Achado (obra-padrão): Transição V3 no P1, M MN da VGESFS (pontos entre eixos efetivos, «COMPRIM.» 4,035) −1,770;
−0,851; −0,034 tf·m → k = 3; a = 2·3·4,875/12 = 2,4375 (L de eixo a eixo) → aba 0,244 → BCs 0,44 (RELGER 44). Entre os
eixos o ponto 2 do Estructo dava +0,198 → k = 2 → BCs 0,36. Nas 72 pontas extremas das 4 plantas: 63 → 66 iguais
(roteiro tools/bench/mesa_extremo_relger.py), nenhuma piora.

Caso de cálculo (oráculo à mão, kN e m): viga 20 × 50 de um vão, P1 de −0,10 a 0,10 (eixo 0), P2 de 5,00 a 7,00
(eixo 6,00), mesa 0,40 de cada lado. ELU M(x) = 20·x·(6 − x) − 110·(1 − x/6).
- Entre os eixos: passo 6/12 = 0,50; M(0,50) = 55 − 100,833 < 0; M(1,00) = 100 − 91,667 = 8,333 > 0 → k = 2,
  a = 2·2·6/12 = 2,00.
- Entre os eixos efetivos: P1 a mín(0,10; 0,15) = 0,10 da face → 0,00; P2 a mín(1,00; 0,15) = 0,15 da face → 5,15;
  passo 5,15/12 = 0,429167; M(0,858333) = 20·0,858333·5,141667 − 110·(1 − 0,143056) = 88,2653 − 94,2639 = −5,999 < 0;
  M(1,2875) = 20·1,2875·4,7125 − 110·(1 − 0,214583) = 121,3469 − 86,3958 > 0 → k = 3, a = 2·3·6/12 = 3,00 →
  aba mín(0,40; 0,30) = 0,30.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def _entrada():
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.0, 7.0))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 7.0, apoios, (VaoViga(1, 0.1, 5.0, apoios[0], apoios[1]),),
                       mesas=((0.0, 7.0, 0.40, 0.10, 0.40, 0.10),))


def _m(x):
    return 20.0 * x * (6.0 - x) - 110.0 * (1.0 - x / 6.0)


def _env():
    xs = [i * PASSO for i in range(int(round(7.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(_m(x) for x in xs), tuple(0.0 for _x in xs))
    return EsforcoViga("V1", DIGITADO, (diag,))


def test_pontos_entre_eixos_e_entre_eixos_efetivos():
    ent, env = _entrada(), _env().envoltoria(ELU)
    assert _m(1.0) == pytest.approx(8.333, abs=1e-3)
    assert _m(2 * 5.15 / 12) == pytest.approx(-5.999, abs=1e-3) and _m(3 * 5.15 / 12) > 0
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0]) == pytest.approx(2.0)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0], h_efetivo=0.50) == pytest.approx(3.0)


@pytest.mark.parametrize("ligado, bf", [(True, 80.0), (False, 60.0)])
def test_criterio_no_dimensionamento(ligado, bf):
    par = dm.ParametrosViga(fck=25.0)
    par = replace(par, crit=replace(par.crit, mesa_apoio_extremo_tqs=True, mesa_extremo_eixo_efetivo=ligado))
    res = dm.dimensionar_viga(_entrada(), _env(), par)
    sf = min((s for s in res.flexao if s.md < 0), key=lambda s: abs(s.s))
    assert sf.resultado.sec.bf == pytest.approx(bf)
