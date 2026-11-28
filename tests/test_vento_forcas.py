"""Forças estáticas de vento por piso (NBR 6123:2023; fatia 1 de vento e estabilidade, D-366).

Oráculos independentes:
1. NBR 6123:2023, Tabela 3 (valores de S2 tabelados, duas casas): conferência da equação de 5.3.3 com as Tabelas 1
   e 2 em pontos de cada categoria, inclusive acima de zg, abaixo de 5 m e a categoria V até 10 m.
2. IBRACON, Estruturas de Concreto Armado, vol. 2 (2024), cap. B12, 12.7.3 (Exemplo 1): edifício de 4 pisos de
   2,80 m, V0 = 38 m/s, S1 = S3 = 1, categoria IV, classe A (bm = 0,86, p = 0,12, Fr = 1,00, iguais na NBR 6123:2023),
   direção x: Ca = 1,01, ℓ1 = 7,39 m; direção y: Ca = 1,23, ℓ1 = 11,39 m. Tabela do livro (S2, Vk, qk em N/m², Fk em
   kN) por piso; o livro segue o modo «cota do piso». Diferença conhecida: no 1º piso (2,8 m) o livro usa a equação
   abaixo de 5 m (S2 = 0,738); a NBR 6123:2023 (Tabela 3, linha «< 5») dá o valor de 5 m, que adotamos (D-366,
   conservador). O teste prova a diferença com o cálculo à mão, sem mexer no oráculo do livro (lição 56).
3. Modo «meio da faixa» (D-366, como o TQS): cálculo à mão no próprio teste.
"""
import math

import pytest

from estructo.cargas import forcas_vento as fv

TOL_TABELA = 0.006     # a Tabela 3 tem duas casas


@pytest.mark.norma("NBR 6123", "5.3.3")
@pytest.mark.parametrize("cat, classe, z, tabela", [
    ("I", "A", 10.0, 1.10), ("I", "C", 100.0, 1.25), ("I", "A", 250.0, 1.33),
    ("II", "A", 10.0, 1.00), ("II", "B", 10.0, 0.98), ("II", "C", 50.0, 1.12), ("II", "B", 300.0, 1.33),
    ("III", "B", 40.0, 1.07), ("III", "C", 15.0, 0.93),
    ("IV", "A", 20.0, 0.93), ("IV", "B", 60.0, 1.04), ("IV", "C", 100.0, 1.09), ("IV", "A", 3.0, 0.79),
    ("V", "A", 4.0, 0.74), ("V", "B", 10.0, 0.72), ("V", "C", 30.0, 0.82), ("V", "A", 500.0, 1.33),
])
def test_s2_confere_com_a_tabela_3(cat, classe, z, tabela):
    assert fv.s2(z, cat, classe) == pytest.approx(tabela, abs=TOL_TABELA)


@pytest.mark.norma("NBR 6123", "5.3.3", fronteira=True)
def test_s2_fronteiras():
    # acima de zg vale o de zg (categoria I, zg = 250 m)
    assert fv.s2(400.0, "I", "A") == pytest.approx(fv.s2(250.0, "I", "A"))
    # abaixo de 5 m vale o de 5 m (Tabela 3, linha «< 5»); categoria V até 10 m
    assert fv.s2(1.0, "IV", "A") == pytest.approx(0.86 * 0.5 ** 0.12)
    assert fv.s2(7.0, "V", "A") == pytest.approx(0.74)
    assert fv.s2(7.0, "IV", "A") == pytest.approx(0.86 * 0.7 ** 0.12)
    with pytest.raises(ValueError):
        fv.s2(10.0, "VI", "A")
    with pytest.raises(ValueError):
        fv.s2(10.0, "II", "D")


@pytest.mark.norma("NBR 6123", "4.2")
def test_vk_e_q():
    assert fv.vk(38.0, 1.0, 0.872, 1.0) == pytest.approx(33.136)
    assert fv.q(33.127) == pytest.approx(672.724e-3, rel=1e-4)      # IBRACON: 672,724 N/m²


COTAS = (0.0, 2.8, 5.6, 8.4, 11.2)
# IBRACON vol. 2, 12.7.3, tabelas da força de arrasto por piso: cota → (S2, Vk, qk N/m², Fk kN)
LIVRO_X = {11.2: (0.872, 33.127, 672.724, 7.030), 8.4: (0.848, 32.003, 627.844, 13.121),
           5.6: (0.802, 30.483, 569.626, 11.905), 2.8: (0.738, 28.051, 482.328, 10.080)}
LIVRO_Y_FK = {11.2: 13.195, 8.4: 24.629, 5.6: 22.345, 2.8: 18.920}


def _ibracon(ca, l1):
    return fv.forcas_por_piso(COTAS, [l1] * 4, ca, 38.0, 1.0, 1.0, "IV", "A", modo=fv.COTA_DO_PISO)


