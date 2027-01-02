"""AS.9b: a prancha de telhamento. Oráculos à mão no galpão de `test_fechamentos_as9a`: cada água tem L = 6·√1,01 = 6,02993 m, a telha passa 0,10 m do
beiral e das pontas das terças, e 15,20/0,98 m dão 15 chapas inteiras e uma de 0,50 m por água."""
import dataclasses
import math

import numpy as np
import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_telha_detalhes as td
from estructo.aplicacoes import metalica_telhamento as mt
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import produtos_fechamento as pr
from tests.test_aberturas_met20h import JANELA, PORTAO
from tests.test_fechamentos_as9a import LATERAL, OITAO, PLANTA, _parede, _produto, _telhado
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import _com_tercas

UM_METRO = dict(linha=pr.OUTRO, produto=pr.PRODUTO_LIVRE, espessura=pr.ESPESSURA_LIVRE, livre_util=1.0, livre_e=0.08, livre_peso=0.0980665)


def _docs(p, e) -> dict:
    return {d.nome: d for d in md.documentos(e, p.criterios)[0]}


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _linha(textos, marca) -> list[str]:
    """As células do quadro ao lado da marca, que é o último lugar em que ela aparece."""
    k = len(textos) - 1 - textos[::-1].index(marca)
    return textos[k:k + 6]


# --- marcas ---------------------------------------------------------------------------------------------------------
def test_chapas_em_diagonal_de_mao_trocada_nao_tem_a_mesma_marca():
    """Dois oitões de 12 m, com chapas de 1 m, subindo 10 cm por metro até o meio. Vista de fora, a 1ª chapa da frente (x de 0 a 1) sobe para a
    direita; a de trás com o mesmo x sobe para a esquerda, e é igual à 12ª da frente. São 12 formas, cada uma uma vez em cada oitão."""
    _p, e, _f, telha = _parede(OITAO, produto=UM_METRO, lateral=0.0, superior=0.0)
    # o oitão de trás, em y = 15
    atras = dict(pontos=[(12.0, 15.0, 0.0), (0.0, 15.0, 0.0), (0.0, 15.0, 6.0), (12.0, 15.0, 6.0)], u=(-1.0, 0.0, 0.0), normal=(0.0, -1.0, 0.0))
    f = _por(e, cj.FECHAMENTO, **atras, encosto=cj.NO_EIXO)
    telha = _por(e, cj.REVESTIR, base=[*telha.base, next(iter(f.barras.values()))], beiral=False, lateral=0.0, superior=0.0, **UM_METRO)
    p = fc.paginar(e, telha)
    assert len(p.chapas) == 24
    marcas = fc.marcas("TP2", p)[0]
    por_x = {}
    for c in p.chapas:
        xs = [float(p.faces[c.face].no_espaco(*q, 0.0)[0]) for q in c.contorno]
        por_x[c.face, round((min(xs) + max(xs)) / 2, 1)] = marcas[c]
    assert len(set(marcas.values())) == 12
    for k in range(12):
        x = k + 0.5
        assert por_x[0, x] == por_x[1, 12 - x] != por_x[1, x]


def test_recorte_diferente_nao_se_junta():
    """Janela de y = 1,50 a 3,50 m; chapas de 0,98 m a partir de y = −0,10. A de 0,88 a 1,86 perde 0,36 m do lado do +y, que de fora é o esquerdo; a de
    2,84 a 3,82 perde 0,66 m do lado direito e fica com 0,32 m. Duas marcas."""
    _p, e, _f, telha = _parede(aberturas=((JANELA, {}),))
    p = fc.paginar(e, telha)
    recortadas = [xs for _c, _l, corte, xs in fc.grupos(p) if corte == "Recortada"]
    assert [len(xs) for xs in recortadas] == [1, 1]
    c1, c2 = sorted((xs[0] for xs in recortadas), key=lambda c: min(p.faces[0].no_espaco(*q, 0.0)[1] for q in c.contorno))
    x1, x2 = (sorted({round(x, 2) for x, _z in fc.forma(p.faces[0], c, 0.98)[0]}) for c in (c1, c2))
    assert (x1, x2) == ([0.0, 0.36, 0.98], [0.0, 0.32, 0.98])
    na_janela = [x for x, z in fc.forma(p.faces[0], c1, 0.98)[0] if 1.7 - 1e-6 < z < 2.7 + 1e-6]       # o pé da telha está em z = 0 ou 0,10 abaixo
    assert na_janela and max(na_janela) == pytest.approx(0.36)
    itens = [i for i in fc.lista(e)[0] if i.corte != fc.ARREMATE]
    assert sum(i.area for i in itens) == pytest.approx(15.2 * 6.1 - 2.0) and sum(i.quantidade for i in itens) == len(p.chapas)


