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
    assert [n for n, d in docs.items() if d.aplicacao.get("memoria")] == ["RES1 - Fôrma"]


def test_forma_cotada_a_mao(desenhos):
    """Externo 800 × 400; células de 300 e 440; abertura de 60 × 60; altura 250 = 20 + 213 + 12 + 5."""
    doc = desenhos[0]["RES1 - Fôrma"]
    cotas = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo.startswith("Cota")]
    assert {"800", "300", "440", "360", "400", "60", "250", "213", "12", "5"} <= set(cotas)
    assert cotas.count("800") == 2 and cotas.count("300") == 2          # no fundo e na tampa


def test_fundo_e_tampa_contados_a_mao(calculado):
    """Externo 8,00 × 4,00, paredes de 0,20 (a divisória no eixo x = 3,30), cobrimento de 4,5 cm.

    Malha de face a face das paredes: as barras em x se repetem em 3,60 e as em y em 3,00 + 4,40. Fundo: retas de 791 e
    391 com dobras de 20 − 9 = 11. Tampa de 12: a dobra de 3 cm não cabe, barras retas; aberturas de 60 × 60 em
    (1,20; 1,20) e (6,80; 1,20). Em x, as barras da faixa de 0,60 são cortadas em 90 − 9 = 81, 650 − 150 − 9 = 491 e
    81; em y, em 81 e 400 − 150 − 9 = 241. Inteiras em x: 0,70 + 2,30 de faixa; em y: (0,70 + 1,70) + (3,10 + 0,70)."""
    import math

    from estructo.piscinas import processamento as pp
    p, e, pav, pis = calculado
    calc = pp.calcular(p, e, pav, pis)
    fundo, tampa = ar.armar_lajes(calc)
    por = {(a.superficie, a.direcao, a.rotulo): a.barra for a in calc.dimensionamento.armaduras}

    def linhas(arm, direcao, face):
        n = {}
        for q in arm.armacao.posicoes:
            for t in q.trechos:
                if (t.superficie, t.direcao, t.rotulo) == (arm.laje.nome, direcao, face):
                    assert q.diametro == por[arm.laje.nome, direcao, face].diametro
                    n[q.pernas] = n.get(q.pernas, 0) + t.quantidade
        return n
    conta = lambda b, *faixas: sum(math.ceil(v / b.espacamento - 1e-6) for v in faixas)
    for face in ("inferior", "superior"):
        a, b = por["LR1", "a", face], por["LR1", "b", face]
        assert linhas(fundo, "a", face) == {(11, 791, 11): conta(a, 3.60)}
        assert linhas(fundo, "b", face) == {(11, 391, 11): conta(b, 3.00, 4.40)}
        a, b = por["Tampa", "a", face], por["Tampa", "b", face]
        assert linhas(tampa, "a", face) == {(791,): conta(a, 0.70, 2.30), (81,): 2 * conta(a, 0.60),
                                            (491,): conta(a, 0.60)}
        assert linhas(tampa, "b", face) == {(391,): conta(b, 0.70, 1.70, 3.10, 0.70), (81,): 2 * conta(b, 0.60),
                                            (241,): 2 * conta(b, 0.60)}


def test_reforco_da_abertura_a_mao(calculado):
    """ø10 com a área cortada, metade de cada lado: 6 ø5 cortadas = 1,178 cm² → 0,589 ≤ 0,785 → 1 por lado. Comprimento:
    60 + 2·(ℓb + 2h). ℓb de má aderência, C30: fbd = 2,25·0,7·0,7·0,3·30^(2/3)/1,4 = 2,281 MPa; ℓb = 10/4·434,8/2,281 =
    476,5 mm; 60 + 2·(47,65 + 24) = 203,3 → 204 cm, o mesmo do programa de referência (D-2687)."""
    from estructo.piscinas import processamento as pp
    p, e, pav, pis = calculado
    calc = pp.calcular(p, e, pav, pis)
    tampa = ar.armar_lajes(calc)[1]
    r = next(r for r in tampa.reforcos if (r.face, r.direcao) == ("inferior", "a"))
    barra = next(a.barra for a in calc.dimensionamento.armaduras if (a.superficie, a.direcao, a.rotulo) == (
        "Tampa", "a", "inferior"))
    assert (barra.diametro, barra.espacamento) == (5.0, 0.10)
    pos = next(q for q in tampa.armacao.posicoes if q.nome == r.posicao)
    assert (pos.diametro, pos.pernas, len(r.linhas)) == (10.0, (204,), 2)


