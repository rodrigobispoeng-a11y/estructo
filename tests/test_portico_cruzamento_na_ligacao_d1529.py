"""D-1529 (10/12/2026): o cruzamento de duas vigas em cima da ligação de eixo fora (D-1523/D-1525) não vira nó; as duas
chegam ao nó do pilar.

Oráculo: o pórtico do TQS V26 da OBRA-9 (ESPACIAL/FOR0001.POR, pasta privada), nó 291 do P12 (14/40, centro em
(8,156; 2,487)) na Superior. A V211 (30/40) passa com o eixo em x = 8,236, 1 cm fora da seção, e a V205 (14/50) cruza a
V211 em (8,236; 2,357), 1 cm além da face do pilar. No TQS não há nó nesse cruzamento: a V205 chega ao nó 291 pelas
barras 378/379 (offset (0; −0,13)) e a V211 pelas 520/521 (offset (0,08; −0,13)). Antes, o Estructo punha ali um nó
comum às duas vigas, com um trecho de 1 cm da V205 e outro de 13 cm da V211.

Caso: Fundação 0, Piso 1 a 3 m. VA 30/50 de (0; 0) a (6; 0) sobre P1 (0; 0) e P2 (6; 0); P3 20/20 em (3; 0,20): o eixo
da VA passa na face, a meia largura cobre o centro (D-1523). VB 14/40 de (3,08; −2) a (3,08; 2), sobre P4 e P5, passa
por dentro do P3 e cruza a VA em (3,08; 0): a 10 cm do P3 (≤ meia largura da VA, 15 cm) e dentro da projeção dele no
eixo da VA (x de 2,90 a 3,10). Esperado: nenhum nó de viga em (3,08; 0) e a VB ligada ao nó do P3. Com a VB terminando
na VA (sem passar pelo P3), o encontro continua sendo o apoio dela."""
import math

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _gerar(vb_ate: float):
    ed = Edificio("D-1529", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P4", 3.08, -2.0), ("P5", 3.08, 2.0)):
        _pilar(ed, nome, x, y, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.20, fund, fund)
    piso.vigas.append(el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    piso.vigas.append(el.Viga("VB", b=0.14, h=0.40, pontos=[(3.08, -2.0), (3.08, vb_ate)]))
    if vb_ate < 2.0:
        ed.pilares = [p for p in ed.pilares if p.nome != "P5"]
    return portico.gerar(Projeto(edificios=[ed]), ed), p3


def _nos_em(snap, x, y):
    return [n for n in snap.nos if math.hypot(n.x - x, n.y - y) < 1e-3 and n.z > 2.0]


def test_cruzamento_na_ligacao_nao_vira_no():
    snap, p3 = _gerar(2.0)
    assert not _nos_em(snap, 3.08, 0.0)
    topo = _topo_do_pilar(snap, p3)
    ids = {o.id for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"}
    vigas = {b.origem[0].elemento_id for b in snap.barras if b.offset_i in ids or b.offset_j in ids}
    assert len(vigas) == 2                                   # VA e VB no nó do P3


def test_viga_que_termina_no_encontro_continua_apoiada():
    snap, _p3 = _gerar(0.0)
    assert _nos_em(snap, 3.08, 0.0)
