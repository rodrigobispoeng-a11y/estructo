"""P.6a2a: documento de desenho da sapata (planta, croquis como ferros, tabela, título e notas), no arranjo do
SapataCalc (docs/desenho/REFERENCIA-SAPATACALC.md 3–7). Oráculos à mão no caso B = 2,00 × L = 3,00 × h = 0,60 m,
c = 5 cm, ø12,5: N1 23 barras [50, 190, 50] C = 290; N2 15 barras [49, 290, 49] C = 388 (test_aplicacao_sapata).
"""
import math

import pytest

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferros import massa_linear

PILAR = ("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])


def _dados(**kw):
    base = dict(compativel_sapatacalc=True,  # D-382: regras do SapataCalc
                nome="S1", B=2.0, L=3.0, h=0.60, cobrimento=0.05, aco="50A", pilares=[PILAR],
                malhas={"inferior_x": sp.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                        "inferior_y": sp.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)})
    base.update(kw)
    return sp.SapataDados(**base)


def _doc(**kw):
    return sd.documento(sp.detalhar(_dados(**kw)))


def _ferros(doc):
    return {o.ferro.marca: o for o in doc.objetos if o.ferro is not None}


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_escala_pelo_maior_lado():
    # SapataCalc: 1:25 até 2,00 m de lado, 1:50 acima
    assert sd.escala_padrao(_dados()) == 50 and sd.escala_padrao(_dados(L=2.0)) == 25
    doc = _doc()
    assert (doc.tipo, doc.escala, doc.nome) == ("armadura_fundacao", 50, "S1")
    assert dd.validar(doc) == []


def test_um_ferro_por_posicao_com_a_faixa_da_aplicacao():
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    assert (fdz.quantidade_total(f1), fdz.quantidade_total(f2)) == (23, 15)
    # o U pelas medidas externas dá o C do SapataCalc: eixo 2(50 − 0,625) + (190 − 1,25) + 2 dobras × ø·tan 45° = 290
    (p1, p2) = rf.posicoes(doc, "S1")
    assert (p1.marca, p1.quantidade, p1.comprimento_cm, p1.espacamento_cm) == (1, 23, 290, 13)
    assert (p2.marca, p2.quantidade, p2.comprimento_cm, p2.espacamento_cm) == (2, 15, 388, 13)
    # formato da família (D-149, pedido de 12/11/2026): faixa curta e chamada completa, como o rótulo do SapataCalc
    # (`armacao.Posicao.rotulo`, "23 N1 φ 12,5 C/13 C=290", e `rotulo_curto`, "23 N1 C/13")
    assert doc.aplicacao["formato"] == "familia"
    textos = [t.texto for f in (f1, f2) for t in fdz.representacao(f, doc.escala, "familia").textos]
    assert {"23 N1 C/13", "23 N1 ø 12,5 C/13 C=290", "15 N2 C/13", "15 N2 ø 12,5 C/13 C=388"} <= set(textos)
    # no formato do Estructo (documento desenhado à mão) fica como era
    textos = [t.texto for f in (f1, f2) for t in fdz.representacao(f, doc.escala).textos]
    assert {"23 N1 ø 12.5 C/13", "N1 ø 12.5 C=290", "15 N2 ø 12.5 C/13", "N2 ø 12.5 C=388"} <= set(textos)
    assert rf.conferir(doc) == []


def test_faixas_fora_da_planta_no_eixo_das_barras():
    # t = 2 mm × 50 = 0,10 m. N1 (paralelas a x): faixa à direita em x = 1,00 + 2,0 t = 1,20, da 1ª à última barra:
    # y = ±(150 − 5 − 0,625 − 4,375) cm = ±1,40 m. N2 (paralelas a y): embaixo em y = −(1,50 + 0,20) = −1,70,
    # x = ±(100 − 10) cm = ±0,90 m
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    assert f1.faixa[0] == pytest.approx((1.2, -1.4)) and f1.faixa[1] == pytest.approx((1.2, 1.4))
    assert f1.faixa[2:] == [pytest.approx(0.13), 23]
    assert f2.faixa[0] == pytest.approx((-0.9, -1.7)) and f2.faixa[1] == pytest.approx((0.9, -1.7))


