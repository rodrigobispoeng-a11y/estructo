"""VI.3c — lajes, camada C3 do plano de validação independente: flexão por metro da laje maciça
(`estructo.lajes.dimensionamento.as_flexao`, que usa o motor de vigas numa faixa de 1 m) e a seção T da vigota
treliçada (`estructo.lajes.trelicada.largura_colaborante`, `distancia_a`) contra os exemplos resolvidos do IBRACON.

Fonte (cópia de trabalho na pasta privada do projeto, nunca no repositório):
- [IB1] IBRACON/ABECE, *Estruturas de concreto armado*, v. 1, 1ª ed., São Paulo: IBRACON, 2022, cap. B07, escrito pela
  NBR 6118:2014 (17.2.2, 14.6.2.2, 13.2.4.1 e 19.3.3.2 iguais na 2023 com a Emenda 1:2026):
  - ex. 9 (p. 493 a 495): laje treliçada, vigota de 12 cm (bw = 9 cm), intereixo 42 cm, h = 10 cm, capa 3,5 cm,
    vão 2,0 m, C20, CA-60;
  - ex. 10 (p. 496 a 499): laje em balanço de 12 cm, Mk = 13,88 kN·m/m, γn = 1,35, C25, d = 9 cm;
  - ex. 12 (p. 511 a 517): pavimento do Exemplo 1, Tabelas 7.13 (positivos) e 7.14 (negativos), C30, CA-50.

Os momentos das lajes do ex. 12 vêm das tabelas de Czerny no livro; no Estructo vêm da grelha (D-131: tabelas só como
oráculo, já usadas em `tests/test_fatia_laje.py`). Aqui o oráculo é a passagem Md → x → As, que é a mesma.

Divergências e achados (D-667): o livro dimensiona a vigota com CA-60 (As = 0,37 cm²), o motor da treliçada usa
fyk = 500 MPa (0,44 cm², a favor da segurança); a mínima dos negativos de continuidade usa no livro a MAIOR espessura
das duas lajes (L1/L2: 0,15 %·9 = 1,35 cm²/m), no motor a menor (1,20); o γn da laje em balanço (13.2.4.1) não está no
motor de lajes porque a laje com borda livre ainda não é dimensionada (L.7c) — o ex. 10 fica como oráculo para ela.

Tolerâncias fixadas antes de rodar: x 0,01 cm e As 0,02 cm²/m (duas casas do livro); larguras 1e-9 m.
"""
from __future__ import annotations

import pytest

from estructo.lajes import balanco
from estructo.lajes import dimensionamento as dm
from estructo.lajes import trelicada as tr
from estructo.vigas import flexao as fx
from estructo.vigas.parametros import rho_min_tabela

# (laje, Md kN·m/m, d cm, h cm, x cm, As cm²/m) — [IB1] Tabela 7.13 (positivos) e 7.14 (negativos, h da laje mais
# fina, como o livro manda para d)
TABELA_7_13 = [
    ("L1", 1.79, 5.25, 8, 0.24, 0.80),
    ("L2 x", 3.71, 6.25, 9, 0.42, 1.40),
    ("L2 y", 3.28, 5.75, 9, 0.40, 1.35),
    ("L3 x", 8.40, 9.18, 12, 0.65, 2.16),
    ("L3 y", 8.40, 8.55, 12, 0.70, 2.33),
    ("L4 x", 0.80, 5.25, 8, 0.11, 0.35),
    ("L4 y", 0.55, 4.75, 8, 0.08, 0.27),
]
TABELA_7_14 = [
    ("L1/L2", 5.60, 5.18, 8, 0.79, 2.65),
    ("L1/L4", 1.46, 5.18, 8, 0.20, 0.65),
    ("L2/L5", 8.29, 6.10, 9, 1.00, 3.34),
    ("L3/L4", 1.81, 5.18, 8, 0.24, 0.82),
    ("L6", 12.00, 7.00, 10, 1.27, 4.25),
]


@pytest.mark.parametrize(("laje", "md", "d", "h", "x_livro", "as_livro"), TABELA_7_13 + TABELA_7_14)
def test_ex12_tabelas_7_13_e_7_14(laje, md, d, h, x_livro, as_livro):
    """[IB1] B07 ex. 12, C30, CA-50, faixa de 1 m. Conta à mão da 1ª linha: 0,85·(3/1,4)·100·0,8x·(5,25 − 0,4x) = 179
    kN·cm → x = 0,24 cm; As = 179/(43,48·(5,25 − 0,096)) = 0,80 cm²/m."""
    r = fx.dimensionar_md(1.0, h / 100, (h - d) / 100, 30, md, 500)
    assert not r.armadura_dupla, laje
    assert r.x == pytest.approx(x_livro, abs=0.01), laje
    assert dm.as_flexao(md, h / 100, d / 100, 30, 500) == pytest.approx(as_livro, abs=0.02), laje


def test_ex12_minimas_da_tabela_19_1():
    """[IB1] B07 ex. 12: ρmín = 0,15 % no C30 (Tabela 17.3); positivo de laje em uma direção ρs ≥ ρmín (L1: 0,15 %·8 =
    1,20 cm²/m); positivos de laje em duas direções ρs ≥ 0,67·ρmín = 0,10 % (L4: 0,80; L3: 1,20 cm²/m)."""
    rho = rho_min_tabela(30)
    assert rho == pytest.approx(0.0015)
    assert rho * 8 * 100 == pytest.approx(1.20)
    assert 0.67 * rho * 100 == pytest.approx(0.10, abs=0.001)
    assert 0.67 * rho * 8 * 100 == pytest.approx(0.80, abs=0.01)
    assert 0.67 * rho * 12 * 100 == pytest.approx(1.20, abs=0.01)


