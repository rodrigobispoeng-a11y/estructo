"""D-1969 (11/12/2026, OBRA-4): viga inclinada em relação aos lados do pilar RETANGULAR: o TQS V26 toma Capo e Lapo da
mola P1 (S.3f, D-188) pelas cordas do pilar no EIXO REAL da viga (a regra D-375 do pilar poligonal,
`grelha.cordas_no_apoio`), não pelas cordas da D-795 pelo centro do pilar.

Oráculo: o pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR, pasta privada). P18 95 × 25 com a viga 14/30 a 22° fora do
centro, em 5 pisos: inércia da barra de 0,10 m 1,83 × menor que a da D-795; P20 (V139) 34 ×, P409 (V913) 3,2 ×, P934
(V106) 1,12 ×. Com as cordas no eixo, as 13 ligações inclinadas da obra batem com o .POR (as 689 da obra, todas).

Oráculo à mão: P1 em (0; 0), 95 (x) × 25 (y): x ∈ [−0,475; 0,475], y ∈ [−0,125; 0,125]. V1 14/30 pelo ponto
Q = (0; −0,08), direção t = (cos 22°; sen 22°) = (0,927184; 0,374607).
- Corda no eixo, Q + λ·t: y dá λ ∈ [−0,045/0,374607; 0,205/0,374607] = [−0,120126; 0,547241]; x dá
  λ ∈ [−0,512306; 0,512306]; Capo = 0,512306 + 0,120126 = 0,632432.
- Meio da corda λ = 0,196090: M = (0,181811; −0,006545). Perpendicular n = (−0,374607; 0,927184), M + μ·n: y dá
  μ ∈ [−0,127757; 0,141875]; x dá μ ∈ [−0,782658; 1,753330]; Lapo = 0,269632.
- Leqv = mín(1,5 × 0,14; 0,269632) = 0,21. Um lance de 3,00 m (Σ = 1/3), REDMOL 1, fator do módulo 1,1:
  I = 0,75 × 0,21 × 0,632432³/12 × (1/3) / 1 / 1,1.
- Regra antiga (critério 0, D-795): Capo = mín(0,95/cos 22°; 0,25/sen 22°) = 0,667365, mesma Leqv.
"""
import math

import pytest
from test_grelha_pavimento import _pilar

from estructo.analitico import cargas, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

PHI = math.radians(22.0)


def _inercia_no_p1(regra=None):
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    if regra is not None:
        proj.criterios.append(Criterio("portico_p1_inclinada_corda_eixo", regra, "edifício", ed.id))
    fund, cob = ed.pavimentos
    q = (0.0, -0.08)
    fim = (q[0] + 5.0 * math.cos(PHI), q[1] + 5.0 * math.sin(PHI))
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.95, h=0.25)
    _pilar(ed, "P2", fim[0], fim[1], fund, fund, b=0.25, h=0.25)
    cob.vigas.append(el.Viga("V1", b=0.14, h=0.30, pontos=[q, fim]))
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert p.erros == []
    assert any(d.codigo == "K2-P1-INCLINADA" and "P1" in d.mensagem for d in p.diagnosticos)
    nos = {n.id: n for n in p.nos}
    (b,) = [b for b in p.barras if b.origem[0].motivo == "trecho_viga"]
    perto_i = math.hypot(nos[b.no_i].x, nos[b.no_i].y) < math.hypot(nos[b.no_j].x, nos[b.no_j].y)
    m = b.mola_i if perto_i else b.mola_j
    assert m.comprimento == pytest.approx(0.10)
    return m.inercia


def _formula(capo):
    return 0.75 * 0.21 * capo ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1


def test_corda_no_eixo_da_viga():
    assert _inercia_no_p1() == pytest.approx(_formula(0.632432), rel=1e-5)


def test_regra_antiga_pelo_centro():
    assert _inercia_no_p1(regra=0.0) == pytest.approx(_formula(0.667365), rel=1e-5)
