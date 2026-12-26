"""D-2018 (VI.10d8l): ordem e escolha das faixas de laje do pilar solto como no FOR0001.POR do TQS V26 da OBRA-4
(234 de 240 barras de diafragma iguais; antes, com a D-1050/D-2014, 26 só nossas e 54 só do TQS). Oráculo por
construção (distâncias e ângulos à mão abaixo), sem rodar o TQS.

Regra: pilares soltos na ordem do nome; a faixa mais perto e a seguinte mais perto fora do lado oposto da primeira
(ângulo < 165°, sem o mínimo de 45°); o pilar com um vizinho ainda solto (fora do lado oposto) mais perto que a segunda
faixa espera a rodada seguinte.

Caso 1 (espera). Laje lisa de 0,12 m; presos P1 (0; 0), P4 (8; 0) e P5 (0; 8) pelas vigas V1 (P1–P4) e V2 (P1–P5);
soltos P2 (2; 5) e P3 (6; 2).
- P2 (primeiro na ordem do nome): P5 a √(2² + 3²) = 3,61, direção u = (−0,555; 0,832); P1 a √(2² + 5²) = 5,39,
  cos = (−0,555)(−0,371) + (0,832)(−0,928) = −0,566 (124,5°, vale). O P3, ainda solto, está a √(4² + 3²) = 5,00 < 5,39,
  cos = (−0,555)(0,8) + (0,832)(−0,6) = −0,943 (160,6° < 165°, fora do oposto): o P2 espera.
- P3: P4 a √(2² + 2²) = 2,83, u = (0,707; −0,707); P1 a √(6² + 2²) = 6,32, cos = −0,671 + 0,224 = −0,447 (116,6°). O P2
  a 5,00 está do lado oposto (cos = (0,707)(−0,8) + (−0,707)(0,6) = −0,990, 171,9°) e não conta: P3 → P4 e P1.
- Rodada 2, P2: P5 (3,61) e o P3, agora preso, a 5,00 (160,6°): P2 → P5 e P3.
Com o critério desligado (D-1050/D-2014, ordem de x): P2 espera a segunda (D-2014: P3 a 5,00 < 5,39), P3 → P4 e P1
(o P2 a 5,00 fica a menos de 45°: |cos| 0,99), e no fim o P2 escolhe o P1 (o P3 a |cos| 0,943 > cos 45°).

Caso 2 (segunda a menos de 45°). Presos P1 (0; 0), P4 (1; −1) e P5 (10; 0) pelas vigas V1 (P1–P4) e V2 (P4–P5);
solto P2 (4; 4). P1 a √32 = 5,66, u = (−0,707; −0,707); P4 a √(3² + 5²) = 5,83, cos = (−0,707)(−0,514) +
(−0,707)(−0,857) = 0,969 (14°): vale como segunda (no .POR há segundas a 2° e a 24°). Com a D-1050 o mínimo de 45°
tira o P4 e a segunda vai ao P5 a √(6² + 4²) = 7,21 (cos = (−0,707)(0,832) + (−0,707)(−0,555) = −0,196, 101°).
"""
from __future__ import annotations

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _modelo(pilares, vigas, ordem_tqs=None):
    ed = Edificio("Faixa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for nome, (x, y) in pilares.items():
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    for nome, (a, b) in vigas.items():
        piso.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=[pilares[a], pilares[b]]))
    xs = [x for x, _ in pilares.values()]
    ys = [y for _, y in pilares.values()]
    piso.lajes.append(el.Laje("L1", contorno=[(min(xs) - 1, min(ys) - 1), (max(xs) + 1, min(ys) - 1),
                                              (max(xs) + 1, max(ys) + 1), (min(xs) - 1, max(ys) + 1)],
                              espessura=0.12))
    proj = Projeto(edificios=[ed])
    if ordem_tqs is not None:
        proj.criterios.append(Criterio("portico_faixa_ordem_tqs", ordem_tqs, "edifício", ed.id))
    return proj, ed


def _pares(proj, ed):
    s = portico.gerar(proj, ed)
    assert s.erros == []
    fx = [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]
    return sorted(tuple(sorted((round(s.no(n).x, 6), round(s.no(n).y, 6)) for n in (b.no_i, b.no_j))) for b in fx)


def _esperado(*pares):
    return sorted(tuple(sorted(par)) for par in pares)


P1, P2, P3, P4, P5 = (0.0, 0.0), (2.0, 5.0), (6.0, 2.0), (8.0, 0.0), (0.0, 8.0)
CASO1 = ({"P1": P1, "P2": P2, "P3": P3, "P4": P4, "P5": P5}, {"V1": ("P1", "P4"), "V2": ("P1", "P5")})


def test_pilar_espera_o_vizinho_solto_mais_perto_que_a_segunda():
    assert _pares(*_modelo(*CASO1)) == _esperado((P3, P4), (P3, P1), (P2, P5), (P2, P3))


def test_criterio_desligado_volta_as_regras_d1050_d2014():
    assert _pares(*_modelo(*CASO1, ordem_tqs=0.0)) == _esperado((P2, P5), (P2, P1), (P3, P4), (P3, P1))


Q1, Q2, Q4, Q5 = (0.0, 0.0), (4.0, 4.0), (1.0, -1.0), (10.0, 0.0)
CASO2 = ({"P1": Q1, "P2": Q2, "P4": Q4, "P5": Q5}, {"V1": ("P1", "P4"), "V2": ("P4", "P5")})


def test_segunda_faixa_a_menos_de_45_graus_da_primeira():
    assert _pares(*_modelo(*CASO2)) == _esperado((Q2, Q1), (Q2, Q4))
    assert _pares(*_modelo(*CASO2, ordem_tqs=0.0)) == _esperado((Q2, Q1), (Q2, Q5))
