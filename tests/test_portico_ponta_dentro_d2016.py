"""D-2016 (VI.10d8k, OBRA-4, FOR0001.POR do TQS V26, barras 1399 a 1402): a ponta da viga que termina dentro da seção de
um pilar não «encosta» também no pilar vizinho. Na OBRA-4 a V253 (19/30) termina dentro do P964 (19/30), a 3 cm da face
do P962, e a V254 começa dentro do P962: o TQS liga a V253 só ao P964 (P1 da barra 1400) e a V254 só ao P962 (barra
1402). Com a regra da ponta encostada (meia largura da face), a V253 ligava também ao P962 e o P964 ficava sem viga no
vento X (o P962 a 0,58 e o P961 a 0,80 do deslocamento do TQS).

Caso (construção à mão): Fundação 0, Piso 1 a 3 m, Cobertura a 6 m. VA (0; 0)–(0; 3), 20/40, entre P1 (0; 0) e PD,
30 em y, centro (0; 2,86): a seção vai de y = 2,71 a 3,01 e a ponta da VA (y = 3) fica dentro dela. PC, 30 em y, centro
(0; 3,19): a face fica em y = 3,04, a 4 cm da ponta, menos que a meia largura da VA (10 cm); o nome vem antes do PD,
como o P962 antes do P964. A VB (0; 3,30)–(0; 6) começa dentro do PC e vai ao P2 (0; 6). Esperado com a D-2016: nenhuma
barra da VA no nó do PC, uma no do PD, e o aviso «D-2016»; com o critério em 0, a ponta da VA vai ao PC e o PD fica sem
ela (o defeito da OBRA-4).
"""
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, fund, b=0.20, h=0.20):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _gerar(criterio=None):
    ed = Edificio("D-2016", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, _cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund)
    _pilar(ed, "P2", 0.0, 6.0, fund)
    pa = _pilar(ed, "PD", 0.0, 2.86, fund, b=0.20, h=0.30)
    pb = _pilar(ed, "PC", 0.0, 3.19, fund, b=0.20, h=0.30)
    va = el.Viga("VA", b=0.20, h=0.40, pontos=[(0.0, 0.0), (0.0, 3.0)])
    vb = el.Viga("VB", b=0.20, h=0.40, pontos=[(0.0, 3.30), (0.0, 6.0)])
    piso.vigas += [va, vb]
    proj = Projeto(edificios=[ed])
    if criterio is not None:
        proj.criterios.append(Criterio("portico_ponta_dentro_nao_encosta", criterio, "edifício", ed.id))
    return portico.gerar(proj, ed), pa, pb, va


def _barras_da_viga_no_pilar(snap, pilar, viga):
    nos = {n.id for n in snap.nos if n.origem and n.origem[0].elemento_id == pilar.id and abs(n.z - 3.0) < 0.01}
    lig = {o.id for o in snap.offsets if o.no_analitico in nos}
    return [b for b in snap.barras if b.origem and b.origem[0].elemento_id == viga.id
            and (b.no_i in nos or b.no_j in nos or b.offset_i in lig or b.offset_j in lig)]


def test_ponta_dentro_de_um_pilar_nao_encosta_no_vizinho():
    snap, pa, pb, va = _gerar()
    assert snap.erros == []
    assert _barras_da_viga_no_pilar(snap, pb, va) == []
    assert len(_barras_da_viga_no_pilar(snap, pa, va)) == 1
    assert any("D-2016" in d.mensagem and d.elemento_id == pb.id for d in snap.diagnosticos)


def test_criterio_desligado_encosta_nos_dois():
    snap, pa, pb, va = _gerar(0.0)
    assert _barras_da_viga_no_pilar(snap, pb, va) != []
    assert _barras_da_viga_no_pilar(snap, pa, va) == []
    assert not any("D-2016" in d.mensagem for d in snap.diagnosticos)
