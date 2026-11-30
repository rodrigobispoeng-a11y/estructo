"""Q.5j2: Fusco A e Fusco B (bloco de duas estacas), leitura «livro» (a do TQS está em test_blocos_fusco_tqs.py).

Oráculo: FUSCO, P. B. *Técnica de armar as estruturas de concreto*. 2ª ed. revisada e ampliada. São Paulo: Pini,
2013, cap. 11 — tabela «Valores de x/b» da Fig. 11.2-c (p. 350); leque arctg 2 e 0,20·fcd (Fig. 11.2-a e p. 349);
Rs = R·c/z (Fig. 11.1-d, p. 347); z = h − x − d', d' = 0,15·a_est (Fig. 11.3-c, p. 354); ponto convencional a 0,25·ap
da face (Fig. 11.1-b, p. 346); estaca ≤ 0,20·fcd·1,4² (p. 352). As contas à mão estão em cada teste. Hipóteses da
D-703 marcadas onde entram.
"""
import math

import pytest

from estructo.fundacoes.blocos import fusco as fu
from estructo.fundacoes.blocos.comparacao import armadura_fusco
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

FYD = 500.0 / 1.15 / 10.0          # kN/cm², NBR 6118:2023, 12.4.1
FCD = 25.0 / 1.4 * 1000.0          # kPa


def _bloco(pos, bx=0.50, by=0.30, h=0.80, d=0.40, fck=25.0):
    est = tuple(Estaca(f"E{i}", x, y, d, rigidez_axial=2.0e5) for i, (x, y) in enumerate(pos, 1))
    cont = ((-1.0, -0.5), (1.0, -0.5), (1.0, 0.5), (-1.0, 0.5))
    return Bloco("B", cont, h, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(bx, by)),), fck=fck, fyk=500.0)


def _carga(N, **m):
    return Carregamento("ELU", {"P1": Esforcos(N=N, **m)}, com_peso_proprio=False)


def test_tabela_x_b_da_figura_11_2c():
    # valores impressos: quadrados 0,35 / 0,42 / 1,0; muito alongados (a = 10b) 0,8 / 1,0 / 1,2 para ρ 1 / 2 / 3 %
    assert fu.x_tabela(0.4, 0.4, 0.01) == pytest.approx(0.35 * 0.4)
    assert fu.x_tabela(0.4, 0.4, 0.02) == pytest.approx(0.42 * 0.4)
    assert fu.x_tabela(0.4, 0.4, 0.03) == pytest.approx(1.0 * 0.4)
    assert fu.x_tabela(2.0, 0.2, 0.01) == pytest.approx(0.8 * 0.2)
    assert fu.x_tabela(0.2, 2.0, 0.03) == pytest.approx(1.2 * 0.2)   # b é a menor dimensão
    # D-703 (interpolação linear): ρ = 1,5 % no quadrado → (0,35 + 0,42)/2 = 0,385
    assert fu.x_tabela(0.4, 0.4, 0.015) == pytest.approx(0.385 * 0.4)
    assert fu.x_tabela(0.4, 0.4, 0.05) == pytest.approx(0.4)         # fora da tabela: limitado a 3 %


def test_x_pela_tensao_confere_o_texto_da_p_349():
    # p. 349: pilar quadrado com Nd = 2·(Ac·0,85·fcd) tem, em x = b/2, área 9b² e σ = 2·0,85/9·fcd ≈ 0,19·fcd;
    # logo 0,20·fcd é atingido um pouco antes: (b + 4x)² = 8,5·b² → x = (√8,5 − 1)/4·b
    b = 0.40
    nd = 2 * b * b * 0.85 * FCD
    x = fu.x_tensao(b, b, nd, 25.0)
    assert x == pytest.approx((math.sqrt(8.5) - 1) / 4 * b)
    assert x < b / 2


def test_fusco_b_duas_estacas_a_mao():
    # pilar 50 × 30 (x × y), estacas Ø 40 a ±0,60 m em x, h = 0,80, fck 25, Nd = 2100 kN (1050 por estaca)
    # x: (0,5 + 4x)(0,3 + 4x) = 2100/(0,2·17857) = 0,5880 → 16x² + 3,2x − 0,4380 = 0 → x = 0,09333 m
    # d' = 0,15 × 0,40 = 0,06; z = 0,80 − 0,09333 − 0,06 = 0,64667 m
    # c = 0,60 − 0,25 × 0,50 = 0,475 m (retangular: ap = 0,50 na direção das estacas)
    # Rs = 1050 × 0,475/0,64667 = 771,25 kN; As = 771,25/43,478 = 17,74 cm²
    x = (-3.2 + math.sqrt(3.2 ** 2 + 64 * (2100 / (0.2 * FCD) - 0.15))) / 32
    assert x == pytest.approx(0.09333, abs=1e-5)
    z = 0.80 - x - 0.06
    rs = 1050 * 0.475 / z
    a, b = armadura_fusco(_bloco(((-0.6, 0.0), (0.6, 0.0))), _carga(2100.0), secao="retangular", leitura="livro")
    assert b.metodo == "Fusco B" and b.as_y is None and b.motivo == ""
    assert b.as_x == pytest.approx(rs / FYD, rel=1e-9)
    assert round(b.as_x, 2) == 17.74
    # conferência cruzada: com 2 estacas, Rs = Nd·(2e − ap)/(8z), a forma do tirante de Blévot com z no lugar de d
    assert rs == pytest.approx(2100 * (2 * 1.2 - 0.5) / (8 * z))
    # estaca: 1050/(π·0,2²) = 8356 kPa > 0,392 × 17857 = 7000 kPa → NÃO ATENDE (D-703: 0,392 e não 0,5)
    assert any(n.startswith("estaca: σ/limite = 1,19") and "NÃO ATENDE" in n for n in b.notas)


