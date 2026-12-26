"""V.6c4a: furos que atravessam a viga na largura (13.2.5.1, com a redação da Emenda 1:2026 para a alínea b).

Oráculo à mão (biapoiada de 5 m entre centros, pilares de 20 cm, faces em 0,1 e 4,9 m; 20 × 50, C25, CA-50,
c = 2,5 cm, estribo φ5, φ12,5; q = 10 kN/m de cálculo):
- d′ = 2,5 + 0,5 + 0,625 = 3,625 cm, d = 46,375 cm; no meio, Md = q·L²/8 = 31,25 kN·m = 3125 kN·cm;
- linha neutra (bloco 0,8x a 0,85fcd, fcd = 2,5/1,4 kN/cm²): 0,68·20·1,7857·x·(46,375 − 0,4x) = 3125
  → 9,714x² − 1126,25x + 3125 = 0 → x = 2,845 cm;
- com q = 60 kN/m: Md = 187,5 kN·m → 9,714x² − 1126,25x + 18750 = 0 → x = 20,15 cm;
- borda mínima = máx(5; 2·2,5) = 5 cm; 2h = 100 cm; h/3 = 16,67 cm;
- d), hipótese conservadora de duas camadas φ12,5: c + φt + φ + av + φ = 2,5 + 0,5 + 1,25 + máx(2; 1,25; 0,95)
  + 1,25 = 7,5 cm até o lado de dentro das barras.
"""
from __future__ import annotations

import math

import pytest

from estructo import avisos as av
from estructo.vigas import central
from estructo.vigas import dimensionamento as dm
from estructo.vigas import furos as fu
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _x(md_kncm: float) -> float:
    a, b = 0.68 * 20 * 2.5 / 1.4 * 0.4, -0.68 * 20 * 2.5 / 1.4 * 46.375
    return (-b - math.sqrt(b * b - 4 * a * md_kncm)) / (2 * a)


def _res(*furos: FuroNaViga, q: float = 10.0, diagramas=None):
    v = _viga([0.0, 5.0])
    from dataclasses import replace
    v = replace(v, furos=tuple(furos))
    diag = diagramas or (_biapoiada(q, 5.0),)
    return dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, diag), _par())


def _tubo(nome, s, d_cm, topo_cm):
    return FuroNaViga(nome, s, d_cm / 100, d_cm / 100, topo_cm / 100, circular=True)


def test_oraculo_linha_neutra():
    assert _x(3125) == pytest.approx(2.845, abs=0.002) and _x(18750) == pytest.approx(20.15, abs=0.01)


def test_tubo_no_meio_dispensa():
    """Tubo φ10 no meio, centro a 25 cm: 20 cm das faces; começa a 20 cm do topo, abaixo da LN (2,845 cm);
    borda do furo em 2,45 m, a 245 − 10 = 235 cm da face do apoio; folga 20 − 7,5 = 12,5 cm."""
    r = _res(_tubo("F1", 2.5, 10, 20))
    [f] = r.furos
    assert f.vao == 1 and f.borda == pytest.approx(20) and f.borda_min == 5
    assert f.x_ln == pytest.approx(_x(3125), rel=1e-3) and f.zona == fu.TRACIONADA
    assert f.dist_apoio == pytest.approx(235) and math.isinf(f.dist_furo)
    assert f.folga_armadura == pytest.approx(12.5) and f.dispensa and f.aviso() is None
    assert r.ok and not any("Furo" in a for a in r.avisos)


def test_dimensao_pela_emenda():
    """b) da Emenda 1: circular até 12,5 cm, retangular até 12 × 12 cm, ambos ≤ h/3 = 16,67 cm."""
    [c] = _res(_tubo("F1", 2.5, 12.5, 18)).furos
    assert c.b_lim == 12.5 and c.b_ok and c.dispensa
    [q] = _res(FuroNaViga("F2", 2.5, 0.125, 0.12, 0.18)).furos
    assert q.b_lim == 12.0 and not q.b_ok and not q.dispensa
    assert "b) dimensão (retangular)" in q.aviso() and "12,5 ≤ 12,0 cm" in q.aviso()


