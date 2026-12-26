"""K.3d6b (D-97, D-192): regras de discretização da grelha do TQS (CRITGRE).

Caso: o da grelha do pavimento (laje 4,00 × 2,50 com o contorno nos eixos das vigas 20 × 50, faces em x = 0,10 e
3,90, y = 0,10 e 2,40), malha de 1 m, sem o G12. Oráculos à mão:
- origem da malha (G5): com origem (0,5; 0,25), as linhas ficam em x = 0,5 + k e y = 0,25 + k dentro da laje;
- distância mínima ao contorno (5 cm): com origem x = 0,13, a linha x = 0,13 corre a 3 cm da face da V3 e sai; com o
  critério em 2 cm, fica. As outras (1,13; 2,13; 3,13) ficam longe das faces;
- precisão de nós (2 mm): pontos a menos de 2 mm viram o mesmo nó; a 3 mm, nós distintos.
"""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar


def _linhas(s):
    """Coordenadas das linhas de laje: x das barras na direção y, y das barras na direção x."""
    xs, ys = set(), set()
    for b in s.barras:
        if b.tipo != "grelha_laje":
            continue
        a, c = s.no(b.no_i), s.no(b.no_j)
        if abs(a.x - c.x) < 1e-9:
            xs.add(round(a.x, 6))
        elif abs(a.y - c.y) < 1e-9:
            ys.add(round(a.y, 6))
    return sorted(xs), sorted(ys)


def _com(**crit):
    proj, ed, cob, _laje = _caso(plastifica=False)
    for k, v in crit.items():
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    return proj, ed, cob


def test_origem_da_malha():
    xs, ys = _linhas(_gerar(*_com()))
    assert xs == [1.0, 2.0, 3.0] and ys == [1.0, 2.0]
    xs, ys = _linhas(_gerar(*_com(grelha_origem_x=0.5, grelha_origem_y=0.25)))
    assert xs == [0.5, 1.5, 2.5, 3.5] and ys == [0.25, 1.25, 2.25]


def test_distancia_minima_ao_contorno_e_a_face_da_viga():
    # a face da viga só conta com `grelha_distancia_face_viga` = 1 (S.5d: no TQS ela não conta; hipótese da D-192 aqui)
    xs, _ys = _linhas(_gerar(*_com(grelha_origem_x=0.13, grelha_distancia_face_viga=1.0)))
    assert xs == [1.13, 2.13, 3.13]                      # 0,13 a 3 cm da face 0,10: sai
    xs, _ys = _linhas(_gerar(*_com(grelha_origem_x=0.13, grelha_distancia_contorno=0.02, grelha_distancia_face_viga=1.0)))
    assert xs == [0.13, 1.13, 2.13, 3.13]                # com 2 cm, fica
    s = _gerar(*_com(grelha_origem_x=0.13))
    assert {p.chave: p.valor for p in s.parametros}["grelha_distancia_contorno"] == 0.05


def test_bordo_livre_a_menos_de_5_cm():
    """Sem a V4 (bordo livre em x = 4,00): com origem x = 0,97, a linha x = 3,97 fica a 3 cm do bordo e sai; a
    x = 2,97 fica."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=("V1", "V2", "V3"))
    proj.criterios.append(Criterio("grelha_origem_x", 0.97, "edifício", ed.id))
    xs, _ys = _linhas(_gerar(proj, ed, cob))
    s = _gerar(proj, ed, cob)
    assert xs[-1] == 2.97 and 3.97 not in xs
    assert not any(abs(n.x - 3.97) < 1e-9 for n in s.nos)   # as linhas em x não ganham nó onde a linha cortada passava


def test_precisao_de_nos():
    proj, ed, cob = _com()
    g = grelha._Gerador(proj, ed, cob.id, 1)
    o = ct.OrigemAnalitica("L1", 1, "no", None, 1, 1, "laje")
    a = g.no(1.0, 1.0, o)
    assert g.no(1.0015, 1.0, o) == a                     # 1,5 mm: o mesmo nó
    assert g.no(1.0, 0.9985, o) == a
    assert g.no(1.003, 1.0, o) != a                      # 3 mm: outro
    assert g.no(1.001, 1.0, o, apoio="G11") != a         # apoio independente não se funde
    proj.criterios.append(Criterio("grelha_precisao_nos", 0.0, "edifício", ed.id))
    g = grelha._Gerador(proj, ed, cob.id, 1)
    assert g.no(1.0, 1.0, o) != g.no(1.0015, 1.0, o)    # 0 desliga


def test_criterios_na_central():
    from estructo import criterios as cr
    for k in ("grelha_origem_x", "grelha_origem_y", "grelha_distancia_contorno", "grelha_precisao_nos"):
        assert k in cr.POR_CHAVE
        assert "Análise" in cr._ELEMENTOS[k]


def test_corte_parcial_termina_em_no_comum_com_a_linha_cruzada():
    """Achado do revisor: laje em L (0,0)-(4,0)-(4,2)-(2,2)-(2,2.5)-(0,2.5), vigas V1 (y = 0) e V3 (x = 0), origem
    y = 0,97. A linha y = 1,97 fica a 3 cm do bordo livre y = 2 no trecho x de 2 a 4 e perde esse trecho; o que sobra
    termina em x = 2, sobre a linha x = 2. Oráculo de topologia: (2; 1,97) é nó comum, com a barra em x que chega e as
    duas da linha x = 2 (acima e abaixo), 3 barras; nenhuma barra de laje em y = 1,97 com x > 2."""
    from estructo.modelo import elementos as el
    proj, ed, cob, laje = _caso(plastifica=False, vigas=("V1", "V3"))
    laje.contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (2.0, 2.0), (2.0, 2.5), (0.0, 2.5)]
    proj.criterios.append(Criterio("grelha_origem_y", 0.97, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    no = [n for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y - 1.97) < 1e-9]
    assert len(no) == 1
    ligadas = [b for b in s.barras if no[0].id in (b.no_i, b.no_j)]
    assert len(ligadas) == 3
    assert not any(b.tipo == "grelha_laje" and abs(s.no(b.no_i).y - 1.97) < 1e-9 and abs(s.no(b.no_j).y - 1.97) < 1e-9
                   and max(s.no(b.no_i).x, s.no(b.no_j).x) > 2.0 + 1e-9 for b in s.barras)


def test_fusao_de_nos_na_geracao_completa():
    """Sem pontos a menos de 2 mm, a precisão ligada não muda a geração completa: mesmos nós e barras que com ela
    desligada (a fusão em si está no teste de `_Gerador.no`)."""
    a = _gerar(*_com())
    b = _gerar(*_com(grelha_precisao_nos=0.0))
    assert len(a.barras) == len(b.barras) and len(a.nos) == len(b.nos)
