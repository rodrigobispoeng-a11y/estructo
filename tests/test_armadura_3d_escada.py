"""Escada lisa no 3D (frente «Detalhe de armadura em 3D», P.4e3d2e, fatia 5a, 24/11/2026): a armação da rotina de
escadas do Eng. Rodrigo (D-541) colocada em 3D, com o lance e os apoios do corte A-A (D-554). Oráculos à mão no próprio
teste, na escada E1 do edifício-modelo (as contas da armação estão em `test_escada_rotina_d541.py`)."""
import math

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc


def _plano(pontos):
    return [c for p in pontos for c in p]


@pytest.fixture(scope="module")
def e1():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    pav.escadas[0].espessura = 0.12
    from estructo.aplicacoes import escada_lisa as el      # o arranjo de partida (ø8 C/15) dos oráculos à mão
    return co.do_documento(ea.novo(ea.dados_da_escada(e, pav, pav.escadas[0], el.ParametrosEscada())))


def test_principal_e_negativa_a_mao(e1):
    """E1: b = 1,20, h = 0,12, c = 0,025; N1 e N3 ø8, 9 barras cada (1 + ⌈115/15⌉). Eixo x = s do corte A-A, y na
    largura, z do perfil. À mão:
    - N1 de y = c + ø/2 = 0,029 a 1,20 − 0,029 = 1,171, os pontos da rotina, com o pé numa ÚNICA dobra PARA BAIXO
      dentro da V6, sem o trecho horizontal (pedidos do Eng. Rodrigo de 29/11/2026): inclinada até xa = −0,071,
      z = −0,071 × 18/28 − 0,091 × √(1 + (18/28)²) = −0,1538244, gancho hk = 0,07 abaixo: (−0,071; −0,2238244),
      (−0,071; −0,1538244), (4,546; 2,814247) e gancho para baixo (4,546; 2,744247);
    - N3 (negativa do pé): as pernas das pontas caem no mesmo s da N1 (xa = −0,071); cada N3 fica ao lado da N1 da
      mesma posição, (8 + 8)/2 + 1 (folga da corda das dobras) = 9 mm: y = 0,029 + 0,009 = 0,038; a última pelo
      outro lado, 1,171 − 0,009 = 1,162."""
    b = {x.id: x for x in e1.barras}
    assert len([k for k in b if k.startswith("N1#")]) == 9 and len([k for k in b if k.startswith("N3#")]) == 9
    esperado = [(-0.071, -0.2238244), (-0.071, -0.1538244), (4.546, 2.814247), (4.546, 2.744247)]
    assert _plano(b["N1#1"].pontos) == pytest.approx(_plano([(s, 0.029, z) for s, z in esperado]), abs=1e-6)
    assert b["N1#9"].pontos[0][1] == pytest.approx(1.171)
    assert b["N3#1"].pontos[0] == pytest.approx((-0.071, 0.038, -0.099), abs=1e-9)
    assert b["N3#9"].pontos[0][1] == pytest.approx(1.162)


def test_distribuicao_apoiada_na_principal_a_mao(e1):
    """N2 ø6,3: 26 barras na linha do eixo da N1 de s = 0 à face da V7 (4,425), a meio passo das pontas:
    s = 0,5 × 4,425/26 = 0,0850962, z = s·tg α − (h − a)·u = 0,0850962 × 0,642857 − 0,091 × 1,188808 = −0,0534774;
    centro a (8 + 6,3)/2 = 7,15 mm na normal (−sen α; cos α) = (−0,540758; 0,841178): (0,0812297; −0,0474625);
    de fora a fora 1,15 (y de 0,02815 a 1,17185 no eixo); ganchos de 5 cm para cima: perna no eixo 5 − 0,63 = 4,37 →
    (0,0812297 − 0,0236311; −0,0474625 + 0,0367595) = (0,0575986; −0,0107030)."""
    n2 = [x for x in e1.barras if x.marca == 2]
    assert len(n2) == 26
    p = n2[0].pontos
    assert _plano(p) == pytest.approx([0.0575986, 0.02815, -0.0107030, 0.0812297, 0.02815, -0.0474625,
                                       0.0812297, 1.17185, -0.0474625, 0.0575986, 1.17185, -0.0107030], abs=2e-6)
    tg = 18 / 28
    assert math.dist(p[1], p[0]) == pytest.approx(0.0437, abs=1e-9)
    assert (p[1][2] - p[0][2]) / (p[0][0] - p[1][0]) == pytest.approx(1 / tg, rel=1e-6)    # perna na normal


