"""D-541: o detalhe da escada lisa segue FIELMENTE a rotina de escadas do Eng. Rodrigo para o AutoCAD (lisa.lsp 1.9,
pedido de 23/11/2026 20h08 UTC: «os detalhes de armaduras de escada do estructo devem seguir fielmente a rotina»).

Oráculo 1, à mão (contas abaixo, não pelo código), na escada E1 do edifício-modelo com os apoios do corte A-A (V6 e
L4 no pé, V7 e L5 no topo). Substitui o oráculo anterior (N1 inclinada dentro da viga com gancho para baixo, chegada e
reforço sem patamar), que não era o da rotina; mudança pedida pelo Eng. Rodrigo, registrada na D-541:
- h = 0,12; c = 0,025; L = 4,20; tg α = 18/28 = 0,642857; u = 1/cos α = 1,188808. Ø8: a = c + Ø/2 = 0,029;
  hk = h − 2c = 0,07 (7 cm). fck 30: ℓb(Ø8) = 27 cm (9.4.2.4: fbd = 2,25·0,7·0,3·30^(2/3)/1,4 = 3,2585 MPa;
  (8/4)·434,78/3,2585 = 266,9 mm ≥ 200).
- V6 de s = −0,10 a 0,10, topo 0; V7 de 4,425 a 4,575, topo 2,88; L5 entre o lance (4,20) e a V7: patamar da
  rotina? xs = (2,88 − 0,12 + 0,12·u)/tg = 4,515244; xs + c + 0,05 = 4,590 > 4,425 → não (a rotina recusaria o
  patamar curto); o lance vai direto à V7. Sem patamar em cima: sem a barra de baixo do patamar e sem o reforço.
- Principal (N1): xa = −0,10 + a = −0,071; yb = 0 − h + a = −0,091; gancho para CIMA no pé (−0,071; −0,021);
  encontra o eixo de baixo (z = s·tg − (h − a)·u) em s = 0,091·(u − 1)/tg = 0,026727; no topo xb = 4,575 − a =
  4,546 e xI(2,88 − a) = (2,851 + 0,108182)/tg = 4,603 > xb: termina no eixo, z = 4,546·tg − 0,108182 = 2,814247,
  gancho para baixo. Trechos: 7; 0,097727 → 10; (4,546 − 0,026727)·u = 5,37255 → 538; 7: C = 562.
- Negativa do pé (N3): y1 = −a = −0,029; do gancho para baixo em xa até o eixo de baixo em
  s = (−0,029 + 0,108182)/tg = 0,123171; sobe ℓb e gancho perpendicular: 7; 0,194171 → 20; 27; 7: C = 61.
- Distribuição (N2), Ø6.3 C/20: eixo de baixo de s = 0 até a face da V7 (4,425): 4,425·u = 5,260475 →
  máx(1, ⌊526,05/20⌋) = 26; ganchos de máx(5; 7 − 2) = 5: 5 + 115 + 5 = 125.
- Quantidades (q = 1 + ⌈larg/s⌉ da rotina): larg = 1,20 − 2c = 1,15: 1 + ⌈115/15⌉ = 1 + 8 = 9.
- Numeração da rotina: [baixo do patamar superior], principal, distribuição, negativa do pé, [reforço].

Oráculo 2: a própria rotina, rodada no simulador do Eng. Rodrigo (ferramentas-teste/sim, lu.py, 23/11/2026) em 8
casos com os parâmetros do painel dela (cm); as chamadas «q Nk ø f C/s C=» abaixo são as que ela desenhou.
"""
import math

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes.escada_apoios import ApoioNoCorte
from estructo.modelo.elementos import Escada


@pytest.fixture(scope="module")
def dados():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    pav.escadas[0].espessura = 0.12
    # o arranjo de partida explícito (ø8 C/15): os oráculos da rotina são para ele; o arranjo pelo cálculo
    # (P.12c-escada4) tem os testes em test_escada_dimensionamento_p12c.py
    return ea.dados_da_escada(e, pav, pav.escadas[0], el.ParametrosEscada())


def test_lb_da_rotina():
    assert el.lb_cm(30.0, 8.0) == 27.0


def test_pecas_da_e1_com_apoios(dados):
    assert dados.fck == 30.0
    arm = el.armar(dados.escada, dados.cobrimento, dados.parametros, dados.apoios, dados.fck)
    obtido = [(p.marca, p.familia, p.quantidade, p.trechos_cm, p.comprimento_cm) for p in arm.pecas]
    assert obtido == [(1, "inferior", 9, (7, 10, 538, 7), 562), (2, "distribuicao", 26, (5, 115, 5), 125),
                      (3, "negativa", 9, (7, 20, 27, 7), 61)]
    n1 = arm.peca("inferior")
    # gancho no pé PARA BAIXO, dentro da V6 (pedido do Eng. Rodrigo de 29/11/2026; a rotina dobra para cima):
    # yb − hk = −0,091 − 0,07 = −0,161 (fundo da V6 em −0,60)
    assert n1.pontos[0] == pytest.approx((-0.071, -0.161), abs=5e-6)
    assert n1.pontos[2] == pytest.approx((0.026727, -0.091), abs=5e-6)     # contas à mão com 6 casas
    assert n1.pontos[3] == pytest.approx((4.546, 2.814247), abs=5e-6)
    assert arm.peca("negativa").pontos[2] == pytest.approx((0.123171, -0.029), abs=5e-6)
    assert not arm.rotina["temPI"] and not arm.rotina["temPS"]


