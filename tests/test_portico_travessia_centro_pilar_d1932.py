"""D-1932 (VI.10b3k, 11/12/2026): a viga que atravessa o pilar em linha reta, com um vértice do eixo dentro dele fora do
centro, apoia na projeção do centro do pilar, e não no vértice.

Oráculo: o pórtico do TQS V26 da OBRA-2 em Modelo IV (ESPACIAL/FOR0001.POR, pasta privada). A VPROT101 (30/70, eixo
x = 14,534) passa reta pelo P29 (40 × 50 girado, centro (14,434; 11,5468), y de 11,347 a 11,747); o eixo dela tem um
vértice em y = 11,4168, onde a V122 encosta. No .POR as barras 568 e 570 da viga chegam ao nó 486, (14,534; 11,5468): a
projeção do centro; o vértice é o nó 402, só da V122. Sem trecho rígido nas duas (a face fica a 0,20 do centro, menos
que 0,3·h = 0,21). O Estructo apoiava no vértice: o vão da esquerda acabava 13 cm antes e, no caso VTN, o M− no P29
saía −318/−338 contra −353/−371 kN·m do TQS (com o apoio no centro: −358/−376).

Caso (cálculo à mão): Fundação 0, Piso 1 a 3 m. P1 (0; 0) e P3 (6; 0), 20 × 20; P2 (3; 0), 40 × 40 (faces x = 2,8 e
3,2). VA 30/70 com os pontos (0; 0), (2,87; 0) e (6; 0): o vértice 2,87 fica dentro do P2, 13 cm antes do centro.
Trecho rígido de cada lado: 0,20 − 0,3 × 0,70 = −0,01 → nulo. Esperado: as duas ligações da VA no P2 em x = 3,00,
braço (0; 0) (antes: 2,87 à esquerda e 2,87 + (0,33 − 0,21) = 2,99 à direita).
Contraprova: a viga que dobra dentro do pilar segue apoiada no vértice (sem conferência no TQS)."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _gerar(pontos, **crit):
    """As pontas (x, y) das barras da VA que chegam ao nó do topo do P2, no começo do trecho deformável."""
    ed = Edificio("D-1932", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P3", 6.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 3.0, 0.0, fund, fund)
    for lc in p2.lances:
        lc.b, lc.h = 0.40, 0.40
    piso.vigas.append(el.Viga("VA", b=0.30, h=0.70, pontos=pontos))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio(k, float(v), "edifício", ed.id) for k, v in crit.items()]
    snap = portico.gerar(proj, ed)
    topo = _topo_do_pilar(snap, p2)
    offs = {o.id: o for o in snap.offsets}
    pontas = []
    for b in snap.barras:
        if not b.origem or b.origem[0].motivo != "trecho_viga":
            continue
        for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
            if no == topo.id:
                v = offs[off].vetor if off else (0.0, 0.0, 0.0)
                pontas.append((topo.x + v[0], topo.y + v[1]))
    return pontas


def test_viga_reta_com_vertice_dentro_do_pilar_apoia_no_centro():
    pontas = _gerar([(0.0, 0.0), (2.87, 0.0), (6.0, 0.0)])
    assert len(pontas) == 2
    for x, y in pontas:
        assert x == pytest.approx(3.0, abs=1e-9)
        assert y == pytest.approx(0.0, abs=1e-9)


def test_viga_que_dobra_dentro_do_pilar_segue_no_vertice():
    # a contraprova é da regra da travessia: sem a D-2043 (o trecho deformável até a face menos 0,3·h leva a ponta
    # desenhada a 7 cm da face para dentro do pilar)
    pontas = _gerar([(0.0, 0.0), (2.87, 0.0), (3.1, 3.0)], portico_trecho_rigido_ponta_dentro_retangular=0)
    assert pontas
    assert any(x == pytest.approx(2.87, abs=1e-9) for x, _y in pontas)
