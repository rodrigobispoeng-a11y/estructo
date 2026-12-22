"""D-2123 (VI.10b3h7), resolvida pela D-2031 (critério `grelha_apoio_alem_do_desenho`, padrão 1): a viga desenhada até a face do pilar (ou com a ponta pouco dentro dele) se apoia na grelha dentro
do pilar, onde o pórtico começa o trecho deformável dela (D-1554/D-1968/D-2043): a face menos 0,3·h, sem passar do
meio da corda do eixo dentro do pilar (NBR 6118, 14.6.2.1).

Medido no FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02 (arquivos só na pasta privada, VI10b3h6): nó do apoio da
V333 (h 60) no P13 35 × 150 a 0,18 m da face (nó 2074); V311 (h 100) a 0,30 m nas duas pontas (nós 2677 e 3115);
V315 (h 50) a 0,15 m da face do P15 com a ponta desenhada 9,5 cm dentro dele (nó 1442) e, no P14 de 19 cm ao longo da
viga, no meio da corda (0,095 m, nó 1325); V320 (h 45) no P21 de 25 cm, no meio (0,125 m, nó 1448).

Caso montado (a laje e as vigas de borda de tests/test_grelha_pavimento.py, malha de 35 cm):
- P5 0,20 × 1,00 com centro em (2,05; 1,50): faces x = 1,95 e 2,15, y = 1,00 e 2,00;
- V5 20/50 de (2,05; 0) a (2,05; 1,00), desenhada até a face y = 1,00, ao longo do comprimento do pilar: corda 1,00,
  meio 0,50 > 0,3 × 0,50 = 0,15 → apoio em (2,05; 1,15), com barra de viga de (2,05; 1,00) até ele;
- V6 20/50 de (0; 1,80) a (1,95; 1,80), desenhada até a face x = 1,95, através da espessura: corda 0,20, meio 0,10 <
  0,15 → apoio em (2,05; 1,80);
- V7 20/50 de (4,00; 1,30) a (2,10; 1,30), ponta 5 cm dentro da face x = 2,15: face − 0,15 = 2,00 passaria do meio da
  corda (2,05) → apoio em (2,05; 1,30), além da ponta desenhada.
Com o critério da D-2031 desligado, os apoios ficam na ponta desenhada: (2,05; 1,00), (1,95; 1,80) e (2,10; 1,30).
"""
import pytest
from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar


def _montar(ligado):
    proj, ed, cob, _laje = _caso(espacamento=0.35)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", 2.05, 1.50, fund, fund, b=0.20, h=1.00)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(2.05, 0.0), (2.05, 1.00)]))
    cob.vigas.append(el.Viga("V6", b=0.20, h=0.50, pontos=[(0.0, 1.80), (1.95, 1.80)]))
    cob.vigas.append(el.Viga("V7", b=0.20, h=0.50, pontos=[(4.0, 1.30), (2.10, 1.30)]))
    if ligado is not None:
        proj.criterios.append(Criterio("grelha_apoio_alem_do_desenho", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob, p5


def _apoios_no_p5(s, p5):
    nos = {n.id: n for n in s.nos}
    return sorted((round(nos[v.no].x, 6), round(nos[v.no].y, 6)) for v in s.vinculos
                  if v.origem[0].motivo == "apoio_viga_grelha" and v.origem[0].elemento_id == p5.id)


def test_criterio_no_catalogo_padroes():
    assert cr.POR_CHAVE["grelha_apoio_alem_do_desenho"].padrao == 1.0
    d = cr.POR_CHAVE["grelha_laje_cruza_viga_no_pilar"]     # D-2367: ligado por padrão (Eng. Rodrigo, 20/12/2026)
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


@pytest.mark.usefixtures("malha_no_pilar_antes_d2367")
def test_apoio_dentro_do_pilar_na_face_menos_0_3h_ou_no_meio():
    for ligado in (True, None):                      # D-2031 ligada por padrão
        proj, ed, cob, p5 = _montar(ligado)
        s = _gerar(proj, ed, cob)
        assert s.erros == []
        assert _apoios_no_p5(s, p5) == [(2.05, 1.15), (2.05, 1.3), (2.05, 1.8)]
        # a V5 chega ao apoio pelo trecho deformável dentro do pilar (barra de viga do último nó da malha até ele)
        assert _barras_entre(s, "grelha_viga", (2.05, 0.70), (2.05, 1.15))


def test_desligado_apoio_na_ponta_desenhada():
    for ligado in (False,):
        proj, ed, cob, p5 = _montar(ligado)
        s = _gerar(proj, ed, cob)
        assert s.erros == []
        assert _apoios_no_p5(s, p5) == [(1.95, 1.8), (2.05, 1.0), (2.1, 1.3)]


def _montar_d2124(ligado):
    proj, ed, cob, p5 = _montar(True)
    if ligado is not None:
        proj.criterios.append(Criterio("grelha_laje_cruza_viga_no_pilar", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob, p5


def _barras_entre(s, tipo, a, b):
    (na,), (nb,) = _no_em(s, *a), _no_em(s, *b)
    return [x for x in s.barras if x.tipo == tipo and {x.no_i, x.no_j} == {na.id, nb.id}]


def test_d2124_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_laje_cruza_viga_no_pilar"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_d2124_linha_que_atravessa_o_pilar_cruza_a_viga_la_dentro():
    """D-2124 (FOR0006M.GRE da OBRA-8: linha y = 47,654 no P13 até o nó 2073 da V333, faces por RIGID ao apoio 2074).
    Oráculo à mão no caso montado: a linha y = 1,05 (3 × 0,35) atravessa o P5 (faces x = 1,95 e 2,15) e cruza, dentro
    dele, o trecho da V5 da face y = 1,00 ao apoio (2,05; 1,15) no ponto (2,05; 1,05). Distância da linha ao apoio da
    V5: |1,15 − 1,05| = 0,10; ao centroide (2,05; 1,50): 0,45 → as faces vão ao apoio da V5. Barras de laje de cada
    face ao nó (2,05; 1,05) da V5, que ganha barras de viga (2,05; 0,70)–(2,05; 1,05)–(2,05; 1,15)."""
    proj, ed, cob, _p5 = _montar_d2124(True)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    for face in ((1.95, 1.05), (2.15, 1.05)):
        assert _barras_entre(s, "elo_rigido", face, (2.05, 1.15))
        assert _barras_entre(s, "grelha_laje", face, (2.05, 1.05))
        assert not [v for v in s.vinculos if v.no == _no_em(s, *face)[0].id]
    assert _barras_entre(s, "grelha_viga", (2.05, 0.70), (2.05, 1.05))
    assert _barras_entre(s, "grelha_viga", (2.05, 1.05), (2.05, 1.15))


def test_d2124_desligado_a_face_segue_a_regra_de_antes():
    proj, ed, cob, _p5 = _montar_d2124(False)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not _no_em(s, 2.05, 1.05) or not _barras_entre(s, "grelha_laje", (1.95, 1.05), (2.05, 1.05))
    assert not _barras_entre(s, "elo_rigido", (1.95, 1.05), (2.05, 1.15))
