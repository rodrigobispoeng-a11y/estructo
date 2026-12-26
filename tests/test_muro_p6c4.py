"""P.6c4: documento de desenho do muro de arrimo (um por trecho, arranjo da prancha do MuroCalc).

Oráculo: o exemplo `lint` do MuroCalc (Domingues, 1997, item 4.1) com as contas à mão do docstring de
`test_muro_p6c3.py` (H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70; dente 0,25 × 0,40 em x = 2,55; fck 20, CA-50,
cobrimentos 3 cm; Ø16 c/12,5 no aterro, Ø8 c/20 na face livre, Ø16 c/15 e Ø12,5 c/10 na base, Ø8 c/15 de distribuição,
Ø10 c/15 no dente), trecho de 10 m. Contas novas deste arquivo, à mão:

Cotas (o `t` do arranjo é 2 mm de papel: 0,05 m em 1:25): a cota de H, de (0,70; 0) a (0,70; 4,45), tem a linha a
a + 7,5 t = 0,70 + 0,375 = 1,075 m à esquerda da face livre, ou seja, em x = −0,375; a largura B, de (0; 0) a (2,80; 0),
fica abaixo do dente: y = −(0,40 + 7,5 t) = −0,775 m. Cadeia embaixo: 70, 25, 185 (talão = 2,80 − 0,70 − 0,25) e 280;
o dente: 255, 25 e a altura 40; em cima a espessura 25 e o cobrimento 3; altura: 25 (base) e 420 (cortina).

Pontos das barras corridas (distribuição Ø8 com cobrimento 3 cm): fuste do aterro x = 0,95 − 0,03 − 0,016 − 0,004 =
0,900, de y = 4,45 − 0,03 − 0,016 − 0,008 − 0,004 = 4,392 para baixo de 0,15 em 0,15 (⌊(4,392 − 0,25)/0,15⌋ + 1 = 28);
fuste livre x = 0,70 + 0,03 + 0,008 + 0,004 = 0,742 (28); base x0 = 0,03 + 0,016 + 0,0125 + 0,004 = 0,0625 em
⌊(2,80 − 0,125)/0,15⌋ + 1 = 18 por face, y = 0,05 (inferior) e 0,25 − 0,03 − 0,0125 − 0,004 = 0,2035 (superior); dente
3 por face (6). Total 98, e com 20 m de trecho (2 peças por linha) a quantidade vira 196 e os pontos continuam 98.

Barra N1 pelo eixo (r = 0,048): cantos (0,738; 4,412), (0,912; 4,412), (0,912; 0,25); a reta de cima vai de x = 0,738 a
0,912 − 0,048 = 0,864 e o arco, de raio 0,048 e 90°, tem o centro em (0,864; 4,412 − 0,048 = 4,364).
Barras de perfil: arcos N1 1, N2 1, N3 1, N4 1, N5 2, N6 2 e N7 6 = 14; retas 2 + 2 + 2 + 2 + 3 + 3 + 7 = 21.

Fichas (D-42 do MuroCalc: cada perna entre os cantos, meio cm para cima, a maior absorve a diferença para somar C):
N1 0,174 → 17 e 4,162 → 416 (soma 433 = C); N2 vertical 1,6488 − 0,062 = 1,5868 → 159 e 0,6074 → 61, soma 220 contra
C = 218, a maior fica 157; N3 0,178 → 18 e 4,150 → 415 (433); N4 0,25 + 0,6994 − 0,058 = 0,8914 → 89 e 0,2057 → 21 (110);
N5 0,174 → 17, 2,724 → 272, 17, soma 306 contra 305, a maior fica 271.

Tabela (posição, quantidade, C): N1 80 × 433; N2 80 × 218; N3 50 × 433; N4 50 × 110; N5 67 × 305; N6 100 × 295;
N7 66 × 152 (estribo de viga, 23/11/2026; antes 161); N8 98 × 994 (28 + 28 + 18 + 18 + 6).
Resumo de aço por Ø (massa linear da NBR 7480: ρ·π·Ø²/4, ρ = 7850 kg/m³): comprimentos totais em m
Ø8: 50 × 4,33 + 50 × 1,10 + 98 × 9,94 = 216,5 + 55 + 974,12 = 1245,62; Ø10: 66 × 1,61 = 106,26; Ø12,5: 100 × 2,95 = 295;
Ø16: 80 × 4,33 + 80 × 2,18 + 67 × 3,05 = 346,4 + 174,4 + 204,35 = 725,15.

Trecho 2 (linha em L de 10 m e 6 m): N1 ⌊(6 − 0,076)/0,125⌋ + 1 = 48; N3 ⌊(6 − 0,068)/0,20⌋ + 1 = 30; distribuição
5,94 m → C = 594. Trecho de 5 m: N1 ⌊(5 − 0,076)/0,125⌋ + 1 = 40; N3 ⌊(5 − 0,068)/0,20⌋ + 1 = 25.
"""
import json
import math