def test_contornos_de_mesmo_perimetro_tem_marcas_diferentes():
    """Janelas de 2,00 × 1,00 e de 1,00 × 2,00 m: 6,00 m de contorno cada uma, e as dobras não são as mesmas."""
    em_pe = {**JANELA, "pontos": [(0.0, 11.0, 1.6), (0.0, 12.0, 1.6), (0.0, 12.0, 3.6), (0.0, 11.0, 3.6)]}
    p, e, _f, _telha = _parede(aberturas=((JANELA, {}), (em_pe, {})))
    dos = [i for i in fc.lista(e)[0] if i.produto.startswith("Contorno")]
    assert [(i.quantidade, i.comprimento) for i in dos] == [(1, 6.0), (1, 6.0)]
    t = _textos(_docs(p, e)["Fechamento da parede - TP1"])
    assert {"Contorno de abertura 2000 × 1000", "Contorno de abertura 1000 × 2000"} <= set(t)


def test_comprimento_da_lista_em_milimetros():
    """Oitão com chapas de 1 m: ao centímetro já eram certas; na água, 6,02993 + 0,10 sai com 6130 mm, e com 0,0963 m de beiral, 6126, não 6130."""
    _p, e, _t, _telha = _telhado(inferior=0.0963)
    assert [i.comprimento for i in fc.lista(e)[0] if i.corte != fc.ARREMATE] == [6.126, 6.126]


# --- cobertura ------------------------------------------------------------------------------------------------------
def test_planta_de_telhamento():
    p, e, _t, _telha = _telhado()
    docs = _docs(p, e)
    t = _textos(docs["Planta de telhamento - TL1"])
    assert t.count("15× TL1-1") == 2 and t.count("i = 10,0 %") == 2
    # 30 × 0,98 × 6,12993 × 4,81 kg e 2 × 0,50 × 6,12993 × 4,81 kg
    assert _linha(t, "TL1-1") == ["TL1-1", "30", "980", "6130", "Inteira", "866,9"] and _linha(t, "TL1-2") == ["TL1-2", "2", "500", "6130", "Cortada", "29,5"]
    assert _linha(t, "TL1-A1")[1:5] == ["1", "Cumeeira", "600", "15200"] and _linha(t, "TL1-A2")[1:5] == ["4", "Rufo lateral", "440", "6130"]
    # rufo: 200 + 200 + 20 da pingadeira + 2 × 10 das bainhas (D-4587)
    # 2 × 15,20 × 6,129925 = 186,350 − 0,0003 m²; ao longo da água: beiral de 100 e as terças a cada L/4 = 1507 mm
    assert t.count("1507") >= 8 and t.count("100") == 2 and "186,3 m²" in t and "15200" in t
    assert {"A", "B", "C"} <= set(t) and not any("recortadas" in x for x in t)
    assert not any(n.startswith("Chapas recortadas") for n in docs)


def test_emenda_na_planta_e_no_corte():
    """Chapas de até 4 m: a emenda na 3ª terça, com 150 mm de recobrimento. 4 fiadas de 15 inteiras, duas a duas iguais."""
    p, e, _t, _telha = _telhado(comprimento=4.0)
    docs = _docs(p, e)
    t = _textos(docs["Planta de telhamento - TL1"])
    assert sum(x.startswith("15× TL1-") for x in t) == 4 and t[t.index("Recobrimento na emenda") + 1] == "150 mm"
    t = _textos(docs["Detalhes do telhamento - TL1"])
    assert any(x.endswith("EMENDA DAS TELHAS") for x in t) and "150" in t