def test_barra_representativa_na_planta():
    # N1: a barra mais perto de meio balanço inferior (−75 cm), fora do pilar: −140 + 5 × 280/22 = −76,36 cm;
    # traço de x = −0,95 a 0,95 (reta de 190 cm) no nível das barras na planta
    doc = _doc()
    linhas = [o.primitiva.pontos for o in doc.objetos if o.nivel == sd.N_BARRA and o.primitiva is not None]
    d = (-140 + 5 * 280 / 22) / 100
    assert any(p == [pytest.approx((-0.95, d)), pytest.approx((0.95, d))] for p in linhas)
    # N2 (paralelas a y): alvo −0,5 × 100 = −50 cm: −90 + 3 × 180/14 = −51,43 cm
    x = (-90 + 3 * 180 / 14) / 100
    assert any(p == [pytest.approx((x, -1.45)), pytest.approx((x, 1.45))] for p in linhas)


def test_croquis_fora_da_planta_e_medidas_dos_trechos():
    doc = _doc()
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    xs1, ys1 = zip(*f1.pontos)
    xs2, ys2 = zip(*f2.pontos)
    # U de N1 com pernas para cima, abaixo da faixa de N2 (y = −1,70) e do texto dela
    assert max(ys1) < -1.7 - 0.2 and max(xs1) - min(xs1) == pytest.approx(1.90 - 0.0125)
    assert max(ys1) - min(ys1) == pytest.approx(0.50 - 0.00625)
    # U de N2 girado (reta ao longo de y), à direita da faixa de N1 (x = 1,20)
    assert min(xs2) > 1.2 + 0.2 and max(ys2) - min(ys2) == pytest.approx(2.90 - 0.0125)
    assert {"50", "190", "49", "290"} <= set(_textos(doc))


def test_tabela_resumo_titulo_e_notas():
    doc = _doc()
    tabs = [o.tabela for o in doc.objetos if o.tabela is not None]
    assert [(t.tipo, t.elemento, t.perdas) for t in tabs] == [("ferros", "S1", 0.0), ("resumo", "S1", 0.0)]
    # resumo sem perdas, como o SapataCalc: 23 × 2,90 + 15 × 3,88 = 124,9 m de ø12,5
    r = rf.resumo(doc, "S1", 0.0)
    (lin,) = r.linhas
    assert lin.comprimento_m == pytest.approx(124.9)
    assert lin.peso_kgf == pytest.approx(124.9 * 7850 * math.pi * 0.0125 ** 2 / 4)
    assert lin.peso_kgf == pytest.approx(124.9 * massa_linear(12.5))
    textos = _textos(doc)
    assert "S1" in textos and "(ESCALA 1:50)" in textos and "NOTAS:" in textos
    assert "Cobrimento c = 5 cm. Medidas em cm." in textos
    assert "Arranques dos pilares não detalhados." in textos
    # a tabela fica abaixo e à direita: não cruza a planta nem as faixas
    assert all(t.origem[1] < -1.7 and t.origem[0] > 1.2 for t in tabs)


def test_trapezoidal_plataforma_pela_folga_e_avisos_nas_notas():
    # B = L = 2,40, h0 = 0,25; pilar 40 × 40 + folga 5 cm: plataforma de −0,25 a 0,25; arestas dos cantos até ela
    m = sp.Malha(12.5, 13, 0.18)
    dados = _dados(B=2.4, L=2.4, h0=0.25, folga=0.05,
                   malhas={"inferior_x": m, "inferior_y": m, "superior_x": m})
    doc = sd.documento(sp.detalhar(dados))
    polis = [o.primitiva for o in doc.objetos if o.nivel == sd.N_FORMA and o.primitiva.tipo == "Polilinha"]
    assert any(p.pontos == [pytest.approx(q) for q in [(-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)]]
               for p in polis)
    arestas = [o.primitiva.pontos for o in doc.objetos if o.nivel == sd.N_FORMA and o.primitiva.tipo == "Linha"]
    assert [pytest.approx((-1.2, -1.2)), pytest.approx((-0.25, -0.25))] in arestas
    assert "superior em sapata trapezoidal" in " ".join(_textos(doc))      # o aviso quebra em linhas de 60
    with pytest.raises(ValueError, match="folga"):
        sd.documento(sp.detalhar(_dados(B=2.4, L=2.4, h0=0.25, malhas={"inferior_x": m})))