import pytest

from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.desenho import barra as br
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.detalhes_tipicos import Primitiva
from tests.test_muro_p6c3 import _dados

RHO = 7850.0


def _massa_linear(phi_mm):
    return RHO * math.pi * (phi_mm / 1000.0) ** 2 / 4.0


def _ferros(doc):
    return {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}


def _textos(doc, nivel=None):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"
            and (nivel is None or o.nivel == nivel)]


def _prim(doc, nivel, tipo):
    return [o.primitiva for o in doc.objetos if o.nivel == nivel and o.primitiva is not None
            and o.primitiva.tipo == tipo]


def _cotas(doc):
    return [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]


# ---------------------------------------------------------------- seção

def _desloc(doc):
    """Regra do Eng. Rodrigo de 16/11/2026: a seção da armação é a mesma seção repetida à direita da forma; o
    deslocamento em x é o do primeiro ponto do contorno repetido (o segundo polígono do nível da seção)."""
    contornos = [p.pontos for p in _prim(doc, md.N_SECAO, "Polilinha")]
    return contornos[1][0][0] - contornos[0][0][0]


def test_contorno_hachura_e_cotas_do_lint():
    doc = md.documento(_dados())
    assert (doc.tipo, doc.escala, doc.nome) == ("armadura_fundacao", 25, "M1") and dd.validar(doc) == []
    contornos = [p.pontos for p in _prim(doc, md.N_SECAO, "Polilinha")]
    # um contorno só, sem linha entre o dente e a base (Eng. Rodrigo, 24/12/2026)
    assert contornos[0] == [(0.0, 0.0), (2.55, 0.0), (2.55, -0.4), (2.8, -0.4), (2.8, 0.25), (0.95, 0.25), (0.95, 4.45),
                            (0.7, 4.45), (0.7, 0.25), (0.0, 0.25)]
    # duas seções (16/11/2026): a da armação repete a forma à direita, sem hachura nem cotas
    dx = _desloc(doc)
    assert dx > 2.8 + 32 * 0.05 - 1e-9                               # à direita do aterro da forma (B + 32 t)
    assert contornos[1:] == [[(x + dx, y) for x, y in contornos[0]]]
    hachuras = [o.anotacao for o in doc.objetos if o.nivel == md.N_HACHURA]
    assert [h.pontos for h in hachuras] == contornos[:1] and all(h.padrao_hachura == "Sólida" for h in hachuras)
    cotas = {c.texto: c.pontos for c in _cotas(doc)}
    assert {"445", "420", "280", "70", "185", "255", "40"} <= set(cotas)
    # sem as cotas dos cobrimentos (3 cm); 25: h à esquerda e na frente do talão, t no topo e no pé, largura do dente
    assert "3" not in cotas
    assert sorted(c.texto for c in _cotas(doc) if c.texto == "25") == ["25"] * 5
    assert all(max(x for x, _ in c.pontos) < dx for c in _cotas(doc))      # nenhuma cota na seção da armação
    # H de (0,70; 0) a (0,70; 4,45), linha a a + 5 t à esquerda da face livre: x = 0,70 − 0,95 = −0,25;
    # B de (0; 0) a (2,80; 0), linha em y = −0,775; h na frente do talão, linha em x = 2,80 + 2,5 t = 2,925
    (p1, p2, pos) = cotas["445"]
    assert (p1, p2) == ((0.7, 0.0), (0.7, 4.45)) and pos == pytest.approx((-0.25, 2.225))
    (p1, p2, pos) = cotas["280"]
    assert (p1, p2) == ((0.0, 0.0), (2.8, 0.0)) and pos == pytest.approx((1.4, -0.775))
    assert cotas["185"][:2] == [(0.95, 0.0), (2.8, 0.0)]
    assert cotas["420"][:2] == [(0.7, 0.25), (0.7, 4.45)]
    assert cotas["255"][:2] == [(0.0, -0.4), (2.55, -0.4)]
    talao = [c.pontos for c in _cotas(doc) if c.pontos[:2] == [(2.8, 0.0), (2.8, 0.25)]]
    assert len(talao) == 1 and talao[0][2] == pytest.approx((2.925, 0.125))


