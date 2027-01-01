"""U.13c: desenho da armação do pilar no modelo da prancha do escritório (`aplicacoes.pilar_desenho`).

Oráculo: o arranjo da prancha-modelo (pilar 30 × 14, c = 2,5 cm, 4 φ10, estribo φ5 c/12, lances de 335, 315 e 190 cm
com 80 cm de prolongamento), com a armação refeita à mão (U.13a), e arranque com 35 cm de embutimento. Desde a resposta
da D-311 (Eng. Rodrigo, 15/11/2026: desenho idêntico à prancha), o arranque são as barras do 1º lance, com gancho de
20 cm no pé, e cada lance tem um só estribo rebatido e uma só faixa; a primeira versão deste teste (arranque curto de
75 cm e um segundo estribo para o traspasse) mudou por isso, não por erro de conta:
- arranque N1: 20 + 35 + 335 + 40 = 430 cm; estribos N2 (C = 85, teste do U.13a); longitudinais N3 = 315 + 40 = 355,
  N4 = 190 + 80 = 270;
- estribos: o TER não tem emenda no pé (o arranque o atravessa): ⌈335/12 = 27,9⌉ = 28; COB1 e COB2 com 8 no traspasse
  a cada 6,7 cm (U.13a, 9.5.2.4) mais o resto a cada 12: COB1 8 + ⌈275/12 = 22,9⌉ = 31; COB2 8 + ⌈(270 − 40)/12 =
  19,2⌉ = 28; total 87;
- textos: título "P39 Lances 1 - 3", níveis SUB, TER, COB1 e COB2, pés-direitos 335, 315 e 190, as seções
  "4 N1 ø 10", "4 N3 ø 10" e "4 N4 ø 10", gancho 20 e embutimento 35 do arranque, o adensamento "8 c/6.7 no
  traspasse", as medidas internas do estribo 25 e 9 e as escalas 1:25 e 1:50.
"""
import math

import pytest

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.pilares import armacao as ar


def _lances(n=4):
    return [ar.LanceArmacao("TER", 0.00, 3.35, 0.30, 0.14, n, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, n, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, n, 10.0, 5.0, 0.12)]


def _doc():
    ls = _lances()
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    return ls, arm, pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.35)


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None]


def test_chamadas_e_textos_a_mao():
    _ls, _arm, doc = _doc()
    chamadas = sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in _ferros(doc))
    assert chamadas == sorted([
        "4 N1 ø 10 C=430", "4 N3 ø 10 C=355", "4 N4 ø 10 C=270",
        "28 N2 ø 5 C/12 C=85", "31 N2 ø 5 C/12 C=85", "28 N2 ø 5 C/12 C=85"])
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    assert {"P39 Lances 1 - 3", "SUB", "TER", "COB1", "COB2", "335", "315", "190", "4 N1 ø 10", "4 N3 ø 10",
            "4 N4 ø 10", "20", "35", "8 c/6.7", "no traspasse", "25", "9", "1:25", "1:50"} <= textos
    assert sum(1 for t in textos if "traspasse" in t) == 1
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                   and o.anotacao.tipo == "Cota alinhada")
    assert cotas == ["14", "14", "14", "30", "30", "30"]


