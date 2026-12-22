"""D-2495 (VI.11c3h): no positivo o CAD/Vigas do TQS também calcula com d′ = máx(CG; c + máx(φt; 6 mm) + 1,0 cm).

O RELDTFPS dá, por vão, M,max (tf·cm), As e x. Casos da obra-padrão (Piso 2, b × h = 15 × 50 cm, C30 e CA-50 em kgf/cm²,
D-2429), T com a linha neutra na mesa, conta à mão da NBR 6118:2023, 17.2.2 (kN, cm):
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348; K = 0,68·bf·fcd; K·x·(d − 0,4·x) = Md; As = K·x/fyd
V5, vão 5: M = 242,1 tf·cm, bf = 90, 3 ø10 (CG 4,0); RELDTFPS As = 1,73 e x = 0,57:
    d = 45,4: x = 0,572 → As = 1,726 (= TQS);  d = 46,0: x = 0,565 → As = 1,703 (≠)
V8, vão 1: M = 311,0 tf·cm, bf = 87,8; RELDTFPS As = 2,22: d = 45,4 → 2,223; d = 46,0 → 2,194 (≠)
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm

FCD, FYD = 29.42 / 1.4 / 10.0, 490.3 / 1.15 / 10.0


def _as_a_mao(m_tfcm: float, bf: float, d: float) -> float:
    k, md = 0.68 * bf * FCD, m_tfcm * 1.4 * 9.80665 / 100.0 * 100.0
    x = (k * d - math.sqrt((k * d) ** 2 - 1.6 * k * md)) / (0.8 * k)
    return k * x / FYD


def _par(positivo: bool = True):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=10.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.032, cg_minimo_d=0.010,
                   cg_minimo_positivo_d=positivo)


def _positivo(m_tfcm: float, bf: float, par, dl: float = 0.04):
    return dm._flexao_pelo_arranjo(0.15, 0.50, dl, m_tfcm * 9.80665 / 100.0 * 1.4, par, bf / 100.0, 0.05,
                                   par.crit, None)


CASOS = ((242.1, 90.0, 1.73), (311.0, 87.8, 2.22))


@pytest.mark.parametrize("m, bf, as_tqs", CASOS)
def test_contas_a_mao(m, bf, as_tqs):
    assert _as_a_mao(m, bf, 45.4) == pytest.approx(as_tqs, abs=0.0051)
    assert _as_a_mao(m, bf, 46.0) < as_tqs - 0.02


@pytest.mark.parametrize("m, bf, as_tqs", CASOS)
def test_positivo_com_o_piso(m, bf, as_tqs):
    r = _positivo(m, bf, _par())
    assert r.d_linha == pytest.approx(4.6)
    assert r.as_adotada == pytest.approx(_as_a_mao(m, bf, 45.4), rel=1e-3)


def test_sem_o_criterio_fica_o_cg():
    r = _positivo(242.1, 90.0, _par(False))
    assert r.d_linha < 4.6
    assert r.as_adotada < _as_a_mao(242.1, 90.0, 45.4)


def test_cg_acima_do_piso_nao_muda():
    """Positivo que pede duas camadas: o CG passa de 4,6 e manda sozinho."""
    com, sem = _positivo(900.0, 90.0, _par()), _positivo(900.0, 90.0, _par(False))
    assert com.d_linha > 4.6
    assert com.as_adotada == pytest.approx(sem.as_adotada, rel=1e-9)


def test_criterio_ligado_por_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    assert next(c for c in CRITERIOS if c.chave == "vigas_d_cg_minimo_positivo").padrao is True
