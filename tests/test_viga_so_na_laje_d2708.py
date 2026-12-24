"""D-2708 (V142 da OBRA-2): viga sem pilar e sem viga que a receba, apoiada só na laje do beiral.

Oráculo à mão: V1 14/35 de (0;0) a (6;0); V2 e V3, de 14 cm, chegam de cima às duas pontas e são elas que se apoiam na V1.
O detalhe vai de um canto ao outro: apoios de −0,07 a 0,07 e de 5,93 a 6,07; vão livre de 0,07 a 5,93 = 5,86 m."""
from __future__ import annotations

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.vigas import entrada as en


def _edificio(com_cantos=True):
    pav = Pavimento("Cobertura", 3.0, 3.0, "Cobertura")
    ed = Edificio("T", pavimentos=[pav])
    v1 = el.Viga("V1", b=0.14, h=0.35, pontos=[(0.0, 0.0), (6.0, 0.0)])
    pav.vigas.append(v1)
    if com_cantos:
        for nome, x in (("V2", 0.0), ("V3", 6.0)):
            v = el.Viga(nome, b=0.14, h=0.35, pontos=[(x, 3.0), (x, 0.0)])
            v.apoios = [v1.id]
            pav.vigas.append(v)
    return ed, pav, v1


def test_viga_so_na_laje_vai_de_um_canto_ao_outro():
    ed, pav, v1 = _edificio()
    e = en.entrada_da_viga(ed, pav.id, v1.id)
    assert [(a.nome, a.tipo) for a in e.apoios] == [("V2", en.VIGA), ("V3", en.VIGA)]
    assert [x for a in e.apoios for x in (a.s0, a.s1)] == pytest.approx([-0.07, 0.07, 5.93, 6.07])
    assert [(v.s0, v.s1) for v in e.vaos] == [pytest.approx((0.07, 5.93))]
    assert any("apoia só na laje" in a for a in e.avisos)


def test_viga_que_se_apoia_nela_nao_muda():
    ed, pav, _v1 = _edificio()
    e = en.entrada_da_viga(ed, pav.id, pav.vigas[1].id)
    assert [a.nome for a in e.apoios] == ["V1"]
    assert not any("só na laje" in a for a in e.avisos)


def test_viga_solta_sem_nada_nas_pontas_continua_recusada():
    ed, pav, v1 = _edificio(com_cantos=False)
    with pytest.raises(en.ErroEntradaViga, match="não tem apoio"):
        en.entrada_da_viga(ed, pav.id, v1.id)
