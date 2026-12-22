"""D-1479 (10/12/2026, OBRA-2 × entrega 031/032, cortes em 1:50): a estaca entra no corte só com 1,9 m abaixo do topo,
e o corte usa a largura toda da área útil da A1 (786 mm).

Oráculos à mão:
- estaca de z −12,0 a −0,6 (11,4 m) → z de −2,5 a −0,6; estaca de 1,5 m (−2,1 a −0,6) fica; pilar não muda;
- corte de 36 m de prédio + 3,5 m dos níveis = 39,5 m: em 1:50 → 790 mm > 786 → 1:75; 35 m + 3,5 = 38,5 m → 770 mm
  ≤ 786, e altura 6 m → 120 + 16 ≤ 260 → 1:50 (antes, com 600 mm, ia a 1:75).
"""
import pytest

from estructo.desenho import cortes_edificio as ce


def test_estaca_curta_no_corte_d1479():
    rets = [ce.Retangulo("b", "Estaca", 0, 0.4, -12.0, -0.6), ce.Retangulo("c", "Estaca", 1, 1.4, -2.1, -0.6),
            ce.Retangulo("p", "Pilar", 2, 2.2, -12.0, 3.0)]
    a, b, p = ce._encurtar_estacas(rets)
    assert (a.z0, a.z1) == pytest.approx((-2.5, -0.6))
    assert (b.z0, b.z1) == pytest.approx((-2.1, -0.6))
    assert (p.z0, p.z1) == pytest.approx((-12.0, 3.0))


@pytest.mark.parametrize("comprimento, escala", [(36.0, 75), (35.0, 50)])
def test_corte_na_largura_da_folha_d1479(comprimento, escala):
    g = ce.GeometriaCorte(comprimento, cortados=[ce.Retangulo("p", "Pilar", 0.0, comprimento, 0.0, 6.0)])
    assert ce.escala_que_cabe(g, ce.LARGURA_CORTE_MM, ce.ALTURA_CORTE_MM) == escala
