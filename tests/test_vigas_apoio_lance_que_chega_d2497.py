"""D-2497 (VI.11c3j): a viga apoia no lance do pilar que CHEGA à planta, não no que sobe com outra seção.

À mão: V1 em x, de (0; 0) a (10; 0), no Piso 1, sobre P1 e P3 (20 × 20) e P2 em x = 5, com 0,40 m ao longo da viga até o
Piso 1 e 0,20 m acima dele. Apoio P2: 5 ∓ 0,20 = [4,80; 5,20]; vãos livres [0,10; 4,80] e [5,20; 9,90]. Na Cobertura, onde
chega o lance de 0,20 m: [4,90; 5,10]. Caso inverso (0,20 m embaixo e 0,40 m em cima): 0,20 m no Piso 1.
No TQS (geometria especial, P3 40 × 40 → 20 × 40 no Piso 1): «Largura» 0,40 e DEPEV 0,05 no RELGER da V1 do Piso 1, 0,20 e
0,00 no da V1 do Tipo.
"""
from __future__ import annotations

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.vigas import entrada as en

from test_grelha_pavimento import _pilar


def _edificio(embaixo: float, em_cima: float):
    ed = Edificio("Variação", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, cob = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 10.0), start=1):
        p = el.Pilar(f"P{i}", x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
            if i == 2:
                lc.b = embaixo if lc.pavimento_id == piso.id else em_cima
        ed.pilares.append(p)
    for pav in (piso, cob):
        pav.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)]))
    return ed, piso, cob


def _p2(ed, pav):
    ent = en.entrada_da_viga(ed, pav.id, pav.vigas[0].id)
    ap = next(a for a in ent.apoios if a.nome == "P2")
    return (ap.s0, ap.s1), [(v.s0, v.s1) for v in ent.vaos]


def test_apoio_com_a_secao_do_lance_que_chega():
    ed, piso, cob = _edificio(0.40, 0.20)
    faces, vaos = _p2(ed, piso)
    assert faces == pytest.approx((4.80, 5.20))
    assert vaos[0] == pytest.approx((0.10, 4.80))
    assert vaos[1] == pytest.approx((5.20, 9.90))
    assert _p2(ed, cob)[0] == pytest.approx((4.90, 5.10))


def test_lance_de_cima_maior_nao_alarga_o_apoio():
    ed, piso, _cob = _edificio(0.20, 0.40)
    assert _p2(ed, piso)[0] == pytest.approx((4.90, 5.10))


def test_sem_variacao_nada_muda():
    ed, piso, cob = _edificio(0.40, 0.40)
    assert _p2(ed, piso)[0] == _p2(ed, cob)[0] == pytest.approx((4.80, 5.20))