def test_niveis_do_topo_e_da_base():
    d = _dados()
    assert md.niveis(d) == {"topo": (4.45, "+420"), "topo_base": (0.25, "0"), "fundo": (-0.4, "-65")}
    # marcas de nível (16/11/2026): no aterro e no topo da base; sem cota do edifício, a relativa ao topo da base em cm
    doc = md.documento(d)
    assert [t for t in _textos(doc, md.N_NIVEL)] == ["+420", "0"]
    triangulos = [p.pontos for p in _prim(doc, md.N_NIVEL, "Polilinha")]
    assert [t[0][1] for t in triangulos] == pytest.approx([4.45, 0.25])       # o vértice na superfície
    # com a cota do edifício (topo do fuste em −1,00): o topo da base fica em −1,00 − 4,20 = −5,20
    d.cota_topo = -1.0
    assert (md.texto_nivel(d, 4.45), md.texto_nivel(d, 0.25)) == ("-1,00", "-5,20")
    d.cota_topo = 3.0
    assert md.texto_nivel(d, 4.45) == "+3,00" and md.texto_nivel(d, 0.25) == "-1,20"
    assert _textos(md.documento(d), md.N_NIVEL) == ["+3,00", "-1,20"]
    # sem dente o fundo é o fundo da base (−25 em relação ao topo da base)
    assert md.niveis(_dados(dente=False))["fundo"] == (0.0, "-25")


def test_terreno_e_aterro():
    doc = md.documento(_dados())
    linhas = [p.pontos for p in _prim(doc, md.N_TERRENO, "Linha")]
    # aterro no topo do fuste, da face do aterro (0,95) até B + 32 t = 4,40; terreno da frente no topo da base
    assert any(p[0] == pytest.approx((0.95, 4.45)) and p[1] == pytest.approx((4.4, 4.45)) for p in linhas)
    assert any(p[0][1] == pytest.approx(0.25) and p[1][1] == pytest.approx(0.25) and p[1][0] == 0.0 for p in linhas)
    assert {"ATERRO", "TERRENO"} <= set(_textos(doc, md.N_TERRENO))


def test_pontos_das_barras_corridas_em_corte():
    doc = md.documento(_dados())
    r = 0.0065                                           # máx(Ø/2; 0,13 t) = máx(0,004; 0,0065)
    dx = _desloc(doc)                                    # os pontos estão na seção da armação, à direita
    pts = [(p.pontos[0][0] - dx, p.pontos[0][1]) for p in _prim(doc, md.N_BARRA_CORTE, "Círculo")]
    assert len(pts) == 98 and all(p.raio == pytest.approx(r) for p in _prim(doc, md.N_BARRA_CORTE, "Círculo"))
    terra = sorted(p for p in pts if abs(p[0] - 0.900) < 1e-6)
    assert len(terra) == 28 and terra[-1][1] == pytest.approx(4.392) and terra[0][1] == pytest.approx(4.392 - 27 * 0.15)
    assert len([p for p in pts if abs(p[0] - 0.742) < 1e-6]) == 28
    inf = [p for p in pts if abs(p[1] - 0.05) < 1e-9]
    sup = [p for p in pts if abs(p[1] - 0.2035) < 1e-9]
    assert (len(inf), len(sup)) == (18, 18) and min(p[0] for p in inf) == pytest.approx(0.0625)
    assert len([p for p in pts if p[1] < 0]) == 6
    # 20 m: duas peças por linha dobram a quantidade e não os pontos
    doc2 = md.documento(_dados(pontos=[(0.0, 0.0), (20.0, 0.0)]))
    assert len(_prim(doc2, md.N_BARRA_CORTE, "Círculo")) == 98
    # a fuste (má aderência, ℓ0t = 0,9992 m → C = 1047) fica no N8 com 2 × (28 + 28) = 112; base e dente (boa aderência,
    # ℓ0t = 2 × 0,3497 = 0,6994 m → (19,94 + 0,6994)/2 = 10,3197 → C = 1032) no N9 com 2 × (18 + 18 + 6) = 84: 196
    ps = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc2, "M1")}
    assert (ps[8], ps[9]) == ((112, 1047), (84, 1032)) and ps[8][0] + ps[9][0] == 196


