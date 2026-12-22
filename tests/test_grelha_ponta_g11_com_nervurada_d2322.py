"""D-2322 (15/12/2026, obra-padrão VI.11): na planta com laje nervurada o TQS V26 não põe a ponta plastificada G13
(barra de 0,01 m com I/40, D-1083) na laje maciça que apoia na face do pilar pelo G11.

Medido no .GRE da obra-padrão (números só no pacote privado): no Piso 2 (nervurada com faixas maciças) nenhuma das
23 barras maciças que chegam à face de pilar pelo G11 tem a ponta; na Transição, no Tipo e na Cobertura (só maciças)
todas têm. O Piso 2 do CT-D4 (nervurada) também não tem. Com a regra, as reações do G11 no P13 do Piso 2 batem com as
do TQS (caso PP). Critério `grelha_ponta_g11_com_nervurada` (padrão 0 = como o TQS); 1 volta à regra da D-1083 em
toda planta.

Caso à mão: o de tests/test_grelha_ponta_g11_d1083.py (P5 40 × 40 no meio da V1, linha x = 1,5 apoiada no G11 em
(1,5; 0,20), ponta em (1,5; 0,21)); «planta com nervurada» simulada no gerador para isolar a regra.
"""
from types import SimpleNamespace

import pytest

from estructo.analitico import grelha
from tests.test_grelha_pavimento import _gerar, _no_em
from tests.test_grelha_ponta_g11_d1083 import ANTES, FACE, PONTA, _barra, _p5


@pytest.fixture
def com_nervurada(monkeypatch):
    monkeypatch.setattr(grelha._Gerador, "_planta_com_nervurada", lambda self: True)


def test_planta_com_nervurada_tira_a_ponta_da_macica(com_nervurada):
    proj, ed, cob, _laje, _p = _p5()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not _no_em(s, *PONTA)
    assert _barra(s, FACE, ANTES).modificadores[0][1] == pytest.approx((1.0, 1.0, 1.0, 1 / 6))


def test_criterio_volta_a_ponta_na_planta_com_nervurada(com_nervurada):
    proj, ed, cob, _laje, _p = _p5(("grelha_ponta_g11_com_nervurada", 1.0))
    s = _gerar(proj, ed, cob)
    assert _barra(s, FACE, PONTA).modificadores[0][1] == pytest.approx((1.0, 1 / 40, 1 / 40, 1 / 6))


def test_planta_so_macica_mantem_a_ponta():
    proj, ed, cob, _laje, _p = _p5()
    assert _no_em(_gerar(proj, ed, cob), *PONTA)


@pytest.mark.parametrize("tipos, esperado", [(("Maciça",), False), (("Maciça", "Nervurada"), True),
                                             (("Treliçada",), False)])
def test_deteccao_da_nervurada_na_planta(tipos, esperado):
    falso = SimpleNamespace(pav=SimpleNamespace(lajes=[SimpleNamespace(tipo=t) for t in tipos]))
    assert grelha._Gerador._planta_com_nervurada(falso) is esperado
