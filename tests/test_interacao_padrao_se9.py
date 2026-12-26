"""SE.9: os critérios da interação solo-estrutura (atrito primeiro, módulo por faixa de NSPT, n_h·z, tensão básica). Oráculos: contas à
mão num perfil próprio e a solução de Mindlin integrada aqui."""
import math

import numpy as np
import pytest

from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import padrao, profundas, rasas
from estructo.fundacoes.interacao.perfis import Perfil

KGF2, KGF3, TF = 98.0665, 9806.65, 9.80665
D, L = 0.40, 8.0
PERIMETRO, AREA = math.pi * D, math.pi * D ** 2 / 4.0
# pré-moldada em areia (K = 1000 kPa, α = 1,4 %), N = 10, F1 = 2,5 e F2 = 3,5: atrito 0,014·1000·10/3,5 = 40 kPa; ponta 4000 kPa
LATERAL, PONTA = 40.0 * PERIMETRO * L, 4000.0 * AREA


def furo(n=10.0, fim=20, solo="Areia"):
    return Perfil("SP-01", (CamadaSolo(0.0, float(fim), solo),), tuple((float(z), float(n)) for z in range(1, fim + 1)))


def grupo(pos, carga, perfil=None, topo=0.0, **k):
    return profundas.estacas_do_grupo(perfil or furo(), pm.PM_CIRCULAR, D, topo, L, pos, carga, **k)


def forcas_no_solo(e):
    """Força de cada nó no solo, descendo da cabeça com o recalque e o encurtamento de cada trecho."""
    nos, resta, w, saida = e.fuste.nos, e.carga, e.recalque, []
    for i, no in enumerate(nos):
        saida.append(no.kz * w)
        resta -= saida[-1]
        if i + 1 < len(nos):
            w -= resta * (nos[i + 1].z - no.z) / e.fuste.ea
    return saida


def test_atrito_primeiro():
    """Abaixo da resistência lateral (402,1 kN), 1/8 da carga em cada metro e nada na ponta; com 500 kN, 50,27 kN por metro e o
    resto, 97,9 kN, na ponta. O nó da cabeça não tem mola."""
    assert LATERAL == pytest.approx(402.12, abs=0.01)
    f = forcas_no_solo(grupo([(0.0, 0.0)], 300.0)[0])
    assert f == pytest.approx([0.0] + [37.5] * 8)
    f = forcas_no_solo(grupo([(0.0, 0.0)], 500.0)[0])
    assert f[:-1] == pytest.approx([0.0] + [LATERAL / 8.0] * 7)
    assert f[-1] == pytest.approx(LATERAL / 8.0 + 500.0 - LATERAL)


def test_recalque_da_estaca_so_com_atrito():
    """Areia N = 10: E = 500 kgf/cm². Recalque da ponta: diferença das soluções de Mindlin entre a ponta e a base da sondagem, a 12 m,
    para o atrito uniforme no raio do fuste, integrada aqui; a cabeça soma P·L/(2·E·A)."""
    e_solo, nu = 500.0 * KGF2, 0.35

    def mindlin(c, z, r=D / 2.0):
        r1, r2 = math.hypot(r, z - c), math.hypot(r, z + c)
        return (1.0 + nu) / (8.0 * math.pi * e_solo * (1.0 - nu)) * (
            (3 - 4 * nu) / r1 + (8 * (1 - nu) ** 2 - (3 - 4 * nu)) / r2 + (z - c) ** 2 / r1 ** 3
            + ((3 - 4 * nu) * (z + c) ** 2 - 2 * c * z) / r2 ** 3 + 6 * c * z * (z + c) ** 2 / r2 ** 5)
    cs = (np.arange(4000) + 0.5) * L / 4000
    esperado = 300.0 * np.mean([mindlin(c, L) - mindlin(c, 20.0) for c in cs])
    [e] = grupo([(0.0, 0.0)], 300.0)
    assert e.recalque == pytest.approx(esperado + 300.0 * L / (2.0 * e.fuste.ea), rel=1e-3)