def test_elevacao_nas_cotas_do_edificio():
    """Barras em pé nas cotas do edifício (x da elevação em 85 mm × 0,05 = 4,25 m, antes 101 mm: mais perto da cota do
    pé-direito, pedido de 15/11/2026; lances pares afastados 2 mm de papel, 0,10 m em 1:50). Arranque (TER, x = 4,15): do fundo do embutimento, −0,35 m, com o gancho de 0,20 m para a direita,
    até −0,35 + (430 − 20)/100 = 3,75 m (o topo do TER mais o traspasse). COB1 (x = 4,25) de 3,35 a 3,35 + 3,55 = 6,90 m;
    COB2 (x = 4,15) de 6,50 a 6,50 + 2,70 = 9,20 m. Uma faixa por lance, do nível de baixo ao de cima (no último, ao
    topo da barra), com a quantidade do lance."""
    _ls, _arm, doc = _doc()
    fs = {f.marca: f for f in _ferros(doc) if f.faixa is None}
    assert [tuple(p) for p in fs[1].pontos] == [pytest.approx(p) for p in [(4.35, -0.35), (4.15, -0.35), (4.15, 3.75)]]
    assert [tuple(p) for p in fs[3].pontos] == [pytest.approx(p) for p in [(4.25, 3.35), (4.25, 6.90)]]
    assert [tuple(p) for p in fs[4].pontos] == [pytest.approx(p) for p in [(4.15, 6.50), (4.15, 9.20)]]
    faixas = sorted((f.faixa[0][1], f.faixa[1][1], f.faixa[2], f.faixa[3]) for f in _ferros(doc) if f.faixa)
    assert faixas == [pytest.approx(v) for v in [(0.0, 3.35, 0.12, 28), (3.35, 6.50, 0.12, 31),
                                                 (6.50, 9.20, 0.12, 28)]]
    linhas = {round(o.primitiva.pontos[0][1], 6) for o in doc.objetos
              if o.nivel == pdz.N_NIVEL and o.primitiva is not None and o.primitiva.tipo == "Linha"}
    assert linhas == {0.0, 3.35, 6.5, 8.4}


def test_tabela_geral_sai_dos_ferros():
    _ls, arm, doc = _doc()
    pos = {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in rf.posicoes(doc, "P39")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in arm.posicoes}
    assert pos[2] == (87, 85, 5.0) and pos[1] == (4, 430, 10.0)
    assert dd.validar(doc) == []
    assert {o.nivel for o in doc.objetos} <= {n for n, _ in pdz.NIVEIS}
    assert doc.tipo == "armadura_pilar" and doc.aplicacao["formato"] == fdz.FORMATO_ESCRITORIO


def test_secao_com_as_barras_do_arranjo():
    """6 barras (3 por face em x, 2 em y): na seção 1:25 (medidas × 2), os eixos a c + φt + φ/2 = 3,5 cm das faces,
    7 cm no desenho: x de 0,07 a 0,53 m (0,60 − 0,07) com a do meio em 0,30; sem o arranjo, recusa."""
    ls = _lances(6)
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    with pytest.raises(ValueError, match="arranjo"):
        pdz.documento("P1", ls, arm, nivel_base="SUB", cobrimento=0.025)
    doc = pdz.documento("P1", ls, arm, nivel_base="SUB", cobrimento=0.025, arranjos=[(3, 2)] * 3)
    xs = sorted({round(o.primitiva.pontos[0][0], 6) for o in doc.objetos
                 if o.nivel == pdz.N_BARRA_CORTE and o.primitiva is not None})
    assert xs == pytest.approx([0.07, 0.30, 0.53])
    assert sum(1 for o in doc.objetos if o.nivel == pdz.N_BARRA_CORTE) == 18
    with pytest.raises(ValueError, match="arranjo"):
        pdz.documento("P1", ls, arm, nivel_base="SUB", cobrimento=0.025, arranjos=[(2, 2)] * 3)


def test_embutimento_vem_da_armacao():
    """Sem o embutimento no desenho, vale o da armação (o N1 não some da tabela); um embutimento diferente é recusado."""
    ls, arm, _ = _doc()
    doc = pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025)
    assert 1 in {p.marca for p in rf.posicoes(doc, "P39")}
    with pytest.raises(ValueError, match="embutimento"):
        pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.50)


def test_exporta_dxf():
    from estructo.desenho import dxf_documento as dx
    _ls, _arm, doc = _doc()
    dxf, _rel = dx.exportar(doc)
    textos = [e.dxf.text for e in dxf.modelspace() if e.dxftype() == "TEXT"]
    assert "4 N1 ø 10 C=430" in textos and "P39 Lances 1 - 3" in textos and "28 N2 C/12" in textos


