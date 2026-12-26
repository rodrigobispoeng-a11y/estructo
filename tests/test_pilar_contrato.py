"""U.9 — contrato de esforços do pilar e arranque para as fundações (D-234, D-204).

Oráculos:
- sinal: My global > 0 comprime o lado +x e Mx global > 0 comprime o lado −y (convenção dos blocos); com a seção
  quadrada de barras simétricas girada de 90°, as forças só dependem da posição global da barra (invariância física);
- compressão centrada: deformação uniforme ε0 achada à mão por bisseção escalar com o bloco uniforme do concreto
  (parábola-retângulo, 0,85·fcd, área de concreto descontadas as barras) e o aço bilinear; força = As·σs(ε0);
- barra escoada na tração: −As·fyd (CA-50, γs = 1,15), independente do plano.
"""
import math

import pytest
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.contrato import (
    EsforcoPilar,
    LancePilar,
    PilarEntrada,
    SemEquilibrioNaBase,
    arranque,
    forcas_nas_barras,
)

POS = [(-0.11, -0.11), (-0.11, 0.11), (0.11, -0.11), (0.11, 0.11)]


def secao():
    return SecaoConcreto.retangular(Concreto(30), 0.30, 0.30, [Barra(x, y, 20.0) for x, y in POS])


def pilar(rotacao=0.0, esforcos=()):
    la = LancePilar("L1", 3.0, -1.5, 3.0, 3.0, secao())
    return PilarEntrada("P1", 2.0, 5.0, rotacao, (la,), tuple(esforcos))


def esf(comb, **kw):
    return EsforcoPilar("P1", "L1", "base", -1.5, comb, **kw)


def test_compressao_centrada_a_mao():
    fcd = 30_000 / 1.4
    sc = 0.85 * fcd
    as_ = math.pi * 0.020 ** 2 / 4
    ac = 0.09 - 4 * as_

    def sig_c(e):                                   # parábola-retângulo, n = 2 até C50 (8.2.10.1)
        return sc * (1 - (1 - min(e / 2e-3, 1.0)) ** 2)

    def n_de(e):
        return ac * sig_c(e) + 4 * as_ * min(210e6 * e, 500e3 / 1.15)

    e0 = brentq(lambda e: n_de(e) - 1500.0, 0.0, 2e-3, xtol=1e-16)
    f = forcas_nas_barras(secao(), 1500.0, 0.0, 0.0)
    for fi in f:
        assert fi == pytest.approx(as_ * min(210e6 * e0, 500e3 / 1.15), rel=1e-8)


def test_sinais_globais_e_rotacao():
    a = arranque(pilar(0.0, [esf("C1", N=300.0, My=40.0), esf("C2", N=300.0, Mx=40.0)]))
    assert a.pilar == "P1" and a.cota_base == -1.5
    assert [(b.x, b.y) for b in a.barras] == [(2.0 + x, 5.0 + y) for x, y in POS]
    f1, f2 = a.forcas["C1"], a.forcas["C2"]
    # My > 0 comprime +x: barras de x = +0,11 comprimidas, as de −0,11 tracionadas
    assert f1[2] > 0 and f1[3] > 0 and f1[0] < 0 and f1[1] < 0
    # Mx > 0 comprime −y
    assert f2[0] > 0 and f2[2] > 0 and f2[1] < 0 and f2[3] < 0
    assert a.tracionadas("C2") == [1, 3]
    # seção girada: as forças dependem só da posição global de cada barra
    for rot in (90.0, 30.0):
        b = arranque(pilar(rot, [esf("C1", N=300.0, My=40.0)]))
        ref = {(round(x, 9), round(y, 9)): f for (x, y), f in zip(POS, f1)}
        if rot == 90.0:
            for barra, f in zip(b.barras, b.forcas["C1"]):
                assert f == pytest.approx(ref[(round(barra.x - 2.0, 9), round(barra.y - 5.0, 9))], rel=1e-7)
        else:                                       # 30°: a barra mais a +x global é a mais comprimida
            xs = [barra.x for barra in b.barras]
            assert b.forcas["C1"][xs.index(max(xs))] == max(b.forcas["C1"])


def test_escoamento_na_tracao_e_recusas():
    f = forcas_nas_barras(secao(), 300.0, 0.0, 95.0)
    as_fyd = math.pi * 0.020 ** 2 / 4 * 500e3 / 1.15           # 136,59 kN
    assert f[0] == pytest.approx(-as_fyd, rel=1e-12) and f[1] == pytest.approx(-as_fyd, rel=1e-12)
    with pytest.raises(SemEquilibrioNaBase):
        forcas_nas_barras(secao(), 300.0, 0.0, 300.0)
    # só ELU na base do 1º lance entra no arranque; combinação repetida é erro
    p = pilar(0.0, [esf("C1", N=300.0), esf("Q1", N=200.0, estado_limite="ELS-QP"),
                    EsforcoPilar("P1", "L1", "topo", 1.5, "C1", N=280.0)])
    assert list(arranque(p).forcas) == ["C1"]
    with pytest.raises(ValueError, match="repetida"):
        arranque(pilar(0.0, [esf("C1", N=300.0), esf("C1", N=310.0)]))
    with pytest.raises(ValueError, match="outro pilar"):
        PilarEntrada("P2", 0, 0, 0, (LancePilar("L1", 3, 0, 3, 3, secao()),), (esf("C1", N=1.0),))
    with pytest.raises(ValueError, match="estação"):
        EsforcoPilar("P1", "L1", "meio", 0.0, "C1")