def test_lance_e_apoios_numa_peca_sem_conflito(e1):
    """O lance e os apoios (V6, L4 no pé; V7, L5 no topo) numa peça só, como no corte do detalhe; a armação da rotina
    sem conflito grave (o gancho da N1 no pé desce dentro da V6 desde 29/11/2026; D-554 item 4)."""
    assert [h.id for h in e1.hospedeiros] == ["E1"]
    assert [o for o in oc.verificar(e1.barras, e1.hospedeiros, e1.contatos) if o.severidade != "leve"] == []


# --- P.4e3d2e2: plissada, espinha de peixe e balanço (casos da rotina em test_escada_plissada_d542 e _viga_d543) ----
def _col(cs, tipo=None, **extra):
    import dataclasses
    import test_escada_plissada_d542 as tp
    esc, ap, par, c = tp._caso(cs)
    if tipo:
        esc = dataclasses.replace(esc, tipo=tipo, espessura=0.08, **extra)
    return co.do_documento(ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0)))


@pytest.fixture(scope="module")
def plissada():
    return _col({})


def test_plissada_a_mao(plissada):
    """Caso padrão da rotina (p 30, e 17,5, h 12, b 115, c 2,5, Ø8 em tudo; laje de piso no pé, patamar com viga no
    topo). Seis famílias no corte (N1, N2 pontas de baixo; N3 estribo de espelho; N4 de piso; N5, N6 pontas de cima),
    ao lado umas das outras: desvios 0, 9, …, 45 mm, centrados: −22,5; −13,5; −4,5; 4,5; 13,5; 22,5 mm. Posições de
    c + ø/2 + 22,5 = 0,0515 a 1,15 − 0,029 − 0,0225 = 1,0985, 8 na largura:
    - N3 (estribo do 2º espelho, geo["er"][0]) em y = 0,0515 − 0,0045 = 0,047; a última, 1,0985 − 0,0045 = 1,094;
    - N7 (transversal da 1ª dobra, quadrado (0,025; 0,08)–(0,095; 0,15), canto 0) a (8 + 8)/2 = 8 mm dos dois lados:
      (0,033; 0,088), de c + ø/2 = 0,029 a 1,121;
    - N8 (patamar de cima): s = (8·30 + 9,5)/100 + 0,15 = 2,645; z = yt = 9·0,175 − 0,025 = 1,55 menos 8 mm = 1,542 e
      yb = 1,575 − 0,12 + 0,025 = 1,48 mais 8 mm = 1,488. Sem conflito."""
    b = {x.id: x for x in plissada.barras}
    assert _plano(b["N3#1"].pontos) == pytest.approx(_plano([(0.325, 0.047, 0.08), (0.395, 0.047, 0.08),
                                                              (0.395, 0.047, 0.325), (0.325, 0.047, 0.325)]), abs=1e-9)
    assert b["N3#1"].fechada and b["N3#8"].pontos[0][1] == pytest.approx(1.094)
    assert len([k for k in b if k.startswith("N3#")]) == 64 and len([k for k in b if k.startswith("N7#")]) == 54
    assert _plano(b["N7#1"].pontos) == pytest.approx([0.033, 0.029, 0.088, 0.033, 1.121, 0.088], abs=2e-6)
    assert _plano(b["N8#1"].pontos) == pytest.approx([2.645, 0.029, 1.542, 2.645, 1.121, 1.542], abs=2e-6)
    assert _plano(b["N8#2"].pontos) == pytest.approx([2.645, 0.029, 1.488, 2.645, 1.121, 1.488], abs=2e-6)
    assert oc.verificar(plissada.barras, plissada.hospedeiros, plissada.contatos) == []


@pytest.fixture(scope="module")
def espinha():
    return _col({"ai": 0, "as": 0}, "Espinha de peixe")


