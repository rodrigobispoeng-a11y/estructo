"""M.2l: a IA lança muro de arrimo (P.6c2, D-158) e escada (K.9b3) pelos mesmos comandos do lançamento na planta.

Modelo de `tests.test_elementos_fisicos._modelo`: Tipo em 3 m, pé-direito 2,88 m, repetida 8 vezes. Oráculos à mão:
- muro L-INT de (20; 0) a (26; 0), H = 3 m, B = 2 m, t = 20 cm, h = 30 cm: comprimento 6 m; os campos em m;
- L-EXT com B = 1,5 m e t_base = 25 cm sem ponta dada: a ponta fecha a divisa sem talão, a = B − t_base = 1,25 m;
- L-INT com ponta 1,80 m e t_base 0,20 m em B = 2 m: a + t = B, sem talão → recusado (regra do MuroCalc);
- escada na Tipo do pé (10; 0) ao topo (10; 4): a planta se repete, o desnível é o pé-direito 2,88 m; n =
  round(2,88 / 0,175) = round(16,46) = 16 espelhos de 2,88 / 16 = 0,18 m e 15 pisos de 4 / 15 = 0,2667 m.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from estructo.modelo import muros as mu
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def test_muro_l_int_e_l_ext(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    r = _executar(sessao, "criar_muro", {"pavimento_id": tipo.id, "pontos": [[20.0, 0.0], [26.0, 0.0]],
                                         "altura": 3.0, "largura_base": 2.0, "espessura_topo": 20.0,
                                         "espessura_base": 20.0, "altura_base": 30.0})
    assert r["resultado"] == ss.EXECUTADA, r
    m = tipo.muros[-1]
    assert (m.tipologia, m.lado_aterro, mu.comprimento(m)) == ("L-INT", "Esquerdo", pytest.approx(6.0))
    assert (m.altura, m.largura_base, m.espessura_topo, m.espessura_base, m.altura_base) == pytest.approx(
        (3.0, 2.0, 0.20, 0.20, 0.30))
    r = _executar(sessao, "criar_muro", {"pavimento_id": tipo.id, "pontos": [[20.0, 5.0], [26.0, 5.0]],
                                         "tipologia": "L-EXT", "largura_base": 1.5, "espessura_base": 25.0,
                                         "lado_aterro": "Direito"})
    assert r["resultado"] == ss.EXECUTADA, r
    assert (tipo.muros[-1].tipologia, tipo.muros[-1].ponta) == ("L-EXT", pytest.approx(1.25))
    r = _executar(sessao, "criar_muro", {"pavimento_id": tipo.id, "pontos": [[20.0, 9.0], [26.0, 9.0]],
                                         "ponta": 1.8, "largura_base": 2.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "talão" in r["motivo"]
    r = _executar(sessao, "criar_muro", {"pavimento_id": tipo.id, "pontos": [[20.0, 9.0], [26.0, 9.0]],
                                         "tipologia": "U"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "tipologia" in r["motivo"]
    h.desfazer()
    assert len(tipo.muros) == 1


def test_escada_por_dois_pontos(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    r = _executar(sessao, "criar_escada", {"pavimento_id": tipo.id, "pe": [10.0, 0.0], "topo": [10.0, 4.0]})
    assert r["resultado"] == ss.EXECUTADA, r
    esc = tipo.escadas[-1]
    assert (esc.desnivel_inicio, esc.desnivel_fim) == (pytest.approx(2.88), 0.0)
    assert (esc.espelho, esc.piso) == (pytest.approx(0.18), pytest.approx(4 / 15))
    r = _executar(sessao, "criar_escada", {"pavimento_id": tipo.id, "pe": [10.0, 0.0], "topo": [10.0, 0.0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "distintos" in r["motivo"]
