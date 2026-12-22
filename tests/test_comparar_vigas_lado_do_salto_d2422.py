"""VI.11c2n (D-2422): no ponto dos 13 em que cai uma carga concentrada da laje (o diagrama salta), o comparador lê o
lado que a VGESFS do TQS lê: o cortante à esquerda (antes da carga) e o momento do lado de dentro do vão (à direita na
1ª metade, à esquerda na 2ª). Antes lia sempre à direita.

Medida (geometria especial VI.11c, VGESFS do TQS V25 × diagramas ELU do Estructo, 48 pontos com salto em Piso 1, Tipo
e Cobertura): cortante à esquerda nos 30; momento do lado de dentro nos 18. Cobertura V2, vão 3 (12,0 a 18,0), ponto
11 (s = 17,5, carga da laje com MCYLL −0,043 tf·m): Mk máx −0,92 no TQS; o Estructo dá −0,97 à esquerda e −1,69 à
direita (era a linha «Mk máx» fora da meta, 23,7 %).

Oráculo à mão: uma combinação ELU de 0 a 12 m com momentos concentrados de +2 em x = 3 (ponto 3, 1ª metade) e de −4
em x = 9 (ponto 9, 2ª metade) e forças concentradas (para baixo) de 3 em x = 3 e de 6 em x = 9, dada nas estações:
- M: 0 em 0; 6 em 3⁻ e 8 em 3⁺; 2 em 9⁻ e −2 em 9⁺; 0 em 12;
- V: 2 até 3⁻, −1 de 3⁺ a 9⁻, −7 depois.
No ponto 3 o momento lido é o da direita (8); no ponto 9, o da esquerda (2). O cortante é o da esquerda: 2 no ponto 3
e −1 no ponto 9. Fora do salto (x = 6) os dois lados dão 8 + (2 − 8)·3/6 = 5.
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga

XS = (0.0, 3.0, 3.0, 9.0, 9.0, 12.0)
MS = (0.0, 6.0, 8.0, 2.0, -2.0, 0.0)
VS = (2.0, 2.0, -1.0, -1.0, -7.0, -7.0)
ESF = EsforcoViga("v", SOLVER, (DiagramaViga("ELU1", ELU, XS, MS, VS, ()),))


def test_lado_do_cortante_e_sempre_o_esquerdo():
    assert {cv._lado_do_salto("v", i) for i in range(13)} == {"esq"}


def test_lado_do_momento_e_o_de_dentro_do_vao():
    assert [cv._lado_do_salto("m", i) for i in range(13)] == ["dir"] * 7 + ["esq"] * 6


def test_leitura_no_salto_pelo_lado():
    # momento: ponto 3 (1ª metade) à direita, ponto 9 (2ª metade) à esquerda
    assert cv._no_ponto(ESF, 3.0, "m", True, cv._lado_do_salto("m", 3)) == pytest.approx(8.0)
    assert cv._no_ponto(ESF, 9.0, "m", True, cv._lado_do_salto("m", 9)) == pytest.approx(2.0)
    # cortante: à esquerda nos dois
    assert cv._no_ponto(ESF, 3.0, "v", True, cv._lado_do_salto("v", 3)) == pytest.approx(2.0)
    assert cv._no_ponto(ESF, 9.0, "v", True, cv._lado_do_salto("v", 9)) == pytest.approx(-1.0)
    # sem o lado, como antes: a direita
    assert cv._no_ponto(ESF, 9.0, "m", True) == pytest.approx(-2.0)


def test_fora_do_salto_o_lado_nao_muda_nada():
    for lado in ("esq", "dir"):
        assert cv._no_ponto(ESF, 6.0, "m", True, lado) == pytest.approx(5.0)    # 8 + (2 − 8)·3/6


def test_cobertura_v2_vao_3_ponto_11():
    # Md das combinações em s = 17,5 (Estructo, γf = 1,4): −1,358 antes da carga, −2,366 depois; TQS Mk −0,92
    d = DiagramaViga("ELU", ELU, (12.0, 17.5, 17.5, 18.0), (-29.5, -1.358, -2.366, -11.37), (), ())
    esf = EsforcoViga("V2", SOLVER, (d,))
    mk = cv._no_ponto(esf, 17.5, "m", True, cv._lado_do_salto("m", 11)) / 1.4
    assert mk == pytest.approx(-0.97, abs=0.005)
    assert abs(mk - (-0.92)) < abs(-2.366 / 1.4 - (-0.92))


def test_sem_diagramas_none():
    assert cv._no_ponto(SimpleNamespace(do_tipo=lambda t: []), 3.0, "m", True, "esq") is None
