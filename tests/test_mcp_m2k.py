"""M.2k: a IA lança sapata (P.6i2) e bloco sobre estacas (Q.2b2) sob os pilares, pelo mesmo domínio da tela.

Modelo de `tests.test_elementos_fisicos._modelo`: P1 em (0; 0) e P2 em (6; 0), 20 × 40 cm, nascem na Fundação.
Oráculos à mão:
- sapata isolada sob o P1 com aba de 40 cm: base (0,20 + 2 × 0,40) × (0,40 + 2 × 0,40) = 1,00 × 1,20 m, centrada
  no pilar; h1 = 60 cm e h0 = 25 cm → 0,60 e 0,25 m; nome S1;
- segunda fundação no P1 → recusada («já tem sapata»); sapata 150 × 180 cm no P2 → 1,50 × 1,80 m;
- bloco de 2 estacas Ø 40 cm sob o P2 depois de apagar a sapata dele: espaçamento 3·D = 1,20 m entre os eixos (D-242,
  o padrão do critério), estacas a ±0,60 m do centro; contorno a D/2 + folga dos eixos;
- pilar que não nasce na planta → recusado.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_elementos_fisicos import _pav
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _extensao(contorno):
    xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
    return max(xs) - min(xs), max(ys) - min(ys)


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_sapata_por_aba_e_por_medidas(exe):  # noqa: F811
    _proj, e, tipo, sessao, h = exe
    fund, p1, p2 = _pav(e, "Fundação"), _pilar(e, "P1"), _pilar(e, "P2")
    r = _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p1.id], "aba": 40.0})
    assert r["resultado"] == ss.EXECUTADA, r
    s = fund.sapatas[-1]
    assert (s.nome, s.tipo, s.pilares, tuple(s.origem)) == ("S1", "Isolada", [p1.id], pytest.approx((0.0, 0.0)))
    assert _extensao(s.contorno) == pytest.approx((1.00, 1.20)) and (s.altura, s.altura_borda) == (0.60, 0.25)
    r = _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p1.id]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "já tem sapata" in r["motivo"]
    r = _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p2.id], "b": 150.0, "l": 180.0})
    assert r["resultado"] == ss.EXECUTADA and _extensao(fund.sapatas[-1].contorno) == pytest.approx((1.50, 1.80))
    r = _executar(sessao, "criar_sapata", {"pavimento_id": tipo.id, "pilares": [p1.id]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não nasce nesta planta" in r["motivo"]
    r = _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p2.id], "aba": 40.0, "b": 150.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "aba ou" in r["motivo"]
    h.desfazer()
    assert [x.nome for x in fund.sapatas] == ["S1"]


def test_bloco_de_duas_estacas(exe):  # noqa: F811
    _proj, e, _tipo, sessao, _h = exe
    fund, p1, p2 = _pav(e, "Fundação"), _pilar(e, "P1"), _pilar(e, "P2")
    _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p1.id]})
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p2.id], "estacas": 2,
                                          "diametro": 40.0})
    assert r["resultado"] == ss.EXECUTADA, r
    b = fund.blocos[-1]
    assert b.pilares == [p2.id] and len(b.estacas) == 2 and b.arranjo == "2 em linha"
    (x1, y1), (x2, y2) = [(est.x, est.y) for est in b.estacas]
    assert ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 == pytest.approx(1.20)
    assert all(est.diametro == pytest.approx(0.40) for est in b.estacas)
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p1.id], "estacas": 2})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "já tem sapata" in r["motivo"]
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p2.id], "estacas": 13})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "estacas" in r["motivo"]


def test_proposta_na_planta_da_fundacao_e_desfazer(exe):  # noqa: F811
    proj, e, _tipo, _sessao, h = exe
    fund, p1 = _pav(e, "Fundação"), _pilar(e, "P1")
    sessao = ss.Sessao(proj, historico=h, cliente="Claude")                   # nível padrão: Proposta
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p1.id], "estacas": 1})
    assert r["resultado"] == ss.PROPOSTA and fund.blocos == []
    dif = sessao.aceitar(r["proposta"])
    assert len(fund.blocos) == 1 and h.origem(dif) == "IA: Claude" and h.chaves_desfazer[-1] == (e.id, fund.id)
    h.desfazer()
    assert fund.blocos == []


def test_tubulao_proposta_aceite_e_desfazer(exe):  # noqa: F811
    proj, e, tipo, _sessao, h = exe
    fund, p1 = _pav(e, "Fundação"), _pilar(e, "P1")
    sessao = ss.Sessao(proj, historico=h, cliente="Claude")
    pedido = {"pavimento_id": fund.id, "pilares": [p1.id], "fuste": 100.0, "base": 200.0, "comprimento": 6.0}
    r = _executar(sessao, "criar_tubulao", pedido)
    assert r["resultado"] == ss.PROPOSTA and fund.tubuloes == []
    sessao.aceitar(r["proposta"])
    t = fund.tubuloes[0]
    assert (t.nome, t.fuste, t.base, t.altura_base, t.pilares) == ("T1", 1.0, 2.0, pytest.approx(1.10), [p1.id])
    h.desfazer()
    assert fund.tubuloes == []
    r = _executar(sessao, "criar_tubulao", pedido | {"pavimento_id": tipo.id})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não nasce nesta planta" in r["motivo"]