def test_quebra_das_notas_em_60_caracteres():
    linhas = sd.quebrar("palavra " * 20, 60)
    assert all(len(l) <= 60 for l in linhas) and " ".join(linhas) == ("palavra " * 20).strip()


# --- P.6a2b: cortes, cotas e marcas -------------------------------------------------------------------------------
def _nivel(doc, n, tipo=None):
    return [o.primitiva for o in doc.objetos if o.nivel == n and o.primitiva is not None
            and (tipo is None or o.primitiva.tipo == tipo)]


def _cotas(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]


def test_corte_pelo_pilar():
    d = _dados()
    assert sd.corte_xy(d) == (0.0, 0.0)
    assert sd.intervalo_corte(PILAR[1], "x", 0.0) == pytest.approx((-0.2, 0.2))
    assert sd.intervalo_corte(PILAR[1], "y", 0.5) is None
    # dois pilares: A-A na média dos centros em y, B-B no centro do primeiro em x
    d2 = _dados(pilares=[("P1", [(-0.6, 0.1), (-0.2, 0.1), (-0.2, 0.5), (-0.6, 0.5)]),
                         ("P2", [(0.2, -0.5), (0.6, -0.5), (0.6, -0.1), (0.2, -0.1)])])
    assert sd.corte_xy(d2) == pytest.approx((0.0, -0.4))


def test_perfis_dos_cortes_e_magro():
    # A-A: 2,00 × 0,60; B-B girado: 0,60 (em x) × 3,00 (em y); magro de 5 cm sob cada um
    doc = _doc()
    perfis = _nivel(doc, sd.N_SECAO, "Polilinha")
    assert len(perfis) == 2
    tamanhos = sorted((round(max(x for x, _ in p.pontos) - min(x for x, _ in p.pontos), 6),
                       round(max(y for _, y in p.pontos) - min(y for _, y in p.pontos), 6)) for p in perfis)
    assert tamanhos == [(0.6, 3.0), (2.0, 0.6)]
    magros = _nivel(doc, sd.N_MAGRO, "Polilinha")
    assert len(magros) == 2
    assert "Lastro de concreto magro com 5 cm sob a sapata." in _textos(doc)
    assert not _nivel(sd.documento(sp.detalhar(_dados()), magro=0.0), sd.N_MAGRO)


def test_barras_nos_cortes():
    # A-A: N1 em U, reta 1,90 entre eixos das pernas, de z = c = 5 cm até a ponta hb − c = 55 cm (altura 0,50);
    # N2 cortada: 15 pontos, centro em c + ø_x + ø/2 = 5 + 1,25 + 0,625 = 6,875 cm acima da base do perfil
    doc = _doc()
    us = [p for p in _nivel(doc, sd.N_BARRA, "Polilinha") if len(p.pontos) == 4]
    larg = sorted(round(max(x for x, _ in p.pontos) - min(x for x, _ in p.pontos), 6) for p in us)
    alt = sorted(round(max(y for _, y in p.pontos) - min(y for _, y in p.pontos), 6) for p in us)
    # B-B girado: N2 de 2,90 ao longo de y; pernas em x da 2ª camada, de z = c + ø_x = 6,25 cm até 55: 48,75 cm
    assert larg == [0.4875, 1.9] and alt == [0.5, 2.9]
    pontos = _nivel(doc, sd.N_BARRA_CORTE, "Círculo")
    assert len(pontos) == 23 + 15
    aa = next(p for p in _nivel(doc, sd.N_SECAO, "Polilinha") if max(x for x, _ in p.pontos) - min(x for x, _ in p.pontos) > 1.9)
    base = min(y for _, y in aa.pontos)
    n2 = [c for c in pontos if abs(c.pontos[0][1] - base - 0.06875) < 1e-9]
    assert len(n2) == 15 and min(c.raio for c in n2) == pytest.approx(0.013)        # 0,13 t > ø/2


