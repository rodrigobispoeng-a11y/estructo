"""D-2308 (14/12/2026, FOR0005M.GRE do TQS V26 da obra-padrão, Tipo): no P8 (com a V5 passando, laje dos dois lados)
a linha y = 4,90, que atravessa o pilar, vai de x = 9,45 a 9,84 (ponta de 1 cm) sem nó no cruzamento com a linha
x = 9,80, 5 cm antes da face x = 9,85, e a x = 9,80 passa direto de y = 4,55 a 4,99: a mesma regra da laje lisa
(D-1071), agora também no pilar com viga (critério `grelha_cruzamento_junto_face_todo_pilar`, padrão 1). Com o nó, a
laje ia da viga ao canto do pilar por um atalho de 4 cm e a reação da V5 no P8 saía 4,5 % abaixo da do TQS.
A linha que só CHEGA à face (laje de um lado só, x = 4,90 no P2 de borda do EST-CT-D4-P2, D-1085) guarda o nó.

Caso (oráculo pela geometria): o P5 20 × 50 em (1,2; 1,2) (x de 1,10 a 1,30, y de 0,95 a 1,45) da laje 4,00 × 2,50
com a viga V5 20 × 50 em x = 1,2 (de y = 0 a 2,5). As linhas y = 1,05 e y = 1,40 da malha de 0,35 atravessam o P5
(laje dos dois lados); a linha x = 1,05 fica a 5 cm da face x = 1,10: sem nó em (1,05; 1,05) nem em (1,05; 1,40) com
o critério (a y = 1,05 vai de x = 0,70 à ponta em 1,09), com os dois nós sem ele."""
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar


def _p5_com_viga(*criterios):
    proj, ed, cob, laje = _caso(espacamento=None)
    _pilar(ed, "P5", 1.2, 1.2, ed.pavimentos[0], ed.pavimentos[0], b=0.20, h=0.50)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(1.2, 0.0), (1.2, 2.5)]))
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob


def test_sem_no_a_5_cm_da_face_do_pilar_com_viga():
    proj, ed, cob = _p5_com_viga()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not _no_em(s, 1.05, 1.05) and not _no_em(s, 1.05, 1.40)
    (a,), (b,) = _no_em(s, 0.70, 1.05), _no_em(s, 1.09, 1.05)
    assert [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]


def test_criterio_desligado_guarda_o_no():
    proj, ed, cob = _p5_com_viga(("grelha_cruzamento_junto_face_todo_pilar", 0.0))
    s = _gerar(proj, ed, cob)
    assert _no_em(s, 1.05, 1.05) and _no_em(s, 1.05, 1.40)
