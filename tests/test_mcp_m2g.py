"""M.2g: a IA lança abertura (shaft ou furo em laje) e muda espessura e rebaixo da laje pelos comandos do lançamento.

Modelo de `tests.test_elementos_fisicos._modelo` (planta Tipo): laje L1 em L com contorno (0; 0), (6; 0), (6; 4),
(3; 4), (3; 6), (0; 6), furo de (1; 1) a (2; 2) e a abertura A1 de (4; 1) a (4,8; 1,8). Oráculos à mão:
- quadrado de (1; 4) a (2; 5): dentro do L sem encostar na borda → hospedado na L1, nome A2 (o próximo do padrão);
- quadrado de (2,5; 4) a (3,5; 5): passa do lado x = 3 do braço de cima do L → recusado (sai da laje);
- quadrado de (0; 3) a (1; 4): encosta no lado x = 0 → recusado (o mesmo critério estrito da tela);
- espessura 15 cm → 0,15 m; rebaixo 0,05 m fica 0,05 m (positivo para baixo); desfazer volta a 0,12 m e 0.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _q(x, y, lado=1.0):
    return [[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado]]


def test_abertura_hospedada_na_laje_que_a_contem(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    l1 = tipo.lajes[0]
    r = _executar(sessao, "criar_abertura", {"pavimento_id": tipo.id, "contorno": _q(1.0, 4.0), "tipo": "Furo em laje"})
    assert r["resultado"] == ss.EXECUTADA
    a = tipo.aberturas[-1]
    assert (a.nome, a.laje_id, a.tipo) == ("A2", l1.id, "Furo em laje")
    assert [tuple(p) for p in a.contorno] == [(1.0, 4.0), (2.0, 4.0), (2.0, 5.0), (1.0, 5.0)]
    for fora in (_q(2.5, 4.0), _q(0.0, 3.0)):
        r = _executar(sessao, "criar_abertura", {"pavimento_id": tipo.id, "contorno": fora})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and "inteira dentro de uma laje" in r["motivo"]
    r = _executar(sessao, "criar_abertura", {"pavimento_id": tipo.id, "contorno": _q(1.0, 4.0), "tipo": "Poço"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "tipo" in r["motivo"]
    assert [x.nome for x in tipo.aberturas] == ["A1", "A2"]


def test_alterar_laje_espessura_e_rebaixo_com_desfazer(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    l1 = tipo.lajes[0]
    r = _executar(sessao, "alterar_laje", {"id": l1.id, "espessura": 15.0, "rebaixo": 0.05})
    assert r["resultado"] == ss.EXECUTADA
    assert (l1.espessura, l1.rebaixo) == (pytest.approx(0.15), pytest.approx(0.05))
    r = _executar(sessao, "alterar_laje", {"id": l1.id, "espessura": 0.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "positivo" in r["motivo"]
    r = _executar(sessao, "alterar_laje", {"id": tipo.vigas[0].id, "rebaixo": 0.1})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não é uma laje" in r["motivo"]
    h.desfazer()
    assert (l1.espessura, l1.rebaixo) == (pytest.approx(0.12), 0.0)