def test_cotas_marcas_e_titulos():
    doc = _doc()
    cotas = _cotas(doc)
    # planta: 200 e 300 totais, pilar 40 × 40 por dentro; cortes: magro 5 e altura 60 em cada um
    assert sorted(cotas) == sorted(["200", "300", "40", "40", "5", "60", "5", "60"])
    textos = _textos(doc)
    assert textos.count("A") == 2 and textos.count("B") == 2
    assert "CORTE A-A" in textos and "CORTE B-B" in textos and textos.count("PREVER ARRANQUES") == 2


def test_cotas_trapezoidal_e_pilar_fora_do_centro():
    # trapezoidal 2,40 × 2,40, h 60, h0 25: perfil com a plataforma; cadeia 5, 25, 35 e h total 60 à direita
    m = sp.Malha(12.5, 13, 0.18)
    doc = sd.documento(sp.detalhar(_dados(B=2.4, L=2.4, h0=0.25, folga=0.05,
                                          malhas={"inferior_x": m, "inferior_y": m})))
    assert all(len(p.pontos) == 6 for p in _nivel(doc, sd.N_SECAO, "Polilinha"))
    c = _cotas(doc)
    assert c.count("25") == 2 and c.count("35") == 2 and c.count("60") == 2 and c.count("50") == 2
    # pilar 40 × 40 deslocado 30 cm em x numa base de 2,00: cadeia 50 | 40 | 110 em cima, total afastado
    p = ("P1", [(-0.5, -0.2), (-0.1, -0.2), (-0.1, 0.2), (-0.5, 0.2)])
    c = _cotas(sd.documento(sp.detalhar(_dados(pilares=[p]))))
    assert {"50", "110"} <= set(c) and c.count("40") == 3


def test_arranjo_sem_sobreposicao():
    # corte B-B à direita da planta e o A-A embaixo; os croquis passam dos cortes
    doc = _doc()
    perfis = {round(max(x for x, _ in p.pontos) - min(x for x, _ in p.pontos), 6): p
              for p in _nivel(doc, sd.N_SECAO, "Polilinha")}
    bb, aa = perfis[0.6], perfis[2.0]
    assert min(x for x, _ in bb.pontos) > 1.2          # passa da faixa de N1
    assert max(y for _, y in aa.pontos) < -1.7         # abaixo da faixa de N2
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    assert max(y for _, y in f1.pontos) < min(y for _, y in aa.pontos) - 0.05     # croqui de N1 abaixo do A-A (magro)
    assert min(x for x, _ in f2.pontos) > max(x for x, _ in bb.pontos)            # croqui de N2 à direita do B-B
    assert dd.validar(doc) == []


def test_textos_das_cotas_nunca_de_cabeca_para_baixo(tmp_path):
    # revisão do P.6a2b: as cotas do B-B giram junto com o corte; no DXF, o texto de toda DIMENSION fica entre −90° e
    # 90° (o ezdxf escreve no sentido p1 → p2)
    import ezdxf
    from estructo.desenho import dxf_documento as dx
    m = sp.Malha(12.5, 13, 0.18)
    for dados in (_dados(), _dados(B=2.4, L=2.4, h0=0.25, folga=0.05, malhas={"inferior_x": m, "inferior_y": m})):
        doc = sd.documento(sp.detalhar(dados))
        for o in doc.objetos:
            if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada":
                (x1, y1), (x2, y2), _ = o.anotacao.pontos
                assert x2 > x1 - 1e-12 and (abs(x2 - x1) > 1e-12 or y2 > y1)
        caminho = tmp_path / "s.dxf"
        dx.exportar(doc, caminho)
        dxf = ezdxf.readfile(caminho)
        rot = [e.dxf.rotation % 360 for d in dxf.modelspace().query("DIMENSION")
               for e in d.get_geometry_block() if e.dxftype() in ("MTEXT", "TEXT")]
        assert rot and all(not (90 + 1e-6 < r < 270 - 1e-6) for r in rot)


