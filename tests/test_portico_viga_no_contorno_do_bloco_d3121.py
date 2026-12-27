"""D-3121 (VI.11h5, OBRA-8 00-TOPO-FUND): na planta da fundação, a viga deforma a partir do contorno do bloco menos 0,3·h.

Medido no FOR0001.POR do TQS V26 (só leitura, `tools/bench/offsets_na_fundacao_tqs.py`): as pontas de viga nos blocos começam
0,120 m para dentro do contorno com h = 0,40; 0,150 com h = 0,50; 0,180 com h = 0,60; 0,240 com h = 0,80, e nenhuma tem a mola P1.

Oráculo à mão: bloco de 1,70 × 0,70 m centrado no pilar 20 × 20 e viga de h = 0,50: 0,85 − 0,3 · 0,50 = 0,70 m do centro.
"""
from __future__ import annotations

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, fund):
    p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _gerar(pontos, h=0.50, regra=1.0, x2=6.0, dois=False):
    ed = Edificio("D-3121", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p1 = _pilar(ed, "P1", 0.0, fund)
    p2 = _pilar(ed, "P2", x2, fund)
    fund.blocos.append(el.BlocoEstacas("B1", origem=(0.0, 0.0), pilares=[p1.id] + ([p2.id] if dois else []),
                                       contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)]))
    fund.vigas.append(el.Viga("VA", b=0.20, h=h, pontos=pontos))
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("portico_trecho_rigido_no_bloco", regra, "edifício", ed.id))
    snap = portico.gerar(proj, ed)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
    nos = {n.id: n for n in snap.nos}
    offs = {o.id: o.vetor for o in snap.offsets}
    pontas = []
    for b in snap.barras:
        if b.tipo == "portico" and any(o.elemento_id == fund.vigas[0].id for o in b.origem):
            for no, off, mola in ((b.no_i, b.offset_i, b.mola_i), (b.no_j, b.offset_j, b.mola_j)):
                pontas.append((nos[no].x + (offs[off][0] if off else 0.0), mola))
    return sorted(pontas, key=lambda q: q[0])


@pytest.mark.parametrize("h, x", [(0.40, 0.73), (0.50, 0.70), (0.60, 0.67)])
def test_a_viga_comeca_no_contorno_do_bloco_menos_a_fracao_da_altura(h, x):
    (x0, mola0), (_x1, mola1) = _gerar([(0.0, 0.0), (6.0, 0.0)], h)
    assert x0 == pytest.approx(x, abs=1e-9)
    assert mola0 is None and mola1 is not None                      # no bloco, sem P1; no pilar sem bloco, com


def test_viga_que_atravessa_o_bloco_deforma_dos_dois_lados():
    pontas = _gerar([(-3.0, 0.0), (6.0, 0.0)])
    assert pontas[1][0] == pytest.approx(-0.70, abs=1e-9) and pontas[2][0] == pytest.approx(0.70, abs=1e-9)
    assert pontas[1][1] is None and pontas[2][1] is None


def test_viga_desenhada_ate_o_contorno_entra_no_bloco():
    """A V23 da OBRA-8: desenhada até o contorno (y = 57,189), deforma desde 57,039."""
    assert _gerar([(0.85, 0.0), (6.0, 0.0)])[0][0] == pytest.approx(0.70, abs=1e-9)


def test_regra_antiga_pela_secao_do_pilar():
    x0, mola0 = _gerar([(0.0, 0.0), (6.0, 0.0)], regra=0.0)[0]
    assert abs(x0) <= 0.10 and mola0 is not None


def test_dois_pilares_no_mesmo_bloco_seguem_com_a_secao_dos_pilares():
    """A V17 da OBRA-8 (P18 e P802 no mesmo bloco): o trecho entre eles cabe no bloco e não pode ficar sem parte deformável."""
    args = dict(pontos=[(0.0, 0.0), (0.6, 0.0)], x2=0.6, dois=True)
    novo, antigo = _gerar(**args), _gerar(**args, regra=0.0)
    assert [x for x, _m in novo] == pytest.approx([x for x, _m in antigo], abs=1e-9) and novo[1][0] > novo[0][0]
