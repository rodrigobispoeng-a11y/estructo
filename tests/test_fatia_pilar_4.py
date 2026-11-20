"""Fatia 4 de pilares (20/11/2026): pilares especiais no formato do escritório. Primeiro a seção circular, pelo P22 do
DXF modelo do escritório (DET-PILARES, 15/11/2026; o arquivo fica no privado, aqui só as medidas, em cm de papel).

Oráculo à mão (escala da seção 1:25, D = 30 cm, cobrimento 2,5 cm, estribo ø5, barras ø10):
- contorno: raio 15/25 = 0,6; estribo desenhado no cobrimento: (15 − 2,5)/25 = 0,5;
- barras tangentes por dentro ao estribo (regra de 19/11/2026): raio 0,5 − 0,05 (raio do símbolo) = 0,45, a primeira
  em +x, de 60 em 60° com 6 barras;
- estribo esquemático do P22, medido no DXF: a volta passa por (0,497; 0,050) no início e por (−0,064; 0,495) no fim;
  as pernas retas dos ganchos terminam em (0,379; 0,323) e (0,228; 0,443) (raio de dobra 0,05, perna 7/25 = 0,28);
- legenda «6 N ø 10» com base 0,4 abaixo do círculo (P22: 1,0 abaixo do centro); croqui do estribo com o topo 0,5
  abaixo da última legenda, no prumo do círculo, e a chamada em duas linhas.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar

C = 0.025


def _lances(ns=(6, 6, 6)):
    cotas = ((0.0, 3.05), (3.05, 6.10), (6.10, 9.60))
    return [ar.LanceArmacao(nome, a, b, 0.30, 0.30, n, 10.0, 5.0, 0.12, forma="circular")
            for nome, (a, b), n in zip(("Térreo", "Primeiro", "Segundo"), cotas, ns, strict=True)]


def _armar(ls):
    return ar.armar_pilar(ls, fck=30.0, cobrimento=C, prolongamento_topo=0.35, embutimento_arranque=0.57,
                          arranque_junto=False, estribos_fundacao=True, traspasse_escritorio=True, fim_no_topo=True)


def _docs(ls, modelo=pdt.MODELO_PRUMADA):
    return pdt.documentos("P22", ls, _armar(ls), nivel_base="Fundação", cobrimento=C, embutimento_arranque=0.57,
                          modelo=modelo)


def test_estribo_circular_como_o_p22():
    pts = pdt.estribo_circular(0.0, 0.0, 0.5, 0.05, 0.28)
    assert pts[0] == pytest.approx((0.379, 0.323), abs=0.02)
    assert pts[-1] == pytest.approx((0.228, 0.443), abs=0.02)
    no_circulo = [p for p in pts if abs(math.hypot(*p) - 0.5) < 1e-9]
    assert no_circulo[0] == pytest.approx((0.497, 0.050), abs=0.003)
    assert no_circulo[-1] == pytest.approx((-0.064, 0.495), abs=0.003)


def _objetos(doc, nivel):
    return [o for o in doc.objetos if o.nivel == nivel]


def test_secao_circular_no_formato_do_escritorio():
    (doc,) = _docs(_lances())
    assert doc.aplicacao["formato"] == pdt.FORMATO_TQS and doc.nome == "P22"
    m = doc.escala / 100.0
    circ = [o.primitiva for o in _objetos(doc, pdt.N_PILAR) if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    assert len(circ) == 3 and all(p.raio == pytest.approx(0.6 * m) for p in circ)
    for sec in circ:
        cx, cy = sec.pontos[0]
        barras = [o.primitiva.pontos[0] for o in _objetos(doc, pdt.N_BARRA_CORTE)
                  if o.primitiva is not None and o.primitiva.tipo == "Círculo"
                  and math.hypot(o.primitiva.pontos[0][0] - cx, o.primitiva.pontos[0][1] - cy) < 0.6 * m]
        assert len(barras) == 6
        for k, (x, y) in enumerate(sorted(barras, key=lambda q: math.atan2(q[1] - cy, q[0] - cx) % (2 * math.pi))):
            a = math.radians(60 * k)
            assert (x - cx, y - cy) == pytest.approx((0.45 * m * math.cos(a), 0.45 * m * math.sin(a)), abs=1e-6)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "15" in textos                     # a cota do raio
    est = next(p for p in _armar(_lances()).posicoes if p.tipo == "estribo")
    assert f"C={est.comprimento_cm}" in textos and "C/12" in textos
    assert not pdt.sobreposicoes(doc)


def test_lance_isolado_circular_sem_sobreposicao():
    docs = _docs(_lances(), pdt.MODELO_LANCE)
    assert [d.nome for d in docs] == ["P22 Lance 1", "P22 Lance 2", "P22 Lance 3"]
    for d in docs:
        assert d.aplicacao["formato"] == pdt.FORMATO_TQS
        assert not pdt.sobreposicoes(d), d.nome


def test_circular_com_barras_que_morrem():
    """8 ø10 → 6 ø10 → 6 ø10: 2 barras morrem no topo do Térreo (posição própria, C = 305 − 2,5 → 302), e na seção do
    Térreo ficam 2 cheias, as sem par no círculo de cima."""
    ls = _lances((8, 6, 6))
    arm = _armar(ls)
    morre = [p for p in arm.posicoes if getattr(p, "morre", False)]
    assert [(p.quantidades, p.comprimento_cm, p.lances) for p in morre] == [([2], 302, ["Térreo"])]
    (doc,) = _docs(ls)
    assert not pdt.sobreposicoes(doc)


# --- L e U pelo P5 (lance isolado em L do DXF modelo): um estribo por retângulo (D-316), grampos por retângulo -----
CL = 0.03
D = CL + 0.005 + 0.00625          # eixo das barras: c + φt + φ/2


def _composta(forma):
    if forma == "L":
        # Eng. Rodrigo (20/11/2026): uma barra em cada vértice da L e em cada encontro dos estribos; nos trechos de
        # 40 cm, as intermediárias centradas (equidistantes)
        caixas, b, h = ((0.0, 0.0, 0.60, 0.20), (0.0, 0.0, 0.20, 0.60)), 0.60, 0.60
        e, f = 0.20 - D, 0.60 - D
        m = (e + f) / 2
        barras = [(D, D), (e, D), (m, D), (f, D), (f, e), (m, e), (e, e), (e, m), (e, f), (D, f), (D, m), (D, e)]
        return [ar.LanceArmacao(n, a, z, b, h, len(barras), 12.5, 5.0, 0.15, forma=forma, caixas=caixas,
                                barras_xy=tuple(barras)) for n, a, z in (("Térreo", 0.0, 3.0), ("Primeiro", 3.0, 6.0))]
    else:
        caixas, b, h = ((0.0, 0.0, 0.80, 0.20), (0.0, 0.0, 0.20, 0.50), (0.60, 0.0, 0.80, 0.50)), 0.80, 0.50
        extra = [(0.40, D), (0.40, 0.20 - D)]
    barras = []
    for x0, y0, x1, y1 in caixas:
        for p in ((x0 + D, y0 + D), (x1 - D, y0 + D), (x0 + D, y1 - D), (x1 - D, y1 - D)):
            if all(math.dist(p, q) > 1e-6 for q in barras):
                barras.append(p)
    barras += extra
    return [ar.LanceArmacao(n, a, z, b, h, len(barras), 12.5, 5.0, 0.15, forma=forma, caixas=caixas,
                            barras_xy=tuple(barras)) for n, a, z in (("Térreo", 0.0, 3.0), ("Primeiro", 3.0, 6.0))]


def _docs_comp(ls, modelo=pdt.MODELO_PRUMADA):
    arm = ar.armar_pilar(ls, fck=30.0, cobrimento=CL, prolongamento_topo=0.35, embutimento_arranque=0.57,
                         arranque_junto=False, estribos_fundacao=True, traspasse_escritorio=True, fim_no_topo=True)
    return arm, pdt.documentos("P5", ls, arm, nivel_base="Fundação", cobrimento=CL, embutimento_arranque=0.57,
                               modelo=modelo)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_pilar_em_l_barra_nos_vertices_nos_encontros_e_centradas():
    """Regra do Eng. Rodrigo (20/11/2026): na L, uma barra em cada vértice e em cada encontro dos estribos (o canto do
    estribo de uma perna que cai na face da outra), e as intermediárias equidistantes em cada trecho entre esses nós.
    L 60 × 60, abas de 20, c = 3, ø5, ø12,5: eixo a d = 3 + 0,5 + 0,625 = 4,125 cm das faces; e = 20 − d = 15,875;
    f = 60 − d = 55,875. Nós: 6 vértices + 2 encontros, (d; e) e (e; d). Trechos de f − e = 40 cm nas 4 faces das
    pernas; com a distância-alvo de 250 mm cada um pede ⌈400/250⌉ − 1 = 1 intermediária, no meio: (e + f)/2 =
    35,875 cm. Trechos de e − d = 11,75 cm: nenhuma. Total 6 + 2 + 4 = 12 barras, e o `ArranjoPoligonal` do
    dimensionamento dá as mesmas."""
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares import arranjo_poligonal as ap
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    (la, _l2) = _composta("L")
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="L", b=0.6, h=0.6, esp_x=0.2, esp_y=0.2))
    sec = SecaoConcreto(Concreto(fck=30.0), cont, furos)
    assert ap.n_encontros(sec, 12.5, cobrimento=CL, estribo_mm=5.0) == 2
    inter = ap.intermediarias_para(sec, 12.5, 250.0, cobrimento=CL, estribo_mm=5.0, encontros=True)
    arr = ap.ArranjoPoligonal(12.5, inter, 250.0, 2)
    assert arr.n_barras == 12
    x0, y0 = min(q[0] for q in cont[0]), min(q[1] for q in cont[0])      # o contorno vem no centroide
    pol = sorted((round(b.x - x0, 6), round(b.y - y0, 6)) for b in arr.barras(sec, cobrimento=CL, estribo_mm=5.0))
    assert pol == sorted((round(x, 6), round(y, 6)) for x, y in la.barras_xy)
    # o canto de cada estribo tem barra
    for x0_, y0_, x1_, y1_ in la.caixas:
        for p in ((x0_ + D, y0_ + D), (x1_ - D, y0_ + D), (x0_ + D, y1_ - D), (x1_ - D, y1_ - D)):
            assert any(math.dist(p, q) < 1e-9 for q in la.barras_xy)


def test_pilar_em_l_no_formato_do_escritorio():
    """L 60 × 60, abas de 20, c = 3: cotas em cadeia 20 | 40 em cima e 20 | 40 à esquerda; estribos 60 − 6 = 54 por
    20 − 6 = 14 (um deitado, um em pé); 34 no Térreo (31 + 3 na fundação, D-420) e 31 no Primeiro. As barras do meio
    dos trechos de 40 cm ficam a 20 cm dos nós > 20φt = 10 cm: sem proteção (18.2.4); as duas do meio de cada perna
    estão na mesma abscissa (ou ordenada) e um grampo só atravessa a perna e pega as duas → 2 grampos por camada, um
    em pé (na perna deitada) e um deitado (na perna em pé). Um croqui só do grampo com os dois da seção: «2x31» nos
    dois lances (Rodrigo, 20/11/2026: 2 grampos na seção × 31 ao longo do lance); a faixa «N· 2XN· N·», como
    «N2 8XN3 N4» do P5."""
    arm, (doc,) = _docs_comp(_composta("L"))
    assert doc.aplicacao["formato"] == pdt.FORMATO_TQS
    t = _textos(doc)
    assert t.count("20") >= 2 and t.count("40") >= 2 and t.count("54") == 4 and t.count("14") >= 4
    est = [p for p in arm.posicoes if p.tipo == "estribo"]
    assert sorted(p.medidas_cm for p in est) == [(14.0, 54.0), (54.0, 14.0)]
    gr = next(p for p in arm.posicoes if p.tipo == "grampo")
    assert t.count("34") == 2 and t.count("2x31") == 2 and "1x31" not in t
    n = [p.numero for p in est]
    assert f"2XN{gr.numero}" in t and f"N{n[0]}" in t and f"N{n[1]}" in t
    assert not pdt.sobreposicoes(doc)
    from estructo.desenho import relacao_ferros as rf
    q = {p.marca: p.quantidade for p in rf.posicoes(doc)}
    assert [q[p.numero] for p in est] == [p.quantidade for p in est] == [34 + 31, 34 + 31]
    assert q[gr.numero] == gr.quantidade == 2 * 31 * 2


def test_pilar_em_u_dois_estribos_iguais_nas_abas():
    """U 80 × 50, abas de 20: o estribo das abas (14 × 44) aparece duas vezes por camada: 2 × 34 = 68 no Térreo,
    «2XN·» na faixa; a relação conta 68 + 62."""
    arm, (doc,) = _docs_comp(_composta("U"))
    abas = next(p for p in arm.posicoes if p.tipo == "estribo" and p.medidas_cm == (14.0, 44.0))
    t = _textos(doc)
    assert "68" in t and "62" in t and f"2XN{abas.numero}" in t and "44" in t and "74" in t
    assert not pdt.sobreposicoes(doc)
    from estructo.desenho import relacao_ferros as rf
    assert {p.marca: p.quantidade for p in rf.posicoes(doc)}[abas.numero] == 68 + 62


@pytest.mark.parametrize("forma", ["L", "U"])
def test_lance_isolado_composto_sem_sobreposicao(forma):
    _arm, docs = _docs_comp(_composta(forma), pdt.MODELO_LANCE)
    assert len(docs) == 2
    for d in docs:
        assert not pdt.sobreposicoes(d), d.nome