# --- P.6a3a: dados no documento e comando de refazer, com desfazer ------------------------------------------------
def test_dados_da_sapata_gravados_no_documento():
    from estructo.desenho import documento as dd_
    d = _dados(fck=25.0)
    doc = sd.novo(d)
    assert doc.aplicacao["tipo"] == "sapata" and len(doc.aplicacao["objetos"]) == len(doc.objetos)
    volta = dd_.de_dict(dd_.para_dict(doc))
    assert sp.de_dict(volta.aplicacao["dados"]) == d
    with pytest.raises(ValueError, match="desconhecidos"):
        sp.de_dict({**sp.para_dict(d), "x": 1})
    with pytest.raises(ValueError, match="ultrapassa"):
        sp.para_dict(_dados(pilares=[("P1", [(0.9, 0.0), (1.1, 0.0), (1.1, 0.2)])]))


def test_refazer_troca_so_o_que_a_aplicacao_gerou_e_desfaz():
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho.detalhes_tipicos import Primitiva
    doc = sd.novo(_dados())
    h = cd.HistoricoDocumento(doc)
    # um traço do usuário no nível da forma fica
    assert h.executar(cd.criar(doc, [dd.ObjetoDesenho(nivel=sd.N_FORMA, primitiva=Primitiva("Linha", [(5, 5), (6, 5)]),
                                                      id="MEU")]))
    # 2,00 → 2,40 m de lado: N1 passa a ter reta 230 e C = 330; L = 3,00 continua e a escala fica 1:50
    assert h.executar(sd.refazer(doc, _dados(B=2.4)))
    (p1, p2) = rf.posicoes(doc, "S1")
    assert (p1.comprimento_cm, p2.comprimento_cm) == (330, 388)
    assert any(o.id == "MEU" for o in doc.objetos) and doc.aplicacao["dados"]["B"] == 2.4
    assert len(doc.objetos) == len(doc.aplicacao["objetos"]) + 1
    # menor que 2 m de lado: a escala vai a 1:25
    # base menor com o arranjo que cabe nela (o de 2,00 × 3,00 não cabe mais, revisão do P.6a4c)
    menor = {"inferior_x": sp.Malha(12.5, 13, (1.80 - 0.1125) / 12), "inferior_y": sp.Malha(12.5, 12, (1.60 - 0.1125) / 11)}
    assert h.executar(sd.refazer(doc, _dados(B=1.6, L=1.8, malhas=menor))) and doc.escala == 25
    h.desfazer()
    h.desfazer()
    (p1, _) = rf.posicoes(doc, "S1")
    assert p1.comprimento_cm == 290 and doc.escala == 50 and doc.aplicacao["dados"]["B"] == 2.0
    assert any(o.id == "MEU" for o in doc.objetos)
    with pytest.raises(cd.ComandoRecusado):
        sd.refazer(doc, _dados(B=-1.0))


# --- P.6a4a: faixas sob os pilares no desenho ---------------------------------------------------------------------
def test_faixas_no_desenho():
    from tests.test_aplicacao_sapata import _associada
    doc = sd.novo(_associada())
    ps = rf.posicoes(doc, "S1")
    assert [(p.marca, p.quantidade, p.comprimento_cm) for p in ps][2:] == [(3, 5, 288), (4, 5, 288)]
    # barra representativa da faixa sob P1: a última (y = −1,00), de x = −0,95 a 0,95
    linhas = [o.primitiva.pontos for o in doc.objetos if o.nivel == sd.N_BARRA and o.primitiva.tipo == "Linha"]
    assert any(p == [pytest.approx((-0.95, -1.0)), pytest.approx((0.95, -1.0))] for p in linhas)
    # A-A pelo meio dos dois pilares (y = 0): não corta as faixas; os U do A-A são só N1 → 1 U de 1,90 de largura
    us = [p for p in _nivel(doc, sd.N_BARRA, "Polilinha") if len(p.pontos) == 4]
    larg = sorted(round(max(x for x, _ in p.pontos) - min(x for x, _ in p.pontos), 6) for p in us)
    assert larg.count(1.9) == 1
    # B-B por x = 0 corta as faixas em ponto: 5 + 5 pontos de ø16, mais os 30 de N1
    pontos = _nivel(doc, sd.N_BARRA_CORTE, "Círculo")
    assert len(pontos) == 30 + 15 + 10


