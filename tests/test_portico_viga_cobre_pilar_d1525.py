"""D-1525 (VI.5, OBRA-9, 10/12/2026): viga cuja largura cobre parte da seção do pilar, com o eixo fora dela.

Oráculo: o pórtico do TQS V26 da OBRA-9 reconstruída em Modelo IV (ESPACIAL/FOR0001.POR, lido nó a nó, e o EIXO da
V207 no LDF da Superior, «23P26»). A V207 (19/50) passa com o eixo em y = −4,615; o P26 é circular (Ø 40) com o centro em
y = −4,393: o eixo fica 2 cm fora da seção e a largura da viga (meia largura 9,5 cm) entra 7 cm nela. No TQS o nó do P26
(216) é nó da V207: a viga se apoia no pilar. O Estructo deixava a V207 solta e o canto dela com a V209 descia 76 a
80 mm (no TQS, o nó do P26 desce 0,04 mm).

Caso de teste: Fundação 0, Piso 1 a 3 m. P1 (0; 0), P2 (6; 0) e P3 (3; y), 20 × 20, da fundação ao Piso 1. VA (0; 0)–(6;
0), 30 × 50, no Piso 1. Com y = 0,20 a face do P3 fica a 0,10 do eixo e a meia largura (0,15) entra 5 cm na seção:
como no TQS, a VA ganha a estação do P3 em s = 3,00 (projeção do centro), ligada ao nó do pilar por um trecho rígido de
(0; −0,20) no plano. Com y = 0,255 a largura não chega à seção (a face fica a 0,155) e a VA passa solta."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _gerar(y_p3: float):
    ed = Edificio("D-1525", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, _piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, y_p3, fund, fund)
    va = el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)])
    ed.pavimentos[1].vigas.append(va)
    snap = portico.gerar(Projeto(edificios=[ed]), ed)
    return snap, p3


def _topo_do_pilar(snap, p3):
    nos = [n for n in snap.nos if n.origem and any(o.elemento_id == p3.id for o in n.origem)]
    return max(nos, key=lambda n: n.z)


def test_viga_cuja_largura_cobre_a_secao_se_apoia_no_pilar():
    snap, p3 = _gerar(0.20)
    topo = _topo_do_pilar(snap, p3)
    assert topo.z == pytest.approx(3.0)
    ligacoes = [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
    ids = {o.id for o in ligacoes}
    assert len([b for b in snap.barras if b.offset_i in ids or b.offset_j in ids]) == 2   # a VA dos dois lados
    for o in ligacoes:
        assert o.vetor[1] == pytest.approx(-0.20, abs=1e-9)        # do centro do pilar ao eixo da viga
        assert o.ponto_fisico[0] == pytest.approx(3.0, abs=1e-9)   # estação na projeção do centro
    assert any(d.codigo == "K2-PILAR-NA-LARGURA" and "D-1525" in d.mensagem for d in snap.diagnosticos)


def test_largura_que_nao_chega_a_secao_nao_apoia():
    snap, p3 = _gerar(0.255)
    topo = _topo_do_pilar(snap, p3)
    assert not [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
    assert not any(d.codigo == "K2-PILAR-NA-LARGURA" for d in snap.diagnosticos)
