"""D-1442 (10/12/2026, OBRA-4): estações da viga a menos de 5 cm viram um nó só no pórtico.

Caso da OBRA-4 (topo, x = 31,10): duas vigas de alturas diferentes no mesmo alinhamento, a ponta de uma sobreposta à
da outra por 1 cm. Cada ponta cai sobre o eixo da outra (encontro em T), e os dois encontros ficam a 1 cm um do outro:
o pórtico criava trechos de viga de 1 cm (rigidez 12EI/L³ da ordem de 1e13) e dois elos rígidos, e o resíduo do solve
ficava no limite de 1e-6 (passava ou falhava pelo arredondamento).

Oráculo (à mão): V1 15 × 50 de (0; 0) a (0; 5), V2 15 × 30 de (0; 4,99) a (0; 9), pilares nas pontas de fora. Sem a
regra: trechos de V1 de 4,99 e 0,01 m, de V2 de 0,01 e 4,01 m, e dois elos. Com a regra: nenhum trecho de viga abaixo de
5 cm e um elo só entre as duas vigas (salto de 0,10 m: nós a 3 − 0,25 = 2,75 e 3 − 0,15 = 2,85).
"""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=nasce.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)


def _gerar():
    ed = Edificio("Pórtico", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund)
    _pilar(ed, "P2", 0.0, 9.0, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (0.0, 5.0)])
    v2 = el.Viga("V2", b=0.15, h=0.30, pontos=[(0.0, 4.99), (0.0, 9.0)])
    cob.vigas += [v1, v2]
    return portico.gerar(proj, ed), v1, v2


def test_nenhum_trecho_de_viga_de_centimetros():
    s, _v1, _v2 = _gerar()
    assert s.erros == []
    for b in s.barras:
        if b.tipo != "portico" or not any(o.motivo == "trecho_viga" for o in b.origem):
            continue
        a, c = s.no(b.no_i), s.no(b.no_j)
        assert math.dist((a.x, a.y), (c.x, c.y)) >= portico.JUNTAR_ESTACOES - 1e-9


def test_um_elo_so_entre_as_duas_vigas():
    s, v1, v2 = _gerar()
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and any(o.motivo == "encontro_vigas" for o in b.origem)]
    assert len(elos) == 1
    (elo,) = elos
    assert {o.elemento_id for o in elo.origem} == {v1.id, v2.id}
    assert sorted((s.no(elo.no_i).z, s.no(elo.no_j).z)) == pytest.approx([2.75, 2.85])
