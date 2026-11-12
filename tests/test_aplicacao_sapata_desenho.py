"""P.6a2a: documento de desenho da sapata (planta, croquis como ferros, tabela, título e notas), no arranjo do
SapataCalc (docs/desenho/REFERENCIA-SAPATACALC.md 3–7). Oráculos à mão no caso B = 2,00 × L = 3,00 × h = 0,60 m,
c = 5 cm, ø12,5: N1 23 barras [50, 190, 50] C = 290; N2 15 barras [49, 290, 49] C = 388 (test_aplicacao_sapata).
"""
import math

import pytest

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferros import massa_linear

PILAR = ("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])


def _dados(**kw):
    base = dict(nome="S1", B=2.0, L=3.0, h=0.60, cobrimento=0.05, aco="50A", pilares=[PILAR],
                malhas={"inferior_x": sp.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                        "inferior_y": sp.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)})
    base.update(kw)
    return sp.SapataDados(**base)


def _doc(**kw):
    return sd.documento(sp.detalhar(_dados(**kw)))


def _ferros(doc):
    return {o.ferro.marca: o for o in doc.objetos if o.ferro is not None}


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_escala_pelo_maior_lado():
    # SapataCalc: 1:25 até 2,00 m de lado, 1:50 acima
    assert sd.escala_padrao(_dados()) == 50 and sd.escala_padrao(_dados(L=2.0)) == 25
    doc = _doc()
    assert (doc.tipo, doc.escala, doc.nome) == ("armadura_fundacao", 50, "S1")
    assert dd.validar(doc) == []


def test_um_ferro_por_posicao_com_a_faixa_da_aplicacao():
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    assert (fdz.quantidade_total(f1), fdz.quantidade_total(f2)) == (23, 15)
    # o U pelas medidas externas dá o C do SapataCalc: eixo 2(50 − 0,625) + (190 − 1,25) + 2 dobras × ø·tan 45° = 290
    (p1, p2) = rf.posicoes(doc, "S1")
    assert (p1.marca, p1.quantidade, p1.comprimento_cm, p1.espacamento_cm) == (1, 23, 290, 13)
    assert (p2.marca, p2.quantidade, p2.comprimento_cm, p2.espacamento_cm) == (2, 15, 388, 13)
    textos = [t.texto for f in (f1, f2) for t in fdz.representacao(f, doc.escala).textos]
    assert {"23 N1 ø 12.5 C/13", "N1 ø 12.5 C=290", "15 N2 ø 12.5 C/13", "N2 ø 12.5 C=388"} <= set(textos)
    assert rf.conferir(doc) == []


def test_faixas_fora_da_planta_no_eixo_das_barras():
    # t = 2 mm × 50 = 0,10 m. N1 (paralelas a x): faixa à direita em x = 1,00 + 2,0 t = 1,20, da 1ª à última barra:
    # y = ±(150 − 5 − 0,625 − 4,375) cm = ±1,40 m. N2 (paralelas a y): embaixo em y = −(1,50 + 0,20) = −1,70,
    # x = ±(100 − 10) cm = ±0,90 m
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    assert f1.faixa[0] == pytest.approx((1.2, -1.4)) and f1.faixa[1] == pytest.approx((1.2, 1.4))
    assert f1.faixa[2:] == [pytest.approx(0.13), 23]
    assert f2.faixa[0] == pytest.approx((-0.9, -1.7)) and f2.faixa[1] == pytest.approx((0.9, -1.7))


def test_barra_representativa_na_planta():
    # N1: a barra mais perto de meio balanço inferior (−75 cm), fora do pilar: −140 + 5 × 280/22 = −76,36 cm;
    # traço de x = −0,95 a 0,95 (reta de 190 cm) no nível das barras na planta
    doc = _doc()
    linhas = [o.primitiva.pontos for o in doc.objetos if o.nivel == sd.N_BARRA and o.primitiva is not None]
    d = (-140 + 5 * 280 / 22) / 100
    assert any(p == [pytest.approx((-0.95, d)), pytest.approx((0.95, d))] for p in linhas)
    # N2 (paralelas a y): alvo −0,5 × 100 = −50 cm: −90 + 3 × 180/14 = −51,43 cm
    x = (-90 + 3 * 180 / 14) / 100
    assert any(p == [pytest.approx((x, -1.45)), pytest.approx((x, 1.45))] for p in linhas)


