"""P.6a4d2b: documento de desenho da viga alavanca (arranjo do SapataCalc desenho_alavanca). Caso de
test_aplicacao_alavanca (oráculos à mão lá): N1 topo 4 × [70, 420, 70] C = 560; N2 fundo 2 × [19, 420, 19] C = 458;
N3 pele 4 × 420; N4 costura 4 × 189; N5 30 estribos 20 × 70; N6 30 grampos; N7 principal 9 × [15, 250, 15] C = 280
a 15; N8 distribuição 17 × 130 a 15. Sapata do P2: 1,20 × 1,20 × 0,50, c = 5 cm, ø10 8 barras por direção:
reta 120 − 10 = 110; perna 50 − 10 = 40 nas paralelas a x (C = 190) e 40 − 2 × 1,0 = 38 nas paralelas a y, que ficam
sobre as primeiras (C = 186, sapata.detalhar, D-423); numeradas depois da viga (D-156): N9, N10.
"""
import math

import pytest

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import alavanca_desenho as ad
from estructo.aplicacoes import sapata as sp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from tests.test_aplicacao_alavanca import _dados

S = (1.20 - 0.10 - 0.010) / 7


def _s2(**kw):
    base = dict(nome="S2", B=1.2, L=1.2, h=0.50, cobrimento=0.05, aco="50A",
                pilares=[("P2", [(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)])],
                malhas={"inferior_x": sp.Malha(10.0, 8, S), "inferior_y": sp.Malha(10.0, 8, S)})
    base.update(kw)
    return sp.SapataDados(**base)


