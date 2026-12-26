"""PG.40 (11/12/2026): recortes, contornos, perímetros, d no contorno e varredura da flexão das sapatas guardados pelo
valor. Oráculo: a conta direta (sem memória) dá o mesmo resultado bit a bit; chaves distinguem 0.0 de −0.0 e 0 de 0.0."""
from types import SimpleNamespace

import numpy as np

from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc import forma as fm


def _pilar(x=0.1, y=-0.05, bx=0.2, by=0.4):
    pol = [(x-bx/2, y-by/2), (x+bx/2, y-by/2), (x+bx/2, y+by/2), (x-bx/2, y+by/2)]
    return SimpleNamespace(x=x, y=y, bx=bx, by=by, poligono=pol)


def test_chave_pontos_distingue_sinal_do_zero_e_tipo():
    assert fm.chave_pontos([(0.0, 1.0)]) != fm.chave_pontos([(-0.0, 1.0)])
    assert fm.chave_pontos([(0, 1.0)]) != fm.chave_pontos([(0.0, 1.0)])
    assert fm.chave_pontos([(0.5, 1.0)]) == fm.chave_pontos([(0.5, 1.0)])
    assert fm.chave_pontos([(1.0, 2.0)], [(3.0, 4.0)]) != fm.chave_pontos([(1.0, 2.0), (3.0, 4.0)])


def test_recorte_contorno_e_perimetro_iguais_a_conta_direta():
    dz._RECORTES.clear()
    p = _pilar()
    ativo = [(-1.2, -0.9), (1.2, -0.9), (1.2, 0.4), (-1.2, 0.9)]
    for a in (0.05, 0.31, 0.62):
        poly = dz.contorno_offset(p, a)
        assert poly == dz.offset_convexo(p.poligono, a, 16)
        poly.append((9.0, 9.0))                              # a lista devolvida é nova: mexer nela não muda a guardada
        assert dz.contorno_offset(p, a) == dz.offset_convexo(p.poligono, a, 16)
        poly = dz.offset_convexo(p.poligono, a, 16)
        for _ in range(2):
            assert dz._momentos_recorte(ativo, poly) == dz._momentos(dz._clip_convex(ativo, poly))
            assert dz.perimetro(poly, p, 2.4, 1.8, True) == dz._perimetro(poly, p, 2.4, 1.8, True)
            assert dz.perimetro(poly, p, 2.4, 1.8, False) == dz._perimetro(poly, p, 2.4, 1.8, False)


def test_varredura_da_flexao_igual_a_conta_direta():
    dz._VARREDURAS.clear()
    dz._MEMORIA_FLEXAO.clear()
    mat = SimpleNamespace(fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15, fcd=30e3/1.4, fyd=500e3/1.15)
    u = np.linspace(-1., 1., 61)
    t = np.minimum(0.6, 0.25+0.35*(1-np.abs(u))/0.8)
    for Md in (50., 180., 400.):
        guardado = dz._armadura_flexao_secao(Md, u, t, 0.55, mat)
        dz._VARREDURAS.clear()
        direto = dz._armadura_flexao_secao(Md, u, t, 0.55, mat)
        assert repr(guardado) == repr(direto)
    assert len(dz._VARREDURAS) == 1                          # a varredura depende só da seção, não de Md
