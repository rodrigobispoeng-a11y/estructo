"""Abas «Diagrama N, M, 1/r» e «Tensão nas armaduras» do visualizador do pilar (pedido do Eng. Rodrigo, 22/11/2026).

Oráculos à mão (sem o código), seção 20 × 50 (b = 0,20 em x, h = 0,50 em y), C30, 4 φ20 CA-50 a d' = 0,05 das faces
em y (2 em cima, 2 embaixo), Ec = 15 000 MPa e Es = 210 000 MPa (αe = 14):
- compressão centrada N = 1000 kN, estádio II: ε = N/[Ec·(Ac − As) + Es·As]; σs = −Es·ε (compressão, negativa);
- flexão simples Mx = 50 kN·m, estádio II: linha neutra pelo momento estático b·x²/2 + (αe − 1)·As'·(x − d') =
  αe·As·(d − x); I = b·x³/3 + (αe − 1)·As'·(x − d')² + αe·As·(d − x)²; σs = αe·M·(d − x)/I (tração);
- N, M, 1/r: o maior M da curva com 0,85·fcd é o MRd(N) pelo diagrama retangular (0,8x; 0,85fcd), bisseção à mão
  (tolerância 3 % da parábola-retângulo); ponto B com M = MRd/1,1 (15.3.1).
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.concreto.secao.geometria import Barra
from estructo.pilares import analise_secao as an

B_, H_, DL = 0.20, 0.50, 0.05
A20 = math.pi * 0.020 ** 2 / 4


def _secao():
    barras = [Barra(x, y, 20.0) for y in (-H_ / 2 + DL, H_ / 2 - DL) for x in (-0.05, 0.05)]
    return SecaoConcreto.retangular(Concreto(30.0), B_, H_, barras)


def test_tensao_em_compressao_centrada():
    s = _secao()
    as_ = 4 * A20
    eps = 1000.0 / (15e6 * (B_ * H_ - as_) + 210e6 * as_)
    t = an.tensoes_servico(s, 1000.0, 0.0, 0.0, ecs_mpa=15000.0)
    assert [v for _x, _y, v in t] == pytest.approx([-210000.0 * eps] * 4, rel=1e-6)


def test_tensao_em_flexao_simples_estadio_ii():
    s = _secao()
    ae, a1, a2, d, dl = 14.0, 2 * A20, 2 * A20, H_ - DL, DL
    # b x²/2 + (ae − 1) a2 (x − d') − ae a1 (d − x) = 0
    qa, qb, qc = B_ / 2, (ae - 1) * a2 + ae * a1, -(ae - 1) * a2 * dl - ae * a1 * d
    x = (-qb + math.sqrt(qb * qb - 4 * qa * qc)) / (2 * qa)
    i2 = B_ * x ** 3 / 3 + (ae - 1) * a2 * (x - dl) ** 2 + ae * a1 * (d - x) ** 2
    sigma = ae * 50.0 * (d - x) / i2 / 1000.0                  # kPa → MPa
    t = an.tensoes_servico(s, 0.0, 50.0, 0.0, ecs_mpa=15000.0)
    tracionadas = [v for _x, y, v in t if y < 0]                # Mx > 0 comprime o lado de y > 0
    assert tracionadas == pytest.approx([sigma, sigma], rel=1e-4)


def test_diagrama_n_m_curvatura_contra_mrd_a_mao():
    s = _secao()
    n = 500.0
    fcd, fyd = 30e3 / 1.4, 500e3 / 1.15
    camadas = [(-H_ / 2 + DL, 2 * A20), (H_ / 2 - DL, 2 * A20)]

    def esforcos(x_ln):
        y = min(0.8 * x_ln, H_)
        nn = m = 0.85 * fcd * B_ * y
        m *= H_ / 2 - y / 2
        for yi, a in camadas:
            e = 0.0035 * (x_ln - (H_ / 2 - yi)) / x_ln
            sg = max(-fyd, min(fyd, 210e6 * e))
            nn, m = nn + sg * a, m + sg * a * yi
        return nn, m
    lo, hi = 1e-3, 2.0
    for _ in range(200):
        meio = (lo + hi) / 2
        lo, hi = (lo, meio) if esforcos(meio)[0] > n else (meio, hi)
    mrd = esforcos(lo)[1]
    d = an.diagrama_n_m_curvatura(s, n, math.pi / 2)            # momento Mx
    assert max(m for _k, m in d.curva_085) == pytest.approx(mrd, rel=0.03)
    assert d.m_rd == pytest.approx(mrd, rel=0.03) and d.m_b == pytest.approx(d.m_rd / 1.1)
    assert d.ei_sec == pytest.approx(d.m_b / d.curvatura_b, rel=1e-6)
    assert d.curva_110 and d.curva_110[0] == (0.0, pytest.approx(0.0, abs=1e-6))


def test_abas_do_visualizador(qtbot):
    """As duas abas novas no visualizador: o N, M, 1/r calcula ao abrir a aba (MRd no texto); a tensão em serviço
    com N = 1000 kN centrado dá a mesma σs da conta à mão em todas as barras."""
    from estructo_ui.pilares.visualizador import VisualizadorInteracao
    s = _secao()
    v = VisualizadorInteracao(s, [("C1", 500.0, 0.0, 0.0, 50.0, 0.0)], unidade="kN")
    qtbot.addWidget(v)
    nomes = [v.abas.tabText(i) for i in range(v.abas.count())]
    assert "Diagrama N, M, 1/r" in nomes and "Tensão nas armaduras (ELS)" in nomes
    v.nm1r.calcular()
    assert v.nm1r.resultado is not None and "MRd" in v.nm1r.valores.text()
    v.servico.n.setValue(1000.0)
    v.servico.ecs.setValue(15000.0)
    v.servico.calcular()
    as_ = 4 * A20
    eps = 1000.0 / (15e6 * (B_ * H_ - as_) + 210e6 * as_)
    assert [t for _x, _y, t in v.servico.tensoes] == pytest.approx([-210000.0 * eps] * 4, rel=1e-6)
