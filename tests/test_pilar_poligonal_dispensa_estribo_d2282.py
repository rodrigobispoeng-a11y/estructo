"""D-2282: a dispensa da armadura mínima de cortante da D-1374 (critério pilares_dispensa_minimo_cortante_tqs, como o
TQS: N de compressão e VSd ≤ Vc, 17.4.1.1.2 c) também na L, na U e na vazada; antes o caminho poligonal forçava o
mínimo da 17.4.1.1.1 sempre (D-303). Com torção acima do resíduo (5 % de TRd2) o mínimo continua (17.5.1.2).

Oráculo: o cálculo à mão de tests/test_pilar_transversal_poligonal.py (L 60 × 60, pernas de 20 cm, fck 30, c = 3 cm,
φt 5, φℓ 10, N = 600 kN, Mx,máx = 80 kN·m): Vc = 134,37 kN; Asw,mín = 0,2·fct,m/fywk·bw = 0,2·2,8965/500·0,2 =
2,3172 cm²/m (1,1586 por ramo, 2 ramos); TRd2 = 44,126 e 24,137 kN·m nos dois retângulos (TSd repartido 0,6/0,4).
"""
import pytest

from estructo.pilares.transversal import SolicitacaoTransversal
from estructo.pilares.transversal_poligonal import geometria_transversal, transversal_poligonal

REL = 1e-3
GEO = geometria_transversal("L", 0.6, 0.6, 0.2, 0.2)
KW = {"phi_t": 5.0, "phi_l": 10.0, "cobrimento": 0.03, "fck": 30.0}


def _sol(t):
    # Vy = 100 kN ≤ Vc = 134,37 kN: sem armadura calculada
    return SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=100.0, t=t, mx_max=80.0, my_max=0.0)


def test_sem_criterio_o_minimo_vale_sempre():
    r = transversal_poligonal(_sol(0.0), GEO, **KW)
    assert r.cortante_y.asw_s_calc == 0.0
    assert not r.cortante_y.dispensa_minimo
    assert r.por_ramo_y * 1e4 == pytest.approx(2.3172 / 2.0, rel=REL)


def test_com_criterio_dispensa_o_minimo_sem_torcao():
    r = transversal_poligonal(_sol(0.0), GEO, dispensa_pela_cortante=True, **KW)
    assert r.cortante_y.vc == pytest.approx(134.37, rel=REL)
    assert r.cortante_y.dispensa_minimo                            # N > 0 e 100 ≤ 134,37 kN
    assert r.por_ramo_y == 0.0 and r.por_ramo_x == 0.0


def test_com_criterio_torcao_residual_desprezada():
    # TSd = 1 kN·m: 0,6/44,126 = 1,4 % e 0,4/24,137 = 1,7 % de TRd2, abaixo de 5 % → desprezada, sem mínimo
    r = transversal_poligonal(_sol(1.0), GEO, dispensa_pela_cortante=True, **KW)
    assert r.torcoes == () and r.torcao is None
    assert r.por_ramo_y == 0.0


def test_com_criterio_torcao_real_mantem_o_minimo():
    # TSd = 10 kN·m: 4/24,137 = 16,6 % de TRd2 → fica; ramo = máx(0 + A90/s 1,1979; 2,3172/2) = 1,1979 cm²/m
    r = transversal_poligonal(_sol(10.0), GEO, dispensa_pela_cortante=True, **KW)
    assert len(r.torcoes) == 2
    assert r.por_ramo_y * 1e4 == pytest.approx(1.1979, rel=REL)
