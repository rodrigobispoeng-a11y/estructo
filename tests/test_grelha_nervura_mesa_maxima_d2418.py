"""D-2418 (21/12/2026, .GRE do TQS V25; dados só no material privado).

No FOR0003M.GRE do Piso 1 do modelo de geometria (VI.11c) toda barra de nervura da laje nervurada (Atex 610, h = 0,30,
capa 5) é a seção 7 (T do intereixo, mesa 0,61, I = 5,556E-4 m⁴), também a nervura y = 0,819 sobre o P3 (barra 87,
x 11,743 → 12,352) e as da mesma linha junto da faixa maciça de borda y = 0,182 (barras 85, 86, 88, 89); no FOR0004M.GRE
do Piso 2 da obra-padrão, todas as 108 barras de nervura da L9 são a seção 24 (mesa 0,61), também as 28 junto da faixa
de borda. O Estructo alargava a mesa pela largura tributária: 0,924 sobre o P3 (Iy +51 %, a nervura puxava a carga
para o pilar: V1 R P3 −30,5 × −27,7 kN), 0,623 junto da faixa (+2,2 %) e 0,662 na L9 (+8,6 %). Critério
`grelha_nervura_mesa_maxima_intereixo` (1, como o TQS; 0 alarga a mesa).

Caso: o Piso 1 do modelo de geometria montado pelo próprio Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
Oráculo pelo .GRE acima: com o critério, nenhuma T de nervura com mesa diferente do intereixo (0,6095) no eixo das
nervuras e a barra sobre o P3 com a Iy das nervuras correntes; sem ele, essa barra com 0,924 (do eixo da faixa da ponta
do P3 na face y = 0,2 até a metade do intereixo acima: 0,819 − 0,2 + 0,6095/2 = 0,92375).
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
        proj.criterios.append(Criterio("grelha_nervura_mesa_maxima_intereixo", valor, "edifício", ed.id))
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


def _sobre_o_p3(nervuras):
    return next((larg, iy) for ((xa, ya), (xb, yb)), larg, iy in nervuras
                if abs(ya - 0.81925) < 1e-4 and abs(yb - 0.81925) < 1e-4 and abs(min(xa, xb) - 11.74275) < 1e-4
                and abs(max(xa, xb) - 12.35225) < 1e-4)


@pytest.fixture(scope="module")
def nervuras():
    return {v: _nervuras(v) for v in (0.0, None)}


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_nervura_mesa_maxima_intereixo"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_sem_o_criterio_a_mesa_sobre_o_p3_e_a_largura_tributaria(nervuras):
    nerv = nervuras[0.0]
    larg, iy = _sobre_o_p3(nerv)
    assert larg == pytest.approx(0.81925 - 0.2 + INTEREIXO / 2, abs=1e-4)
    assert iy > 1.4 * _iy_corrente(nerv)


def test_com_o_criterio_toda_t_de_nervura_e_a_do_intereixo(nervuras):
    nerv = nervuras[None]                       # padrão: ligado
    # no eixo das nervuras, nenhuma mesa além do intereixo (sem o critério: 63 de 0,6231, 46 de 0,6112 e a do P3)
    assert max(larg for _p, larg, _iy in nerv) == pytest.approx(INTEREIXO)
    larg, iy = _sobre_o_p3(nerv)
    assert larg == pytest.approx(INTEREIXO) and iy == pytest.approx(_iy_corrente(nerv))
    assert len(nerv) == len(nervuras[0.0])
