"""D-2014 (VI.10d8i): a segunda faixa de laje do pilar solto espera o pilar solto mais perto, como no .POR do TQS V26
da OBRA-4 (P20 preso ao P14 e ao P21; antes o P20 ia ao P13 por uma faixa de 14,7 m, a única acima de 9,03 m, que é a
maior faixa do TQS na obra). Oráculo por construção (distâncias e ângulos à mão abaixo), sem rodar o TQS.

Laje lisa de 0,12 m; P1 (0; 6), P3 (12; 8) e P4 (12; 3) presos pelas vigas V1 (P4–P3) e V2 (P1–P3); os soltos, em
ordem de x: P2 (0,5; 0) e P5. Distâncias do P2: P1 √(0,5² + 6²) = 6,02; P4 √(11,5² + 3²) = 11,88.

Caso 1, P5 (6; 0,5). Regra antiga (D-1050): P2 → P1 (6,02) e P4 (11,88; cos = |−0,5·11,5 + 6·3|/(6,02·11,88) =
0,17 < cos 45°). Com a D-2014 o P5, ainda solto, está a √(5,5² + 0,5²) = 5,52 < 11,88 do P2: a segunda espera. O P5
liga ao P2 (5,52) e ao P1 (√(6² + 5,5²) = 8,14; cos = |(−5,5)(−6) + (−0,5)(5,5)|/(5,52·8,14) = 0,67 < 0,707; o P4 a
√(6² + 2,5²) = 6,50 tem cos = |−5,5·6 − 0,5·2,5|/(5,52·6,50) = 0,95 e fica de fora). O P2 termina com P1 e P5, sem a
faixa de 11,88 m.

Caso 2, P5 (7; 2,5): o P5 liga só ao P4 (5,02); P3 (7,43; cos 0,74), P1 (7,83; cos 0,85) e P2 (6,96; cos 0,97) ficam
a menos de 45°. O P2 esperou (6,96 < 11,88) e ninguém trouxe a segunda: no fim ele a escolhe entre todos os presos,
o P5 a 6,96 (cos = |−0,5·6,5 + 6·2,5|/(6,02·6,96) = 0,28).
"""
from __future__ import annotations

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _modelo(p5, adiada=None):
    ed = Edificio("Faixa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for i, (x, y) in enumerate([(0.0, 6.0), (0.5, 0.0), (12.0, 8.0), (12.0, 3.0), p5], start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    piso.vigas.append(el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[(12.0, 3.0), (12.0, 8.0)]))
    piso.vigas.append(el.Viga("V2", id="V2", b=0.20, h=0.50, pontos=[(0.0, 6.0), (12.0, 8.0)]))
    piso.lajes.append(el.Laje("L1", contorno=[(-1.0, -1.0), (13.0, -1.0), (13.0, 9.0), (-1.0, 9.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    # D-2018: a espera da ordem do TQS substitui a D-2014; aqui a regra da D-2014
    proj.criterios.append(Criterio("portico_faixa_ordem_tqs", 0.0, "edifício", ed.id))
    if adiada is not None:
        proj.criterios.append(Criterio("portico_faixa_segunda_adiada", adiada, "edifício", ed.id))
    return proj, ed


def _pares(proj, ed):
    s = portico.gerar(proj, ed)
    assert s.erros == []
    fx = [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]
    return sorted(tuple(sorted((round(s.no(n).x, 6), round(s.no(n).y, 6)) for n in (b.no_i, b.no_j))) for b in fx)


P1, P2, P4 = (0.0, 6.0), (0.5, 0.0), (12.0, 3.0)


def test_segunda_faixa_vem_do_pilar_solto_mais_perto():
    p5 = (6.0, 0.5)
    assert _pares(*_modelo(p5)) == sorted([tuple(sorted(par)) for par in ((P2, P1), (p5, P2), (p5, P1))])


def test_criterio_desligado_volta_a_faixa_longa_d1050():
    p5 = (6.0, 0.5)
    assert _pares(*_modelo(p5, adiada=0.0)) == sorted([tuple(sorted(par)) for par in
                                                        ((P2, P1), (P2, P4), (p5, P2), (p5, P1))])


def test_segunda_faixa_escolhida_no_fim_quando_ninguem_a_traz():
    p5 = (7.0, 2.5)
    assert _pares(*_modelo(p5)) == sorted([tuple(sorted(par)) for par in ((P2, P1), (P2, p5), (p5, P4))])
    assert _pares(*_modelo(p5, adiada=0.0)) == sorted([tuple(sorted(par)) for par in ((P2, P1), (P2, P4), (p5, P4))])
