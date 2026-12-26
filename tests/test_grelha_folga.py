"""K.3d4: a folga entre a ponta da barra de laje e a face da viga vira critério (`grelha_folga_laje_viga`, padrão
0,02 m, a hipótese do K.3). Caso: o da grelha do pavimento (laje 4,00 × 2,50, vigas 20 × 50), com a V4 deslocada para
x = 4,13: a face dela fica em 4,03 e o bordo da laje em 4,00, 3 cm antes da face. Oráculo à mão: a ponta em x = 4,00
fica a 0,13 m do eixo; liga na viga se 0,13 ≤ b/2 + folga = 0,10 + folga, ou seja, com folga ≥ 0,03."""
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar, _no_em


def _v4_afastada(folga=None):
    proj, ed, cob, laje = _caso(plastifica=False)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    v4.pontos = [(4.13, 0.0), (4.13, 2.5)]
    if folga is not None:
        proj.criterios.append(Criterio("grelha_folga_laje_viga", folga, "edifício", ed.id))
    return proj, ed, cob


def _fim_das_linhas_x(s, y):
    """Maior abscissa das barras de laje na direção x sobre a linha y."""
    xs = [max(s.no(b.no_i).x, s.no(b.no_j).x) for b in s.barras if b.tipo == "grelha_laje"
          and abs(s.no(b.no_i).y - y) < 1e-9 and abs(s.no(b.no_j).y - y) < 1e-9]
    return round(max(xs), 6)


def test_folga_padrao_de_2_cm_nao_alcanca_a_viga_a_3_cm():
    proj, ed, cob = _v4_afastada()
    s = _gerar(proj, ed, cob)
    assert {p.chave: p.valor for p in s.parametros}["grelha_folga_laje_viga"] == 0.02
    assert _fim_das_linhas_x(s, 1.0) == _fim_das_linhas_x(s, 2.0) == 4.0     # param livres no bordo


def test_folga_de_4_cm_liga_a_laje_na_viga():
    proj, ed, cob = _v4_afastada(0.04)
    s = _gerar(proj, ed, cob)
    for y in (1.0, 2.0):                                # a ponta foi ao eixo da V4 (nó da viga)
        assert _fim_das_linhas_x(s, y) == 4.13
        assert len(_no_em(s, 4.13, y)) == 1
