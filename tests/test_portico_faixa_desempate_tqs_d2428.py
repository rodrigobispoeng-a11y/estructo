"""D-2428 (VI.11c): faixas de laje do pilar solto como no FOR0001.POR do TQS V25 da EST-OP-GEOMETRIA (modelo de
geometria especial da obra-padrão). Oráculo por construção (distâncias à mão abaixo), sem rodar o TQS.

No Piso 1 (laje lisa nervurada) os pilares internos P6 (6; 6) e P7 (12; 6) não têm viga. No .POR do TQS as barras de
diafragma são P6 → P2 e P5, P7 → P8 e P11 (barras 13 a 16); o Estructo ligava o P7 ao P3 e ao P6. Todos a 6,00 m de
eixo: no empate o TQS prefere o pilar preso por viga ao solto já preso por faixa (P8 antes do P6) e, entre eles, o de
face mais perto (P11 girado a 60°, vão livre 5,40 m, antes do P3 40 × 40, 5,48 m). Na OBRA-4 (FOR0001.POR do TQS V26,
sem empates) as 240 faixas não mudam; a regra «o preso na rodada só serve na seguinte» mudava 45 delas e foi descartada.

Modelo (laje lisa de 0,12 m, pilares 20 × 20, menos o E 20 × 40 com o lado de 40 em y):
- presos pelas vigas: A (6; 0), C (12; 0), D (18; 6), E (12; 12), B (0; 6);
- soltos P6 (6; 6) e P7 (12; 6).
Vão livre (face a face, meia largura 0,10 de cada 20 × 20 e 0,20 do E em y):
- P6: A 6 − 0,10 − 0,10 = 5,80 (u = (0; −1)); B 5,80 (90°): P6 → A e B (empate total: y e depois x).
- P7 (todos a 6,00 m de eixo): E, preso por viga, 6 − 0,10 − 0,20 = 5,70 (primeira, u = (0; 1)); C 5,80, mas a 180°
  (lado oposto, D-2018); D, preso por viga, 5,80 a 90°; o P6, preso por faixa, vai depois dos presos por viga:
  P7 → E e D.
Com os dois critérios desligados (D-2018 só): o P7 ordena pelo eixo (6,00 todos) e depois por y e x: C (y = 0) e o P6
(y = 6, x = 6, a 90° de C, já preso): P7 → C e P6.
"""
from __future__ import annotations

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

PILARES = {"A": (6.0, 0.0), "B": (0.0, 6.0), "C": (12.0, 0.0), "D": (18.0, 6.0), "E": (12.0, 12.0),
           "P6": (6.0, 6.0), "P7": (12.0, 6.0)}
VIGAS = {"V1": ("A", "C"), "V2": ("C", "D"), "V3": ("D", "E"), "V4": ("E", "B")}


def _modelo(criterios=None):
    ed = Edificio("Faixa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for nome, (x, y) in PILARES.items():
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, (0.40 if nome == "E" else 0.20)
        ed.pilares.append(p)
    for nome, (a, b) in VIGAS.items():
        piso.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=[PILARES[a], PILARES[b]]))
    piso.lajes.append(el.Laje("L1", contorno=[(-1.0, -1.0), (19.0, -1.0), (19.0, 13.0), (-1.0, 13.0)],
                              espessura=0.12))
    proj = Projeto(edificios=[ed])
    # D-2539: estes testes são da regra da D-2428 em pilares não girados; desde a D-2539 ela só vale no pilar girado
    proj.criterios.append(Criterio("portico_faixa_desempate_so_girado", 0.0, "edifício", ed.id))
    for chave, valor in (criterios or {}).items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return proj, ed


def _pares(proj, ed):
    s = portico.gerar(proj, ed)
    assert s.erros == []
    fx = [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]
    return sorted(tuple(sorted((round(s.no(n).x, 6), round(s.no(n).y, 6)) for n in (b.no_i, b.no_j))) for b in fx)


def test_p7_vai_ao_de_face_mais_perto_e_nao_ao_preso_na_mesma_rodada():
    assert _pares(*_modelo()) == sorted([((0.0, 6.0), (6.0, 6.0)), ((6.0, 0.0), (6.0, 6.0)),
                                         ((12.0, 6.0), (12.0, 12.0)), ((12.0, 6.0), (18.0, 6.0))])


def test_desligados_volta_a_d2018():
    proj, ed = _modelo({"portico_faixa_desempate_tqs": 0.0})
    assert _pares(proj, ed) == sorted([((0.0, 6.0), (6.0, 6.0)), ((6.0, 0.0), (6.0, 6.0)),
                                       ((6.0, 6.0), (12.0, 6.0)), ((12.0, 0.0), (12.0, 6.0))])


def test_preso_por_viga_antes_do_preso_por_faixa_com_faces_iguais():
    """E também 20 × 20: C, D, E e P6 a 5,80 de face e 6,00 de eixo. Os presos por viga primeiro (por y e x): C
    (y = 0) e D (y = 6, x = 18, a 90° de C); o P6 (y = 6, x = 6), preso por faixa, fica fora: P7 → C e D."""
    proj, ed = _modelo()
    pilar_e = next(p for p in ed.pilares if p.nome == "E")
    for lc in pilar_e.lances:
        lc.h = 0.20
    assert _pares(proj, ed) == sorted([((0.0, 6.0), (6.0, 6.0)), ((6.0, 0.0), (6.0, 6.0)),
                                       ((12.0, 0.0), (12.0, 6.0)), ((12.0, 6.0), (18.0, 6.0))])
