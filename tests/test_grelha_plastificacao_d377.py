"""D-377 (rodada R2 da ponte TQS × Estructo, 29/11/2026): o TQS plastifica só a ponta de 0,01 cm da barra de laje no eixo
da viga (LAJEPLAN.DAT do edifício e padrão da V26: ipsljp 1, cpsljp 0,01 cm, dpsljp 40). O Estructo plastificava o
trecho todo da face ao eixo (meia largura da viga), o que quase articulava a laje nas vigas internas e mandava mais
carga às vigas de borda (V1 do Tipo da R2: 1,05 tf/m contra 0,89 do PARC.DIST do TQS).

Oráculo, à mão: o trecho da face ao eixo (L = 0,10 m na viga de 20 do caso de test_grelha_pavimento) fica numa barra só
com a inércia equivalente das flexibilidades em série sob momento constante (Ghali, Neville e Brown, *Structural
Analysis*, 6.ª ed., cap. 6): L/(E·I·f_eq) = (L − c)/(E·I) + c/(E·I/40), f_eq = L / ((L − c) + 40·c).
- c = 0,0001 m (padrão): f_eq = 0,10 / (0,0999 + 0,004) = 0,10 / 0,1039 = 0,962464;
- c = 0,05 m: f_eq = 0,10 / (0,05 + 2,0) = 0,048780;
- c ≥ L (regra anterior): f = 1/40.
"""
from __future__ import annotations

import math

import pytest
from test_grelha_pavimento import _caso, _de_tipo, _gerar, _pontos

from estructo import criterios as cr
from estructo.modelo import Criterio

# D-2239: o padrão passou a 1 cm; estes oráculos são os da ponta de 0,01 cm (D-377)
pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "plastificado_antes_d2239")


def _tocos(s):
    return [b for b in _de_tipo(s, "grelha_laje") if b.origem[0].motivo.endswith("_plastificada")]


def _fatores(s):
    return sorted({round(dict(b.modificadores)["grelha"][1], 9) for b in _tocos(s)})


def test_padrao_e_o_do_tqs():
    proj, ed, _cob, _laje = _caso()
    assert cr.valor_efetivo("grelha_comprimento_plastificado", proj.criterios, ed.norma, edificio=ed.id).valor == \
        pytest.approx(0.0001)


def test_ponta_de_001_cm_como_o_tqs():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    tocos = _tocos(s)
    assert len(tocos) == 10                                   # os mesmos 10 trechos da face ao eixo do G12
    assert all(math.dist(*_pontos(s, b)) == pytest.approx(0.10, abs=1e-9) for b in tocos)
    assert _fatores(s) == pytest.approx([0.10 / 0.1039], abs=1e-9)


@pytest.mark.parametrize("c, esperado", [(0.05, 0.10 / 2.05), (0.10, 1 / 40), (1.0, 1 / 40)])
def test_comprimento_do_criterio(c, esperado):
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", c, "edifício", ed.id))
    assert _fatores(_gerar(proj, ed, cob)) == pytest.approx([esperado], abs=1e-9)