def test_cortes_da_cobertura():
    p, e, _t, _telha = _telhado()
    doc = _docs(p, e)["Detalhes do telhamento - TL1"]
    t = _textos(doc)
    assert {"CORTE A - BEIRAL", "CORTE B - CUMEEIRA", "CORTE C - LATERAL"} <= set(t)
    # as abas da cumeeira têm 300 mm, as do rufo 200, e a telha passa 100 mm da terça
    assert t.count("300") == 2 and t.count("200") == 2 and "100" in t
    assert {"TL1-A1  CUMEEIRA", "TL1-A2  RUFO LATERAL"} <= set(t) and any(x.startswith("TÇ.1  Ue 200") for x in t)
    assert t.count("TRAPEZOIDAL 40/980, 0,50 mm") == 3


def test_o_corte_lateral_mostra_a_terca():
    """Nas duas águas o plano fica entre quem olha e a terça, a 50 mm dela."""
    p, e, _t, _telha = _telhado()
    d, = mt.das_macros(e)
    x = next(x for x in d.cortes if x.titulo == "LATERAL")
    olha = -np.cross(x.direita, x.cima)
    tercas = {round(b.inicio[0], 3) for b in e.barras_metalicas if b.funcao == "Terça"}
    # os 0,10 m entre o eixo da terça e a face da telha, na perpendicular da água, levam 10 mm em x
    a_frente = [(1000 * t - x.centro[0]) * np.sign(olha[0]) for t in tercas]
    assert min(a for a in a_frente if a > 0) == pytest.approx(50.0, abs=11.0) and abs(olha[0]) > 0.9
    t = _textos(_docs(p, e)["Detalhes do telhamento - TL1"])
    assert any(q.startswith("TÇ.1  Ue 200") for q in t[t.index("CORTE C - LATERAL"):])


def test_cobertura_girada_sai_com_as_tercas_na_horizontal():
    """O galpão girado 30°: a planta tem a mesma largura e a mesma altura da de lado, e a nota diz o giro."""
    _p, e, _t, _telha = _telhado()
    d, = mt.das_macros(e)
    v, = mt.vistas([], [d])
    reta = np.ptp([v.q(k, *q) for k in v.faces for c in d.p.chapas if c.face == k for q in c.contorno], axis=0)
    # em planta, 6,12993/√1,01 por água; a telha está 0,10 m acima do eixo da terça, na perpendicular, o que a leva 0,1 × sen para fora
    assert v.giro == 0.0 and reta == pytest.approx([2 * (6.12993 + 0.1 * 0.1) / math.sqrt(1.01), 15.2], abs=1e-4)
    g = math.radians(30.0)
    r = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    for f in d.p.faces:
        f.pontos, f.normais, f.t = [r @ np.array(x) for x in f.pontos], [r @ np.array(x) for x in f.normais], tuple(r @ np.array(f.t))
        f.__post_init__()
    v, = mt.vistas([], [d])
    girada = np.ptp([v.q(k, *q) for k in v.faces for c in d.p.chapas if c.face == k for q in c.contorno], axis=0)
    assert sorted(girada) == pytest.approx(sorted(reta), abs=1e-6) and abs(v.giro) == pytest.approx(60.0)
    assert any("girada" in n for n in mt._notas(v))


# --- paredes --------------------------------------------------------------------------------------------------------
def test_parede_com_portao_e_janela():
    p, e, _f, telha = _parede(aberturas=((JANELA, {}), (PORTAO, {"ombreiras": cj.INTEIRAS})))
    docs = _docs(p, e)
    doc = docs["Fechamento da parede - TP1.1" if len(fc.paginar(e, telha).faces) > 1 else "Fechamento da parede - TP1"]
    t = _textos(doc)
    assert {"VÃO 2000 × 1000", "VÃO 4000 × 4000"} <= set(t) and any(x.endswith("EIXO 1 - VISTA POR FORA") for x in t)
    # de fora, em x = 0 com o galpão para x > 0, o y corre da direita para a esquerda: borda (−0,10), 1,50, 3,50, 5,50, 9,50 e 15,10
    assert {"1600", "2000", "4000", "5600", "15200", "6100"} <= set(t) and "74,7 m²" in t
    quantas = sum(int(_linha(t, m)[1]) for m in {i.marca for i in fc.lista(e)[0] if i.corte != fc.ARREMATE})
    assert quantas == len(fc.paginar(e, telha).chapas)
    nomes = {"PÉ DA PAREDE", "TOPO DA PAREDE", "OMBREIRA", "VERGA", "PEITORIL"}
    cortes = {x.partition(" - ")[2] for x in _textos(docs["Detalhes do telhamento - TP1"]) if x.startswith("CORTE ")}
    assert nomes <= cortes