def test_barras_de_perfil_pelo_eixo_com_o_raio_de_dobra():
    doc = md.documento(_dados())
    arcos, retas = _prim(doc, md.N_BARRA, "Arco"), _prim(doc, md.N_BARRA, "Linha")
    # o estribo do dente na seção é o retângulo fechado do corte de vigas (pedido do Eng. Rodrigo, 23/11/2026): 4 arcos e
    # 5 retas (começa no meio do lado de cima) no lugar dos 6 arcos e 7 retas do fecho com ganchos a 90°: 14 − 6 + 4 = 12
    # e 21 − 7 + 5 = 19
    assert (len(arcos), len(retas)) == (12, 19)
    dx = _desloc(doc)                                    # as barras de perfil estão na seção da armação
    retas = [Primitiva("Linha", [(x - dx, y) for x, y in p.pontos]) for p in retas]
    arcos = [Primitiva("Arco", [(a.pontos[0][0] - dx, a.pontos[0][1])], raio=a.raio, inicio=a.inicio,
                       varredura=a.varredura) for a in arcos]
    # N1: reta de cima de x = 0,738 a 0,864 em y = 4,412 e arco de 90° e raio 0,048 centrado em (0,864; 4,364)
    assert any(abs(p.pontos[0][1] - 4.412) < 1e-9 and abs(p.pontos[1][1] - 4.412) < 1e-9
               and sorted((p.pontos[0][0], p.pontos[1][0])) == pytest.approx([0.738, 0.864]) for p in retas)
    assert any(a.raio == pytest.approx(0.048) and a.varredura == pytest.approx(math.pi / 2)
               and a.pontos[0] == pytest.approx((0.864, 4.364)) for a in arcos)


def test_corridos_em_faixa_sem_linhas_de_chamada():
    """Regra do Eng. Rodrigo de 16/11/2026: os corridos não puxam linha de chamada; cada face tem a faixa de
    distribuição «n N ø Ø C/s C=CORR» (as duas camadas da base numa faixa só, por baixo: 18 + 18 = 36) com seta aberta
    em cada ponta (21/11/2026, no lugar dos dois círculos concêntricos), e o N corrido vai à parte num traço
    curto «N8 ø 8 C/15 C=CORR». As chamadas dos ferros de perfil levam o espaçamento (C/s)."""
    doc = md.documento(_dados())
    faixas = sorted(t for t in _textos(doc, md.N_COTA) if t.endswith("C=CORR") and t[0].isdigit())
    assert faixas == sorted(["28 N8 ø 8 C/15 C=CORR", "28 N8 ø 8 C/15 C=CORR", "36 N8 ø 8 C/15 C=CORR"])
    # os 6 do dente (3 por face) como a pele no corte de vigas, com as linhas tracejadas (pedido de 21/11/2026)
    assert {"3x2", "ø 8"} <= set(_textos(doc, md.N_COTA))
    assert len(_prim(doc, md.N_CHAMADA_SECAO, "Linha")) == 3
    assert "N8 ø 8 C/15 C=CORR" in _textos(doc, md.N_COTA)
    mm = 25 / 1000.0
    assert not _prim(doc, md.N_COTA, "Círculo")                         # sem os círculos nas pontas (21/11/2026)
    ramos = [p for p in _prim(doc, md.N_COTA, "Linha")
             if math.dist(*p.pontos) == pytest.approx(fdz.SETA_FAIXA_MM * mm, rel=1e-6)]
    assert len(ramos) >= 3 * 2 * 2                                      # 3 faixas, 2 pontas, 2 ramos da seta
    assert not [c for c in _cotas(doc) if "N" in (c.texto or "")]       # a faixa não é mais uma cota com tick
    chamadas = sorted(fdz.texto_chamada(f) for f in _ferros(doc).values() if not f.so_relacao)
    assert chamadas == sorted(["80 N1 ø 16 C/12.5 C=433", "80 N2 ø 16 C/12.5 C=218", "50 N3 ø 8 C/20 C=433",
                               "50 N4 ø 8 C/20 C=110", "67 N5 ø 16 C/15 C=305", "100 N6 ø 12.5 C/10 C=295",
                               "66 N7 ø 10 C/15 C=152"])
    # a do estribo do dente na horizontal embaixo do croqui, quebrada depois do espaçamento (pedido de 23/11/2026)
    rep = fdz.representacao(next(f for f in _ferros(doc).values() if f.marca == 7 and not f.so_relacao), 25)
    assert [t.texto for t in rep.textos if "N7" in t.texto or t.texto.startswith("C=")] == ["66 N7 ø 10 C/15", "C=152"]
    assert all(t.angulo == 0.0 for t in rep.textos if "N7" in t.texto or t.texto.startswith("C="))


