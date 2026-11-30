"""P.4e3b: viga alavanca com as sapatas em 3D e as correções do detector que ela mostrou (hospedeiros que se cruzam,
ponta plana diante de uma aresta, barra de canto assentada na dobra do estribo). Oráculos à mão.

Caso da janela (`estructo_ui.janelas.alavanca.dados_iniciais`, o de test_aplicacao_alavanca): P1 20 × 40 a 5 cm da
divisa, P2 30 × 30 a z = 4,00 m, sapata de divisa 1,40 × 2,60 (h 60, h0 25), viga 30 × 80, c = 5 cm, CA-50, ø16 no
topo (4) e no fundo (2), estribos ø8; sapata do P2 1,20 × 1,20 × 0,50 com ø10.
- xend = 0,05 + 0,20/2 + 4,00 + 0,30/2 = 4,30 m; eixo do P2 em x = 4,15 m.
- Topo (N1): eixo em z = 80 − 5 − 0,8 − 0,8 = 73,4 cm; largura útil 30 − 2·(5 + 0,8) − 1,6 = 16,8 → u = ±8,4 cm.
  Barra de canto na dobra do estribo (pino 3ø = 24 mm, NBR 6118:2023 9.4.6.1): D/2 = 12 mm > ø/2 = 8 mm, o centro
  fica a 12 − (12 − 8)/√2 = 9,1716 mm das faces internas, δ = 1,1716 mm para dentro: u = ±8,28284 cm e
  z = 73,28284 cm. Eixo das pernas em x = 5,8 e 424,2 cm.
  - modo SapataCalc: pernas de 70 cm, ponta em 73,28284 + 0,8 − 70 = 4,08284 cm;
  - D-383 (regras adotadas): apoio na malha das sapatas max(1,25 + 0,8; 1 + 1) = 2,05 cm; perna
    ⌊80 − 10 − 1,6 − 2,05⌋ = 66, ponta em 73,28284 + 0,8 − 66 = 8,08284 cm (o estribo de baixo, face de cima em
    5 + 2,05 + 0,8 = 7,85 cm).
- Estribo (N5): retângulo no plano x, eixo a 5 + 0,4 = 5,4 cm das faces: y = ±9,6 cm, z de 5,4 a 74,6 cm (modo
  SapataCalc, 1º em x = 5,4 cm); D-383: o ramo de baixo em 5,4 + 2,05 = 7,45 cm e o 1º estribo em x = 5,4 + 1,6 = 7,0.
- Fundo (N2), D-383: por dentro das pernas do topo com folga livre max(2; 1,6; 1,2 × 1,9) = 2,28 cm: começa em
  x = 5 + 1,6 + 2,28 = 8,88 cm, eixo da perna em 9,68 cm; eixo em z = 5 + 2,05 + 0,8 + 0,8 = 8,65 cm (canto: + δ).
- Principal da sapata de divisa (N6, ø12,5): 1ª em x = 5 + 0,625 = 5,625 cm, eixo em z = 5,625 cm, pernas em
  y = ±(250/2 − 0,625) = ±124,375 cm até z = 5 + 15 = 20 cm.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import alavanca_desenho as ad
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo_ui.janelas.alavanca import dados_iniciais, sapata2_inicial


def _caso(compativel_sapatacalc=False):
    d = dados_iniciais()
    d2 = sapata2_inicial(d)
    if compativel_sapatacalc:
        d, d2 = replace(d, compativel_sapatacalc=True), replace(d2, compativel_sapatacalc=True)
    return d, d2


def _por_id(barras):
    return {b.id: b for b in barras}


def test_barras_da_viga_e_da_sapata_de_divisa_no_lugar():
    d, d2 = _caso()
    barras, hosp, _c = co.barras_alavanca(d, d2)
    b = _por_id(barras)
    dl = 12.0 - 4.0 / math.sqrt(2.0) - 8.0                 # mm
    u, z = (8.4 - dl / 10) / 100, (73.4 - dl / 10) / 100
    assert [x for p in b["N1#1"].pontos for x in p] == pytest.approx(
        [0.058, -u, z + 0.008 - 0.66, 0.058, -u, z, 4.242, -u, z, 4.242, -u, z + 0.008 - 0.66])
    assert [x for p in b["N5#1"].pontos for x in p][:3] == pytest.approx([0.115, -0.096, 0.0745])   # D-550, opção A
    assert b["N5#1"].pontos[2][1:] == pytest.approx((0.096, 0.746)) and b["N5#1"].fechada
    assert b["N2#1"].pontos[1][0] == pytest.approx(0.0968) and b["N2#1"].pontos[1][2] == pytest.approx(
        0.0865 + dl / 1000)
    assert [x for p in b["N6#1"].pontos for x in p] == pytest.approx(
        [0.05625, -1.24375, 0.20, 0.05625, -1.24375, 0.05625, 0.05625, 1.24375, 0.05625, 0.05625, 1.24375, 0.20])
    assert [h.id for h in hosp] == ["VA1-P1", "VA1", "S2"]
    s2 = hosp[2]
    assert s2.origem[0] == pytest.approx(4.15)


def test_documento_da_alavanca_liga_pela_marca():
    d, d2 = _caso()
    doc = ad.novo(d, d2)
    c = co.do_documento(doc)
    assert c.origem == "alavanca" and not c.editavel
    n6 = [o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == 6]
    assert n6 and set(c.objetos_de(["N6#1"])) == set(n6)
    marcas = {b.marca for b in c.barras}
    assert {1, 2, 5, 6, 7} <= marcas and max(marcas) >= 8              # a sapata do P2 continua a numeração


def test_o_detector_acusa_os_conflitos_do_detalhe_do_sapatacalc():
    """D-383: o detalhe da alavanca como o SapataCalc o faz (modo SapataCalc) cruza barras nas pontas da viga e sobre
    as malhas das sapatas. O 3D mostra como é e o detector acusa:
    - as pernas do topo (N1) descem no mesmo plano dos ganchos do fundo (N2), da pele (N3), da costura (N4) e do 1º
      estribo (N5, em x = 5,4 cm, a 4 mm da perna em 5,8 cm);
    - a perna do topo (hv − 2c, contada da face de cima da barra, que está abaixo do estribo) chega a 4,08 cm do fundo
      nas barras de canto e a 4,2 cm nas do meio: C3 de 40,8 e 42 mm < 50;
    - o fundo da viga (N2) e os estribos (N5) na cota da principal da sapata de divisa (N6) e da malha da sapata do
      P2."""
    d, d2 = _caso(True)
    barras, hosp, contatos = co.barras_alavanca(d, d2)
    oco = oc.verificar(barras, hosp, contatos)
    c1 = {tuple(sorted(x.split("#")[0] for x in o.ids)) for o in oco if o.classe == "C1"}
    assert {("N1", "N2"), ("N1", "N3"), ("N1", "N4"), ("N1", "N5"), ("N2", "N6"), ("N5", "N6")} <= c1
    c3 = [o for o in oco if o.classe == "C3" and o.severidade == "grave"]
    assert {o.ids[0].split("#")[0] for o in c3} == {"N1"}
    # cantos: ponta em 4,08284 cm → 40,83 mm; as do meio, sem o δ: 73,4 + 0,8 − 70 = 4,2 cm → 42 mm
    assert sorted({round(o.distancia, 6) for o in c3}) == pytest.approx([0.0408284, 0.042], abs=1e-6)


def test_regras_adotadas_da_d383_limpam_o_detalhe():
    """Com as regras adotadas, sobram só: as pernas da malha em x da sapata do P2 que caem na largura da viga sobem
    pelo fundo dela (C1 N2 × N8, registrado na D-383) e a distribuição da sapata de divisa sob o fundo da viga com
    folga livre de 17,9 mm < 22,8 (C2, média). Nenhum C3."""
    d, d2 = _caso()
    barras, hosp, contatos = co.barras_alavanca(d, d2)
    oco = [o for o in oc.verificar(barras, hosp, contatos) if o.severidade != "leve"]
    assert {(o.classe, tuple(sorted(x.split("#")[0] for x in o.ids))) for o in oco} == {
        ("C1", ("N2", "N8")), ("C2", ("N2", "N7"))}


def test_barras_corridas_da_viga_sem_conflito_com_os_estribos():
    """No meio do vão (longe das pontas e das sapatas), topo e estribos só se tocam como projeto: nenhuma C1 entre
    N1 e N5 com x entre 1,5 e 3,5 m (a barra de canto assentada na dobra, sem o falso da corda)."""
    d, d2 = _caso()
    barras, _h, contatos = co.barras_alavanca(d, d2)
    meio = [o for o in oc.interpenetracoes(barras, contatos) if 1.5 < o.ponto[0] < 3.5]
    assert meio == []


# --- correções do detector -----------------------------------------------------------------------------------------
def test_fundo_comum_de_dois_hospedeiros_continua_externo():
    """Sapata A 1,0 × 1,0 × 0,6 e viga B de x 0,5 a 2,0, y 0,4 a 0,6, h 0,3, com o fundo no mesmo plano. Barra ø10
    ao longo de x em y = 0,5, eixo em z = 3 cm, de x = 0,6 a 0,9 (sob a junta): cobrimento no fundo 3 − 0,5 = 2,5 cm.
    Antes cada fundo furava o outro e a junta ficava sem face (nada acusado)."""
    a = hp.Prisma("A", ((0, 0), (1, 0), (1, 1), (0, 1)), 0.6, cobrimento=0.05)
    b = hp.Prisma("B", ((0.5, 0.4), (2.0, 0.4), (2.0, 0.6), (0.5, 0.6)), 0.3, cobrimento=0.05)
    barra = b3.Barra3D("F", ((0.6, 0.5, 0.03), (0.9, 0.5, 0.03)), bitola=10.0)
    graves = [o for o in oc.cobrimentos([barra], [a, b]) if o.severidade == "grave"]
    assert graves and all(o.distancia == pytest.approx(0.025) for o in graves)


def test_barra_no_plano_da_junta_nao_acusa_a_face_coberta():
    """Sapata de x 0 a 1,40 (h 0,25) e viga de x 0 a 3,0, y ±0,15, h 0,80. Ramo vertical ø8 no plano x = 1,40 (a face
    da sapata coberta pela viga), em y = 9,6 cm, de z = 5,4 a 74,6 cm: o cobrimento é o da face lateral da viga,
    15 − 9,6 − 0,4 = 5 cm, sem aviso (antes dava −4 mm na face da sapata)."""
    s = hp.Prisma("S", ((0, -1.0), (1.4, -1.0), (1.4, 1.0), (0, 1.0)), 0.25, cobrimento=0.05)
    v = hp.Prisma("V", ((0, -0.15), (3.0, -0.15), (3.0, 0.15), (0, 0.15)), 0.80, cobrimento=0.05)
    barra = b3.Barra3D("E", ((1.4, 0.096, 0.054), (1.4, 0.096, 0.746)), bitola=8.0)
    assert [o for o in oc.cobrimentos([barra], [s, v]) if o.severidade == "grave"] == []


def test_ponta_plana_diante_do_canto_reentrante():
    """Viga de x 0 a 4,30 (y ±0,15, h 0,80) sobre a sapata do P2 de x 3,55 a 4,75 (y ±0,60, h 0,50). Pele ø10 em
    y = 8,7 cm e z = 50,9 cm até x = 4,25: o mais perto é a aresta do canto (x = 4,30; z = 0,50). Da borda do disco da
    ponta (z = 50,4 cm) à aresta: √(5² + 0,4²) = 5,016 cm ≥ 5, sem aviso (a cápsula dava 45,7 mm)."""
    v = hp.Prisma("V", ((0, -0.15), (4.3, -0.15), (4.3, 0.15), (0, 0.15)), 0.80, cobrimento=0.05)
    s = hp.Prisma("S2", ((3.55, -0.6), (4.75, -0.6), (4.75, 0.6), (3.55, 0.6)), 0.50, cobrimento=0.05)
    barra = b3.Barra3D("P", ((1.0, 0.087, 0.509), (4.25, 0.087, 0.509)), bitola=10.0)
    assert [o for o in oc.cobrimentos([barra], [v, s]) if o.severidade == "grave"] == []
    curta = b3.Barra3D("P", ((1.0, 0.087, 0.507), (4.25, 0.087, 0.507)), bitola=10.0)
    # z = 50,7: borda do disco em 50,2 cm → √(5² + 0,2²) = 5,004 ≥ 5 ainda; com a ponta em x = 4,26 (4 cm do fim)
    # o canto fica a √(4² + 0,2²) = 4,005 cm < 5 → grave
    assert [o for o in oc.cobrimentos([curta], [v, s]) if o.severidade == "grave"] == []
    longa = b3.Barra3D("P", ((1.0, 0.087, 0.507), (4.26, 0.087, 0.507)), bitola=10.0)
    graves = [o for o in oc.cobrimentos([longa], [v, s]) if o.severidade == "grave"]
    assert graves and min(o.distancia for o in graves) == pytest.approx(0.04, abs=2e-4)


def test_barra_de_canto_assentada_na_dobra_do_estribo():
    """Estribo ø8 com o eixo em y = ±9,6 cm, z de 5,4 a 74,6 (pino 24 mm: centro do arco de baixo em (8,0; 7,0) cm,
    raio no eixo 16 mm) e uma ø16 ao longo de x assentada na dobra: centro a 16 − 12 = 4 mm do centro do arco, pela
    diagonal, (8,28284; 6,71716) cm. Eixos a 12 mm = (8 + 16)/2: encostada, sem C1 (a corda dava 11,5 mm). Com a barra
    1 mm mais para o canto, C1."""
    e = b3.Barra3D("E", ((0.5, -0.096, 0.054), (0.5, 0.096, 0.054), (0.5, 0.096, 0.746), (0.5, -0.096, 0.746)),
                   bitola=8.0, uso="estribo", fechada=True, papel="estribo")
    r = 0.004 / math.sqrt(2.0)
    ok = b3.Barra3D("L", ((0.0, 0.080 + r, 0.070 - r), (1.0, 0.080 + r, 0.070 - r)), bitola=16.0)
    assert oc.interpenetracoes([e, ok]) == []
    k = 0.001 / math.sqrt(2.0)
    mal = b3.Barra3D("L", ((0.0, 0.080 + r + k, 0.070 - r - k), (1.0, 0.080 + r + k, 0.070 - r - k)), bitola=16.0)
    assert [o.classe for o in oc.interpenetracoes([e, mal])] == ["C1"]


def test_sem_no_viga_pilar_nas_fundacoes():
    """As sapatas e a viga alavanca são extrudadas na vertical, mas não são pilares: o nó viga–pilar (negativos de
    duas vigas que se cruzam dentro de um pilar) não se aplica a elas."""
    d, d2 = _caso()
    barras, hosp, _c = co.barras_alavanca(d, d2)
    assert {h.papel for h in hosp} == {"fundacao", "viga"}
    assert oc.nos_viga_pilar(barras, hosp) == []