def test_a_vista_de_fora_poe_a_direita_de_quem_olha():
    """Parede x = 0 com o galpão para x > 0: quem olha de fora, para +x, tem o +y à esquerda."""
    _p, e, _f, _telha = _parede()
    v, = mt.vistas([], mt.das_macros(e))
    a, b = v.q(0, 1.0, 0.5), v.q(0, 2.0, 0.5)
    y = [float(v.d.p.faces[0].no_espaco(t, 0.5, 0.0)[1]) for t in (1.0, 2.0)]
    assert a[0] - b[0] == pytest.approx(y[1] - y[0]) and a[1] == pytest.approx(b[1])


def test_chapas_recortadas_com_as_medidas():
    """Oitão com chapas de 1 m, até 7,10 m: a do pé da água vai de 6500 a 6600 mm e a do alto de 7000 a 7100."""
    p, e, _f, _telha = _parede(OITAO, produto=UM_METRO, lateral=0.0, superior=0.0)
    docs = _docs(p, e)
    t = _textos(docs["Chapas recortadas - TP1"])
    assert {str(6500 + 100 * k) for k in range(7)} <= set(t) and t.count("1000") == 12
    assert sum(x.endswith("(1×)") for x in t) == 12
    assert any("Chapas recortadas - TP1" in x for x in _textos(docs["Fechamento da parede - TP1"]))


def test_recortadas_por_dentro_dizem_o_lado():
    p, e, _f, _telha = _parede(aberturas=((JANELA, {}),), lado=cj.POR_DENTRO)
    docs = _docs(p, e)
    assert any(x.endswith("Vistas por dentro do edifício; medidas em mm.") for x in _textos(docs["Chapas recortadas - TP1"]))
    assert any(x.endswith("VISTA POR DENTRO") for x in _textos(docs["Fechamento da parede - TP1"]))


def test_area_de_pe_fora_da_cota_zero():
    """De z = 1,00 a 7,50 m, com a viga em 6,00 e o banzo em 6,50: 5000, 500 e 1000 mm de baixo para cima."""
    p, e, *_ = _com_tercas()
    _por(e, cj.AREA, [(0.0, 0.0, 1.0), (0.0, 5.0, 1.0), (0.0, 5.0, 7.5), (0.0, 0.0, 7.5)], normal=(-1.0, 0.0, 0.0), sentido=cj.VERTICAL_DA_VISTA,
         **_produto("Trapezoidal 40/980", "0,50 mm"))
    t = _textos(_docs(p, e)["Fechamento da parede - PN1"])
    k = t.index("6500")
    assert t[k - 3:k] == ["5000", "500", "1000"] and "4000" not in t


def test_area_que_sobe_com_as_chapas_na_horizontal():
    """4 m em planta e 3 m de subida: 5 m na inclinação, 5 × 980 + 100 mm."""
    p, e, *_ = _com_tercas()
    _por(e, cj.AREA, [(0.0, 0.0, 6.5), (0.0, 5.0, 6.5), (4.0, 5.0, 9.5), (4.0, 0.0, 9.5)], normal=(0.0, 0.0, 1.0), sentido=cj.HORIZONTAL_DA_VISTA,
         **_produto("Trapezoidal 40/980", "0,50 mm"))
    t = _textos(_docs(p, e)["Paginação dos painéis - PN1"])
    assert {"4900", "100", "5000"} <= set(t) and "3920" not in t and "80" not in t


def test_paginacao_de_placas_no_piso():
    """12 × 5 m em placas de 1,20 × 2,50 m: 10 × 2 inteiras. O steel deck da mesma área tem a planta da laje, e não esta."""
    p, e, *_ = _com_tercas()
    _por(e, cj.AREA, PLANTA, normal=(0.0, 0.0, 1.0), sentido=cj.VERTICAL_DA_VISTA, **_produto("Painel Wall 1,20 × 2,50 m", "40 mm"), amarrar=False)
    docs = _docs(p, e)
    t = _textos(docs["Paginação dos painéis - PN1"])
    assert _linha(t, "PN1-1")[1:5] == ["20", "1200", "2500", "Inteira"] and "60,0 m²" in t
    assert mt.LISTA in docs and not any(n.startswith("Laje de steel deck") for n in docs)