def test_ex10_laje_em_balanco_com_gama_n():
    """[IB1] B07 ex. 10 (p. 498 e 499): γn = 1,95 − 0,05·12 = 1,35 (13.2.4.1); Md = 1,4·1,35·13,88 = 26,23 kN·m/m;
    d = 9 cm, C25: x = 1,25·9·(1 − √(1 − 2623/(0,425·100·81·2,5/1,4))) = 2,73 cm (domínio 3: x23 = 2,33 < x < x34 =
    5,65); As = 2623/(43,48·(9 − 0,4·2,73)) = 7,62 cm²/m > 0,15 %·12 = 1,80. O γn é o do motor
    de lajes (`balanco.gama_n`, D-4172); a laje inteira está em test_laje_em_balanco_gama_n_d4172."""
    gama_n = balanco.gama_n(0.12)
    assert gama_n == pytest.approx(1.35)
    md = 1.4 * gama_n * 13.88
    assert md == pytest.approx(26.23, abs=0.01)
    r = fx.dimensionar_md(1.0, 0.12, 0.03, 25, md, 500)
    assert r.x == pytest.approx(2.73, abs=0.01)
    assert r.dominio == "3"
    assert r.x23 * r.d == pytest.approx(2.33, abs=0.01)
    assert r.x34 * r.d == pytest.approx(5.65, abs=0.01)
    assert dm.as_flexao(md, 0.12, 0.09, 25, 500) == pytest.approx(7.62, abs=0.02)


def test_ex9_vigota_largura_colaborante():
    """[IB1] B07 ex. 9 (p. 494): a = ℓ = 2,0 m (biapoiada, 14.6.2.2); b2 = 42 − 9 = 33 cm (o texto diz 18,75 e a conta
    usa 33); b1 ≤ 0,10·a = 20 e ≤ 0,5·b2 = 16,5 → 16,5 cm; bf = 9 + 2·16,5 = 42 cm (o intereixo)."""
    a = tr.distancia_a(2.0, 0)
    assert a == pytest.approx(2.0)
    assert tr.largura_colaborante(0.09, 0.42, a) == pytest.approx(0.42, abs=1e-9)
    assert tr.largura_colaborante(0.09, 0.42, 1.0) == pytest.approx(0.09 + 2 * 0.10, abs=1e-9)   # 0,10·a governa


def test_ex9_vigota_armadura_ca60_e_ca50():
    """[IB1] B07 ex. 9 (p. 494 e 495): p = 1,3 + 1 + 3 = 5,3 kN/m², pn = 5,3·0,42 = 2,23 kN/m, Mk = 2,23·2²/8 =
    1,12 kN·m, Md = 1,6 kN·m; d = 8,5 cm, bf = 42 cm: 0,85·(2/1,4)·42·0,8x·(8,5 − 0,4x) = 160 → x = 0,47 cm (na mesa);
    CA-60: As = 160/(52,17·(8,5 − 0,19)) = 0,37 cm². O motor da treliçada usa fyk = 500 MPa: 0,44 cm² (D-667)."""
    assert 5.3 * 0.42 * 2 ** 2 / 8 * 1.4 == pytest.approx(1.6, abs=0.05)
    r60 = fx.dimensionar_md(0.09, 0.10, 0.015, 20, 1.6, 600, 0.42, 0.035)
    assert r60.x == pytest.approx(0.47, abs=0.01)
    assert r60.x * r60.conc.lam < 3.5                      # bloco dentro da capa
    assert r60.as_calc == pytest.approx(0.37, abs=0.02)
    r50 = fx.dimensionar_md(0.09, 0.10, 0.015, 20, 1.6, 500, 0.42, 0.035)
    assert r50.as_calc == pytest.approx(0.37 * 600 / 500, abs=0.02)


@pytest.mark.parametrize(("h_a", "h_b", "md", "as_min_livro", "d_cm"), [
    (0.08, 0.09, 5.60, 1.35, 5.18),     # L1/L2
    (0.08, 0.08, 1.46, 1.20, 5.18),     # L1/L4
    (0.12, 0.08, 1.81, 1.80, 5.18),     # L3/L4
])
def test_ex12_minima_do_negativo_pela_laje_mais_grossa(h_a, h_b, md, as_min_livro, d_cm):
    """[IB1] B07 ex. 12, Tabela 7.14: a mínima do negativo sobre a viga comum é 0,15 %·h com a MAIOR espessura das duas
    lajes (L1/L2: 0,15 %·9 = 1,35; L3/L4: 0,15 %·12 = 1,80 cm²/m) e o d sai da menor (nota ** da tabela). Decisão do
    Eng. Rodrigo na D-667 (27/11/2026): o motor segue o livro. Cobrimento 2,5 cm e ø6,3: d = 8 − 2,5 − 0,315 = 5,18 cm."""
    from types import SimpleNamespace
    par = dm.ParametrosLaje(fck=30, cobrimento=0.025, bitolas=(6.3,))
    cam = dm.dimensionar_continuidade(SimpleNamespace(h=h_a), "x1", md, SimpleNamespace(h=h_b), "x0", 0.0, par)
    assert cam.as_min == pytest.approx(as_min_livro, abs=1e-6)
    assert cam.d * 100 == pytest.approx(d_cm, abs=0.01)
    assert cam.as_calc == pytest.approx(dm.as_flexao(md, min(h_a, h_b), d_cm / 100, 30, 500), abs=0.02)
