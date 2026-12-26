"""VI.11z3 (D-2324, 15/12/2026): carga da laje maciça na grelha pela largura da malha, com um fator único por laje,
como o FOR*.GRE do TQS V26.

Medido no FOR0005M.GRE da obra-padrão (Tipo, caso 4, acidental de 1,5 kN/m² = 0,15 tf/m²; dados só no material
privado): toda barra de laje tem a seção 16 (b = 0,35, o espaçamento da malha, também na linha a 0,225 da face da V8 e
na linha a 0,325 da outra face) e a mesma carga em toda a laje, q = p·b/2·A/Σ(b·L/2):
- L7: 0,15·0,35/2·23,48/24,382 = 0,02528 tf/m, gravado «−.025» em todas as barras;
- L8: 0,15·0,35/2·23,50/23,577 = 0,02616 tf/m, gravado «−.026».
Antes, a largura tributária cortada na face da viga dava às linhas junto da V8 0,0290 e 0,0363 tf/m (+16 % e +40 %),
e a V8 recebia da laje 3 % a mais em todas as plantas (reações do P4 e do P9 de 2 a 5 % acima do TQS).

Oráculo à mão na laje do `_caso` (4,0 × 2,5 entre vigas de 0,20, malha de 0,35 a partir de 0): a linha y = 0,35 tem
largura tributária 0,25 (até a face da V1, em y = 0,10) + 0,175 = 0,425 e seção b = 0,35 (D-1085); com a regra do
TQS, a carga por metro dela é a mesma de uma linha interna (mesmo b), e a soma das cargas das barras é p·A.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso

P = 2.0       # kN/m², carga acidental lançada na laje (oráculo: p·A = 2,0·4,0·2,5 = 20 kN)

# D-378: a área de carga no contorno nos eixos (A = 4,0·2,5), para o oráculo p·A à mão
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _carregada(regra_tqs: bool):
    proj, ed, cob, laje = _caso(espacamento=0.35)
    proj.criterios.append(Criterio("grelha_largura_faixa_malha", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("cargas_laje_pela_malha", regra_tqs, "edifício", ed.id))
    laje.cargas.append(el.CargaAplicada("Variável", P, "acidental"))
    return grelha.carregada(proj, ed, cob.id, 1, 0)


def _q_por_linha(s, caso):
    """{(direção, coordenada da linha): [q (kN/m) das barras da linha]} das barras de laje no caso."""
    barras = {b.id: b for b in s.barras}
    out = {}
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso != caso or b.tipo != "grelha_laje":
            continue
        ni, nj = s.no(b.no_i), s.no(b.no_j)
        chave = ("x", round(ni.y, 4)) if abs(ni.y - nj.y) < 1e-9 else ("y", round(ni.x, 4))
        out.setdefault(chave, []).append(-c.q[2])
    return out


def _total(s, caso):
    barras = {b.id: b for b in s.barras}
    tot = 0.0
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == caso and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            tot += -c.q[2] * math.dist((ni.x, ni.y), (nj.x, nj.y))
    return tot


def test_linha_junto_da_viga_com_a_carga_da_malha_como_o_tqs():
    """Com a regra do TQS, toda barra da laje tem a mesma carga por metro (todas com b = 0,35): a linha y = 0,35 (a
    0,25 da face da V1) leva o mesmo que a linha interna y = 1,05, e o total fecha p·A = 20 kN."""
    s = _carregada(True)
    q = _q_por_linha(s, "Variável")
    todas = [v for lista in q.values() for v in lista]
    assert max(todas) == pytest.approx(min(todas), rel=1e-9)
    assert q[("x", 0.35)][0] == pytest.approx(q[("x", 1.05)][0], rel=1e-9)
    assert _total(s, "Variável") == pytest.approx(P * 4.0 * 2.5, rel=1e-9)


def test_fator_unico_igual_ao_do_tqs():
    """q = p·b/2·A/Σ(b·L/2), com b = 0,35 em todas as barras (a fórmula do .GRE do TQS, conferida na L7 e na L8 da
    obra-padrão): a soma Σ(b·L/2) sai das barras da própria grelha."""
    s = _carregada(True)
    soma = 0.0
    for b in s.barras:
        if b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            soma += 0.35 * math.dist((ni.x, ni.y), (nj.x, nj.y)) / 2
    esperado = P * 0.35 / 2 * (4.0 * 2.5) / soma
    q = [v for lista in _q_por_linha(s, "Variável").values() for v in lista]
    assert q[0] == pytest.approx(esperado, rel=1e-9)


def test_criterio_nao_volta_a_largura_tributaria():
    """Com «não» (D-59): a linha y = 0,35 leva mais que a interna, na razão das larguras tributárias 0,425/0,35
    (o fator linear da D-59 é o mesmo nas duas no meio da laje, a menos do termo em y: a razão fica entre 1,1 e 1,3)."""
    s = _carregada(False)
    q = _q_por_linha(s, "Variável")
    razao = q[("x", 0.35)][0] / q[("x", 1.05)][0]
    assert 1.1 < razao < 1.3
    assert _total(s, "Variável") == pytest.approx(P * 4.0 * 2.5, rel=1e-9)