def test_estribo_alto_nao_cobre_a_secao():
    """Pilar 20 × 40 (estribo 15 × 35; a chamada vai embaixo, em duas linhas, desde 15/11/2026): lance baixo de 1 m (o estribo vai
    ao lado da seção) e lance de 3 m (embaixo dela). Em nenhum dos dois a caixa do estribo com a chamada encosta na
    seção com o texto "4 Nk ø 12.5" das longitudinais (achado do Emitir no edifício-modelo)."""
    from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO as FE
    from estructo.desenho.ferro_desenho import representacao, texto_chamada
    ls = [ar.LanceArmacao("TER", 0.0, 1.0, 0.20, 0.40, 4, 12.5, 5.0, 0.15),
          ar.LanceArmacao("COB", 1.0, 4.0, 0.20, 0.40, 4, 12.5, 5.0, 0.15)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    doc = pdz.documento("P1", ls, arm, nivel_base="FUN", cobrimento=0.025)
    mm = 0.05

    def caixa_texto(t, centro_base):
        w, h = len(t.texto) * 0.8 * t.altura_texto * mm, t.altura_texto * mm
        c, s = math.cos(t.angulo), math.sin(t.angulo)
        px, py = t.pontos[0]
        us = (-w / 2, w / 2) if centro_base else (0.0, w)
        pts = [(px + c * u - s * v, py + s * u + c * v) for u in us for v in (0.0, h)]
        return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)

    def junta(a, b):
        return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])

    def cruza(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    for la in ls:
        rotulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto.startswith("4 N")
                      and o.anotacao.pontos[0][1] > la.cota_base - 1.0 and o.anotacao.pontos[0][1] < la.cota_topo)
        forma = [o.primitiva for o in doc.objetos if o.nivel == pdz.N_FORMA and o.primitiva is not None
                 and la.cota_base - 1.0 < o.primitiva.pontos[0][1] < la.cota_topo]
        xs = [p[0] for pr in forma for p in pr.pontos]
        ys = [p[1] for pr in forma for p in pr.pontos]
        secao = junta((min(xs), min(ys), max(xs), max(ys)), caixa_texto(rotulo, False))
        est = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"
                   and o.ferro.faixa[0][1] == pytest.approx(la.cota_base))
        cx = (min(p[0] for p in est.pontos), min(p[1] for p in est.pontos),
              max(p[0] for p in est.pontos), max(p[1] for p in est.pontos))
        cham = texto_chamada(est, formato=FE)
        # a chamada vai embaixo do croqui em duas linhas (pedido de 15/11/2026, D-355): as duas entram na caixa
        partes = [t for t in representacao(est, 50, formato=FE).textos if t.texto in cham and t.angulo == 0.0]
        assert len(partes) == 2 and " ".join(t.texto for t in partes) == cham
        caixa = cx
        for t in partes:
            caixa = junta(caixa, caixa_texto(t, True))
        assert not cruza(secao, caixa), la.nivel


def test_grampos_desenhados_e_na_tabela():
    """Pilar 30 × 60 com 2 × 4 φ12,5 (arranjo no lance): 2 grampos de 25 cm por camada (oráculo em
    test_pilar_armacao.test_grampos_pela_18_2_4), 26 camadas → chamada "2x26 N2 ø 5 C/15" e 52 na tabela geral, igual
    à da armação; o arranjo do desenho vem do lance."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    doc = pdz.documento("P2", ls, arm, nivel_base="FUN", cobrimento=0.025)
    g = [f for f in _ferros(doc) if f.tipo == "grampo"]
    assert len(g) == 1 and fdz.texto_chamada(g[0], formato=fdz.FORMATO_ESCRITORIO).startswith("2x26 N2 ø 5 C/15 C=")
    pos = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "P2")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm) for p in arm.posicoes} and pos[2][0] == 52
    assert dd.validar(doc) == []


def test_secao_que_diminui_esperas_na_elevacao():
    """U.13e2a (oráculo em test_pilar_armacao.test_reducao_de_secao_com_esperas): L1 30 × 60 e L2 25 × 50, 4 φ10.
    As barras de L1 (C = 297) vão de 0 a 2,97 m; as de L2 (C = 438) descem 0,58 m: de 2,42 a 6,80 m (sobreposição de
    2,42 a 2,97 = 55 cm, o traspasse). O adensamento "8 c/9.2 no traspasse" fica no meio da sobreposição:
    2,42 + 0,275 = 2,695 m. Cada seção com as suas cotas."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    doc = pdz.documento("P6", ls, arm, nivel_base="FUN", cobrimento=0.025)
    retos = sorted((f.pontos[0][1], f.pontos[-1][1], f.comprimento_cm) for f in _ferros(doc) if f.tipo == "reto")
    assert retos == [pytest.approx((0.0, 2.97, 297)), pytest.approx((2.42, 6.80, 438))]
    # com «Mais estribos no traspasse», o texto vai ao longo da faixa em duas linhas (pedido de 15/11/2026 13h10, D-356),
    # centrado no meio da sobreposição: o início do texto em pé fica meia largura abaixo de 2,695
    t = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "8 c/9.2")
    assert any(o.anotacao is not None and o.anotacao.texto == "no traspasse" for o in doc.objetos)
    assert t.angulo == pytest.approx(math.pi / 2) and t.pontos[0][1] < 2.695
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                   and o.anotacao.tipo == "Cota alinhada")
    assert cotas == ["25", "30", "50", "60"]
    pos = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "P6")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm) for p in arm.posicoes}


