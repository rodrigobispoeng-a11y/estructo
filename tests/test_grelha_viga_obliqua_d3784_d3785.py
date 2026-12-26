"""D-3784 e D-3785 (26/12/2026, VI.11i): malha da laje maciça junto do pilar girado e da viga oblíqua, como o TQS V26.

Oráculo (FOR0004M.GRE do Tipo do EST-OP-OBLIQUA, malha de 35 cm, coordenadas da planta em m):
- D-3784, P9 30 × 80 girado: a linha y = 5,25 vai de x = 16,80 direto à ponta em 17,197 (face em 17,207), sem nó em 17,15, a 4,7 cm da
  ponta de 1 cm e a 5,7 cm da face;
- D-3785, V9 de 20 cm a 45°, de (0; 5) a (5; 10): têm nó os 13 cruzamentos a 7 cm do eixo, (0,35; 5,25) a (4,55; 9,45), dentro da
  faixa da viga; e a linha y = 9,80 vai do eixo dela (4,80) ao da V6 (5,00), onde as faixas das duas vigas se tocam.
"""
import pytest

from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _gerar
from tools.obra_padrao_obliqua_tqs import projeto_obliqua


def _no(s, x, y):
    return next((n for n in s.nos if abs(n.x - x) < 0.003 and abs(n.y - y) < 0.003), None)


def _tipo(*criterios):
    pr = projeto_obliqua()
    e = pr.edificios[0]
    pr.criterios += [Criterio(c, v, "edifício", e.id) for c, v in criterios]
    return _gerar(pr, e, next(p for p in e.pavimentos if p.nome == "Tipo"))


@pytest.fixture(scope="module")
def tipo():
    return _tipo()


@pytest.fixture(scope="module")
def antes():
    return _tipo(("grelha_cruzamento_ponta_macica", 0.0), ("grelha_cruzamento_faixa_viga_obliqua", 0.0))


def _vizinhos_na_linha_y(s, no):
    nos = {n.id: n for n in s.nos}
    return {round(o.x, 3) for b in s.barras if no.id in (b.no_i, b.no_j)
            for o in (nos[b.no_j if b.no_i == no.id else b.no_i],) if abs(o.y - no.y) < 1e-6}


def test_d3784_a_distancia_conta_da_ponta_de_1_cm(tipo, antes):
    assert 17.197 in _vizinhos_na_linha_y(tipo, _no(tipo, 16.80, 5.25))
    assert 17.15 in _vizinhos_na_linha_y(antes, _no(antes, 16.80, 5.25))


def test_d3785_cruzamentos_na_faixa_da_viga_a_45(tipo, antes):
    pontos = [(0.35 * k, 4.90 + 0.35 * k) for k in range(1, 14)]
    assert pontos[0] == pytest.approx((0.35, 5.25)) and pontos[-1] == pytest.approx((4.55, 9.45))
    for x, y in pontos:
        no = _no(tipo, x, y)
        assert no is not None and sum(no.id in (b.no_i, b.no_j) for b in tipo.barras) == 4, (x, y)      # as duas linhas passam
        assert _no(antes, x, y) is None


def test_d3785_linha_de_eixo_a_eixo_no_canto_das_vigas(tipo, antes):
    assert _no(tipo, 4.80, 9.80) is not None and _no(tipo, 4.99, 9.80) is not None
    assert _no(antes, 4.80, 9.80) is None
    assert tipo.erros == []
