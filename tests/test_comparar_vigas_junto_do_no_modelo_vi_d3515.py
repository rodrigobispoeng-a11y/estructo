"""D-3515 (VI.11g6): no Modelo VI, o ponto dos 13 que cai no nó da malha da laje, ou até 1 cm depois dele, é lido no TQS na
barra que termina no nó, prolongada até o ponto.

Medida (EST-OP-NUCLEO, VGESFS do TQS V26.8 × forças de barra do FOR0001.RSX): V5, vão 4, ponto 7, a 8,3 mm depois do nó:
M à esquerda −18,73 kN·m e V à esquerda −25,28 kN dão −18,73 − 25,28 · 0,0083 = −18,94; o TQS lista −18,95.

Oráculo à mão: viga de 0 a 12 m, cortante 2 até x = 3 e −1 depois, com momento concentrado de +2 em x = 3:
M(3⁻) = 6 e M(3⁺) = 8. Em x = 3,008: pela barra anterior M = 6 + 2 · 0,008 = 6,016 e V = 2; pela barra do ponto
M = 8 − 0,008 = 7,992 e V = −1.
"""
import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga

ESF = EsforcoViga("v", SOLVER, (DiagramaViga("ELU1", ELU, (0.0, 3.0, 3.0, 12.0), (0.0, 6.0, 8.0, -1.0),
                                             (2.0, 2.0, -1.0, -1.0), ()),))


@pytest.mark.parametrize("x, m, v", [
    (3.000, 6.0, 2.0),            # no nó: o lado esquerdo, também na 1ª metade do vão
    (3.008, 6.016, 2.0),          # 8 mm depois: a barra anterior prolongada
    (3.0125, 7.9875, -1.0),       # 12,5 mm depois: a barra do próprio ponto
    (2.9875, 5.975, 2.0),         # antes do nó: a barra do próprio ponto
])
def test_leitura_junto_do_no_no_modelo_vi(x, m, v):
    assert cv._no_ponto(ESF, x, "m", True, "dir", True) == pytest.approx(m)
    assert cv._no_ponto(ESF, x, "v", True, "esq", True) == pytest.approx(v)


def test_no_modelo_iv_nada_muda():
    assert cv._no_ponto(ESF, 3.0, "m", True, "dir") == pytest.approx(8.0)
    assert cv._no_ponto(ESF, 3.008, "m", True, "dir") == pytest.approx(7.992)
    assert cv._no_ponto(ESF, 3.008, "v", True, "esq") == pytest.approx(-1.0)


def test_sem_salto_a_leitura_e_a_mesma():
    reta = EsforcoViga("r", SOLVER, (DiagramaViga("ELU1", ELU, (0.0, 3.0, 12.0), (0.0, 6.0, 24.0), (2.0, 2.0, 2.0), ()),))
    for x in (3.0, 3.008, 6.0):
        assert cv._no_ponto(reta, x, "m", True, "dir", True) == cv._no_ponto(reta, x, "m", True, "dir")


def test_medida_v5_vao_4_ponto_7():
    d = DiagramaViga("ELU", ELU, (6.0, 7.7, 7.7, 9.0), (24.246, -18.73, -17.9, -40.0), (-25.28, -25.28, -17.0, -17.0), ())
    lido = cv._no_ponto(EsforcoViga("V5", SOLVER, (d,)), 7.7 + 0.0083, "m", True, "dir", True)
    assert lido == pytest.approx(-18.95, abs=0.015)