def test_o_corte_do_canto_e_o_do_arremate_da_propria_parede():
    """Lateral e oitão se encontram em (0, 0): a peça dali é da lateral, lançada antes, e o oitão detalha a dele, em x = 12."""
    p, e, *_ = _com_tercas()
    for onde in (LATERAL, OITAO):
        f = _por(e, cj.FECHAMENTO, **onde)
        _por(e, cj.REVESTIR, base=list(f.barras.values())[:1])
    t = _textos(_docs(p, e)["Detalhes do telhamento - TP2"])
    canto = t[next(k for k, x in enumerate(t) if x.endswith("CANTO")):]
    assert any(x.startswith("TP2-A") and x.endswith("CANTO") for x in canto) and canto.count("150") >= 2


def test_canto_dividido_na_altura():
    """A telha da lateral para em z = 2,50 m: o canto do oitão começa ali, e o corte passa por ele, acima da lateral."""
    p, e, *_ = _com_tercas()
    for onde, v in ((LATERAL, {"superior": -3.5, "beiral": False}), (OITAO, {})):
        f = _por(e, cj.FECHAMENTO, **onde)
        _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], **v)
    d = next(d for d in mt.das_macros(e) if d.nome == "TP2")
    x = next(x for x in d.cortes if x.titulo == "CANTO")
    assert x.centro[2] > 2500.0
    t = _textos(_docs(p, e)["Detalhes do telhamento - TP2"])
    canto = t[next(k for k, y in enumerate(t) if y.endswith("- CANTO")):]
    assert any(y.startswith("TP2-A") and y.endswith("CANTO") for y in canto) and canto.count("150") >= 2


# --- detalhes típicos -----------------------------------------------------------------------------------------------
def _nos_cortes(monkeypatch, p, e, nome="TL1"):
    """`do(título)`: (o corte, os corpos, [(cabeça em mm do corte, sentido da cabeça, comprimento)]) com os parafusos desenhados nele."""
    feitos, de_antes = [], td.parafuso

    def anotar(f, q, n, compr, d=5.5):
        feitos.append((np.array(q, float), np.array(n, float), compr))
        de_antes(f, q, n, compr, d)
    monkeypatch.setattr(td, "parafuso", anotar)
    d = next(d for d in mt.das_macros(e) if d.nome == nome)
    o = md.montar(e, p.criterios).o
    tudo = mt.corpos(e, [d]) + [c for x in o.cena.pecas for c in x.corpos]

    def do(titulo):
        feitos.clear()
        c = next(c for c in d.cortes if c.titulo == titulo)
        mt._um_corte(mt._Folha(mt.ESCALA_DOS_CORTES), o, d, c, tudo, "TERÇA")
        return c, tudo, list(feitos)
    return do


def test_secao_da_telha_40_980():
    """Crista de 40 e rampa de 40 mm num passo de 196: em x = 0 a onda alta, em 60 a baixa. A telha de 1040 passa 30 mm de cada lado da útil, e ali
    já desceu 10 dos 40 mm da rampa."""
    p = pr.PRODUTOS["Trapezoidal 40/980"]
    pontos = td.onda(p, -30.0, 1010.0)
    assert pontos[0] == pytest.approx((-30.0, 30.0)) and pontos[-1] == pytest.approx((1010.0, 30.0))
    assert np.array([q for q in pontos if 0 < q[0] < 196]) == pytest.approx(np.array([(20.0, 40.0), (60.0, 0.0), (136.0, 0.0), (176.0, 40.0)]))
    # 980/196 = 5 ondas baixas por telha: ficam as das pontas e duas das do meio
    assert td.nas_ondas(5) == [0, 1, 3, 4] and td.nas_ondas(4) == [0, 1, 2, 3] and td.nas_ondas(13) == [0, 4, 8, 12] and td.nas_ondas(2) == [0, 1]
    p, e, _t, _telha = _telhado()
    t = _textos(_docs(p, e)["Detalhes do telhamento - TL1"])
    assert {"LARGURA ÚTIL 980", "LARGURA TOTAL 1040", "40", "60", "RECOBRIMENTO LATERAL"} <= set(t) and t.count("196") == 5
    assert t.count('PFS 12-14x3/4" COM ARRUELA E NEOPRENE') == 1 and t.count("04x POR TELHA EM CADA TERÇA") == 3          # na seção, no beiral e na lateral


