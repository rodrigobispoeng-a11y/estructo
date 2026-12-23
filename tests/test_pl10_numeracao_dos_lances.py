"""PL.10 (23/12/2026): o número do lance é o do piso do topo, como o TQS, e a LISPIL dos pilares em L, U e circulares
com o arranjo de cada bitola. Oráculo da numeração: obra-padrão no TQS V26, P16 nascendo
na viga V5 do 1º piso: «Lances:  2 à   8» na SELEC (os outros pilares, 1 à 8), «L.  2» na LISPIL e piso 2 na CARPIL."""
from __future__ import annotations

import re

from estructo import relatorios_pilares_tqs as rpt
from estructo import relatorios_resultados as rr
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el

from test_pl7_relatorio_pilares_tqs import transicao  # noqa: F401  (P1 e P2 da fundação; P3 na viga do Piso 1)


def _texto(html):
    return re.sub(r"<[^>]+>", " ", html)


def _pilar(nome, nasce, morre):
    p = el.Pilar(nome)
    p.nasce_pavimento_id, p.morre_pavimento_id = nasce.id, morre.id
    return p


def test_numeracao_da_obra_padrao():
    """Fundação, 1º piso e um tipo com repetições: P1 da fundação tem os lances 1 a 8; P16, do piso 1, 2 a 8."""
    ed = Edificio("Obra", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("1o Andar", 3.0, 3.0, "Tipo"),
        Pavimento("Tipo", 6.0, 3.0, "Tipo", repeticoes=6), Pavimento("Cobertura", 24.0, 3.0, "Cobertura")])
    fund, piso1, tipo, cob = ed.pavimentos
    p1, p16, alto = _pilar("P1", fund, cob), _pilar("P16", piso1, cob), _pilar("P20", tipo, cob)
    ed.pilares += [p1, p16, alto]
    ctx = rr.Contexto(ed, None)
    for p, faixa in ((p1, (1, 8)), (p16, (2, 8)), (alto, (3, 8))):
        n = len(el.trechos_do_pilar(ed, p))
        assert (ctx.numero_do_lance(p.id, 1), ctx.numero_do_lance(p.id, n)) == faixa


def test_conta_do_primeiro_lance_do_edificio():
    """Sem pilar saindo do pavimento mais baixo, o primeiro lance do edifício continua sendo o 1."""
    ed = Edificio("Obra", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    _fund, terreo, cob = ed.pavimentos
    p = _pilar("P1", terreo, cob)
    ed.pilares.append(p)
    assert rr.Contexto(ed, None).numero_do_lance(p.id, 1) == 1


def test_todos_os_relatorios_com_o_mesmo_numero(transicao):  # noqa: F811
    ctx = transicao
    ids = {p.nome: p.id for p in ctx.edificio.pilares}
    p1, p3 = ids["P1"], ids["P3"]
    assert [la.numero for la in ctx.lances(p3)] == [1]                   # a chave das páginas não muda
    selec = rpt.listagem_selec(ctx)
    assert re.search(r"PILAR:P3 .* Lances:  2 à   2\r\n", selec) and re.search(r"PILAR:P1 .* Lances:  1 à   1\r\n", selec)
    assert re.search(r"\r\n   2  *Cobertura", selec)
    bloco = rpt.listagem_lispil(ctx).split("PILAR:P3")[1]
    assert re.search(r"\|L\.  2 ", bloco) and not re.search(r"\|L\.  1 ", bloco)
    carpil = rpt.listagem_carpil(ctx).split("\r\nP3")[1].split("\r\n")[1]
    assert carpil.split()[1] == "2"                                      # a CARPIL já contava pelo piso
    for pagina, modulo in ((["tqs", "pilar", p3], rpt), (["pilar", p3], rr)):
        partes = pagina[1:] if modulo is rpt else pagina
        html = modulo.pagina(partes, ctx) if modulo is rpt else rr.pagina_pilar(ctx, p3)
        assert re.search(rf'lance/{p3}/1">2</a>|pilar/{p3}/1">2</a>', html)
    assert rpt.trilha(["lance", p3, "1"], ctx)[-1][0] == "Lance 2 (Flexão)"
    assert rpt.trilha(["corte", p3, "1"], ctx)[-1][0] == "Lance 2 (Cisalhamento)"
    assert rpt.trilha(["comb", p3, "1", "1"], ctx)[2][0] == "Lance 2"
    assert rpt.trilha(["comb", p1, "1", "1"], ctx)[2][0] == "Lance 1"
    assert "Análise Local - Lance 2" in "".join(h for _t, h in rpt.paginas_para_exportar("tqs/pilares", ctx))
    assert "lance 2" in _texto(rr.pagina_lance(ctx, p3, 1))


def _opcao(secao, b, h, as_nec, bitola, adotado):
    from estructo.pilares.opcoes import OpcoesPilar
    return rpt.arranjo_equivalente(secao, b, h, as_nec, bitola, OpcoesPilar(), 0.03, 100.0, adotado=adotado)


def test_lispil_do_pilar_em_l_e_do_circular_tem_arranjo():
    """A LISPIL do L saía «SEM ARRANJO» (o catálogo era só o do retângulo). L 40 × 40 com abas de 15 cm: Ac = 40·15 +
    25·15 = 975 cm². Uma barra em cada um dos 6 vértices e nos 2 encontros dos estribos = 8 Ø 10 = 8·0,7854 =
    6,283 cm², ρ = 6,283/975 = 0,644 %. Circular de 40 cm: no mínimo 6 barras (18.4.2.2); 6 Ø 10 = 4,71 cm² < 0,4 % de
    1256,6 = 5,03, logo 7 Ø 10 = 5,498 cm², ρ = 0,4375 %. NbH e NbB só existem no retângulo (D-2573): «-»."""
    import math

    import pytest

    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares.arranjo_poligonal import ArranjoCircular, ArranjoPoligonal
    ele = SecaoConcreto(Concreto(30.0), [[(0, 0), (.40, 0), (.40, .15), (.15, .15), (.15, .40), (0, .40)]])
    o = _opcao(ele, .40, .40, 3.9e-4, 10.0, ArranjoPoligonal(10.0, ((0,) * 6,), 300.0, 2))
    assert (o.nb, o.nb_h, o.nb_b) == (8, None, None)
    assert o.as_cm2 == pytest.approx(6.283, abs=1e-3) and o.rho == pytest.approx(0.6444, abs=1e-3)
    circ = SecaoConcreto(Concreto(30.0), [[(.2 * math.cos(2 * math.pi * k / 360), .2 * math.sin(2 * math.pi * k / 360))
                                           for k in range(360)]])
    o = _opcao(circ, .40, .40, 3.0e-4, 10.0, ArranjoCircular(10.0, 8, .40))
    assert o.nb == 7 and o.rho == pytest.approx(0.4375, abs=1e-3)
    linha = rpt.linhas_lance_lispil(rpt.LanceLispil(1, "Piso", 40, 40, (o,), 0, 3.0, 35.0, 20.0, 1.0, 0.0, 0.0, 1))[0]
    ret = rpt.linhas_lance_lispil(rpt.LanceLispil(1, "Piso", 40, 40, (rpt.OpcaoBitola(10.0, 5.0, 8, 3, 1, 6.28, 0.4),), 0,
                                                  3.0, 35.0, 20.0, 1.0, 0.0, 0.0, 1))[0]
    assert "   7   -   -   5.50" in linha and len(linha) == len(ret)