def test_fusco_a_duas_estacas_a_mao():
    # mesmo bloco; ρ = 3 %: x/b = 1,0 (quadrado) a 1,2 (a = 10b); a/b = 0,5/0,3 = 1,667 → u = 0,667/9 = 0,07407
    # x/b = 1,0 + 0,07407 × 0,2 = 1,01481 (D-703, interpolação); x = 0,30444 m; z = 0,80 − 0,30444 − 0,06 = 0,43556
    # Rs = 1050 × 0,475/0,43556 = 1145,09 kN; As = 26,34 cm²
    # plano x: 2100/((0,5 + 1,2178)(0,3 + 1,2178)) = 805,5 kPa ≤ 0,20 × 17857 = 3571 kPa
    a, _ = armadura_fusco(_bloco(((-0.6, 0.0), (0.6, 0.0))), _carga(2100.0), secao="retangular", rho=0.03,
                          leitura="livro")
    assert a.metodo == "Fusco A"
    assert a.as_x == pytest.approx(1050 * 0.475 / 0.4355556 / FYD, rel=1e-6)
    assert round(a.as_x, 2) == 26.34
    assert any(n.startswith("plano x: σ/limite = 0,23") for n in a.notas)


def test_secao_do_pilar_e_direcao_y():
    # estacas em y; pilar 50 × 30: retangular usa ap = 0,30 (dimensão em y); nenhuma usa ap = 0 (c = e/2)
    blo = _bloco(((0.0, -0.6), (0.0, 0.6)))
    x = fu.x_tensao(0.5, 0.3, 2100.0, 25.0)
    z = 0.80 - x - 0.06
    _, ret = armadura_fusco(blo, _carga(2100.0), secao="retangular", leitura="livro")
    _, nen = armadura_fusco(blo, _carga(2100.0), secao="nenhuma", leitura="livro")
    assert ret.as_x is None
    assert ret.as_y == pytest.approx(1050 * (0.6 - 0.25 * 0.30) / z / FYD)
    assert nen.as_y == pytest.approx(1050 * 0.6 / z / FYD)


def test_com_momento_vale_a_estaca_mais_carregada():
    # M = 210 kN·m em torno de y: ΔR = 210/1,2 = 175 kN → 1225 e 875; Rs pela maior (D-703)
    blo = _bloco(((-0.6, 0.0), (0.6, 0.0)))
    x = fu.x_tensao(0.5, 0.3, 2100.0, 25.0)
    _, b = armadura_fusco(blo, _carga(2100.0, My=210.0), secao="retangular", leitura="livro")
    assert b.as_x == pytest.approx(1225 * 0.475 / (0.80 - x - 0.06) / FYD, rel=1e-6)
    assert any("maior Rs" in n for n in b.notas)


def test_fora_do_dominio():
    tres = _bloco(((-0.6, -0.35), (0.6, -0.35), (0.0, 0.69)))
    a, b = armadura_fusco(tres, _carga(2000.0), leitura="livro")
    assert a.as_x is None and "2 estacas" in a.motivo and "2 estacas" in b.motivo
    baixo = _bloco(((-0.6, 0.0), (0.6, 0.0)), h=0.30)               # z = 0,30 − 0,30 − 0,06 < 0 no A
    a, _ = armadura_fusco(baixo, _carga(2100.0), rho=0.03, leitura="livro")
    assert a.as_x is None and "z = h − x − d'" in a.motivo
    with pytest.raises(ValueError):
        armadura_fusco(_bloco(((-0.6, 0.0), (0.6, 0.0))), _carga(100.0), secao="circular", leitura="livro")


def test_afastamento_maior_que_1_5_h():
    # e/2 = 1,40; c = 1,40 − 0,125 = 1,275 > 1,5 × 0,80 = 1,20 → NÃO ATENDE (Fig. 11.1-b)
    a, b = armadura_fusco(_bloco(((-1.4, 0.0), (1.4, 0.0))), _carga(2100.0), secao="retangular", leitura="livro")
    assert any("1,5·h" in n and "NÃO ATENDE" in n for n in b.notas)