def _ferros(doc):
    return {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _nivel(doc, nivel, tipo):
    return [o.primitiva for o in doc.objetos if o.nivel == nivel and o.primitiva is not None
            and o.primitiva.tipo == tipo]


def _caixa(pontos):
    xs, ys = zip(*pontos)
    return min(xs), min(ys), max(xs), max(ys)


def test_um_ferro_por_posicao_e_tabela_consolidada():
    doc = ad.documento(_dados(), _s2())
    assert (doc.tipo, doc.escala, doc.nome) == ("armadura_fundacao", 25, "VA1") and dd.validar(doc) == []
    ps = {p.marca: p for p in rf.posicoes(doc, "VA1")}
    assert sorted(ps) == list(range(1, 11))
    longas = {m: (ps[m].quantidade, ps[m].comprimento_cm) for m in (1, 2, 3, 4, 7, 8, 9, 10)}
    # S2 (120 × 120 × 50, c = 5, ø10): reta 120 − 10 = 110; 1ª camada perna 50 − 10 = 40 → C = 190; 2ª camada
    # perna 40 − 2 × 1,0 = 38 (D-423, padrão das pranchas 004/006) → C = 186
    assert longas == {1: (4, 560), 2: (2, 458), 3: (4, 420), 4: (4, 189), 7: (9, 280), 8: (17, 130), 9: (8, 190),
                      10: (8, 186)}
    assert (ps[7].espacamento_cm, ps[8].espacamento_cm) == (15, 15)
    # estribo e grampo: quantidade do domínio, C na convenção do editor (D-155), o mesmo da chamada
    fs = _ferros(doc)
    assert (ps[5].quantidade, ps[6].quantidade) == (30, 30)
    assert (fs[5].tipo, fs[6].tipo, fs[5].uso, fs[6].uso) == ("estribo", "grampo", "estribo", "estribo")
    for m in (5, 6):
        assert fdz.texto_chamada(fs[m]).endswith(f"C={ps[m].comprimento_cm}")
    assert rf.conferir(doc) == []
    # a principal e a distribuição com a faixa na planta; as longitudinais com a quantidade
    assert fs[7].faixa is not None and fs[8].faixa is not None and fs[1].faixa is None and fs[1].quantidade == 4
    textos = [t.texto for m in (1, 7, 8) for t in fdz.representacao(fs[m], doc.escala, "familia").textos]
    assert doc.aplicacao["formato"] == "familia"
    assert {"9 N7 C/15", "17 N8 C/15", "9 N7 ø 12,5 C/15 C=280", "17 N8 ø 8 C/15 C=130", "4 N1 ø 16 C=560"} <= set(textos)


def test_sem_sapata_do_p2_e_marcas_seguidas():
    doc = ad.documento(_dados())
    assert sorted(_ferros(doc)) == list(range(1, 9)) and dd.validar(doc) == []
    # sem pele, costura e grampos: a numeração encolhe
    doc = ad.documento(_dados(pele=None, costura=0.0, estribos_vao=av.EstribosTrecho(0.20, 2)))
    assert sorted(_ferros(doc)) == list(range(1, 6))


def test_faixas_da_sapata_de_divisa_na_planta():
    # principal (paralela a A1): coordenadas x = 5 + 0,625 + 15k cm, k = 0..8 → 5,625 a 125,625; faixa abaixo da
    # sapata (y < −1,30). Distribuição (paralela a B1): y = −130 + 5,4 + 15k → −124,6 a 115,4; faixa além da divisa
    fs = _ferros(ad.documento(_dados()))
    (x0, y0), (x1, y1), s, n = fs[7].faixa
    assert (x0, x1, s, n) == pytest.approx((0.05625, 1.25625, 0.15, 9)) and y0 == y1 < -1.30
    (x0, y0), (x1, y1), s, n = fs[8].faixa
    assert (y0, y1, s, n) == pytest.approx((-1.246, 1.154, 0.15, 17)) and x0 == x1 < 0


def test_niveis_das_barras_na_viga():
    # topo: z = 80 − 5 − 0,8 − 0,8 = 73,4; fundo: 5 + 0,8 + 0,8 = 6,6; 4 barras em bw − 2(c + øt) − øl = 30 − 11,6 −
    # 1,6 = 16,8 → u = −8,4, −2,8, 2,8, 8,4. Pele: base = 5 + 0,8 + 1,6 = 7,4, altura = 80 − 14,8 = 65,2 → 2 por face
    # em 7,4 + 65,2/3 = 29,133 e 51,267; costura (2 por face) nos meios dos 3 vãos de cima para baixo, de 2 em 2 de 3:
    # meios 18,267, 40,2, 62,133 → índices 0 e 1 da lista decrescente → 51,267... (62,133 e 40,2)
    d = _dados()
    t = {p.tipo: p for p in av.detalhar(d)[0]}
    nv = ad.niveis(d, t)
    (zt, us), = nv["topo"]
    assert zt == pytest.approx(0.734) and us == pytest.approx([-0.084, -0.028, 0.028, 0.084])
    assert nv["fundo"][0][0] == pytest.approx(0.066)
    assert nv["pele"] == pytest.approx([0.074 + 0.652 / 3, 0.074 + 2 * 0.652 / 3])
    assert nv["costura"] == pytest.approx([0.074 + 1.5 * 0.652 / 3, 0.074 + 2.5 * 0.652 / 3])


def test_corte_longitudinal_e_estribos():
    doc = ad.documento(_dados())
    # 30 estribos em pé de c a hv − c (70 cm) e as zonas cotadas "15 N5 C/9" e "15 N5 C/18" (s 10 e 20 escritos
    # como o SapataCalc: o s do dimensionamento para baixo; aqui a cota mostra o s pedido, 10 e 20)
    ramos = [p for p in _nivel(doc, ad.N_BARRA, "Linha") if abs(math.dist(*p.pontos) - 0.70) < 1e-9
             and abs(p.pontos[0][0] - p.pontos[1][0]) < 1e-12]
    assert len(ramos) >= 30
    cotas = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]
    assert {"15 N5 C/10", "15 N5 C/20", "z = 400"} <= set(cotas)
    assert {"CORTE LONGITUDINAL", "CORTE A-A", "CORTE B-B"} <= set(_textos(doc))
    # barra do topo em U invertido de xend − 2c = 4,20 m; perna no corte pelo eixo, de z = 73,4 até a face de baixo
    # c = 5 (perna externa hv − 2c = 70): 0,734 − 0,05 = 0,684
    topo = [p for p in _nivel(doc, ad.N_BARRA_SUP, "Polilinha") if len(p.pontos) == 4
            and abs(math.dist(p.pontos[1], p.pontos[2]) - 4.20) < 1e-9]
    assert len(topo) == 1 and math.dist(*topo[0].pontos[:2]) == pytest.approx(0.684)


