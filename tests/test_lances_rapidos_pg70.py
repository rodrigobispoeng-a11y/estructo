"""PG.70: as contas baratas de cada arranjo do lance (espaçamento livre, vizinhas no perímetro, forma da seção, catálogo
poligonal e chave do conteúdo) dão exatamente o mesmo que a conta direta, escrita aqui por extenso."""
from __future__ import annotations

import math
import random
from dataclasses import replace

import numpy as np

from estructo.concreto.secao import integracao
from estructo.concreto.secao.geometria import Barra, SecaoConcreto, area_assinada
from estructo.concreto.secao.materiais import Aco, Concreto
from estructo.pilares import verificacao as vf
from estructo.pilares.arranjo_poligonal import _catalogo_poligonal, catalogo_poligonal
from estructo.pilares.arranjos import ArranjoRetangular


def _arranjos():
    rnd = random.Random(70)
    for _ in range(120):
        b, h = rnd.choice((0.2, 0.3, 0.45)), rnd.choice((0.4, 0.9, 1.7))
        a = ArranjoRetangular(rnd.randint(2, 5), rnd.randint(2, 14), rnd.choice((10.0, 16.0, 25.0)))
        yield b, h, a.barras(b, h, cobrimento=0.03, estribo_mm=5.0)
    for _ in range(60):                                      # posições quaisquer, com repetidas
        bs = [Barra(rnd.uniform(-0.1, 0.1), rnd.uniform(-0.3, 0.3), rnd.choice((10.0, 20.0)))
              for _ in range(rnd.randint(2, 12))]
        yield 0.3, 0.8, bs + bs[:1]


def test_menor_livre_e_vizinhas_iguais_a_conta_direta():
    for _b, _h, barras in _arranjos():
        ref, par = math.inf, None
        for i, a in enumerate(barras):
            for c in barras[i + 1:]:
                livre = math.hypot(a.x - c.x, a.y - c.y) * 1000.0 - (a.bitola_mm + c.bitola_mm) / 2.0
                if livre < ref:
                    ref, par = livre, (a, c)
        v, p = vf._menor_livre(barras)
        assert v == ref and p[0] is par[0] and p[1] is par[1]
        xy = np.array([(q.x, q.y) for q in barras])
        if len(xy) >= 3:
            casco = vf._casco(xy, colineares=True)
            idx = [int(np.argmin(np.hypot(xy[:, 0] - q[0], xy[:, 1] - q[1]))) for q in casco]
            assert vf._vizinhas_no_perimetro(barras) == [(idx[i], idx[(i + 1) % len(idx)]) for i in range(len(idx))]


def _l(perna=0.2):
    return SecaoConcreto(Concreto(30.0), [[(0, 0), (0.8, 0), (0.8, perna), (0.2, perna), (0.2, 0.9), (0, 0.9)]])


def test_forma_guardada_pelo_conteudo_do_contorno():
    vf._FORMAS.clear()
    ret = SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.7)
    for s, bmin, convexa in ((ret, 0.2, True), (_l(), 0.2, False), (_l(0.15), 0.15, False), (ret, 0.2, True)):
        c, b, ac = vf._forma(s)
        assert c is convexa and math.isclose(b, bmin, rel_tol=1e-12) and ac == s.area
    assert len(vf._FORMAS) == 3
    # um anel a mais como furo ou como contorno não se confunde
    f = [(-0.02, -0.1), (0.02, -0.1), (0.02, 0.1), (-0.02, 0.1)]
    com_furo = SecaoConcreto(Concreto(30.0), ret.contornos, [f])
    dois = SecaoConcreto(Concreto(30.0), [*ret.contornos, com_furo.furos[0]])
    assert vf.chave_dos_aneis(com_furo) != vf.chave_dos_aneis(dois)


def test_catalogo_poligonal_guardado_e_uma_lista_nova_a_cada_pedido():
    kw = dict(cobrimento=0.03, estribo_mm=5.0, dmax_agregado_mm=19.0)
    for perna in (0.2, 0.25):
        s = _l(perna)
        ref = _catalogo_poligonal(s, bitolas=(12.5, 16.0, 20.0), **kw)
        a = catalogo_poligonal(s, bitolas=(12.5, 16.0, 20.0), **kw)
        assert a == ref and a
        a.clear()
        assert catalogo_poligonal(s, bitolas=[12.5, 16.0, 20.0], **kw) == ref
    assert catalogo_poligonal(s, bitolas=(12.5,), **kw) != ref
    assert catalogo_poligonal(s, bitolas=(12.5, 16.0, 20.0), **{**kw, "cobrimento": 0.04}) != ref


def test_chave_do_conteudo_distingue_o_que_muda_a_conta():
    c = Concreto(30.0)
    b = [Barra(-0.05, -0.2, 16.0), Barra(0.05, 0.2, 16.0)]
    s = SecaoConcreto.retangular(c, 0.2, 0.5, b)
    igual = SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [replace(q, aco=Aco()) for q in b])
    chave = integracao._conteudo(s)
    assert chave is not None
    outras = [replace(s, barras=x) for x in (
        b[:1], b[::-1], [b[0], replace(b[1], bitola_mm=20.0)], [b[0], replace(b[1], x=0.051)],
        [b[0], replace(b[1], aco=Aco(fyk=600.0))], [replace(b[0], aco=Aco(fyk=600.0)), b[1]])]
    outras += [replace(s, concreto=Concreto(35.0)), replace(s, divisoes_malha=20),
               replace(s, descontar_concreto_nas_barras=False), SecaoConcreto.retangular(c, 0.2, 0.51, b)]
    chaves = [integracao._conteudo(x) for x in outras]
    assert chave not in chaves and len(set(chaves)) == len(chaves)
    # a mesma seção com os mesmos valores divide (ou, no pior caso, refaz) os dados: a conta é a mesma
    p = integracao.PlanoDeformacao(1e-3, 2e-3, 1e-3)
    assert integracao.esforcos(s, p).n == integracao.esforcos(igual, p).n


def test_area_e_contorno_fechado():
    rnd = random.Random(7)
    for n in (3, 4, 6, 12, 128):
        p = np.array([(math.cos(2 * math.pi * k / n) * rnd.uniform(0.5, 1), math.sin(2 * math.pi * k / n))
                      for k in range(n)])
        x, y = p[:, 0], p[:, 1]
        assert area_assinada(p) == 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
        fechado = SecaoConcreto(Concreto(30.0), [np.vstack([p, p[:1] + 1e-9])])
        assert len(fechado.contornos[0]) == n
