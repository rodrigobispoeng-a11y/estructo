"""RS.2: posições e desenho da armação do reservatório.

Oráculo: o desenho-exemplo do programa de referência do escritório (parede longa de um reservatório de duas células,
externo 800 × 400 × 250 cm, células de 300 e 440, paredes e fundo de 20, mísulas de 20, cobrimento de 3 cm; quantidades
e comprimentos lidos na folha, cm) — o «mesmo resultado» pedido pelo Eng. Rodrigo em 23/12/2026 (D-2686):

3x2 ø12,5 em cima e embaixo C=826 (16/794/16); 21 ø6,3 c/10 C=818 (12/794/12); 21 ø6,3 c/10 C=902 (54/794/54);
74 ø10 C=131 (30/71/30); 74 ø10 C=224; 2x74 ø10 C=215 (201/14); 74 ø10 C=111 (97/14); 3x4 ø10 C=201; 3x4 ø10 C=94;
22 + 2x22 + 22 ø6,3 c/10 C=109 (19/71/19).
"""
import pytest

from estructo.piscinas import armacao_reservatorio as ar
from estructo.piscinas import dimensionamento as dp


def exemplo():
    enc = [ar.Encontro("PAR.3", 0.10, 0.20, True, False), ar.Encontro("PAR.4", 3.30, 0.20, True, False),
           ar.Encontro("PAR.5", 7.90, 0.20, True, False)]
    g = ar.GeometriaParede("PAR.2", True, True, 8.00, 0.20, 2.50, 0.20, 0.10, 2.35, 0.20, enc)
    h, v = dp.Barra(6.3, 0.10), dp.Barra(10.0, 0.10)
    return ar.armar_parede(g, ar.BarrasParede(h, h, v, v, v, 12.5, 3, 3), 0.03, 25.0)


def test_mesmas_barras_do_desenho_exemplo():
    lido = [(p.nome, p.diametro, p.quantidade, p.pernas, p.comprimento) for p in exemplo().posicoes]
    assert lido == [
        ("N1", 12.5, 12, (16, 794, 16), 826), ("N2", 6.3, 21, (12, 794, 12), 818), ("N3", 6.3, 21, (54, 794, 54), 902),
        ("N4", 10.0, 74, (30, 71, 30), 131), ("N5", 10.0, 74, (15, 82, 15, 15, 82, 15), 224),
        ("N6", 10.0, 148, (201, 14), 215), ("N7", 10.0, 74, (97, 14), 111), ("N8", 10.0, 12, (201,), 201),
        ("N9", 10.0, 12, (94,), 94), ("N10", 6.3, 88, (19, 71, 19), 109)]


# ---------------------------------------------------------------------------------------------- a folha e as plantas


def _chamadas(doc):
    return {(o.ferro.marca, o.ferro.quantidade, o.ferro.grupos, round(o.ferro.comprimento_cm)) for o in doc.objetos
            if o.ferro is not None}


def test_folha_da_parede_tem_as_chamadas_do_exemplo():
    """«3x2 N1» no topo e na base, «2x74 N6», «3x4 N8», «22 N10» nas pontas e «2x22 N10» na divisória."""
    from estructo.aplicacoes import reservatorio_desenho as rd
    doc = rd.documento_da_parede(exemplo(), "RES1")
    assert _chamadas(doc) == {(1, 6, 3, 826), (2, 21, 1, 818), (3, 21, 1, 902), (4, 74, 1, 131), (5, 74, 1, 224),
                              (6, 148, 2, 215), (7, 74, 1, 111), (8, 12, 3, 201), (9, 12, 3, 94), (10, 22, 1, 109),
                              (10, 44, 2, 109)}
    # a soma das chamadas de cada posição é a quantidade dela na tabela
    soma = {}
    for o in doc.objetos:
        if o.ferro is not None:
            soma[o.ferro.marca] = soma.get(o.ferro.marca, 0) + o.ferro.quantidade
    assert soma == {int(p.nome[1:]): p.quantidade for p in exemplo().posicoes}
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert {"PAR.2", "20/250", "LAJE TAMPA", "LAJE FUNDO", "CORTE A-A", "ARMAÇÃO DAS MÍSULAS VERTICAIS"} <= set(textos)
    assert textos.count("N5 N6 N7") == 2 and textos.count("N4") == 2 and "2x22 N10 C/10" in textos


