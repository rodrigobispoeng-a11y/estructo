"""MET.34 com o perfil curvo (AS.4c) e com a terça de transpasse (MET.9i)."""
from __future__ import annotations

import math

import pytest
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra

from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import vistas_trabalho as vt


def curva(g, lado, nome="C1"):  # noqa: F811
    b = barra(g, nome, (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    b.flecha, b.curva_para = 1.0, lado
    return b


def novas(dif):
    return [e.objeto for e in dif.criados if e.tipo == "BarraMetalica"]


def meio(b):
    return bm.ponto_em(b, bm.desenvolvimento(b) / 2)


@pytest.mark.parametrize("lado", bm.LADOS_DA_CURVA)
def test_o_arco_gira_e_se_espelha_no_espaco(g, lado):  # noqa: F811
    """O meio do arco vai para onde a isometria leva o meio do original: (x, y, z) → (−y, x, z), (x, −z, y) e, no espelho em y = 2, (x, 4 − y, z)."""
    b = curva(g, lado)
    x, y, z = meio(b)
    for u, v, vai in (((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (-y, x, z)), ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (x, -z, y))):
        [n] = novas(aj.girar(g.e, [b.id], vt.VistaTrabalho("e", (0.0, 0.0, 0.0), u, v), math.pi / 2, 1))
        assert meio(n) == pytest.approx(vai, abs=1e-6)
    plano = vt.VistaTrabalho("p", (0.0, 2.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    [n] = novas(aj.espelhar(g.e, [b.id], plano))
    assert meio(n) == pytest.approx((x, 4 - y, z), abs=1e-6)


def test_o_curvo_se_estende_no_arco_e_recusa_o_que_e_da_reta(g):  # noqa: F811
    """Corda 6 e flecha 1: 10·asen(0,6) = 6,435 m no arco; a ponta 0,10 m adiante dá 6,535 m."""
    b = curva(g, bm.ACIMA)
    outra = barra(g, "B2", (26.0, 0.0, 10.0), (30.0, 0.0, 10.0), W310)
    [n] = [e.depois for e in aj.estender(g.e, b.id, 1, distancia=0.10).alterados]
    assert bm.comprimento_montado(n) == pytest.approx(10 * math.asin(0.6) + 0.10)
    for f in (lambda: aj.estender(g.e, b.id, 1, outra.id), lambda: ee.dividir(g.e, [b.id], 2), lambda: ee.unir(g.e, [b.id, outra.id]),
              lambda: ee.mover_ponta(g.e, b.id, 1, (27.0, 0.0, 10.0)), lambda: ee.definir_comprimento(g.e, b.id, 7.0),
              lambda: ee.cortar_por_linha(g.e, [b.id], (23.0, -5.0), (23.0, 5.0), (25.0, 0.0))):
        with pytest.raises(cm.ComandoRecusado, match="perfil curvo"):
            f()


def test_dividir_leva_o_transpasse_para_o_pedaco_dele(g):  # noqa: F811
    """O transpasse a 4 m do começo da terça de 6 m fica a 1 m do começo da segunda metade."""
    b = barra(g, "T1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    b.transpasses = ((4.0, 0.3, 0.4),)
    dif = ee.dividir(g.e, [b.id], 2)
    pedacos = [*novas(dif), *(e.depois for e in dif.alterados if e.tipo == "BarraMetalica")]
    assert sorted((round(p.inicio[0], 6), p.transpasses) for p in pedacos) == [(20.0, ()), (23.0, ((1.0, 0.3, 0.4),))]
    outra = barra(g, "T2", (26.0, 0.0, 10.0), (30.0, 0.0, 10.0), W310)          # MET.9w: a união os mantém; em x = 26 m não há apoio
    dif = ee.unir(g.e, [b.id, outra.id])
    assert dif.alterados[0].depois.transpasses == ((4.0, 0.3, 0.4),) and dif.alterados[0].depois.fim == (30.0, 0.0, 10.0)