def _shoelace(pts):
    return 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])))


def test_zona_comprimida_compressao_centrada_a_mao():
    """D-244. Deformação uniforme ε0 (a mesma bisseção à mão do teste de compressão centrada): seção toda comprimida,
    sem linha neutra, polígono = a seção inteira em eixos globais e Rc = (Ac − As)·σc(ε0) no centro do pilar."""
    fcd = 30_000 / 1.4
    as_ = math.pi * 0.020 ** 2 / 4
    ac = 0.09 - 4 * as_

    def sig_c(e):
        return 0.85 * fcd * (1 - (1 - min(e / 2e-3, 1.0)) ** 2)

    e0 = brentq(lambda e: ac * sig_c(e) + 4 * as_ * min(210e6 * e, 500e3 / 1.15) - 1500.0, 0.0, 2e-3, xtol=1e-16)
    z = arranque(pilar(0.0, [esf("C1", N=1500.0)])).zonas["C1"]
    assert z.linha_neutra is None and z.furos == ()
    assert z.plano[0] == pytest.approx(e0, rel=1e-7) and abs(z.plano[1]) < 1e-9 and abs(z.plano[2]) < 1e-9
    (poli,) = z.poligonos
    assert sorted((round(x, 9), round(y, 9)) for x, y in poli) == [(1.85, 4.85), (1.85, 5.15), (2.15, 4.85),
                                                                  (2.15, 5.15)]
    assert z.rc == pytest.approx(ac * sig_c(e0), rel=1e-7)
    assert z.ponto_rc == pytest.approx((2.0, 5.0), abs=1e-9)
    # diagrama exposto para o bloco: C30 → εc2 = 2‰, εcu = 3,5‰, n = 2, αc = 0,85 (8.2.10.1)
    d = z.concreto
    assert (d.eps_c2, d.eps_cu, d.n, d.alfa_c) == pytest.approx((2e-3, 3.5e-3, 2.0, 0.85))
    assert float(d.tensao(1e-3)) == pytest.approx(0.85 * fcd * 0.75) and float(d.tensao(-1e-3)) == 0.0
    assert float(d.tensao(3e-3)) == pytest.approx(0.85 * fcd)


@pytest.mark.parametrize("rot", [0.0, 30.0])
def test_zona_comprimida_flexo_compressao_fecha_e_confere_por_fibras(rot):
    """Flexo-compressão oblíqua (seção girada): (1) estática global, Rc + ΣFs = N e, pela convenção do cabeçalho,
    My = Σ F·(X − Xp) e Mx = −Σ F·(Y − Yp); (2) Rc e o seu ponto refeitos por fibras de 2 mm com a tensão do
    diagrama exposto (integração independente da de Green), descontando a área das barras; (3) área do polígono
    comprimido igual à soma das fibras com ε > 0; (4) ε = 0 nos dois pontos da linha neutra, sobre o contorno."""
    import numpy as np

    N, MX, MY = 600.0, 35.0, 50.0
    a = arranque(pilar(rot, [esf("C1", N=N, Mx=MX, My=MY)]))
    z, f = a.zonas["C1"], a.forcas["C1"]
    xp, yp = 2.0, 5.0
    assert z.rc + sum(f) == pytest.approx(N, rel=1e-6)
    my = z.rc * (z.ponto_rc[0] - xp) + sum(fi * (b.x - xp) for fi, b in zip(f, a.barras))
    mx = -(z.rc * (z.ponto_rc[1] - yp) + sum(fi * (b.y - yp) for fi, b in zip(f, a.barras)))
    assert (mx, my) == pytest.approx((MX, MY), rel=1e-5)
    # fibras na seção local, levadas aos eixos globais
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    lado = 0.002
    u, v = np.meshgrid(np.arange(-0.15 + lado / 2, 0.15, lado), np.arange(-0.15 + lado / 2, 0.15, lado))
    X, Y = xp + c * u - s * v, yp + s * u + c * v
    e = z.plano[0] + z.plano[1] * (X - xp) + z.plano[2] * (Y - yp)
    sig = z.concreto.tensao(e) * lado * lado
    fr, fx, fy = sig.sum(), (sig * X).sum(), (sig * Y).sum()
    for b in a.barras:
        sb = float(z.concreto.tensao(z.eps(b.x, b.y))) * math.pi * (b.bitola_mm / 1000) ** 2 / 4
        fr, fx, fy = fr - sb, fx - sb * b.x, fy - sb * b.y
    assert z.rc == pytest.approx(fr, rel=2e-3)
    assert z.ponto_rc == pytest.approx((fx / fr, fy / fr), abs=5e-4)
    (poli,) = z.poligonos
    assert _shoelace(list(poli)) == pytest.approx((e > 0).sum() * lado * lado, rel=1e-2)
    assert z.linha_neutra is not None
    for q in z.linha_neutra:
        assert abs(z.eps(*q)) < 1e-12
        ul, vl = c * (q[0] - xp) + s * (q[1] - yp), -s * (q[0] - xp) + c * (q[1] - yp)
        assert max(abs(ul), abs(vl)) == pytest.approx(0.15, abs=1e-9)
