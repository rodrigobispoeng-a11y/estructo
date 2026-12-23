"""D-2568 (23/12/2026, Transição do EST-OP-TRANS-16; superelemento FOR0003MSE.GRE do TQS V26, Modelo VI): a linha da
malha da laje que corre exatamente sobre a face do pilar, onde uma viga da largura do pilar passa por ele. No TQS a
linha x = 23,80 para nos cantos do P5 e do P10 (40 × 60; V1 e V5 de 60 cm): RIGID de 11,25 cm da face para dentro
(4269, 4288 e 4879) e a ligação P1 própria até o nó do pilar (5094, 5095 e 5098). O Estructo seguia até o eixo da viga
e a carga da linha ia ao pilar pela viga perpendicular (V4), com a reação dela 12 a 16 % acima.

Caso: quadrado 6 × 6 m, pilares nos cantos, duas lajes de 6 × 3 m e 12 cm, malha de 0,35 m; P5 40 × 60 em (2,65; 3),
V5 de 60 cm no eixo y = 3. A linha x = 7 × 0,35 = 2,45 é a face esquerda do P5; cantos em y = 2,70 e 3,30.

Oráculo: a topologia do .GRE do TQS; o nó restrito fica a d/2 = 1,5 × 0,12 / 2 = 0,09 m de cada canto, para dentro."""
import pytest

from estructo.analitico import modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _vi(na_face=1.0, recuo=0.0, x0=0.0):
    ed = Edificio("D-2568", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso = ed.pavimentos
    for nome, x, y, b, h in (("P1", 0.0, 0.0, 0.40, 0.40), ("P2", 6.0, 0.0, 0.40, 0.40), ("P3", 0.0, 6.0, 0.40, 0.40),
                             ("P4", 6.0, 6.0, 0.40, 0.40), ("P5", 2.65, 3.0, 0.40, 0.60)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    piso.vigas.append(el.Viga("V5", b=0.60, h=0.50, pontos=[(0.0, 3.0), (6.0, 3.0)]))
    for nome, ya, yb in (("L1", 0.0, 3.0 - recuo), ("L2", 3.0 + recuo, 6.0)):
        piso.lajes.append(el.Laje(nome, contorno=[(x0, ya), (6.0, ya), (6.0, yb), (x0, yb)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("grelha_linha_na_face_atravessa_pilar", na_face, "edifício", ed.id)]
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    return vi, {n.id: (round(n.x, 3), round(n.y, 3)) for n in vi.nos}


def _p1_da_linha(vi, nos):
    return sorted(nos[b.no_i] for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1"
                  and abs(nos[b.no_i][0] - 2.45) < 1e-6)


def _laje_dentro_do_pilar(vi, nos):
    return [b for b in vi.barras if b.tipo == "grelha_laje" and
            all(abs(nos[n][0] - 2.45) < 1e-6 and 2.70 - 1e-6 <= nos[n][1] <= 3.30 + 1e-6 for n in (b.no_i, b.no_j))]


@pytest.mark.parametrize("recuo", [0.0, 0.30])                  # contorno das lajes no eixo ou na face da V5
def test_a_linha_para_nos_dois_cantos_com_a_p1_propria(recuo):
    vi, nos = _vi(recuo=recuo)
    assert _p1_da_linha(vi, nos) == [pytest.approx((2.45, 2.79)), pytest.approx((2.45, 3.21))]
    assert _laje_dentro_do_pilar(vi, nos) == []


def test_com_o_criterio_da_face_desligado_a_linha_segue_ate_a_viga():
    vi, nos = _vi(na_face=0.0)
    assert _p1_da_linha(vi, nos) == []


def test_no_bordo_livre_sobre_a_face_nada_muda():
    vi, nos = _vi(x0=2.45)                                      # laje só do lado do pilar: nada do lado de fora da face
    assert _p1_da_linha(vi, nos) == []
