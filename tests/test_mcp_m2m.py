"""M.2m: a IA lança o que faltava das fundações e contenções: sapata corrida, viga alavanca, bloco livre e cortina.

Modelo de `tests.test_elementos_fisicos._modelo`: P1 em (0; 0) e P2 em (6; 0), 20 × 40 cm, nascem na Fundação.
Oráculos à mão (1 tf = 9,80665 kN):
- corrida sob parede de 20 cm, q = 10 tf/m = 98,0665 kN/m, σadm = 20 tf/m² = 196,133 kPa, h = 40 cm, Df = 1 m:
  reaterro 18 × (1 − 0,4) = 10,8 kPa; líquida 196,133 − 25 × 0,4 − 10,8 = 175,333 kPa;
  B = (98,0665 − 10,8 × 0,2) / 175,333 = 0,547 m → 0,55 m (de 5 em 5 cm); na de 0,55 m,
  σ = (98,0665 + 25 × 0,55 × 0,4 + 10,8 × 0,35) / 0,55 = 195,2 kPa ≤ 196,133 kPa (fecha);
- eixo (20; 0), (24; 0), (24; 3) em esquadro → uma corrida em L; (20; 6), (24; 6), (28; 7) → duas retas;
- viga alavanca 25 × 60 cm da sapata de divisa do P1 ao P2; a segunda na mesma divisa → recusada;
- bloco livre de 3 estacas Ø 40 em (−0,6; 0), (0,6; 0), (0; 1) m (local): as posições ficam; 2 estacas → recusado;
- cortina espaçada de (30; 0) a (36; 0), Ø 60 cm, s ≤ 1 m: teto(6 / 1) = 6 vãos, 7 estacas.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from estructo.modelo import cortinas as ct
from tests.test_elementos_fisicos import _pav
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_sapata_corrida_largura_pela_pressao_e_em_l(exe):  # noqa: F811
    _proj, e, _tipo, sessao, _h = exe
    fund = _pav(e, "Fundação")
    base = {"pavimento_id": fund.id, "largura_parede": 20.0, "carga_linear": 10.0, "tensao_admissivel": 20.0,
            "altura": 40.0, "profundidade": 1.0}
    r = _executar(sessao, "criar_sapata_corrida", {**base, "pontos": [[20.0, 0.0], [24.0, 0.0], [24.0, 3.0]]})
    assert r["resultado"] == ss.EXECUTADA, r
    (s,) = [x for x in fund.sapatas if x.tipo == "Corrida"]
    assert s.carga_linear == pytest.approx(98.0665)
    r = _executar(sessao, "criar_sapata_corrida", {**base, "pontos": [[20.0, 6.0], [24.0, 6.0], [28.0, 7.0]]})
    assert r["resultado"] == ss.EXECUTADA, r
    retas = [x for x in fund.sapatas if x.tipo == "Corrida"][1:]
    assert len(retas) == 2
    for x in retas:
        us = [q[0] for q in x.contorno]
        assert max(us) - min(us) == pytest.approx(0.55)            # x local transversal à parede
    r = _executar(sessao, "criar_sapata_corrida", {**base, "pontos": [[40.0, 0.0], [44.0, 0.0]], "largura": 80.0})
    us = [q[0] for q in fund.sapatas[-1].contorno]
    assert r["resultado"] == ss.EXECUTADA and max(us) - min(us) == pytest.approx(0.80)


def test_viga_alavanca_da_divisa_ao_pilar(exe):  # noqa: F811
    _proj, e, _tipo, sessao, _h = exe
    fund, p1, p2 = _pav(e, "Fundação"), _pilar(e, "P1"), _pilar(e, "P2")
    _executar(sessao, "criar_sapata", {"pavimento_id": fund.id, "pilares": [p1.id], "tipo": "Divisa"})
    divisa = fund.sapatas[-1]
    r = _executar(sessao, "criar_viga_alavanca", {"pavimento_id": fund.id, "sapata_divisa": divisa.id,
                                                  "equilibrio": p2.id, "b": 25.0, "h": 60.0})
    assert r["resultado"] == ss.EXECUTADA, r
    va = fund.vigas_alavanca[-1]
    assert (va.sapata_divisa, va.equilibrio, va.b, va.h) == (divisa.id, p2.id, pytest.approx(0.25),
                                                             pytest.approx(0.60))
    r = _executar(sessao, "criar_viga_alavanca", {"pavimento_id": fund.id, "sapata_divisa": divisa.id,
                                                  "equilibrio": p2.id})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "já tem viga alavanca" in r["motivo"]


def test_bloco_livre(exe):  # noqa: F811
    _proj, e, _tipo, sessao, _h = exe
    fund, p1, p2 = _pav(e, "Fundação"), _pilar(e, "P1"), _pilar(e, "P2")
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p1.id], "arranjo": "Livre",
                                          "posicoes": [[-0.6, 0.0], [0.6, 0.0], [0.0, 1.0]], "diametro": 40.0})
    assert r["resultado"] == ss.EXECUTADA, r
    b = fund.blocos[-1]
    assert b.arranjo == "Livre" and [(x.x, x.y) for x in b.estacas] == [pytest.approx((-0.6, 0.0)),
                                                                        pytest.approx((0.6, 0.0)),
                                                                        pytest.approx((0.0, 1.0))]
    r = _executar(sessao, "criar_bloco", {"pavimento_id": fund.id, "pilares": [p2.id], "arranjo": "Livre",
                                          "posicoes": [[-0.6, 0.0], [0.6, 0.0]]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "estacas" in r["motivo"]


def test_cortina_espacada(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    r = _executar(sessao, "criar_cortina", {"pavimento_id": tipo.id, "pontos": [[30.0, 0.0], [36.0, 0.0]],
                                            "diametro": 60.0, "espacamento": 1.0, "altura_escavacao": 3.0})
    assert r["resultado"] == ss.EXECUTADA, r
    c = tipo.cortinas[-1]
    assert (c.tipologia, c.diametro, c.espacamento) == ("Espaçada", pytest.approx(0.60), 1.0)
    assert len(ct.estacas_em_planta(c)) == 7
    r = _executar(sessao, "criar_cortina", {"pavimento_id": tipo.id, "pontos": [[30.0, 5.0], [36.0, 5.0]],
                                            "diametro": 60.0, "espacamento": 0.5})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO
    h.desfazer()
    assert tipo.cortinas == []
