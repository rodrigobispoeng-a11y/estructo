"""CAL.14 (D-2112, 12/12/2026): no apoio extremo com momento POSITIVO a força a ancorar é Fsd = MSd/z + (aℓ/d)·VSd
(NBR 6118:2023 com a Emenda 1:2026, 18.3.2.4 b; MSd só se positivo, na extremidade do vão efetivo, 14.6.2.4). Origem:
V116 da OBRA-2, apoiada nas vigas protendidas, Md = +282 kN·m no apoio V801: o TQS ancora com 10 grampos ø10, o
Estructo ancorava só (aℓ/d)·Vd (nenhum grampo).

Caso: viga 20/50 biapoiada em pilares de 20 cm (eixos a 5,0 m), fck 25, c = 2,5 cm, φt = 5 mm, φ 12,5 (o caso de
`test_vigas_v6_armacao`), q = 20 kN/m e momento POSITIVO M0 = 60 kN·m no eixo do P1 (o apoio gira e traciona embaixo):
M(x) = M0·(1 − x/L) + q·x·(L − x)/2, V(x) = −M0/L + q·(L/2 − x).

Oráculo à mão (estática, NBR 6118, CA-50, fyd = 43,478 kN/cm², fcd = 2,5/1,4 = 1,7857 kN/cm², αc = 0,85, λ = 0,8):
- extremidade do vão efetivo no P1: a = mín(t/2; 0,3h) = mín(10; 15) = 10 cm dentro do apoio a partir da face (x = 0,10)
  → x = 0, MSd = M0 = 60 kN·m; no P2, x = 5,0, MSd = 0 (não soma);
- d = 50 − 2,5 − 0,5 − 1,25/2 = 46,375 cm; 0,85·fcd·bw·0,8·x·(d − 0,4x) = 6000 kN·cm → 9,7143x² − 1126,3x + 6000 = 0
  → x = 5,598 cm, z = d − 0,4x = 44,136 cm, MSd/(z·fyd) = 6000/(44,136·43,478) = 3,127 cm²;
- VSd no P1 = V(0) = −12 + 50 = 38 kN; Vc = 0,6·fctd·bw·d = 71,37 kN ≥ VSd → aℓ = d (17.4.2.2 c); (aℓ/d)·VSd/fyd =
  38/43,478 = 0,874 cm² → As,rst no P1 = 3,127 + 0,874 = 4,001 cm²;
- P2: VSd = |V(5)| = 62 kN no eixo, a cortante do vão (entre as faces) é |V(4,9)| = 60 kN → As,rst = 60/43,478 = 1,380 cm²
  (D-2110: nunca acima da do vão).
"""
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
from tests.test_vigas_v6_armacao import PASSO, _par, _viga

FYD = 50 / 1.15
M0, Q, L = 60.0, 20.0, 5.0


def _diagrama() -> DiagramaViga:
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(M0 * (1 - x / L) + Q * x * (L - x) / 2 for x in xs),
                        tuple(-M0 / L + Q * (L / 2 - x) for x in xs))


def _caso(**k):
    res = dm.dimensionar_viga(_viga([0.0, L]), EsforcoViga("V1", DIGITADO, (_diagrama(),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(ancoragem_cortante_do_apoio=True, **k))


def _as(arm, apoio):
    return next(a for a in arm.ancoragens if "inferior" in a.rotulo and a.rotulo.endswith(apoio)).as_calc


def test_oraculos_a_mao():
    fcd, d = 2.5 / 1.4, 50 - 2.5 - 0.5 - 1.25 / 2
    k = 0.85 * fcd * 20 * 0.8
    a, b = 0.4 * k, -k * d
    x = (-b - math.sqrt(b * b - 4 * a * 6000)) / (2 * a)
    assert x == pytest.approx(5.598, abs=1e-3)
    z = d - 0.4 * x
    assert z == pytest.approx(44.136, abs=1e-3)
    assert 6000 / (z * FYD) == pytest.approx(3.127, abs=1e-3)
    assert -M0 / L + Q * L / 2 == 38 and 38 / FYD == pytest.approx(0.874, abs=1e-3)
    assert abs(-M0 / L + Q * (L / 2 - 4.9)) == pytest.approx(60.0)


def test_momento_no_apoio_extremo_na_extremidade_do_vao_efetivo():
    res, _ = _caso()
    p1, p2 = sorted(res.entrada.apoios, key=lambda a: a.s0)
    assert am.momento_no_apoio_extremo(res.envoltoria, p1, False, 0.50, -0.10, 5.10) == pytest.approx(M0, abs=1e-6)
    assert am.momento_no_apoio_extremo(res.envoltoria, p2, True, 0.50, -0.10, 5.10) == pytest.approx(0.0, abs=1e-6)


def test_forca_a_ancorar_soma_o_momento_positivo():
    res, arm = _caso(ancoragem_momento_apoio=True)
    assert res.cortante[0].cortante.d == pytest.approx(46.375, abs=1e-3)
    assert _as(arm, "P1") == pytest.approx(3.127 + 38 / FYD, abs=2e-3)
    assert _as(arm, "P2") == pytest.approx(60 / FYD, abs=1e-3)
    assert any("D-2112" in c[2] for c in arm.comprimentos)


def test_desligado_so_a_cortante():
    _, arm = _caso()
    assert _as(arm, "P1") == pytest.approx(38 / FYD, abs=1e-3)
    assert _as(arm, "P2") == pytest.approx(60 / FYD, abs=1e-3)


def test_criterio_no_catalogo_e_no_processamento():
    import inspect
    from estructo import criterios as cr
    from estructo.vigas import processamento as vpr
    assert cr.valor_efetivo("vigas_ancoragem_momento_apoio", (), "NBR 6118:2023").valor is True
    assert "ancoragem_momento_apoio=bool(v(\"vigas_ancoragem_momento_apoio\"))" in inspect.getsource(vpr)