def test_planta_da_tampa_fecha_com_a_lista(desenhos, calculado):
    """A soma das chamadas de cada posição nas duas plantas da tampa é a quantidade dela: as barras cortadas e o reforço
    (um detalhe para as duas aberturas iguais, «2x...») contam uma vez só."""
    from estructo.piscinas import processamento as pp
    p, e, pav, pis = calculado
    tampa = ar.armar_lajes(pp.calcular(p, e, pav, pis))[1]
    soma = {}
    for lado in ("positiva", "negativa"):
        doc = desenhos[0][f"RES1 Tampa - Armadura {lado}"]
        for o in doc.objetos:
            if o.ferro is not None:
                soma[o.ferro.marca] = soma.get(o.ferro.marca, 0) + (
                    o.ferro.faixa[3] if o.ferro.faixa else o.ferro.quantidade)
        assert sum(o.anotacao is not None and o.anotacao.texto == "DETALHE DE REFORÇO DA ABERTURA"
                   for o in doc.objetos) == 1
    assert soma == {int(q.nome[1:]): q.quantidade for q in tampa.armacao.posicoes}


def test_nome_da_laje_longe_das_linhas(desenhos):
    """O nome do fundo e da tampa e o «h=» não são cortados por barra, faixa ou parede."""
    from estructo.aplicacoes import piscina_fundo_desenho as pf
    vistos = 0
    for doc in (d for n, d in desenhos[0].items() if "Armadura" in n):
        assert doc.escala == 25                               # pedido do Eng. Rodrigo, 24/12/2026
        mm = doc.escala / 1000.0
        nomes = {k for k, o in enumerate(doc.objetos) if o.anotacao is not None and o.nivel == pf.N_NOME}
        linhas = pf._linhas_da_planta(doc.objetos)
        for k, a0, b0, a1, b1 in pf._caixas_de_texto(doc.objetos, doc.escala, mm):
            if k in nomes:
                vistos += 1
                assert not any(min(p[0], q[0]) < a1 and max(p[0], q[0]) > a0 and min(p[1], q[1]) < b1
                               and max(p[1], q[1]) > b0 for p, q in linhas), (doc.nome, doc.objetos[k].anotacao.texto)
    assert vistos >= 8


def test_formas_das_rodadas_de_23_12():
    """Paredes de 20, H = 265, C30, c = 4,5 (2.º oráculo de formas, lido nas folhas do programa de referência): viga-parede
    ø16 com ganchos de 21; horizontal interna 30/391/30; vertical 212/11; arranque de 74,5 (75 em cm inteiro) e 11;
    cantos de 212 e 70; mísula do fundo na bitola do fundo (ø8, pontas de 24) e laço na da vertical."""
    enc = [ar.Encontro("PAR.1", 0.10, 0.20, True, False), ar.Encontro("PAR.2", 3.90, 0.20, True, False)]
    g = ar.GeometriaParede("PAR.3", True, True, 4.00, 0.20, 2.65, 0.20, 0.15, 2.50, 0.20, enc)
    h = dp.Barra(6.3, 0.10)
    pos = {p.papel: p for p in ar.armar_parede(g, ar.BarrasParede(h, h, h, h, dp.Barra(8.0, 0.10), 16.0, 2, 2), 0.045,
                                               30.0).posicoes}
    interna = [p.pernas for p in ar.armar_parede(g, ar.BarrasParede(h, h, h, h, h, 16.0, 2, 2), 0.045, 30.0).posicoes
               if p.papel == "horizontal"]
    assert pos["viga"].pernas == (21, 391, 21) and interna == [(10, 391, 10), (30, 391, 30)]
    assert pos["vertical"].pernas == (212, 11) and pos["arranque"].pernas == (75, 11)
    assert pos["canto"].pernas == (212,) and pos["arranque_canto"].pernas == (70,)
    assert (pos["misula_fundo"].diametro, pos["misula_fundo"].pernas) == (8.0, (24, 64, 24))
    assert pos["laco"].diametro == 6.3 and pos["laco"].pernas[0] == 11
    assert [pos[k].quantidade for k in ("horizontal", "misula_fundo", "laco", "vertical", "arranque")] == [23, 36, 36, 72, 36]