# ---------------------------------------------------------------- fichas, tabela e resumo

def test_cotas_das_fichas_somam_o_comprimento_de_corte():
    det = am.detalhar_trecho(_dados(), 10.0)
    por = {p.papel: p for p in det.posicoes}
    assert md.dimensoes_ficha(por["fuste_terra_longa"]) == [17, 416]
    assert md.dimensoes_ficha(por["fuste_terra_arranque"]) == [157, 61]
    assert md.dimensoes_ficha(por["fuste_livre"]) == [18, 415]
    assert md.dimensoes_ficha(por["fuste_livre_arranque"]) == [89, 21]
    assert md.dimensoes_ficha(por["base_inferior"]) == [17, 271, 17]
    for p in det.posicoes:
        assert sum(md.dimensoes_ficha(p)) == p.comprimento_cm
    doc = md.documento(_dados())
    textos = set(_textos(doc, md.N_COTA))
    assert {"416", "157", "415", "89", "271"} <= textos           # o corrido (994) não tem croqui (C=CORR)


def test_tabela_e_ferros_do_documento():
    doc = md.documento(_dados())
    ps = rf.posicoes(doc, "M1")
    assert [(p.marca, p.quantidade, p.comprimento_cm) for p in ps] == [
        (1, 80, 433), (2, 80, 218), (3, 50, 433), (4, 50, 110), (5, 67, 305), (6, 100, 295), (7, 66, 152), (8, 98, 994)]   # N7: estribo de viga, 152 (test_muro_p6c3)
    assert [(l.pos, l.comprimento_unit_cm, l.comprimento_total_cm) for l in rf.tabela(doc, "M1")] == [
        (1, 433, 34640), (2, 218, 17440), (3, 433, 21650), (4, 110, 5500), (5, 305, 20435), (6, 295, 29500),
        (7, 152, 10032), (8, 994, 97412)]
    fs = _ferros(doc)
    assert (fs[7].uso, fs[7].tipo, fs[1].uso, fs[8].tipo) == ("estribo", "estribo", "longitudinal", "reto")
    assert all(f.aco == "50A" and f.comprimento_cm is not None for f in fs.values())
    # o C da chamada é o declarado (pelo eixo, regra do MuroCalc), não o das medidas externas (435 no N1: 4,336 + ø·tan 45° = 4,352 m)
    assert fdz.texto_chamada(fs[1]).endswith("C=433") and fdz.texto_chamada(fs[1]).startswith("80 N1")
    assert math.floor(br.comprimento(fdz.barra_de(fs[1]), "externas") * 100 + 0.5) == 435
    # a tabela e o resumo são objetos do documento, com o nome do trecho
    tabelas = [o.tabela for o in doc.objetos if o.tabela is not None]
    assert [(t.tipo, t.elemento) for t in tabelas] == [("ferros", "M1"), ("resumo", "M1")]
    assert rf.conferir(doc) == []


