"""Lajes treliçada e nervurada no 3D (frente «Detalhe de armadura em 3D», P.4e3d2d, 24/11/2026): vigotas (treliça e
adicional) com a base pré-moldada, barras por nervura, negativos (sem dobra no vão) e tela da capa, com a capa, as
nervuras trapezoidais e os enchimentos (D-553). Oráculos à mão no próprio teste."""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc

from test_fatia_laje_nervurada import caso as caso_nervurada
from test_grelha_trelicada_s5a import _caso as caso_trelicada

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "pp_trelicada_pela_area_antes_d2331",
                                     "mesa_larga_antes_d2418_modulo")   # D-2331: oráculo com o PP pela área


def _plano(pontos):
    return [c for p in pontos for c in p]


def _achados(c):
    occ = [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"]
    return {(o.classe, tuple(sorted(i.split("#")[0].split(".")[-1] if "." in i.split("#")[0]
                                    else i.split("#")[0].split("-")[0] for i in o.ids))) for o in occ}


@pytest.fixture(scope="module")
def trelicada():
    proj, ed, _cob, _laje = caso_trelicada()
    # o teste é da geometria 3D da adicional: com o banzo contado como CA-50 (D-446, como quando o oráculo foi escrito)
    # a L1 pede 1 ø5; com o CA-60 (D-1394) a treliça basta e não haveria adicional para conferir
    from estructo.lajes import trelicada as tl
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(tl, "FYK_BANZO", 500.0)
        docs, _av = ld.documentos(proj, ed)
    montagem = next(d for d in docs if d.aplicacao.get("formato") == "montagem")
    negativa = next(d for d in docs if d.aplicacao.get("face") == "superior")
    return co.do_documento(montagem), co.do_documento(negativa)


@pytest.fixture(scope="module")
def nervurada():
    from estructo.modelo import Criterio
    r = caso_nervurada()
    # D-1056: oráculo escrito antes da mesa da capa (vigas retangulares ao lado da nervurada)
    r[0].criterios.append(Criterio("portico_mesa_capa_nervurada", 0.0, "edifício", r[1].id))
    r[0].criterios.append(Criterio("grelha_mesa_capa_nervurada", 0.0, "edifício", r[1].id))     # D-1557: o da grelha
    # D-2307: oráculo escrito com o limite de capa de antes (0,08): a capa de 5 cm deixava a viga retangular
    r[0].criterios.append(Criterio("portico_mesa_capa_minima", 0.08, "edifício", r[1].id))
    # D-1079: oráculo escrito com as linhas da grelha no intereixo até a face (antes da faixa de borda única)
    r[0].criterios.append(Criterio("grelha_nervurada_faixa_borda", 0.0, "edifício", r[1].id))
    # D-2640: oráculo escrito com a nervura junto da viga em T, com as barras no eixo dela
    r[0].criterios.append(Criterio("lajes_nervurada_borda_retangular", False, "edifício", r[1].id))
    docs, _av = ld.documentos(r[0], r[1])
    pos = next(d for d in docs if d.aplicacao.get("face") == "inferior")
    neg = next(d for d in docs if d.aplicacao.get("face") == "superior")
    return co.do_documento(pos), co.do_documento(neg)


def test_vigota_trelicada_a_mao(trelicada):
    """L1 3,00 × 2,40, h = 16 (capa 4 + enchimento 12), c = 2,5, vigas 20 × 50; vigotas em x, VT1A: 5 vigotas em
    y = 0,21 a 1,89 (intereixo 42), LapE = LapD = 10, Liv = 280 → de x = 0,10 − 0,10 = 0 a 3,00; TR12645 (H = 12,
    ø6 em cima, ø4,2 nas diagonais, 2 ø5 embaixo), adicional 1 ø5 (dobras de 10ø = 5 cm). Banzos inferiores no
    cobrimento de fábrica da vigota, 1,5 cm (critério `lajes_trelicada_cobrimento_vigota`; decisão do Eng. Rodrigo,
    24/11/2026, D-553 item 1: só no 3D, o cálculo segue com c = 2,5). À mão (cm):
    - banzos inferiores a ±4 do eixo, eixo em −16 + 1,5 + 0,25 = −14,25;
    - banzo superior no eixo: −14,25 − 0,25 + 12 − 0,3 = −2,8 (topo a 2,5 do topo da laje);
    - diagonal: embaixo por dentro do banzo, 4 − (0,5 + 0,42)/2 = 3,54 do eixo; em cima a 0,21 do eixo, abaixo do
      banzo superior √(0,51² − 0,21²) = 0,46476 → −3,26476; nós a cada 10 cm: 300/10 + 1 = 31 pontos;
    - adicional ø5 no eixo, na altura dos banzos (−14,25), de 0,25 a 299,75 (eixo das dobras), dobra de 5 − 0,5 = 4,5
      → topo em −9,75."""
    pos, _neg = trelicada
    b = {x.id.split("#")[0]: x for x in pos.barras}
    assert len([k for k in b if k.endswith(".BS")]) == 5
    assert _plano(b["VT1A.1.BI1"].pontos) == pytest.approx([0, 0.17, -0.1425, 3.0, 0.17, -0.1425], abs=1e-9)
    assert _plano(b["VT1A.1.BI2"].pontos) == pytest.approx([0, 0.25, -0.1425, 3.0, 0.25, -0.1425], abs=1e-9)
    assert _plano(b["VT1A.1.BS"].pontos) == pytest.approx([0, 0.21, -0.028, 3.0, 0.21, -0.028], abs=1e-9)
    d1 = b["VT1A.1.D1"]
    assert len(d1.pontos) == 31 and d1.bitola == 4.2
    z_c = -0.028 - math.sqrt(0.0051 ** 2 - 0.0021 ** 2)
    assert _plano(d1.pontos[:2]) == pytest.approx([0, 0.21 - 0.0354, -0.1425, 0.1, 0.21 - 0.0021, z_c], abs=1e-9)
    assert d1.pontos[-1][0] == pytest.approx(3.0)
    assert _plano(b["VT1A.1.AD1"].pontos) == pytest.approx(
        [0.0025, 0.21, -0.0975, 0.0025, 0.21, -0.1425, 2.9975, 0.21, -0.1425, 2.9975, 0.21, -0.0975], abs=1e-9)


def test_trelicada_mostra_os_achados(trelicada):
    """O 3D acusa, sem esconder (D-553). Positiva sem conflito: os banzos inferiores ficam na base pré-moldada com o
    cobrimento de fábrica (1,5 cm) e o banzo superior a 16 − 1,5 − 12 = 2,5 cm do topo. Negativa: com o padrão do
    escritório na capa (prancha 016, D-961) o negativo passa a ø6,3 C/20. Antes (D-553 item 10) a tela ia por cima
    do negativo: 2,5 − 0,63 − 2 × 0,34 = 1,19 cm < 1,3 (C3 na tela). Agora (D-961) a tela apoia nos banzos e o
    negativo, paralelo às vigotas, deita nos fios de baixo dela, entre os de cima: negativo com 2,5 − 0,34 − 0,63 =
    1,53 cm ≥ 1,5 e tela com 2,5 − 2 × 0,34 = 1,82 cm ≥ 1,3 em cima (critérios `lajes_cobrimento_aceito_3d` = 1,5 cm
    e `lajes_tela_cobrimento_aceito_3d` = 1,3 cm, aceitos porque na laje sempre há revestimento por cima): sem C3. O
    espaço livre mínimo (C2) não vale entre as armaduras da laje (D-553 item 11): o negativo e a tela paralelos ao
    banzo superior, a menos de 2,3 cm dele, não geram aviso."""
    pos, neg = trelicada
    assert _achados(pos) == set()
    assert _achados(neg) == set()
    assert all(b.sem_c2 for b in neg.barras)
    assert [o for o in oc.espacamentos(neg.barras, neg.contatos)] == []
    sem = [replace(b, sem_c2=False) for b in neg.barras]
    assert {o.classe for o in oc.espacamentos(sem, neg.contatos)} == {"C2"}
    n1 = next(b for b in neg.barras if b.id == "N1#1")
    assert n1.bitola == 6.3
    assert -(n1.pontos[1][2] + 0.00315) == pytest.approx(0.0153)
    tela = [b for b in neg.barras if b.id.startswith("TELA")]
    assert -max(b.pontos[0][2] + 0.0017 for b in tela) == pytest.approx(0.0182)
    assert {b.cobrimento_aceito for b in tela} == {0.013} and n1.cobrimento_aceito == 0.015


def test_tela_da_trelicada_apoiada_nos_banzos(trelicada):
    """D-961 (28/11/2026): Q61 (ø3,4 a 15 cm) apoiada nos banzos superiores (topo em −2,5): fios de baixo em y (cruzam
    as vigotas) em −2,5 + 0,17 = −2,33, os de cima encostados neles, −1,99; de face a face das vigas (0,10 a 2,30 em
    y; 0,10 a 2,90 em x), o primeiro a 7,5 cm da face: ⌊2,80/0,15⌋ = 18 fios em y e ⌊2,20/0,15⌋ = 14 em x. O
    negativo ø6,3 em x (paralelo às vigotas) deita nos fios de baixo: −2,5 + 0,34 + 0,315 = −1,845; em y = 0,20 ele
    fica a 2,5 cm do fio de cima em 0,175 (mais que (0,63 + 0,34)/2 = 0,485 cm): não se desloca."""
    _pos, neg = trelicada
    t = [b for b in neg.barras if b.id.startswith("TELA")]
    ty = [b for b in t if "-y#" in b.id]
    tx = [b for b in t if "-x#" in b.id]
    assert (len(ty), len(tx)) == (18, 14)
    assert _plano(ty[0].pontos) == pytest.approx([0.175, 0.10, -0.0233, 0.175, 2.30, -0.0233], abs=1e-9)
    assert tx[0].pontos[0][2] == pytest.approx(-0.0199)
    n1 = next(b for b in neg.barras if b.id == "N1#1")
    assert n1.pontos[1][2] == pytest.approx(-0.01845)
    assert n1.pontos[1][1] == pytest.approx(0.20)
    assert frozenset((n1.id, ty[0].id)) in neg.contatos


def test_negativo_sobre_fio_de_cima_da_tela_se_desloca_de_lado():
    """D-961: negativo ø6,3 em x sobre um fio de cima da tela (ø3,4 em x, y = 0,175): a 1 mm do fio ele se desloca
    para encostar, (0,63 + 0,34)/2 = 0,485 cm entre eixos, para o lado em que estava: y = 0,175 + 0,00485 = 0,17985;
    o de baixo (ø3,4 em y) fica com o topo em −2,5 + 0,34 = −2,16 e o negativo em −2,16 + 0,315 = −1,845. O negativo
    que cruza as vigotas (em y) não muda."""
    from estructo.colisao import barra3d as b3
    tela = [b3.Barra3D("TELA-L-y#1", ((0.5, 0.1, -0.0233), (0.5, 2.3, -0.0233)), bitola=3.4),
            b3.Barra3D("TELA-L-x#1", ((0.1, 0.175, -0.0199), (2.9, 0.175, -0.0199)), bitola=3.4)]
    n = b3.Barra3D("N1#1", ((0.0, 0.176, -0.16), (0.0, 0.176, -0.02165), (0.8, 0.176, -0.02165)), bitola=6.3)
    m = b3.Barra3D("N2#1", ((1.0, 0.0, -0.02165), (1.0, 0.8, -0.02165)), bitola=6.3)
    novos, cont = co._negativos_na_tela([n, m], tela, "x")
    assert _plano(novos[0].pontos) == pytest.approx(
        [0.0, 0.17985, -0.16 + 0.0032, 0.0, 0.17985, -0.01845, 0.8, 0.17985, -0.01845], abs=1e-9)
    assert novos[1] is m
    assert cont == {frozenset(("N1#1", "TELA-L-x#1")), frozenset(("N1#1", "TELA-L-y#1"))}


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


def test_nervurada_positiva_e_negativa_sem_conflito(nervurada):
    """Positiva sem conflito grave. Negativa: sem a dobra no vão (Eng. Rodrigo, 24/11/2026, D-553 item 2) o negativo
    não desce mais na cubeta (era C5) nem cruza o da outra direção nos cantos (era C1). A tela de mesa (Q61) fica
    logo abaixo dos negativos, encostada: sem conflito com eles."""
    pos, neg = nervurada
    assert _achados(pos) == set()
    assert _achados(neg) == set()


def test_negativo_sem_dobra_no_vao_na_nervurada():
    """Pedido do Eng. Rodrigo (24/11/2026, D-553 item 2): na treliçada e na nervurada o negativo só dobra na viga; a
    ponta dentro da laje fica reta. Duas nervuradas 6,00 × 5,00 lado a lado, h = 26, c = 2,5, vigas 20 × 50. À mão:
    - borda (x0): dobra na viga máx(h − 2c = 21; 15) = 21; reta da face de fora da viga − 3 (x = −0,07) até
      0,10 + 0,15 × 5,00 = 0,85: 92; C = 21 + 92 = 113 → submúltiplo de 1200 ≥ 113: 120 → reta 99; [21, 99, 0]
      (com a dobra de 21 no vão seriam 134 → 150, reta 108);
    - continuidade (x = 6,00): reta de 6 − 0,10 − 0,25 × 5,00 = 4,65 a 7,35: 270 → 300 (1200/4), os 30 a mais
      divididos: de 4,50 a 7,50; [0, 300, 0]."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso_nervurada(lajes=2)
    l1 = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    borda = next(p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA and p.direcao == "x")
    cont = next(p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE)
    assert borda.trechos == [21, 99, 0] and cont.trechos == [0, 300, 0]
    assert _plano(cont.faixas[0].eixo) == pytest.approx([4.5, 2.5, 7.5, 2.5], abs=1e-9)


def test_base_pre_moldada_da_vigota(trelicada):
    """Pedido do Eng. Rodrigo (24/11/2026): a base pré-moldada da vigota (sapata) no 3D. Largura = intereixo − largura
    de baixo do bloco (D-96): 42 − 30 = 12 cm nesta fôrma de teste (13 no bloco do escritório, 49 − 36); altura do
    critério `lajes_enchimento_altura_vigota`, 3 cm; de x = 0 a 3,00, embaixo (z de −16 a −13). A nervura moldada no
    local começa no topo dela, com a largura do trapézio ali: 12 − (12 − 9)·3/12 = 11,25 cm."""
    pos, _neg = trelicada
    bases = [h for h in pos.hospedeiros if "-vigota-" in h.id]
    assert len(bases) == 5 and all(h.papel == oc.PRE_MOLDADO for h in bases)
    b = bases[0]
    assert _plano(sorted(b.contorno)) == pytest.approx(
        _plano(sorted(((-0.06, -0.16), (0.06, -0.16), (0.06, -0.13), (-0.06, -0.13)))), abs=1e-9)
    assert (b.comprimento, b.origem) == (pytest.approx(3.0), pytest.approx((0.0, 0.21, 0.0)))
    n = next(h for h in pos.hospedeiros if h.id.endswith("nervura-1"))
    assert sorted(n.contorno)[0] == pytest.approx((-0.05625, -0.13))
