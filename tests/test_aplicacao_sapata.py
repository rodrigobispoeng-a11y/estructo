"""P.6a1: posições da armadura de flexão da sapata, com as regras de detalhamento do SapataCalc (ADR-0007, decisão 5;
docs/desenho/REFERENCIA-SAPATACALC.md). Oráculos à mão; o caso B = 2,00 × L = 3,00 × h = 0,60 m, c = 5 cm, ø12,5
é o mesmo das contas manuais de `tests/test_armacao.py` do SapataCalc (repositório da família, somente leitura).
"""
import math

import pytest

from estructo.aplicacoes import sapata as sp


def _dados(**kw):
    base = dict(nome="S1", B=2.0, L=3.0, h=0.60, cobrimento=0.05, aco="50A",
                malhas={"inferior_x": sp.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                        "inferior_y": sp.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)})
    base.update(kw)
    return sp.SapataDados(**base)


def test_trechos_e_comprimentos_retangular():
    # N1 (paralelas a x): reta = B − 2c = 190; perna = h − 2c = 50; C = 290
    # N2 (paralelas a y, 2ª camada sobre N1): reta = L − 2c = 290; perna ⌈60 − 10 − 1,25⌉ = 49; C = 388
    arm = sp.detalhar(_dados())
    n1, n2 = arm.posicoes
    assert (n1.nome, n1.chave, n1.direcao, n2.nome, n2.direcao) == ("N1", "inferior_x", "x", "N2", "y")
    assert (n1.segmentos, n1.comprimento) == ([50, 190, 50], 290)
    assert (n2.segmentos, n2.comprimento) == ([49, 290, 49], 388)


def test_coordenadas_e_rotulos():
    arm = sp.detalhar(_dados())
    n1, n2 = arm.posicoes
    # 1ª barra de N1 a c + ø/2 + folga da borda; folga = ø + D/2 das N2 (pernas na borda): 1,25 + 6,25/2 = 4,375 cm
    folga = 1.25 + 5 * 1.25 / 2
    assert n1.coordenadas[0] == pytest.approx(-150 + 5 + 0.625 + folga)
    assert n1.coordenadas[-1] == pytest.approx(150 - 5 - 0.625 - folga)
    s = (300 - 2 * (5 + 0.625 + folga)) / 22                       # 12,727 cm, redistribuído
    assert all(b - a == pytest.approx(s) for a, b in zip(n1.coordenadas, n1.coordenadas[1:]))
    # rótulo pelo espaçamento do dimensionamento (290 − 1,25)/22 = 13,125 → para baixo em 0,5 cm: 13
    assert n1.espacamento == pytest.approx(13.125) and n1.espacamento_rotulo == "13"
    assert n1.rotulo == "23 N1 φ 12,5 C/13 C=290" and n1.rotulo_curto == "23 N1 C/13"
    assert n2.rotulo == "15 N2 φ 12,5 C/13 C=388"                     # (190 − 1,25)/14 = 13,48 → 13


@pytest.mark.parametrize("v, esperado", [(9.52, "9,5"), (9.07, "9"), (13.48, "13"), (10.0, "10")])
def test_espacamento_para_baixo_em_meio_cm(v, esperado):
    assert sp.meio_cm(v) == esperado


def test_arredondamento_para_cima_em_cm():
    # B = 2,04, h = 0,56: reta 204 − 10 = 194; perna 56 − 10 = 46
    arm = sp.detalhar(_dados(B=2.04, h=0.56))
    assert (arm.posicoes[0].reta, arm.posicoes[0].perna) == (194, 46)
    assert sp.arred(190.0000001) == 190 and sp.arred(190.01) == 191


def test_trapezoidal_pernas_por_h0_e_sem_malha_superior():
    # B = L = 2,40, h = 0,60, h0 = 0,25: perna = 25 − 10 = 15; reta 240 − 10 = 230; C = 260
    # 2ª camada: ⌈15 − 1,25⌉ = 14, C = 230 + 28 = 258. Malha superior em trapezoidal não é detalhada (aviso)
    m = sp.Malha(12.5, 12, 0.2)
    arm = sp.detalhar(_dados(B=2.4, L=2.4, h0=0.25, malhas={"inferior_x": m, "inferior_y": m, "superior_x": m}))
    n1, n2 = arm.posicoes
    assert (n1.perna, n1.reta, n1.comprimento) == (15, 230, 260)
    assert (n2.perna, n2.comprimento) == (14, 258)
    assert any("superior" in a and "trapezoidal" in a for a in arm.avisos)


def test_perna_curta_para_o_gancho_avisa():
    # gancho a 90° (NBR 6118:2023 9.4.2.3): perna externa mínima 8ø + D/2 + ø = 10 + 3,125 + 1,25 = 14,375 cm (ø12,5)
    # h0 = 0,20: perna 20 − 10 = 10 < 14,375 → aviso
    m = sp.Malha(12.5, 12, 0.2)
    arm = sp.detalhar(_dados(B=2.4, L=2.4, h0=0.20, malhas={"inferior_x": m, "inferior_y": m}))
    assert any("ø12,5" in a and "gancho" in a for a in arm.avisos)
    assert sp.perna_minima_gancho(12.5, "50A") == pytest.approx(14.375)


def test_barra_maior_que_12_m_avisa():
    m = sp.Malha(12.5, 40, 0.15)
    arm = sp.detalhar(_dados(B=12.6, L=6.0, h=0.6, malhas={"inferior_x": m}))
    assert arm.posicoes[0].comprimento == 1260 - 10 + 100
    assert any("N1" in a and "12 m" in a for a in arm.avisos)


def test_massa_nominal_sem_perdas():
    # N1: 23 × 2,90 m, N2: 15 × 3,88 m; ø12,5: 7850 × π × 0,0125²/4 = 0,96331 kg/m
    arm = sp.detalhar(_dados())
    ml = 7850 * math.pi * 0.0125 ** 2 / 4
    assert arm.massa == pytest.approx((23 * 2.90 + 15 * 3.88) * ml)          # 120,3 kg


def test_dados_invalidos_recusados():
    with pytest.raises(ValueError):
        sp.detalhar(_dados(cobrimento=0.31))                                    # c ≥ h/2
    with pytest.raises(ValueError):
        sp.detalhar(_dados(malhas={"lateral": sp.Malha(10, 3, 0.1)}))
    with pytest.raises(ValueError):
        sp.detalhar(_dados(aco="25A"))
    with pytest.raises(ValueError):                                             # ø11 não é nominal
        sp.detalhar(_dados(malhas={"inferior_x": sp.Malha(11.0, 3, 0.1)}))
    with pytest.raises(ValueError):
        sp.detalhar(_dados(malhas={"inferior_x": sp.Malha(10.0, True, 0.1)}))


def test_nome_e_fck_validados():
    # revisão do P.6a3: dados lidos de arquivo passam por aqui
    assert sp.validar(_dados(fck=25.0)) == []
    for kw, trecho in ((dict(fck="x"), "fck"), (dict(fck=True), "fck"), (dict(fck=-5.0), "fck"),
                       (dict(nome=5), "nome"), (dict(nome="  "), "nome"), (dict(B=True), "B")):
        assert any(trecho in e for e in sp.validar(_dados(**kw))), kw