def test_resumo_de_aco_por_bitola():
    doc = md.documento(_dados())
    esperado_m = {8.0: 50 * 4.33 + 50 * 1.10 + 98 * 9.94, 10.0: 66 * 1.52, 12.5: 100 * 2.95,
                  16.0: 80 * 4.33 + 80 * 2.18 + 67 * 3.05}
    assert esperado_m[8.0] == pytest.approx(1245.62) and esperado_m[16.0] == pytest.approx(725.15)
    r = rf.resumo(doc, "M1", 0.0)
    assert [l.bitola for l in r.linhas] == ["8", "10", "12.5", "16"]
    for linha, (phi, comp) in zip(r.linhas, esperado_m.items()):
        assert linha.comprimento_m == pytest.approx(comp, rel=1e-12)
        assert linha.peso_kgf == pytest.approx(comp * _massa_linear(phi), rel=1e-12)
    total = sum(c * _massa_linear(phi) for phi, c in esperado_m.items())
    assert r.total_por_aco["50A"] == pytest.approx(total, rel=1e-12)
    assert total == pytest.approx(1245.62 * 0.394584037 + 100.32 * 0.616537558 + 295 * 0.963339935 + 725.15 * 1.578336149,
                                  rel=1e-8)
    # a massa do detalhe do P.6c3 (quantidade × C × massa linear) é a mesma
    assert am.detalhar_trecho(_dados(), 10.0).massa == pytest.approx(total, rel=1e-12)
    # com 10 % de perdas pedidas ao documento, o resumo sai 10 % maior
    doc10 = md.documento(_dados(), perdas=0.10)
    assert rf.resumo(doc10, "M1", 0.10).total_por_aco["50A"] == pytest.approx(total * 1.10, rel=1e-12)
    assert [o.tabela.perdas for o in doc10.objetos if o.tabela is not None] == [0.10, 0.10]


def test_arranjo_sem_sobreposicao():
    """Croquis no alinhamento de onde as barras saem (16/11/2026): os do fuste em colunas à esquerda da seção da
    armação, com o pé na altura do pé da barra; os da base embaixo dela, no x da barra, a de cima primeiro; a tabela e o
    resumo à direita de tudo; nenhum croqui cruza outro."""
    doc = md.documento(_dados())
    dx = _desloc(doc)
    fs = {m: f for m, f in _ferros(doc).items() if not f.so_relacao}
    caixas = {m: (min(x for x, _ in f.pontos), min(y for _, y in f.pontos), max(x for x, _ in f.pontos),
                  max(y for _, y in f.pontos)) for m, f in fs.items()}
    perfis = {p.N: p.perfil for p in am.detalhar_trecho(_dados(), 10.0).posicoes if p.perfil}
    # o estribo do dente (N7) junto do dente, à direita dele, com o retângulo na altura do estribo da seção (pedido do
    # Eng. Rodrigo, 23/11/2026: «o estribo fica posicionado próximo ao desenho, alinhado»); dente de x = 2,55 a 2,80
    assert caixas[7][0] > dx + 2.80 and caixas[7][1] == pytest.approx(min(y for _x, y in perfis["N7"]))
    assert caixas[7][0] < dx + 2.80 + 0.6                # perto: a chamada «3x2 ø 8» e menos de 2,4 cm de papel (1:25)
    fs.pop(7)
    altos = [m for m in fs if (lambda xs, ys: max(ys) - min(ys) >= max(xs) - min(xs))(*zip(*perfis[f"N{m}"]))]
    largos = [m for m in fs if m not in altos]
    assert altos and largos
    for m in altos:                                     # à esquerda da seção, na altura da barra
        assert caixas[m][2] < dx and caixas[m][1] == pytest.approx(min(y for _x, y in perfis[f"N{m}"]))
    for m in largos:                                    # embaixo da seção (abaixo do dente), no x da barra
        assert caixas[m][3] < -0.4 and caixas[m][0] == pytest.approx(dx + min(x for x, _y in perfis[f"N{m}"]))
    # os da base de cima para baixo na ordem da seção: N6 (base superior) antes do N5 (base inferior)
    assert caixas[6][1] > caixas[5][3]
    tabelas = [o.tabela for o in doc.objetos if o.tabela is not None]
    assert all(t.origem[0] > max(c[2] for c in caixas.values()) for t in tabelas)
    assert tabelas[1].origem[1] < tabelas[0].origem[1]
    for a in caixas:
        for b in caixas:
            if a < b:
                ca, cb = caixas[a], caixas[b]
                assert ca[2] < cb[0] or cb[2] < ca[0] or ca[3] < cb[1] or cb[3] < ca[1]


# ---------------------------------------------------------------- notas e trechos

def test_notas_e_titulo():
    d = _dados()
    det = am.detalhar_trecho(d, 10.0)
    notas = md.notas(d, det)
    junto = " ".join(notas)
    assert "fck = 20 MPa" in junto and "CA-50" in junto and "3,0 cm" in junto and "As,calc/As,ef = 1" in junto
    assert "NBR 6118:2023" in junto and "Trecho de 10,00 m" in junto
    assert all(a in notas for a in det.pendencias)                  # as pendências do domínio entram nas notas
    doc = md.documento(d)
    textos = _textos(doc, md.N_TITULO) + _textos(doc, md.N_NOTAS)
    # 16/11/2026: a escala numa linha própria, embaixo do título do trecho; 27/11/2026: subtítulo e escala sem o traço
    # do título (camada de cotas e rótulos), só o título na camada de título
    assert textos[0] == "MURO DE ARRIMO EM L-INT H=445"
    assert {"(ESCALA 1:25)", "M1  L = 1000 cm"} <= set(_textos(doc, md.N_COTA))
    assert "NOTAS:" in textos