def test_espinha_a_mao(espinha):
    """Espinha (placa 8 cm, viga 20 × 40, patamares com viga): tg α = 17,5/30, 1/cos α = 1,157767, topo da viga no pé
    δ = −0,08 (sem espelho).
    - estribo ø6,3 por fora das barras: eixo a c − ø/2 − 0,5 mm (flecha das cordas) = 21,35 mm das faces; lados
      0,2 − 2·0,02135 = 0,1573 e 0,4 − 0,0427 = 0,3573; em TODA a viga (Eng. Rodrigo, 26/11/2026, D-575), em três
      trechos (sen α = 0,503871, cos α = 0,863779, sen α·h_v = 0,201548, c·cos α = 0,021594; quebras do fundo
      xi = 0,245283 e xs = 2,945283, do topo (0 + 0,08)/tg = 0,137143 e (1,575 + 0,08)/tg = 2,837143; busca a 1 mm):
      · patamar de baixo, verticais: da face da V1 + c (−0,975) até mín(xi; 0,137143) − c = 0,112143 → 0,112;
        1 + ⌈108,7/15⌉ = 9;
      · lance, perpendiculares: base ≥ xi + c·cos α = 0,266877 e topo s − 0,201548 ≥ 0,137143 + 0,021594 → s ≥
        0,360285 → 0,361; base ≤ xs − 0,021594 = 2,923689 → 2,923; ℓ = 2,562·u = 2,9661 → 1 + ⌈19,77⌉ = 21;
      · patamar de cima, verticais: de máx(xs; 2,837143) + c = 2,970283 → 2,971 até a face da V2 − c (3,375);
        1 + ⌈40,4/15⌉ = 4; total 34 (eram 20, só no lance);
    - negativa do degrau 1 (k = 0, k_meio = 4): z = (4 + 1)·0,175 − 0,029 − 4·0,175 = 0,146, gancho de 8 − 5 = 3 cm,
      y = ±(0,575 − 0,025) = ±0,55; 3 por degrau em s = 0,029; 0,15; 0,271;
    - distribuição embaixo, encostada: y = −0,55 + (8 + 6,3)/2 mm = −0,54285, z = 0,146 − 0,00715 = 0,13885, de s =
      0,025 a 0,275; 5 por degrau, 40.
    Sem achado: o gancho do reforço, que ficava a 1,3 cm da face (C3), agora termina na altura da perna da principal
    (D-554 item 7, decidido pelo Eng. Rodrigo em 27/11/2026)."""
    import math as m
    b = {x.id: x for x in espinha.barras}
    tg, u = 17.5 / 30, m.sqrt(1 + (17.5 / 30) ** 2)
    ns = sorted((k for k in b if k.startswith("N6#")), key=lambda k: int(k.split("#")[1]))
    assert len(ns) == 34
    v0, v8, i0, i20, s0, s3 = (b[ns[k]].pontos for k in (0, 8, 9, 29, 30, 33))
    assert [v0[0][0], v8[0][0], s0[0][0], s3[0][0]] == pytest.approx([-0.975, 0.112, 2.971, 3.375], abs=1e-6)
    assert v0[0][2] == pytest.approx(-0.4 + 0.02135, abs=1e-9) and v0[3][2] == pytest.approx(-0.02135, abs=1e-9)
    assert v0[0][0] == v0[3][0]                                        # vertical no patamar
    e = i0
    assert m.dist(e[0], e[1]) == pytest.approx(0.1573, abs=1e-9) and m.dist(e[0], e[3]) == pytest.approx(0.3573, abs=1e-9)
    assert (e[3][2] - e[0][2]) / (e[0][0] - e[3][0]) == pytest.approx(1 / tg, rel=1e-9)
    assert (e[0][2] - (-0.08 + e[0][0] * tg - 0.4 * u)) / u == pytest.approx(0.02135, abs=1e-9)
    # a base (no fundo) volta ao eixo pela perpendicular: 0,361 e 2,923
    assert [i0[0][0] + 0.02135 * m.sin(m.atan(tg)), i20[0][0] + 0.02135 * m.sin(m.atan(tg))] == pytest.approx(
        [0.361, 2.923], abs=1e-6)
    assert _plano(b["N7#1"].pontos) == pytest.approx(_plano([(0.029, -0.55, 0.116), (0.029, -0.55, 0.146),
                                                              (0.029, 0.55, 0.146), (0.029, 0.55, 0.116)]), abs=1e-9)
    assert [b[f"N7#{k}"].pontos[0][0] for k in (2, 3)] == pytest.approx([0.15, 0.271])
    assert _plano(b["N8#1"].pontos) == pytest.approx([0.025, -0.54285, 0.13885, 0.275, -0.54285, 0.13885], abs=2e-6)
    assert len([k for k in b if k.startswith("N8#")]) == 40
    oco = oc.verificar(espinha.barras, espinha.hospedeiros, espinha.contatos)
    assert not oco