def test_sem_apoios_fica_o_arranjo_de_partida(dados):
    assert [p.comprimento_cm for p in el.armar(dados.escada, dados.cobrimento).pecas] == [508, 139, 115]


def test_documento_da_aplicacao(dados):
    from estructo.desenho import relacao_ferros as rf
    doc = ea.novo(dados)
    ps = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "E1")}
    assert ps == {1: (9, 562), 2: (26, 125), 3: (9, 61)}
    assert ea.dados(doc).fck == 30.0 and ea.diferencas(doc, dados) == []


# ---------------------------------------------------------------- oráculo 2: a rotina rodada no simulador

PAD = dict(p=30, e=18, h=15, n=9, b=145, vinf=1, bwi=20, hvi=50, vsup=1, bws=20, hvs=50, pinf=1, l1=120, psup=1,
           l2=150, fck=25, c=2.5, f1=8, s1=15, fd=8, sd=15, fn=8, sn=15, ref=1, fr=8, sr=15, lr=60)

ROTINA = [
    ({}, ["11 N1 ø 8 C/15 C=203", "11 N2 ø 8 C/15 C=613", "11 N4 ø 8 C/15 C=207", "11 N5 ø 8 C/15 C=140",
          "51 N3 ø 8 C/15 C=156"]),
    ({"pinf": 0, "psup": 0}, ["11 N1 ø 8 C/15 C=337", "11 N3 ø 8 C/15 C=87", "18 N2 ø 8 C/15 C=156"]),
    ({"psup": 0}, ["11 N1 ø 8 C/15 C=457", "11 N3 ø 8 C/15 C=207", "34 N2 ø 8 C/15 C=156"]),
    ({"pinf": 0}, ["11 N1 ø 8 C/15 C=203", "11 N2 ø 8 C/15 C=493", "11 N4 ø 8 C/15 C=87", "11 N5 ø 8 C/15 C=140",
                   "36 N3 ø 8 C/15 C=156"]),
    ({"h": 12, "f1": 10, "s1": 12.5, "fn": 10, "sn": 12.5, "ref": 0, "fck": 30},
     ["13 N1 ø 10 C/12.5 C=195", "13 N2 ø 10 C/12.5 C=606", "13 N4 ø 10 C/12.5 C=198", "51 N3 ø 8 C/15 C=150"]),
    ({"vinf": 0, "vsup": 0}, ["11 N1 ø 8 C/15 C=183", "11 N2 ø 8 C/15 C=573", "11 N4 ø 8 C/15 C=187",
                              "11 N5 ø 8 C/15 C=140", "51 N3 ø 8 C/15 C=156"]),
    ({"n": 12, "h": 18, "b": 120, "l1": 100, "l2": 130},
     ["53 N3 ø 8 C/15 C=137", "9 N1 ø 8 C/15 C=194", "9 N2 ø 8 C/15 C=685", "9 N4 ø 8 C/15 C=199",
      "9 N5 ø 8 C/15 C=146"]),
    ({"bwi": 30, "bws": 30, "fd": 6.3, "sd": 20, "pinf": 0, "l2": 90},
     ["11 N1 ø 8 C/15 C=153", "11 N2 ø 8 C/15 C=453", "11 N4 ø 8 C/15 C=97", "11 N5 ø 8 C/15 C=140",
      "20 N3 ø 6.3 C/20 C=156"]),
]


