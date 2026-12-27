"""D-3122 (VI.11h5): tirante do bloco de duas estacas com o pilar fora do centro, pelo MBT do TQS.

Oráculo: BLOCO.LST do TQS V26 da OBRA-8 (só leitura), bloco 170 × 70 × 70, 2 estacas ø40 a 100 cm, pilar 50 × 25 encostado num
lado: fck 400 kgf/cm² (TensLimP 204), FEq 249,3 tf (N 108,9 e momento total 69,1 tf·m), z 53,9 cm, Prin.X 33,5 cm². À mão, com o pilar no centro das estacas:
c = 50 − 50/4 = 37,5; Rd = 1,4 · 249,3/2 = 174,5 tf; As = 1,2 · 174,5 · 37,5/53,9/4,348 = 33,5. A mesma conta fecha nos 29 blocos de
duas estacas da listagem (até 0,1 cm²), 20 deles com o pilar fora do centro.
"""
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import rigido_6gl

TF = 9.80665
FYD_TQS = (5000 / 1.15 * TF / 100) / (500 / 1.15)                      # fyk 5000 kgf/cm² × 500 MPa (D-2365)


def _bloco(ex):
    return Bloco("B", ((-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)), 0.70,
                 (Estaca("E1", -0.5, 0.0, 0.40), Estaca("E2", 0.5, 0.0, 0.40)),
                 (PilarNoBloco("P", ex, 0.0, retangulo(0.50, 0.25)),), embutimento=0.05, fck=40.0)


def _elu(bloco, n_tf, m_tf):
    """N do pilar e momento total em relação ao centro das estacas (o da excentricidade incluído), ×1,4."""
    p = bloco.pilares[0]
    e = Esforcos(N=1.4 * n_tf * TF, My=1.4 * (m_tf - n_tf * p.x) * TF)
    return Combinacao("ELU", ELU, (), Carregamento("ELU", {"P": e}, com_peso_proprio=True, fator_peso_proprio=1.4), False)


@pytest.mark.parametrize("ex, m", [(0.35, 69.13), (-0.35, -69.13), (0.0, 69.13)])
def test_pilar_fora_do_centro_como_o_tqs(ex, m):
    b = _bloco(ex)
    (fx,) = [f for f in mb.faixas(b, [_elu(b, 108.93, m)], 1.2, 0.9, 0.6, excentrico=True) if f.direcao == "x"]
    assert fx.as_cm2 == pytest.approx(33.5 * FYD_TQS, rel=0.01)


def test_transporte_dos_esforcos_guarda_as_reacoes():
    b = _bloco(0.35)
    carga = Carregamento("c", {"P": Esforcos(N=1000.0, Vx=80.0, Vy=-30.0, Mx=20.0, My=-55.0, T=4.0)}, com_peso_proprio=True)
    b2 = replace(b, estacas=(Estaca("E1", -0.5, -0.3, 0.4), Estaca("E2", 0.5, -0.3, 0.4), Estaca("E3", 0.5, 0.3, 0.4),
                             Estaca("E4", -0.5, 0.3, 0.4)), pilares=(replace(b.pilares[0], y=0.12),))
    bc, cc = mb.centrado(b2, carga)
    assert (bc.pilares[0].x, bc.pilares[0].y) == pytest.approx((0.0, 0.0), abs=1e-12)
    for r, s in zip(rigido_6gl(b2, carga).estacas, rigido_6gl(bc, cc).estacas):
        assert s.normal == pytest.approx(r.normal, rel=1e-9)
    # à mão, 4 estacas: N/4 ± My·x/Σx² ± Mx·y/Σy², com My = −55 + 1000·0,35 + 80·0,65 (do topo à cabeça das estacas)
    w = sum(r.normal for r in rigido_6gl(b2, carga).estacas) - 1000.0
    m_y, m_x = -55 + 1000 * 0.35 + 80 * 0.65, 20.0 - 1000 * 0.12 + 30 * 0.65
    r3 = next(r.normal for r in rigido_6gl(b2, carga).estacas if r.id == "E3")
    assert r3 == pytest.approx((1000 + w) / 4 + m_y * 0.5 / 1.0 - m_x * 0.3 / 0.36, rel=1e-6)


def test_a_posicao_real_do_pilar_fica_como_piso():
    """A estaca longe do pilar é a mais carregada: R = 1,4·(N/2 + M/d) no braço real 0,5 + 0,35 − 0,125 = 0,725 m."""
    b = _bloco(-0.35)
    (fx,) = [f for f in mb.faixas(b, [_elu(b, 60.0, 20.0)], 1.2, 0.9, 0.6, excentrico=True) if f.direcao == "x"]
    b0 = _bloco(0.0)
    (f0,) = [f for f in mb.faixas(b0, [_elu(b0, 60.0, 20.0)], 1.2, 0.9, 0.6) if f.direcao == "x"]
    assert fx.as_cm2 == pytest.approx(f0.as_cm2 * 0.725 / 0.375, rel=1e-9)


def test_sem_o_criterio_o_pilar_fora_do_centro_segue_na_trelica():
    b = _bloco(0.35)
    assert mb.faixas(b, [_elu(b, 108.93, 69.13)], 1.2, 0.9, 0.6) is None
