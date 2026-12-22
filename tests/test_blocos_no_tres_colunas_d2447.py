"""D-2447: nó da biela a ap/3 do eixo do pilar na direção com três colunas de estacas (MBT do TQS, 6 estacas 3 × 2).

Oráculo: BLOCO.LST do TQS V26.8.42 (EST-OP-TRANS-16, 20/12/2026): 6 estacas ø40 a 120 cm, bloco 310 × 190 × 110, estaca 5 cm
no bloco, fck 300 kgf/cm², aço 50A, γn 1,2, COEFRED 0,90, peso próprio 16,2 tf (2,5 tf/m³ × 6,479 m³).

Conta à mão do B12 (tf, cm), pilar 60 × 40: Rd = 1,4·361,8/6 = 84,42. Em x: c = 120 − 60/3 = 100; As = 1,2·84,42·100/82,9/
4,348 = 28,1 (TQS 28,1; com ap/4, 29,5). Em y (duas filas): c = 60 − 40/4 = 50 → 14,05 (TQS 14,1). Ângulo da biela:
atan(82,9/√(100² + 50²)) = 36,6° (TQS 36,6; com ap/4, 35,5°).
"""
import pytest

from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.bielas import braco_tqs, recuo_no_tqs
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.normas import materiais_6118 as pm

TF = 9.80665
PP = 16.2
# nome: (pilar X, Y, FEq (tf), y, z (cm), Prin.X, Prin.Y (cm² por linha))
CASOS = {"B1": (0.40, 0.60, 410.7, 31.7, 80.3, 35.2, 14.8), "B3": (0.40, 0.60, 405.5, 31.2, 80.5, 34.6, 14.6),
         "B4": (0.40, 0.60, 351.0, 26.2, 82.7, 29.2, 12.3), "B8": (0.40, 0.60, 379.4, 28.8, 81.5, 32.0, 13.5),
         "B10": (0.60, 0.40, 367.8, 26.3, 82.7, 28.7, 14.3), "B11": (0.60, 0.40, 364.8, 26.0, 82.8, 28.4, 14.2),
         "B12": (0.60, 0.40, 361.8, 25.8, 82.9, 28.1, 14.1)}


def _bloco(a, b, xs=(-1.2, 0.0, 1.2), ys=(-0.6, 0.6)):
    est = tuple(Estaca(f"E{i}{j}", x, y, 0.40) for i, x in enumerate(xs) for j, y in enumerate(ys))
    mx, my = max(xs) + 0.35, max(ys) + 0.35
    return Bloco("B", ((-mx, -my), (mx, -my), (mx, my), (-mx, my)), 1.10, est,
                 (PilarNoBloco("P", 0.0, 0.0, retangulo(a, b)),), embutimento=0.05, cobrimento=0.03,
                 fck=pm.fck_kgf_tqs(30.0), fyk=pm.fyk_kgf_tqs(500.0), gama=PP * TF / (4 * mx * my * 1.10))


@pytest.mark.parametrize("nome", CASOS)
def test_seis_estacas_como_o_bloco_lst(nome):
    a, b, feq, y, z, ax, ay = CASOS[nome]
    bl = _bloco(a, b)
    nd = Carregamento("ELU", {"P": Esforcos(N=1.68 * (feq - PP) * TF)}, com_peso_proprio=False)
    x, braco = braco_tqs(bl, nd, 1.025, 0.9, 0.85)
    assert (100 * x, 100 * braco) == (pytest.approx(y, abs=0.2), pytest.approx(z, abs=0.15))
    car = Carregamento("ELU", {"P": Esforcos(N=1.4 * (feq - PP) * TF)}, com_peso_proprio=True, fator_peso_proprio=1.4)
    fx = mb.faixas(bl, [Combinacao("ELU", ELU, (), car, False)], 1.2, 0.9, 1.025, 0.85)
    assert len(fx) == 5                                     # 2 linhas em x e 3 em y
    for f in fx:
        assert f.as_cm2 == pytest.approx(ax if f.direcao == "x" else ay, rel=0.006)


def test_dominio_do_terco():
    assert recuo_no_tqs(_bloco(0.6, 0.4)) == (1 / 3, 0.25)
    assert recuo_no_tqs(_bloco(0.6, 0.4, ys=(-1.2, 0.0, 1.2), xs=(-0.6, 0.6))) == (0.25, 1 / 3)
    assert recuo_no_tqs(_bloco(0.6, 0.4, xs=(-0.6, 0.6))) == (0.25, 0.25)
    assert recuo_no_tqs(_bloco(0.6, 0.4, ys=(-1.2, 0.0, 1.2))) == (0.25, 0.25)      # 9 estacas: fora do MBT
