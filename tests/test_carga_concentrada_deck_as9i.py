"""AS.9i: carga concentrada e punção na laje de steel deck (D-4122). NBR 8800:2024, N.3.1.4 e N.6. Oráculos à mão.

MF-75 de 1,25 mm, laje de 15 cm, C25: tc = 75 mm, dF = 150 − 37,72 = 112,28 mm. Contato de 10 × 10 cm."""
import math

import numpy as np
import pytest

from estructo.aco import armadura_laje_mista as al
from estructo.aco import carga_concentrada_deck as cc
from estructo.aco import laje_mista as lm
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import produtos_fechamento as pr
from estructo.processamento import assinaturas
from tests.test_laje_steel_deck_as9f import _deck, _viga
from tests.test_macros_metalicas_met20d import _galpao

MF75 = pr.PRODUTOS["MF-75"]
D125 = ct.DE_FABRICA["MF-75", "1,25 mm"]
CONTATO = cc.Carga(10.0, 0.10, 0.10)


def _por_nome(itens):
    return {x.nome: x for x in itens}


def _roda(forca, vao=3.0, d=D125, **k):
    return cc.verificar(MF75, d, cc.Carga(forca, 0.10, 0.10, **k), vao, 0.15, 25.0, 0.1435, 2.8125, 1.0, 2.5)


# --- as fórmulas ----------------------------------------------------------------------------------------------------
def test_larguras():
    """bm = 10 + 2·7,5 = 25 cm; com 5 cm de piso, 35. No meio de 3 m: bem = 25 + 2·150·0,5 = 175 cm e bev = 100 cm."""
    assert cc.espalhada(CONTATO, 0.075) == pytest.approx(0.25) and cc.espalhada(cc.Carga(1, 0.1, 0.1, 0.05), 0.075) == pytest.approx(0.35)
    assert (cc.largura(0.25, 1.5, 3.0, True), cc.largura(0.25, 1.5, 3.0, False)) == pytest.approx((1.75, 1.00))


def test_perimetro_critico_medido_no_desenho():
    """O contorno da Figura N.6 desenhado ponto a ponto: 7,5 cm para os lados e 11,228 cm para as pontas, cantos com raio de 7,5 cm."""
    a, b, r = 0.05 + 0.075, 0.05 + 0.11228, 0.075
    pontos = []
    for quadrante, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        g = np.linspace(quadrante * math.pi / 2, (quadrante + 1) * math.pi / 2, 400)
        pontos.append(np.c_[sx * (a - r) + r * np.cos(g), sy * (b - r) + r * np.sin(g)])
    p = np.vstack(pontos)
    medido = np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1).sum()
    assert cc.perimetro_critico(CONTATO, 0.11228, 0.075) == pytest.approx(medido, rel=1e-4) and medido == pytest.approx(1.02036, abs=1e-4)


def test_puncao_a_mao():
    """d1 = 93,64 mm. Sem barras vale o mínimo: 0,30·0,21·25^(2/3)/1,4 = 0,38475 MPa e 1020,36·93,64·0,38475 = 36,76 kN. Com 1,5 cm²/m atravessando:
    ρF = 1771/112280, ρs = 150/75000, ρ = 0,0056166, kp = 2 e τ = 0,26·14,0415^(1/3) = 0,62725 MPa: 59,93 kN."""
    assert cc.puncao(CONTATO, D125, 0.15, 0.075, 25.0) == pytest.approx(36.76, abs=0.02)
    assert cc.puncao(CONTATO, D125, 0.15, 0.075, 25.0, 1.5) == pytest.approx(59.93, abs=0.03)


def test_armadura_de_distribuicao_a_mao():
    """15 kN com 1,35 m em 3 m: 15·1,35/(15·1,6) = 0,84375 kN·m/m. Com d = 75 − 20 − 5 = 50 mm, braço de 49,44 mm: 0,3925 cm²/m."""
    md = cc.momento_transversal(15.0, 1.35, 3.0, 0.10)
    assert md == pytest.approx(0.84375)
    assert cc.aco_transversal(md, 0.075, 25.0) == pytest.approx(0.3925, abs=2e-4)
    assert cc.momento_transversal(15.0, 1.0, 1.0, 0.8) == pytest.approx(1.0)                    # w não passa do vão
    assert cc.aco_transversal(50.0, 0.075, 25.0) == math.inf and cc.escolher(math.inf) is None
    b = cc.escolher(1.6)
    assert (b.phi, b.passo) == (6.3, 0.175) and b.area == pytest.approx(1.781, abs=1e-3)


