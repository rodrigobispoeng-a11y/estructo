"""D-2429 (VI.11c2u): resistências do cálculo das vigas como o TQS, que lê «fck=300.kgF/cm2» e o CA-50 como 5000 kgf/cm²
e os converte com g = 9,80665: fck = 29,42 MPa, fyk = fywk = 490,3 MPa. Oráculo: contas à mão abaixo (NBR 6118:2023,
17.2.2 e 17.4.2.2, modelo I), conferidas com o RELGER do TQS V25 da EST-OP-GEOMETRIA (Tipo V6 vão 1, 2º trecho:
bw 15, h 50, Vsd 9,88 tf, Asw[C] 2,2 cm²/m; o Estructo dava 2,0).

Cortante (bw = 15 cm, d = 45,7 cm, Vsd = 96,9 kN):
- fck = 30 × 0,980665 = 29,41995 MPa; fctm = 0,3 × 29,41995^(2/3) = 0,3 × 9,5310 = 2,8593 MPa;
  fctd = 0,7 × 2,8593 / 1,4 = 1,42965 MPa; Vc0 = 0,6 × 0,142965 × 15 × 45,7 = 58,80 kN;
- fywd = 500 × 0,980665 / 1,15 = 426,376 MPa; Asw/s = (96,9 − 58,80) / (0,9 × 45,7 × 42,6376) = 0,021726 cm²/cm
  = 2,173 cm²/m (o RELGER lista 2,2);
- sem a conversão: Vc0 = 0,6 × 0,144823 × 685,5 = 59,566 kN; Asw/s = 37,334 / (0,9 × 45,7 × 43,4783) = 2,088 cm²/m.
- VRd2 = 0,27 × (1 − 29,42/250) × 2,10143 × 15 × 45,7 = 343,2 kN (RELGER: 34,90 tf = 342,2 kN; com fck 30, 349,0).

Flexão (bw = 15 cm, d = 45 cm, Md = 100 kN·m, λ = 0,8, αc = 0,85):
- fcd = 2,10143 kN/cm²: 10000 = 0,68 × 2,10143 × 15 × x × (45 − 0,4 x) → 0,4 x² − 45 x + 466,535 = 0 →
  x = (45 − √1278,544)/0,8 = 11,554 cm; z = 45 − 0,4 × 11,554 = 40,378 cm;
  As = 10000 / (40,378 × 42,6376) = 5,808 cm²;
- sem a conversão: 0,4 x² − 45 x + 457,52 = 0 → x = 11,302; z = 40,479; As = 10000 / (40,479 × 43,4783) = 5,682 cm²
  (o TQS 2,2 % acima, a mediana do RELGER na geometria era 1,7 %).
"""
from __future__ import annotations

import pytest

from estructo.vigas import cortante as ct
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx


def test_materiais_do_calculo_convertem_os_valores_da_classe():
    par = dm.materiais_do_calculo(dm.ParametrosViga(fck=30.0, materiais_kgf_tqs=True))
    assert par.fck == pytest.approx(29.41995, abs=1e-5)
    assert par.fyk == pytest.approx(490.3325, abs=1e-4)
    assert par.fywk == pytest.approx(490.3325, abs=1e-4)
    assert par.materiais_kgf_tqs is False
    torto = dm.materiais_do_calculo(dm.ParametrosViga(fck=27.5))     # valor que não é de classe: fica
    assert torto.fck == 27.5


def test_cortante_como_o_relger():
    par = dm.materiais_do_calculo(dm.ParametrosViga(fck=30.0, materiais_kgf_tqs=True))
    r = ct.dimensionar(15.0, 45.7, fx.concreto(par.fck), 96.9, fywk=par.fywk)
    assert r.vc0 == pytest.approx(58.80, abs=0.01)
    assert r.asw_calc * 100 == pytest.approx(2.173, abs=0.002)
    assert r.vrd2 == pytest.approx(343.2, abs=0.1)
    r0 = ct.dimensionar(15.0, 45.7, fx.concreto(30.0), 96.9, fywk=500.0)
    assert r0.asw_calc * 100 == pytest.approx(2.088, abs=0.002)


def test_flexao_como_o_relger():
    par = dm.materiais_do_calculo(dm.ParametrosViga(fck=30.0, materiais_kgf_tqs=True))
    r = fx.dimensionar_md(0.15, 0.50, 0.05, par.fck, 100.0, par.fyk)
    assert r.as_calc == pytest.approx(5.808, abs=0.003)
    r0 = fx.dimensionar_md(0.15, 0.50, 0.05, 30.0, 100.0, 500.0)
    assert r0.as_calc == pytest.approx(5.682, abs=0.003)
