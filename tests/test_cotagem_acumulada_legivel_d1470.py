"""D-1470 (10/12/2026, OBRA-1 × entrega real): na planta de fôrmas sem eixos de locação, as cadeias entre alinhamentos
de centros de pilares saíam com passos de 3 a 16 cm e os números da cota acumulada uns sobre os outros.

Cálculo à mão, escala 1:50 (0,05 m por mm de papel):
- passo mínimo entre alinhamentos 3,5 mm → 0,175 m: de 0 / 0,03 / 0,10 / 0,50 ficam 0 e 0,50;
- acumulada: o texto «100» (cm) do ponto a 1,00 m ocupa ~4,7 mm à direita da seta, com 1 mm de folga de cada lado
  1,6 × 4,7 + 2 ≈ 9,5 mm = 0,47 m; o ponto a 1,20 m (só 4 mm de papel adiante) colidiria e sai; o de 3,00 m fica.
"""
from estructo.desenho import cotagem_automatica as ca


def _r(x):
    return (x, f"a{x}", (x, 0.0))


def test_alinhamentos_proximos_entram_no_mesmo_elo():
    assert [r[0] for r in ca._espacados([_r(0.0), _r(0.03), _r(0.10), _r(0.50)], 3.5 * 0.05)] == [0.0, 0.50]


def test_acumulada_sem_numeros_sobrepostos():
    pontos = ca._acumulada_legivel([_r(0.0), _r(1.0), _r(1.2), _r(3.0)], 0.05)
    assert [r[0] for r in pontos] == [1.0, 3.0]


def test_acumulada_espacada_fica_inteira():
    pontos = ca._acumulada_legivel([_r(0.0), _r(2.0), _r(4.0), _r(6.0)], 0.05)
    assert [r[0] for r in pontos] == [2.0, 4.0, 6.0]