# --- a laje no vão --------------------------------------------------------------------------------------------------
QD = 1.25 * 0.1435 + 1.35 * 2.8125 + 1.5 + 1.5 * 2.5


def test_carga_pequena_dispensa_armadura():
    itens, faltou, barras = _roda(2.0)
    x = _por_nome(itens)
    assert not barras.phi and all(q.ok for q in itens) and "m e k" in faltou[0]
    # sem armadura, só os 25 cm que o concreto espalha (N.6.3.3)
    assert x["Momento positivo"].solicitante == pytest.approx(QD * 9 / 8 + 3.0 * 3 / 4 / 0.25, rel=1e-6)
    assert x["Punção"].solicitante == pytest.approx(3.0)


def test_carga_maior_com_armadura_a_mao():
    itens, _faltou, barras = _roda(12.0)
    x = _por_nome(itens)
    # o aço saiu para a largura com o teto de 2,7·75/150 = 1,35 m (N.6.2.2), e a laje é verificada com ela
    assert (barras.phi, barras.passo) == (6.3, 0.20)
    assert x["Momento positivo"].solicitante == pytest.approx(QD * 9 / 8 + 18 * 3 / 4 / 1.35, rel=1e-6)
    # a posição mais próxima do apoio: 112,28 + 50 mm
    lp = 0.16228
    assert x["Força cortante vertical"].solicitante == pytest.approx(QD * 1.5 + 18 * (1 - lp / 3) / (0.25 + lp * (1 - lp / 3)), rel=1e-6)
    ei = 200e6 * lm.inercia_mista(MF75, D125, 0.15, 25.0)
    assert x["Flecha"].solicitante == pytest.approx(1000 * (12 * 27 / (48 * ei * 1.35) + 5 * 2.5 * 81 / (384 * ei)), rel=1e-6)


def test_teto_da_largura():
    """Laje de 25 cm de altura com pouco aço: 2,7·17,5/25 = 1,89 m; no vão de 4 m, bem = 0,45 + 2 = 2,45 m."""
    dados = (MF75, D125, cc.Carga(20.0, 0.10, 0.10), 4.0, 0.25, 25.0, 5.0, 0.0)
    pouco, bastante = cc.Distribuicao(6.3, 0.20), cc.Distribuicao(10.0, 0.20)
    momento = [_por_nome(cc._itens(*dados, b)[0])["Momento positivo"].solicitante for b in (pouco, bastante)]
    assert momento == pytest.approx([10 + 30 / 1.89, 10 + 30 / 2.45], rel=1e-6)


def test_cisalhamento_longitudinal_com_o_vao_de_cisalhamento_da_carga():
    """N.3.1.2.2 c: Ls = maior momento sobre a maior reação. Só a carga, sem peso: em Lp, Ls = F·Lp·(1 − Lp/L)/(F·(1 − Lp/L)) = Lp."""
    from dataclasses import replace
    d = replace(D125, m=150.0, k=0.02)
    itens, faltou = cc._itens(MF75, d, cc.Carga(10.0, 0.10, 0.10), 3.0, 0.15, 25.0, 0.0, 0.0, None)
    x = _por_nome(itens)["Cisalhamento longitudinal"]
    lps = np.linspace(0.16228, 1.5, 5000)
    pior = (15 * (1 - lps / 3) / 0.25 / (112.28 / 1.25 * (150 * 1771 / (1000 * 1000 * lps) + 0.02))).max()
    assert not faltou and x.aproveitamento == pytest.approx(pior, rel=1e-3)


def test_carga_sozinha_sem_a_sobrecarga():
    com, sem = (_por_nome(_roda(2.0, com_a_sobrecarga=c)[0])["Momento positivo"].solicitante for c in (True, False))
    assert com - sem == pytest.approx(1.5 * 2.5 * 9 / 8)


def test_carga_que_nao_passa_nem_com_armadura():
    itens, _f, _b = _roda(200.0)
    assert not all(x.ok for x in itens)


def test_o_aco_e_o_da_largura_usada():
    """Achado da revisão: C40, 13 cm, vão de 2 m, contato de 20 × 50 cm. tc = 55 mm: teto de 2,7·55/130 = 1,1423 m; ø6,3 c/20 já passa de 0,2 %
    (1,1 cm²/m), mas saiu para 1,1423 m, e não para os 1,61 m sem teto."""
    dados = MF75, D125, cc.Carga(16.0, 0.20, 0.50), 2.0, 0.13, 40.0, 0.1435, 25 * (0.13 - 0.0375), 1.0, 2.5
    itens, _f, b = cc.verificar(*dados)
    qd = 1.25 * 0.1435 + 1.35 * 2.3125 + 1.5 + 3.75
    usada = 24 * 2 / 4 / (_por_nome(itens)["Momento positivo"].solicitante - qd * 4 / 8)
    assert cc.aco_transversal(cc.momento_transversal(24.0, usada, 2.0, 0.20), 0.055, 40.0) <= b.area + 1e-9


