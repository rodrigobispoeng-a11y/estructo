"""VI.11l: a obra-padrão de lajes especiais em C50, a sonda do empuxo da escada e o que a ponte leva delas ao TQS."""
from __future__ import annotations

import pytest

from estructo.geometria import poligonos as pg
from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50
from tools.sonda_escada_tqs import projeto as projeto_sonda


@pytest.mark.parametrize("projeto", [projeto_lajes_c50, projeto_sonda])
def test_modelo_valido(projeto):
    assert not [p for p in validar(projeto()) if p.severidade == ERRO]


def test_lajes_c50_cobrem_a_planta_e_vao_em_c50():
    """Área à mão: 21 × 13 = 273 m² em cada piso, medida entre eixos."""
    proj = projeto_lajes_c50()
    e = proj.edificios[0]
    por = {p.nome: p for p in e.pavimentos}
    for nome in ("Piso 1", "Piso 2", "Tipo", "Cobertura"):
        assert sum(abs(pg.area(x.contorno)) for x in por[nome].lajes) == pytest.approx(273.0)
    assert [por[n].lajes[0].tipo for n in ("Piso 1", "Piso 2", "Tipo", "Cobertura")] == ["Nervurada", "Treliçada", "Maciça", "Nervurada"]
    assert len(por["Tipo"].lajes[0].capiteis_macica) == len(por["Cobertura"].lajes[0].nervura.capiteis) == 2
    dados = ida.pacote(e, proj)
    assert not dados["avisos"]
    assert [dados["edificio"][k] for k in ("fck_vigas_lajes", "fck_pilares", "fck_fundacoes")] == [50.0] * 3


def test_sonda_da_escada_vai_inteira():
    proj = projeto_sonda()
    dados = ida.pacote(proj.edificios[0], proj, escada_inteira=True)
    escadas = next(p for p in dados["plantas"] if p["nome"] == "Tipo")["escadas_ldf"]
    assert (len(escadas["lances"]), len(escadas["patamares"]), len(escadas["vigas"])) == (4, 4, 4)