def test_arranjo_sem_sobreposicao():
    doc = ad.documento(_dados(), _s2())
    secoes = [_caixa(p.pontos) for p in _nivel(doc, ad.N_SECAO, "Polilinha")]
    # B-B (largura A1 = 2,60) à direita da planta (que vai até a sapata do P2, x = 4,75)
    bb = next(c for c in secoes if abs(c[2] - c[0] - 2.60) < 1e-9)
    assert bb[0] > 4.75
    # longitudinal (4,75 de comprimento com a S2 passando da viga) abaixo da planta e dos croquis do B-B
    lg = next(c for c in secoes if abs(c[2] - c[0] - 4.75) < 1e-9)
    fs = _ferros(doc)
    assert lg[3] < min(y for m in (7, 8) for _, y in fs[m].pontos)
    # croquis das longitudinais abaixo do corte, começando em x = c
    for m in (1, 2, 3, 4):
        cx = _caixa(fs[m].pontos)
        assert cx[3] < lg[1] and cx[0] == pytest.approx(0.05, abs=0.01)
    # A-A (0,30 × 0,80) à direita do longitudinal; estribo e grampo à direita dele
    aa = next(c for c in secoes if abs(c[2] - c[0] - 0.30) < 1e-9 and abs(c[3] - c[1] - 0.80) < 1e-9)
    assert aa[0] > lg[2] and _caixa(fs[5].pontos)[0] > aa[2] and _caixa(fs[6].pontos)[0] > _caixa(fs[5].pontos)[2]
    # sapata do P2 abaixo de tudo
    assert max(y for m in (9, 10) for _, y in fs[m].pontos) < min(_caixa(fs[m].pontos)[1] for m in range(1, 9))


def test_titulo_notas_e_avisos():
    doc = ad.documento(_dados(n_topo=0, n_fundo=0), _s2())
    textos = _textos(doc)
    assert "VIGA ALAVANCA VA1 + SAPATA DE DIVISA" in textos and "NOTAS:" in textos
    assert any("sem barras do topo nem do fundo" in s for s in textos)
    assert "S2" in textos
    # uma tabela e um resumo só (os da S2 saem)
    assert len([o for o in doc.objetos if o.tabela is not None]) == 2


def test_cortes_e_marcas_unicos_na_prancha():
    # revisão do P.6a4d2b: os cortes da sapata do P2 são C-C e D-D; cada título uma vez, cada letra de marca duas
    # vezes na planta da S2 (A e B do corte longitudinal também duas: em cima e embaixo)
    textos = _textos(ad.documento(_dados(), _s2()))
    titulos = [s for s in textos if s.startswith("CORTE")]
    assert sorted(titulos) == ["CORTE A-A", "CORTE B-B", "CORTE C-C", "CORTE D-D", "CORTE LONGITUDINAL"]
    assert [textos.count(k) for k in "ABCD"] == [2, 2, 2, 2]


def test_pilar_da_sapata_do_p2_tem_de_ser_o_p2_da_viga():
    outro = [("P7", [(-0.4, -0.1), (0.4, -0.1), (0.4, 0.1), (-0.4, 0.1)])]
    with pytest.raises(ValueError, match="não é o P2"):
        ad.documento(_dados(), _s2(pilares=outro))
    girado = [("P2", [(-0.15, -0.10), (0.15, -0.10), (0.15, 0.10), (-0.15, 0.10)])]
    with pytest.raises(ValueError, match="não é o P2"):
        ad.documento(_dados(), _s2(pilares=girado))
    deslocado = [("P2", [(0.05, -0.15), (0.35, -0.15), (0.35, 0.15), (0.05, 0.15)])]     # 20 cm fora do centro
    with pytest.raises(ValueError, match="centro da sapata"):
        ad.documento(_dados(), _s2(pilares=deslocado))
    dois = _s2(pilares=_s2().pilares + [("P9", [(0.3, 0.3), (0.4, 0.3), (0.4, 0.4), (0.3, 0.4)])])
    with pytest.raises(ValueError, match="um pilar só"):
        ad.documento(_dados(), dois)


