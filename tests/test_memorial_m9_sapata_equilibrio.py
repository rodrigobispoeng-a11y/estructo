"""U.15m (28/11/2026): memória da sapata do equilíbrio da viga alavanca (a sapata do P2), pelo cálculo que o motor da
viga alavanca fez dela (`motor_alavanca.calcular`, `resultado["sapata2"]`), passo a passo em tf, com o passo que não
atende apontado. A memória não calcula: escreve as verificações do motor do SapataCalc.

Caso de `test_memorial_m4c_alavanca` (S2 de 1,80 × 1,80 m, h = 0,50 m, c = 3,0 cm, malha Ø10; P2 com o Ø 12,5 do
arranque padrão). Conferência à mão do arranque (NBR 6118:2023, 22.6.4.1.2, regra do SapataCalc): trecho reto =
h − c − Øx − Øy − 3,5·Øp = 50 − 3,0 − 1,0 − 1,0 − 3,5·1,25 = 40,6 cm; o motor dá ℓb,nec = 41,7 cm > 40,6 cm → NÃO
ATENDE, e a memória aponta esse passo.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest
from test_memorial_m4c_alavanca import _montar

from estructo import memoria as me
from estructo.fundacoes.sapatas import memoria_sapata as ms
from estructo.fundacoes.sapatas import processamento as ps


@pytest.fixture(scope="module")
def caso():
    proj, ed, s1 = _montar()
    pil = NS(pilares={s1.pilares[0]: NS(lances=[NS(cota_base=0.0, resultado=NS(escolha=NS(arranjo=NS(
        bitola_mm=12.5, bitola_canto_mm=None))))])})
    proc = ps.processar(proj, ed, pilares=pil)
    return ed, proc


def test_memoria_da_sapata_do_equilibrio(caso):
    ed, proc = caso
    ap = next(iter(proc.alavancas.values()))
    m = ms.memoria_da_sapata_do_equilibrio(ed, ap)
    s2 = ed.pavimentos[0].sapatas[1]
    assert m.elemento_id == s2.id and m.elemento == f"Sapata {s2.nome} (equilíbrio da VA1)"
    titulos = [s.titulo for s in m.secoes]
    assert titulos[0] == "Dados da sapata" and "Flexão e armaduras (17.2.2 e 17.3.5.2.1)" in titulos
    arr = [v for v in m.verificacoes() if v.nome == "Arranque dos pilares"]
    assert arr and arr[0].situacao == me.NAO_ATENDE and "40,6 cm" in arr[0].calculo
    assert any(v.nome == "Arranque dos pilares" for _k, _t, v in m.falhas())
    assert "kN" not in " ".join(v.calculo for v in m.verificacoes())


def test_entra_no_memorial_das_fundacoes(caso):
    ed, proc = caso
    nomes = [m.elemento for m in ms.memorias_do_processamento(ed, proc)]
    s2 = ed.pavimentos[0].sapatas[1]
    assert f"Sapata {s2.nome} (equilíbrio da VA1)" in nomes and "Viga alavanca VA1" in nomes