def test_a_nota_so_dispensa_quando_a_laje_passa():
    p, e, area = _edificio(carga_concentrada=1.0)
    assert "Dispensa armadura" in " ".join(lm.do_edificio(e)[0].notas)
    area.parametros["carga_concentrada"] = 300.0
    texto = " ".join(lm.do_edificio(e)[0].notas)
    assert "Dispensa" not in texto and "Não entram a carga no balanço" in texto
    assert "Dispensa" not in cc.nota(CONTATO, None, []) and "nem com armadura" in cc.nota(CONTATO, None, _roda(200.0, d=D125)[0])


def test_no_balanco_a_carga_sai_nao_verificada():
    def laje(carga):
        return lm.verificar(MF75, D125, 4.0, [0.6, 3.6], 0.15, 25.0, 0.1435, 2.8125, 1.0, 2.5, balanco=_balanco, carga=carga)
    com, sem = laje(CONTATO), laje(None)
    assert any("carga concentrada na ponta" in t for t in com.sem_verificar) and not any("concentrada" in t for t in [*sem.sem_verificar, *sem.notas])


def _balanco(ponta, vao):
    from types import SimpleNamespace
    return SimpleNamespace(md=1.0, mrd=2.0, vd=1.0, vrd=2.0, flecha=0.001, limite=0.004, avisos=[])


def test_barras_que_encostam_na_tela():
    p, e, _a = _edificio(carga_concentrada=5.0)
    assert not any("encosta" in t for t in al.do_edificio(e)[0].avisos)
    p, e, _a = _edificio(carga_concentrada=5.0, laje=0.125)
    assert any("encosta" in t for t in al.do_edificio(e)[0].avisos)


# --- no edifício ----------------------------------------------------------------------------------------------------
def _edificio(**v):
    p, e = _galpao()
    for x in (3.0, 6.0, 9.0):
        _viga(e, x)
    return p, e, _deck(e, espessura="1,25 mm", fck=25.0, **v)


def test_na_macro_no_relatorio_e_na_prancha():
    from estructo.aplicacoes import metalica_desenho as md
    p, e, area = _edificio()
    antes = assinaturas(e)
    r, = lm.do_edificio(e)
    assert r.distribuicao is None and not [x for x in r.itens if x.fase == cc.FASE]
    area.parametros["carga_concentrada"] = 12.0
    r, = lm.do_edificio(e)
    assert r.distribuicao.phi == 6.3 and {x.nome for x in r.itens if x.fase == cc.FASE} >= {"Punção", "Momento positivo", "Flecha"}
    assert any("12,0 kN em 10 × 10 cm" in n and "ø6,3 c/20 cm" in n for n in r.notas) and [x.fase for x in r.itens][-1] == cc.FASE
    assert assinaturas(e) == antes                                 # não vai às vigas
    x, = al.do_edificio(e)
    assert x.massa_distribuicao == pytest.approx(60 / 0.20 * 0.245, rel=0.01)              # 60 m² de ø6,3 c/20 a 0,245 kg/m
    docs, _a = md.documentos(e, p.criterios)
    textos = " ".join(o.anotacao.texto for d in docs if "steel deck" in d.nome for o in d.objetos if o.anotacao is not None and o.anotacao.texto)
    assert "DISTRIBUIÇÃO: ø6,3 c/20 cm" in textos and "carga concentrada de 12,0 kN" in textos
    cortes, = (d for d in docs if d.nome.startswith("Cortes da laje"))
    assert "ø6,3 c/20" in [o.anotacao.texto for o in cortes.objetos if o.anotacao is not None and o.anotacao.texto]


def test_janela(qapp):
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    p, e, area = _edificio()
    assert "Sem carga concentrada" in JanelaLajeMista(p, e, lambda _n: None).recados.text()
    area.parametros["carga_concentrada"] = 12.0
    j = JanelaLajeMista(p, e, lambda _n: None)
    assert "Dispensa" not in j.recados.text() and "Armadura de distribuição" in j.recados.text()
    assert "Punção" in [j.itens.item(i, 1).text() for i in range(j.itens.rowCount())]


def test_sem_dados_da_forma_sai_dito():
    itens, faltou, _b = _roda(5.0, d=ct.DadosDeck())
    assert not itens and "carga concentrada" in faltou[0]
    assert cj.conferir(cj.AREA, {})["carga_concentrada"] == 0.0
