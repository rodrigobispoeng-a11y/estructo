"""D-1763 (OBRA-15, 17/12/2026): apoio contido em outro apoio na ponta da viga.

Oráculos à mão (eixo y = 0, de x = 0 a 28):
- Caso «V902»: viga transversal V907 (b = 0,50, eixo x = 0, ângulo 90°) → apoio de −0,25 a 0,25; pilar P23 de
  x −0,249 a 0,051 (dentro da V907). Antes: P23 sem vão e, pela face, V907 antes do P23 com o centro depois (tramo de
  centro a centro −0,099). Depois: um apoio só na ponta, o P23 com a largura da V907 (−0,25 a 0,25); vão 1 de 0,25 a
  6,063 (face do P24).
- Caso «V801»: pilar P27 de 27,553 a 28,053 e a viga V134 (b = 0,19, eixo x = 27,958) de 27,863 a 28,053, dentro do
  P27. Depois: só o P27 na ponta; o último vão termina em 27,553."""
import pytest

from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, montar_entrada, sem_apoios_contidos


def _ret(x0, x1, y0=-0.25, y1=0.25):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_pilar_dentro_da_viga_transversal_na_ponta():
    ent = montar_entrada("v", "V902", 0.5, 0.3, [(0.0, 0.0), (28.0, 0.0)],
                         pilares=[("P23", _ret(-0.249, 0.051)), ("P24", _ret(6.063, 6.253)),
                                  ("P27", _ret(27.553, 28.053))],
                         vigas=[("V907", (0.0, 0.0), 0.50, 90.0)])
    nomes = [(a.nome, round(a.s0, 3), round(a.s1, 3)) for a in ent.apoios]
    assert nomes[0] == ("P23", -0.25, 0.25) and [n for n, *_ in nomes] == ["P23", "P24", "P27"]
    assert ent.vaos[0].s0 == pytest.approx(0.25) and ent.vaos[0].s1 == pytest.approx(6.063)
    com_vao = {id(a) for v in ent.vaos for a in (v.apoio_esq, v.apoio_dir) if a is not None}
    assert all(id(a) in com_vao for a in ent.apoios)


def test_viga_transversal_dentro_do_pilar_da_ponta():
    ent = montar_entrada("v", "V801", 0.5, 0.3, [(0.0, 0.0), (28.0, 0.0)],
                         pilares=[("P1", _ret(-0.25, 0.25)), ("P27", _ret(27.553, 28.053))],
                         vigas=[("V134", (27.958, 0.0), 0.19, 90.0)])
    assert [a.nome for a in ent.apoios] == ["P1", "P27"]
    assert ent.vaos[-1].s1 == pytest.approx(27.553)


def test_apoios_que_so_se_cruzam_ficam():
    a, b = ApoioViga("V133", VIGA, 3.576, 3.766), ApoioViga("P25", PILAR, 3.626, 4.126)
    assert sem_apoios_contidos([a, b]) == [a, b]


def test_pilar_dentro_da_viga_com_a_mesma_face():
    # Cobertura V906: P40 de −0,095 a 0,045 dentro da V304 de −0,095 a 0,095 (mesma face externa): fica o P40 com a
    # largura da V304; antes a troca derrubava a função (ValueError)
    p40, v304 = ApoioViga("P40", PILAR, -0.095, 0.045), ApoioViga("V304", VIGA, -0.095, 0.095)
    fim = ApoioViga("P41", PILAR, 16.9, 17.1)
    saida = sem_apoios_contidos([p40, v304, fim])
    assert [(x.nome, x.tipo, x.s0, x.s1) for x in saida] == [("P40", PILAR, -0.095, 0.095), ("P41", PILAR, 16.9, 17.1)]
