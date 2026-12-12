"""CAL.11 (11/12/2026): reação de cálculo da viga que TERMINA sobre outra (suspensão, 18.3.6).

`processamento.reacao_de_calculo` lia V(s⁺) − V(s⁻) sem zerar o cortante fora da viga: na ponta do diagrama os dois
lados davam o mesmo valor e a reação saía zero, e a suspensão sumia (50 das 53 vigas apoiadas da OBRA-3 R02).

Oráculo à mão: viga biapoiada de 4 m com q = 10 kN/m (ELU), V(x) = 20 − 10·x kN; reações R = qL/2 = 20 kN nas duas
pontas (V = 0 fora da viga: R(0) = V(0⁺) − 0 = 20; R(4) = 0 − V(4⁻) = 0 − (−20) = 20). Com um apoio interno de
continuidade (salto de V de −15 para +25 em x = 2), R = 25 − (−15) = 40 kN.
"""
import pytest

from estructo.vigas import processamento as pr
from estructo.vigas.esforcos import ELU, DiagramaViga, EsforcoViga

XS = tuple(i * 0.5 for i in range(9))


def _esf(*diagramas):
    return EsforcoViga("V1", "digitado", tuple(diagramas))


def test_reacao_nas_pontas_da_biapoiada():
    d = DiagramaViga("ELU1", ELU, XS, tuple(10 * x * (4 - x) / 2 for x in XS), tuple(20 - 10 * x for x in XS))
    esf = _esf(d)
    assert pr.reacao_de_calculo(esf, 0.0) == (pytest.approx(20.0), "ELU1")
    assert pr.reacao_de_calculo(esf, 4.0) == (pytest.approx(20.0), "ELU1")
    # com o apoio [s0, s1] (viga de 14 cm, eixo na ponta): o mesmo, pela soma dos saltos com V = 0 fora da viga
    assert pr.reacao_de_calculo(esf, 0.0, s0=-0.07, s1=0.07)[0] == pytest.approx(20.0)
    assert pr.reacao_de_calculo(esf, 4.0, s0=3.93, s1=4.07)[0] == pytest.approx(20.0)


def test_reacao_no_apoio_interno_pelo_salto():
    xs = (0.0, 1.0, 2.0, 2.0, 3.0, 4.0)
    d = DiagramaViga("ELU1", ELU, xs, (0.0,) * 6, (5.0, -5.0, -15.0, 25.0, 15.0, 5.0))
    assert pr.reacao_de_calculo(_esf(d), 2.0)[0] == pytest.approx(40.0)


def test_maior_entre_as_combinacoes_e_sem_tracao():
    d1 = DiagramaViga("ELU1", ELU, XS, (0.0,) * 9, tuple(20 - 10 * x for x in XS))
    d2 = DiagramaViga("ELU2", ELU, XS, (0.0,) * 9, tuple(30 - 15 * x for x in XS))
    assert pr.reacao_de_calculo(_esf(d1, d2), 4.0) == (pytest.approx(30.0), "ELU2")
    # ponta que é puxada para cima (V > 0 na ponta direita): reação negativa, fica zero (sem suspensão)
    d3 = DiagramaViga("ELU3", ELU, XS, (0.0,) * 9, tuple(5.0 for _ in XS))
    assert pr.reacao_de_calculo(_esf(d3), 4.0) == (0.0, "")
