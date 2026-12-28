"""VI.11i: as três obras-padrão novas (planta não ortogonal, fundações, vãos grandes) e o que a ponte leva ao TQS."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import contorno_do_pilar
from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_fundacoes_c50_tqs import projeto_fundacoes_c50
from tools.obra_padrao_fundacoes_tqs import projeto_fundacoes
from tools.obra_padrao_obliqua_tqs import FACHADA, projeto_obliqua
from tools.obra_padrao_vaos_tqs import projeto_vaos


def _pacote(proj):
    return ida.pacote(proj.edificios[0], proj)


@pytest.mark.parametrize("projeto", [projeto_obliqua, projeto_fundacoes, projeto_fundacoes_c50, projeto_vaos])
def test_modelo_valido(projeto):
    assert not [p for p in validar(projeto()) if p.severidade == ERRO]


def test_obliqua_lajes_cobrem_a_planta():
    """Área à mão: retângulo 15 × 10 menos o canto 5 × 5/2, mais o triângulo da fachada (5 × 10/2) = 162,5 m²."""
    tipo = _tipo(projeto_obliqua())
    assert sum(abs(pg.area(x.contorno)) for x in tipo.lajes) == pytest.approx(150.0 - 12.5 + 25.0)


def _tipo(proj):
    return next(p for p in proj.edificios[0].pavimentos if p.nome == "Tipo")


def test_obliqua_pilar_alinhado_com_a_fachada():
    e = projeto_obliqua().edificios[0]
    p9 = next(p for p in e.pilares if p.nome == "P9")
    cantos = contorno_do_pilar(p9, p9.lances[0])
    dx, dy = FACHADA[2][0] - FACHADA[0][0], FACHADA[2][1] - FACHADA[0][1]
    ao_longo = [(x * dx + y * dy) / math.hypot(dx, dy) for x, y in cantos]
    assert max(ao_longo) - min(ao_longo) == pytest.approx(0.80)          # o lado maior corre na fachada


def test_obliqua_cargas_e_vento_vao_ao_tqs():
    dados = _pacote(projeto_obliqua())
    assert len(dados["analise"]["vento"]["casos"]) == 8 and dados["analise"]["vento"]["excentricidade"] == 15.0
    assert {"nome": "Equipamento", "natureza": "Variável", "psi": [0.8, 0.7, 0.6]} in dados["casos"]
    tipo = next(p for p in dados["plantas"] if p["nome"] == "Tipo")
    assert sorted((c["tipo"], c["caso"], c["valor"] if "valor" in c else c["fz"]) for c in tipo["cargas"]) == [
        ("area", "Equipamento", 0.5), ("concentrada", "G", 1.0), ("concentrada", "G", 2.0), ("concentrada", "Q", 0.5),
        ("linear", "G", 0.4)]


def test_fundacoes_de_todos_os_tipos():
    dados = _pacote(projeto_fundacoes())
    fund = dados["plantas"][0]
    por = {tuple(f["pilares"]): f for f in fund["fundacoes"]}
    assert len(por) == 15 and sum(len(k) for k in por) == 17            # todo pilar com a sua fundação
    assert por[("P1",)]["excentricidade"] == pytest.approx([-55.0, 0.0])        # 15 − 140/2: face do pilar na divisa
    assert por[("P3",)]["excentricidade"] == pytest.approx([-20.0, 0.0]) and por[("P3",)]["dfs"] == 50.0
    assert por[("P13",)]["base"] == por[("P13",)]["topo"]
    assert [por[k]["estacas"] for k in (("P4",), ("P5",), ("P10",), ("P14",), ("P15",), ("P9", "P17"))] == [2, 1, 4, 3, 3, 6]
    assert por[("P10",)]["excentrico"] and por[("P8", "P16")]["tipo"] == "sapata"
    assert sum(1 for v in fund["vigas"] if v.get("alavanca")) == 3 and len(fund["vigas"]) == 7


def test_fundacoes_em_c50():
    dados = _pacote(projeto_fundacoes_c50())
    por = {tuple(f["pilares"]): f for f in dados["plantas"][0]["fundacoes"]}
    assert len(por) == 15 and sum(len(k) for k in por) == 17            # todo pilar com a sua fundação
    assert [por[k]["estacas"] for k in (("P4",), ("P5",), ("P10",), ("P14",), ("P15",), ("P9", "P17"))] == [2, 5, 4, 3, 5, 6]
    assert por[("P3",)]["altura"] == 60.0 and por[("P3",)]["rodape"] == 40.0
    e = projeto_fundacoes_c50().edificios[0]
    assert (e.fck, e.fck_pilares, e.fck_fundacoes) == (30.0, 50.0, 50.0)
    assert e.pavimentos[-1].cota == pytest.approx(30.0)


def test_vaos_uso_comercial_e_lajes():
    dados = _pacote(projeto_vaos())
    assert not dados["avisos"] and dados["edificio"]["modelo_estrutural"] == "VI"
    lajes = {p["nome"]: p["lajes"] for p in dados["plantas"]}
    assert {x["tipo"] for x in lajes["Tipo"]} == {"Nervurada"} and {x["tipo"] for x in lajes["Cobertura"]} == {"Treliçada"}
    assert all(x["cargas"] == {"G": 0.15, "Uso comercial": 0.5} for x in lajes["Piso 1"] + lajes["Tipo"])
