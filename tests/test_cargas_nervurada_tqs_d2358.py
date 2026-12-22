"""VI.11z30 (D-2358, 19/12/2026): as cargas por área da nervurada bidirecional na grelha fixas por seção, como o
FOR*M.GRE do TQS V26 (critério `grelha_cargas_nervurada_tqs`, padrão sim), e a nervura do PP (D-2355) pelo intereixo.

Achado (obra-padrão, Piso 2, L9, Atex 610, intereixo 0,6095; dados só no material privado): no .GRE as 240 barras de
nervura levam 0,126 (PP), 0,030 (permanente, p = 0,10 tf/m²) e 0,046 tf/m (variável, 0,15 tf/m²), também as 36 junto
da faixa de borda, cuja seção tem a mesa de 0,662; = p · 0,6095/2 (0,0305 e 0,0457). As faixas maciças de borda levam
0,206, 0,028 e 0,042: o resto de 1,01 · p · 23,52 m² (a área entre as faces das vigas sem descontar os pilares, D-2357);
o GREFOR.LST lança 2,38 e 3,56 tf na L9 (a maciça L7 vizinha, 23,47 m², 2,35 e 3,53). Antes, 264 cargas de barra do
Piso 2 diferentes do .GRE em 3 casas; depois, 24 (só a treliçada junto do P1 e do P7).

Oráculo à mão no caso do `test_grelha_nervurada` (laje 2,60 × 1,95 nos eixos, vigas 0,20 nos quatro lados, fôrma C65,
intereixo 0,65 nas duas direções; os pilares não chegam à cobertura): área entre as faces = 2,40 × 1,75 = 4,20 m².
Permanente p = 2,0 kN/m², variável 3,0 kN/m²:
- nervura: 2,0 · 0,65/2 = 0,650 kN/m e 3,0 · 0,65/2 = 0,975 kN/m (qualquer que seja a mesa da seção);
- Σ q·L das barras da laje = 1,01 · p · 4,20 = 8,484 kN e 12,726 kN; com o critério «não», p · 4,20 (8,40 e 12,60 kN).
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_nervurada import _caso
from tests.test_grelha_pavimento import _gerar

AREA = 2.40 * 1.75
P = {"Permanente": 2.0, "Variável": 3.0}


def _cargas(ligado=None):
    proj, ed, cob, laje = _caso()
    laje.cargas = [el.CargaAplicada("Permanente", 2.0), el.CargaAplicada("Variável", 3.0)]
    if ligado is not None:
        proj.criterios.append(Criterio("grelha_cargas_nervurada_tqs", bool(ligado), "edifício", ed.id))
    s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    barras = {b.id: b for b in s.barras}
    secoes = {x.id: x for x in s.secoes}
    saida = {}
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso in P and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            sec = secoes[b.secao_id]
            saida.setdefault(c.caso, []).append((sec.forma, dict(sec.dimensoes), -c.q[2],
                                                 math.dist((ni.x, ni.y), (nj.x, nj.y))))
    return saida


def test_oraculo_a_mao():
    assert AREA == pytest.approx(4.20, rel=1e-12)
    assert 2.0 * 0.65 / 2 == pytest.approx(0.650) and 3.0 * 0.65 / 2 == pytest.approx(0.975)
    assert 1.01 * 2.0 * AREA == pytest.approx(8.484) and 1.01 * 3.0 * AREA == pytest.approx(12.726)


def test_nervura_pelo_intereixo_e_faixa_com_o_resto(resto_uniforme_antes_d2421):
    por_caso = _cargas()
    for caso, esperado_nervura, total in (("Permanente", 0.650, 8.484), ("Variável", 0.975, 12.726)):
        cargas = por_caso[caso]
        nervuras = [q for forma, _d, q, _l in cargas if forma == "T_nervura"]
        faixas = {round(q, 9) for forma, _d, q, _l in cargas if forma != "T_nervura"}
        assert nervuras and all(q == pytest.approx(esperado_nervura, rel=1e-9) for q in nervuras)
        assert len(faixas) == 1                                   # a faixa: uma carga só, uniforme
        assert sum(q * c for _f, _d, q, c in cargas) == pytest.approx(total, rel=1e-9)


def test_desligado_fica_a_area_tributaria():
    por_caso = _cargas(ligado=False)
    for caso, p in P.items():
        cargas = por_caso[caso]
        assert sum(q * c for _f, _d, q, c in cargas) == pytest.approx(p * AREA, rel=1e-9)
        assert any(forma == "T_nervura" and q != pytest.approx(p * 0.65 / 2, rel=1e-3) for forma, _d, q, _l in cargas)


def test_criterio_no_catalogo():
    from estructo import criterios as cr
    assert cr.valor_efetivo("grelha_cargas_nervurada_tqs", [], "NBR 6118:2023").valor is True
