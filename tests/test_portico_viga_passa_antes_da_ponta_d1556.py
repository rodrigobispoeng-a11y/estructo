"""D-1556 (11/12/2026): a viga que passa pelo pilar com o eixo fora da seção (D-1523/D-1525) liga na projeção do
centro, mesmo quando a ponta dela também fica encostada no pilar.

Oráculo: o pórtico do TQS V26 da OBRA-9 reconstruída em Modelo IV (ESPACIAL/FOR0001.POR, pasta privada). A V211 (30/40)
começa no canto com a V207 (nó 250, (8,236; −4,615)) e passa 2,8 cm fora do P26 (Ø 40, centro (8,008; −4,393)). A
barra 301 vai do canto 250 ao nó do P26 (216) com offset (0,228; 0; 0) na ponta final, e a 303 sai do 216 com o mesmo
offset: a viga liga na projeção do centro (y = −4,393), e o canto é um nó próprio, a 0,2225 m. O Estructo ligava a
V211 pela ponta (o canto fica a 12 cm da face do pilar, menos que a meia largura), com um braço de 32 cm em diagonal e
a mola P1; o P26 girava −4,09 mrad contra −5,65 do TQS (caso VTN).

Caso: Fundação 0, Piso 1 a 3 m. P2 (6; 0) e P3 (3; 0,20), 20 × 20. VA 30/50 de (2,95; 0) a (6; 0): a ponta fica a
0,10 da face do P3 (≤ meia largura 0,15) e a viga passa por ele com a largura entrando 5 cm na seção (D-1525).
Esperado: a ligação no P3 na projeção do centro, x = 3,00, com o braço (0; −0,20); a ponta em (2,95; 0) é nó próprio."""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def test_viga_que_passa_liga_na_projecao_do_centro_e_nao_na_ponta():
    ed = Edificio("D-1556", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.20, fund, fund)
    piso.vigas.append(el.Viga("VA", b=0.30, h=0.50, pontos=[(2.95, 0.0), (6.0, 0.0)]))
    snap = portico.gerar(Projeto(edificios=[ed]), ed)
    topo = _topo_do_pilar(snap, p3)
    ligacoes = [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
    assert ligacoes
    for o in ligacoes:
        assert o.ponto_fisico[0] == pytest.approx(3.0, abs=1e-9)
        assert o.vetor[0] == pytest.approx(0.0, abs=1e-9)
        assert o.vetor[1] == pytest.approx(-0.20, abs=1e-9)
    assert [n for n in snap.nos if math.hypot(n.x - 2.95, n.y) < 1e-6 and n.z > 2.0]


def test_vertice_colado_na_projecao_do_centro_nao_vira_barra_curta():
    """D-1556: a V211 da OBRA-9 tem um vértice a 0,3 mm da projeção do centro do P26; a barra de 0,3 mm entre os dois
    deixava o pórtico em mecanismo no Modelo IV. O vértice a menos de JUNTAR_ESTACOES (5 cm) cai na estação do pilar."""
    ed = Edificio("D-1556b", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.20, fund, fund)
    piso.vigas.append(el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (2.9997, 0.0), (6.0, 0.0)]))
    snap = portico.gerar(Projeto(edificios=[ed]), ed)
    nos = {n.id: n for n in snap.nos}
    offs = {o.id: o for o in snap.offsets}
    for b in snap.barras:
        if b.tipo != "portico" or not b.origem or b.origem[0].motivo != "trecho_viga":
            continue
        a = [nos[b.no_i].x + (offs[b.offset_i].vetor[0] if b.offset_i else 0.0),
             nos[b.no_i].y + (offs[b.offset_i].vetor[1] if b.offset_i else 0.0)]
        c = [nos[b.no_j].x + (offs[b.offset_j].vetor[0] if b.offset_j else 0.0),
             nos[b.no_j].y + (offs[b.offset_j].vetor[1] if b.offset_j else 0.0)]
        assert math.dist(a, c) > 0.01
    topo = _topo_do_pilar(snap, p3)
    assert [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
