"""U.10b2c — arranjos de armadura para L, U e vazadas; detalhamento (U.10a) estendido a seções não convexas e vazadas.

Oráculos à mão (NBR 6118:2023 + Emenda 1:2026):
- eixo das barras a d = c + φt + φ/2 de cada face, para dentro do concreto (18.4.2.2, 7.4.7.6); na face do furo, d
  para fora do furo; barra em cada vértice, inclusive o reentrante (18.4.2.2);
- distância entre eixos de barras vizinhas no perímetro ≤ mín(2·bmín; 400 mm), bmín = espessura da perna mais fina
  (L, U) ou da parede (vazada) (18.4.2.2);
- N máximo resistente: 0,85·fcd·(Ac − As) + As·Es·2 ‰ (17.2.2, εc2 = 2 ‰ para fck ≤ 50; 2 ‰ < εyd = 2,07 ‰).
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.arranjo_poligonal import (
    ArranjoPoligonal,
    catalogo_poligonal,
    deslocar_anel,
    intermediarias_para,
    menor_espessura,
)
from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, montar_secao, resumo
from estructo.pilares.verificacao import verificar_arranjo

L60 = [(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]


def _a(phi_mm):
    return math.pi * (phi_mm / 1000) ** 2 / 4


def _por_item(vs):
    return {v.item: v for v in vs}


def test_l_deslocamento_e_intermediarias_a_mao():
    """L 60 × 60 com pernas de 20 cm, c = 3, φt = 5, φ 12,5: d = 0,03 + 0,005 + 0,00625 = 0,04125 m.
    Contorno deslocado: (d; d), (0,6 − d; d), (0,6 − d; 0,2 − d), (0,2 − d; 0,2 − d) [reentrante], (0,2 − d; 0,6 − d),
    (d; 0,6 − d). Arestas: 0,5175; 0,1175; 0,40; 0,40; 0,1175; 0,5175 m.
    s = 400 mm: intermediárias ⌈L/s⌉ − 1 = (1, 0, 0, 0, 0, 1) → 8 barras; s = 200 mm: (2, 0, 1, 1, 0, 2) → 12."""
    s = SecaoConcreto(Concreto(30), [L60])
    d = 0.04125
    q = deslocar_anel(s.contornos[0], d)
    esperado = [(d, d), (0.6 - d, d), (0.6 - d, 0.2 - d), (0.2 - d, 0.2 - d), (0.2 - d, 0.6 - d), (d, 0.6 - d)]
    assert sorted(map(tuple, q.round(9))) == sorted((round(x, 9), round(y, 9)) for x, y in esperado)
    assert menor_espessura(s) == pytest.approx(0.20)
    i400 = intermediarias_para(s, 12.5, 400.0, cobrimento=0.03, estribo_mm=5.0)
    i200 = intermediarias_para(s, 12.5, 200.0, cobrimento=0.03, estribo_mm=5.0)
    # a ordem das arestas segue o anel guardado (anti-horário a partir do primeiro vértice dado)
    assert sorted(i400[0]) == [0, 0, 0, 0, 1, 1] and sum(i400[0]) == 2
    assert sorted(i200[0]) == [0, 0, 1, 1, 2, 2]
    arr = ArranjoPoligonal(12.5, i400, 400.0)
    barras = arr.barras(s, cobrimento=0.03, estribo_mm=5.0)
    assert arr.n_barras == len(barras) == 8
    xy = {(round(b.x, 9), round(b.y, 9)) for b in barras}
    assert (round(0.2 - d, 9), round(0.2 - d, 9)) in xy                     # barra no vértice reentrante
    assert (round(0.3, 9), round(d, 9)) in xy and (round(d, 9), round(0.3, 9)) in xy   # meio das arestas de 0,5175


def test_verificacao_da_l_e_catalogo():
    """Com as 8 φ 12,5: bmín = 0,20 (perna; o contorno convexo daria 0,6·√2/2 ≈ 0,42); φ ≤ 200/8 = 25 mm;
    maior vão entre eixos vizinhos = 400 mm (arestas de 0,40 sem intermediária) ≤ mín(400; 400); 6 de 6 vértices.
    Catálogo com φ 10, 12,5 e 16: o mais leve é 8 φ 10 (com φ 10, d = 0,04: arestas 0,52 > 0,40 pedem uma
    intermediária cada; seis vértices obrigatórios)."""
    s = SecaoConcreto(Concreto(30), [L60])
    inter = intermediarias_para(s, 12.5, 400.0, cobrimento=0.03, estribo_mm=5.0)
    s.barras = ArranjoPoligonal(12.5, inter).barras(s, cobrimento=0.03, estribo_mm=5.0)
    v = _por_item(verificar_arranjo(s, [("C1", 500.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.1 (φ máx)"].limite == pytest.approx(25.0)
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(400.0) and v["18.4.2.2 (eixos máx)"].ok
    assert v["18.4.2.2 (vértices)"].valor == 6 and v["18.4.2.2 (vértices)"].ok
    assert all(x.ok for x in v.values())
    # sem a barra do vértice reentrante: o vértice (0,2; 0,2) fica sem barra e o vão entre eixos passa de 400 mm
    d = 0.04125
    s2 = SecaoConcreto(Concreto(30), [L60], [], [b for b in s.barras
                                                 if (round(b.x, 6), round(b.y, 6)) != (round(0.2 - d, 6),) * 2])
    v2 = _por_item(verificar_arranjo(s2, [("C1", 500.0, 0.0, 0.0)], aproveitamento=False))
    assert not v2["18.4.2.2 (vértices)"].ok and v2["18.4.2.2 (vértices)"].valor == 5
    assert v2["18.4.2.2 (eixos máx)"].valor == pytest.approx(math.hypot(0.4, 0.4) * 1000.0)   # 565,7 mm
    cat = catalogo_poligonal(s, bitolas=(10.0, 12.5, 16.0))
    assert cat[0].bitola_mm == 10.0 and cat[0].n_barras == 8
    assert [round(a.area, 12) for a in cat] == sorted(round(a.area, 12) for a in cat)


def test_vazada_por_numero_a_mao():
    """Vazada 80 × 60 com paredes de 20 cm, φ 10, c = 3, φt = 5 (d = 0,04). Centroide no centro da caixa.
    Externo deslocado: x = ±0,36, y = ±0,26 (arestas 0,72 e 0,52 → 1 intermediária cada com s = 400 mm);
    furo (0,40 × 0,20) deslocado para fora: x = ±0,24, y = ±0,14 (arestas 0,48 → 1; 0,28 → 0). 8 + 6 = 14 barras.
    Ac = 0,48 − 0,08 = 0,40 m²; As = 14·0,7854 cm²; Nmáx = 0,85·30/1,4·(Ac − As) + 420·As (MN)."""
    d = DadosSecaoAvulsa(forma="vazada", b=0.80, h=0.60, esp_x=0.20, esp_y=0.20, bitola_mm=10.0, fck=30.0)
    s = montar_secao(d)
    assert s.area == pytest.approx(0.40) and s.centroide == pytest.approx((0.0, 0.0), abs=1e-12)
    assert menor_espessura(s) == pytest.approx(0.20)
    xy = sorted((round(b.x, 9), round(b.y, 9)) for b in s.barras)
    esperado = sorted([(x, y) for x in (-0.36, 0.36) for y in (-0.26, 0.26)] + [(0.0, -0.26), (0.0, 0.26),
                      (-0.36, 0.0), (0.36, 0.0)] + [(x, y) for x in (-0.24, 0.24) for y in (-0.14, 0.14)]
                      + [(0.0, -0.14), (0.0, 0.14)])
    assert xy == [(round(x, 9), round(y, 9)) for x, y in esperado]
    a_s = 14 * _a(10)
    r = resumo(s)
    assert r.n_max == pytest.approx(0.85 * 30 / 1.4 * 1000 * (0.40 - a_s) + 420 * 1000 * a_s, rel=1e-6)
    v = _por_item(verificar_arranjo(s, [("C1", 1000.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.2 (vértices)"].valor == 8 and v["18.4.2.2 (vértices)"].ok        # 4 externos + 4 do furo
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(360.0)                     # 720/2 no anel externo


def test_l_e_u_montadas_pela_calculadora():
    """L 60 × 60 (pernas 20): Ac = 0,20 m², centroide a 0,22 m das faces externas (0,12·0,3 + 0,08·0,1)/0,20.
    U 80 × 50 com abas de 15 (em x) e alma de 20 (em y): Ac = 0,80·0,20 + 2·0,15·0,30 = 0,25 m²; bmín = 0,15."""
    sl = montar_secao(DadosSecaoAvulsa(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20, bitola_mm=12.5))
    assert sl.area == pytest.approx(0.20) and sl.centroide == pytest.approx((0.0, 0.0), abs=1e-12)
    assert min(v[0] for v in sl.contornos[0]) == pytest.approx(-0.22)
    assert len(sl.barras) == 8
    su = montar_secao(DadosSecaoAvulsa(forma="U", b=0.80, h=0.50, esp_x=0.15, esp_y=0.20, bitola_mm=12.5))
    assert su.area == pytest.approx(0.25) and menor_espessura(su) == pytest.approx(0.15)
    v = _por_item(verificar_arranjo(su, [("C1", 500.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.2 (vértices)"].valor == 8 and v["18.4.2.2 (eixos máx)"].valor <= 300.0 + 1e-9
    with pytest.raises(ValueError, match="fora da seção"):       # no vazio da U
        montar_secao(DadosSecaoAvulsa(forma="U", b=0.80, h=0.50, esp_x=0.15, esp_y=0.20, tabela=((0.0, 0.2, 10.0),)))
    with pytest.raises(ValueError, match="espessura"):
        montar_secao(DadosSecaoAvulsa(forma="L", b=0.60, h=0.60, esp_x=0.70, esp_y=0.20))


def test_secao_convexa_segue_a_regra_do_u10a():
    """Retângulo 20 × 40 com 4 barras: o caminho convexo não muda (bmín = 0,20, vizinhas no contorno convexo)."""
    s = SecaoConcreto.retangular(Concreto(30), 0.20, 0.40, [Barra(x, y, 12.5) for x in (-0.06, 0.06)
                                                            for y in (-0.16, 0.16)])
    v = _por_item(verificar_arranjo(s, [("C1", 300.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.1 (φ máx)"].limite == pytest.approx(25.0)
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(320.0)


def test_anel_sem_barras_junto_reprova_o_espacamento():
    """Revisão do U.10b2c: L 2,0 × 2,0 de pernas 0,40 com φ 16 a 0,10 m das faces (c = 3, φt = 5: d nominal =
    0,043 m; alcance = máx(√2·0,051; 1,25·√2·0,043) ≈ 0,076 m < 0,10). Nenhuma barra fica junto do contorno, então o
    espaçamento entre eixos não tem medida e a linha reprova (antes saía 0 mm e ok). O mesmo para a vazada com o furo
    sem barras: a face interna não está armada."""
    s = SecaoConcreto(Concreto(30), [[(0, 0), (2.0, 0), (2.0, 0.4), (0.4, 0.4), (0.4, 2.0), (0, 2.0)]], [],
                      [Barra(x, y, 16.0) for x, y in ((0.1, 0.1), (1.9, 0.1), (1.9, 0.3), (0.3, 0.3), (0.3, 1.9),
                                                      (0.1, 1.9))])
    v = _por_item(verificar_arranjo(s, [("C1", 500.0, 0.0, 0.0)], aproveitamento=False))
    assert not v["18.4.2.2 (eixos máx)"].ok and v["18.4.2.2 (eixos máx)"].valor == math.inf
    vaz = SecaoConcreto(Concreto(30), [[(-0.4, -0.3), (0.4, -0.3), (0.4, 0.3), (-0.4, 0.3)]],
                        [[(-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1)]],
                        [Barra(x, y, 10.0) for x in (-0.36, 0.0, 0.36) for y in (-0.26, 0.26)]
                        + [Barra(x, 0.0, 10.0) for x in (-0.36, 0.36)])
    v = _por_item(verificar_arranjo(vaz, [("C1", 500.0, 0.0, 0.0)], aproveitamento=False))
    assert not v["18.4.2.2 (eixos máx)"].ok and "sem duas barras" in v["18.4.2.2 (eixos máx)"].porque