def test_balanco_degraus_entram_na_viga():
    """Balanço com a viga à esquerda (y de 0,575 a 0,775), D-554 item 12 decidido pelo Eng. Rodrigo em 27/11/2026: a
    negativa do degrau entra na viga POR BAIXO das barras de cima, por dentro do estribo, e desce a perna no meio da
    viga (0,675), entre as barras dos dois lados. Contas à mão (p 30, e 17,5, placa 8, c 2,5, Ø8 em tudo, estribo
    ø6,3, viga 20 × 40, fck 25; tg α = 0,583333, u = 1,157704; topo da viga no pé δ = 0,175, s_k = 0,3·k):
    - a principal da viga é Ø10 (D-575: 4 Ø10 da conta em test_escada_viga_d575; 6 Ø8 não cabem numa camada), então
      a = c + 10/2 mm = 0,030;
    - barras de cima: a mais funda é o reforço, a a + (10 + 8)/2 mm = 0,039 do topo, face de baixo a 0,043; a negativa
      passa a 0,043 + 0,004 + 0,001 (folga) = 0,048 na normal, 0,048·u = 0,055570 na vertical;
    - topo da viga na 1ª negativa do degrau k (s = 0,3k + 0,029): 0,175 + 0,175k + 0,016917; menos T_k = 0,175(k + 1)
      dá 0,016917 em todo degrau: rel = 0,016917 − 0,055570 = −0,038653 (antes −a = −0,029);
    - fundo: estribo de baixo c + ø_t = 0,0313 + 0,004 = 0,0353 → 0,040867 na vertical, sobre o fundo na última
      negativa (s = 0,3(k + 1) − 0,029): 0,175 − 0,016917 − 0,4·u = −0,304998 do topo do degrau → limite −0,264131;
      espaço 0,225478; ℓb(Ø8, fck 25) = 31 cm (9.4.2.4), perna = mín(0,2255; máx(0,03; 0,31 − 0,10)) = 0,21;
    - no degrau do meio (T = 0,875): (−0,55; 0,836347) → (0,675; 0,836347) → (0,675; 0,626347),
      C = 123 + 21 = 144: a ponta livre fica reta, sem gancho (Eng. Rodrigo, 27/11/2026, D-575; o gancho de
      0,020347 era mais curto que a dobra e 3 cm passariam do cobrimento da placa).
    A negativa que cai em cima da perna inclinada de um estribo anda em s até encostar (item 16). Sem conflito; o
    concreto cobre a viga, os degraus e os apoios."""
    import dataclasses
    import test_escada_plissada_d542 as tp
    from estructo.aplicacoes import escada_viga as ev
    esc, ap, par, c = tp._caso({"ai": 0, "as": 0})
    arm = ev.armar(dataclasses.replace(esc, tipo="Balanço", espessura=0.08), c, par, ap, 25.0)
    ng = arm.peca("degrau negativa")
    assert _plano(ng.pontos) == pytest.approx([-0.55, 0.836347, 0.675, 0.836347, 0.675, 0.626347],
                                             abs=2e-6)
    assert ng.comprimento_cm == 144
    col = _col({"ai": 0, "as": 0}, "Balanço")
    b = {x.id: x for x in col.barras}
    assert [round(p[1], 6) for p in b["N7#1"].pontos] == [-0.55, 0.675, 0.675]
    assert b["N7#1"].pontos[1][2] == pytest.approx(0.836347 - 4 * 0.175, abs=2e-6)
    assert [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"] == []


def test_espinha_degrau_macico_distribuicao_fora_da_viga():
    """D-554 item 13 (Eng. Rodrigo, 27/11/2026, «pode fazer»): espinha com degrau maciço (com espelho), viga 20 × 40
    centrada (y de −0,10 a 0,10), b = 1,15, c = 2,5, distribuição ø6,3 C/20 só fora da largura da viga:
    - por lado: −0,10 + 0,575 − 0,025 = 0,45 → máx(1, ⌊45/20⌋) = 2; 4 por degrau, 8 degraus: 32 (antes 5 por degrau,
      uma delas em y = 0, cruzando o ramo de cima dos estribos);
    - de fora: −0,575 + 0,025 + (8 + 6,3)/2 mm = −0,54285 (por dentro do gancho da negativa); até a face da viga menos
      meio ø: −0,10 − 0,00315 = −0,10315; o outro lado espelhado.
    Sem conflito: o do último estribo com a chegada na quebra do topo saiu com os estribos em toda a viga (D-575: o
    estribo do lance só vai até onde a seção dele encosta nas faces inclinadas)."""
    col = _col({"ai": 0, "as": 0}, "Espinha de peixe", degraus_com_espelho=True)
    b = {x.id: x for x in col.barras}
    ns = [k for k in b if k.startswith("N8#")]
    assert len(ns) == 32
    assert sorted({round(b[k].pontos[0][1], 6) for k in ns}) == pytest.approx([-0.54285, -0.10315, 0.10315, 0.54285], abs=2e-6)
    oco = [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"]
    assert not [o for o in oco if any(i.startswith("N8#") for i in o.ids)]
    assert oco == []
