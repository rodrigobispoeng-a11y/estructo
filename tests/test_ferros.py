"""F.3: chamada de barra, tabela de ferros e resumo de aço (texto puro).

Oráculos: formato da chamada pelos exemplos de PADRAO-DESENHO-ARMACAO 4.2; massa linear por cálculo manual
(7850 kg/m³ × π·ø²/4), conferida contra os valores nominais conhecidos de catálogo (ø10 ≈ 0,617 kg/m)."""
import math

import pytest

from estructo.desenho.ferros import (Posicao, chamada, campos_chamada, massa_linear, resumo_aco, tabela_ferros,
                                     texto_bitola, texto_resumo)


@pytest.mark.parametrize("p, esperado", [
    # exemplos de 4.2, dados sintéticos
    (Posicao("V1", 3, "50A", 10, 2, 424), "2  N3  ø 10  C=424"),
    (Posicao("V1", 1, "50A", 6.3, 19, 220, espacamento_cm=20), "19  N1  ø 6.3  C/20  C=220"),
    (Posicao("R1", 1, "50A", 12.5, 2, 826, grupos=3, espacamento_cm=5), "3x2  N1  ø 12.5  C/5  C=826"),
    (Posicao("E1", 5, "50A", 8, 8, 567, espacamento_cm=20, face="inf"), "8  N5  ø 8  C/20  C=567  (inf)"),
])
def test_chamada(p, esperado):
    assert chamada(p) == esperado
    assert campos_chamada(p) == esperado.split("  ")


def test_texto_bitola():
    assert [texto_bitola(b) for b in (5, 6.3, 8.0, 10, 12.5, 16)] == ["5", "6.3", "8", "10", "12.5", "16"]


@pytest.mark.parametrize("bitola, kg_m", [
    # cálculo manual: 7850 × π × (0,010)² / 4 = 7850 × 7,853982e-5 = 0,616538 kg/m
    (10, 0.616538), (5, 0.154134), (12.5, 0.963340), (20, 2.466150),
])
def test_massa_linear(bitola, kg_m):
    assert massa_linear(bitola) == pytest.approx(kg_m, abs=1e-6)


def test_tabela_por_elemento_e_marca():
    ps = [Posicao("V10", 1, "50A", 10, 2, 300), Posicao("V2", 2, "60A", 5, 10, 120, espacamento_cm=15),
          Posicao("V2", 1, "50A", 12.5, 3, 450, grupos=2)]
    t = tabela_ferros(ps)
    assert [(l.elemento, l.pos) for l in t] == [("V2", 1), ("V2", 2), ("V10", 1)]
    # V2 N1: 2 grupos × 3 barras = 6 barras; 6 × 450 = 2700 cm
    assert (t[0].quantidade, t[0].comprimento_total_cm, t[0].bitola) == (6, 2700, "12.5")
    with pytest.raises(ValueError, match="repetida"):
        tabela_ferros(ps + [Posicao("V2", 1, "50A", 8, 1, 100)])


def test_resumo_de_aco_sem_e_com_perdas():
    ps = [Posicao("V1", 1, "60A", 5, 59, 300, espacamento_cm=15),   # 59 × 3,00 = 177 m de ø5
          Posicao("V1", 2, "50A", 10, 4, 2650)]                      # 4 × 26,50 = 106 m de ø10
    r = resumo_aco(ps, perdas=0.0)                                     # massa nominal, sem perdas
    ø5, ø10 = sorted(r.linhas, key=lambda l: float(l.bitola))
    # cálculo manual: 177 × 0,154134 = 27,28 kgf; 106 × 0,616538 = 65,35 kgf
    assert ø5.comprimento_m == pytest.approx(177.0) and ø5.peso_kgf == pytest.approx(27.2818, abs=1e-3)
    assert ø10.peso_kgf == pytest.approx(65.3530, abs=1e-3)
    assert texto_resumo(r)[-3:-1] == ["Peso Total 50A = 65 kgf", "Peso Total 60A = 27 kgf"]
    r10 = resumo_aco(ps, perdas=0.10)                                  # perdas explícitas (D-06)
    assert r10.total_por_aco["50A"] == pytest.approx(65.3530 * 1.1, abs=1e-3)
    assert texto_resumo(r10)[-1] == "Pesos com perdas de 10,0 %"
    assert texto_resumo(r)[-1] == "Pesos com perdas de 0,0 %"       # sempre à vista (D-06)
    # padrão de 7,5 % (D-06, Eng. Rodrigo 08/11/2026). Cálculo manual: 65,3530 × 1,075 = 70,25 → 70 kgf;
    # 27,2818 × 1,075 = 29,33 → 29 kgf
    rp = resumo_aco(ps)
    assert rp.total_por_aco["50A"] == pytest.approx(70.2545, abs=1e-3)
    assert rp.total_por_aco["60A"] == pytest.approx(29.3279, abs=1e-3)
    assert texto_resumo(rp)[-3:] == ["Peso Total 50A = 70 kgf", "Peso Total 60A = 29 kgf", "Pesos com perdas de 7,5 %"]
    with pytest.raises(ValueError, match="repetida"):
        resumo_aco(ps + [Posicao("V1", 2, "50A", 10, 1, 100)])


def test_bitola_quase_nominal_vira_nominal():
    a = Posicao("V1", 1, "50A", 6.3, 1, 100)
    b = Posicao("V1", 2, "50A", 6.30000001, 1, 100)
    assert b.bitola_mm == 6.3 and len(resumo_aco([a, b]).linhas) == 1


@pytest.mark.parametrize("bitola, nominal", [
    # valores nominais de catálogo dos fabricantes (kg/m), com 3 casas: oráculo independente da fórmula
    (5.0, 0.154), (6.3, 0.245), (8.0, 0.395), (10.0, 0.617), (12.5, 0.963), (16.0, 1.578), (20.0, 2.466),
])
def test_massa_linear_contra_catalogo(bitola, nominal):
    assert massa_linear(bitola) == pytest.approx(nominal, abs=0.001)


@pytest.mark.parametrize("kwargs", [dict(aco="CA50"), dict(face="meio"), dict(quantidade=0), dict(bitola_mm=-1),
                                    dict(comprimento_cm=12.5), dict(espacamento_cm=0), dict(espacamento_cm=True),
                                    dict(bitola_mm=True), dict(bitola_mm=6.25), dict(aco="60A", bitola_mm=25)])
def test_posicao_invalida(kwargs):
    base = dict(elemento="V1", marca=1, aco="50A", bitola_mm=10, quantidade=2, comprimento_cm=300)
    with pytest.raises(ValueError):
        Posicao(**{**base, **kwargs})


def test_perdas_invalidas():
    with pytest.raises(ValueError):
        resumo_aco([], perdas=1.5)
    assert math.isclose(resumo_aco([]).perdas, 0.075)
