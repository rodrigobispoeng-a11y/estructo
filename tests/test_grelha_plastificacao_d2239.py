"""VI.11f (D-2239, 14/12/2026): a ponta plastificada da barra de laje sobre a viga é de 1 cm, como o .GRE do TQS V26.

No FOR0005M.GRE do Tipo da obra-padrão (critérios de fábrica), a linha de laje que chega à V10 (x = 12,5 m) tem as
barras 12,25 → 12,49 (seção 16, I da laje) e 12,49 → 12,50 (seção 17, I = 1,26e-6 m⁴ = I/40); coordenadas em m: a ponta
é de 0,01 m. A D-377 tinha lido o cpsljp 0,01 do LAJEPLAN.DAT como centímetro.

Oráculo, à mão (o caso de test_grelha_plastificacao_d377: trecho da face ao eixo L = 0,10 m na viga de 20), inércia
equivalente das flexibilidades em série sob momento constante (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed.,
cap. 6): f_eq = L / ((L − c) + 40·c) = 0,10 / (0,09 + 0,40) = 0,10 / 0,49 = 0,204082.
"""
from __future__ import annotations

import math

import pytest
from test_grelha_pavimento import _caso, _de_tipo, _gerar, _pontos

from estructo import criterios as cr

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior


def _tocos(s):
    return [b for b in _de_tipo(s, "grelha_laje") if b.origem[0].motivo.endswith("_plastificada")]


def test_padrao_e_1_cm_como_o_gre_do_tqs():
    proj, ed, _cob, _laje = _caso()
    assert cr.valor_efetivo("grelha_comprimento_plastificado", proj.criterios, ed.norma, edificio=ed.id).valor == \
        pytest.approx(0.01)


def test_ponta_de_1_cm():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    tocos = _tocos(s)
    assert len(tocos) == 10
    assert all(math.dist(*_pontos(s, b)) == pytest.approx(0.10, abs=1e-9) for b in tocos)
    assert sorted({round(dict(b.modificadores)["grelha"][1], 9) for b in tocos}) == \
        pytest.approx([0.10 / 0.49], abs=1e-9)
