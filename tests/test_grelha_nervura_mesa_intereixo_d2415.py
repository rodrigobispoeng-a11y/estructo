"""D-2415 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria VI.11c, Piso 1; dados só no material privado).

No .GRE do TQS toda barra de nervura da laje nervurada (Atex 610, h = 0,30, capa 5) é a seção 7 (T do intereixo
inteiro, I = 5,556E-4 m⁴, mesa 0,61), 1162 barras, também onde a largura tributária é menor que o intereixo: a nervura
x = 11,743 entre a faixa y = 11,818 e a V2 (a linha da ponta do P11 girado fica a 7 cm: largura tributária 0,343), a
x = 12,352 do outro lado (0,587), a x = 6,257 junto do P2 girado, a x = 5,648 e 12,352 junto da V1 e as y = 5,695 e
6,305 junto das V3 e V4 (barras 1287, 1329, 1017/1018, 973, 1303, 342, 417 do .GRE, todas seção 7). O Estructo
escalava a T pela largura tributária (Iy 3,13E-4 na x = 11,743), a nervura levava menos carga da V2 ao pilar e a reação
da V2 no P11 ficava 11 % abaixo (−41,3 × −46,7 kN; com a regra, −44,5). Critério
`grelha_nervura_mesa_minima_intereixo` (1, como o TQS; 0 escala a T). Fica escalada a linha fora do eixo das nervuras
e a que corre por dentro de uma viga paralela (faixa de borda junto da face, `test_flechas_grelha_nl`); a mesa MAIS
LARGA que o intereixo junto da faixa de borda (D-2358, L9 da obra-padrão: 0,662) também fica.

Caso: o Piso 1 do modelo de geometria montado pelo próprio Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
Oráculo pelo .GRE acima: com o critério, nenhuma T de nervura mais estreita que o intereixo (0,6095) e a barra da
x = 11,743 entre y = 11,8175 e 11,925 com a mesma Iy das nervuras correntes; sem ele, essa barra com 0,343 e Iy
escalada (× 0,343/0,6095).
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pontos
from tools.obra_padrao_geo_tqs import projeto_geometria

INTEREIXO = 0.6095


def _nervuras(valor):
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    if valor is not None:
        proj.criterios.append(Criterio("grelha_nervura_mesa_minima_intereixo", valor, "edifício", ed.id))
    s = _gerar(proj, ed, pav)
    assert s.erros == []
    secoes = {x.id: x for x in s.secoes}
    saida = []
    for b in _de_tipo(s, "grelha_laje"):
        sec = secoes[b.secao_id]
        if sec.forma == "T_nervura":
            saida.append((_pontos(s, b), dict(sec.dimensoes)["largura"], sec.iy))
    return saida


def _iy_corrente(nervuras):
    return next(iy for _p, larg, iy in nervuras if abs(larg - INTEREIXO) < 1e-6)


def _junto_do_p11(nervuras):
    return next((larg, iy) for ((xa, ya), (xb, yb)), larg, iy in nervuras
                if abs(xa - 11.74275) < 1e-4 and abs(xb - 11.74275) < 1e-4 and {round(ya, 4), round(yb, 4)} ==
                {11.8175, 11.925})


@pytest.fixture(scope="module")
def nervuras():
    return {v: _nervuras(v) for v in (0.0, None)}


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_nervura_mesa_minima_intereixo"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_sem_o_criterio_a_t_e_escalada_pela_largura_tributaria(nervuras):
    nerv = nervuras[0.0]
    larg, iy = _junto_do_p11(nerv)
    assert larg == pytest.approx(0.3433, abs=1e-4)
    assert iy == pytest.approx(_iy_corrente(nerv) * larg / INTEREIXO, rel=1e-3)


def test_com_o_criterio_a_t_e_a_do_intereixo_inteiro(nervuras):
    nerv = nervuras[None]                       # padrão: ligado
    assert all(larg >= INTEREIXO - 1e-6 for _p, larg, _iy in nerv)
    larg, iy = _junto_do_p11(nerv)
    assert larg == pytest.approx(INTEREIXO) and iy == pytest.approx(_iy_corrente(nerv))
    # as outras T não mudam (mesmo número de barras de nervura)
    assert len(nerv) == len(nervuras[0.0])
