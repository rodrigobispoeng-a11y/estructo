"""VI.11e4b (D-2631, 23/12/2026): vigota da treliçada com a borda lateral do furo dentro dela, como o TQS: duas barras
retangulares (a que o furo corta e a sobra que passa ao lado dele) e a vigota do outro lado do furo com a mesa inteira.

Achado no FOR0004M.GRE do Piso 2 do modelo de lajes com furo (só no material privado): vigota de 9 cm, furo a 1,5 cm de uma face:
barras de 7,5 × 16 e de 1,5 × 16 cm.

Caso à mão: a laje da `test_trelicada_furo_no_bloco_d2553` (vigotas em y 0,635, 1,055 e 1,475, fileiras y 0,26–0,59, 0,68–1,01,
1,10–1,43 e 1,52–1,85) com o furo de x 0,70 a 1,30 e y 0,605 a 1,43. A vigota de y 0,635 vai de 0,59 a 0,68: o furo corta de 0,605 a
0,68 (7,5 cm, eixo 0,6425) e sobram 0,59 a 0,605 (1,5 cm, eixo 0,5975).
"""
import math

import pytest

from estructo.lajes import trelicada as tl
from estructo.lajes.faixas import Faixa
from tests.test_grelha_pavimento import _de_tipo, _direcao, _pontos
from tests.test_trelicada_furo_no_bloco_d2553 import FURO, FURO_DE_UM_LADO, _blocos, _gerar, _laje_com_furo, _pontas

VIGOTAS = [0.635, 1.055, 1.475]


def _partidas(furos, blocos=None):
    return tl.vigotas_partidas(VIGOTAS, tl.pontas_nos_furos(blocos or _blocos(), "x", furos))


def test_vigota_partida_a_mao():
    partidas = _partidas([FURO_DE_UM_LADO])
    assert list(partidas) == [0.635]                 # a de 1,055 é cortada inteira e a de 1,475 fica inteira
    p = partidas[0.635]
    assert p.cortada == pytest.approx((0.6425, 0.075)) and p.sobra == pytest.approx((0.5975, 0.015))
    assert p.furos == ((0.70, 1.30),)


def test_vigota_partida_do_outro_lado_do_furo():
    """O furo que termina dentro da vigota de y 1,475 (1,43 a 1,52), em 1,50: corta 7 cm (eixo 1,465) e sobram 2 (eixo 1,51)."""
    p = _partidas([[(0.70, 0.68), (1.30, 0.68), (1.30, 1.50), (0.70, 1.50)]])[1.475]
    assert p.cortada == pytest.approx((1.465, 0.07)) and p.sobra == pytest.approx((1.51, 0.02))


@pytest.mark.parametrize("y0", [0.64, 0.68, 0.59])
def test_sem_sobra(y0):
    """Furo que não passa do eixo da vigota, que para na face dela ou que a corta inteira: nada a partir."""
    assert _partidas([[(0.70, y0), (1.30, y0), (1.30, 1.43), (0.70, 1.43)]]) == {}


def test_dois_furos_na_mesma_vigota():
    def furo(x0, y0):
        return [(x0, y0), (x0 + 0.60, y0), (x0 + 0.60, 1.43), (x0, 1.43)]
    blocos = [b for b in _blocos() if not (b.contorno[0][0] == 1.90 and 0.6 < b.contorno[0][1] < 1.2)]
    iguais = _partidas([furo(0.70, 0.605), furo(1.90, 0.605)], blocos)
    assert [v for f in iguais[0.635].furos for v in f] == pytest.approx([0.70, 1.30, 1.90, 2.50])
    cortada, sobra = tl.partir_vigota(iguais[0.635], [(0.0, 0.70), (1.30, 1.90), (2.50, 3.0)],
                                      tl.pontas_nos_furos(blocos, "x", [furo(0.70, 0.605), furo(1.90, 0.605)]))
    assert sobra == [(0.0, 3.0)] and len(cortada) == 2       # o trecho entre os furos vai ao meio do mesmo bloco dos dois lados: some
    assert _partidas([furo(0.70, 0.605), furo(1.90, 0.61)], blocos) == {}       # sobras diferentes: não medido


