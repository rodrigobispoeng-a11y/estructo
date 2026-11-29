"""P.6g1: arranjo da escada lisa (`aplicacoes.escada_lisa`), armação de partida por arranjo (D-266, D-352).

Oráculo: a escada E1 do edifício-modelo conferida à mão.
- Geometria: piso 28 cm, espelho 18 cm, 16 espelhos (2,88 m), 15 pisos → vão em projeção L = 4,20 m;
  1/cos α = √(1 + (18/28)²) = √1,413265 = 1,188808. Laje h = 12 cm, largura 1,20 m, c = 2,5 cm (CAA II, laje).
- Gancho a 90°: h − 2c = 12 − 5 = 7 cm.
- N1 ø 8 C/15: n = ⌊(120 − 5)/15⌋ + 1 = 7 + 1 = 8; reto = (420 − 5) × 1,188808 = 493,36 cm; C = ⌈493,4 + 2 × 7⌉
  = ⌈507,4⌉ = 508.
- N2 ø 8 C/15, nas duas pontas: n = 2 × 8 = 16; reto = 0,25 × 420 × 1,188808 = 124,82 cm; C = ⌈124,8 + 14⌉ = 139.
- N3 ø 6.3 C/20: C = 120 − 5 = 115; n = (⌊4,934/0,20⌋ + 1) + 2 × (⌊1,248/0,20⌋ + 1) = 25 + 2 × 7 = 39.
- Distribuição mínima (NBR 6118, 20.1): ø 6.3 C/20 = 0,312/0,20 = 1,56 cm²/m ≥ máx(0,2 × 0,503/0,15 = 0,67;
  0,9) cm²/m.
"""
import math

import pytest

from estructo.aplicacoes import escada_lisa as el


def _e1():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    esc = next(s for p in e.pavimentos for s in p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    esc.espessura = 0.12
    return esc


def test_arranjo_da_e1():
    arm = el.armar(_e1(), 0.025)
    assert arm.vao == pytest.approx(4.20) and arm.um_sobre_cos == pytest.approx(1.188808, abs=1e-6)
    n1, n2, n3 = arm.pecas
    assert (n1.marca, n1.bitola, n1.quantidade, n1.gancho_cm, n1.comprimento_cm) == (1, 8.0, 8, 7.0, 508)
    assert n1.reto_cm == pytest.approx(493.4, abs=0.05)
    assert (n2.marca, n2.quantidade, n2.comprimento_cm) == (2, 16, 139)
    assert (n3.marca, n3.bitola, n3.quantidade, n3.comprimento_cm, n3.gancho_cm) == (3, 6.3, 39, 115, 0.0)


def test_distribuicao_minima():
    arm = el.armar(_e1(), 0.025)
    n1, n3 = arm.peca("inferior"), arm.peca("distribuicao")
    area = lambda phi: math.pi * (phi / 10) ** 2 / 4        # cm²
    as_princ, as_dist = area(n1.bitola) / n1.espacamento, area(n3.bitola) / n3.espacamento
    assert as_dist >= max(0.2 * as_princ, 0.9) and n3.espacamento <= 0.33


def test_fora_do_arranjo():
    from dataclasses import replace
    e1 = _e1()
    with pytest.raises(el.ForaDoArranjo):
        el.armar(replace(e1, tipo="Plissada"), 0.025)
    with pytest.raises(el.ForaDoArranjo):
        el.armar(e1, 0.07)                    # 2c > h
