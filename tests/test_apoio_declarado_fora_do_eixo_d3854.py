"""D-3854: o pilar escolhido como apoio com o eixo da viga fora da seção divide o vão no modelo da viga, como o RELGER do TQS.

Oráculo à mão, com a disposição da V211 da OBRA-9: viga de 30 cm no eixo x = 0, de y = 0 a 9 m; P1 de 14 × 40 com a face a
1 cm do eixo, centro em (−0,08; 0,20), e P2 igual em (−0,08; 7,00); P3 no eixo, na ponta. Apoios de 10 cm: 0,15 a 0,25 m e
6,95 a 7,05 m; com um vértice do eixo em y = 6,87 (o nó do LDF, dentro da projeção do P2), o segundo vai a 6,82–6,92 m."""
from __future__ import annotations

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.vigas.entrada import entrada_da_viga


def _viga(declarados, pontos=((0.0, 0.0), (0.0, 9.0))):
    pavs = [Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso", 3.0, 3.0, "Outro")]
    ed = Edificio("Fora do eixo", "Residencial", pavimentos=pavs)
    for nome, x, y in (("P1", -0.08, 0.20), ("P2", -0.08, 7.0), ("P3", 0.0, 9.0)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.14, 0.40
        ed.pilares.append(p)
    v = el.Viga("V1", b=0.30, h=0.40, pontos=list(pontos), apoios=[p.id for p in ed.pilares if p.nome in declarados])
    pavs[1].vigas.append(v)
    return {a.nome: (a.s0, a.s1) for a in entrada_da_viga(ed, pavs[1].id, v.id).apoios}


def test_declarado_fora_do_eixo_e_apoio_de_dez_centimetros():
    ap = _viga(("P1", "P2"))
    assert list(ap) == ["P1", "P2", "P3"]
    assert ap["P1"] == pytest.approx((0.15, 0.25), abs=2e-3) and ap["P2"] == pytest.approx((6.95, 7.05), abs=2e-3)


def test_vertice_do_eixo_ao_lado_do_pilar_e_o_centro_do_apoio():
    ap = _viga(("P1", "P2"), ((0.0, 0.0), (0.0, 6.87), (0.0, 9.0)))
    assert ap["P2"] == pytest.approx((6.82, 6.92), abs=2e-3)


def test_sem_a_escolha_continua_sem_apoio():
    assert list(_viga(())) == ["P3"]
