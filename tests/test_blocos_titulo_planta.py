"""Regra do título «PLANTA» em TODOS os blocos (1, 2 e 4+ estacas), pedido do Eng. Rodrigo em 21/11/2026, reforçado em
22/11/2026 («registre isso para não esquecermos mais e que seja aplicado para todos os blocos»).

Oráculo (a regra escrita, conferida pelas caixas dos textos, sem depender do código que as posiciona):
- «PLANTA» começa na face esquerda da forma (x do canto de baixo à esquerda = menor x do contorno);
- fica logo acima da planta: acima de todos os textos da planta que estão sobre a forma (faixas, «3 N3»), a no
  máximo 4·t de folga, e abaixo do nome do bloco e da «(ESCALA 1:25)»;
- não encosta no símbolo de corte de cima (marca B): as caixas não se cruzam, com 1 mm de papel de folga.
"""
import math

import pytest

from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
from estructo.aplicacoes import bloco_maior_desenho as bm
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_MM
from estructo.fundacoes.blocos import armacao as ar


def _uma():
    import tests.test_blocos_uma_estaca_desenho as tu
    b, _arm, doc = tu._doc()
    return b, doc


def _duas():
    import tests.test_blocos_duas_estacas as t2
    b = t2._be25()
    return b, b2.documento(b, ar.armar_duas_estacas(b, t2.NEC, ar.Parametros(bitola_min_inferior=16)))


def _tres_em_linha():
    import tests.test_blocos_catalogo_24 as tc
    b = tc._sb1()
    nec = ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, 2.0),))
    return b, b2.documento(b, ar.armar_bloco(b, nec))


def _maior():
    import tests.test_blocos_maior as tm
    b = tm._b10()
    return b, bm.documento(b, ar.armar_bloco(b, tm.NEC))


def _grade():
    """3 × 3 em grade (D-480): faixas pelos tirantes da treliça sobre as linhas de estacas."""
    import tests.test_blocos_grade_tirantes as tg
    from dataclasses import replace
    b = replace(tg._bloco(3, 3), id="B9")          # nome diferente da marca de corte «B»
    tre = tg._calc(b, N=9000.0)
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                          faixas=tuple(ar.Faixa(d, p, a) for (d, p), a in sorted(ar.linhas_tirantes(tre).items())))
    return b, bm.documento(b, ar.armar_bloco(b, nec))


def _livre():
    """Q.9j: bloco livre de 6 estacas (contorno poligonal da D-483), detalhe dos poligonais."""
    import tests.test_blocos_livre as tl
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    b = tl._contrato()
    return b, bp.documento(b, ar.armar_bloco(b, ar.Necessidades()))


def _comum():
    import tests.test_blocos_desenho as td
    return td._doc()


def _caixa(a, mm):
    """Caixa do texto: a anotação guarda o canto de baixo à esquerda (já girado), largura pela letra média."""
    w = len(a.texto) * sd.LARGURA_LETRA * a.altura_texto * mm
    h = a.altura_texto * mm
    x, y = a.pontos[0]
    if abs(a.angulo) < 1e-9:
        return x, y, x + w, y + h
    assert a.angulo == pytest.approx(math.pi / 2)
    return x - h, y, x, y + w


@pytest.mark.parametrize("fabrica", [_uma, _duas, _tres_em_linha, _maior, _grade, _livre, _comum],
                         ids=["1 estaca", "2 estacas", "3 em linha", "B10", "grade 3x3", "livre", "B4"])
def test_planta_na_face_esquerda_logo_acima_da_planta(fabrica):
    b, doc = fabrica()
    mm = doc.aplicacao["escala"] / 1000.0
    t = bd.TEXTO_MM * mm
    xs = [p[0] for p in b.contorno]
    ys = [p[1] for p in b.contorno]
    x0, x1, y1 = min(xs), max(xs), max(ys)
    textos = [(o.nivel, o.anotacao) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    (planta,) = [a for _n, a in textos if a.texto == "PLANTA"]
    px0, py0, px1, py1 = _caixa(planta, mm)
    assert px0 == pytest.approx(x0)

    # acima de todos os textos da planta sobre a forma, logo acima (não flutuando)
    sobre = [_caixa(a, mm) for n, a in textos
             if n not in (bd.N_CORTE, bd.N_TITULO, bd.N_VISTAS) and x0 - 1e-9 <= a.pontos[0][0] <= x1
             and a.pontos[0][1] > y1]
    # faixas de distribuição horizontais sobre a forma: o texto da faixa vai acima da linha (afastamento + altura)
    for o in doc.objetos:
        fx = o.ferro.faixa if o.ferro is not None else None
        if fx is not None and abs(fx[0][1] - fx[1][1]) < 1e-9 and fx[0][1] > y1:
            sobre.append((0.0, 0.0, 0.0, fx[0][1] + (AFASTAMENTO_TEXTO_MM + bd.TEXTO_MM) * mm))
    topo = max([c[3] for c in sobre] + [y1])
    assert topo < py0 <= topo + 4 * t

    # nome e escala acima de tudo
    for nome in (b.id, f"(ESCALA 1:{doc.aplicacao['escala']})"):
        (a,) = [a for _n, a in textos if a.texto == nome]
        assert _caixa(a, mm)[1] > py1

    # sem encostar na marca B de cima: traço de 9 mm saindo de p para cima, letra à esquerda dele
    (letra,) = [a for n, a in textos if n == bd.N_CORTE and a.texto == "B" and a.pontos[0][1] > y1]
    lx0, ly0, lx1, ly1 = _caixa(letra, mm)
    xc = (lx0 + lx1) / 2 + bd.SIMB_LETRA_N_MM * mm           # o traço fica à direita da letra
    p_y = (ly0 + ly1) / 2 - bd.SIMB_LETRA_U_MM * mm          # ponto de partida do traço
    marca = (lx0, min(p_y, ly0), xc + bd.SIMB_TRI_MM * mm, p_y + bd.SIMB_TRACO_MM * mm)
    folga = 1.0 * mm
    separados = (px1 + folga <= marca[0] or marca[2] + folga <= px0
                 or py1 + folga <= marca[1] or marca[3] + folga <= py0)
    assert separados, f"«PLANTA» {(px0, py0, px1, py1)} encosta na marca B {marca}"
