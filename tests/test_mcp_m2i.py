"""M.2i: a IA lança cargas (K.4a e D-461) pelos mesmos comandos da tela, em tf (as unidades da tela, D-08 do escritório).

Modelo de `tests.test_elementos_fisicos._modelo` (planta Tipo): laje L1 em L com furo de (1; 1) a (2; 2) e abertura
A1 de (4; 1) a (4,8; 1,8); V1 de (0; 0) a (6; 0). 1 tf = 9,80665 kN (g padrão). Oráculos à mão:
- 1 tf/m² variável na L1 → 9,80665 kN/m² na lista de cargas da laje, as anteriores mantidas;
- 0,5 tf/m permanente na V1 de 1 a 3 m → 4,903325 kN/m com trecho (1; 3); trecho (5; 7) passa dos 6 m → recusado;
- pontual em (2,5; 3) (dentro da L1, fora do furo e da abertura) com FZ = 2 tf permanente e 1 tf variável →
  19,6133 kN e 9,80665 kN na componente FZ (índice 2), nome C1; em (1,5; 1,5) cai no furo → recusada.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)

G = 9.80665


def test_carga_em_laje_e_viga(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    l1, v1 = tipo.lajes[0], next(v for v in tipo.vigas if v.nome == "V1")
    antes = list(l1.cargas)
    r = _executar(sessao, "aplicar_carga", {"id": l1.id, "valor": 1.0, "natureza": "Variável", "descricao": "uso"})
    assert r["resultado"] == ss.EXECUTADA
    assert l1.cargas[:-1] == antes
    c = l1.cargas[-1]
    assert (c.natureza, c.valor, c.descricao, c.trecho) == ("Variável", pytest.approx(G), "uso", None)
    r = _executar(sessao, "aplicar_carga", {"id": v1.id, "valor": 0.5, "trecho": [1.0, 3.0]})
    assert r["resultado"] == ss.EXECUTADA
    c = v1.cargas[-1]
    assert (c.natureza, c.valor, tuple(c.trecho)) == ("Permanente", pytest.approx(0.5 * G), (1.0, 3.0))
    r = _executar(sessao, "aplicar_carga", {"id": v1.id, "valor": 0.5, "trecho": [5.0, 7.0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "trecho" in r["motivo"]
    r = _executar(sessao, "aplicar_carga", {"id": l1.id, "valor": 1.0, "trecho": [0.0, 1.0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "trecho" in r["motivo"]
    r = _executar(sessao, "aplicar_carga", {"id": l1.id, "valor": 1.0, "natureza": "Vento"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "natureza" in r["motivo"]
    h.desfazer()
    h.desfazer()
    assert l1.cargas == antes and len(v1.cargas) == 0


def test_carga_pontual(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    r = _executar(sessao, "criar_carga_pontual", {"pavimento_id": tipo.id, "ponto": [2.5, 3.0],
                                                  "permanente": [0, 0, 2.0, 0, 0], "variavel": [0, 0, 1.0, 0, 0]})
    assert r["resultado"] == ss.EXECUTADA
    c = tipo.cargas_pontuais[-1]
    assert c.nome == "C1" and [tuple(p) for p in c.pontos] == [(2.5, 3.0)]
    assert list(c.permanente) == pytest.approx([0, 0, 2 * G, 0, 0])
    assert list(c.variavel) == pytest.approx([0, 0, G, 0, 0])
    r = _executar(sessao, "criar_carga_pontual", {"pavimento_id": tipo.id, "ponto": [1.5, 1.5],
                                                  "permanente": [0, 0, 1.0, 0, 0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "furo" in r["motivo"]
    r = _executar(sessao, "criar_carga_pontual", {"pavimento_id": tipo.id, "ponto": [2.5, 3.0],
                                                  "permanente": [0, 0, 1.0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "5" in r["motivo"]


def test_leitura_mostra_as_cargas_em_tf(exe):  # noqa: F811
    _proj, _e, tipo, sessao, _h = exe
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    _executar(sessao, "aplicar_carga", {"id": v1.id, "valor": 0.5, "trecho": [1.0, 3.0]})
    _executar(sessao, "criar_carga_pontual", {"pavimento_id": tipo.id, "ponto": [2.5, 3.0],
                                              "permanente": [0, 0, 2.0, 0, 0]})
    lida = _executar(sessao, "ler_elemento", {"id": v1.id})
    assert lida["cargas"] == [{"natureza": "Permanente", "valor": pytest.approx(0.5), "descricao": "",
                               "trecho": [1.0, 3.0]}]
    c = _executar(sessao, "ler_elemento", {"id": tipo.cargas_pontuais[-1].id})
    assert c["permanente"] == pytest.approx([0, 0, 2.0, 0, 0]) and c["variavel"] == pytest.approx([0] * 5)
