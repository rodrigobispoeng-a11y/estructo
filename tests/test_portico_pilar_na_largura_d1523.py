"""D-1523 (VI.5, OBRA-9, 10/12/2026): pilar com o centro fora do eixo da viga, mas dentro da largura dela.

Oráculo: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR, lido nó a nó). O P205 (14/30) nasce na V211 (30/40) com o
centro em x = 8,156 e o eixo da viga em x = 8,236: 8 cm fora, o eixo passa 1 cm fora da seção. O nó do pilar (443)
liga ao nó do eixo da viga (444) pela barra 483, de material RIGID e seção 1 (trecho rígido), a 4,08; a viga é dividida
nesse nó (barras 491 e 492). Antes o Estructo deixava a base do pilar solta, presa só por faixas da laje (D-1050).

Caso de teste: Fundação 0, Piso 1 a 3 m, Cobertura a 6 m. P1 (0; 0) e P2 (6; 0), 20 × 20, até o Piso 1. VA (0; 0)–(6; 0),
30 × 50, no Piso 1. P3, 20 × 20, nasce na VA (nasce_em = Viga) com o centro em (3; 0,12): o eixo da VA passa 2 cm fora
da seção (0,12 − 0,10) e dentro da largura (0,12 ≤ 0,30/2). Esperado, como no TQS: a VA ganha a estação do P3 em
s = 3,00 (projeção do centro), ligada ao nó do pilar por um trecho rígido de (0; −0,12) no plano."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _gerar(y_p3: float):
    ed = Edificio("D-1523", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, y_p3, piso, piso, nasce_em="Viga")
    va = el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)])
    piso.vigas.append(va)
    snap = portico.gerar(Projeto(edificios=[ed]), ed)
    return snap, p3, va


def _base_do_pilar(snap, p3):
    nos = [n for n in snap.nos if n.origem and n.origem[0].elemento_id == p3.id]
    return min(nos, key=lambda n: n.z)


def test_viga_cuja_largura_cobre_o_centro_liga_o_pilar_por_trecho_rigido():
    snap, p3, va = _gerar(0.12)
    base = _base_do_pilar(snap, p3)
    assert base.z == pytest.approx(3.0)
    ligacoes = [o for o in snap.offsets if o.no_analitico == base.id and o.motivo == "ligacao_viga_pilar"]
    ids = {o.id for o in ligacoes}
    barras = [b for b in snap.barras if b.offset_i in ids or b.offset_j in ids]
    assert len(barras) == 2                      # as duas barras da VA, de cada lado do P3
    for o in ligacoes:
        assert o.vetor[1] == pytest.approx(-0.12, abs=1e-9)        # do centro do pilar ao eixo da viga
        assert o.ponto_fisico[0] == pytest.approx(3.0, abs=1e-9)   # estação na projeção do centro
    assert any(d.codigo == "K2-PILAR-NA-LARGURA" for d in snap.diagnosticos)
    assert not any(d.codigo == "S11-FAIXA-LAJE" and d.elemento_id == p3.id for d in snap.diagnosticos)


def test_centro_fora_da_largura_nao_liga():
    """Contraprova: com o centro a 0,26 do eixo a face fica a 0,16, fora da meia largura 0,15 (D-1525: com 0,20 a largura
    já entraria 5 cm na seção e a VA se apoiaria no P3), e a VA não passa pelo P3."""
    snap, p3, _va = _gerar(0.26)
    base = _base_do_pilar(snap, p3)
    assert not [o for o in snap.offsets if o.no_analitico == base.id and o.motivo == "ligacao_viga_pilar"]
    assert not any(d.codigo == "K2-PILAR-NA-LARGURA" for d in snap.diagnosticos)