def test_perto_do_apoio_e_vizinhos():
    """F1 em s = 1,0: 100 − 5 − 10 = 85 cm da face do pilar < 2h. F2 e F3 em 2,0 e 3,0 m: 100 − 10 = 90 cm entre
    faces < 2h (e F2 a 185 cm do apoio, F3 a 185 cm)."""
    r = _res(_tubo("F1", 1.0, 10, 20))
    [f] = r.furos
    assert f.dist_apoio == pytest.approx(85) and not f.a_ok and not f.dispensa
    assert any("Furo F1: não dispensa" in a and "a) distância à face do apoio ≥ 2h (85 cm ≥ 100 cm)" in a
               for a in r.avisos)
    a, b = _res(_tubo("F2", 2.0, 10, 20), _tubo("F3", 3.0, 10, 20)).furos
    assert a.dist_furo == pytest.approx(90) == b.dist_furo and not a.c_ok and not b.c_ok
    assert a.dist_apoio == pytest.approx(185) and a.a_ok
    # furos sobre apoios diferentes não são vizinhos entre si (c) só vale dentro do vão)
    p1, p2 = _res(_tubo("F4", 0.0, 10, 20), _tubo("F5", 5.0, 10, 20)).furos
    assert p1.vao is None and math.isinf(p1.dist_furo) and p1.dist_apoio == 0 and not p1.a_ok


def test_zona_comprimida_alternada_e_sem_momento():
    """q = 60: LN a 20,15 cm; um tubo φ10 que começa a 10 cm do topo fica na zona comprimida. Com a envoltória
    ± (o mesmo diagrama com o sinal trocado), a zona alterna. Com M = 0 em todo o vão, não há zona tracionada
    definida: não dispensa (a favor da segurança)."""
    [f] = _res(_tubo("F1", 2.5, 10, 10), q=60.0).furos
    assert f.x_ln == pytest.approx(_x(18750), rel=1e-3) and f.zona == fu.COMPRIMIDA and not f.dispensa
    d = _biapoiada(10.0, 5.0)
    neg = DiagramaViga("ELU2", ELU, d.x, tuple(-m for m in d.m), tuple(-v for v in d.v))
    [f] = _res(_tubo("F1", 2.5, 10, 20), diagramas=(d, neg)).furos
    assert f.zona == fu.ALTERNA and not f.a_ok
    nulo = DiagramaViga("ELU1", ELU, d.x, tuple(0.0 for _ in d.x), d.v)
    [f] = _res(_tubo("F1", 2.5, 10, 20), diagramas=(nulo,)).furos
    assert f.zona == fu.SEM_MOMENTO and not f.dispensa


def test_furo_na_face_e_erro_na_central():
    """Tubo φ10 a 2 cm do topo: 2 < 5 cm, a regra que vale sempre; o resultado não serve (VIG-09). Tubo a 5 cm
    da face de baixo: a borda passa, mas a 2ª camada estimada chega a 7,5 cm (folga −2,5 cm) e d) falha; a 8 cm,
    folga 0,5 cm e d) passa."""
    r = _res(_tubo("F1", 2.5, 10, 2))
    [f] = r.furos
    assert f.borda == pytest.approx(2) and not f.ok_borda and not r.ok
    assert "a 2,0 cm da face da viga, menos que máx(5 cm; 2c) = 5,0 cm" in f.aviso()

    class _P:
        id, nome = "P1", "Térreo"
        vigas = []
    ed = type("E", (), {"pavimentos": [_P]})()
    lista = central.avisos_de_vigas(None, ed, [central.ResultadoVigaEdificio("P1", "V1", r)])
    [e] = [a for a in lista if a.codigo == "VIG-09"]
    assert e.gravidade == av.ERRO and "F1 a 2,0 cm, mínimo 5,0 cm" in e.mensagem
    assert not any(a.codigo == "VIG-06" and "máx(5 cm; 2c)" in a.mensagem for a in lista)
    [g] = _res(_tubo("F1", 2.5, 10, 35)).furos
    assert g.borda == pytest.approx(5) and g.ok_borda and g.folga_armadura == pytest.approx(-2.5) and not g.d_ok
    [g] = _res(_tubo("F1", 2.5, 10, 32)).furos
    assert g.borda == pytest.approx(8) and g.folga_armadura == pytest.approx(0.5) and g.d_ok
