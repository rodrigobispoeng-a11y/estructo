"""D-543: espinha de peixe e balanço com viga lateral pelas regras da rotina de escadas estendidas (`escada_viga`).

Oráculo à mão (caso padrão da plissada, h da placa = 8 cm, c = 2,5 cm, b = 115, p = 30, e = 17,5, 9 espelhos, viga
20 × 40, patamares com viga nas duas pontas):
- estribo da viga 15 × 35: 2(15 + 35) + 2·máx(5; 0,315) = 110 → C = 110; em toda a viga (Eng. Rodrigo, 26/11/2026,
  D-575; antes só no lance, 20): 9 no patamar de baixo, 21 no lance e 4 no de cima = 34 (contas dos trechos em
  test_armadura_3d_escada.test_espinha_a_mao);
- negativa do degrau, espinha: 3 + (115 − 5) + 3 = 116 (ganchos 8 − 5 = 3); 1 + ⌈(30 − 5)/15⌉ = 3 por degrau, 8 degraus:
  8x3 (24 barras);
- negativa do degrau, balanço à esquerda (D-554 item 12, Eng. Rodrigo 27/11/2026: entra na viga por baixo das barras
  de cima, por dentro do estribo, e desce a perna no meio da viga; antes ia à face de trás − c, 75): da ponta livre
  (−55) ao meio da viga (57,5 + 10 = 67,5): 122,5 → 123; ℓb ø8, fck 25 (NBR 6118:2023, 9.4.2.4): fctd =
  0,21·25^(2/3)/1,4 = 1,282 MPa, fbd = 2,25·1,282 = 2,885 MPa, ℓb = 0,8/4 · 434,8/2,885 = 30,1 → 31 cm; perna =
  31 − 10 = 21 (cabe: 22,8 cm até o estribo de baixo, conta em test_armadura_3d_escada); gancho 2,27 → 3;
  C = 123 + 21 = 144 (ponta livre reta, sem gancho: Eng. Rodrigo, 27/11/2026, D-575);
- distribuição do degrau: máx(1, ⌊110/20⌋) = 5 por degrau, 40 barras de 25 (30 − 5);
- viga: 2 barras em cada posição (1 + ⌈(20 − 5)/15⌉ = 2), porta-estribos 2; a principal (inferior) com a conta da
  D-575 (pedido do Eng. Rodrigo de 27/11/2026, «a viga deve ter a armadura completa»): As = 2,3586 + ΔAsl 0,0885 =
  2,4471 cm²; «bitola maior» (27/11) até ø10: 2 Ø10 = 1,571 não basta → 4 Ø10 = 3,142, cabe numa camada (conta à mão
  em test_escada_viga_d575); a pele e torção, 1 Ø8 por face.
"""
from __future__ import annotations

import dataclasses

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el

import test_escada_plissada_d542 as tp


def _caso(tipo, cs=None, **extra):
    esc, ap, par, c = tp._caso(cs or {"ai": 0, "as": 0})
    return dataclasses.replace(esc, tipo=tipo, espessura=0.08, **extra), ap, par, c


def _p(arm, fam):
    return arm.peca(fam)


def test_espinha_a_mao():
    esc, ap, par, c = _caso("Espinha de peixe")
    arm = el.armar(esc, c, par, ap, 25.0)
    est = _p(arm, "estribo viga")
    assert (est.quantidade, est.comprimento_cm, est.bitola) == (34, 110, 6.3)
    ng = _p(arm, "degrau negativa")
    assert (ng.grupos, ng.quantidade, ng.comprimento_cm) == (8, 24, 116)
    ds = _p(arm, "degrau distribuição")
    assert (ds.grupos, ds.quantidade, ds.comprimento_cm) == (8, 40, 25)
    assert (_p(arm, "viga inferior").quantidade, _p(arm, "viga inferior").bitola) == (4, 10.0) and _p(arm, "viga porta-estribo").quantidade == 2
    assert (_p(arm, "viga pele").quantidade, _p(arm, "viga pele").bitola) == (2, 8.0)
    assert [p.marca for p in arm.pecas] == list(range(1, len(arm.pecas) + 1))


def test_balanco_a_mao():
    esc, ap, par, c = _caso("Balanço")
    ng = _p(el.armar(esc, c, par, ap, 25.0), "degrau negativa")
    assert ng.comprimento_cm == 144
    assert [round(x * 100, 1) for x, _z in ng.pontos] == [-55.0, 67.5, 67.5]


