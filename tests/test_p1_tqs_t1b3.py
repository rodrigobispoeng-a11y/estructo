"""T.1b3 (D-795, hipóteses do Guilherme-Anna, a confirmar no TQS): o trecho flexível P1 do pórtico (S.3f, D-188) nos dois
casos que bloqueavam o processamento.

1. Viga inclinada em relação aos lados do pilar retangular: Capo e Lapo pelas cordas do pilar ao longo e através do eixo
   da viga, a mesma regra que a D-794 mediu para a mola G7 da grelha no GREFOR.LST (Capo = mín(a_t/cos φ; a_n/sen φ),
   Lapo = mín(a_n/cos φ; a_t/sen φ)).
   Conta à mão: pilar 20 (X) × 40 (Y), viga 20 × 50 a φ = 32° de X; a_t = 0,20, a_n = 0,40;
   Capo = mín(0,20/cos 32°; 0,40/sen 32°) = 0,23584; Lapo = mín(0,40/cos 32°; 0,20/sen 32°) = 0,37741;
   Leqv = mín(1,5 × 0,20; 0,37741) = 0,30; um lance de 3,00 m (Σ = 1/3), REDMOL 1, fator do módulo 1,1:
   I = 0,75 × 0,30 × 0,23584³/12 × (1/3) / 1 / 1,1.
2. Viga entre dois pilares cujo trecho deformável é menor que os dois trechos de 0,10 m (hipótese conservadora): o
   trecho deformável inteiro fica flexível, repartido entre as duas pontas, com a inércia da fórmula; 2 % no meio com a
   seção da viga (o solver precisa do trecho central).
   Conta à mão: P1 (x = 0) e P2 (x = 0,30), 20 × 20, trecho rígido até a face (fração da altura 0): faces em 0,10 e
   0,20, trecho deformável 0,10, P1 de 0,98 × 0,10/2 = 0,049 cada.
"""
import math

import pytest
from test_grelha_pavimento import _pilar

from estructo.analitico import cargas, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _edificio():
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    return proj, ed, *ed.pavimentos


def _barras_de_viga(p):
    return [b for b in p.barras if b.origem[0].motivo == "trecho_viga"]


def test_p1_com_viga_inclinada_pelas_cordas():
    proj, ed, fund, cob = _edificio()
    phi = math.radians(32.0)
    x2, y2 = 4.0 * math.cos(phi), 4.0 * math.sin(phi)
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.20, h=0.40)
    _pilar(ed, "P2", x2, y2, fund, fund, b=0.20, h=0.40)
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (x2, y2)]))
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert p.erros == []
    assert not any(d.codigo == "K2-P1-SEM-FORMULA" for d in p.diagnosticos)
    assert any(d.codigo == "K2-P1-INCLINADA" for d in p.diagnosticos)
    capo = min(0.20 / math.cos(phi), 0.40 / math.sin(phi))
    esperado = 0.75 * 0.30 * capo ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1
    (b,) = _barras_de_viga(p)
    for m in (b.mola_i, b.mola_j):
        assert m.comprimento == pytest.approx(0.10)
        assert m.inercia == pytest.approx(esperado, rel=1e-6)
    erros, _ = ss.capacidades(p, "PP")
    assert not any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)


def test_p1_em_trecho_deformavel_curto_fica_todo_flexivel():
    proj, ed, fund, cob = _edificio()
    proj.criterios.append(Criterio("portico_trecho_rigido_fracao_h", 0.0, "edifício", ed.id))
    for i, x in enumerate((0.0, 0.30, 4.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert p.erros == []
    assert any(d.codigo == "K2-P1-CURTA" for d in p.diagnosticos)
    nos = {n.id: n for n in p.nos}
    curta = min(_barras_de_viga(p), key=lambda b: abs(nos[b.no_i].x - nos[b.no_j].x))
    esperado = 0.75 * 0.20 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1
    for m in (curta.mola_i, curta.mola_j):
        assert m.comprimento == pytest.approx(0.049)
        assert m.inercia == pytest.approx(esperado, rel=1e-6)
    erros, _ = ss.capacidades(p, "PP")
    assert not any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)
    ss.resolver_snapshot(p, "PP")
