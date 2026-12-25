"""D-2431 nas sapatas: com o CA-50 lido em kgf/cm² (490,3 MPa, D-2430), o η1 (9.3.2.1), o pino e a perna do gancho (Tabela 9.1)
saem pela categoria do aço. Sem isso, a ancoragem e o arranque de toda sapata calculada pelo processamento saíam «NÃO VERIFICADO».

Conta à mão, Ø20 vertical (boa aderência), fck = 29,42 MPa, fyk = 490,33 MPa:
fctd = 0,7·0,3·29,42^(2/3)/1,4 = 0,15 × 9,530 = 1,4295 MPa; fbd = 2,25 × 1,4295 = 3,216 MPa (9.3.2.1);
fyd = 490,33/1,15 = 426,4 MPa; ℓb = (20/4) × 426,4/3,216 = 663 mm (9.4.2.4).
Tabela 9.1, CA-50, Ø20: D = 8Ø = 160 mm; perna a 90° = 8Ø + D/2 + Ø = 160 + 80 + 20 = 260 mm (9.4.2.3).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.fundacoes.sapatas.sapatacalc import detalhamento as dt
from estructo.fundacoes.sapatas.sapatacalc import rules
from estructo.normas.materiais_6118 import fck_kgf_tqs, fyk_kgf_tqs


def _mat(fck, fyk):
    return SimpleNamespace(fck=fck, fyk=fyk, gamma_c=1.4, gamma_s=1.15, fyd=fyk / 1.15 * 1000)


def test_arranque_com_ca50_em_kgf():
    r = dt.arranque(20.0, 0.70, _mat(fck_kgf_tqs(30.0), fyk_kgf_tqs(500.0)))
    assert r["fbd"] == pytest.approx(3.216, abs=0.002)
    assert r["lb_nec"] == pytest.approx(0.663, abs=0.001)
    assert r["ok"] and not dt.arranque(20.0, 0.65, _mat(fck_kgf_tqs(30.0), fyk_kgf_tqs(500.0)))["ok"]


def test_gancho_pela_categoria():
    fyk = fyk_kgf_tqs(500.0)
    assert rules.pino_gancho(20.0, fyk) == pytest.approx(0.160)
    assert rules.perna_minima_gancho(20.0, fyk) == pytest.approx(0.260)
    assert rules.eta1(fyk_kgf_tqs(250.0)) == 1.0 and rules.barra_lisa(fyk_kgf_tqs(250.0))


def test_aco_fora_das_categorias_segue_sem_verificar():
    assert rules.eta1(435.0) is None and dt.arranque(20.0, 0.7, _mat(30.0, 435.0)) is None