def test_modulo_da_camada_pela_leitura_do_metro():
    """N cai de 10 para 4 logo abaixo da ponta: E = 50 kgf/cm² em todo o solo que recalca, dez vezes menor."""
    fraco = Perfil("S", furo().camadas, tuple((z, n if z <= L else 4.0) for z, n in furo().spt))
    [a], [b] = grupo([(0.0, 0.0)], 300.0), grupo([(0.0, 0.0)], 300.0, fraco)
    fuste = 300.0 * L / (2.0 * a.fuste.ea)
    assert b.recalque - fuste == pytest.approx(10.0 * (a.recalque - fuste), rel=1e-6)


def test_bloco_com_ponta_em_carga():
    """Bloco excêntrico: a estaca mais carregada passa da resistência lateral e a outra não. Equilíbrio, e as forças de cada uma na sua lei."""
    es = grupo([(-0.6, 0.0), (0.6, 0.0)], 700.0, my=90.0)
    assert [e.carga for e in es] == pytest.approx([275.0, 425.0])
    assert forcas_no_solo(es[0])[-1] == pytest.approx(275.0 / 8.0)
    assert forcas_no_solo(es[1])[-1] == pytest.approx(LATERAL / 8.0 + 425.0 - LATERAL)
    # simétrico de quatro: cargas iguais, com e sem ponta
    for n in (1200.0, 2400.0):
        quatro = grupo([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], n)
        assert [e.carga for e in quatro] == pytest.approx([n / 4.0] * 4)
        assert sum(forcas_no_solo(quatro[0])) == pytest.approx(n / 4.0)


def lei_do_bloco(pos, n, mx, my, vizinhas=()):
    """Resíduo do bloco: recalque de cada cabeça = a dela sozinha mais o que cada vizinha comprimida lhe causa, num plano. As
    duas parcelas saem de estacas isoladas, com e sem uma vizinha com aquela carga: sem o bloco rígido."""
    es = grupo(pos, n, mx=mx, my=my, topo=1.0, vizinhas=vizinhas)
    p = np.array([e.carga for e in es])
    assert (p.sum(), p @ [y for _x, y in pos], p @ [x for x, _y in pos]) == pytest.approx((n, mx, my), abs=1e-6)

    def causa(q, r):
        if r == 0.0:
            return math.copysign(1.0, q) * grupo([(0.0, 0.0)], abs(q), topo=1.0)[0].recalque
        if q <= 0.0:
            return 0.0
        base, com = (grupo([(0.0, 0.0)], 100.0, topo=1.0, vizinhas=v)[0].recalque for v in ((), [(r, 0.0, q)]))
        return com - base
    w = np.array([sum(causa(q, math.dist(a, b)) for q, b in zip(p, pos)) for a in pos])
    assert [e.recalque for e in es] == pytest.approx(w, rel=1e-6)
    eixos = np.array([[1.0, y, x] for x, y in pos])
    assert eixos @ np.linalg.lstsq(eixos, w, rcond=None)[0] == pytest.approx(w, rel=1e-6)
    return p


@pytest.mark.parametrize("n, my", [(3 * 452.4, 0.0), (3 * 452.4, 200.0), (1100.0, 150.0), (600.0, 900.0)])
def test_tres_em_linha_com_a_ponta_em_carga(n, my):
    """Hiperestático, a cabeça a 1 m da boca: cargas no plano e na lei de cada estaca, com pontas em carga e, no último, uma tracionada.
    Os números do primeiro vêm de uma conta à parte, por bisseção, com a ponta em 6 anéis (SE.9c, D-2796); com 40 anéis, a regra anterior,
    a mesma conta dá 455,0 e 447,2."""
    p = lei_do_bloco([(-1.2, 0.0), (0.0, 0.0), (1.2, 0.0)], n, 0.0, my)
    assert p.max() > LATERAL
    if not my:
        assert p == pytest.approx([455.3, 446.6, 455.3], abs=0.1)


