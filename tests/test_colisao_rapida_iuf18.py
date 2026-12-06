"""IU.F18 (06/12/2026): ferros em 3D sem travar a tela. As contas da verificação de colisões ficaram mais curtas e
guardadas, com o mesmo resultado bit a bit: aqui o oráculo é a conta antiga, escrita de novo no teste."""
import math
import random

from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import distancia as dist
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc


def _dist_antiga(arco, a, b) -> float:
    """A conta de antes do IU.F18 (arco.ponto + dist.segmentos com o segmento degenerado), passo a passo."""
    passo = 2.0 * math.acos(1.0 - 1e-5 / arco.raio) if arco.raio > 1e-5 else math.pi
    n = max(2, math.ceil(arco.angulo / passo))

    def ponto(fi):
        c, s = math.cos(fi), math.sin(fi)
        return tuple(arco.centro[k] + arco.raio * (c * arco.e1[k] + s * arco.e2[k]) for k in range(3))

    def f(fi):
        q = ponto(fi)
        return dist.segmentos(q, q, a, b)[0]
    vals = [f(arco.angulo * i / n) for i in range(n + 1)]
    i = min(range(n + 1), key=vals.__getitem__)
    lo, hi = arco.angulo * max(i - 1, 0) / n, arco.angulo * min(i + 1, n) / n
    g = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(60):
        m1, m2 = hi - g * (hi - lo), lo + g * (hi - lo)
        if f(m1) <= f(m2):
            hi = m2
        else:
            lo = m1
    return min(vals[i], f((lo + hi) / 2.0))


def _arcos():
    gerador = random.Random(18)
    saida = []
    for _ in range(40):
        pts = tuple(tuple(gerador.uniform(-0.5, 0.5) for _k in range(3)) for _j in range(3))
        b = b3.Barra3D("b", pts, gerador.choice((6.3, 10.0, 16.0, 25.0)))
        try:
            saida += [t for t in b3.curva(b) if isinstance(t, b3.Arco)]
        except ValueError:
            pass
    return saida


def test_distancia_do_arco_igual_bit_a_bit():
    gerador = random.Random(7)
    arcos = _arcos()
    assert len(arcos) > 20
    for arco in arcos:
        for _ in range(5):
            a = tuple(gerador.uniform(-0.6, 0.6) for _k in range(3))
            b = tuple(gerador.uniform(-0.6, 0.6) for _k in range(3))
            assert oc._dist_arco_segmento(arco, a, b).hex() == _dist_antiga(arco, a, b).hex()
        a = tuple(gerador.uniform(-0.6, 0.6) for _k in range(3))       # segmento degenerado num ponto
        assert oc._dist_arco_segmento(arco, a, a).hex() == _dist_antiga(arco, a, a).hex()


def test_ponto_do_arco_igual_bit_a_bit():
    for arco in _arcos():
        for fi in (0.0, arco.angulo / 3.0, arco.angulo):
            c, s = math.cos(fi), math.sin(fi)
            antigo = tuple(arco.centro[k] + arco.raio * (c * arco.e1[k] + s * arco.e2[k]) for k in range(3))
            assert [x.hex() for x in arco.ponto(fi)] == [x.hex() for x in antigo]


def test_curva_guardada_devolve_copia():
    b = b3.Barra3D("e", ((0.0, 0.0, 0.0), (0.3, 0.0, 0.0), (0.3, 0.2, 0.0)), 10.0)
    c1 = b3.curva(b)
    c1.clear()                                   # quem recebe pode mexer na lista: a guardada não muda
    assert b3.curva(b) == b3._curva(b) and len(b3.curva(b)) == 3


def test_base_do_prisma_e_produto_escalar():
    h = hp.Prisma("v", ((0.0, 0.0), (0.2, 0.0), (0.2, 0.5), (0.0, 0.5)), 4.0, eixo_u=(0.0, 2.0, 0.0),
                  eixo_v=(0.0, 0.0, 3.0))
    u = tuple(x / math.sqrt(sum(y * y for y in h.eixo_u)) for x in h.eixo_u)
    v = tuple(x / math.sqrt(sum(y * y for y in h.eixo_v)) for x in h.eixo_v)
    assert h.base == (u, v, hp._cross(u, v)) and h.base is h.base
    gerador = random.Random(3)
    for _ in range(200):
        a = tuple(gerador.uniform(-1e3, 1e3) for _k in range(3))
        b = tuple(gerador.uniform(-1e-3, 1e-3) for _k in range(3))
        assert hp._dot(a, b).hex() == sum(a[k] * b[k] for k in range(3)).hex()     # sum() compensado, os mesmos bits


def test_solidos_guardados_por_barra():
    b = b3.Barra3D("e", ((0.0, 0.0, 0.0), (0.3, 0.0, 0.0), (0.3, 0.2, 0.0)), 10.0)
    h = hp.Prisma("p", ((0.0, 0.0), (0.2, 0.0), (0.2, 0.2), (0.0, 0.2)), 3.0)
    s1, s2 = cn.solidos([b], [h]), cn.solidos([b], [h])
    assert s1[0] is s2[0] and s1[1] is s2[1]
    novo = b3.Barra3D("e", ((0.0, 0.0, 0.0), (0.3, 0.0, 0.0), (0.3, 0.2, 0.0)), 10.0)    # objeto novo: refaz
    assert cn.solidos([novo])[0] == s1[0]