def test_um_documento_por_trecho():
    d = _dados(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)])
    docs = md.documentos(d)
    assert [x.nome for x in docs] == ["M1-T1", "M1-T2"] and all(dd.validar(x) == [] for x in docs)
    p1 = {p.marca: p for p in rf.posicoes(docs[0], "M1-T1")}
    p2 = {p.marca: p for p in rf.posicoes(docs[1], "M1-T2")}
    assert (p1[1].quantidade, p1[3].quantidade, p1[8].comprimento_cm) == (80, 50, 994)
    assert (p2[1].quantidade, p2[3].quantidade, p2[8].comprimento_cm) == (48, 30, 594)
    assert [x.aplicacao["trecho"] for x in docs] == [0, 1]
    assert any("pontas livres" in n or "meia-esquadria" in n for n in _textos(docs[1], md.N_NOTAS))
    with pytest.raises(ValueError, match="trecho"):
        md.documento(d, trecho=2)


def test_escala_padrao_e_recusas():
    assert md.escala_padrao(_dados()) == 25                      # 4,45 + dente 0,40 = 4,85 m
    assert md.escala_padrao(_dados(altura=5.4, dente=False)) == 30
    assert md.escala_padrao(_dados(altura=6.5, dente=False)) == 50
    assert md.documento(_dados(), escala=50).escala == 50
    with pytest.raises(ValueError, match="escala"):
        md.documento(_dados(), escala=40)
    with pytest.raises(ValueError, match="perdas"):
        md.documento(_dados(), perdas=1.5)
    d = _dados()
    d.aco = "CA-25"
    with pytest.raises(ValueError, match="CA-25"):
        md.documento(d)
    d = _dados()
    d.arranjo.fuste_livre.diametro = 5.0                         # Ø5 fora das bitolas do muro (P.6c5c: a menor é Ø6,3)
    with pytest.raises(ValueError, match="bitola"):
        md.documento(d)


# ---------------------------------------------------------------- dados gravados e refazer

def test_dados_gravados_no_documento_e_validacao():
    d = _dados()
    doc = md.novo(d)
    assert doc.aplicacao["tipo"] == "muro" and len(doc.aplicacao["objetos"]) == len(doc.objetos)
    texto = json.dumps(dd.para_dict(doc))                        # o documento vai a JSON sem perda
    volta = dd.de_dict(json.loads(texto))
    assert am.de_dict(volta.aplicacao["dados"]) == d
    assert md.validar_aplicacao(volta.aplicacao) == []
    assert md.validar_aplicacao({"tipo": "sapata"}) == ["o desenho não é de muro"]
    erros = md.validar_aplicacao({**doc.aplicacao, "trecho": 3, "escala": 40, "perdas": 2.0})
    assert len(erros) == 3
    assert any("campos desconhecidos" in e for e in md.validar_aplicacao({**doc.aplicacao,
                                                                           "dados": {**doc.aplicacao["dados"], "x": 1}}))
    with pytest.raises(ValueError, match="cobrimentos"):
        am.para_dict(am.MuroDados(d.muro, arranjo=d.arranjo, fck=20.0, cobrimento_solo=0.13, cobrimento_livre=0.13))


def test_arranjo_gravado_junto_com_o_muro_e_documento_antigo():
    """P.6c3a (D-270): o arranjo do dimensionamento vai ao lado do muro em `aplicacao["dados"]`; o documento gravado
    antes, com o arranjo dentro do muro, é lido com aquele arranjo e dá os mesmos dados."""
    d = _dados()
    dados = md.novo(d).aplicacao["dados"]
    assert dados["arranjo"]["fuste_aterro"] == {"diametro": 16.0, "espacamento": 0.125}
    assert "arranjo" not in dados["muro"]
    antigo = json.loads(json.dumps(dados))
    antigo["muro"]["arranjo"] = antigo.pop("arranjo")
    assert am.de_dict(antigo) == d
    sem = json.loads(json.dumps(dados))
    del sem["arranjo"]
    with pytest.raises(ValueError, match="dados do muro"):
        am.de_dict(sem)


