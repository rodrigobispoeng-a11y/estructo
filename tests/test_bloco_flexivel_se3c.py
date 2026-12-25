"""SE.3c: bloco sobre estacas flexível, em malha.

Oráculos: a listagem do programa de referência num exemplo de fábrica com casos unitários (três estacas de 56 cm sob bloco de 352 × 112 × 40 cm),
a viga sobre apoios elásticos à mão e o bloco rígido como limite."""
import numpy as np
import pytest

from estructo.fundacoes.interacao import bloco_flexivel as bf
from estructo.fundacoes.interacao import discretizada as dz
from estructo.fundacoes.interacao.profundas import Fuste, MolaNo

QUADRADO = 0.15


def _pilar(x=0.0, y=0.0, a=QUADRADO):
    return [(x - a, y - a), (x + a, y - a), (x + a, y + a), (x - a, y + a)]


def _ret(lx, ly):
    return [(-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)]


# tf e m: o que a listagem usa
CRV = (0.0, 18.23, 27.44, 407.2, 544.6, 791.2, 693.4)
CRH = (0.0, 126.0, 308.0, 504.0, 821.3, 883.1, 1008.0)
EC = 2.8e6


def exemplo(e_bloco=EC, malha=True):
    fuste = Fuste(tuple(MolaNo(float(z), kv, kh) for z, (kv, kh) in enumerate(zip(CRV, CRH))), EC * 0.2463, EC * 0.004827)
    no, xs = (0.0, 0.0, 0.2), (-1.2, 0.0, 1.2)
    m = bf.malha(_ret(3.52, 1.12), 0.40, e_bloco, [no], [_pilar()], [(x, 0.0, 0.56) for x in xs], 0.0) if malha else None
    return dz.Subestrutura([dz.Estaca(x, 0.0, fuste, False) for x in xs], no, 0.0, m)


def no_plano(s, fx=0.0, fz=0.0, my=0.0):
    """Os deslocamentos do nó no plano das estacas alinhadas, que fora dele não se sustentam (a listagem prende o giro)."""
    u, gls = np.zeros(6), [0, 2, 4]
    u[gls] = np.linalg.solve(s.k[np.ix_(gls, gls)], (fx, fz, my))
    return u


def test_malha_do_programa_de_referencia():
    """11 × 11 divisões, 264 barras, oito nós sob o pilar e oito sob cada estaca."""
    m = exemplo().malha
    assert m.divisoes == (11, 11) and len(m.nos) == 4 + 144
    assert sum(not b.rigida for b in m.barras) == 264
    ligados = [sorted(b.j for b in m.barras if b.rigida and b.i == i) for i in range(4)]
    n = [[j - 4 for j in g] for g in ligados]
    assert n[0] == n[2] == [53, 54, 65, 66, 77, 78, 89, 90]
    assert n[1] == [38, 50, 61, 62, 73, 74, 86, 98]
    assert n[3] == [45, 57, 69, 70, 81, 82, 93, 105]


def test_carga_vertical_igual_a_da_listagem():
    """1 tf no pilar: 0,33, 0,35 e 0,33 tf; recalques das cabeças 0,0133 e 0,0142 cm, do nó do pilar 0,0142 e do canto 0,0127."""
    s = exemplo()
    u = no_plano(s, fz=-1.0)
    lado, meio = [0.33, 0.32, 0.32, 0.27, 0.19, 0.09], [0.35, 0.34, 0.34, 0.28, 0.21, 0.10]        # por metro, da cabeça à ponta
    for e, esperado in zip(s.esforcos(u), (lado, meio, lado)):
        assert e.n == pytest.approx(esperado, abs=0.0055)
    w = [100 * e.recalque[0] for e in s.esforcos(u)]
    assert w == pytest.approx([0.0133, 0.0142, 0.0133], abs=1.0e-4)
    assert -100 * u[2] == pytest.approx(0.0142, abs=1.0e-4)
    assert -100 * s.deslocamentos_da_malha(u)[4, 2] == pytest.approx(0.0127, abs=1.0e-4)


def test_carga_horizontal_e_momento_iguais_aos_da_listagem():
    """1 tf horizontal 0,8 m acima do nó do pilar: ele anda 0,1229 cm, as cabeças 0,1198 cm e as pontas −0,0206 cm; as estacas de fora sobem e
    descem 0,0172 cm. 1 tf·m: 0,0170 cm."""
    s = exemplo()
    u = no_plano(s, fx=1.0, my=0.8)
    a, b, c = s.esforcos(u)
    assert 100 * u[0] == pytest.approx(0.1229, rel=5e-3)
    assert [100 * e.ux[0] for e in (a, b, c)] == pytest.approx([0.1198] * 3, rel=5e-3)
    assert 100 * a.ux[-1] == pytest.approx(-0.0206, abs=1.5e-4)
    assert 100 * c.recalque[0] == pytest.approx(0.0172, rel=0.012) and a.recalque[0] == pytest.approx(-c.recalque[0])
    assert 100 * s.esforcos(no_plano(s, my=1.0))[2].recalque[0] == pytest.approx(0.0170, abs=1e-4)


def test_bloco_mole_e_bloco_duro():
    """Módulo muito alto: o bloco rígido. Muito baixo: a estaca do meio, embaixo do pilar, leva quase tudo."""
    rigido, duro, mole = exemplo(malha=False), exemplo(1e4 * EC), exemplo(1e-5 * EC)
    assert no_plano(duro, 1.0, -1.0, 0.5) == pytest.approx(no_plano(rigido, 1.0, -1.0, 0.5), rel=1e-3, abs=1e-9)
    a, b, c = (e.n[0] for e in mole.esforcos(no_plano(mole, fz=-1.0)))
    assert b > 0.99 and a == pytest.approx(c)


