"""D-2607 (VI.11d3c18, 23/12/2026): na armadura dupla do negativo, a comprimida fica em c + máx(φt; 6 mm) + 5 mm (barra ø10),
e a conta das pontas do vão segue até as barras passarem de 6 camadas.

Viga 15 × 50, c = 3 cm, C30 e CA-50 em kgf/cm² (D-2429). Contas à mão (NBR 6118:2023, 17.2.2 e 17.2.4.1) em tf e cm:
fcd = 0,3/1,4 = 0,214286; fyd = 5/1,15 = 4,34783; Rc = 0,68·15·fcd·x = 2,18571·x.
Negativo (estribo ø6,3), Mk 2033,9 tf·cm, Md 2847,5: d″ = 3 + 0,63 + 0,5 = 4,13.
  4 ø25, uma por camada: CG = 3 + 0,63 + 1,25 + 1,5·5 = 12,38; d = 37,62; x = 0,45·d = 16,929; Rc = 37,002;
  Mlim = 37,002·(37,62 − 6,772) = 1141,5; ΔM = 1706,0; As′ = 1706,0/(33,49·fyd) = 11,717; As = 8,510 + 11,717 = 20,23.
  4 ø25 = 19,635 ≥ 0,968·20,23 = 19,58: ficam as 4 (com a comprimida em 4,43 a As sobe para 20,33 e o cálculo ia a 5 ø25).
TQS (só leitura, fora do repositório; EST-OP-CARGAS-16B, RELGER e RELDTFPS): 4 ø25, As 20,20, Asl 11,72 a 11,74.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.modelo import Edificio
from estructo.vigas import dimensionamento as dm
from tests.test_vigas_tolerancia_barras_d2491 import _par

TF_CM = 9.80665 / 100.0                  # kN·m
FCD, FYD = 0.3 / 1.4, 5.0 / 1.15


def _p(phi_t: float, phi_comp: float = 10.0):
    return replace(_par(0.032), comprimida_fixa_d=True, phi_estribo=phi_t, phi_comprimida_d=phi_comp)


def _negativo(mk: float, par):
    # com a mesa de 102,75 × 12 cm do RELGER (tracionada: só entra nos 4 % de Ac da 17.3.5.2.4)
    return dm._escolha_direta(0.15, 0.50, par.d_linha, -1.4 * mk * TF_CM, par, 1.0275, 0.12, par.crit, 0.45)


def _do_vao(mk: float, phi_t: float):
    par = _p(phi_t)
    return dm.comprimida_na_conta_do_vao(0.15, 0.50, par.d_linha, -1.4 * mk * TF_CM, par, None, None, par.crit, 0.45)


def _a_mao(mk: float, d_l: float, d_comp: float, xd: float) -> tuple[float, float]:
    d = 50.0 - d_l
    rc = 0.68 * 15.0 * FCD * xd * d
    comp = (1.4 * mk - rc * (d - 0.4 * xd * d)) / ((d - d_comp) * FYD)
    return rc / FYD + comp, comp


def test_negativo_fica_com_4_barras_como_o_tqs():
    as_, comp = _a_mao(2033.9, 12.38, 4.13, 0.45)
    assert (as_, comp) == (pytest.approx(20.23, abs=0.01), pytest.approx(11.717, abs=0.01))
    r, barras = _negativo(2033.9, _p(6.3))
    assert barras == (4, 25.0)
    assert (r.as_adotada, r.as_comp) == (pytest.approx(as_, abs=0.02), pytest.approx(comp, abs=0.02))
    assert (r.as_adotada, r.as_comp) == (pytest.approx(20.20, abs=0.05), pytest.approx(11.72, abs=0.05))      # TQS
    # sem a bitola própria da comprimida (0), o d′ da seção (ø16: 4,43) pede 5 ø25
    assert _negativo(2033.9, _p(6.3, 0.0))[1] == (5, 25.0)


@pytest.mark.parametrize("mk, phi_t, asl_tqs", [
    # 7 ou mais ø25 em 15 cm (uma por camada) passam de 6 camadas: vale a As′ da conta com 5 ou 6 ø25
    (2783.5, 8.0, 24.66), (3042.6, 8.0, 24.35), (2947.8, 8.0, 23.36), (2812.4, 8.0, 24.99), (2751.9, 8.0, 24.31),
    (3039.8, 8.0, 24.32), (2956.9, 8.0, 23.46), (2802.1, 8.0, 24.88),
    # 4 % de Ac passados ou não, o TQS segue
    (2080.8, 6.3, 14.24), (2033.9, 6.3, 11.72), (2066.7, 6.3, 14.09), (2035.9, 6.3, 11.74),
    (1586.4, 6.3, 5.91), (1551.5, 6.3, 5.60), (1547.6, 6.3, 5.56), (1529.0, 6.3, 5.40),
    (1453.9, 6.3, 5.13), (1362.6, 6.3, 4.30), (1311.9, 6.3, 3.84), (1410.7, 6.3, 4.74), (1135.0, 6.3, 0.73)])
def test_conta_do_vao_na_segunda_casa_do_reldtfps(mk, phi_t, asl_tqs):
    assert _do_vao(mk, phi_t) == pytest.approx(asl_tqs, abs=0.03)


def test_seis_camadas_a_mao():
    # 6 ø25: CG = 3 + 0,6 + 1,25 + 2,5·5 = 17,35; d″ = 3 + 0,8 + 0,5 = 4,3; As 32,02 pede 7 ø25 (34,4): 7 camadas, para
    as_, comp = _a_mao(2783.5, 17.35, 4.3, 0.448)
    assert as_ == pytest.approx(32.02, abs=0.01) and 6 * math.pi * 6.25 / 4.0 < 0.97 * as_
    assert _do_vao(2783.5, 8.0) == pytest.approx(comp, abs=0.02)


def test_criterio_chega_aos_parametros():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_d_comprimida_bitola", (), Edificio("E").norma).valor == 10.0