def test_malha_da_plataforma_no_desenho():
    # P.6a4c: a barra do topo plano vai de centro − reta/2 a centro + reta/2: 0,10 ± 0,35 → −0,25 a 0,45 (m)
    p1 = ("P1", [(-0.2, -1.4), (0.2, -1.4), (0.2, -1.0), (-0.2, -1.0)])
    d = sp.SapataDados(compativel_sapatacalc=True,  # D-382: regras do SapataCalc
                          nome="S1", B=2.0, L=4.0, h=0.6, h0=0.25, folga=0.1, cobrimento=0.05, aco="50A", pilares=[p1],
                       malhas={"inferior_x": sp.Malha(12.5, 30, 0.13),
                               "superior_x": sp.Malha(10.0, 20, 0.15, trecho=(-1.40, 1.60), vao=(-0.30, 0.50))})
    doc = sd.documento(sp.detalhar(d))
    linhas = [o.primitiva.pontos for o in doc.objetos
              if o.primitiva is not None and o.nivel == sd.N_BARRA_SUP and o.primitiva.tipo == "Linha"]
    assert any(abs(a[0] + 0.25) < 1e-9 and abs(b[0] - 0.45) < 1e-9 and abs(a[1] - b[1]) < 1e-9 for a, b in linhas)


def test_chamada_do_u_de_reta_igual_a_perna_fica_na_reta():
    # revisão visual do P.6a4c: no U da plataforma (reta 50, pernas 50) o eixo da perna (50 − ø/2) ficava maior que o
    # da reta (50 − ø) e a chamada ia em pé na perna. Diferença menor que um ø é empate: vale o trecho do meio.
    pos = sp.Posicao(nome="N5", chave="superior_x", face="superior", direcao="x", phi=10.0, quantidade=20,
                     espacamento=15.0, reta=50, perna=50, coordenadas=[0.0], origem="")
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=sd._u_local(pos), bitola=10.0, aco="50A", marca=5, tipo="generico")
    chamada = [t for t in fdz.representacao(f, 50).textos if "C=150" in t.texto][0]
    assert chamada.angulo == pytest.approx(0.0)


def test_estribos_no_desenho():
    # P.6a4d1: pares no plano dos cortes (A-A em y = 0, B-B em x = 0, pilar centrado) e um atravessando o A-A
    e = sp.Estribos(8.0, 0.15, ((0.30, 0.0, 0.45, 0.0), (0.0, 0.30, 0.0, 0.45), (-0.45, -0.10, -0.45, 0.05)))
    doc = sd.documento(sp.detalhar(_dados(estribos=e)))
    planta = [p for p in _nivel(doc, sd.N_BARRA, "Linha") if abs(math.dist(*p.pontos) - 0.15) < 1e-9]
    assert len(planta) == 3 and len(_nivel(doc, sd.N_BARRA_CORTE, "Círculo")) >= 6
    # no plano: retângulo b × h externos = (0,15 + 0,008) × 0,50 nos dois cortes; atravessado: ramo de 0,50
    rets = [p for p in _nivel(doc, sd.N_BARRA, "Polilinha") if p.fechada and len(p.pontos) == 4]
    lados = sorted(sorted(round(math.dist(p.pontos[k], p.pontos[k + 1]), 6) for k in (0, 1)) for p in rets)
    assert lados == [[0.158, 0.5], [0.158, 0.5]]
    assert len([p for p in _nivel(doc, sd.N_BARRA, "Linha") if abs(math.dist(*p.pontos) - 0.5) < 1e-9]) == 1
    (fe,) = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"]
    assert (fe.marca, fe.quantidade, fe.bitola, fe.uso) == (3, 3, 8.0, "estribo")
    linhas = {p.marca: p for p in rf.posicoes(doc, "S1")}
    assert linhas[3].quantidade == 3 and linhas[3].bitola_mm == 8.0
    assert any("3 N3" == o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto")


# --- formato da família: DXF de referência do SapataCalc enviado pelo Eng. Rodrigo em 12/11/2026 -----------------------
def _ref_s1():
    """S1 do DXF de referência (armadura-S1.dxf, SapataCalc): 200 × 300, trapezoidal h 90 / h0 50, plataforma 45 × 45
    (pilar 40 × 40, folga 2,5), c = 4, fck 30, ø12,5: N1 31 C/9,5 [42, 192, 42] C = 276; N2 19 C/10,5 [41, 292, 41]
    C = 374; resumo 157 m, 151 kgf."""
    return sp.SapataDados(compativel_sapatacalc=True,  # D-382: regras do SapataCalc
                          nome="S1", B=2.0, L=3.0, h=0.9, h0=0.5, folga=0.025, cobrimento=0.04, aco="50A", fck=30.0,
                          pilares=[PILAR], malhas={"inferior_x": sp.Malha(12.5, 31, (3.0 - 0.08 - 0.0125) / 30),
                                                   "inferior_y": sp.Malha(12.5, 19, (2.0 - 0.08 - 0.0125) / 18)})


def test_formato_da_familia_como_o_dxf_de_referencia():
    doc = sd.documento(sp.detalhar(_ref_s1()))
    f1, f2 = (_ferros(doc)[m].ferro for m in (1, 2))
    textos = [t.texto for f in (f1, f2) for t in fdz.representacao(f, doc.escala, "familia").textos]
    assert {"31 N1 C/9,5", "31 N1 ø 12,5 C/9,5 C=276", "19 N2 C/10,5", "19 N2 ø 12,5 C/10,5 C=374"} <= set(textos)
    # faixa do N1 (paralela a x, distribuída em y de −141 a 141 cm, como no DXF): a linha, duas setas e um traço em
    # cada ponta, sem os marcadores redondos do Estructo
    rep = fdz.representacao(f1, doc.escala, "familia")
    assert [p.tipo for p in rep.faixa] == ["Linha"] * 7
    ini, fim = rep.faixa[0].pontos
    assert (ini[1], fim[1]) == pytest.approx((-1.41, 1.41))
    # texto da faixa do lado de fora (à direita da linha vertical, como o x = 125 > 120 do DXF)
    (tf,) = [t for t in rep.textos if t.texto == "31 N1 C/9,5"]
    assert tf.pontos[0][0] > ini[0]
    # título: o nome da sapata em 4 mm, o de todo detalhe de armadura (decisão do Eng. Rodrigo, 27/11/2026, no lugar dos
    # 4,8 mm = 24 em 1:50 do DXF de referência); notas com "Aço CA 50"
    (nome,) = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "S1"
               and o.nivel == sd.N_TITULO]
    assert nome.altura_texto == pytest.approx(4.0)
    assert "Aço CA 50; concreto fck = 30 MPa." in _textos(doc)