def test_viga_de_tres_apoios_a_mao():
    """Bloco estreito e comprido: viga de dois vãos a = 2,0 m sobre três molas k, carga no meio. A cabeça de
    fora desce w1 = P1/k e a do meio w2 = P2/k; w2 − w1 = P1·a³/(3·E·I), P2 = 1 − 2·P1."""
    k, a, b, h, e = 1.0e5, 2.0, 0.40, 0.40, 2.7e7
    fuste = Fuste((MolaNo(0.0, k, k, 0.0), MolaNo(1.0, 0.0, k)), 1e9, 1e6)
    # estacas de 1 cm, menores que a divisão: sem trecho rígido que encurte o vão
    m = bf._malha(((-2.0, -0.2), (1.0, 0.0)), (4.0, b), h, e, ((0.0, 0.0, 0.0),), (tuple(_pilar(a=0.004)),), tuple((x, 0.0, 0.05) for x in (-a, 0.0, a)), 0.0)
    s = dz.Subestrutura([dz.Estaca(x, 0.0, fuste, False) for x in (-a, 0.0, a)], (0.0, 0.0, 0.0), 0.0, m)
    f = a ** 3 / (3.0 * e * b * h ** 3 / 12.0)
    p1 = (1.0 / k) / (3.0 / k + f)
    cargas = [k * x.recalque[0] for x in s.esforcos(no_plano(s, fz=-1.0))]
    assert cargas == pytest.approx([p1, 1.0 - 2.0 * p1, p1], rel=0.01)


def quatro_afastadas(k=1.0, angulo=0.0):
    fuste = Fuste(tuple(MolaNo(float(z), 2.0e4 * k, 5.0e3 * k) for z in range(9)), 3.0e6, 3.0e4)
    c, s = np.cos(angulo), np.sin(angulo)

    def g(p):
        return float(5.0 + c * p[0] - s * p[1]), float(-3.0 + s * p[0] + c * p[1])
    pos, no = [g(p) for p in ((-1.0, -0.8), (1.0, -0.8), (1.0, 0.8), (-1.0, 0.8))], (*g((0.0, 0.0)), 0.0)
    m = bf.malha([g(p) for p in _ret(2.8, 2.4)], 0.50, 2.7e7, [no], [[g(p) for p in _pilar()]], [(*p, 0.40) for p in pos], -0.45)
    return dz.Subestrutura([dz.Estaca(*p, fuste) for p in pos], no, -0.45, m)


def test_peso_do_bloco_em_equilibrio_e_giro_sem_efeito():
    """O peso espalhado chega às estacas inteiro e por igual, com o pilar solto; o bloco girado 30° dá os mesmos resultados nos eixos dele."""
    s, r = quatro_afastadas(), quatro_afastadas(angulo=np.pi / 6)
    u = s.deslocamentos_do_peso(60.0)
    assert len(u) == 7 and [sum(n.kz * w for n, w in zip(e.fuste.nos, x.recalque)) for e, x in zip(s.estacas, s.esforcos(u))] \
        == pytest.approx([15.0] * 4, rel=1e-6)
    f = (10.0, 0.0, -500.0, 0.0, 30.0, 5.0)
    c, q = np.cos(np.pi / 6), np.sin(np.pi / 6)
    girada = (c * f[0], q * f[0], f[2], -q * f[4], c * f[4], f[5])
    for a, b in zip(s.esforcos(s.deslocamentos(f)), r.esforcos(r.deslocamentos(girada))):
        assert b.n == pytest.approx(a.n, rel=1e-5)
        assert np.hypot(b.ux, b.uy) == pytest.approx(np.hypot(a.ux, a.uy), rel=1e-5)


def test_deslocamentos_da_malha_ligam_o_pilar_as_cabecas():
    s = quatro_afastadas()
    u = s.deslocamentos((10.0, -4.0, -500.0, 20.0, 30.0, 5.0))
    d = s.deslocamentos_da_malha(u)
    assert d[0] == pytest.approx(u)
    for cabeca, nos in zip(d[1:5], s.deslocamentos_dos_nos(u)):
        assert nos[0] == pytest.approx(cabeca, abs=1e-12)


def test_contorno():
    assert bf.retangulo(_ret(3.0, 1.0))[2:] == pytest.approx((3.0, 1.0))
    assert bf.retangulo([(0.0, 0.0), (1.5, 0.0), (3.0, 0.0), (3.0, 1.0), (0.0, 1.0)])[2:] == pytest.approx((3.0, 1.0))    # ponto a mais no lado
    assert bf.retangulo(_ret(3.0, 1.0)[::-1]) is not None
    assert bf.retangulo([(0.0, 0.0), (3.0, 0.0), (1.5, 2.0)]) is None and bf.retangulo([(0.0, 0.0), (3.0, 0.0), (3.5, 1.0), (0.5, 1.0)]) is None
    assert (bf.divisoes(1.12, 0.56), bf.divisoes(3.52, 0.56), bf.divisoes(8.0, 0.40)) == (11, 11, 34)
    with pytest.raises(ValueError, match="retangular"):
        bf.malha([(0.0, 0.0), (3.0, 0.0), (1.5, 2.0)], 0.5, 2.7e7, [(0.0, 0.0, 0.0)], [], [(1.0, 0.5, 0.4)], 0.0)