def test_disposicao_com_emenda():
    """Terças a cada 1507,48 mm e emenda na 3ª, com 75 mm para cada lado: 100 + 3014,97 + 75 = 3190 e 3014,97 + 75 = 3090 mm."""
    p, e, _t, _telha = _telhado(comprimento=4.0)
    t = _textos(_docs(p, e)["Detalhes do telhamento - TL1"])
    assert t.count("R=150") == 2 and t.count("1507") == 8 and t.count("75") == 2
    assert sum(x.endswith("L=3190") for x in t) == 2 and sum(x.endswith("L=3090") for x in t) == 2


def test_parafuso_no_meio_da_mesa_e_a_60_mm_da_ponta(monkeypatch):
    """No beiral a telha passa 100 mm do eixo da terça e o parafuso vai ao meio da mesa de 75 mm. Na cumeeira, com abas de 300 mm, a costura fica a
    240 mm da dobra, na inclinação de 10 %."""
    p, e, _t, _telha = _telhado()
    do_corte = _nos_cortes(monkeypatch, p, e)
    c, tudo, do_beiral = do_corte("BEIRAL")
    (q, sentido, compr), = do_beiral
    assert compr == 19.0
    # as duas quinas da mesa de cima da terça do beiral, medidas na direção da água
    ao_longo, fora = np.array([math.cos(math.atan(0.1)), -math.sin(math.atan(0.1))]), np.array([math.sin(math.atan(0.1)), math.cos(math.atan(0.1))])
    B = np.column_stack([c.direita, c.cima])
    vs = np.vstack([np.vstack(x.faces) for x in tudo if x.tipo == pd.PERFIL])
    na = (vs - c.centro) @ B
    # os cantos dobrados descem até 2t = 5,3 mm antes de a mesa chegar aos 75 mm
    na = na[(np.abs(na @ fora) < 5.4) & (np.abs(na @ ao_longo + 100.0) < 80.0)] @ ao_longo
    assert na.max() - na.min() == pytest.approx(75.0, abs=0.5) and q @ ao_longo == pytest.approx((na.max() + na.min()) / 2, abs=0.5)
    assert sentido == pytest.approx(fora)
    _c, _tudo, da_cumeeira = do_corte("CUMEEIRA")
    assert [compr for _q, _n, compr in da_cumeeira] == [22.0, 22.0]                                # a terça fica no fim das telhas: ali não há onde prender
    (x1, y1), (x2, y2) = sorted(tuple(q) for q, _n, _c in da_cumeeira)
    # duas vezes 240 mm na inclinação; na horizontal, 240/√1,01
    assert x2 - x1 == pytest.approx(2 * 240 / math.sqrt(1.01), abs=0.5) and y1 == pytest.approx(y2, abs=0.5)


def test_a_cabeca_do_parafuso_fica_do_lado_de_fora(monkeypatch):
    """Na verga e no peitoril o de fora é a direita; na ombreira e no canto, vistos do alto, embaixo."""
    p, e, _f, _telha = _parede(aberturas=((JANELA, {}),))
    do = _nos_cortes(monkeypatch, p, e, "TP1")
    for titulo, sentido in (("VERGA", (1, 0)), ("PEITORIL", (1, 0)), ("OMBREIRA", (0, -1)), ("CANTO", (0, -1))):
        feitos = do(titulo)[2]
        assert 22.0 in [compr for _q, _n, compr in feitos], titulo                             # há costura no arremate
        assert all(n == pytest.approx(np.array(sentido, float), abs=1e-6) for _q, n, _c in feitos), titulo