def test_sapata_do_p2_que_invade_a_de_divisa():
    with pytest.raises(ValueError, match="invade"):
        ad.documento(_dados(z=1.70), _s2())          # x_P2 = 1,85; borda da S2 em 1,25 < B1 = 1,40


def test_dados_gravados_e_refazer_com_desfazer():
    d = _dados()
    doc = ad.novo(d, _s2())
    assert doc.aplicacao["tipo"] == "alavanca" and len(doc.aplicacao["objetos"]) == len(doc.objetos)
    volta = dd.de_dict(dd.para_dict(doc))
    assert av.de_dict(volta.aplicacao["dados"]) == d and sp.de_dict(volta.aplicacao["sapata2"]) == _s2()
    assert ad.validar_aplicacao(volta.aplicacao) == []
    assert ad.validar_aplicacao({**volta.aplicacao, "escala": 30}) and ad.validar_aplicacao({"tipo": "sapata"})
    with pytest.raises(ValueError, match="desconhecidos"):
        av.de_dict({**av.para_dict(d), "x": 1})
    h = cd.HistoricoDocumento(doc)
    # n_topo 4 → 5
    assert h.executar(ad.refazer(doc, _dados(n_topo=5), None, 50))
    ps = {p.marca: p for p in rf.posicoes(doc, "VA1")}
    assert ps[1].quantidade == 5 and sorted(ps) == list(range(1, 9)) and doc.escala == 50
    h.desfazer()
    ps = {p.marca: p for p in rf.posicoes(doc, "VA1")}
    assert ps[1].quantidade == 4 and sorted(ps) == list(range(1, 11)) and doc.escala == 25
    with pytest.raises(cd.ComandoRecusado):
        ad.refazer(doc, _dados(z=1.70), _s2())


def test_cotas_nunca_de_cabeca_para_baixo():
    doc = ad.documento(_dados(), _s2())
    for o in doc.objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada":
            (x1, y1), (x2, y2), _ = o.anotacao.pontos
            assert x2 > x1 - 1e-12 and (abs(x2 - x1) > 1e-12 or y2 > y1)


def test_secao_da_viga_como_no_detalhe_de_vigas():
    """Pedido do Eng. Rodrigo (21/11/2026): fora do modo SapataCalc, a seção da viga alavanca é idêntica à do detalhe
    de vigas, com o estilo das chamadas. Oráculo à mão: estribo ø8 com o raio de dobra real no eixo (pino 3ø = 24 mm,
    NBR 6118:2023 Tabela 9.2): 12 + 4 = 16 mm; 4 ramos no vão = 2 estribos entrelaçados (A-A), 2 ramos na sapata = 1
    (B-B): 3 contornos fechados de 4 cantos em arco; sem os traços do gancho. Barras em círculo cheio de 1 mm de papel:
    raio 0,5 mm × 25 = 12,5 mm. Chamadas «4» «ø 16» do topo e «2» «ø 16» do fundo, em palavras separadas."""
    from dataclasses import replace
    doc = ad.documento(replace(_dados(), compativel_sapatacalc=False), _s2())
    # o estribo no layer FERRO, como os outros cortes da fundação (Eng. Rodrigo, 21/11/2026)
    est = [p for p in _nivel(doc, ad.N_BARRA, "Polilinha") if p.fechada and len(p.pontos) == 37]
    assert len(est) == 3
    for p in est:                                       # canto de baixo à direita: arco de raio 16 mm
        xb = max(x for x, _ in p.pontos)
        yb = min(y for _, y in p.pontos)
        cx, cy = xb - 0.016, yb + 0.016
        assert all(abs(math.hypot(x - cx, y - cy) - 0.016) < 1e-9 for x, y in p.pontos[:9])
    pontos = _nivel(doc, ad.N_PONTOS, "Círculo")
    assert pontos and all(abs(c.raio - 0.0125) < 1e-12 for c in pontos)
    cheios = [o for o in doc.objetos if o.nivel == ad.N_PONTOS and o.anotacao is not None
              and o.anotacao.padrao_hachura == "Sólida"]
    assert len(cheios) == len(pontos)
    textos = [o.anotacao.texto for o in doc.objetos if o.nivel == ad.N_TEXTOS_ARMACAO and o.anotacao is not None]
    assert textos[-4:] == ["4", "ø 16", "2", "ø 16"]
    assert _nivel(doc, ad.N_CHAMADA_SECAO, "Linha")
    assert dict(((n.numero, n.nome) for n in doc.niveis))[ad.N_CHAMADA_SECAO].endswith("(tracejada TQS)")


