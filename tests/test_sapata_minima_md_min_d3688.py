"""D-3688 e D-3689 (26/12/2026): a armadura mínima da sapata pelo momento mínimo da seção S1 (NBR 6118:2023, 17.3.5.2.1), com
piso de 0,15 %, e a largura da plataforma em y nas duas seções S1, como o DIMSAP.LST do TQS (EST-OP-CAR, sapatas em C40; a
listagem fica fora do repositório).

Oráculo do Md,mín, à mão, na seção trapezoidal de base b, topo c, rodapé de 25 cm e altura de 90 cm: retângulo b × 25 mais
trapézio (b; c; 65). S1 em x, b = 280 e c = 90 cm: A = 7000 + 12025 = 19025 cm², yc = (7000·12,5 + 12025·51,94)/19025 = 37,43 cm,
I = 11.108.500 cm⁴, W0 = 296.780 cm³; fctk,sup = 1,3·0,3·40^(2/3) = 4,561 MPa; 0,8·W0·fctk,sup = 1083 kN·m (listado: 108,30 tf·m).
"""
import copy
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.fundacoes.sapatas import processamento as psp
from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc import project as pj


def _perfil(b, c, h=0.90, h0=0.25):
    u = np.array([-b / 2, -c / 2, c / 2, b / 2])
    v = np.linspace(-b / 2, b / 2, 4001)
    return v, np.interp(v, u, [h0, h, h, h0])


# (base, plataforma, Mdmin listado): S1 em x com a plataforma em y; em y, o TQS também usa a plataforma em y (D-3689)
@pytest.mark.parametrize("b, c, listado", [
    (2.80, 0.90, 108.30), (2.15, 0.90, 87.55), (2.20, 0.30, 74.52), (2.70, 0.30, 89.35), (2.60, 0.70, 97.40),
    (2.20, 0.70, 84.93), (2.50, 0.60, 91.84), (2.40, 0.60, 88.77), (2.30, 0.40, 80.43), (2.60, 0.30, 86.39)])
def test_md_min_da_listagem(b, c, listado):
    assert dz.momento_minimo_da_secao(*_perfil(b, c), 40.0) == pytest.approx(10 * listado, abs=0.2)


def test_md_min_da_secao_retangular():
    """b·h²/6: 1,00 × 0,60 m, C25: 0,8·0,06·1,3·0,3·25^(2/3)·1000 = 160,06 kN·m."""
    u, t = np.linspace(0, 1, 11), np.full(11, 0.6)
    assert dz.momento_minimo_da_secao(u, t, 25.0) == pytest.approx(0.8 * 0.06 * 1.3 * 0.3 * 25 ** (2 / 3) * 1000)


def _malhas(**opcoes):
    p = pj.example("Trapezoidal")
    p["footing"]["depth"] = None
    p["settlement"] = p["bearing"] = None
    p["footing"].update(opcoes)
    r = next(r for r in an.analyze(copy.deepcopy(p))["results"] if r["nature"] == "De cálculo")
    return p, r["design"]["armaduras"]


def test_no_motor_a_minima_nao_mexe_na_armadura_calculada():
    p, antes = _malhas()
    fck = float(p["materials"]["fck"])
    _, depois = _malhas(minima_md_min_fck=fck)
    for k in ("inferior_x", "inferior_y"):
        assert depois[k]["calc"] == pytest.approx(antes[k]["calc"], rel=1e-12)
        assert depois[k]["req"] >= depois[k]["minimo"] - 1e-9
    # a mínima cresce com o fctk,sup da classe até passar do piso de 0,15 %
    _, alta = _malhas(minima_md_min_fck=90.0)
    assert alta["inferior_x"]["minimo"] > depois["inferior_x"]["minimo"]


def test_plataforma_y_so_muda_as_barras_em_y():
    _, a = _malhas()
    _, b = _malhas(plataforma_y_nas_duas=True)
    assert b["inferior_x"]["calc"] == a["inferior_x"]["calc"]


def test_criterios_ligados_por_padrao():
    from estructo.criterios import POR_CHAVE
    ed = SimpleNamespace(id="E", norma="NBR 6118:2023")
    assert POR_CHAVE["sapatas_minima_md_min"].padrao is True and POR_CHAVE["sapatas_plataforma_y_nas_duas_tqs"].padrao is True
    assert psp.escolhas_tqs(SimpleNamespace(criterios=()), ed)[5:7] == (True, True)