@pytest.mark.norma("NBR 6123", "4.3.3")
def test_ibracon_exemplo_1_direcao_x():
    r = _ibracon(1.01, 7.39)
    por_cota = {p.cota: p for p in r.pisos}
    assert set(por_cota) == {2.8, 5.6, 8.4, 11.2}
    for cota in (5.6, 8.4, 11.2):                       # acima de 5 m: igual ao livro
        assert por_cota[cota].forca == pytest.approx(LIVRO_X[cota][3], rel=2e-3)
    # áreas do livro: 20,692 m² no tipo (2,8 × 7,39) e 10,346 m² na cobertura (metade)
    topo = [f for f in r.faixas if f.z_s2 == pytest.approx(11.2)]
    assert sum(f.largura * (f.z1 - f.z0) for f in topo) == pytest.approx(10.346, rel=1e-4)
    # 1º piso: o livro usa a equação a 2,8 m (S2 = 0,738); a Tabela 3 manda o valor de 5 m (D-366)
    s2_livro = 0.86 * (2.8 / 10) ** 0.12
    assert s2_livro == pytest.approx(LIVRO_X[2.8][0], abs=5e-4)
    s2_norma = 0.86 * 0.5 ** 0.12
    f_mao = 0.613 * (38.0 * s2_norma) ** 2 / 1000 * 1.01 * 2.8 * 7.39
    assert por_cota[2.8].forca == pytest.approx(f_mao, rel=1e-9)
    assert por_cota[2.8].forca / LIVRO_X[2.8][3] == pytest.approx((s2_norma / s2_livro) ** 2, rel=2e-3)
    assert r.na_base == 0.0                               # o S2 do térreo é 0 no livro: z = 0, nada na base


@pytest.mark.norma("NBR 6123", "4.3.3")
def test_ibracon_exemplo_1_direcao_y_e_momento_na_base():
    r = _ibracon(1.23, 11.39)
    por_cota = {p.cota: p.forca for p in r.pisos}
    for cota in (5.6, 8.4, 11.2):
        assert por_cota[cota] == pytest.approx(LIVRO_Y_FK[cota], rel=2e-3)
    # momento na base do livro, direção y: 532,77 kN·m com o 1º piso de 18,920; trocar pelo nosso 1º piso
    m_livro_acima = 147.7787 + 206.8796 + 125.1309
    m = r.momento_na_base(0.0)
    assert m - 2.8 * por_cota[2.8] == pytest.approx(m_livro_acima, rel=2e-3)


def test_meio_da_faixa_a_mao():
    cotas, l1, ca = (0.0, 3.0, 6.0, 9.0), (10.0, 10.0, 6.0), 1.2
    r = fv.forcas_por_piso(cotas, l1, ca, 40.0, 1.0, 1.1, "III", "B", modo=fv.MEIO_DA_FAIXA, excentricidade=0.15)

    def fa(zm, largura, h):
        s = max(zm, 5.0)
        s2 = 0.94 * 0.98 * (s / 10) ** 0.105
        return 0.613 * (40.0 * s2 * 1.1) ** 2 / 1000 * ca * largura * h
    f1, f2, f3 = fa(1.5, 10.0, 3.0), fa(4.5, 10.0, 3.0), fa(7.5, 6.0, 3.0)
    por = {p.cota: p for p in r.pisos}
    assert por[3.0].forca == pytest.approx((f1 + f2) / 2)
    assert por[6.0].forca == pytest.approx((f2 + f3) / 2)
    assert por[9.0].forca == pytest.approx(f3 / 2)
    assert r.na_base == pytest.approx(f1 / 2)
    assert r.total == pytest.approx(f1 + f2 + f3)
    # torção: e = 15 % de ℓ1 do piso (a faixa de cima; no topo, a de baixo)
    assert por[3.0].torcao == pytest.approx(por[3.0].forca * 0.15 * 10.0)
    assert por[9.0].torcao == pytest.approx(por[9.0].forca * 0.15 * 6.0)


def test_cota_inicial_corta_as_faixas():
    cotas = (0.0, 3.0, 6.0)
    r = fv.forcas_por_piso(cotas, (8.0, 8.0), 1.0, 35.0, 1.0, 1.0, "II", "A", cota_inicial=3.0)
    assert [p.cota for p in r.pisos] == [3.0, 6.0]
    # só a faixa 3–6 recebe vento, com z de 0 a 3 m (meio a 1,5 m → S2 de 5 m)
    f = 0.613 * (35.0 * fv.s2(5.0, "II", "A")) ** 2 / 1000 * 8.0 * 3.0
    assert r.total == pytest.approx(f)
    assert r.na_base == 0.0


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        fv.forcas_por_piso((0.0,), (), 1.0, 30.0, 1.0, 1.0, "II", "A")
    with pytest.raises(ValueError):
        fv.forcas_por_piso((0.0, 3.0), (5.0,), 0.0, 30.0, 1.0, 1.0, "II", "A")
    with pytest.raises(ValueError):
        fv.forcas_por_piso((3.0, 0.0), (5.0,), 1.0, 30.0, 1.0, 1.0, "II", "A")
    with pytest.raises(ValueError):
        fv.forcas_por_piso((0.0, 3.0), (5.0,), 1.0, 30.0, 1.0, 1.0, "II", "A", modo="outro")


def test_propriedade_total_cresce_com_v0():
    base = fv.forcas_por_piso(COTAS, [7.0] * 4, 1.1, 30.0, 1.0, 1.0, "IV", "B")
    mais = fv.forcas_por_piso(COTAS, [7.0] * 4, 1.1, 45.0, 1.0, 1.0, "IV", "B")
    assert mais.total / base.total == pytest.approx((45 / 30) ** 2)
    assert math.isclose(sum(f.forca for f in base.faixas), base.total)
