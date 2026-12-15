"""VI.11z8 (D-2331): o peso próprio da laje treliçada na grelha pela seção de cada barra, como o FOR*M.GRE do TQS V26.

Achado (obra-padrão, Piso 2, caso «Peso Próprio» do FOR0004M.GRE, L1 e L2 treliçadas de 16 cm, capa 4, intereixo 42):
a vigota leva 0,071 tf/m (T 0,09 × 0,12 + 0,42 × 0,04 = 0,0276 m² · 2,5 = 0,069, mais o enchimento), a faixa maciça de
borda 0,16 × 0,16 leva 0,064 (= 2,5 · 0,0256) e a nervura de borda 0,05 × 0,13 leva 0,016 (= 2,5 · 0,0065). O Estructo
espalhava o somatório da laje pela área tributária: 0,073, 0,053 e 0,008. Critério `grelha_pp_trelicada_pela_secao`
(padrão sim, como o TQS).

Caso do `test_grelha_trelicada_s5a` (laje 3,00 × 2,40, vigotas em x, fôrma TR12: nervura de 0,12, intereixo 0,42,
capa 0,04), padrões atuais (alma retangular de 0,09, S.5d3), enchimento de 1,0 kN/m³ e γ = 25 kN/m³ (padrão). À mão:
- vigota inteira (largura 0,42): 25 · (0,09 · 0,12 + 0,42 · 0,04) + 1,0 · (0,42 − 0,09) · 0,12
  = 25 · 0,0276 + 0,0396 = 0,69 + 0,0396 = 0,7296 kN/m;
- a última vigota, com a largura até a face (0,62): 0,7296 · 0,62 / 0,42 = 1,077029 kN/m (a mesma escala da rigidez);
- a da borda da V1 (0,32): 0,7296 · 0,32 / 0,42 = 0,555886 kN/m.
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _gerar
from tests.test_grelha_trelicada_s5a import _caso


def _pp_das_vigotas(regra=None):
    proj, ed, cob, laje = _caso()
    laje.nervura.peso_enchimento = 1.0
    if regra is not None:
        proj.criterios.append(Criterio("grelha_pp_trelicada_pela_secao", regra, "edifício", ed.id))
    s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    barras = {b.id: b for b in s.barras}
    saida = []
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "PP" and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            saida.append((b.largura_tributaria, -c.q[2], math.dist((ni.x, ni.y), (nj.x, nj.y))))
    return proj, ed, cob, laje, saida


def test_vigota_pesa_a_propria_secao_e_o_enchimento():
    *_r, cargas = _pp_das_vigotas()
    por_largura = {round(lt, 6): q for lt, q, _l in cargas}
    assert por_largura[0.42] == pytest.approx(0.7296, rel=1e-9)
    assert por_largura[0.62] == pytest.approx(0.7296 * 0.62 / 0.42, rel=1e-9)
    assert por_largura[0.32] == pytest.approx(0.7296 * 0.32 / 0.42, rel=1e-9)


def test_sem_o_criterio_o_somatorio_pela_area_tributaria():
    proj, ed, cob, laje, cargas = _pp_das_vigotas(False)
    total = cg._totais(som.somar(proj, ed, cob.id, 1))[(laje.id, "PP")]
    assert sum(q * comp for _lt, q, comp in cargas) == pytest.approx(total, rel=1e-9)
    assert {round(lt, 6): q for lt, q, _l in cargas}[0.42] != pytest.approx(0.7296, rel=1e-3)


def test_criterio_no_catalogo():
    from estructo import criterios as cr
    v = cr.valor_efetivo("grelha_pp_trelicada_pela_secao", [], "NBR 6118:2023")
    assert v.valor is True
