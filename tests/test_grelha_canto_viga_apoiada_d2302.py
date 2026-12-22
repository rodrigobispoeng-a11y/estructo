"""VI.11i (D-2302 e D-2303, 14/12/2026): canto V10/V5 do Tipo da obra-padrão como o .GRE do TQS V26.

FOR0005M.GRE/.RSX do Tipo (critérios de fábrica), V10 (x = 12,5 m) apoiada na V5 (y = 5,0 m):
- D-2302: a ponta da V10 sobre a V5 não tem rótula; a barra 5,00 → 5,25 da V10 tem M = −0,55 kN·m na ponta (a torção da
  V5, com J/100, segura o giro). Com a rótula da D-51 a V10 puxava a V5 (R = −4,9 kN; TQS +2,0 kN).
- D-2303: a linha de laje y = 5,25 chega à V10 com as barras 12,25 → 12,49 (I da laje) e 12,49 → 12,50 (I/40): a ponta
  plastificada é uma barra própria de 0,01 m junto ao eixo, e a laje tem a inércia inteira dali até a face. O trecho
  único com a inércia equivalente (D-377) só é igual sob momento constante; no canto, a laje entregava 16,9 kN ao nó
  (12,5; 5,25) da V10 contra 10,2 kN do TQS.

Oráculos, à mão, no caso de test_grelha_pavimento (viga de 20 cm: da face ao eixo 0,10 m; divisor 40):
- a ponta de cada linha que chega à viga vira duas barras: 0,01 m com fator 1/40 = 0,025 junto ao eixo e
  0,10 − 0,01 = 0,09 m com fator 1;
- V5 em x = 2 apoiada na V1 e na V2 sem engaste: nenhuma rótula (giro em y local livre nas duas pontas = False).
"""
from __future__ import annotations

import math

import pytest
from test_grelha_pavimento import _caso, _de_tipo, _gerar, _pontos

from estructo import criterios as cr
from estructo.modelo import elementos as el


def test_padroes_como_o_tqs():
    proj, ed, _cob, _laje = _caso()
    for chave in ("grelha_viga_apoiada_continua", "grelha_ponta_plastificada_barra_propria"):
        assert cr.valor_efetivo(chave, proj.criterios, ed.norma, edificio=ed.id).valor == 1.0


def test_ponta_plastificada_em_barra_propria():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    tocos = [b for b in _de_tipo(s, "grelha_laje") if b.origem[0].motivo.endswith("_plastificada")]
    pares = sorted((round(math.dist(*_pontos(s, b)), 9), round(dict(b.modificadores)["grelha"][1], 9)) for b in tocos)
    assert len(pares) == 20
    assert pares[:10] == [pytest.approx((0.01, 1 / 40), abs=1e-9)] * 10
    assert pares[10:] == [pytest.approx((0.09, 1.0), abs=1e-9)] * 10


def test_viga_apoiada_em_viga_sem_rotula():
    proj, ed, cob, _laje = _caso()
    v5 = el.Viga("V5", b=0.20, h=0.50, pontos=[(2.0, 0.0), (2.0, 2.5)])
    cob.vigas.append(v5)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    barras = sorted(s.barras_de(v5.id), key=lambda b: s.no(b.no_i).y)
    assert not barras[0].liberacoes_i[4] and not barras[-1].liberacoes_j[4]