def test_costura_simetrica_com_bitola_maior_quando_bate_no_gancho():
    """Regra do Eng. Rodrigo (21/11/2026): a costura vai simétrica nos vãos da pele; se a simétrica cai no gancho do
    fundo, menos barras por face com bitola maior, área ≥ a de cálculo. Oráculo à mão (c 5, øt 8, øl 16 mm, hv 80,
    pele 4 por face): base = 5 + 0,8 + 1,6 = 7,4 cm; altura útil 65,2; meios dos 5 vãos 13,92 / 26,96 / 40,0 / 53,04 /
    66,08. Costura 2,0 cm²: 1,0 cm² por face → 2 ø10 por face, nos vãos 2 e 4
    de cima → 26,96 e 53,04; a ponta da perna do fundo (gancho de 19) é 7,4 − 0,8 + 19 = 25,6, mais (1,6 + 1,0)/2 = 1,3
    e a folga vertical de 2 cm (NBR 6118:2023 18.3.2.2) = 28,9 > 26,96: não cabe. Com 1 por face: ø12,5 (1,23 ≥ 1,0)
    no vão do meio, 40,0 ≥ 7,4 − 0,8 + 19 + (1,6 + 1,25)/2 + 2 = 29,0."""
    from dataclasses import replace
    d = replace(_dados(), compativel_sapatacalc=False, pele=av.ArranjoBarras(10.0, 4))
    pos, _ = av.detalhar(d)
    pt = {p.tipo: p for p in pos}
    assert (pt["costura"].phi, pt["costura"].quantidade) == (12.5, 2)
    nv = ad.niveis(d, pt)
    assert nv["pele"] == pytest.approx([0.2044, 0.3348, 0.4652, 0.5956], abs=1e-4)
    assert nv["costura"] == pytest.approx([0.400], abs=1e-4)
    # no modo SapataCalc, nada muda: 2 ø10 por face
    pc = {p.tipo: p for p in av.detalhar(_dados())[0]}
    assert (pc["costura"].phi, pc["costura"].quantidade) == (10.0, 4)


def test_simbolo_de_corte_do_be25():
    """Símbolo de corte igual ao dos blocos (BE25, 21/11/2026): traço de 9 mm de papel e triângulo vazado de 3 mm na
    ponta; em 1:25, 9 mm = 0,225 m e 3 mm = 0,075 m."""
    from dataclasses import replace
    doc = ad.documento(replace(_dados(), compativel_sapatacalc=False), _s2())
    tri = [p for p in _nivel(doc, ad.N_CORTE, "Polilinha") if p.fechada and len(p.pontos) == 3]
    assert tri
    xs, ys = zip(*tri[0].pontos)
    assert sorted([round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6)]) == [0.075, 0.075]
    assert any(abs(math.dist(*p.pontos) - 0.225) < 1e-9 for p in _nivel(doc, ad.N_CORTE, "Linha"))
