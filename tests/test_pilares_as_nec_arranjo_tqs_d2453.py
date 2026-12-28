"""VI.11d3c (D-2453, 22/12/2026): o aço necessário dos pilares do Estructo comparado com o do TQS NA DISTRIBUIÇÃO DE
BARRAS DO ARRANJO QUE O TQS ESCOLHEU (a linha do «L.» da LISPIL: Nb, NbH, NbB).

Achado do modelo-padrão de cargas especiais (3º placar): nos lances de vento forte o Estructo dava 20–25 % menos «As
nec.» que o TQS com os MESMOS Nd e Md (≤ 2 %), porque o necessário é o do arranjo escolhido e os arranjos diferem
(P10 L9, 30 × 50: TQS 12 ø16 com 5 barras em cada face de 50 cm, 21,5 cm²; Estructo 14 ø12,5 com mais barras nas faces
de 30 cm, 16,3 cm²). O par justo é o necessário do Estructo no arranjo do TQS.

Oráculos à mão (C40, γc = 1,4, CA-50, γs = 1,15, Es = 210 GPa; seção 30 × 50 cm, Ac = 0,15 m²):
- fcd = 40/1,4 = 28,5714 MPa; 0,85·fcd = 24,2857 MPa (17.2.2 e, 8.2.10.1, ηc = 1); fyd = 434,78 MPa.
- Compressão centrada, Nd = 5 000 kN: deformação uniforme εc2 = 2 ‰ (17.2.2 g), σs = 210 000·0,002 = 420 MPa < fyd;
  com a área das barras descontada do concreto, NRd = 24 285,7·(0,15 − As) + 420 000·As →
  As,calc = (5 000 − 3 642,86)/(420 000 − 24 285,7) = 1 357,14/395 714,3 = 34,30 cm² (a distribuição não importa:
  deformação uniforme); As,mín = máx(0,15·5 000/434 782,6 = 17,25; 0,4 %·1 500 = 6,0) = 17,25 cm² → As,nec = 34,30.
- LISPIL «L.  9  30.0  50.0 1.6  12 16.0  6.3  12   5   1  24.13 1.6  21.46»: B = 30, H = 50, ø16, Nb = 12, NbH = 5,
  NbB = 1 → 2·5 + 2·1 = 12 barras; no Estructo 30 (x) × 50 (y): faces de 50 cm paralelas a y → nx = 1 + 2 = 3, ny = 5;
  no Estructo 50 (x) × 30 (y): nx = 5, ny = 3. «Nb ≠ 2·NbH + 2·NbB» não fecha → sem arranjo.
- Flexão no eixo forte (Mx, braço ao longo dos 50 cm): com as mesmas barras, o arranjo com 5 barras em cada face de
  30 cm (nx = 5, ny = 3) põe mais aço longe da linha neutra do que 3 em cada face de 30 cm e 5 nas de 50 (nx = 3,
  ny = 5): o necessário do segundo é MAIOR (propriedade, sem número).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.pilares.as_necessario import as_necessario_no_arranjo, secao_no_arranjo
from estructo.tqs import comparar_pilares as cp
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import INFO


def _escolha(cargas, arr=ArranjoRetangular(5, 3, 12.5), b=0.30, h=0.50):
    sec = SecaoConcreto.retangular(Concreto(40.0), b, h, barras=arr.barras(b, h, cobrimento=0.03, estribo_mm=6.3))
    secoes = [SimpleNamespace(n=n, mx=mx, my=my, estacao="topo", combinacao="ELU1") for n, mx, my in cargas]
    return SimpleNamespace(secao=sec, resultado=SimpleNamespace(verificadas=[SimpleNamespace(secao=s) for s in secoes]),
                           detalhamento=())


def test_compressao_centrada_independe_da_distribuicao():
    e = _escolha([(5000.0, 0.0, 0.0)])
    for nx, ny in ((3, 5), (5, 3), (2, 2)):
        r = as_necessario_no_arranjo(e, nx, ny, 16.0)
        assert r.as_min * 1e4 == pytest.approx(17.25, abs=0.01)
        assert r.as_nec * 1e4 == pytest.approx(34.30, rel=0.005)


def test_secao_no_arranjo_mantem_o_recuo_das_barras():
    e = _escolha([(5000.0, 0.0, 0.0)])
    s = secao_no_arranjo(e.secao, 3, 5, 16.0)
    assert len(s.barras) == 12
    # recuo do eixo da barra de canto: c + φt + φ/2 = 0,03 + 0,0063 + 0,008
    assert max(abs(b.x) for b in s.barras) == pytest.approx(0.15 - 0.0443, abs=1e-9)
    assert max(abs(b.y) for b in s.barras) == pytest.approx(0.25 - 0.0443, abs=1e-9)
    assert sorted({round(b.y, 6) for b in s.barras if abs(b.x) > 0.1}) == pytest.approx(
        [-0.2057, -0.10285, 0.0, 0.10285, 0.2057], abs=1e-5)


def test_distribuicao_muda_o_necessario_na_flexao():
    e = _escolha([(2026.7, 297.6, -27.9), (2026.7, -258.0, 25.9)])
    tqs = as_necessario_no_arranjo(e, 3, 5, 16.0).as_nec
    eficiente = as_necessario_no_arranjo(e, 5, 3, 16.0).as_nec
    assert tqs > 1.08 * eficiente


def test_arranjo_sobe_o_fator_quando_nao_passa_com_a_area_dele():
    # 4 ø10 (3,14 cm²) não passam em Nd = 5 000 kN: a busca sobe o fator até achar os 34,30 cm²
    r = as_necessario_no_arranjo(_escolha([(5000.0, 0.0, 0.0)]), 2, 2, 10.0)
    assert r.as_nec * 1e4 == pytest.approx(34.30, rel=0.005)
    # nem com φ 50 passa (Nd acima do NRd,máx): None
    assert as_necessario_no_arranjo(_escolha([(20000.0, 0.0, 0.0)]), 2, 2, 10.0) is None


def test_faces_do_arranjo_tqs():
    assert cp.faces_do_arranjo_tqs(30.0, 50.0, (12, 5, 1), 30.0, 50.0) == [(3, 5)]
    assert cp.faces_do_arranjo_tqs(30.0, 50.0, (12, 5, 1), 50.0, 30.0) == [(5, 3)]
    assert cp.faces_do_arranjo_tqs(40.0, 40.0, (12, 4, 2), 40.0, 40.0) == [(4, 4)]
    # D-2456 (EST-OP-CARGAS-16B, TQS V25, ASFOCS): na quadrada, as faces de lado H paralelas a x; «maior» é a regra
    # da D-2453 (as duas orientações)
    assert cp.faces_do_arranjo_tqs(40.0, 40.0, (10, 4, 1), 40.0, 40.0) == [(4, 3)]
    assert cp.faces_do_arranjo_tqs(40.0, 40.0, (10, 4, 1), 40.0, 40.0, quadrada="maior") == [(3, 4), (4, 3)]
    assert cp.faces_do_arranjo_tqs(40.0, 40.0, (6, 3, 0), 40.0, 40.0) == [(3, 2)]
    assert cp.faces_do_arranjo_tqs(40.0, 40.0, (10, 3, 2), 40.0, 40.0) == [(3, 4)]
    assert cp.faces_do_arranjo_tqs(30.0, 50.0, (12, 5, 2), 30.0, 50.0) == []
    assert cp.faces_do_arranjo_tqs(30.0, 50.0, (12, 5, 1), 30.0, 60.0) == []


LISPIL = """\
PILAR: P10
| 9o Andar .....|...|...|....|....|...|...|...|......|...|......|........|........|............|..............|...............|
|                          12.5  6.3  16   5   3  19.63 1.3  19.02|   35.0    34.6  |   206.8        -284.8        -3069.8     |
|L.  9  30.0  50.0 1.6  12 16.0  6.3  12   5   1  24.13 1.6  21.46|                 |   CASO PÓRTICO =  32 (COMBINAÇÃO=   7)   |
|                          20.0  6.3   8   3   1  25.13 1.7  18.68|                 |  **VER NOTA (A)**                        |
"""


def test_lispil_le_o_arranjo_da_linha_do_lance():
    li = rp.ler_lispil(LISPIL)["P10"][0]
    assert li.numero == 9 and li.arranjo == (12, 5, 1) and li.bitolas[0][:2] == (16.0, 24.13)


def test_comparacao_usa_o_arranjo_do_tqs():
    li = rp.ler_lispil(LISPIL)
    esc = _escolha([(2026.7, 297.6, -27.9), (2026.7, -258.0, 25.9)])
    proprio = as_necessario_no_arranjo(esc, 5, 3, 12.5).as_nec * 1e4
    est = cp.LanceEstructo(9, "Tipo", 30.0, 50.0, None, None, "14 ø12,5", 14, 12.5, 17.18, "", 2026.7, True,
                           "atende", piso=9, as_nec_cm2=proprio, escolha=esc)
    comps, _ = cp.comparar_edificio({}, li, {}, {"P10": [est]})
    linhas = [x for x in comps[0].linhas if x.grupo == "Aço necessário"]
    info = next(x for x in linhas if x.situacao == INFO)
    placar = next(x for x in linhas if x.situacao != INFO)
    assert "no arranjo do Estructo" in info.grandeza and info.estructo == pytest.approx(proprio)
    assert placar.grandeza.endswith("As nec. (Estructo, no arranjo do TQS)")
    no_tqs = as_necessario_no_arranjo(esc, 3, 5, 16.0).as_nec * 1e4
    assert placar.estructo == pytest.approx(no_tqs) and placar.tqs == 21.46
    assert placar.estructo > proprio


def test_recuo_com_o_estribo_do_arranjo_do_tqs():
    # rev. 26/12/2026: o Estructo com ø5 e o TQS com ø6,3 (a linha do «L.  9»): 1,3 mm a mais no recuo das barras
    li = rp.ler_lispil(LISPIL)["P10"][0]
    assert li.estribo_mm == 6.3
    est = SimpleNamespace(estribo="ø5 c/19")
    assert cp._acrescimo_do_estribo(est, li) == pytest.approx(1.3)
    assert cp._acrescimo_do_estribo(SimpleNamespace(estribo=""), li) == 0.0
    # à mão: 0,03 + 0,0063 (da escolha) + 0,0013 + 0,008 = 0,0456 m
    s = secao_no_arranjo(_escolha([(5000.0, 0.0, 0.0)]).secao, 3, 5, 16.0, 1.3)
    assert max(abs(b.x) for b in s.barras) == pytest.approx(0.15 - 0.0456, abs=1e-9)
