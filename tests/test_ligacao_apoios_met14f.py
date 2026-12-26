"""MET.14f: viga na alma do pilar, viga em viga com recorte e barra de treliça de uma peça só ou de U. Oráculos, à mão nas docstrings: método elástico do grupo de
parafusos, equilíbrio e a regra das medidas do recorte (D-3234 e D-3235)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO, A36 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0), lm.Aco("ASTM A36", 250.0, 400.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)
APOIO = lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), ACO)
V60 = {"A": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}


def _sugerida(tipo: str, apoio: str, perfil: lt.Barra | None = None, **campos) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, perfil or (APOIO if apoio == lt.VIGA else PILAR), apoio=apoio, **campos)
    p.casos = dict(V60)
    return p


def _reacao(r: lm.Resultado) -> np.ndarray:
    return r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)


def _corte(r: lm.Resultado) -> list[float]:
    return [f.corte for f in r.casos[0].parafusos.values()]


def test_chapa_simples_na_alma_leva_o_momento_ate_os_parafusos():
    """A viga para antes das mesas do pilar: a linha dos parafusos fica a 170 mm da alma e leva M = 60 · 0,170 = 10,2 kN·m. Quatro parafusos em z = ±30 e ±90 mm:
    Σz² = 18.000 mm²; nos de fora, H = 10.200 · 90/18.000 = 51,0 e V = 15,0 → 53,2 kN; nos do meio, H = 17,0 → 22,7 kN."""
    p = _sugerida(lt.CHAPA_SIMPLES, lt.ALMA)
    assert p.furos.posicoes == [(170.0, z) for z in (-90.0, -30.0, 30.0, 90.0)]
    r = lm.calcular(lt.montar(p))
    assert r.casos[0].fator == 1.0 and r.ok
    assert _corte(r) == pytest.approx([math.hypot(51, 15), math.hypot(17, 15), math.hypot(17, 15), math.hypot(51, 15)], rel=0.02)
    assert _reacao(r) == pytest.approx([0.0, 0.0, 60.0], abs=0.02)


def test_viga_em_viga_leva_o_momento_e_rasga_na_alma_recortada():
    """Parafusos a 45 mm da face da alma: H = 60 · 45 · 90/18.000 = 13,5 e V = 15,0 → 20,2 kN nos de fora. O recorte de 25 mm deixa 40 mm do primeiro furo até a borda de
    cima e 35 até a ponta. Rasgamento da alma de 5,8 mm: Agv = (180 + 40) · 5,8 = 1276 mm², Anv = 1276 − 3,5 · 22,7 · 5,8 = 815, Ant = (35 − 11,35) · 5,8 = 137
    e R = min(0,6 · 450 · 815; 0,6 · 345 · 1276) + 450 · 137 = 220,1 + 61,7 = 281,8 → 281,8/1,35 = 208,7 kN: 60/208,7 = 0,287."""
    p = _sugerida(lt.CHAPA_SIMPLES, lt.VIGA)
    r = lm.calcular(lt.montar(p))
    assert r.casos[0].fator == 1.0 and r.ok
    assert _corte(r) == pytest.approx([math.hypot(13.5, 15), math.hypot(4.5, 15), math.hypot(4.5, 15), math.hypot(13.5, 15)], rel=0.025)
    rasga = max(v.conferencia.aproveitamento for v in r.verificacoes if v.elemento == "Viga alma" and "asgamento" in v.conferencia.titulo)
    assert rasga == pytest.approx(0.287, rel=0.01)
    assert _reacao(r) == pytest.approx([0.0, 0.0, 60.0], abs=0.02)


@pytest.mark.parametrize("apoio", (lt.MESA, lt.ALMA))
def test_solda_da_viga_de_topo_na_alma_equilibra(apoio):
    """20 kN·m e 60 kN chegam inteiros aos apoios, com o enrijecedor atrás da alma como com os da mesa."""
    p = _sugerida(lt.SOLDADA, apoio)
    p.casos = {"A": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0)}
    g = lt.montar(p)
    assert sum(q.nome.startswith("Enrijecedor") for q in g.pecas) == (2 if apoio == lt.ALMA else 4)
    r = lm.calcular(g)
    assert r.casos[0].fator == 1.0 and _reacao(r) == pytest.approx([0.0, 0.0, 60.0], abs=0.02)


def test_medidas_do_recorte():
    """Topos iguais, apoio com mesa de 178 × 12,8 e alma de 7,7: 12,8 + 10 de folga → 25 mm; comprimento (178 − 7,7)/2 + 10 = 95,2 → 100. Contra a W 310, da mesma altura,
    a mesa de 9,7 pede 19,7 → 20 em cima e embaixo, e (165 − 5,8)/2 + 10 = 89,6 → 90. Com a de apoio 60 mm mais alta, a viga passa por baixo da mesa dela sem recorte."""
    medidas = lambda p: (p.recorte_cima, p.recorte_baixo, p.recorte_comprimento)  # noqa: E731
    assert medidas(_sugerida(lt.CHAPA_SIMPLES, lt.VIGA)) == (25.0, 0.0, 100.0)
    assert medidas(_sugerida(lt.CHAPA_SIMPLES, lt.VIGA, lt.Barra("Viga de apoio", VIGA.secao, ACO))) == (20.0, 20.0, 90.0)
    livre = _sugerida(lt.CHAPA_SIMPLES, lt.VIGA, desnivel=60.0)
    assert medidas(livre) == (0.0, 0.0, 0.0)
    assert len(next(q for q in lt.montar(livre).pecas if q.nome == "Viga alma").poligonos[0]) == 4


@pytest.mark.parametrize("tipo", (lt.CHAPA_SIMPLES, lt.CANTONEIRAS))
@pytest.mark.parametrize("desnivel", (0.0, 30.0, 60.0, -40.0))
def test_medidas_sugeridas_cabem_com_qualquer_altura_de_apoio(tipo, desnivel):
    """A chapa sugerida fica na parte comum das duas almas, também com a viga mais alta que a de apoio. Só a de apoio baixa demais é recusada, e já na sugestão."""
    nomes, feitas = ("W 310 × 38,7", "W 410 × 60,0", "W 530 × 66,0", "W 610 × 101,0"), 0
    for viga in nomes:
        for apoio in nomes:
            try:
                p = lt.sugerir(tipo, lt.Barra("Viga", se.secao(viga), ACO), lt.Barra("Viga de apoio", se.secao(apoio), ACO), apoio=lt.VIGA, desnivel=desnivel)
            except lm.LigacaoInvalida:
                continue
            p.casos = dict(V60)
            lt.montar(p)
            feitas += 1
    assert feitas >= 14


def test_viga_que_bate_e_recorte_impossivel_dizem_o_motivo():
    p = _sugerida(lt.CANTONEIRAS, lt.VIGA)
    lt.montar(p)
    for campo, valor, motivo in (("recorte_cima", 0.0, "bate na mesa de cima"), ("recorte_comprimento", 60.0, "bate na mesa de cima"),
                                 ("chapa_z", 40.0, "sai da parte reta")):
        antes = getattr(p, campo)
        setattr(p, campo, valor)
        with pytest.raises(lm.LigacaoInvalida, match=motivo):
            lt.montar(p)
        setattr(p, campo, antes)
    livre = _sugerida(lt.CANTONEIRAS, lt.VIGA, desnivel=60.0)
    livre.recorte_cima, livre.recorte_comprimento = 5.0, 100.0
    with pytest.raises(lm.LigacaoInvalida, match="mesa inteira"):
        lt.montar(livre)
    with pytest.raises(lm.LigacaoInvalida, match="não se faz"):
        p.tipo = lt.SOLDADA
        lt.montar(p)
    with pytest.raises(lm.LigacaoInvalida, match="não cabe entre as mesas"):
        q = _sugerida(lt.CHAPA_SIMPLES, lt.ALMA, lt.Barra("Pilar", se.secao("W 150 × 22,5"), ACO))
        q.dentro = True
        lt.montar(q)


def test_cantoneiras_encostam_na_alma_de_outra_viga():
    """A alma do apoio fica em x = 0, com 7,7 mm: a aba parafusada nela encosta na face, em x = 3,85, com o plano médio meia espessura à frente."""
    p = _sugerida(lt.CANTONEIRAS, lt.VIGA)
    g = lt.montar(p)
    abas = [q for q in g.pecas if q.nome.startswith("Aba na viga de apoio")]
    assert len(abas) == 2 and all(np.allclose(q.poligonos[0][:, 0], 0.00385 + p.t_chapa / 2000) for q in abas)
    assert {tuple(e.eixos[0]) for e in g.extremos if e.preso} == {(0.0, 1.0, 0.0), (0.0, -1.0, 0.0)}


def test_extremos_presos_tem_eixos_direitos():
    for tipo, apoio in ((lt.TOPO, lt.MESA), (lt.TOPO, lt.ALMA), (lt.CHAPA_SIMPLES, lt.VIGA)):
        for e in lt.montar(_sugerida(tipo, apoio)).extremos:
            assert np.linalg.det(np.array(e.eixos)) == pytest.approx(1.0), (tipo, apoio, e.barra)


def _no(perfil: str, pecas: int, forca: float, apoio: str = lt.MESA) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, PILAR, apoio=apoio, diagonais=[lt.Diagonal(lt.Barra(f"D{a}", se.secao(perfil), A36), a, pecas=pecas) for a in (45, -45)])
    p.casos = {"A": (forca, -forca)}
    return p


def test_uma_cantoneira_so_leva_a_excentricidade_da_linha_dos_furos():
    """L 63,5 × 6,35: yg = (31,75 · 403,2 + 3,175 · 362,9)/766,1 = 18,21 mm e a linha dos furos a 35 da quina: e = 16,79 mm. Dois parafusos a cada 50 mm: 30/2 = 15,0 no eixo e
    30 · 16,79/50 = 10,07 na transversal → 18,07 kN, num plano de corte só."""
    r = lm.calcular(lt.montar(_no('L 2.1/2" × 1/4"', 1, 30.0)))
    assert r.casos[0].fator == 1.0 and _corte(r) == pytest.approx([18.07] * 4, rel=0.01)
    assert _reacao(r) == pytest.approx([0.0, 0.0, -30 * math.sqrt(2)], abs=0.02)


@pytest.mark.parametrize("perfil, pecas, forca, apoio, cada", (('U 4" × 8,04', 1, 30.0, lt.MESA, 15.0), ('U 4" × 8,04', 2, 60.0, lt.ALMA, 15.0),
                                                               ('U 6" × 12,20', 1, 30.0, lt.MESA, 7.5)))
def test_u_reparte_por_igual(perfil, pecas, forca, apoio, cada):
    """O grupo fica no eixo do U: a força se divide pelos parafusos, em uma fila ou em duas, e pelos planos de corte."""
    r = lm.calcular(lt.montar(_no(perfil, pecas, forca, apoio)))
    corte = _corte(r)
    assert corte == pytest.approx([cada] * len(corte), rel=0.02) and len(corte) == round(2 * forca / cada / pecas)


def test_barra_de_uma_peca_so_fica_na_frente_com_a_forca_no_centro_de_gravidade():
    """U 4": alma de 4,67 e xg = 11,6 mm; a chapa de 8 tem a face em y = −4: o centro de gravidade fica em −4 − xg."""
    p = _no('U 4" × 8,04', 1, 30.0)
    g, xg = lt.montar(p), 1000 * p.diagonais[0].barra.secao.xg
    assert xg == pytest.approx(11.6, abs=0.3)
    e = next(e for e in g.extremos if e.barra == "D45")
    assert 1000 * e.origem[1] == pytest.approx(-p.t_chapa / 2 - xg) and 1000 * e.aplicacao[1] == pytest.approx(-p.t_chapa / 2 - xg)
    assert all(c[1] < 0 for q in g.pecas if q.barra == "D45" for pol in q.poligonos for c in pol)
