"""D-2430 (VI.11c2v): o As de flexão das lajes com fck e fyk de classe lidos em kgf/cm² como o TQS (C30 = 300 kgf/cm²
= 29,42 MPa; CA-50 = 5000 kgf/cm² = 490,3 MPa), a mesma conversão das vigas (D-2429).

Oráculo: contas à mão abaixo (NBR 6118:2023, 17.2.2, seção retangular de 1 m, λ = 0,8, αc = 0,85), conferidas com o As
que o TQS grava na faixa FAP de uma laje maciça (Mk = 1,797 tf·m/m, γf·γn = 1,61, d = 13,5 cm: As = 5,165 cm²/m).

- Md = 1,797 × 1,61 × 9,80665 = 28,3723 kN·m/m = 2837,23 kN·cm/m;
- com a conversão: fcd = 29,41995 / 1,4 = 21,01425 MPa = 2,101425 kN/cm²; fyd = 490,3325 / 1,15 = 426,376 MPa;
  0,68 × 2,101425 × 100 × x × (13,5 − 0,4 x) = 2837,23 → 0,4 x² − 13,5 x + 19,8551 = 0 → x = 1,5411 cm;
  z = 13,5 − 0,4 × 1,5411 = 12,8836 cm; As = 2837,23 / (12,8836 × 42,6376) = 5,165 cm²/m (o TQS grava 5,165);
- com os valores da classe (30 e 500): 0,4 x² − 13,5 x + 19,4712 = 0 → x = 1,5099; z = 12,8961;
  As = 2837,23 / (12,8961 × 43,4783) = 5,060 cm²/m (2,0 % abaixo do TQS).
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.lajes import dimensionamento as dm
from estructo.normas import materiais_6118 as pm6118

MD = 1.797 * 1.61 * 9.80665          # kN·m/m


def test_classes_convertidas_como_o_tqs():
    assert pm6118.fck_kgf_tqs(30.0) == pytest.approx(29.41995, abs=1e-6)
    assert pm6118.fyk_kgf_tqs(500.0) == pytest.approx(490.3325, abs=1e-6)
    assert pm6118.fyk_kgf_tqs(600.0) == pytest.approx(588.399, abs=1e-6)
    assert pm6118.fck_kgf_tqs(27.5) == 27.5          # fora de classe inteira: fica


def test_as_flexao_da_laje_como_a_faixa_do_tqs():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, materiais_kgf_tqs=True)
    assert dm.as_flexao(MD, 0.17, 0.135, par.fck_flexao, par.fyk_flexao) == pytest.approx(5.165, abs=0.001)
    sem = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    assert (sem.fck_flexao, sem.fyk_flexao) == (30.0, 500.0)
    assert dm.as_flexao(MD, 0.17, 0.135, sem.fck_flexao, sem.fyk_flexao) == pytest.approx(5.060, abs=0.001)


def test_camada_usa_o_fck_da_flexao():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, materiais_kgf_tqs=True)
    c = dm._camada(dm.PRINCIPAL, "x", dm.INFERIOR, MD, 0.17, 0.135, 0.0, "", 0.20, 21.0, par)
    assert c.as_necessaria == pytest.approx(5.165, abs=0.001)


def test_criterio_ligado_por_padrao():
    d = cr.POR_CHAVE["lajes_materiais_kgf_tqs"]
    assert d.tipo == "sim/não" and d.padrao is True
