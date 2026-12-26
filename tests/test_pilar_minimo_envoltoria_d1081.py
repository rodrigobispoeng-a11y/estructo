"""D-1081 (05/12/2026): o M1d,mín só pela envoltória mínima (11.3.3.4.3 e 15.3.2), fora da seção intermediária,
critério `pilares_minimo_so_envoltoria`, como o TQS Pilar V26 (no Tipo #1 do P10 da CT-D4 o TQS dimensiona com o mínimo
numa direção só e a outra nula).

Oráculo à mão, sem o código do Estructo: seção 25 × 25, ℓe = 3,00 m, Nd = 780 kN, fck 25 → fcd = 17 857,1 kPa,
Ac = 0,0625 m²; λ = 3·√12/0,25 = 41,569; M1d,mín = 780·(0,015 + 0,03·0,25) = 17,55 kN·m.
Rigidez κ aproximada (15.8.3.3.3): κ/ν = 32·(1 + 5·M/(h·Nd)), h·Nd/5 = 39, λ²/3840 = 0,45; com x = 1 + M/39,
M·(x − 0,45) = αb·M1·x.

- Caso A, compressão centrada (M1 = 0 nas duas direções):
  · antes (mínimo nas duas): cada direção com M1 = 17,55 → M² + 3,9·M − 684,45 = 0 → M = 24,28 kN·m, junto nas duas;
  · D-1081: M1 = 0 → M = 0 nas duas; curvatura aproximada (15.8.3.3.2): ν = 0,6989, 1/r = 0,005/(0,25·1,1989) =
    0,016682, Md,tot = 0 + 780·3²/10·0,016682 = 11,711 kN·m em cada direção.
- Caso B, My = 20 kN·m constante (αb = 1; e1/h = 20/780/0,25 = 0,1026, λ1 = 25 + 12,5·0,1026 = 26,3 → 35 < λ):
  direção y: M·(x − 0,45) = 20·x → M² + 1,45·M − 780 = 0 → M = 27,21 kN·m (igual nas duas opções, 20 > 17,55);
  direção x: 24,28 (antes) e 0 (D-1081).
A envoltória mínima é a mesma nas duas opções (o mínimo continua verificado nela).
"""
import math

import pytest

from estructo import criterios as cr
from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.modelo import Criterio
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_CURVATURA, METODO_KAPPA_ITERATIVO
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, INTERMEDIARIA, analisar_lance_pilar_padrao

ND = 780.0
M_MIN_KAPPA = (-3.9 + math.sqrt(3.9 ** 2 + 4 * 684.45)) / 2          # 24,28
M_Y_KAPPA = (-1.45 + math.sqrt(1.45 ** 2 + 4 * 780.0)) / 2           # 27,21
M2_CURVATURA = 780 * 9 / 10 * 0.005 / (0.25 * (780 / (0.0625 * 25000 / 1.4) + 0.5))   # 11,711


def _lance():
    sec = SecaoConcreto.retangular(Concreto(25), 0.25, 0.25,
                                   [Barra(x, y, 12.5) for x in (-0.09, 0.09) for y in (-0.09, 0.09)])
    return LancePilar("L1", 3.0, 0.0, 3.0, 3.0, sec)


def _secoes(my, metodo, so_envoltoria):
    es = [EsforcoPilar("P1", "L1", "topo", 3.0, "C1", N=ND, Mx=0.0, My=my),
          EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=ND, Mx=0.0, My=my)]
    secoes, _ = analisar_lance_pilar_padrao(_lance(), es, 0.0, metodo=metodo, verificar=False,
                                            minimo_so_envoltoria=so_envoltoria)
    inter = [s for s in secoes if s.estacao == INTERMEDIARIA]
    env = sorted((round(s.mx, 9), round(s.my, 9)) for s in secoes if s.estacao == ENVOLTORIA_MINIMA)
    return max(abs(s.mx) for s in inter), max(abs(s.my) for s in inter), env


def test_oraculos():
    assert M_MIN_KAPPA == pytest.approx(24.28, abs=0.005)
    assert M_Y_KAPPA == pytest.approx(27.21, abs=0.005)
    assert M2_CURVATURA == pytest.approx(11.711, abs=0.001)


def test_compressao_centrada():
    mx, my, env_antes = _secoes(0.0, METODO_KAPPA_ITERATIVO, False)
    assert (mx, my) == (pytest.approx(M_MIN_KAPPA, rel=1e-3), pytest.approx(M_MIN_KAPPA, rel=1e-3))
    mx, my, env = _secoes(0.0, METODO_KAPPA_ITERATIVO, True)
    assert (mx, my) == (pytest.approx(0.0, abs=1e-9), pytest.approx(0.0, abs=1e-9))
    assert env == env_antes
    mx, my, _ = _secoes(0.0, METODO_CURVATURA, True)
    assert (mx, my) == (pytest.approx(M2_CURVATURA, rel=1e-3), pytest.approx(M2_CURVATURA, rel=1e-3))


def test_momento_numa_direcao():
    mx, my, env_antes = _secoes(20.0, METODO_KAPPA_ITERATIVO, False)
    assert (mx, my) == (pytest.approx(M_MIN_KAPPA, rel=1e-3), pytest.approx(M_Y_KAPPA, rel=1e-3))
    mx, my, env = _secoes(20.0, METODO_KAPPA_ITERATIVO, True)
    assert (mx, my) == (pytest.approx(0.0, abs=1e-9), pytest.approx(M_Y_KAPPA, rel=1e-3))
    assert env == env_antes


def test_criterio_padrao_como_o_tqs():
    d = cr.POR_CHAVE["pilares_minimo_so_envoltoria"]
    assert d.padrao is True
    assert opcoes_dos_criterios().minimo_so_envoltoria is True
    assert OpcoesPilar().kw_lance()["minimo_so_envoltoria"] is True
    o = opcoes_dos_criterios([Criterio("pilares_minimo_so_envoltoria", False)])
    assert o.kw_lance()["minimo_so_envoltoria"] is False