def test_tabelas_no_formato_da_familia():
    # pedido do Eng. Rodrigo de 14/11/2026: toda tabela segue o modelo do escritório (tabela_aco), bitola com ponto
    doc = sd.documento(sp.detalhar(_ref_s1()))
    tab, res = [o.tabela for o in doc.objetos if o.tabela is not None]
    assert (tab.formato, res.formato) == ("familia", "familia")
    t = rf.desenho_do_objeto(tab, doc, doc.escala)
    textos = [x.texto for x in t.textos]
    assert textos[:10] == ["AÇO", "POS", "BIT", "QUANT", "COMPRIMENTO", "UNIT", "TOTAL", "mm", "cm", "cm"]
    assert textos[10:] == ["S1", "50A", "1", "12.5", "31", "276", "8556", "50A", "2", "12.5", "19", "374", "7106"]
    # 110 mm de largura (5,5 m em 1:50); altura 13,12 + 4,38 + 2 × 3,5 = 24,5 mm (1,225 m)
    xs = [p[0] for l in t.linhas for p in l.pontos]
    ys = [p[1] for l in t.linhas for p in l.pontos]
    assert (max(xs) - min(xs)) == pytest.approx(5.5) and (max(ys) - min(ys)) == pytest.approx(1.225)
    r = rf.desenho_do_objeto(res, doc, doc.escala)
    assert [x.texto for x in r.textos] == ["RESUMO DE AÇO", "AÇO", "BIT", "COMPR", "PESO", "mm", "m", "kgf", "50A",
                                           "12.5", "157", "151", "Peso Total        50A =", "151 kgf"]
    ys = [p[1] for l in r.linhas for p in l.pontos]
    assert max(ys) - min(ys) == pytest.approx((4.38 + 8.75 + 3.5 + 4.38) * 0.05)


