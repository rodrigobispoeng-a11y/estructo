"""D-1540 (10/12/2026, OBRA-2 × entrega 027): a fabricação que não cabe ao lado da planta vai numa folha própria com os
quadros da negativa ao lado dela.

Oráculo à mão (largura útil 600 mm, espaço entre planta e quadro 20, entre quadros `ENTRE_QUADROS_MM`, altura 540):
- planta 565 + 20 + fabricação 300 = 885 > 600 → folha própria; 300 + (e + 110) + (e + 120) ≤ 600 com e ≤ 35 →
  aço e blocos ao lado da fabricação, negativa sem quadros;
- planta 250 + 20 + 300 = 570 ≤ 600: a fabricação cabe ao lado da planta → nada muda;
- quadro de 560 mm de altura > 540 → não junta.
"""
from estructo.aplicacoes import trelicada_desenho as td


def _medidas(monkeypatch, larguras, alturas):
    monkeypatch.setattr(td, "_largura_mm", lambda doc, escala: larguras.get(doc, 0.0))
    monkeypatch.setattr(td, "_altura_mm", lambda doc, escala: alturas.get(doc, 0.0))
    juntados = []
    monkeypatch.setattr(td, "ao_lado", lambda esq, dir_, escala: juntados.append((esq, dir_)))
    return juntados


def test_quadros_da_negativa_ao_lado_da_fabricacao(monkeypatch):
    assert td.ENTRE_QUADROS_MM <= 35
    j = _medidas(monkeypatch, {"planta": 565.0, "fab": 300.0, "aco": 110.0, "blocos": 120.0}, {"aco": 400.0})
    assert td._negativa_ao_lado_da_fabricacao("planta", "fab", ["aco", "blocos"], 75) == []
    assert j == [("fab", "aco"), ("fab", "blocos")]


def test_fabricacao_ao_lado_da_planta_nao_muda(monkeypatch):
    j = _medidas(monkeypatch, {"planta": 250.0, "fab": 300.0, "aco": 110.0}, {})
    assert td._negativa_ao_lado_da_fabricacao("planta", "fab", ["aco"], 50) == ["aco"] and j == []


def test_quadro_alto_demais_fica_na_negativa(monkeypatch):
    j = _medidas(monkeypatch, {"planta": 565.0, "fab": 300.0, "blocos": 120.0}, {"blocos": 560.0})
    assert td._negativa_ao_lado_da_fabricacao("planta", "fab", ["blocos"], 75) == ["blocos"] and j == []
