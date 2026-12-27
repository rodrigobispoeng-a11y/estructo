"""D-2101 (12/12/2026, OBRA-9, Superior, L206 junto do P14; FOR0004M.GRE e FOR0004MSE.GRE do TQS V22, só leitura).

No .GRE do TQS a nervura de travamento x = 30,736 da L206 vai da V218 (y = 0,032) até y = 1,612 e acaba solta (ponta de
0,01 m com I/200, nó sem outra barra e sem restrição), antes da face do P14 (y = 1,737). O P14 fica no canto
reentrante da laje: a V217 nasce nele e sobe com o eixo em x = 30,756 (a linha corre 2 cm aquém do eixo, dentro da
faixa dela, do lado de coordenada menor) e a V206 nasce nele e vai para +x com o eixo a partir de x = 30,756 (não corta
a linha). Na R02 o P11 tem a mesma geometria e o mesmo fim solto. Onde um eixo de viga corta a linha dentro do pilar
(OBRA-10 P15, OBRA-3 P12, OBRA-13 P9 e P902) ou não há viga paralela do outro lado (OBRA-3 P23), o TQS apoia a nervura;
do lado maior da viga paralela ele atravessa o pilar (OBRA-3 P19, D-1976).

Regra (critério `grelha_travamento_solto_no_pilar` em 1; o padrão é 2, D-3855): a nervura de travamento que chega à face do pilar
sem viga que a corte dentro dele e que, do outro lado, correria na faixa de uma viga paralela do lado de coordenada
menor do eixo acaba ali solta (sem vínculo, sem barra ao centroide).

Caso (a topologia do P14): treliçada L1 em L, vigotas em x, (0;0)-(3;0)-(3;1,2)-(1,32;1,2)-(1,32;2,4)-(0;2,4), vigas
de 14 cm V1 (y = 0), V2 (y = 2,4), V3 (x = 0), V4 (x = 3), V5 do P5 à V2 (x = 1,32) e V6 do P5 à V4 (y = 1,2); P5 de
14 × 30 centrado em (1,32; 1,20): x de 1,25 a 1,39, y de 1,05 a 1,35. Blocos de 1,10 com centros em x 0,70 e 1,90 nas
fileiras de y 0,26–0,59 e 0,68–1,01 (e só o de 0,70 na parte de cima, à esquerda da V5). À mão:
- a faixa sem bloco 1,25–1,35 dá a nervura de travamento em x = 1,30 (D-1280), da face da V1 até a face do P5 (y = 1,05);
- do outro lado do P5 (y = 1,37) o ponto (1,30; 1,37) está na faixa da V5 (1,25 a 1,39) e aquém do eixo (1,30 < 1,32);
  a V6 começa em x = 1,32 e não corta x = 1,30: a ponta (1,30; 1,05) fica sem vínculo e com uma barra só;
- com o critério 0, a ponta tem o G11 do pilar (vínculo no nó da face);
- com a V6 começando em x = 0 (o eixo y = 1,20 corta a linha dentro do P5), a ponta continua apoiada.
"""
import dataclasses

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pilar, _pontos

XA = 1.32


def _caso(regra=None, v6_desde=XA):
    ed = Edificio("D-2101", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.14, h=0.14)
    _pilar(ed, "P5", XA, 1.2, fund, fund, b=0.14, h=0.30)
    for nome, pts in (("V1", [(0.0, 0.0), (3.0, 0.0)]), ("V2", [(0.0, 2.4), (3.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)]),
                      ("V5", [(XA, 1.2), (XA, 2.4)]), ("V6", [(v6_desde, 1.2), (3.0, 1.2)])):
        cob.vigas.append(el.Viga(nome, b=0.14, h=0.40, pontos=pts))
    forma = dataclasses.replace(FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33), comprimento=1.10)
    vazios = ([el.VazioLaje((x, y)) for y in (0.425, 0.845) for x in (0.70, 1.90)] +
              [el.VazioLaje((0.70, y)) for y in (1.685, 2.105)])
    cob.lajes.append(el.Laje("L1", tipo="Treliçada", espessura=0.16,
                             contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 1.2), (XA, 1.2), (XA, 2.4), (0.0, 2.4)],
                             nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0, vazios=vazios)))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", espessura=0.12,
                             contorno=[(XA, 1.2), (3.0, 1.2), (3.0, 2.4), (XA, 2.4)]))
    if regra is not None:
        proj.criterios.append(Criterio("grelha_travamento_solto_no_pilar", regra, "edifício", ed.id))
    return _gerar(proj, ed, cob)


def _no(s, x, y):
    return next((n for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6), None)


def _trechos(s, x):
    return sorted((round(min(p[1] for p in _pontos(s, b)), 6), round(max(p[1] for p in _pontos(s, b)), 6))
                  for b in _de_tipo(s, "grelha_laje") if all(abs(p[0] - x) < 1e-6 for p in _pontos(s, b)))


def _vinculado(s, no):
    return any(v.no == no.id for v in s.vinculos)


def test_travamento_acaba_solto_na_face_do_pilar():
    s = _caso(regra=1.0)
    assert s.erros == []
    t = _trechos(s, 1.30)
    assert t[0][0] == 0.0 and t[-1][1] == 1.05                       # do eixo da V1 à face do P5, nada além dele
    no = _no(s, 1.30, 1.05)
    assert no is not None and not _vinculado(s, no)
    assert len([b for b in s.barras if no.id in (b.no_i, b.no_j)]) == 1  # ponta solta, sem barra ao centroide


def test_por_padrao_vai_por_barra_rigida_ao_centro_do_pilar():
    # D-3855 (OBRA-9 remontada, FOR0005M.GRE do TQS V25, barras 2654 e 2657 e nó 1655): Z preso no centro do P5
    s = _caso()
    assert s.erros == []
    no = _no(s, 1.30, 1.05)
    # no centro do P5 há dois nós coincidentes, o do apoio (Z preso) e o do cruzamento da viga, em ordem que muda a cada rodada
    centro = {n.id for n in s.nos if abs(n.x - XA) < 1e-6 and abs(n.y - 1.20) < 1e-6}
    presos = [v.no for v in s.vinculos if v.no in centro and v.restricoes[2]]
    assert no is not None and not _vinculado(s, no) and len(presos) == 1
    assert any({no.id, presos[0]} == {b.no_i, b.no_j} for b in s.barras)


def test_sem_a_regra_o_pilar_apoia_o_travamento():
    s = _caso(regra=0.0)
    assert s.erros == []
    no = _no(s, 1.30, 1.05)
    assert no is not None and _vinculado(s, no)                     # o G11 na face


def test_viga_que_corta_dentro_do_pilar_mantem_o_apoio():
    s = _caso(v6_desde=0.0)
    assert s.erros == []
    no = _no(s, 1.30, 1.05)
    assert no is not None and _vinculado(s, no)