def test_engarrafamento_dobra_na_elevacao():
    """U.13e3b (oráculo em test_pilar_armacao.test_engarrafamento_na_secao_que_diminui): L1 30 × 60 e L2 25 × 55,
    4 φ16, inclinação 1:6. A barra de L1 (C = 366) sobe reta até 3,00 − 0,50 = 2,50 m, desvia 8,28 cm até o nível
    (3,00 m; ao lado da de cima, dentro do estribo, U.13e3b2d) e segue deslocada; o topo fica em
    3,66 − (√(50² + 8,28²) − 50)/100 m. A
    barra de L2 nasce no nível. "+2 na dobra" no início do trecho inclinado."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 16.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 4, 16.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    doc = pdz.documento("P6", ls, arm, nivel_base="FUN", cobrimento=0.025)
    (dobrada,) = [f for f in _ferros(doc) if f.tipo == "generico" and len(f.pontos) == 4]
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = dobrada.pontos
    assert (y0, y1, y2) == pytest.approx((0.0, 2.50, 3.00))
    assert x1 == pytest.approx(x0) and x2 - x1 == pytest.approx(0.0828) and x3 == pytest.approx(x2)
    assert y3 == pytest.approx(3.66 - (math.hypot(50.0, 8.28) - 50.0) / 100.0, abs=1e-4)
    retos = [(f.pontos[0][1], f.comprimento_cm) for f in _ferros(doc) if f.tipo == "reto"]
    assert retos == [pytest.approx((3.00, 380))]
    t = next(o.anotacao for o in doc.objetos if o.anotacao is not None and "dobra" in o.anotacao.texto)
    assert t.texto == "+2 na dobra"


def test_secao_circular_no_desenho():
    """U.13e3c1 (oráculo em test_pilar_armacao.test_pilar_circular): D = 40 cm, 6 φ12,5, estribo φ5 c/15. Cada seção
    tem a cota de 40; o estribo rebatido leva "ø35" e C = 141 da armação; não há grampo."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular"),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular")]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    doc = pdz.documento("P7", ls, arm, nivel_base="FUN", cobrimento=0.025)
    estribos = [f for f in _ferros(doc) if f.tipo == "estribo"]
    assert [f.comprimento_cm for f in estribos] == [141, 141] and not any(f.tipo == "grampo" for f in _ferros(doc))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert textos.count("ø35") == 2
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                   and o.anotacao.tipo == "Cota alinhada")
    assert cotas == ["40", "40"]
    pos = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "P7")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm) for p in arm.posicoes}


