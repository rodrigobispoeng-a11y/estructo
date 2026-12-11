"""D-2015 (VI.10d8j, OBRA-4, FOR0001.POR do TQS V26): o pilar cujo centro cai na largura da viga (D-1523), mas no trecho
dela que passa por dentro de outro pilar, não liga à viga. Na OBRA-4 o baldrame V31 (105/40) cruza o bloco P8924
(170/70) e o P924 (25/50), ao lado, tem o centro a 40 cm do eixo: o TQS leva a V31 de face a face do bloco (barras 91 e
92, com offsets ao centro dele) e não liga o P924 a ela; o P924 fica só na V3 (barras 9 e 10). Com a ligação, a base do
P924 travava o giro e o pilar levava 2,8× o cortante em Y do TQS.

Caso (construção à mão): Fundação 0, Piso 1 a 3 m, Cobertura a 6 m. VA (0; 0)–(6; 0), 30/50, no Piso 1, entre P1 (0; 0)
e P2 (6; 0). P4 50/50 com centro em (3; −0,21): a seção vai de y = −0,46 a 0,04 e a VA cruza o P4 de x = 2,75 a 3,25.
P3 20/20 nasce em viga com centro em (3,1; 0,15): o eixo da VA passa 5 cm fora da seção (0,15 − 0,10) e o centro está a
0,15 = meia largura da VA (D-1523 liga); a projeção do centro, x = 3,1, cai dentro do P4. A VB (3,1; 0,15)–(3,1; 3),
20/40, entre o P3 e o P5 (3,1; 3), dá ao P3 a sua ligação. Esperado com a D-2015: nenhuma barra da VA no nó do P3 e o
aviso «D-2015»; com o critério em 0, as duas barras da VA ligam ao P3 (regra da D-1523).
"""
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce, morre, lado=0.20, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = lado, lado
    ed.pilares.append(p)
    return p


def _gerar(criterio=None):
    ed = Edificio("D-2015", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, _cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    _pilar(ed, "P4", 3.0, -0.21, fund, fund, lado=0.50)
    _pilar(ed, "P5", 3.1, 3.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.1, 0.15, piso, piso, nasce_em="Viga")
    va = el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)])
    vb = el.Viga("VB", b=0.20, h=0.40, pontos=[(3.1, 0.15), (3.1, 3.0)])
    piso.vigas += [va, vb]
    proj = Projeto(edificios=[ed])
    if criterio is not None:
        proj.criterios.append(Criterio("portico_largura_fora_de_pilar_cruzado", criterio, "edifício", ed.id))
    return portico.gerar(proj, ed), p3, va


def _barras_da_va_no_p3(snap, p3, va):
    base = min((n for n in snap.nos if n.origem and n.origem[0].elemento_id == p3.id), key=lambda n: n.z)
    lig = {o.id for o in snap.offsets if o.no_analitico == base.id}
    return [b for b in snap.barras if b.origem and b.origem[0].elemento_id == va.id
            and (b.no_i == base.id or b.no_j == base.id or b.offset_i in lig or b.offset_j in lig)]


def test_pilar_na_largura_dentro_de_outro_pilar_nao_liga():
    snap, p3, va = _gerar()
    assert snap.erros == []
    assert _barras_da_va_no_p3(snap, p3, va) == []
    assert any("D-2015" in d.mensagem and d.elemento_id == p3.id for d in snap.diagnosticos)


def test_criterio_desligado_liga_pela_d1523():
    snap, p3, va = _gerar(0.0)
    assert len(_barras_da_va_no_p3(snap, p3, va)) == 2
    assert not any("D-2015" in d.mensagem for d in snap.diagnosticos)