@pytest.fixture(scope="module")
def calculado():
    from test_reservatorio_rs1 import lancar

    from estructo.modelo import Projeto
    from estructo.modelo import modelos_reservatorio as mr
    e, pav, pis = lancar(mr.modelo("Apoiado, 2 células desiguais"))
    return Projeto(edificios=[e]), e, pav, pis


@pytest.fixture(scope="module")
def desenhos(calculado):
    from estructo.aplicacoes import detalhar as dt
    p, e, _pav, _pis = calculado
    docs, avisos = dt._piscinas(p, e)
    return {d.nome: d for d in docs}, avisos


def test_processamento_global_gera_uma_folha_por_parede_a_forma_e_as_lajes(desenhos):
    docs, avisos = desenhos
    assert list(docs) == ["RES1 - Fôrma", *(f"RES1 PAR.{k}" for k in range(1, 6)), "RES1 LR1 - Armadura positiva",
                          "RES1 LR1 - Armadura negativa", "RES1 Tampa - Armadura positiva", "RES1 Tampa - Armadura negativa"]
    assert not avisos
    from estructo.aplicacoes import detalhar as dt
    assert len({dt.chave(d) for d in docs.values()}) == len(docs)
    assert [n for n, d in docs.items() if d.aplicacao.get("memoria")] == ["RES1 PAR.1"]


def test_forma_cotada_a_mao(desenhos):
    """Externo 800 × 400; células de 300 e 440; abertura de 60 × 60; altura 250 = 20 + 213 + 12 + 5."""
    doc = desenhos[0]["RES1 - Fôrma"]
    cotas = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo.startswith("Cota")]
    assert {"800", "300", "440", "360", "400", "60", "250", "213", "12", "5"} <= set(cotas)
    assert cotas.count("800") == 2 and cotas.count("300") == 2          # no fundo e na tampa


def test_fundo_e_tampa_contados_a_mao(calculado):
    """Fundo 8,00 × 4,00 com cobrimento de 4,5 cm: barras em x de 791 com dobras de 20 − 9 = 11; em y de 391. Na tampa de
    12, a dobra de 3 cm não cabe: barras retas. n = ⌊(largura − 9)/s⌋ + 1."""
    import math

    from estructo.piscinas import processamento as pp
    p, e, pav, pis = calculado
    calc = pp.calcular(p, e, pav, pis)
    fundo, tampa = ar.armar_lajes(calc)
    por = {(a.superficie, a.direcao, a.rotulo): a.barra for a in calc.dimensionamento.armaduras}
    for arm, dobra in ((fundo, 11), (tampa, 0)):
        for direcao, reta, largo in (("a", 791, 3.91), ("b", 391, 7.91)):
            for face in ("inferior", "superior"):
                pos = arm.armacao.posicao(arm.laje.nome, direcao, face)
                b = por[arm.laje.nome, direcao, face]
                assert pos.pernas == ((dobra, reta, dobra) if dobra else (reta,)) and pos.diametro == b.diametro
                tr = next(t for t in pos.trechos if (t.direcao, t.rotulo) == (direcao, face)
                          and t.superficie == arm.laje.nome)
                assert tr.quantidade == math.floor(largo / b.espacamento + 1e-6) + 1
    # abertura de 60 × 60 na tampa: a cada lado, metade das barras que ela corta
    b = por["Tampa", "b", "inferior"]
    r = next(r for r in tampa.reforcos if (r.face, r.direcao) == ("inferior", "b"))
    assert len(r.linhas) == 2 * max(2, math.ceil((math.floor(0.60 / b.espacamento + 1e-6) + 1) / 2))


def test_memoria_do_reservatorio(desenhos):
    from estructo.aplicacoes import memorias as mm
    m = mm.memoria_do_documento(desenhos[0]["RES1 PAR.1"])
    assert m.elemento == "Reservatório RES1"
    assert {"Células", "Tampa e fundo", "Paredes no próprio plano (viga-parede)"} <= {s.titulo for s in m.secoes}
    assert "piscina" not in str(m.para_dict()).lower()