def _caso(cs):
    """Os parâmetros do painel da rotina (cm) no modelo do Estructo: n espelhos, n − 1 pisos no lance, vigas e lajes
    (patamares) como apoios do corte A-A; x = 0 da rotina na face da viga de baixo."""
    q = dict(PAD)
    q.update({k: float(v) for k, v in cs.items()})
    n, e, p = int(q["n"]), q["e"] / 100, q["p"] / 100
    L, ne = (n - 1) * p, n * e
    esc = Escada(pontos=[(0, 0), (L, 0)], largura=q["b"] / 100, espessura=q["h"] / 100, espelho=e, piso=p,
                 desnivel_inicio=ne, desnivel_fim=0)
    L1 = q["l1"] / 100 if q["pinf"] else 0.0
    L2 = q["l2"] / 100 if q["psup"] else 0.0
    ap = []
    if q["vinf"]:
        ap.append(ApoioNoCorte("Viga", "V1", "Início", -L1 - q["bwi"] / 100, -L1, 0.0, q["hvi"] / 100))
    if L1:
        ap.append(ApoioNoCorte("Laje", "L1", "Início", -L1, 0.0, 0.0, q["h"] / 100))
    if q["vsup"]:
        ap.append(ApoioNoCorte("Viga", "V2", "Fim", L + L2, L + L2 + q["bws"] / 100, ne, q["hvs"] / 100))
    if L2:
        ap.append(ApoioNoCorte("Laje", "L2", "Fim", L, L + L2, ne, q["h"] / 100))
    par = el.ParametrosEscada(bitola_principal=q["f1"], espacamento_principal=q["s1"] / 100,
                              bitola_negativa=q["fn"], espacamento_negativa=q["sn"] / 100,
                              bitola_distribuicao=q["fd"], espacamento_distribuicao=q["sd"] / 100,
                              reforco=bool(q["ref"]), bitola_reforco=q["fr"], espacamento_reforco=q["sr"] / 100,
                              perna_reforco=q["lr"] / 100)
    return esc, tuple(ap), par, q["c"] / 100, q["fck"]


@pytest.mark.parametrize("cs,chamadas", ROTINA)
def test_chamadas_iguais_as_da_rotina(cs, chamadas):
    esc, ap, par, c, fck = _caso(cs)
    arm = el.armar(esc, c, par, ap, fck)
    obtido = sorted(f"{p.quantidade} N{p.marca} ø {p.bitola:g} C/{p.espacamento * 100:g} C={p.comprimento_cm}"
                    for p in arm.pecas)
    assert obtido == sorted(chamadas)


@pytest.mark.parametrize("cs,chamadas", ROTINA[:2])
def test_documento_desenha_as_chamadas_da_rotina(cs, chamadas):
    from estructo.desenho import ferro_desenho as fdz
    esc, ap, par, c, fck = _caso(cs)
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, ap, fck))
    textos = []
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.chamada_abaixo_mm is not None:
            rep = fdz.representacao(o.ferro, doc.escala, fdz.FORMATO_ESCRITORIO)
            textos += [t.texto for t in rep.textos if " C=" in t.texto]
    import re
    chave = lambda t: re.search(r"(N\d+) ø (\S+) C/(\S+) C=(\d+)", t).groups()
    assert sorted(map(chave, textos)) == sorted(map(chave, chamadas))


def test_chamada_do_reforco_acima_do_ferro():
    """Pedido de 23/11/2026 20h33 UTC: no reforço do negativo a chamada vai acima do ferro, por cima da medida do trecho
    (base a 2,5 t = 5 mm de papel acima do trecho horizontal; a medida fica de 0,5 t a 1,5 t)."""
    from estructo.desenho import ferro_desenho as fdz
    esc, ap, par, c, fck = _caso({})
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, ap, fck))
    f = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.chamada_abaixo_mm is not None
             and o.ferro.marca == 5)
    rep = fdz.representacao(f, doc.escala, fdz.FORMATO_ESCRITORIO)
    t = next(t for t in rep.textos if "N5" in t.texto and " C=" in t.texto)
    a, b = f.pontos[f.chamada_trecho], f.pontos[f.chamada_trecho + 1]
    assert a[1] == pytest.approx(b[1])                                   # o trecho horizontal
    assert t.pontos[0][1] - a[1] == pytest.approx(5.0 * doc.escala / 1000.0)


def test_gancho_do_reforco_termina_na_altura_da_perna_da_principal():
    """D-554 item 7 (Eng. Rodrigo, 27/11/2026, «faça isso»): caso padrão do painel (h = 15, c = 2,5, Ø1 = Ør = 8,
    9 espelhos de 18: ne = 1,62). Principal no topo do patamar: eixo y4 = 1,62 − (0,025 + 0,004) = 1,591, gancho de
    hk = 0,15 − 0,05 = 0,10 → ponta em 1,491. Reforço: eixo a a + (8 + 8)/2 mm = 0,037 do topo, yr = 1,583; gancho de
    hk − 0,008 = 0,092 → pontas em 1,491, a mesma altura (antes 1,483, a 1,3 cm da face de baixo descontado o raio).
    A chamada da rotina não muda: 9,2 cm arredondado para cima dá os 10 de antes (C = 140)."""
    esc, ap, par, c, fck = _caso({})
    arm = el.armar(esc, c, par, ap, fck)
    r, p1 = arm.peca("reforco"), arm.peca("inferior")
    assert p1.pontos[-1][1] == pytest.approx(1.491, abs=1e-6)
    assert [r.pontos[0][1], r.pontos[1][1]] == pytest.approx([1.491, 1.583], abs=1e-6)
    assert math.dist(r.pontos[-1], r.pontos[-2]) == pytest.approx(0.092, abs=1e-6)
    assert r.gancho_cm == pytest.approx(9.2) and r.comprimento_cm == 140
