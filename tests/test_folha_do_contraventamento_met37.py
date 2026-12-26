"""MET.37: a folha do contraventamento diz a distância de PT a PT, o que sobra em cada ponta e a inclinação.

Oráculo, na mão, no edifício completo das macros. Parede: vão de 5000; o PT de baixo no topo da placa (50 + 25 = 75) e o de cima no eixo da viga W 200
(6000 − 100 = 5900): sobe 5825; PT a PT = √(5000² + 5825²) = 7676,6. Cobertura: 6000 em planta por 5000, subindo 600 (10 %): √(6000² + 5000² + 600²) =
7833,3; no plano dela, √(5000² + 600²) = 5035,9 no outro lado.
"""
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_apoios as ma
from estructo.aplicacoes import metalica_desenho as md
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.fabricacao(e, p.criterios)


def test_pt_a_pt_e_inclinacao(obra):
    f = obra[2]
    cv = {m.marca: m for m in f.barras if m.marca.startswith("CV")}
    for marca, pt, catetos in (("CV1", 7833.3, (6000.0, 5035.9)), ("CV2", 7676.6, (5000.0, 5825.0))):
        folga, dela = ma.pts_da_marca(f, cv[marca])
        q = cv[marca].peca
        assert dela == pytest.approx(catetos, abs=0.1)
        assert q.s1 - q.s0 + sum(folga) == pytest.approx(pt, abs=0.1)
        assert folga[0] == pytest.approx(folga[1], abs=0.1)
    assert all(ma.pts_da_marca(f, m) is None for m in f.barras if m.marca.startswith("TR"))          # a terça vai de eixo a eixo


def test_folha(obra):
    p, e, _f = obra
    d = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == "CV2")
    t = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
    assert "DE PT A PT" in t and t.count("7677") == 2 and {"5000", "5825", "7187"} <= set(t)
    assert t.count("245") == 2
    assert len(d.aplicacao["projecoes"]) == 3                   # as duas vistas das abas e o corte


def test_catetos_so_quando_a_leitura_e_uma_so():
    assert ma._catetos((0, 0, 0), (3000, 0, 4000)) == pytest.approx((3000, 4000))
    assert ma._catetos((0, 0, 0), (3000, 4000, 0)) == pytest.approx((4000, 3000))
    assert ma._catetos((0, 0, 0), (2000, 2000, 3000)) is None   # a parede fora dos eixos
    assert ma._catetos((0, 0, 0), (3000, 0, 0)) is None
