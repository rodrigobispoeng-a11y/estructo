"""VI.10b3g (D-1853, OBRA-8 00-TOPO-FUND, 11/12/2026): ponta da viga sobre o bloco, longe do pilar que nasce nele.

Oráculo: o pórtico do TQS da OBRA-8 (ESPACIAL/FOR0001.POR, rodada de 11/11/2026, lido barra a barra; números só na pasta
privada). O baldrame V23 (25/50) começa no nó 40 do LDF, na borda do bloco B3 («40P8003»), em (26,99; 57,19); o P3 nasce
no bloco com o centro em (25,19; 55,99). No .POR a barra 66 da V23 sai do nó 3 (base do P3, apoio elástico do bloco) com
o offset rígido (1,801; 1,050; 0) até a ponta da viga: a viga apoia na base do pilar por trecho rígido. O Estructo
deixava a ponta solta e a torre da escada (P955–P959, que nascem na V23) recalcava 2,6 mm e pendurava a viga.

Caso de teste: Fundação 0, Piso 1 a 3 m. P1 (0; 0) 20 × 20 no bloco B1 (contorno local ±1,95 × ±1,20, origem no P1) e
P2 (6; 0) 20 × 20, os dois até o Piso 1. VA (1,8; 0)–(6; 0), 25 × 50, na Fundação: começa dentro do bloco, 1,7 m além da
face do P1. Esperado, como no TQS: a VA ganha a estação do P1 em s = 0, ligada ao nó da base por trecho rígido de
(1,8; 0; 0) no plano (do centro do pilar à ponta da viga). Contraprova: sem o bloco, nada liga."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _gerar(com_bloco: bool):
    ed = Edificio("D-1853", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, _piso = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, fund, nasce_em=el.APOIOS_PILAR[3] if com_bloco else el.APOIOS_PILAR[0])
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    if com_bloco:
        fund.blocos.append(el.BlocoEstacas("B1", origem=(0.0, 0.0),
                                           contorno=[(-1.95, -1.2), (1.95, -1.2), (1.95, 1.2), (-1.95, 1.2)],
                                           pilares=[p1.id]))
    fund.vigas.append(el.Viga("VA", b=0.25, h=0.50, pontos=[(1.8, 0.0), (6.0, 0.0)]))
    return portico.gerar(Projeto(edificios=[ed]), ed), p1


def _base(snap, p1):
    return min((n for n in snap.nos if n.origem and n.origem[0].elemento_id == p1.id), key=lambda n: n.z)


def test_ponta_da_viga_no_bloco_liga_a_base_do_pilar_por_trecho_rigido():
    snap, p1 = _gerar(True)
    base = _base(snap, p1)
    assert base.z == pytest.approx(0.0)
    ligacoes = [o for o in snap.offsets if o.no_analitico == base.id and o.motivo == "ligacao_viga_pilar"]
    assert len(ligacoes) == 1
    assert ligacoes[0].vetor[0] == pytest.approx(1.8, abs=1e-9)
    assert ligacoes[0].vetor[1] == pytest.approx(0.0, abs=1e-9)
    ids = {o.id for o in ligacoes}
    assert len([b for b in snap.barras if b.offset_i in ids or b.offset_j in ids]) == 1
    assert any(d.codigo == "K2-PILAR-NA-LARGURA" and "D-1853" in d.mensagem for d in snap.diagnosticos)


def test_sem_bloco_a_ponta_fica_solta():
    snap, p1 = _gerar(False)
    base = _base(snap, p1)
    assert not [o for o in snap.offsets if o.no_analitico == base.id and o.motivo == "ligacao_viga_pilar"]
