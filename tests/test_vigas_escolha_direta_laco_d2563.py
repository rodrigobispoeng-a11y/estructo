"""D-2563 (VI.11d2r): no negativo, cada passada escolhe a linha da tabela de arranjos com a As do CG do arranjo da passada
ANTERIOR, e só avança na tabela.

Oráculo: RELDTFNG.LST do TQS (EST-OP-TRANS-16), passo a passo, C30 e CA-50 em kgf/cm² (D-2429), c = 3, estribo ø5,
tolerância de 3 %, x/d ≤ 0,45 com armadura dupla e As′ no d′ fixo (4,3 cm). CG dos arranjos em 15 cm (D-2424, ø16 duas por
camada e ø20 uma): 3 ø20 (4,5 + 8,5 + 12,5)/3 = 8,5; 4 ø20 10,5; 5 ø16 (2·4,3 + 2·7,9 + 11,5)/5 = 7,18.
1) Piso 2 V9 no P20, 15 × 40, Mk 866,8 tf·cm: As 9,49 (d′ 4,6) → 3 ø20 (9,42 ≥ 0,97·9,49 = 9,21); As 10,59 (d′ 8,5), 0,97·As =
   10,27 → 5 ø16 (10,05) não cobre, 4 ø20 (12,57) cobre; As 11,30 (d′ 10,5), As′ 4,66: fica 4 ø20. Com o CG DELE, 5 ø16
   pediria ~10,2 e cobriria (0,97·10,2 = 9,9 < 10,05): era a escolha da D-2490.
2) Tipo 1 V4 no P11, 15 × 50, Mk 1103,7 tf·cm: As 9,37 → 3 ø20; As(8,5) ≈ 10,35, 0,97·As ≈ 10,04 ≤ 10,05 → 5 ø16; As 10,07
   (d′ 7,2), As′ 0,42: fica 5 ø16 (não volta).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm

TF_CM = 0.0980665                      # kN·m


def _escolha(h: float, mk: float, phi: float = 0.0):
    par = dm.ParametrosViga(fck=30.0 * 0.980665, fyk=500.0 * 0.980665, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    par = replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                  tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.03, cg_minimo_d=0.01, escolha_direta_d=True,
                  comprimida_fixa_d=True, bitola_d=phi)
    r, barras = dm._escolha_direta(0.15, h, par.d_linha, -1.4 * mk * TF_CM, par, None, None, par.crit, 0.45)
    return barras, r.as_adotada, r.as_comp


@pytest.mark.parametrize("h, mk, barras, as_tqs, as_comp", [
    (0.40, 866.8, (4, 20.0), 11.30, 4.66),          # Piso 2 V9, direita do vão 1
    (0.40, 850.8, (4, 20.0), 11.10, 4.45),          # Tipo 2 V9, esquerda do vão 2
    (0.50, 1103.7, (5, 16.0), 10.07, 0.42),         # Tipo 1 V4, direita do vão 2
    (0.50, 1107.9, (4, 20.0), 10.83, 1.93),         # Tipo 3 V7, esquerda do vão 1
])
def test_barras_e_armadura_do_reldtfng(h, mk, barras, as_tqs, as_comp):
    achadas, as_, comp = _escolha(h, mk)
    assert achadas == barras
    assert as_ == pytest.approx(as_tqs, rel=0.005)
    assert comp == pytest.approx(as_comp, abs=0.05)


def test_com_a_bitola_do_apoio_o_numero_de_barras_segue_o_mesmo_laco():
    """Piso 2 V9 com ø20 imposta: 3 → 4 barras, como no RELDTFNG."""
    assert _escolha(0.40, 866.8, 20.0)[0] == (4, 20.0)