def test_formato_da_tabela_validado_e_gravado():
    doc = sd.documento(sp.detalhar(_ref_s1()))
    dados = dd.para_dict(doc)
    volta = dd.de_dict(dados)
    assert [o.tabela.formato for o in volta.objetos if o.tabela is not None] == ["familia", "familia"]
    assert volta.aplicacao["formato"] == "familia"
    tab = next(o.tabela for o in doc.objetos if o.tabela is not None)
    tab.formato = "x"
    assert any("formato da tabela" in e for e in dd.validar(doc))
    with pytest.raises(ValueError):
        dd.de_dict(dd.para_dict(doc))


def test_pilar_cinza_magro_em_linhas_e_ferro_azul_na_impressao():
    # pedidos do Eng. Rodrigo (12/11/2026), conferidos no DXF de referência do SapataCalc
    doc = sd.documento(sp.detalhar(_ref_s1()))
    hach = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura"]
    pilar = [a for a in hach if a.cor == "#808080"]
    assert len(pilar) == 1 and pilar[0].padrao_hachura == "Sólida"
    assert not [o for o in doc.objetos if o.nivel == sd.N_MAGRO and o.anotacao is not None]   # sem hachura de tela
    # magro: no DXF, 84 linhas a 45° na camada SAP-MAGRO (34 no corte A-A, 2,00 m; 50 no B-B, 3,00 m), a cada 6 cm
    # em 1:50 (1,2 mm de papel); a primeira do A-A vai de (-99, -427,5) a (-94, -422,5) cm, 5 cm de lastro
    linhas = [o.primitiva.pontos for o in doc.objetos
              if o.nivel == sd.N_MAGRO and o.primitiva is not None and o.primitiva.tipo == "Linha"]
    assert len(linhas) == 84
    for (xa, ya), (xb, yb) in linhas:
        # a 45° (o B-B é girado 90° na folha) e no máximo a altura do lastro em cada direção
        assert abs(xb - xa) == pytest.approx(abs(yb - ya)) and 0 < abs(yb - ya) <= 0.05 + 1e-9
    # impressão: as camadas das barras saem em azul (SAP-ARMADURA, cor 5 no DXF de referência)
    from estructo.desenho import esquema_plotagem as ep
    e = ep.padrao()
    for n in (sd.N_BARRA, sd.N_BARRA_SUP, sd.N_FERRO):
        assert e.conversao[n].cor == "#0000FF"
    # S8 de referência (12/11/2026): barras cortadas, faixa e textos dos ferros em preto
    assert e.conversao[sd.N_BARRA_CORTE].cor == e.conversao[sd.N_COTA].cor == "#000000"


def test_faixa_com_seta_aberta_nas_pontas():
    # pedido do Eng. Rodrigo (21/11/2026, decidido no detalhe de blocos): seta aberta nas pontas da faixa de blocos e
    # sapatas, em vez do tique. Oráculo à mão: cada ponta tem 2 ramos de SETA_FAIXA_MM a ±20° da linha da faixa,
    # apontando para fora; a linha da faixa + 4 ramos = 5 linhas; nenhum tique de 45°.
    doc = _doc(compativel_sapatacalc=False)
    assert doc.escala == 25                                    # 1:25 preferencial fora do modo SapataCalc
    com_faixa = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.faixa is not None
                 and o.ferro.faixa_desenhada]
    assert com_faixa and all(f.ponta_faixa == "seta" for f in com_faixa)
    ferro = com_faixa[0]
    rep = fdz.representacao(ferro, doc.escala, fdz.FORMATO_ESCRITORIO)
    linhas = [p for p in rep.faixa if p.tipo == "Linha"]
    assert len(linhas) == 5
    mm = doc.escala / 1000.0
    (x0, y0), (x1, y1) = ferro.faixa[0], ferro.faixa[1]
    ang_faixa = math.atan2(y1 - y0, x1 - x0)
    ramos = [p for p in linhas if abs(math.dist(*p.pontos) - fdz.SETA_FAIXA_MM * mm) < 1e-9]
    assert len(ramos) == 4
    for r in ramos:
        (a, b) = r.pontos
        desvio = abs((math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]) - math.degrees(ang_faixa)) + 90) % 180 - 90)
        assert desvio == pytest.approx(20.0, abs=1e-6)