def test_croquis_fora_da_planta_e_medidas_dos_trechos():
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    xs1, ys1 = zip(*f1.pontos)
    xs2, ys2 = zip(*f2.pontos)
    # U de N1 com pernas para cima, abaixo da faixa de N2 (y = −1,70) e do texto dela
    assert max(ys1) < -1.7 - 0.2 and max(xs1) - min(xs1) == pytest.approx(1.90 - 0.0125)
    assert max(ys1) - min(ys1) == pytest.approx(0.50 - 0.00625)
    # U de N2 girado (reta ao longo de y), à direita da faixa de N1 (x = 1,20)
    assert min(xs2) > 1.2 + 0.2 and max(ys2) - min(ys2) == pytest.approx(2.90 - 0.0125)
    assert {"50", "190", "49", "290"} <= set(_textos(doc))


def test_tabela_resumo_titulo_e_notas():
    doc = _doc()
    tabs = [o.tabela for o in doc.objetos if o.tabela is not None]
    assert [(t.tipo, t.elemento, t.perdas) for t in tabs] == [("ferros", "S1", 0.0), ("resumo", "S1", 0.0)]
    # resumo sem perdas, como o SapataCalc: 23 × 2,90 + 15 × 3,88 = 124,9 m de ø12,5
    r = rf.resumo(doc, "S1", 0.0)
    (lin,) = r.linhas
    assert lin.comprimento_m == pytest.approx(124.9)
    assert lin.peso_kgf == pytest.approx(124.9 * 7850 * math.pi * 0.0125 ** 2 / 4)
    assert lin.peso_kgf == pytest.approx(124.9 * massa_linear(12.5))
    textos = _textos(doc)
    assert "SAPATA S1" in textos and "(ESCALA 1:50)" in textos and "NOTAS:" in textos
    assert "Cobrimento c = 5 cm. Medidas em cm." in textos
    assert "Arranques dos pilares não detalhados." in textos
    # a tabela fica abaixo e à direita: não cruza a planta nem as faixas
    assert all(t.origem[1] < -1.7 and t.origem[0] > 1.2 for t in tabs)


def test_trapezoidal_plataforma_pela_folga_e_avisos_nas_notas():
    # B = L = 2,40, h0 = 0,25; pilar 40 × 40 + folga 5 cm: plataforma de −0,25 a 0,25; arestas dos cantos até ela
    m = sp.Malha(12.5, 13, 0.18)
    dados = _dados(B=2.4, L=2.4, h0=0.25, folga=0.05,
                   malhas={"inferior_x": m, "inferior_y": m, "superior_x": m})
    doc = sd.documento(sp.detalhar(dados))
    polis = [o.primitiva for o in doc.objetos if o.nivel == sd.N_FORMA and o.primitiva.tipo == "Polilinha"]
    assert any(p.pontos == [pytest.approx(q) for q in [(-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)]]
               for p in polis)
    arestas = [o.primitiva.pontos for o in doc.objetos if o.nivel == sd.N_FORMA and o.primitiva.tipo == "Linha"]
    assert [pytest.approx((-1.2, -1.2)), pytest.approx((-0.25, -0.25))] in arestas
    assert "superior em sapata trapezoidal" in " ".join(_textos(doc))      # o aviso quebra em linhas de 60
    with pytest.raises(ValueError, match="folga"):
        sd.documento(sp.detalhar(_dados(B=2.4, L=2.4, h0=0.25, malhas={"inferior_x": m})))


def test_quebra_das_notas_em_60_caracteres():
    linhas = sd.quebrar("palavra " * 20, 60)
    assert all(len(l) <= 60 for l in linhas) and " ".join(linhas) == ("palavra " * 20).strip()
