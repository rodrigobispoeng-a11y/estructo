"""D-2947 (VI.11f4b, 24/12/2026): carga por área da treliçada na grelha quando a malha cobre mais que a laje, como o TQS.

Oráculo: FOR0006M.GRE (Superior) da OBRA-10 remontada limpa no TQS V26, caso «Cargas acidentais», p = 0,30 tf/m² (só no
material privado). Comprimentos somados das barras de cada seção e carga lida (tf/m, 3 casas):
- L202, A = 127,18 m² entre as faces: vigotas de 0,49 em 241 m com 0,147; justapostas de 0,25 em 53 m com 0,075;
  travamentos 0,10 × 0,17 em 91 m com 0,015, a METADE de p·b. À mão: Σ vigotas = 118,09 + 13,25 = 131,34 m² já passa de
  1,01·A = 128,45, então r = 0,5 e o total é 0,30·(131,34 + 0,5·9,1) = 40,77 tf (1,069·p·A);
- L204, A = 3,87 m², só vigotas de 0,49 (Σ b·L = 1,130·A): 0,131 tf/m = 0,30·0,49·1,01/1,130 (fator único).
Outra obra, L305: Σ vigotas = 0,9705·A e retangulares 0,0455·A: r = (1,01 − 0,9705)/0,0455 = 0,868 (lido 0,8 com p = 0,100
e 3 casas: 0,008 tf/m, isto é, de 0,75 a 0,85 na barra de 0,10; total lido 1,008·p·A)."""
from types import SimpleNamespace

import pytest

from estructo import criterios as cr
from estructo.analitico import cargas as cg

SECOES = {"V": ("T_nervura", {"largura": 0.49, "intereixo": 0.49, "bw": 0.09, "h": 0.20}),
          "J": ("T_justaposta", {"mesa": 0.25, "bw": 0.1167, "h": 0.20}),
          "BORDA": ("T_nervura", {"largura": 0.69, "intereixo": 0.49, "bw": 0.09, "h": 0.20}),
          "R": ("Retangular", {"b": 0.10, "h": 0.17})}
LARGURA = {"V": 0.49, "J": 0.25, "R": 0.10, "BORDA": 0.69}


def _q(area, comprimentos):
    """{seção: carga ÷ p, por metro} e o total ÷ (p·A) das barras {seção: comprimento}."""
    barras = {k: SimpleNamespace(secao_id=k) for k in comprimentos}
    geo = SimpleNamespace(trecho=lambda i: ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), comprimentos[i]))
    partes = cg._cargas_da_malha_que_sobra_tqs(geo, [(k, 0.0) for k in comprimentos], LARGURA, SECOES, barras, area,
                                               1.01)
    if partes is None:
        return None, 0.0
    return {i: f * area / comprimentos[i] for i, f in partes}, sum(f for _i, f in partes)


def test_vigotas_sem_reduzir_e_travamentos_pela_metade():
    q, total = _q(127.18, {"V": 241.0, "J": 53.0, "R": 91.0})
    assert round(0.30 * q["V"], 3) == 0.147 and round(0.30 * q["J"], 3) == 0.075
    assert round(0.30 * q["R"], 3) == 0.015
    assert total == pytest.approx((118.09 + 13.25 + 0.5 * 9.10) / 127.18, rel=1e-9)
    assert total == pytest.approx(1.069, abs=1e-3)


def test_so_vigotas_leva_o_fator_unico():
    comp = 1.130 * 3.87 / 0.49
    q, total = _q(3.87, {"V": comp})
    assert round(0.30 * q["V"], 3) == 0.131 and total == pytest.approx(1.01, rel=1e-9)


def test_entre_os_dois_o_travamento_reduz_so_o_que_fecha():
    q, total = _q(100.0, {"V": 97.05 / 0.49, "R": 45.5})
    assert q["V"] == pytest.approx(0.49, rel=1e-9) and q["R"] / 0.10 == pytest.approx(0.868, abs=1e-3)
    assert total == pytest.approx(1.01, rel=1e-9)


def test_vigota_de_borda_leva_no_maximo_o_intereixo():
    q, _t = _q(10.0, {"V": 18.0, "BORDA": 4.0, "R": 5.0})
    assert q["BORDA"] == pytest.approx(0.49, rel=1e-9)


def test_malha_que_nao_sobra_fica_na_d2412():
    assert _q(100.0, {"V": 180.0, "R": 50.0})[0] is None


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["cargas_trelicada_vigotas_sem_reduzir_tqs"].padrao is True