def test_travamento_vai_ate_a_barra_que_existe():
    partidas = _partidas([FURO_DE_UM_LADO])
    trav = [(0.2, 0.05, (0.635, 1.055)), (0.2, 0.05, (0.2, 0.635)), (1.0, 0.05, (0.2, 0.635)), (0.2, 0.05, None)]
    assert [t[2] for t in tl.travamentos_nas_partidas(trav, partidas)] == [
        (0.5975, 1.055),       # do lado do furo: cruza a parte cortada e acaba na sobra
        (0.2, 0.6425),         # do outro lado, fora do furo: cruza a sobra e acaba na parte cortada
        (0.2, 0.5975),         # no vão do furo só há a sobra
        None]


def _secao(s, y):
    secoes = {x.id: x for x in s.secoes}
    return [(secoes[b.secao_id], b) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "x"
            and all(abs(q[1] - y) < 1e-6 for q in _pontos(s, b))]


def _grelha(**criterios):
    proj, ed, cob, laje = _laje_com_furo(**criterios)
    laje.furos = [FURO_DE_UM_LADO]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    return s


def test_grelha_com_as_duas_partes():
    s = _grelha()
    assert _pontas(s, 0.635) == []
    (_a, fim), (ini, _b) = _pontas(s, 0.6425)
    assert (fim, ini) == pytest.approx((0.40, 1.60))
    (sobra,) = _pontas(s, 0.5975)
    assert sobra[0] <= 0.10 and sobra[1] >= 2.90           # de viga a viga
    for y, b, tributaria in ((0.6425, 0.075, 0.35), (0.5975, 0.015, 0.07)):       # 0,42 dividido por 7,5 e 1,5
        for sec, barra in _secao(s, y):
            assert sec.forma == "Retangular" and dict(sec.dimensoes) == pytest.approx({"b": b, "h": 0.16})
            assert barra.largura_tributaria == pytest.approx(tributaria)


def test_vigota_ao_lado_do_furo_guarda_a_mesa():
    """O furo acaba na face da vigota de y 1,475: antes a mesa perdia o lado dele (0,045 até o furo + 0,225 até a
    metade da linha seguinte, a da faixa de borda = 0,27 m)."""
    assert all(dict(sec.dimensoes)["largura"] == pytest.approx(0.42) for sec, _b in _secao(_grelha(), 1.475))
    antes = _secao(_grelha(grelha_trelicada_sobra_no_furo=0.0), 1.475)
    assert min(dict(sec.dimensoes)["largura"] for sec, _b in antes) == pytest.approx(0.27)


def test_furo_na_face_das_vigotas_nao_parte_nenhuma():
    proj, ed, cob, _laje = _laje_com_furo()
    s = _gerar(proj, ed, cob)
    assert [len(_pontas(s, y)) for y in VIGOTAS] == [1, 2, 1]


def test_carga_total_nao_muda():
    """O que as duas partes deixam de levar vai para as outras vigotas: o total de cada caso é o da laje."""
    from estructo.analitico import cargas as cg

    def totais(**criterios):
        proj, ed, cob, laje = _laje_com_furo(**criterios)
        laje.furos = [FURO_DE_UM_LADO]
        s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
        comp = {b.id: math.dist(*_pontos(s, b)) for b in s.barras if b.tipo == "grelha_laje"}
        soma: dict = {}
        for c in s.cargas:
            if c.barra_id in comp:
                soma[c.caso] = soma.get(c.caso, 0.0) + c.q[2] * comp[c.barra_id]
        return soma
    com, sem = totais(), totais(grelha_trelicada_sobra_no_furo=0.0)
    assert com and com == pytest.approx(sem, rel=1e-6)


def test_momento_da_sobra_vai_para_a_vigota_do_lado_dela():
    partidas = _partidas([[(0.70, 0.68), (1.30, 0.68), (1.30, 1.50), (0.70, 1.50)]])           # a sobra em 1,51
    coords = [*VIGOTAS, 1.895]
    faixas = [Faixa("x", 1.475, 0.42, 5.0), Faixa("x", 1.51, 0.02, 30.0), Faixa("x", 1.895, 0.42, 20.0)]
    assert tl.momentos_das_sobras(faixas, coords, partidas) == pytest.approx({1.895: 0.6})      # 30 · 0,02
    assert tl.momentos_das_sobras(faixas[:1], coords, partidas) == {}
    assert tl.momentos_das_sobras(faixas, VIGOTAS, partidas) == pytest.approx({1.475: 0.6})     # sem vizinha: a própria


def test_furo_inteiro_nao_tem_partida():
    assert _partidas([FURO]) == {}
