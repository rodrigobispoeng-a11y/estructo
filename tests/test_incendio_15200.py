"""INC.1: método tabular e método analítico de pilares da NBR 15200. Oráculos: contas à mão no próprio teste e a tabela
de pilares do EN 1992-1-2:2004 (Tab. 5.2a, método A), que vem da mesma fórmula do 8.3 com ℓ0,fi = 3 m."""
import pytest

from estructo.normas import incendio_15200 as inc


def test_viga_interpola_a_largura():
    # TRRF 90, biapoiada, b = 245 mm: entre 190/45 e 300/40 → 45 − 5·(245−190)/110 = 42,5
    m = inc.viga(90, 245.0, continua=False)
    assert (m.b, m.c1) == (140.0, pytest.approx(42.5))
    # contínua, b = 195: entre 140/37 e 250/25 → 37 − 12·55/110 = 31
    assert inc.viga(90, 195.0, continua=True).c1 == pytest.approx(31.0)


def test_viga_fora_das_pontas_da_tabela():
    assert inc.viga(60, 100.0, continua=False) == inc.Minimo(120.0, 40.0)      # estreita: a menor combinação
    assert inc.viga(60, 900.0, continua=False).c1 == 25.0


def test_barra_de_canto_so_na_viga_estreita_de_uma_camada():
    assert inc.viga_pede_acrescimo_lateral(60, 190.0, False, 1)               # 3ª combinação: 190
    assert not inc.viga_pede_acrescimo_lateral(60, 200.0, False, 1)
    assert not inc.viga_pede_acrescimo_lateral(60, 190.0, False, 2)
    assert inc.viga_pede_acrescimo_lateral(90, 250.0, True, 1)                # 2ª combinação da contínua: 250
    assert not inc.viga_pede_acrescimo_lateral(90, 260.0, True, 1)


def test_lajes():
    assert inc.laje_apoiada(90, 1.5) == inc.Minimo(100.0, 15.0)
    assert inc.laje_apoiada(90, 1.8) == inc.Minimo(100.0, 20.0)
    assert inc.laje_apoiada(90, 2.5) == inc.laje_apoiada(90, 1.0, uma_direcao=True) == inc.Minimo(100.0, 30.0)
    assert inc.laje_continua(120) == inc.Minimo(120.0, 20.0)
    assert inc.laje_lisa(120) == inc.Minimo(200.0, 35.0)
    # nervura de 140 mm, TRRF 90, bidirecional apoiada: 45 − 5·20/40 = 42,5; contínua: 35 − 10·20/40 = 30
    assert inc.nervura(90, 140.0, False, False).c1 == pytest.approx(42.5)
    assert inc.nervura(90, 140.0, True, False).c1 == pytest.approx(30.0)
    assert inc.nervura(60, 110.0, True, True).c1 == pytest.approx(42.5)


def test_pilares_tabelados():
    assert inc.pilar_uma_face(120) == inc.Minimo(175.0, 35.0)
    # parede, duas faces, TRRF 120, μfi = 0,525: meio entre 160/25 e 220/35
    m = inc.pilar_parede(120, 0.525, 2)
    assert (m.b, m.c1) == (pytest.approx(190.0), pytest.approx(30.0))
    assert inc.pilar_parede(120, 0.1, 1) == inc.Minimo(140.0, 25.0)
    m = inc.pilar_2004(90, 0.6)                                # meio entre 300/45 e 450/40
    assert (m.b, m.c1) == (pytest.approx(375.0), pytest.approx(42.5))
    with pytest.raises(inc.ForaDaTabela):
        inc.pilar_parede(120, 0.8)
    with pytest.raises(inc.ForaDaTabela):
        inc.pilar_2004(180, 0.5)


def test_reducao_do_c1():
    assert inc.reducao_c1(0.7, 1.0) == pytest.approx(0.0)
    assert inc.reducao_c1(0.7, 0.8) == pytest.approx(24.5 - 19.6)
    assert inc.reducao_c1(0.3, 0.5) == pytest.approx(24.5 - 35 * 0.4 * 0.7)
    assert inc.reducao_c1(0.9, 0.5) == 0.0


def test_trf_a_mao():
    # 30 × 30, 4 barras, c1 = 40, ℓef,fi = 1,5 m, μfi = 0,5:
    # Rμ = 41,5; Ra = 16; Rℓ = 33,6; b′ = 2·90000/600 = 300, Rb = 27; Rn = 0; soma 118,1 → 120·(118,1/120)^1,8 = 116,6
    t = inc.tempo_do_pilar(0.5, 40.0, 1.5, inc.b_linha(300 * 300, 300, 300), 4)
    assert (t.r_mi, t.r_a, t.r_l, t.r_b, t.r_n) == pytest.approx((41.5, 16.0, 33.6, 27.0, 0.0))
    assert t.trf == pytest.approx(116.6, abs=0.05)
    # 20 × 50 (h > 1,5b): b′ = 240, Rb = 21,6; 6 barras: Rn = 12
    t = inc.tempo_do_pilar(0.5, 40.0, 1.5, inc.b_linha(200 * 500, 200, 500), 6)
    assert t.b_linha == 240.0 and t.soma == pytest.approx(124.7)
    assert t.trf == pytest.approx(120 * (124.7 / 120) ** 1.8)
    assert inc.tempo_do_pilar(0.5, 40.0, 1.5, 600.0, 4).r_b == 40.5


# EN 1992-1-2:2004, Tabela 5.2a, mais de uma face: R, μfi, (bmín, a)
EN_52A = [(60, .2, 200, 25), (60, .5, 200, 36), (60, .5, 300, 31), (60, .7, 250, 46), (60, .7, 350, 40),
          (90, .2, 200, 31), (90, .2, 300, 25), (90, .5, 300, 45), (90, .5, 400, 38), (90, .7, 350, 53),
          (90, .7, 450, 40), (120, .2, 250, 40), (120, .2, 350, 35), (120, .5, 350, 45), (120, .5, 450, 40),
          (120, .7, 350, 57), (120, .7, 450, 51), (180, .2, 350, 45), (180, .5, 350, 63), (180, .7, 450, 70)]


@pytest.mark.parametrize("r, mi, b, a", EN_52A)
def test_trf_atende_as_combinacoes_do_eurocode(r, mi, b, a):
    trf = inc.tempo_do_pilar(mi, a, 3.0, inc.b_linha(b * b, b, b), 8).trf
    assert r - 1.0 <= trf <= 1.65 * r


def test_limites_do_metodo_analitico():
    bom = dict(taxa=0.02, c1=40.0, bl=240.0, e=20.0, b=200.0, lef_fi=1.5, gama_z=1.05)
    assert inc.limites_do_pilar(**bom) == []
    for campo, valor in (("taxa", 0.05), ("c1", 24.0), ("bl", 180.0), ("e", 31.0), ("lef_fi", 6.1), ("gama_z", 1.31)):
        assert len(inc.limites_do_pilar(**{**bom, campo: valor})) == 1
