"""VI.11f4g (D-3132): a ponta da viga desenhada até o canto com outra viga, fora do pilar escolhido como apoio, apoia no
pilar no meio do corte do eixo prolongado.

Oráculo: geometria à mão, na forma da V310 da OBRA-10. P1 de 20 × 40 com faces em x = ±0,10 e y = ±0,20. A V2 (20/60) sai a 45° de
q = (0,15; 0,10), fora do P1 (5 cm da face, menos que b/2). Prolongado para trás, o eixo entra no P1 em (0,10; 0,05) e sai em
(−0,10; −0,15): face a 0,05·√2 = 0,0707 m da ponta, corda 0,20·√2 = 0,2828 m, meio a 0,0707 + 0,1414 = 0,2121 m.
Na grelha o apoio para em face + 0,3·h quando isso vem antes do meio: 0,3 × 0,60 = 0,18 > 0,1414, fica o meio (0,2121); com
h = 0,40 seria 0,0707 + 0,12 = 0,1907. No TQS (OBRA-10): 7,9 cm de apoio da V310 no P40, com o nó no meio dele.
"""
import math

import pytest

from estructo.analitico import grelha, portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import entrada as en

R2 = math.sqrt(2.0)
FACE, MEIO = 0.05 * R2, 0.15 * R2
Q, FIM = (0.15, 0.10), (3.15, 3.10)


def _pilar(ed, nome, x, y, b, h):
    fund = ed.pavimentos[0]
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _edificio(declarado=True, h=0.60):
    ed = Edificio("D-3132", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.40)
    _pilar(ed, "P2", *FIM, 0.20, 0.20)
    _pilar(ed, "P3", -4.0, 0.10, 0.20, 0.20)
    v1 = el.Viga("V1", b=0.20, h=0.60, pontos=[(-4.0, 0.10), Q])
    v2 = el.Viga("V2", b=0.20, h=h, pontos=[Q, FIM], apoios=[p1.id] if declarado else [])
    piso = ed.pavimentos[1]
    piso.vigas += [v1, v2]
    return ed, piso, v1, v2, p1


def test_face_e_meio_do_corte():
    _e, _pav, _v1, v2, p1 = _edificio()
    poli = [(-0.10, -0.20), (0.10, -0.20), (0.10, 0.20), (-0.10, 0.20)]
    assert portico.entrada_no_pilar_declarado(v2, [Q, FIM], 0.0, p1.id, poli) == pytest.approx((FACE, MEIO))
    # a mesma viga desenhada ao contrário: a ponta é o fim
    assert portico.entrada_no_pilar_declarado(v2, [FIM, Q], 3 * R2, p1.id, poli) == pytest.approx((FACE, MEIO))
    assert portico.entrada_no_pilar_declarado(v2, [Q, FIM], 0.0, "outro", poli) is None
    longe = [(x - 0.10, y) for x, y in poli]                       # a 15 cm da face, mais que b/2
    assert portico.entrada_no_pilar_declarado(v2, [Q, FIM], 0.0, p1.id, longe) is None


def test_entrada_apoia_no_pilar_e_nao_na_viga_do_canto():
    e, pav, _v1, v2, _p1 = _edificio()
    ent = en.entrada_da_viga(e, pav.id, v2.id)
    assert [a.nome for a in ent.apoios] == ["P1", "P2"]
    assert (ent.apoios[0].s0, ent.apoios[0].s1) == pytest.approx((-(FACE + 0.20 * R2), -FACE))
    assert ent.vaos[0].s0 == pytest.approx(-FACE) and len(ent.vaos) == 1


def test_sem_o_pilar_escolhido_nada_muda():
    e, pav, _v1, v2, _p1 = _edificio(declarado=False)
    assert "P1" not in [a.nome for a in en.entrada_da_viga(e, pav.id, v2.id).apoios]


def test_portico_comeca_a_viga_no_meio_do_corte():
    e, _pav, v1, v2, _p1 = _edificio()
    snap = portico.gerar(Projeto(edificios=[e]), e)
    barras = sorted((b for b in snap.barras_de(v2.id) if b.origem[0].intervalo), key=lambda b: b.origem[0].intervalo)
    assert barras[0].origem[0].intervalo[0] == pytest.approx(-MEIO)
    of = next(o for o in snap.offsets if o.id == barras[0].offset_i)
    assert of.vetor[:2] == pytest.approx((Q[0] - 0.15, Q[1] - 0.15))                      # do centro do P1 a (0; −0,05)
    # o canto da V1 não vira nó da V2
    assert {n for b in barras for n in (b.no_i, b.no_j)}.isdisjoint(
        {n.id for n in snap.nos if math.dist((n.x, n.y), Q) < 1e-3})
    assert v1.id


@pytest.mark.parametrize("h, alem", [(0.60, MEIO), (0.40, FACE + 0.12)])
def test_grelha_apoia_no_meio_do_corte_ou_a_tres_decimos_da_altura(h, alem):
    e, pav, _v1, v2, p1 = _edificio(h=h)
    snap = grelha.gerar(Projeto(edificios=[e]), e, pav.id)
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    pontas = [nos[n] for b in snap.barras_de(v2.id) for n in (b.no_i, b.no_j)]
    s = min(((x - Q[0]) + (y - Q[1])) / R2 for x, y in pontas)
    assert s == pytest.approx(-alem, abs=1e-5)
    assert p1.id


def test_chamadas_dos_grampos_da_viga_curta_nao_se_cobrem():
    """Viga de 1,60 m: as chamadas dos dois grampos (1,9 cm de papel cada, em 3,2 cm de viga a 1:50) não cabem lado a lado."""
    from types import SimpleNamespace as NS

    from estructo.aplicacoes import viga_desenho as vd
    v = vd._Viga.__new__(vd._Viga)
    v.arm = NS(marca=lambda g: g.n)
    v.X = lambda s: s * 100 / vd.E
    grampo = {"qtd": 1, "phi": 6.3, "largura": 12}
    esq, meio = NS(n=3, s0=0.0, s1=0.26, sentido=1, **grampo), NS(n=5, s0=3.0, s1=3.26, sentido=1, **grampo)
    curta, longa = (NS(n=4, s0=L - 0.24, s1=L, sentido=-1, **grampo) for L in (1.60, 6.0))
    assert v._linhas_das_chamadas([esq, curta]) == [0, 1]
    assert v._linhas_das_chamadas([esq, longa]) == [0, 0]
    assert v._linhas_das_chamadas([esq, curta, meio]) == [0, 1, 0]
