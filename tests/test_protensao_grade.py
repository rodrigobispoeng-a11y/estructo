"""Placas de ancoragem e feixes sempre em grade X × Y (Eng. Rodrigo, 23/11/2026, D-535).

Oráculo: cálculo manual com os valores do app (placa 5,6 × 13 cm; 8 × 15 cm entre eixos em pé, 15 × 8 deitada;
folga 2 cm; capa da cordoalha 1,5 cm), viga 35 × 70 cm, cabo médio na ordenada 35 cm."""

import pytest

from estructo.protensao import grade as gr
from estructo.protensao.vigacalc import protensao_detalhe as pdet


def _linhas(arr):
    """Placas por camada, de cima para baixo."""
    return [arr.por_camada(o) for o in arr.camadas]


def test_grades_da_linha_para_a_coluna():
    assert gr.grades(9) == [(9, 1), (3, 3), (1, 9)]
    assert gr.grades(10) == [(10, 1), (5, 2), (2, 5), (1, 10)]
    assert gr.grades(5) == [(5, 1), (1, 5)]


def test_nove_placas_em_3x3_e_nao_4_4_1():
    # app: capacidade em pé = 1 + floor((35 − 2·(2 + 2,8))/8) = 4 por camada → 4 + 4 + 1 (a placa sozinha)
    app = gr._ORIGINAIS["arranjo_placas"](35.0, 70.0, 9, 35.0)
    assert _linhas(app) == [4, 4, 1]
    arr = gr.arranjo_placas(35.0, 70.0, 9, 35.0)
    # 9 × 1 e 1 × 9 não cabem; 3 × 3 em pé: z = 17,5 ± 8; camadas 35 ± 15 (excentricidade 15)
    assert not arr.deitada and _linhas(arr) == [3, 3, 3]
    assert arr.colunas == [9.5, 17.5, 25.5]
    assert arr.camadas == [50.0, 35.0, 20.0]
    # deitada: 2 por camada (1 + floor((35 − 2·(2 + 6,5))/15) = 2); 9 é ímpar → nenhuma grade deitada
    assert gr._grade_placas(35.0, 70.0, 9, 35.0, True, pdet.PADRAO) is None


def test_quatro_placas_em_linha():
    arr = gr.arranjo_placas(35.0, 70.0, 4, 35.0)
    # 4 × 1 em pé, excentricidade 0 (deitada 2 × 2 teria 4): z = 17,5 + (−12, −4, 4, 12)
    assert not arr.deitada and arr.placas == [(5.5, 35.0), (13.5, 35.0), (21.5, 35.0), (29.5, 35.0)]


def test_cinco_placas_em_coluna_deitada():
    # em pé: 5 por camada não cabe (máx. 4) e 5 camadas não cabem (1 + floor((70 − 2·8,5)/15) = 4);
    # deitada: 1 × 5, camadas a 8 cm: 35 ± 16, 35 ± 8, 35
    arr = gr.arranjo_placas(35.0, 70.0, 5, 35.0)
    assert arr.deitada and arr.colunas == [17.5]
    assert arr.camadas == [51.0, 43.0, 35.0, 27.0, 19.0]


@pytest.mark.parametrize("n", range(1, 14))
def test_nenhuma_camada_incompleta(n):
    arr = gr.arranjo_placas(35.0, 70.0, n, 35.0)
    lin = _linhas(arr)
    assert sum(lin) == n and max(lin) - min(lin) <= 1, lin
    if n not in (11, 13):                     # 11 é primo e não cabe em linha nem coluna: 4 + 4 + 3
        assert len(set(lin)) == 1, lin
    assert len(set(lin)) == 1 or min(lin) >= 2, lin      # coluna (1 por camada) é grade; sozinha, nunca


def test_feixe_em_coluna_e_grade_na_secao():
    assert gr.arranjo_feixe(3) == [(0.0, 1.5), (0.0, 0.0), (0.0, -1.5)]
    arr = gr.arranjo_placas(35.0, 70.0, 9, 35.0)
    assert gr.feixes_alinhados(arr, 35.0) == [(9.5, 3), (17.5, 3), (25.5, 3)]
    # coluna de 5 placas deitadas passa de 4 por feixe → grade de cordoalhas 5 × 1, colunas de 4,8 a 30,2 cm
    arr5 = gr.arranjo_placas(35.0, 70.0, 5, 35.0)
    zs = [z for z, m in gr.feixes_alinhados(arr5, 35.0)]
    assert [m for _z, m in gr.feixes_alinhados(arr5, 35.0)] == [1] * 5
    assert zs == pytest.approx([4.8, 11.15, 17.5, 23.85, 30.2])


def test_contexto_liga_e_restaura():
    orig = pdet.arranjo_placas
    with gr.grade():
        with gr.grade():
            assert pdet.arranjo_placas is gr.arranjo_placas
        assert pdet.arranjo_placas is gr.arranjo_placas
    assert pdet.arranjo_placas is orig and pdet.arranjo_feixe is gr._ORIGINAIS["arranjo_feixe"]


def test_viga_do_exemplo_detalha_em_3x3():
    from test_protensao_secoes_eixos import _processa
    from estructo.protensao import cabos
    v, vp = _processa()
    cabo, viga = cabos.cabo_e_viga(vp.protensao, vp.entrada, vp.nome)
    det = cabos.detalhe(cabo, viga, cabos.ajustes(v))
    assert _linhas(det.arranjo_inicio) == [3, 3, 3] and _linhas(det.arranjo_fim) == [3, 3, 3]
    with gr.grade():
        pos = pdet.secao_em(det, det.comprimento / 2)
    assert sorted({round(z, 2) for z, _ in pos}) == [9.5, 17.5, 25.5]
    for zc in (9.5, 17.5, 25.5):
        ords = sorted(o for z, o in pos if abs(z - zc) < 0.01)
        assert len(ords) == 3 and ords[1] - ords[0] == pytest.approx(1.5) and ords[2] - ords[1] == pytest.approx(1.5)


def test_sem_grade_reparte_por_igual():
    # 13 em 35 × 70: app 4 + 4 + 4 + 1; aqui 4 + 3 + 3 + 3, centradas (a de 3: z = 17,5 ± 8)
    assert _linhas(gr._ORIGINAIS["arranjo_placas"](35.0, 70.0, 13, 35.0)) == [4, 4, 4, 1]
    arr = gr.arranjo_placas(35.0, 70.0, 13, 35.0)
    assert _linhas(arr) == [4, 3, 3, 3]
    assert sorted(z for z, o in arr.placas if o == arr.camadas[1]) == [9.5, 17.5, 25.5]


def test_colunas_com_25_cm_livres_entre_capas():
    # D-535: 2,5 cm livres entre faces das capas → 4 cm entre eixos; faixa útil 35 − 2·(2 + 2,8) = 25,4 cm
    assert gr._zs_colunas(35.0, 7) is not None                   # 25,4 / 6 = 4,23 ≥ 4
    assert gr._zs_colunas(35.0, 8) is None                       # 25,4 / 7 = 3,63 < 4