def test_viga_igual_a_lisa_com_o_topo_deslocado():
    """Espinha com espelho: o topo da viga é a linha dos cantos dos degraus (delta = 0), então a principal da viga é a
    da lisa com h = h_v e b = b_v."""
    esc, ap, par, c = _caso("Espinha de peixe", degraus_com_espelho=True)
    arm = el.armar(esc, c, par, ap, 25.0)
    # a mesma bitola da principal (a da D-575 pode subir: 4 Ø10 aqui)
    par = dataclasses.replace(par, bitola_principal=_p(arm, "viga inferior").bitola)
    lisa = el.armar(dataclasses.replace(esc, tipo="Lisa", espessura=0.40, largura=0.20), c, par, ap, 25.0)
    # os ganchos das pontas ficam no concreto da viga (23/11, «essa dobra para baixo está errada»): só o miolo é o da lisa
    assert _p(arm, "viga inferior").pontos[1:-1] == lisa.peca("inferior").pontos[1:-1]


@pytest.mark.parametrize("tipo,extra", [("Espinha de peixe", {}), ("Balanço", {}),
                                        ("Balanço", {"lado_viga": "Direito"})])
def test_documento(tipo, extra):
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    esc, ap, par, c = _caso(tipo, **extra)
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0))
    arm = el.armar(esc, c, par, ap, 25.0)
    textos = []
    for o in doc.objetos:
        if o.ferro is not None:
            rep = fdz.representacao(o.ferro, doc.escala, fdz.FORMATO_ESCRITORIO)
            # o estribo (como o de viga, 23/11) quebra a chamada em duas linhas, «C=» na segunda
            linhas = []
            for t in rep.textos:
                if t.texto.startswith("C=") and linhas:
                    linhas[-1] += " " + t.texto
                else:
                    linhas.append(t.texto)
            textos += [x for x in linhas if " C=" in x]
    assert len(textos) == len(arm.pecas)
    ps = rf.posicoes(doc, "E1")
    assert sum(p.quantidade for p in ps) == sum(p.quantidade for p in arm.pecas)
    titulos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "Corte A-A" in titulos and "Corte B-B" in titulos
    # balanço: a projeção dos degraus atrás da viga, uma por degrau, no nível tracejado (pedido de 23/11/2026)
    from estructo.aplicacoes.escada_desenho import N_PROJECAO
    proj = [o for o in doc.objetos if o.primitiva is not None and o.nivel == N_PROJECAO]
    assert len(proj) == (8 if tipo == "Balanço" else 0)


def test_sem_apoios_fica_fora_do_arranjo():
    esc, _ap, par, c = _caso("Espinha de peixe")
    with pytest.raises(el.ForaDoArranjo):
        el.armar(esc, c, par, (), 25.0)


def test_balanco_viga_sob_o_1o_degrau_principal_no_fundo_da_viga():
    """D-554 item 15 (Eng. Rodrigo, 24/11/2026: «pode fazer»): no balanço com viga sob o 1º degrau o fundo da viga
    inclinada já passa acima de yb na ponta, então a principal começa na linha do fundo. À mão: tg α = 17,5/30,
    1/cos α = √(1 + tg²) = 1,157705, δ = e + d = 0,175, h_v = 0,40; a principal é Ø10 (D-575, «bitola maior»: As =
    1,495 cm² → 2 Ø10), a = 0,025 + 0,005 = 0,030; xa = s0 da viga + a = (0,12 − 0,20) + 0,030 = −0,050; yI(xa) =
    −0,050·tg + 0,175 − 0,370·1,157705 = −0,282518; o gancho do pé sobe h_v − 2c = 0,35 até o concreto. Sem ponto
    repetido, e o trecho reto na linha do fundo até xb = 2,71 − 0,030 = 2,680."""
    esc, ap, par, c = _caso("Balanço", {"ai": 2, "as": 2})
    p = _p(el.armar(esc, c, par, ap, 25.0), "viga inferior").pontos
    assert p[1] == pytest.approx((-0.050, -0.282518), abs=1e-6)
    assert p[2][0] == pytest.approx(2.680) and p[2][1] == pytest.approx(2.680 * 17.5 / 30 + 0.175 - 0.370 * 1.157705,
                                                                           abs=2e-6)
    assert len(set(p)) == len(p) and p[0][0] == pytest.approx(-0.050) and p[0][1] > p[1][1]
