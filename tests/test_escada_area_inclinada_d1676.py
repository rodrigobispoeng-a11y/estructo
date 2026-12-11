"""VI.10d9f (D-1676, D-1677): cargas lançadas do lance de escada na área inclinada, como o TQS, e o patamar no DFS da
ponta comum dos lances.

D-1676. Oráculo à mão (caso do K.9b1, independente do código): lance de 1,96 × 1,20 m em projeção, espelho 17,5 cm e
piso 28 cm. tg α = 0,175 / 0,28 = 0,625; 1 / cos α = √(1 + 0,625²) = √1,390625 = 1,179247642. Área inclinada =
2,352 × 1,179247642 = 2,773590454 m². Revestimento 1,0 kN/m² → 2,773590454 kN; uso 2,5 kN/m² → 6,933976135 kN. O peso
próprio não muda (volume real, 12,07897613 kN do K.9b1). Com o critério «Projeção horizontal», 2,352 e 5,88 kN (K.9b1).

Conferência com o TQS (OBRA-4, 06-TIPO, GREFOR.LST, «Carga lançada» por laje): lance L8012 'E12' de 2,49 m (contorno) ×
1,22 m, 9 espelhos em 1,53 m (17 cm) e piso 28 cm, carga ESCADA de 0,3 tf/m² acidental e 0,1 tf/m² permanente: o TQS lança
1,08 e 0,36 tf. À mão: 2,49 × 1,22 × √(1 + (0,17 / 0,28)²) = 3,0378 × 1,169881 = 3,55387 m² → 1,0662 e 0,3554 tf (−1,3 %;
em projeção seriam 0,911 e 0,304 tf, −16 %).

D-1677. LDF reduzido do ROOFTOP da OBRA-4 (coordenadas inventadas): lance E1 do piso de baixo ao patamar (DFS 306 → 163
cm) e E2 do patamar ao piso (163 → 0), patamar e viga dele no PAX 1 sem desnível dado. As pontas dos dois lances se
encontram no DFS 163 cm: o patamar fica a 1,63 m abaixo da planta. A meia altura da planta de baixo (3,06 / 2 = 1,53 m)
deixava o topo do E1 e o pé do E2 sem grelha e a metade de cada lance fora do modelo.
"""
import math

import pytest

from estructo.analitico import escadas as aesc
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

from test_escada_k9b1 import _com_escada
from test_pax_pelo_dfs_dos_lances_vi10b11 import BASE, TIPO

FATOR = 9.80665
INCLINADA = 2.352 * 1.179247642


def _da_escada(proj, ed, tipo):
    s = som.somar(proj, ed, tipo.id)
    return {p.caso: p.total for p in s.parcelas if p.elemento_id == "E1"}


def test_cargas_lancadas_na_area_inclinada_por_padrao():
    proj, ed, tipo, _e1 = _com_escada()
    assert _da_escada(proj, ed, tipo) == pytest.approx(
        {"PP": 12.07897613, "Permanente": 2.773590454, "Variável": 6.933976135}, rel=1e-9)
    assert INCLINADA == pytest.approx(2.773590454, rel=1e-9)


def test_criterio_projecao_horizontal_volta_ao_k9b1():
    proj, ed, tipo, _e1 = _com_escada()
    proj.criterios.append(Criterio("cargas_area_escada", som.ESCADA_PROJECAO, "edifício", ed.id))
    assert _da_escada(proj, ed, tipo) == pytest.approx({"PP": 12.07897613, "Permanente": 2.352, "Variável": 5.88},
                                                       rel=1e-9)


def test_lance_da_obra4_como_o_grefor_do_tqs():
    proj, ed, tipo, _e1 = _com_escada()
    tipo.escadas[:] = [el.Escada("E1", id="E1", pontos=[(0.0, 0.0), (0.0, 2.49)], largura=1.22, espessura=0.15,
                                 espelho=0.17, piso=0.28, desnivel_inicio=1.53, desnivel_fim=0.0,
                                 cargas=[el.CargaAplicada("Permanente", 0.1 * FATOR, "ESCADA"),
                                         el.CargaAplicada("Variável", 0.3 * FATOR, "ESCADA")])]
    t = _da_escada(proj, ed, tipo)
    assert 2.49 * 1.22 * math.sqrt(1 + (0.17 / 0.28) ** 2) == pytest.approx(3.55387, rel=1e-5)
    assert t["Variável"] / FATOR == pytest.approx(0.3 * 3.55387, rel=1e-5)
    assert t["Permanente"] / FATOR == pytest.approx(0.1 * 3.55387, rel=1e-5)
    assert t["Variável"] / FATOR == pytest.approx(1.08, rel=0.02)          # GREFOR.LST do TQS, caso 4
    assert t["Permanente"] / FATOR == pytest.approx(0.36, rel=0.02)        # caso 3


ROOFTOP = (TIPO.replace("INC 122.00 122.00 153.00 306.00", "INC 122.00 122.00 163.00 306.00")
           .replace("12 LIV DFS 153.00 13 LIV DFS 153.00", "12 LIV DFS 163.00 13 LIV DFS 163.00")
           .replace("LANCE 28.00 17.00 10 AREA 1.0 -\n         INC 122.00 122.00 0.00 153.00",
                    "LANCE 28.00 20.00 8 AREA 1.0 -\n         INC 122.00 122.00 0.00 163.00")
           .replace("23 LIV DFS 153.00 22 LIV DFS 153.00", "23 LIV DFS 163.00 22 LIV DFS 163.00"))


@pytest.fixture(scope="module")
def rooftop():
    assert ROOFTOP.count("163.00") == 6
    plantas = [PlantaTQS("Rooftop", "Tipo", 3.06, 3.06, ler_ldf(ROOFTOP, FATOR)),
               PlantaTQS("Base", "Tipo", 0.0, 3.06, ler_ldf(BASE, FATOR))]
    return edificio_de_ldf("Teste", plantas, 30.0)


def test_patamar_no_dfs_da_ponta_comum_dos_lances(rooftop):
    e, avisos = rooftop
    pav = next(p for p in e.pavimentos if p.nome == "Rooftop")
    assert [(n.numero, n.desnivel) for n in pav.niveis_auxiliares] == [(1, pytest.approx(1.63))]
    assert any("Rooftop: desnível do nível auxiliar 1 (PAX 1) pela ponta comum dos lances LE1, LE2 (DFS dos cantos): "
               "1.630 m" in a for a in avisos)
    pontas = {(p.nome, p.ponta): p for p in aesc.pontas(e, pelos_patamares=False) if p.pavimento_id == pav.id}
    assert pontas[("E1", "topo")].z == pytest.approx(3.06 - 1.63)
    assert pontas[("E1", "topo")].grelha == (pav.id, 1, 1)
    assert pontas[("E2", "pé")].grelha == (pav.id, 1, 1)
