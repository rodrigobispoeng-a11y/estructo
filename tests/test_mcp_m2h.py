"""M.2h: a IA lança furo em viga (J.3b, PLA-09) pelo mesmo `criar` do lançamento na planta.

Modelo de `tests.test_elementos_fisicos._modelo`: V1 de (0; 0) a (6; 0) na planta Tipo, h = 0,40 m (padrão).
Oráculos à mão, nas unidades da borda (posição em m, medidas em cm):
- furo retangular 20 × 15 cm no meio (posição 3 m), referência Topo, H = 10 cm: largura 0,20 m, altura 0,15 m,
  distância 0,10 m; topo do furo a 0,10 m e fundo a 0,25 m ≤ 0,40 m → aceito, nome F1;
- posição 5,95 m com 20 cm de largura: 5,95 + 0,10 = 6,05 > 6 m → sai do comprimento;
- Topo com H = 30 cm e altura 15 cm: 0,30 + 0,15 = 0,45 > 0,40 m → sai da altura;
- circular de 10 cm pela Base com H = 5 cm: a altura vale o diâmetro; o topo fica a 0,40 − 0,05 − 0,10 = 0,25 m.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _v1(tipo):
    return next(v for v in tipo.vigas if v.nome == "V1")


def test_furo_em_viga_medidas_e_recusas(exe):  # noqa: F811
    _proj, _e, tipo, sessao, h = exe
    v1 = _v1(tipo)
    r = _executar(sessao, "criar_furo_viga", {"viga_id": v1.id, "posicao": 3.0, "largura": 20.0, "altura": 15.0,
                                              "referencia": "Topo", "distancia": 10.0})
    assert r["resultado"] == ss.EXECUTADA
    f = tipo.furos_viga[-1]
    assert (f.nome, f.viga_id, f.formato, f.referencia) == ("F1", v1.id, "Retangular", "Topo")
    assert (f.posicao, f.largura, f.altura, f.distancia) == (pytest.approx(3.0), pytest.approx(0.20),
                                                             pytest.approx(0.15), pytest.approx(0.10))
    for params, motivo in (({"posicao": 5.95, "largura": 20.0}, "sai do comprimento"),
                           ({"posicao": 2.0, "altura": 15.0, "referencia": "Topo", "distancia": 30.0}, "sai da altura"),
                           ({"posicao": 2.0, "formato": "Oval"}, "formato"),
                           ({"posicao": 2.0, "largura": -1.0}, "positiv")):
        r = _executar(sessao, "criar_furo_viga", {"viga_id": v1.id, **params})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"], (params, r)
    r = _executar(sessao, "criar_furo_viga", {"viga_id": tipo.lajes[0].id, "posicao": 1.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não é uma viga" in r["motivo"]
    r = _executar(sessao, "criar_furo_viga", {"viga_id": v1.id, "posicao": 1.5, "formato": "Circular",
                                              "largura": 10.0, "referencia": "Base", "distancia": 5.0})
    assert r["resultado"] == ss.EXECUTADA
    c = tipo.furos_viga[-1]
    assert c.nome == "F2" and c.profundidade_topo(v1.h) == pytest.approx(0.25)
    assert [x.nome for x in tipo.furos_viga] == ["F1", "F2"]
    h.desfazer()
    assert [x.nome for x in tipo.furos_viga] == ["F1"]