@pytest.mark.parametrize("produto", [_produto("Trapezoidal 40/980", "0,43 mm"), _produto("Trapezoidal 25/1020", "0,50 mm"), _produto("Ondulada 17/980", "0,50 mm")])
def test_telha_por_dentro_tem_a_costura(monkeypatch, produto):
    """No peitoril a chapa contorna a janela em dois trechos e a crista dela sai assim mesmo; no canto cabem as duas abas de 150 mm.

    O parafuso entra pela telha: a cabeça fica do lado oposto ao da longarina, que o corte põe à direita (e embaixo, visto do alto).
    """
    p, e, _f, _telha = _parede(produto=produto, aberturas=((JANELA, {}),), lado=cj.POR_DENTRO)
    do = _nos_cortes(monkeypatch, p, e, "TP1")
    for titulo, sentido in (("PEITORIL", (1, 0)), ("CANTO", (0, -1))):
        feitos = do(titulo)[2]
        assert [compr for _q, _n, compr in feitos].count(22.0) == 1, titulo
        assert all(n == pytest.approx(np.array(sentido, float), abs=1e-6) for _q, n, _c in feitos), titulo
    t = _textos(_docs(p, e)["Detalhes do telhamento - TP1"])
    canto = t[next(k for k, x in enumerate(t) if x.endswith("- CANTO")):next(k for k, x in enumerate(t) if x.endswith("- VERGA"))]
    assert canto.count("150") == 2


def test_no_canto_o_parafuso_fica_na_longarina(monkeypatch):
    """A longarina acaba antes da telha: nenhum parafuso de apoio depois da ponta dela."""
    p, e, _f, _telha = _parede(produto=_produto("Ondulada 17/980", "0,50 mm"))
    c, _tudo, feitos = _nos_cortes(monkeypatch, p, e, "TP1")("CANTO")
    ys = [q[1] for b in e.barras_metalicas if b.funcao == "Longarina" for q in (b.inicio, b.fim)]
    onde = [(c.centro + q[0] * c.direita)[1] / 1000 for q, _n, compr in feitos if compr == 19.0]
    assert onde and all(min(ys) + 0.02 < y < max(ys) - 0.02 for y in onde)


def test_a_onda_alta_aparece_na_agua_so(monkeypatch):
    """No topo de uma água só a crista fica além da janela do corte: ela sai assim mesmo, e o rufo é costurado nela a 60 mm da ponta da aba de 200."""
    p, e, _t, tercas = _com_tercas(contorno=cj.UMA_AGUA)
    _por(e, cj.COBRIR, base=list(tercas.barras.values()))
    _c, _tudo, feitos = _nos_cortes(monkeypatch, p, e)("TOPO DA ÁGUA")
    (q, n, _compr), = [x for x in feitos if x[2] == 22.0]
    assert n == pytest.approx(np.array([-0.1, 1.0]) / math.sqrt(1.01), abs=1e-6)
    # da dobra, na ponta da telha e na altura da onda, 200 − 60 mm para trás
    assert -q @ np.array([1.0, 0.1]) / math.sqrt(1.01) == pytest.approx(140.0, abs=2.5) and q @ n == pytest.approx(42.0, abs=2.0)


def test_disposicao_do_oitao_fora_do_pilar_do_meio():
    """Oitão de 12 m com pilar no meio: o corte passa a 0,37 da largura, e fora da janela quando ela está ali."""
    _p, e, _f, _telha = _parede(OITAO)
    d, = mt.das_macros(e)
    t0, _s0, t1, _s1 = d.p.faces[0].regiao.bounds
    (_face, t, _a, _b), = td.disposicao(d).faces
    assert t == pytest.approx(t0 + 0.37 * (t1 - t0))
    d.p.faces[0].vaos = [(t - 0.5, t + 0.5, 1.0, 2.0, False)]
    (_face, t, _a, _b), = td.disposicao(d).faces
    assert t == pytest.approx(t0 + 0.63 * (t1 - t0))


def test_o_que_passa_do_usual_sai_em_nota():
    p, e, _t, _telha = _telhado()
    t = " ".join(_textos(_docs(p, e)["Detalhes do telhamento - TL1"]))
    assert "na cumeeira a telha acaba a 0 mm do eixo do apoio" in t and "no beiral" not in t and "fita de" not in t
    p, e, _t, _telha = _telhado(inferior=0.0)
    assert "no beiral a telha acaba a 0 mm do eixo do apoio" in " ".join(_textos(_docs(p, e)["Detalhes do telhamento - TL1"]))
    p, e, _t, _telha = _telhado(inferior=0.35)
    assert "a telha passa 350 mm da última terça no beiral" in " ".join(_textos(_docs(p, e)["Detalhes do telhamento - TL1"]))


