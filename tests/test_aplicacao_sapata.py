"""P.6a1: posições da armadura de flexão da sapata, com as regras de detalhamento do SapataCalc (ADR-0007, decisão 5;
docs/desenho/REFERENCIA-SAPATACALC.md). Oráculos à mão; o caso B = 2,00 × L = 3,00 × h = 0,60 m, c = 5 cm, ø12,5
é o mesmo das contas manuais de `tests/test_armacao.py` do SapataCalc (repositório da família, somente leitura).
"""
import math

import pytest

from estructo.aplicacoes import sapata as sp


def _dados(**kw):
    base = dict(compativel_sapatacalc=True,  # D-382: regras do SapataCalc
                nome="S1", B=2.0, L=3.0, h=0.60, cobrimento=0.05, aco="50A",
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


# --- P.6a4a: faixas transversais sob os pilares (sapata associada) ------------------------------------------------
def _associada(**kw):
    p1 = ("P1", [(-0.2, -1.4), (0.2, -1.4), (0.2, -1.0), (-0.2, -1.0)])      # centro (0; −1,20)
    p2 = ("P2", [(-0.2, 1.0), (0.2, 1.0), (0.2, 1.4), (-0.2, 1.4)])          # centro (0; 1,20)
    fx = sp.FaixaPilar("x", 16.0, 5, 0.10)
    base = dict(compativel_sapatacalc=True,  # D-382: regras do SapataCalc
                nome="S1", B=2.0, L=4.0, h=0.60, cobrimento=0.05, aco="50A", pilares=[p1, p2],
                malhas={"inferior_x": sp.Malha(12.5, 30, 0.13), "inferior_y": sp.Malha(12.5, 15, 0.13)},
                faixas={"P1": fx, "P2": fx})
    base.update(kw)
    return sp.SapataDados(**base)


def test_faixas_sob_pilares():
    # depois das malhas inferiores, na ordem dos pilares: N3 sob P1 e N4 sob P2. Barras paralelas a x: reta
    # B − 2c = 190; perna ⌈60 − 10 − 1,25⌉ = 49 (2ª camada, sobre a inferior em x); C = 288. Centradas no pilar:
    # −120 + (i − 2) × 10 → −140 a −100 cm
    arm = sp.detalhar(_associada())
    n3, n4 = arm.posicoes[2:]
    assert (n3.nome, n3.chave, n3.pilar, n4.chave) == ("N3", "faixa_P1", "P1", "faixa_P2")
    assert (n3.segmentos, n3.comprimento) == ([49, 190, 49], 288)
    assert n3.coordenadas == pytest.approx([-140, -130, -120, -110, -100])
    assert n4.coordenadas == pytest.approx([100, 110, 120, 130, 140])
    assert n3.rotulo == "5 N3 φ 16 C/10 C=288"
    # superior depois das faixas
    arm = sp.detalhar(_associada(malhas={"inferior_x": sp.Malha(12.5, 30, 0.13), "superior_x": sp.Malha(10, 10, 0.2)}))
    assert [p.chave for p in arm.posicoes] == ["inferior_x", "faixa_P1", "faixa_P2", "superior_x"]


def test_faixas_validadas_e_gravadas():
    assert sp.validar(_associada()) == []
    erros = sp.validar(_associada(faixas={"P9": sp.FaixaPilar("x", 16.0, 5, 0.1)}))
    assert any("P9" in e for e in erros)
    assert any("eixo" in e for e in sp.validar(_associada(faixas={"P1": sp.FaixaPilar("z", 16.0, 5, 0.1)})))
    assert any("nominal" in e for e in sp.validar(_associada(faixas={"P1": sp.FaixaPilar("x", 15.0, 5, 0.1)})))
    for ruim in (sp.FaixaPilar("x", None, 5, 0.1), sp.FaixaPilar("x", 16.0, 5, "0,1"), sp.FaixaPilar("x", True, 5, 0.1)):
        assert any("positivos" in e for e in sp.validar(_associada(faixas={"P1": ruim}))), ruim
    # 41 barras a 10 cm sob P1 (y = −1,20): de −3,20 a 0,80, passa de −(2,00 − 0,05)
    assert any("cobrimento" in e for e in sp.validar(_associada(faixas={"P1": sp.FaixaPilar("x", 16.0, 41, 0.1)})))
    # a face da barra da ponta (eixo + ø/2) não entra no cobrimento. L = 3,14: L/2 − c = 1,57 − 0,05 = 1,52.
    # 7 barras ø16 a 0,10 sob y = −1,20: 1,20 + 0,30 + 0,008 = 1,508 ≤ 1,52 → aceita.
    # 7 barras a 0,105: eixo em 1,20 + 0,315 = 1,515 (cabe pelo eixo), face em 1,523 > 1,52 → recusa
    p1 = ("P1", [(-0.2, -1.4), (0.2, -1.4), (0.2, -1.0), (-0.2, -1.0)])
    base = dict(L=3.14, pilares=[p1], malhas={"inferior_x": sp.Malha(12.5, 23, 0.13)})
    assert sp.validar(_associada(**base, faixas={"P1": sp.FaixaPilar("x", 16.0, 7, 0.10)})) == []
    assert any("cobrimento" in e for e in sp.validar(_associada(**base, faixas={"P1": sp.FaixaPilar(
        "x", 16.0, 7, 0.105)})))
    d = _associada()
    assert sp.de_dict(sp.para_dict(d)) == d


def test_nomes_de_pilar_repetidos_recusados():
    # revisão do P.6a4: a faixa é por nome; dois "P1" dariam a faixa sob os dois (quantitativo dobrado)
    d = _associada(pilares=[_associada().pilares[0], ("P1 ", _associada().pilares[1][1])])
    assert any("repetido" in e for e in sp.validar(d))
    for campo, ruim in (("faixas", ["x"]), ("malhas", ["x"]), ("pilares", {"P1": 1})):
        dados = sp.para_dict(_associada())
        dados[campo] = ruim
        with pytest.raises(ValueError):
            sp.de_dict(dados)


# --- P.6a4c: malha só fora das faixas e malha no topo plano da plataforma (SapataCalc, E10 e "trecho"/"vao") ----------
def test_malha_com_posicoes_dadas_fora_das_faixas():
    # o dimensionamento da associada dá a malha inferior em x só fora das faixas: as barras ficam onde ele mandou.
    # reta B − 2c = 190, perna 60 − 10 = 50 (1ª camada), C = 290; 4 barras nas posições dadas (cm)
    m = sp.Malha(12.5, 4, 0.40, coordenadas=(-0.60, -0.20, 0.20, 0.60))
    arm = sp.detalhar(_associada(malhas={"inferior_x": m}))
    n1 = arm.posicoes[0]
    assert (n1.chave, n1.quantidade, n1.segmentos, n1.coordenadas) == ("inferior_x", 4, [50, 190, 50],
                                                                        pytest.approx([-60, -20, 20, 60]))
    assert "fora das faixas" in n1.origem and n1.centro == 0
    # posições: tantas quanto n, números, face da barra dentro do cobrimento: L/2 − c − ø/2 = 2,00 − 0,05 − 0,00625
    assert any("posições" in e for e in sp.validar(_associada(malhas={"inferior_x": sp.Malha(12.5, 3, 0.4,
                                                                                            coordenadas=(0.1, 0.2))})))
    for ruim in ((-1.944, 0.0), (0.0, "x"), (0.0, float("nan"))):
        assert any("posições" in e for e in sp.validar(_associada(malhas={"inferior_x": sp.Malha(
            12.5, 2, 0.4, coordenadas=ruim)}))), ruim
    assert sp.validar(_associada(malhas={"inferior_x": sp.Malha(12.5, 2, 0.4, coordenadas=(-1.943, 1.943))})) == []


def test_malha_no_topo_plano_da_plataforma():
    # trapezoidal associada (h0 = 0,25): a malha superior em x só no topo plano da plataforma, sem o aviso.
    # trecho de distribuição y ∈ [−1,40; 1,60] (centro 0,10, vão 300): 1ª barra a −150 + 5 + 0,5 = −144,5 do centro,
    # isto é, −134,5; s = 15 → última −134,5 + 19 × 15 = 150,5.
    # vão da barra x ∈ [−0,30; 0,50]: reta 80 − 10 = 70, centro 10 cm, perna pela altura cheia 60 − 10 = 50; C = 170
    m = sp.Malha(10.0, 20, 0.15, trecho=(-1.40, 1.60), vao=(-0.30, 0.50))
    arm = sp.detalhar(_associada(h0=0.25, folga=0.1, malhas={"inferior_x": sp.Malha(12.5, 30, 0.13),
                                                             "superior_x": m}, faixas={}))
    sup = next(p for p in arm.posicoes if p.chave == "superior_x")
    assert sup.coordenadas[0] == pytest.approx(-134.5) and sup.coordenadas[-1] == pytest.approx(150.5)
    assert (sup.reta, sup.perna, sup.comprimento, sup.centro) == (70, 50, 170, pytest.approx(10.0))
    assert "plataforma" in sup.origem
    assert not any("superior" in a and "trapezoidal" in a for a in arm.avisos)
    # trecho e vão dentro da base, em ordem
    for kw in (dict(trecho=(0.5, 0.4)), dict(trecho=(-2.1, 0.0)), dict(vao=(-1.2, 0.0)), dict(vao=(0.3, "x"))):
        erros = sp.validar(_associada(malhas={"superior_x": sp.Malha(10.0, 5, 0.15, **kw)}))
        assert any("trecho" in e or "vão" in e for e in erros), kw


def test_malha_com_trecho_e_posicoes_gravada():
    d = _associada(malhas={"inferior_x": sp.Malha(12.5, 2, 0.4, coordenadas=(-0.6, 0.6)),
                           "superior_x": sp.Malha(10.0, 5, 0.15, trecho=(-0.5, 0.5), vao=(-0.3, 0.3)),
                           "inferior_y": sp.Malha(12.5, 15, 0.13)})
    assert sp.de_dict(sp.para_dict(d)) == d
    dados = sp.para_dict(d)
    assert dados["malhas"]["inferior_y"] == [12.5, 15, 0.13]                  # malha comum: o formato de antes
    dados["malhas"]["inferior_x"][3] = {"posicoes": [1]}
    with pytest.raises(ValueError):
        sp.de_dict(dados)


def test_barras_que_nao_cabem_no_trecho_ou_na_base_recusadas():
    # revisão do P.6a4c: n barras a s têm de caber. Trecho de 100 cm, ø10, c = 5: 1ª barra a 5 + 0,5 do início,
    # última a 5,5 + (n − 1) × 15; face ≤ 100 − 5 → (n − 1) × 15 ≤ 100 − 11 = 89 → n ≤ 6 (6 cabe, 7 não)
    assert sp.validar(_associada(malhas={"superior_x": sp.Malha(10.0, 6, 0.15, trecho=(-0.5, 0.5))})) == []
    assert any("não cabem no trecho" in e for e in sp.validar(_associada(
        malhas={"superior_x": sp.Malha(10.0, 7, 0.15, trecho=(-0.5, 0.5))})))
    # base inteira sem a outra malha (sem folga das dobras): L = 4,00, ø12,5, s = 13: (n − 1) × 13 ≤ 400 − 11,25
    # = 388,75 → n ≤ 30 (30 cabe, 31 não)
    assert sp.validar(_associada(malhas={"inferior_x": sp.Malha(12.5, 30, 0.13)})) == []
    assert any("não cabem na base" in e for e in sp.validar(_associada(malhas={"inferior_x": sp.Malha(12.5, 31, 0.13)})))
    # com a malha em y as pernas dela pedem folga e o desenho aperta o espaçamento alguns milímetros, mas a conta é a
    # mesma do arranjo: 30 a 13 cabem, 31 e 60 não (60 a "C/13" seriam desenhadas a 6,4 cm)
    y = sp.Malha(12.5, 15, 0.13)
    assert sp.validar(_associada(malhas={"inferior_x": sp.Malha(12.5, 30, 0.13), "inferior_y": y})) == []
    for n in (31, 60):
        assert any("não cabem na base" in e for e in sp.validar(_associada(
            malhas={"inferior_x": sp.Malha(12.5, n, 0.13), "inferior_y": y}))), n


# --- P.6a4d1: estribos da sapata (malha única de punção e cortante, pares de ramos dados pelo dimensionamento) -------
def _com_estribos(**kw):
    e = sp.Estribos(8.0, 0.15, ((-0.50, 0.60, -0.35, 0.60), (-0.20, 0.60, -0.05, 0.60), (0.50, -0.60, 0.50, -0.45)))
    return _dados(estribos=e, **kw)


def test_estribos_medidas_gancho_e_comprimento():
    # ø8 CA-50, grade s = 15 cm (SapataCalc armacao._estribos e rules.gancho_estribo):
    # b = arred((0,15 + 0,008) × 100) = arred(15,8) = 16; h = 60 − 2 × 5 = 50
    # gancho a 135°: ponta max(5ø; 5 cm) = 5 cm + arco (135/360)·π·(D + ø), D = 3ø = 24 mm (NBR 6118 9.4.6.1, Tab. 9.2):
    # 0,375 × π × 3,2 = 3,770 cm → 8,770 → 9 cm; C = 2 × (16 + 50) + 2 × 9 = 150 cm
    arm = sp.detalhar(_com_estribos())
    assert [p.nome for p in arm.posicoes] == ["N1", "N2"]
    (e,) = arm.estribos
    assert (e.nome, e.quantidade, e.b, e.h, e.gancho, e.comprimento) == ("N3", 3, 16, 50, 9, 150)
    assert sp.gancho_estribo_cm(8.0, "50A") == pytest.approx(5 + 0.375 * math.pi * 3.2)
    assert e.rotulo == "3 N3 φ 8 C=150"
    # massa: 3 × 1,50 m × 7850 × π × 0,008²/4 = 3 × 1,5 × 0,39458 = 1,7756 kg, somada à das posições de flexão
    ml8 = 7850 * math.pi * 0.008 ** 2 / 4
    assert e.massa == pytest.approx(3 * 1.5 * ml8)
    assert arm.massa == pytest.approx(sum(p.massa for p in arm.posicoes) + 3 * 1.5 * ml8)


def test_estribos_de_altura_variavel_na_trapezoidal():
    # B = L = 2,40, h = 0,60, h0 = 0,25, pilar 40 × 40 no centro, folga 0,10: plataforma ±0,30.
    # espessura = h0 + (h − h0)·min(fx, fy), f = (meia − |u|)/(meia − plataforma) fora da plataforma, 1 dentro.
    # par (0,45; 0)–(0,60; 0): em x = 0,60, f = 0,60/0,90 → 0,25 + 0,35 × 0,6667 = 0,48333; − 2c = 0,38333;
    #   de 5 em 5 cm para baixo: 0,35. par (0; 0,45)–(0,15; 0,45): f = 0,75/0,90 → 0,54167 − 0,10 → 0,40.
    # C de cada: 2(16 + 35) + 18 = 120 e 2(16 + 40) + 18 = 130; C médio 125, h = 40 (a maior)
    e = sp.Estribos(8.0, 0.15, ((0.45, 0.0, 0.60, 0.0), (0.0, 0.45, 0.15, 0.45)))
    m = sp.Malha(12.5, 12, 0.2)
    p1 = ("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])
    arm = sp.detalhar(_dados(B=2.4, L=2.4, h0=0.25, folga=0.10, malhas={"inferior_x": m, "inferior_y": m},
                             estribos=e, pilares=[p1]))
    (est,) = arm.estribos
    assert est.alturas == [35, 40] and est.h == 40 and est.comprimento == pytest.approx(125.0)
    assert sp.espessura(arm.dados, 0.6, 0.0) == pytest.approx(0.25 + 0.35 * 0.6 / 0.9)
    assert sp.espessura(arm.dados, 0.1, -0.2) == pytest.approx(0.60)


def test_estribos_validados_e_gravados():
    assert sp.validar(_com_estribos()) == []
    ruins = [((-0.5, 0.6, -0.30, 0.6),),                 # ramos a 20 cm numa grade de 15
             ((-0.5, 0.6, -0.35, 0.65),),                # inclinado
             ((-0.5, 0.6, -0.35, 0.6), (-0.35, 0.6, -0.20, 0.6)),   # ramo repetido (estribos sobrepostos)
             ((0.90, 0.0, 1.05, 0.0),),                  # fora da base
             ((0.80, 0.0, 0.95, 0.0),),                  # face do ramo além do cobrimento: 0,95 + 0,004 > 0,95
             (("x", 0.0, 0.1, 0.0),)]
    for pares in ruins:
        assert any("estribo" in e for e in sp.validar(_dados(estribos=sp.Estribos(8.0, 0.15, pares)))), pares
    assert any("nominal" in e for e in sp.validar(_dados(estribos=sp.Estribos(9.0, 0.15, ((0, 0, 0.15, 0),)))))
    assert sp.validar(_dados(estribos=sp.Estribos(8.0, 0.15, ((0.79, 0.0, 0.94, 0.0),)))) == []
    # trapezoidal 2,40 × 2,40, h0 = 0,12, plataforma ±0,30: em x = 1,146 a espessura é 0,12 + 0,48 × 0,054/0,90 =
    # 0,1488; − 2c = 0,0488 → de 5 em 5 cm: 0 → recusa. Em x = 0,95: 0,12 + 0,48 × 0,25/0,9 = 0,2533 − 0,10 → 0,15
    p1 = ("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])
    m = sp.Malha(12.5, 12, 0.2)
    trap = dict(B=2.4, L=2.4, h0=0.12, folga=0.10, pilares=[p1], malhas={"inferior_x": m, "inferior_y": m})
    erros = sp.validar(_dados(estribos=sp.Estribos(8.0, 0.15, ((0.996, 0.0, 1.146, 0.0),)), **trap))
    assert any("altura nula" in e for e in erros)
    assert sp.altura_estribo(_dados(**trap), (0.80, 0.0, 0.95, 0.0)) == 15
    d = _com_estribos()
    assert sp.de_dict(sp.para_dict(d)) == d
    dados = sp.para_dict(d)
    dados["estribos"] = [8.0, 0.15]
    with pytest.raises(ValueError):
        sp.de_dict(dados)


def test_modo_sapatacalc_vai_e_volta_no_arquivo():
    """D-382: o modo SapataCalc fica nos dados (só aparece no arquivo quando ligado); sem ele, as regras adotadas."""
    d = _dados()
    assert d.compativel_sapatacalc and sp.de_dict(sp.para_dict(d)).compativel_sapatacalc
    novo = sp.SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A")
    assert "compativel_sapatacalc" not in sp.para_dict(novo)
    assert not sp.de_dict(sp.para_dict(novo)).compativel_sapatacalc