def test_bitola_de_canto_no_desenho():
    """U.13e3d (oráculo em test_pilar_armacao.test_bitola_de_canto_diferente): 30 × 60, 4 φ20 nos cantos e 4 φ16, dois
    lances e arranque. Cada seção leva uma chamada por posição, a de canto primeiro ("4 N1 ø 20" e "4 N2 ø 16" no
    arranque, "4 N5 ø 20" e "4 N6 ø 16" em L2); na elevação, uma barra por posição, a das intermediárias 3 mm de papel
    (0,15 m em 1:50) à esquerda da de canto; as cotas do gancho e do embutimento saem uma vez só. A colocação 3D
    separa as duas posições (P.4e3d6)."""
    def lance(nome, z0):
        return ar.LanceArmacao(nome, z0, z0 + 3.00, 0.30, 0.60, 8, 16.0, 5.0, 0.12, arranjo=(2, 4),
                               bitola_canto_mm=20.0)

    ls = [lance("L1", 0.0), lance("L2", 3.0)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    doc = pdz.documento("P8", ls, arm, nivel_base="FUN", cobrimento=0.025)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    import re
    assert [t for t in textos if re.fullmatch(r"\d+ N\d+ ø [\d,]+", t)] == [
        "4 N1 ø 20", "4 N2 ø 16", "4 N5 ø 20", "4 N6 ø 16"]
    assert textos.count("35") == 1 and textos.count("20") == 1
    x = {f.marca: f.pontos[0][0] for f in _ferros(doc) if f.marca in (1, 2, 5, 6)}
    assert x[1] - x[2] == pytest.approx(0.15) and x[5] - x[6] == pytest.approx(0.15)
    # a colocação 3D separa as duas posições (oráculo em test_colisao_pilar.test_bitola_de_canto_em_3d)
    from estructo.colisao import colocacao as co
    longs = [b for b in co.barras_pilar(pdz.de_dados(doc.aplicacao["dados"]))[0] if b.papel == "longitudinal"]
    assert sorted((b.marca, b.bitola) for b in longs) == sorted([(1, 20.0)] * 4 + [(2, 16.0)] * 4 + [(5, 20.0)] * 4
                                                                 + [(6, 16.0)] * 4)


def test_contorno_das_caixas_a_mao():
    """União dos retângulos, anti-horário a partir do vértice de menor (x, y), sem os vértices alinhados: L de pernas
    de 20 cm na caixa 60 × 60 (6 vértices, o reentrante em (0,2; 0,2)) e U de alma 80 × 20 com abas de 50 e 40 cm
    (8 vértices; a aba da direita mais baixa). Retângulos soltos: recusados."""
    def plano(pts):
        return [v for p in pts for v in p]

    assert plano(pdz.contorno_das_caixas([(0.0, 0.0, 0.6, 0.2), (0.0, 0.0, 0.2, 0.6)])) == pytest.approx(
        plano([(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]))
    u = pdz.contorno_das_caixas([(0.0, 0.0, 0.8, 0.2), (0.0, 0.0, 0.2, 0.5), (0.65, 0.0, 0.8, 0.4)])
    assert plano(u) == pytest.approx(plano([(0.0, 0.0), (0.8, 0.0), (0.8, 0.4), (0.65, 0.4), (0.65, 0.2), (0.2, 0.2),
                                            (0.2, 0.5), (0.0, 0.5)]))
    with pytest.raises(ValueError, match="figura só"):
        pdz.contorno_das_caixas([(0.0, 0.0, 0.2, 0.2), (0.5, 0.0, 0.7, 0.2)])


def test_secao_em_l_no_desenho():
    """U.13e3e2 (oráculo da armação em test_pilar_armacao.test_pilar_em_l_com_estribo_por_retangulo): L 60 × 60 de
    pernas de 20 cm, 10 φ12,5, estribo φ5 c/15, dois lances de 3 m. Em cada seção: o contorno de 6 vértices (escala
    1:25, ×2 no documento), os 2 estribos (um por retângulo), as 10 barras, os 4 traços de grampo e as cotas 60 e 60.
    Cada lance rebate os 2 estribos (55 × 15 e 15 × 55, medidas nos textos): o primeiro com a faixa desenhada, o
    segundo contando pela mesma faixa sem a linha. A tabela sai das posições da armação. A colocação 3D recusa."""
    d, e = 0.03625, 0.16375
    barras = ((d, d), (0.30, d), (0.56375, d), (0.56375, e), (0.36375, e), (e, e), (e, 0.36375), (e, 0.56375),
              (d, 0.56375), (d, 0.30))
    caixas = ((0.0, 0.0, 0.60, 0.20), (0.0, 0.0, 0.20, 0.60))
    ls = [ar.LanceArmacao(n, z, z + 3.0, 0.60, 0.60, 10, 12.5, 5.0, 0.15, forma="L", caixas=caixas, barras_xy=barras)
          for n, z in (("L1", 0.0), ("L2", 3.0))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    doc = pdz.documento("P9", ls, arm, nivel_base="FUN", cobrimento=0.025)
    prims = [o.primitiva for o in doc.objetos if o.primitiva is not None]
    pilar = [p for o, p in zip([o for o in doc.objetos if o.primitiva is not None], prims, strict=True)
             if o.nivel == pdz.N_PILAR and p.tipo == "Polilinha"]
    assert [len(p.pontos) for p in pilar] == [6, 6]
    x0, y0 = min(px for px, _ in pilar[0].pontos), min(py for _, py in pilar[0].pontos)
    assert [v for px, py in pilar[0].pontos for v in (px - x0, py - y0)] == pytest.approx(
        [0.0, 0.0, 1.2, 0.0, 1.2, 0.4, 0.4, 0.4, 0.4, 1.2, 0.0, 1.2])
    assert sum(1 for o in doc.objetos if o.primitiva is not None and o.nivel == pdz.N_FORMA) == 4
    assert sum(1 for o in doc.objetos if o.primitiva is not None and o.nivel == pdz.N_BARRA_CORTE) == 20
    assert sum(1 for o in doc.objetos if o.primitiva is not None and o.nivel == pdz.N_FERRO
               and o.primitiva.tipo == "Linha") == 8
    estribos = [f for f in _ferros(doc) if f.tipo == "estribo"]
    assert [(f.faixa_desenhada, f.grupos) for f in estribos] == [(True, 1), (False, 1)] * 2
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    # + a medida «15» em cima do croqui de cada grampo (estribo suplementar como na 011, #513)
    assert textos.count("55") == 4 and textos.count("15") == 6
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                   and o.anotacao.tipo == "Cota alinhada")
    assert cotas == ["60"] * 4
    pos = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "P9")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm) for p in arm.posicoes}
    from estructo.colisao import colocacao as co
    with pytest.raises(ValueError, match="seção em L ou em U nos lances L1, L2"):
        co.barras_pilar(pdz.de_dados(doc.aplicacao["dados"]))


