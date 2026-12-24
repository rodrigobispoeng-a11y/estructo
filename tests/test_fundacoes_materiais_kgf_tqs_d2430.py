"""D-2430 (VI.11c2v): fck e fyk do cálculo de blocos e sapatas lidos em kgf/cm² como o TQS («fck= 300 kgf/cm2» no
BLOCO.LST; CA-50 = 5000 kgf/cm²), a mesma conversão das vigas (D-2429): 29,42 e 490,3 MPa.

Oráculo dos blocos: BLOCO.LST do TQS V26.8.42 da obra-padrão, o mesmo do `test_blocos_mbt_tqs_d2365` (B1: 4 estacas
a 90 cm, 150 × 150 × 60, pilar 30 × 60, FEq 182,5 tf, Prin.X = 14,7 cm²). Conta à mão em x com fyd = 5000/1,15 =
4347,8 kgf/cm² (as unidades do TQS: tf e kgf/cm²):
Rd = 1,4 × 182,5 / 4 = 63,875 tf; c = 45 − 30/4 = 37,5 cm; z = 0,9 × (60 − 5 − 10,1/2) = 44,955 cm;
As = 1,2 × 63,875 × 37,5 / 44,955 / 4,3478 = 14,71 cm² (TQS 14,7). Com fyk = 500 MPa o Estructo dava 14,71 × 0,9807
= 14,43 (1,9 % abaixo, a diferença que o teste da D-2365 descontava).

Oráculo das sapatas: o «Limite» da compressão diagonal do DIMSAP.LST do TQS (todas as sapatas da obra-padrão, fck 300
kgf/cm²): 50,91 kgf/cm² = 0,27·αv2·fcd (NBR 6118:2023, 17.4.2.2), αv2 = 1 − 30/250 = 0,88, fcd = 300/1,4 = 214,29
kgf/cm² → 0,27 × 0,88 × 214,29 = 50,91 kgf/cm² = 4,9927 MPa, isto é, fcd = 21,014 MPa = 29,42/1,4 (com 30 MPa seriam
21,43 MPa e 51,92 kgf/cm²).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo import criterios as cr
from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos import processamento as bp
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import processamento as psp
from tests.test_blocos_mbt_tqs_d2365 import _b1, _elu

KGF_CM2 = 0.0980665          # MPa


def test_bloco_do_calculo_da_o_prin_do_tqs():
    calc = bp.contrato_do_calculo(_b1())
    assert (calc.fck, calc.fyk) == (pytest.approx(29.41995), pytest.approx(490.3325))
    fx = mb.faixas(calc, [_elu(calc, 182.5)], 1.2, 0.9, 0.5)
    ax = {f.posicao: f.as_cm2 for f in fx if f.direcao == "x"}
    assert ax[0.45] == pytest.approx(14.71, rel=0.005)       # TQS 14,7 (1 casa)


def test_materiais_da_sapata_dao_o_limite_da_compressao_diagonal_do_dimsap():
    ed = SimpleNamespace(fck_fundacoes=30.0, caa="II", norma="NBR 6118:2023", controle_rigoroso=False)
    s = SimpleNamespace(fck=None, fyk=None, cobrimento=0.05)
    mat, _cob = sk.materiais(ed, s, kgf_tqs=True)
    assert (mat.fck, mat.fyk) == (pytest.approx(29.41995), pytest.approx(490.3325))
    fcd = 300.0 / 1.4 * KGF_CM2                               # MPa
    assert mat.fck / 1.4 == pytest.approx(fcd, rel=1e-9)
    assert 0.27 * (1 - 30.0 / 250.0) * fcd / KGF_CM2 == pytest.approx(50.91, abs=0.005)
    nominal, _ = sk.materiais(ed, s)
    assert (nominal.fck, nominal.fyk) == (30.0, 500.0)


def test_criterio_ligado_por_padrao_nas_escolhas_da_sapata():
    d = cr.POR_CHAVE["fundacoes_materiais_kgf_tqs"]
    assert d.tipo == "sim/não" and d.padrao is True
    ed = SimpleNamespace(id="E", norma="NBR 6118:2023")
    assert psp.escolhas_tqs(SimpleNamespace(criterios=()), ed) == (True, True, True, True, True)   # + D-2439 e D-2499
    assert sk.kgf_tqs((True, True, True)) and not sk.kgf_tqs((True, True))