def test_refazer_mantem_o_que_foi_desenhado_a_mao_e_desfaz():
    doc = md.novo(_dados())
    h = cd.HistoricoDocumento(doc)
    # um traço do usuário no nível da forma fica
    assert h.executar(cd.criar(doc, [dd.ObjetoDesenho(nivel=md.N_FORMA, primitiva=Primitiva("Linha", [(9, 9), (10, 9)]),
                                                      id="MEU")]))
    n_antes = len(doc.objetos)
    # trecho de 5 m: N1 passa a 40 barras e N3 a 25 (contas à mão no cabeçalho); a distribuição, C = 494
    assert h.executar(md.refazer(doc, _dados(pontos=[(0.0, 0.0), (5.0, 0.0)])))
    ps = {p.marca: p for p in rf.posicoes(doc, "M1")}
    assert (ps[1].quantidade, ps[3].quantidade, ps[8].comprimento_cm) == (40, 25, 494)
    assert any(o.id == "MEU" for o in doc.objetos) and len(doc.objetos) == len(doc.aplicacao["objetos"]) + 1
    assert am.de_dict(doc.aplicacao["dados"]).muro.pontos[-1] == (5.0, 0.0)
    assert len(_prim(doc, md.N_BARRA_CORTE, "Círculo")) == 98
    h.desfazer()
    ps = {p.marca: p for p in rf.posicoes(doc, "M1")}
    assert (ps[1].quantidade, ps[3].quantidade, ps[8].comprimento_cm) == (80, 50, 994)
    assert any(o.id == "MEU" for o in doc.objetos) and len(doc.objetos) == n_antes
    # dados que o desenho não aceita são recusados sem mexer no documento
    ruim = _dados()
    ruim.aco = "CA-25"
    with pytest.raises(cd.ComandoRecusado):
        md.refazer(doc, ruim)
    assert len(doc.objetos) == n_antes


# ---------------------------------------------------------------- C declarado do ferro (núcleo)

def test_comprimento_declarado_do_ferro():
    base = dict(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], bitola=16.0, aco="50A")
    livre = fdz.Ferro(**base)
    assert livre.comprimento_cm is None and fdz.validar_ferro(livre) == []
    # sem declarar vale a convenção das medidas externas (D-139): 100 + 100 + ø·tan 45° = 201,6 → 202
    assert fdz.comprimento_cm(livre) == 202 and fdz.texto_chamada(livre).endswith("C=202")
    declarado = fdz.Ferro(**base, comprimento_cm=198)
    assert fdz.comprimento_cm(declarado) == 198 and fdz.texto_chamada(declarado).endswith("C=198")
    for ruim in (0, -3, 1.5, True, "198"):
        assert fdz.validar_ferro(fdz.Ferro(**base, comprimento_cm=ruim))
    # a chave da posição distingue o C declarado
    assert cd._chave_do_ferro(livre) != cd._chave_do_ferro(declarado)


def test_conferencia_acusa_eixo_editado_longe_do_declarado():
    doc = md.documento(_dados())
    n1 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1)
    # alonga a perna vertical em 1 m: o eixo passa de 433 para ~533 e o declarado fica velho
    xs, ys = zip(*n1.ferro.pontos)
    n1.ferro.pontos = [(x, y + (1.0 if y == max(ys) else 0.0)) for x, y in n1.ferro.pontos]
    avisos = rf.conferir(doc)
    assert [a.codigo for a in avisos] == ["COMPRIMENTO-DECLARADO"] and avisos[0].ids == (n1.id,)


# ---------------------------------------------------------------- exportação

def test_exporta_dxf_sem_erros_de_auditoria(tmp_path):
    from estructo.desenho import dxf_documento as dx
    doc = md.documento(_dados())
    dxf, _rel = dx.exportar(doc, tmp_path / "muro.dxf", "cm")
    auditor = dxf.audit()
    assert len(auditor.errors) == 0 and len(auditor.fixes) == 0
    camadas = {l.dxf.name for l in dxf.layers}
    assert {f"N{n:03d}" for n in (md.N_SECAO, md.N_HACHURA, md.N_TERRENO, md.N_NIVEL, md.N_COTA)} <= {
        c.split("-")[0] for c in camadas}