def test_corte_interrompido():
    """De 260 a 1040 mm não se desenha: ficam 30 mm no lugar de 780, e a longarina a 1200 vai para 450. No topo, para o outro lado."""
    x = mt.Corte("A", "PÉ", np.zeros(3), np.zeros(3), np.zeros(3), ((-300.0, 160.0), (-150.0, 1360.0)), 0, (), salto=(260.0, 1040.0))
    assert [tuple(x.mapa((5.0, y))) for y in (0.0, 260.0, 1040.0, 1200.0)] == [(5.0, 0.0), (5.0, 260.0), (5.0, 290.0), (5.0, 450.0)]
    assert x.partes == [((-300.0, 160.0), (-150.0, 260.0)), ((-300.0, 160.0), (1040.0, 1360.0))]
    x.salto = (-1040.0, -260.0)
    assert [x.mapa((0.0, y))[1] for y in (0.0, -260.0, -1040.0, -1200.0)] == [0.0, -260.0, -290.0, -450.0]
    p, e, _f, _telha = _parede()
    t = _textos(_docs(p, e)["Detalhes do telhamento - TP1"])
    # a primeira longarina está a 1200 mm do pé: a cota é a da peça, e não a do papel
    assert t.count("1200") == 2 and "04x POR TELHA EM CADA LONGARINA" in t


def test_isofachada_com_o_clipe_e_os_parafusos_do_manual():
    """AS.2z6, pedido do Eng. Rodrigo de 02/01/2027: 1 clipe por painel em cada longarina e 2 parafusos 12-14 × 1.1/2" por clipe (manual do Isofachada)."""
    p, e, _f, _telha = _parede(produto={"linha": pr.ISOTERMICO, "produto": "Isofachada 1100", "espessura": "50 mm"})
    t = _textos(_docs(p, e)["Detalhes do telhamento - TP1"])
    assert "DISPOSIÇÃO DOS PAINÉIS" in t and not any(x.startswith("SEÇÃO") or "pelo fabricante" in x for x in t)
    junto = " ".join(t)
    assert "CLIPE PAINEL 50 mm 01x POR PAINEL EM CADA LONGARINA" in junto and 'PFS 12-14x1.1/2" 02x POR CLIPE' in junto


def test_painel_isotermico_nao_ganha_parafuso_de_telha(monkeypatch):
    """O de que não há manual; a mesma seção com outro nome."""
    outro = dataclasses.replace(pr.PRODUTOS["Isofachada 1100"], nome="Painel frigorífico 1100")
    monkeypatch.setitem(pr.PRODUTOS, outro.nome, outro)
    p, e, _f, _telha = _parede(produto={"linha": pr.ISOTERMICO, "produto": outro.nome, "espessura": "50 mm"})
    docs = _docs(p, e)
    assert not any(n.startswith("Fixações") for n in docs)
    t = _textos(docs["Detalhes do telhamento - TP1"])
    assert "DISPOSIÇÃO DOS PAINÉIS" in t and not any("PFS" in x or x.startswith("SEÇÃO") for x in t) and any("pelo fabricante" in x for x in t)


# --- emissão --------------------------------------------------------------------------------------------------------
def test_lista_na_emissao_soma_o_mesmo_que_a_janela():
    p, e, _t, _telha = _telhado()
    itens = fc.lista(e)[0]
    t = _textos(_docs(p, e)[mt.LISTA])
    chapas = sum(i.massa for i in itens if i.corte != fc.ARREMATE)
    assert chapas == pytest.approx(2 * 15.2 * 6.12993 * 4.81, rel=1e-5) and "TOTAL 32 CHAPAS, 896,3 kg" in t
    assert all(i.marca in t for i in itens)


def test_escolha_por_nome_e_sem_fechamento_nada_muda():
    p, e, _t, _telha = _telhado()
    itens = {i.nome: i for i in md.inventario(md.montar(e, p.criterios))}
    nomes = {"Planta de telhamento - TL1", "Detalhes do telhamento - TL1", mt.LISTA}
    assert nomes <= set(itens) and "Chapas recortadas - TL1" not in itens
    saiu = {d.nome for d in md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({"Planta de telhamento - TL1"})))[0]}
    assert saiu == {"Planta de telhamento - TL1"}
    p, e, *_ = _com_tercas()
    assert not any("telh" in d.lower() or "chapas recortadas" in d.lower() for d in _docs(p, e))
