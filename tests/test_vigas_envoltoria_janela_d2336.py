"""VI.11z12 (D-2336, 15/12/2026): a envoltória de cada um dos 13 pontos do vão é o mínimo/máximo da envoltória na
janela de ±Δ/2 em torno do ponto (Δ = L/12, cortada no vão), como o TEV e a VGESFS do TQS V26.

Achado (obra-padrão, Transição V5 vão 2, M MN/MX da VGESFS × envoltória do Estructo lida na janela, tf·m):
ponto 1 −15,619 × −15,53 (no ponto −11,19); ponto 3 −1,117 × −1,17; ponto 6 MX 29,079 × 28,82. O pórtico do TQS dá no
ponto 1 −10,94 e o vento só 0,78: a diferença era a leitura, não a análise.

Oráculos à mão:
1) Envoltória y(x) = x·(6 − x) − 5 amostrada de 0,5 em 0,5 m em [0; 6], Δ = 0,5:
   - ponto x = 0,5: janela [0,25; 0,75]; mín = y interpolado em 0,25 = (−5 − 2,25)/2 = −3,625;
     máx = y interpolado em 0,75 = (−2,25 + 0)/2 = −1,125.
   - ponto x = 3: janela [2,75; 3,25]; máx = y(3) = 4 (amostra de dentro); mín = (3,75 + 4)/2 = 3,875.
   - ponto x = 0 (ponta): janela [0; 0,25] → mín = −5 (no apoio, o lado de dentro).
2) Zona de negativos do apoio extremo (D-2305) com o caso do teste da D-2323: M(x) = 20·x·(6 − x) − 110·(1 − x/6),
   pontos de 0,5 em 0,5 entre os eixos (0 a 6). No ponto: M(1,0) = 8,333 > 0 → k = 2, a = 2,0. Na janela:
   ponto 2 → [0,75; 1,25], M(0,75) = 78,75 − 96,25 = −17,5 < 0; ponto 3 → [1,25; 1,75], M(1,25) = 118,75 − 87,083 =
   31,667 > 0 → k = 3, a = 2·3·6/12 = 3,0.
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import ELU
from tests.test_vigas_mesa_extremo_eixo_efetivo_d2323 import _entrada, _env, _m


def _y(x):
    return x * (6.0 - x) - 5.0


XS = [0.5 * i for i in range(13)]
YS = [_y(x) for x in XS]


def test_valor_na_janela_a_mao():
    assert dm.valor_na_janela(XS, YS, 0.5, 0.0, 6.0, 0.5, True) == pytest.approx(-3.625)
    assert dm.valor_na_janela(XS, YS, 0.5, 0.0, 6.0, 0.5, False) == pytest.approx(-1.125)
    assert dm.valor_na_janela(XS, YS, 3.0, 0.0, 6.0, 0.5, False) == pytest.approx(4.0)
    assert dm.valor_na_janela(XS, YS, 3.0, 0.0, 6.0, 0.5, True) == pytest.approx(3.875)
    assert dm.valor_na_janela(XS, YS, 0.0, 0.0, 6.0, 0.5, True) == pytest.approx(-5.0, abs=1e-4)
    # δ = 0: o valor no ponto
    assert dm.valor_na_janela(XS, YS, 0.75, 0.0, 6.0, 0.0, True) == pytest.approx(-1.125)


def test_zona_negativa_extremo_na_janela():
    ent, env = _entrada(), _env().envoltoria(ELU)
    assert _m(0.75) == pytest.approx(-17.5) and _m(1.25) == pytest.approx(31.667, abs=1e-3)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0]) == pytest.approx(2.0)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0], janela=True) == pytest.approx(3.0)


def test_criterio_ligado_como_o_tqs():
    assert cr.valor_efetivo("vigas_envoltoria_janela", (), "NBR 6118:2023").valor is True
    assert dm.ParametrosViga(fck=25.0).envoltoria_janela is False


@pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")
def test_janela_so_na_viga_de_transicao():
    """Oráculo: no modelo de `_transicao` o P3 nasce na VT do piso; só a VT liga a janela (critério ligado); com o
    critério em 0, nenhuma. Na obra-padrão a regra vale nos 4 vãos da V5 da Transição (recebe o P16) e não na V8 nem
    nas vigas das outras plantas (lidas no ponto, como antes)."""
    from estructo.modelo import Criterio
    from estructo.vigas import entrada as en
    from estructo.vigas import processamento as pr
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao
    proj, ed, piso, _cob, _p3, vt = _transicao()
    for v in piso.vigas:
        ent = en.entrada_da_viga(ed, piso.id, v.id)
        assert pr.parametros_da_viga(proj, ed, piso, v, ent).envoltoria_janela is (v.id == vt.id)
        assert pr.parametros_da_viga(proj, ed, piso, v).envoltoria_janela is False
    proj.criterios.append(Criterio("vigas_envoltoria_janela", False, "edifício", ed.id))
    ent = en.entrada_da_viga(ed, piso.id, vt.id)
    assert pr.parametros_da_viga(proj, ed, piso, vt, ent).envoltoria_janela is False
