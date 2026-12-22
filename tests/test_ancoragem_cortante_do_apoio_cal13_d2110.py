"""CAL.13 (D-2110, 12/12/2026): a força a ancorar no apoio extremo Rst = (aℓ/d)·Vd (18.3.2.4.1, «Vd a força cortante
no apoio») usa a cortante DAQUELE apoio, como o TQS (Asapo[+] do RELGER.LST = Vd do apoio/fyd), no lugar da maior
cortante do vão. D-2111: o trecho reto da D-2003 com 0,7·máx(ℓb·As,calc/As,ef; ℓb,mín), como o TQS (desligado).

Caso: viga 20/50 biapoiada em pilares de 20 cm (eixos a 5,0 m), q = 10 kN/m e P = 40 kN a 4,0 m do P1, fck 25,
c = 2,5 cm, φt = 5 mm, φ 12,5 (o caso de `test_vigas_v6_armacao`).

Oráculo à mão (estática e NBR 6118, CA-50, fyd = 43,478 kN/cm²):
- reações: RP2 = q·L/2 + P·4/5 = 25 + 32 = 57 kN; RP1 = 25 + 40 − 32 = 33 kN; |V| máx. junto ao P1 = 33 kN (no eixo)
  e junto ao P2 = 57 kN no eixo, 33 − 10·4,9 − 40 = −56 kN na face (x = 4,9 m); a cortante do vão (entre as faces,
  `TrechoCortante.vsd`) é 56 kN e o Vd do apoio nunca passa dela;
- d = 50 − 2,5 − 0,5 − 1,25/2 = 46,375 cm; Vc = Vc0 = 0,6·fctd·bw·d (17.4.2.2 b), fctd = 0,7·0,3·25^(2/3)/1,4 =
  0,12825 kN/cm² → Vc = 0,6·0,12825·20·46,375 = 71,37 kN ≥ 57 → aℓ = d (17.4.2.2 c);
- As,rst = Vd/fyd: P1 33/43,478 = 0,759 cm²; P2 56/43,478 = 1,288 cm² (antes, nos dois: 1,288).
"""
import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
from tests.test_vigas_v6_armacao import PASSO, _par, _viga

FYD = 50 / 1.15


def _diagrama() -> DiagramaViga:
    q, p, a, L = 10.0, 40.0, 4.0, 5.0
    ra = q * L / 2 + p * (L - a) / L
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    i = xs.index(a)
    xs.insert(i + 1, a)
    ms, vs = [], []
    for k, x in enumerate(xs):
        depois = x > a or (x == a and k == i + 1)
        ms.append(ra * x - q * x * x / 2 - (p * (x - a) if x > a else 0.0))
        vs.append(ra - q * x - (p if depois else 0.0))
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))


def _caso(**k):
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_diagrama(),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def _as(arm, apoio):
    return next(a for a in arm.ancoragens if "inferior" in a.rotulo and a.rotulo.endswith(apoio)).as_calc


def test_oraculos_a_mao():
    assert 25 + 40 - 32 == 33 and 25 + 32 == 57
    vc = 0.6 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 / 10 * 20 * 46.375
    assert vc == pytest.approx(71.37, abs=0.01) and vc > 57
    assert 33 / FYD == pytest.approx(0.759, abs=1e-3) and 56 / FYD == pytest.approx(1.288, abs=1e-3)
    assert 33 - 10 * 4.9 - 40 == pytest.approx(-56)


def test_cortante_de_cada_apoio():
    res, arm = _caso(ancoragem_cortante_do_apoio=True)
    tr = res.cortante[0]
    assert tr.cortante.d == pytest.approx(46.375, abs=1e-3)
    assert tr.vsd == pytest.approx(56.0, abs=0.01) and tr.a_l * 100 == pytest.approx(46.375, abs=1e-3)
    assert _as(arm, "P1") == pytest.approx(33 / FYD, abs=1e-3)
    assert _as(arm, "P2") == pytest.approx(56 / FYD, abs=1e-3)


def test_desligado_a_maior_do_vao_nos_dois():
    _, arm = _caso()
    assert _as(arm, "P1") == pytest.approx(56 / FYD, abs=1e-3) == _as(arm, "P2")


def test_cortante_no_apoio_le_a_envoltoria_ate_a_face():
    res, _ = _caso()
    env = res.envoltoria
    p1, p2 = sorted(res.entrada.apoios, key=lambda a: a.s0)
    assert am.cortante_no_apoio(env, p1, False, -0.075, 5.075) == pytest.approx(33.0, abs=0.01)
    assert am.cortante_no_apoio(env, p2, True, -0.075, 5.075) == pytest.approx(57.0, abs=0.01)


def test_minimo_como_tqs_tira_o_grampo_do_meio_centimetro():
    """D-2111 em pilares de 15 cm (t − c = 12,5 cm), q = 10 kN/m só: ℓb ø12,5 = 47,08 cm; RP = 25 kN, As,rst =
    25/43,478 = 0,575 cm², As,ef = 2,454 cm²: 0,7·47,08·0,575/2,454 = 7,7 cm; ℓb,mín = máx(0,3·47,08; 12,5; 10) =
    14,12 cm > 12,5 → grampo pela norma (9.4.2.5); como o TQS: 0,7·14,12 = 9,9 cm ≤ 12,5 → sem grampo."""
    assert 0.7 * 47.08 * (25 / FYD) / 2.454 == pytest.approx(7.72, abs=0.01)
    assert 0.7 * max(0.3 * 47.08, 12.5, 10.0) == pytest.approx(9.89, abs=0.01)
    from tests.test_vigas_v6_armacao import _biapoiada
    res = dm.dimensionar_viga(_viga([0.0, 5.0], t=0.15), EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),)), _par())
    base = am.ParametrosArmacao(ancoragem_reta_no_apoio=True, ancoragem_cortante_do_apoio=True)
    norma = am.armar_viga(res, base)
    a = next(x for x in norma.ancoragens if "inferior" in x.rotulo)
    assert a.lb_nec == pytest.approx(0.3 * a.lb, abs=1e-6) and a.disponivel == pytest.approx(12.5)
    assert len(norma.grampos_ancoragem) == 2
    tqs = am.armar_viga(res, replace(base, ancoragem_minimo_como_tqs=True))
    assert tqs.grampos_ancoragem == []
    assert math.isclose(sum(b.qtd for b in tqs.barras), sum(b.qtd for b in norma.barras))


def test_criterios_no_catalogo_e_no_processamento():
    import inspect
    from estructo import criterios as cr
    from estructo.vigas import processamento as vpr
    assert cr.valor_efetivo("vigas_ancoragem_cortante_do_apoio", (), "NBR 6118:2023").valor is True
    assert cr.valor_efetivo("vigas_ancoragem_minimo_como_tqs", (), "NBR 6118:2023").valor is False
    src = inspect.getsource(vpr)
    assert "ancoragem_cortante_do_apoio=bool(v(\"vigas_ancoragem_cortante_do_apoio\"))" in src
    assert "ancoragem_minimo_como_tqs=bool(v(\"vigas_ancoragem_minimo_como_tqs\"))" in src
