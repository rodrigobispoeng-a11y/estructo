"""Lajes treliçada e nervurada no 3D (frente «Detalhe de armadura em 3D», P.4e3d2d, 24/11/2026): vigotas (treliça e
adicional), barras por nervura, negativos e tela da capa, com a capa, as nervuras trapezoidais e os enchimentos
(D-553). Oráculos à mão no próprio teste."""
import math

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc

from test_fatia_laje_nervurada import caso as caso_nervurada
from test_grelha_trelicada_s5a import _caso as caso_trelicada


def _plano(pontos):
    return [c for p in pontos for c in p]


def _achados(c):
    occ = [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"]
    return {(o.classe, tuple(sorted(i.split("#")[0].split(".")[-1] if "." in i.split("#")[0]
                                    else i.split("#")[0].split("-")[0] for i in o.ids))) for o in occ}


@pytest.fixture(scope="module")
def trelicada():
    proj, ed, _cob, _laje = caso_trelicada()
    docs, _av = ld.documentos(proj, ed)
    montagem = next(d for d in docs if d.aplicacao.get("formato") == "montagem")
    negativa = next(d for d in docs if d.aplicacao.get("face") == "superior")
    return co.do_documento(montagem), co.do_documento(negativa)


@pytest.fixture(scope="module")
def nervurada():
    r = caso_nervurada()
    docs, _av = ld.documentos(r[0], r[1])
    pos = next(d for d in docs if d.aplicacao.get("face") == "inferior")
    neg = next(d for d in docs if d.aplicacao.get("face") == "superior")
    return co.do_documento(pos), co.do_documento(neg)


def test_vigota_trelicada_a_mao(trelicada):
    """L1 3,00 × 2,40, h = 16 (capa 4 + enchimento 12), c = 2,5, vigas 20 × 50; vigotas em x, VT1A: 5 vigotas em
    y = 0,21 a 1,89 (intereixo 42), LapE = LapD = 10, Liv = 280 → de x = 0,10 − 0,10 = 0 a 3,00; TR12645 (H = 12,
    ø6 em cima, ø4,2 nas diagonais, 2 ø5 embaixo), adicional 1 ø5 (dobras de 10ø = 5 cm). À mão (cm):
    - banzos inferiores a ±4 do eixo, eixo em −16 + 2,5 + 0,25 = −13,25;
    - banzo superior no eixo: −13,25 − 0,25 + 12 − 0,3 = −1,8;
    - diagonal: embaixo por dentro do banzo, 4 − (0,5 + 0,42)/2 = 3,54 do eixo; em cima a 0,21 do eixo, abaixo do
      banzo superior √(0,51² − 0,21²) = 0,46476 → −2,26476; nós a cada 10 cm: 300/10 + 1 = 31 pontos;
    - adicional ø5 no eixo, na altura dos banzos (−13,25), de 0,25 a 299,75 (eixo das dobras), dobra de 5 − 0,5 = 4,5
      → topo em −8,75."""
    pos, _neg = trelicada
    b = {x.id.split("#")[0]: x for x in pos.barras}
    assert len([k for k in b if k.endswith(".BS")]) == 5
    assert _plano(b["VT1A.1.BI1"].pontos) == pytest.approx([0, 0.17, -0.1325, 3.0, 0.17, -0.1325], abs=1e-9)
    assert _plano(b["VT1A.1.BI2"].pontos) == pytest.approx([0, 0.25, -0.1325, 3.0, 0.25, -0.1325], abs=1e-9)
    assert _plano(b["VT1A.1.BS"].pontos) == pytest.approx([0, 0.21, -0.018, 3.0, 0.21, -0.018], abs=1e-9)
    d1 = b["VT1A.1.D1"]
    assert len(d1.pontos) == 31 and d1.bitola == 4.2
    z_c = -0.018 - math.sqrt(0.0051 ** 2 - 0.0021 ** 2)
    assert _plano(d1.pontos[:2]) == pytest.approx([0, 0.21 - 0.0354, -0.1325, 0.1, 0.21 - 0.0021, z_c], abs=1e-9)
    assert d1.pontos[-1][0] == pytest.approx(3.0)
    assert _plano(b["VT1A.1.AD1"].pontos) == pytest.approx(
        [0.0025, 0.21, -0.0875, 0.0025, 0.21, -0.1325, 2.9975, 0.21, -0.1325, 2.9975, 0.21, -0.0875], abs=1e-9)


def test_trelicada_mostra_os_achados(trelicada):
    """O 3D acusa, sem esconder (D-553): com o banzo inferior no cobrimento da laje (2,5 cm, o d do cálculo), a TR12 no
    enchimento de 12 cm deixa o banzo superior a 16 − 2,5 − 12 = 1,5 cm do topo (C3, cobrimento 15 mm < 25 mm), e a
    tela Q61 apoiada nele também (C3); a dobra do negativo no vão desce no EPS (C5) e cruza uma diagonal (C1). As
    diagonais passam: a dobra do nó de cima (pino mínimo do ø4,2, raio no eixo 3ø = 1,26 cm, desvio de ~98°) desce o
    topo delas ~0,66 cm abaixo do vértice, a ~2,7 cm do topo."""
    pos, neg = trelicada
    assert _achados(pos) == {("C3", ("BS", "L1"))}
    a = _achados(neg)
    assert {("C3", ("L1", "TELA")), ("C5", ("N1",)), ("C1", ("D1", "N1"))} <= a
    bs = next(o for o in oc.verificar(pos.barras, pos.hospedeiros, pos.contatos)
              if o.classe == "C3" and ".BS#" in o.ids[0])
    assert bs.distancia == pytest.approx(0.015, abs=1e-6)


def test_tela_da_trelicada_apoiada_nos_banzos(trelicada):
    """Q61 (ø3,4 a 15 cm): fios de baixo em y (cruzam as vigotas) sobre o banzo superior, −1,8 + 0,3 + 0,17 = −1,33;
    os de cima encostados neles, −0,99; de face a face das vigas (0,10 a 2,30 em y; 0,10 a 2,90 em x), o primeiro a
    7,5 cm da face: ⌊2,80/0,15⌋ = 18 fios em y e ⌊2,20/0,15⌋ = 14 em x."""
    _pos, neg = trelicada
    t = [b for b in neg.barras if b.id.startswith("TELA")]
    ty = [b for b in t if "-y#" in b.id]
    tx = [b for b in t if "-x#" in b.id]
    assert (len(ty), len(tx)) == (18, 14)
    assert _plano(ty[0].pontos) == pytest.approx([0.175, 0.10, -0.0133, 0.175, 2.30, -0.0133], abs=1e-9)
    assert tx[0].pontos[0][2] == pytest.approx(-0.0099)


def test_nervurada_duas_barras_por_nervura_a_mao(nervurada):
    """ATEX 61/21, capa 5 (h = 26), c = 2,5, 6,00 × 5,00, vigas 20 × 50. N1: 2 ø8 por nervura (10 nervuras em y, a
    primeira em x = 0,255). 18.3.2.2: ah = máx(2; 0,8; 1,2·1,9 = 2,28) = 2,28 cm; 2·0,8 + 2,28 = 3,88 ≤ 9 − 5 = 4: lado
    a lado, eixos a ±(0,8 + 2,28)/2 = ±1,54 cm: x = 0,2396 e 0,2704. Embaixo (direção principal, o menor vão):
    z = −26 + 2,5 + 0,4 = −23,1; ponta em y = −0,07 (face de fora da viga − 3), eixo da dobra 0,4 para dentro
    (−0,066); dobra até o cobrimento de cima: −2,5 − 0,4 = −2,9."""
    pos, _neg = nervurada
    n1 = [b for b in pos.barras if b.marca == 1]
    assert len(n1) == 20
    assert _plano(n1[0].pontos) == pytest.approx(
        [0.2396, -0.066, -0.029, 0.2396, -0.066, -0.231, 0.2396, 5.066, -0.231, 0.2396, 5.066, -0.029], abs=1e-9)
    assert n1[1].pontos[0][0] == pytest.approx(0.2704)


def test_nervurada_positiva_sem_conflito_e_negativa_com_os_achados(nervurada):
    """Positiva sem conflito grave. Negativa (D-553): a dobra do negativo no vão desce 15 cm dentro da cubeta (C5) e,
    nos cantos, a dobra de um negativo cruza o de outra direção (C1). A tela de mesa (Q61) fica logo abaixo dos
    negativos, encostada: sem conflito com eles."""
    pos, neg = nervurada
    assert _achados(pos) == set()
    assert _achados(neg) == {("C5", ("N1",)), ("C1", ("N1", "N1"))}
