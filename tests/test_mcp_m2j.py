"""M.2j: a IA lança carga de cobertura (D-464) e reservatório (D-470) pelos mesmos critérios da tela, em tf.

Modelo de `tests.test_elementos_fisicos._modelo` (planta Tipo): laje L1 em L, x de 0 a 6 para y de 0 a 4, furo de
(1; 1) a (2; 2). Oráculos à mão:
- cobertura de cantos (2,5; 3,5) e (0,5; 0,5) com telha cerâmica (NBR 6120:2019, Tabela 6: 0,7 kN/m² na projeção
  horizontal) e 0,05 tf/m² de sobrecarga: vértices (0,5; 0,5), (2,5; 0,5), (2,5; 3,5), (0,5; 3,5) anti-horários,
  área 2 × 3 = 6 m², permanente 0,7 kN/m², variável 0,05 × 9,80665 = 0,4903325 kN/m², nome CB1;
- reservatório Fortlev de 1.000 L (base de 1,16 m) centrado em (2,5; 3): o círculo vai de x 1,92 a 3,08 e de y 2,42
  a 3,58, dentro da L1, e a 1,12 m do canto (2; 2) do furo (> 0,58 m) → aceito, peso γw·V = 10 × 1 = 10 kN; centrado
  em (5,8; 3) passa de x = 6 → recusado.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def test_cobertura_com_telhado_da_tabela(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    r = _executar(sessao, "criar_cobertura", {"pavimento_id": tipo.id, "canto1": [2.5, 3.5], "canto2": [0.5, 0.5],
                                              "composicao": "CER", "variavel": 0.05})
    assert r["resultado"] == ss.EXECUTADA
    c = tipo.cargas_cobertura[-1]
    assert c.nome == "CB1" and [tuple(p) for p in c.pontos] == [(0.5, 0.5), (2.5, 0.5), (2.5, 3.5), (0.5, 3.5)]
    assert (c.area, c.permanente, c.variavel) == (pytest.approx(6.0), pytest.approx(0.7), pytest.approx(0.4903325))
    assert c.composicao == "CER" and c.origem["telhado"] == "CER"
    for params, motivo in (({"composicao": "PALHA"}, "composicao"),
                           ({"composicao": "CER", "permanente": 0.1}, "ou a composição"),
                           ({"canto2": [2.5, 0.5]}, "sem área")):
        r = _executar(sessao, "criar_cobertura", {"pavimento_id": tipo.id, "canto1": [2.5, 3.5],
                                                  "canto2": [0.5, 0.5], **params})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"], (params, r)
    r = _executar(sessao, "criar_cobertura", {"pavimento_id": tipo.id, "canto1": [3, 0], "canto2": [4, 1],
                                              "permanente": 0.1})
    assert r["resultado"] == ss.EXECUTADA and tipo.cargas_cobertura[-1].permanente == pytest.approx(0.980665)
    h.desfazer()
    assert [x.nome for x in tipo.cargas_cobertura] == ["CB1"]


def test_reservatorio_do_catalogo_contido_na_laje(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    r = _executar(sessao, "criar_reservatorio", {"pavimento_id": tipo.id, "centro": [2.5, 3.0], "modelo": "FTL1000"})
    assert r["resultado"] == ss.EXECUTADA
    rs = tipo.cargas_reservatorio[-1]
    assert (rs.nome, rs.modelo, rs.capacidade, rs.diametro, rs.natureza) == ("RS1", "FTL1000", 1000, 1.16,
                                                                               "Permanente")
    assert rs.peso == pytest.approx(10.0)
    r = _executar(sessao, "criar_reservatorio", {"pavimento_id": tipo.id, "centro": [5.8, 3.0], "modelo": "FTL1000"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "RS2" in r["motivo"]
    r = _executar(sessao, "criar_reservatorio", {"pavimento_id": tipo.id, "centro": [2.5, 3.0], "modelo": "XYZ"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "modelo" in r["motivo"]
    r = _executar(sessao, "criar_reservatorio", {"pavimento_id": tipo.id, "centro": [4.0, 2.8], "modelo": "",
                                                 "capacidade": 500.0, "diametro": 0.8, "natureza": "Variável"})
    assert r["resultado"] == ss.EXECUTADA
    rs = tipo.cargas_reservatorio[-1]
    assert (rs.nome, rs.modelo, rs.capacidade, rs.diametro, rs.natureza) == ("RS2", "", 500.0, 0.8, "Variável")


def test_leitura_em_tf(exe):  # noqa: F811
    """Leitura nas unidades da tela: 0,7 kN/m² = 0,7 / 9,80665 tf/m²; 10 kN = 10 / 9,80665 tf."""
    _proj, _e, tipo, sessao, _h = exe
    _executar(sessao, "criar_cobertura", {"pavimento_id": tipo.id, "canto1": [0.5, 0.5], "canto2": [2.5, 3.5],
                                          "composicao": "CER"})
    _executar(sessao, "criar_reservatorio", {"pavimento_id": tipo.id, "centro": [2.5, 3.0]})
    c = _executar(sessao, "ler_elemento", {"id": tipo.cargas_cobertura[-1].id})
    assert (c["composicao"], c["permanente"], c["variavel"]) == ("CER", pytest.approx(0.7 / 9.80665), 0.0)
    r = _executar(sessao, "ler_elemento", {"id": tipo.cargas_reservatorio[-1].id})
    assert (r["modelo"], r["capacidade"], r["peso"]) == ("FTL1000", 1000, pytest.approx(10 / 9.80665))