def test_arranque_separado_no_desenho():
    """U.13e3f (oráculo da armação em test_pilar_armacao.test_arranque_separado_do_primeiro_lance): três lances de 3 m,
    4 φ10, embutimento 60 cm. O desenho leva o arranque curto (N1, C = 120) e as barras de L1 começando no nível de
    baixo (C = 340), afastadas 2 mm de papel (0,10 m em 1:50) uma da outra, como as de lances vizinhos; o arranque vai
    do fundo do embutimento (−0,60) até −0,60 + (120 − 20)/100 = 0,40, 40 cm acima do nível (o traspasse no pé de
    L1). Na colocação 3D (T.7j; até então recusada) as duas barras vão nas mesmas cotas."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L3", 6.0, 9.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40, embutimento_arranque=0.60,
                         arranque_junto=False)
    doc = pdz.documento("P10", ls, arm, nivel_base="FUN", cobrimento=0.025)
    fs = _ferros(doc)
    arr = next(f for f in fs if f.marca == 1)
    l1 = next(f for f in fs if f.marca == 3 and abs(f.pontos[0][1]) < 1e-9)
    ys = [py for _, py in arr.pontos]
    assert (min(ys), max(ys)) == (pytest.approx(-0.60), pytest.approx(0.40))
    assert arr.pontos[1][0] - l1.pontos[0][0] == pytest.approx(0.10)
    assert (l1.pontos[-1][1] - l1.pontos[0][1]) == pytest.approx(3.40)
    pos = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "P10")}
    assert pos == {p.numero: (p.quantidade, p.comprimento_cm) for p in arm.posicoes}
    from estructo.colisao import colocacao as co
    barras = co.barras_pilar(pdz.de_dados(doc.aplicacao["dados"]))[0]
    for marca, pe, topo in ((1, -0.60, 0.40), (3, 0.0, 3.40)):
        cotas = [[p[2] for p in b.pontos] for b in barras if b.marca == marca and min(p[2] for p in b.pontos) < 1e-9]
        assert len(cotas) == 4 and all((min(z), max(z)) == (pytest.approx(pe), pytest.approx(topo, abs=0.005)) for z in cotas)