@pytest.mark.parametrize("s, n", [(0.10, 23), (0.15, 15), (0.20, 12)])
def test_horizontais_ate_o_topo_da_parede(s, n):
    """H = 2,65, c = 4,5, 2 + 2 camadas de ø16 a cada 5 cm: entre a camada de baixo e a de cima ficam
    265 − 9 − 2·5 − 1,6 = 244,4 cm. c/10: 23 barras e 14,4 cm no topo. c/15: 15 barras deixariam 19,4 cm (< 20);
    c/20: 11 barras deixariam 24,4 cm, acima dos 20 cm da NBR 6118:2023, 20.1; com 12 ficam 4,4 cm."""
    enc = [ar.Encontro("PAR.1", 0.10, 0.20, True, False), ar.Encontro("PAR.2", 3.90, 0.20, True, False)]
    g = ar.GeometriaParede("PAR.3", True, True, 4.00, 0.20, 2.65, 0.20, 0.15, 2.50, 0.20, enc)
    v, h = dp.Barra(6.3, 0.10), dp.Barra(10.0, s)
    pos = ar.armar_parede(g, ar.BarrasParede(h, h, v, v, v, 16.0, 2, 2), 0.045, 30.0).posicoes
    assert {p.por_grupo for p in pos if p.papel == "horizontal"} == {n}


def test_memoria_do_reservatorio(desenhos):
    from estructo.aplicacoes import memorias as mm
    m = mm.memoria_do_documento(desenhos[0]["RES1 - Fôrma"])
    assert m.elemento == "Reservatório RES1"
    assert {"Células", "Tampa e fundo", "Paredes no próprio plano (viga-parede)"} <= {s.titulo for s in m.secoes}
    assert "piscina" not in str(m.para_dict()).lower()
    assert "1,0 % da rigidez à torção" in str(m.para_dict()) and "levados ao eixo" in str(m.para_dict())


def test_capacidade_na_memoria_com_fundos_em_desnivel():
    """AUD (24/12/2026): a lâmina de cada célula é até o fundo dela. Células de 3,00 × 3,60 e 4,40 × 3,60 m, lâmina de 2,00 m;
    o fundo da segunda sobe 0,50 m: 10,80 × 2,00 = 21,6 m³ e 15,84 × 1,50 = 23,76 m³; total 45,36 m³. Com a lâmina do fundo
    mais baixo nas duas daria 53,28 m³."""
    import copy

    from test_reservatorio_rs1 import lancar, tampa_10

    from estructo.piscinas import memoria_piscina as mpi
    from estructo.piscinas import modelo as pm
    e, pav, pis = lancar(tampa_10("Apoiado, 2 células desiguais"))
    laje = pav.lajes[0]
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    corte = x0 + 0.20 + 3.00 + 0.10                                    # o eixo da divisória
    rasa = copy.deepcopy(laje)
    rasa.id, rasa.nome = "rasa", "LR2"
    laje.contorno = [(x0, y0), (corte, y0), (corte, y1), (x0, y1)]
    rasa.contorno = [(corte, y0), (x1, y0), (x1, y1), (corte, y1)]
    rasa.rebaixo -= 0.50
    pav.lajes.append(rasa)
    pis.lajes.append(rasa.id)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.40)
    linhas, total = mpi.capacidade(ent)
    assert [round(a, 3) for a, _h, _v in linhas] == [10.80, 15.84]
    assert [v for _a, _h, v in linhas] == pytest.approx([21.60, 23.76], rel=1e-4) and total == pytest.approx(45.36, rel=1e-4)