def test_nove_estacas_com_a_ponta_em_carga():
    pos = [(1.2 * i, 1.2 * j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for my in (0.0, 700.0):
        p = lei_do_bloco(pos, 9 * 420.0, 0.0, my)
        assert p.min() < LATERAL < p.max()


def test_solo_fraco_avisa_na_tensao_basica():
    assert "fraco" in rasas.calcular(furo(n=2), 2.0, 2.0, 1.0).avisos[0]
    assert not rasas.calcular(furo(n=10), 2.0, 2.0, 1.0).avisos


def test_vizinhas_com_ponta_em_carga():
    """A vizinha de 600 kN causa mais que o dobro do recalque da de 300 kN: a parcela que desce à ponta recalca mais, por kN, que o atrito."""
    so = grupo([(0.0, 0.0)], 300.0)[0].recalque
    com = grupo([(0.0, 0.0)], 300.0, vizinhas=[(1.5, 0.0, 600.0)])[0].recalque
    leve = grupo([(0.0, 0.0)], 300.0, vizinhas=[(1.5, 0.0, 300.0)])[0].recalque
    assert leve - so < com - so
    assert com - so > 2.0 * (leve - so)


def test_carga_acima_da_ruptura_avisa():
    assert "ruptura" in grupo([(0.0, 0.0)], LATERAL + PONTA + 10.0)[0].avisos[0]
    assert not any("ruptura" in a for a in grupo([(0.0, 0.0)], LATERAL + PONTA - 10.0)[0].avisos)


@pytest.mark.parametrize("solo, n, e, nh", [("Areia", 4, 50, 225), ("Areia", 5, 200, 250), ("Areia", 7, 200, 300), ("Areia", 20, 700, 500),
                                          ("Argila", 1, 10, 75), ("Argila", 3, 20, 150), ("Argila", 5, 20, 250), ("Argila", 12, 80, 500)])
def test_faixas_do_nspt(solo, n, e, nh):
    """n_h: 300 e 500 tf/m⁴ nos centros das faixas de 200 a 400 e de 400 a 600 da areia; 150, 300 e 500 nos da argila; o resto linear."""
    par = padrao.parametros(D)
    assert par.modulo_do_solo(solo, n)[0] == pytest.approx(e * KGF2)
    assert par.coeficiente_horizontal(solo, n, 2.0) == pytest.approx(2.0 * nh * TF)


def test_mola_horizontal_leva_o_metro_acima():
    """Areia N = 7, nó a 3 m, Ø 40: 300 · 3 · 0,40 · 1 = 360 tf/m."""
    nos = grupo([(0.0, 0.0)], 100.0, furo(n=7.0))[0].fuste.nos
    assert nos[0].kh == 0.0 and nos[3].kh == pytest.approx(360.0 * TF)


def test_tensao_basica_na_areia_e_na_argila():
    """Areia N = 20: 4 kgf/cm²; B = 3 m: × (1 + 1,5/8) = 4,75 → CRV 9,5 kgf/cm³; B = 1 m: × 0,8125 = 3,25 → 6,5. Argila N = 12:
    2 kgf/cm² → 4,0; em 4 × 5 m, × √(10/20) = 1,4142 → 1,3 + 2,7·(0,9142/1,5) = 2,9456."""
    def crv(b, l, **k):
        return rasas.calcular(furo(**k), b, l, 1.0).kv / KGF3
    assert crv(3.0, 5.0, n=20) == pytest.approx(9.5)
    assert crv(1.0, 1.0, n=20) == pytest.approx(6.5)
    assert crv(20.0, 20.0, n=20) == pytest.approx(20.0)            # a largura para em 10 m
    assert crv(2.0, 3.0, n=12, solo="Argila") == pytest.approx(4.0)
    assert crv(4.0, 5.0, n=12, solo="Argila") == pytest.approx(2.9456, abs=1e-4)
    rocha = Perfil("R", (CamadaSolo(0.0, 9.0, pm.ROCHA_ALTERADA),), ((1.0, 50.0),))
    assert rasas.calcular(rocha, 2.0, 2.0, 1.0).kv == pytest.approx(30.0 * KGF3)


def test_tubulao_pela_tensao_basica():
    """Base Ø 2 m na areia N = 20: lado equivalente 1,7725 m, 4·(1 − 1,5·0,2275/8) = 3,8294 kgf/cm² → 1,3 … 8: 7,6587 kgf/cm³."""
    t = profundas.tubulao(furo(n=20), 0.8, 2.0, 0.0, 8.0)
    assert t.nos[-1].kz == pytest.approx(7.6587 * KGF3 * math.pi, rel=1e-4)
