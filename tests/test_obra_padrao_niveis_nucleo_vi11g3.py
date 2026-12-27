"""VI.11g3: as duas obras-padrão novas (níveis diferentes; núcleo e pilares esbeltos no Modelo VI) e o que a ponte leva."""
from __future__ import annotations

import math

import pytest

from estructo.geometria.solidos import contorno_do_pilar
from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_niveis_tqs import projeto_niveis
from tools.obra_padrao_nucleo_tqs import projeto_nucleo


@pytest.mark.parametrize("projeto", [projeto_niveis, projeto_nucleo])
def test_modelo_valido(projeto):
    assert not [p for p in validar(projeto()) if p.severidade == ERRO]


def test_niveis_vao_ao_tqs():
    proj = projeto_niveis()
    dados = ida.pacote(proj.edificios[0], proj)
    plantas = {p["nome"]: p for p in dados["plantas"]}
    dfs = {(n, v["nome"]): v.get("dfs") or 0.0 for n, p in plantas.items() for v in p["vigas"]}
    # invertida com o fundo no fundo da laje: 50 − 12 = 38 cm acima do piso
    assert dfs["Tipo", "V5"] == dfs["Tipo", "V7"] == pytest.approx(-38.0)
    assert dfs["Tipo", "V6"] == pytest.approx(-20.0)
    assert dfs["Piso 1", "V3"] == pytest.approx(10.0)
    assert {f["nome"]: (f["viga"], f["formato"]) for f in plantas["Tipo"]["furos_viga"]} == {
        "F1": ("V1", "Retangular"), "F2": ("V2", "Circular")}
    v1 = next(v for v in plantas["Cobertura"]["vigas"] if v["nome"] == "V1")
    assert [(t["b"], t["h"]) for t in v1["trechos"]] == [(15.0, 50.0), (25.0, 70.0), (15.0, 50.0)]
    assert not dados["avisos"]


def test_nucleo_aberto_para_a_v5_e_pilares_esbeltos():
    e = projeto_nucleo().edificios[0]
    assert e.modelo_estrutural == "VI"
    p = {q.nome: q for q in e.pilares}
    u = contorno_do_pilar(p["P13"], p["P13"].lances[0])
    # paredes da face de baixo da V5 (6,00 − 0,10) até 7,90 m; o rasgo de 2,00 m fica embaixo
    assert (min(x for x, _ in u), max(x for x, _ in u)) == pytest.approx((7.8, 10.2))
    assert (min(y for _, y in u), max(y for _, y in u)) == pytest.approx((5.9, 7.9))
    assert sorted(x for x, y in u if y == pytest.approx(5.9)) == pytest.approx([7.8, 8.0, 10.0, 10.2])
    # λ = le·√12/h, com le = l0 + h = (5,80 − 0,50) + 0,20 (NBR 6118:2023, 15.6)
    assert 5.50 * math.sqrt(12) / p["P2"].lances[0].h == pytest.approx(95.3, abs=0.1)
