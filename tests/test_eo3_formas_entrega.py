"""EO.3 (07/12/2026): a planta de fôrmas no nível da entrega do escritório (título, arquitetura ao fundo, detalhes
típicos sugeridos, cotas internas sem repetição). Oráculos: medidas da folha 009 da entrega real (título com 25 / 18,75 /
12,5 cm em 1:50 = 5 / 3,75 / 2,5 mm de papel) e contas à mão escritas em cada teste. Sem dados da obra."""
from __future__ import annotations

from types import SimpleNamespace as NS

import ezdxf
import pytest

from estructo.desenho import formas_entrega as fe
from estructo.desenho import planta_dxf as pd
from estructo.desenho import referencia_externa as rx
from estructo.desenho.gerar_folhas import repetida


def _pav(nome="02-SUPERIOR", tipo="", cota=13.95, **campos):
    base = dict(id="p1", nome=nome, tipo=tipo, cota=cota, desenhos=[], lajes=[], sapatas=[], blocos=[], vigas=[],
                pilares=[])
    base.update(campos)
    return NS(**base)


def _edificio(*pavs):
    return NS(pavimentos=list(pavs), instancias_de=lambda _id: [])


def test_nome_curto_pelo_tipo_e_sem_o_numero_do_tqs():
    assert fe.nome_curto(_pav("01-TERREO", "Térreo")) == "TÉRREO"
    assert fe.nome_curto(_pav("02-SUPERIOR")) == "SUPERIOR"
    assert fe.nome_curto(_pav("Mezanino")) == "MEZANINO"


def test_linhas_do_titulo_como_a_folha_009():
    pav = _pav("01-TERREO", "Térreo", 10.5)
    linhas = fe.linhas_do_titulo(_edificio(pav), pav, 50)
    # 009: «PLANTA DE FÔRMAS DO PAVIMENTO TÉRREO / NÍVEL: +10,50m / ESCALA 1/50», 25 / 18,75 / 12,5 cm em 1:50
    assert linhas == [("PLANTA DE FÔRMAS DO PAVIMENTO TÉRREO", 5.0), ("NÍVEL: +10,50m", 3.75), ("ESCALA 1/50", 2.5)]


def test_titulo_da_locacao_pelo_que_a_fundacao_tem():
    from estructo.modelo.emissao import TIPO_FUNDACAO
    pav = _pav("00-FUND", TIPO_FUNDACAO, 9.5, sapatas=[1])
    assert fe.linhas_do_titulo(_edificio(pav), pav, 50)[0][0] == "PLANTA DE LOCAÇÃO DE SAPATAS E PILARES"
    assert fe.titulo_embaixo(pav) and not fe.titulo_embaixo(_pav())


def test_titulo_no_canto_superior_esquerdo():
    pav = _pav()
    tracos = [pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (10.0, 20.0)),))]
    t = fe.tracos_do_titulo(_edificio(pav), pav, tracos, 50)
    k = 50 / 1000.0                       # m por mm de papel
    # última linha (ESCALA) 10 mm acima do alto (20 m); as de cima a 6,0 e 6,2 mm de entrelinha
    bases = [round(x.pontos[0][0][1], 6) for x in t]
    assert bases == [round(20 + (10 + 6.0 + 6.2) * k, 6), round(20 + (10 + 6.0) * k, 6), round(20 + 10 * k, 6)]
    assert all(x.pontos[0][0][0] == 0.0 for x in t)
    assert [round(x.altura / k, 3) for x in t] == [5.0, 3.75, 2.5]


def test_titulo_proprio_nao_repete():
    pav = _pav(desenhos=[NS(tipo="Título")])
    assert fe.tracos_do_titulo(_edificio(pav), pav, [pd.Traco("Viga", "face", "linha", (((0, 0), (1, 1)),))], 50) == []


def test_recorte_da_polilinha_na_caixa():
    caixa = (0.0, 0.0, 10.0, 10.0)
    # reta de x=-5 a x=15 em y=5: fica de 0 a 10
    assert fe.recortar_polilinha(((-5.0, 5.0), (15.0, 5.0)), False, caixa) == [((0.0, 5.0), (10.0, 5.0))]
    # entra, sai e volta a entrar: dois pedaços
    pedacos = fe.recortar_polilinha(((2, 2), (2, 20), (8, 20), (8, 2)), False, caixa)
    assert pedacos == [((2, 2), (2.0, 10.0)), ((8.0, 10.0), (8, 2))]
    # inteira fora: nada; inteira dentro e fechada: continua a mesma
    assert fe.recortar_polilinha(((20, 20), (30, 30)), False, caixa) == []
    quadrado = ((1, 1), (2, 1), (2, 2), (1, 2))
    assert fe.recortar_polilinha(quadrado, True, caixa) == [quadrado]


def _referencia(ambientes):
    conteudo = {"tamanho_real": True, "primitivas": [],
                "referencia": {**rx.CONFIG_PADRAO, "arquivo": "arq.dxf", "ambientes": ambientes}}
    return NS(id="ref1", tipo="Detalhe", pontos=[(0.0, 0.0)], conteudo=conteudo)


def test_arquitetura_cinza_recortada_e_com_os_ambientes():
    ref = _referencia([["Cozinha", 5.0, 5.0, 0.17], ["A= 14,25 m²", 5.0, 4.7, 0.17], ["Calçada", 30.0, 5.0, 0.17]])
    pav = _pav(desenhos=[ref])
    viga = pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)),), True)
    cota = pd.Traco("Cota", "linha", "cota", (((0.0, 12.0), (10.0, 12.0), (5.0, 13.0)),))
    muro_da_arq = pd.Traco("Desenho", "linha", "linha", (((-20.0, 5.0), (40.0, 5.0)),), elemento_id="ref1")
    textura = pd.Traco("Desenho", "linha", "linha", (((3.0, 3.0), (3.01, 3.01)),), elemento_id="ref1")
    saida = fe.arquitetura_ao_fundo(pav, [viga, cota, muro_da_arq, textura], 50)
    assert viga in saida and cota in saida
    arq = [t for t in saida if t.elemento_id == "ref1"]
    assert all(t.objeto == "Vizinho" for t in arq)
    linhas = [t for t in arq if t.tipo == "linha"]
    # a caixa é a da estrutura (a viga; a cota não conta) com 0,3 m de folga: a linha vai de -0,3 a 10,3
    assert len(linhas) == 1
    (a, b), = linhas[0].pontos
    assert a == pytest.approx((-0.3, 5.0)) and b == pytest.approx((10.3, 5.0))
    textos = sorted(t.texto for t in arq if t.tipo == "texto")
    assert textos == ["A= 14,25 m²", "Cozinha"]        # a calçada (x = 30 m) fica fora
    # 17 cm do Revit em 1:50 = 3,4 mm de papel, limitado a 3,0 mm
    assert all(round(t.altura / 0.05, 3) == 3.0 for t in arq if t.tipo == "texto")
    assert len(fe.arquitetura_ao_fundo(pav, [viga, muro_da_arq], 50, ambientes=False)) == 2


def test_sem_referencia_a_planta_passa_igual():
    t = [pd.Traco("Viga", "face", "linha", (((0, 0), (1, 1)),))]
    assert fe.arquitetura_ao_fundo(_pav(), t, 50) == t


def test_ambientes_lidos_do_dxf_em_cm():
    doc = ezdxf.new()
    msp = doc.modelspace()
    doc.layers.add("Identificadores de ambiente")
    m = msp.add_mtext("Cozinha\\PA= 14,25 m²", dxfattribs={"layer": "Identificadores de ambiente",
                                                         "char_height": 17, "insert": (500, 300)})
    m.dxf.attachment_point = 5                         # meio centro
    msp.add_text("Nota de obra", dxfattribs={"layer": "Notas", "height": 17, "insert": (0, 0)})
    msp.add_text("A= 3,00 m²", dxfattribs={"layer": "Qualquer", "height": 10, "insert": (100, 100)})
    amb = rx.ambientes_do_documento(doc, 0.01)
    textos = [a[0] for a in amb]
    assert textos == ["Cozinha", "A= 14,25 m²", "A= 3,00 m²"]      # a nota de obra fica fora
    # MTEXT de 2 linhas centrado: o meio da 1ª linha a 0,8 altura acima do ponto, a 2ª 1,6 altura abaixo dela
    assert amb[0][1:] == [5.0, pytest.approx(3.0 + 0.8 * 0.17), 0.17]
    assert amb[1][2] == pytest.approx(3.0 + 0.8 * 0.17 - 1.6 * 0.17)


def test_config_da_referencia_valida_os_ambientes():
    cfg = {**rx.CONFIG_PADRAO, "ambientes": [["Sala", 1.0, 2.0, 0.17]]}
    assert rx.validar_config(cfg, 0) == []
    assert rx.validar_config({**cfg, "ambientes": [["Sala", 1.0, 2.0]]}, 0)


def _cota(p1, p2, pos, orientacao="horizontal"):
    return NS(pontos=[p1, p2, pos], orientacao=orientacao)


def test_cota_repetida_uma_por_vao():
    existente = _cota((0.0, 0.0), (3.27, 0.0), (1.0, 2.0))
    # mesma medida no mesmo vão, linha 3 m abaixo, sem viga entre as duas: repete
    assert repetida(_cota((0.0, 0.0), (3.27, 0.0), (1.0, -1.0)), [existente])
    # com uma viga entre as linhas (outro vão): não repete
    viga = NS(pontos=[(-1.0, 0.5), (5.0, 0.5)])
    assert not repetida(_cota((0.0, 0.0), (3.27, 0.0), (1.0, -1.0)), [existente], [viga])
    # a menos de 1 m, repete mesmo com viga entre as duas
    assert repetida(_cota((0.0, 0.0), (3.27, 0.0), (1.0, 1.2)), [existente], [NS(pontos=[(-1, 1.6), (5, 1.6)])])
    # medida diferente (2 cm a mais) ou outra orientação: não repete
    assert not repetida(_cota((0.0, 0.0), (3.29, 0.0), (1.0, 2.0)), [existente])
    assert not repetida(_cota((0.0, 0.0), (0.0, 3.27), (2.0, 1.0), "vertical"), [existente])


def test_detalhes_sugeridos_por_pavimento():
    from estructo.modelo.emissao import TIPO_FUNDACAO
    trel = NS(tipo="Treliçada", espessura=0.16, cargas=[], cargas_lineares=[NS()], rebaixo=0.0)
    trel20 = NS(tipo="Treliçada", espessura=0.20, cargas=[NS(valor=5.0)], cargas_lineares=[NS()], rebaixo=0.0)
    fund = _pav("00-FUND", TIPO_FUNDACAO, 9.5, id="f", sapatas=[1])
    ter = _pav("01-TER", "Térreo", 10.5, id="t")
    sup = _pav("02-SUP", cota=13.95, id="s", lajes=[trel])
    cob = _pav("03-COB", "Cobertura", 17.2, id="c", lajes=[trel20])
    atico = _pav("04-ATICO", "Ático", 19.5, id="a", lajes=[NS(tipo="Maciça", espessura=0.1,
                                                                 cargas=[NS(valor=6.0)], cargas_lineares=[], rebaixo=0.0)])
    e = NS(pavimentos=[fund, ter, sup, cob, atico], pilares=[])
    assert fe.tipicos_sugeridos(e, fund) == ["FUN-SAPATA1"]
    assert fe.tipicos_sugeridos(e, ter) == ["DET-COBRIMENTOS"]          # primeiro acima da fundação
    # a Superior (só h=16) leva o corte de todas as espessuras treliçadas do edifício, como a folha 012
    assert fe.tipicos_sugeridos(e, sup) == ["LAJ-CORTE-H16", "LAJ-CORTE-H20", "LAJ-VIGOTA-JUSTAPOSTA"]
    # a caixa d'água só no pavimento mais baixo com laje de 5 kN/m² ou mais (a Cobertura, não o Ático)
    assert fe.tipicos_sugeridos(e, cob)[-1] == "FOR-CXDG-PERSPECTIVA"
    # parede sobre laje fora da Cobertura (a carga linear lá é platibanda; a 021 não leva)
    assert "LAJ-VIGOTA-JUSTAPOSTA" not in fe.tipicos_sugeridos(e, cob)
    assert "FOR-CXDG-PERSPECTIVA" not in fe.tipicos_sugeridos(e, atico)
    # só os que a biblioteca tem
    assert fe.tipicos_sugeridos(e, sup, ["LAJ-CORTE-H16"]) == ["LAJ-CORTE-H16"]


def _viga(x0, y0, x1, y1):
    return NS(pontos=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], dfs=0.0)


def test_pavimento_pequeno_vai_encartado_na_folha_de_baixo():
    from estructo.modelo.emissao import TIPO_FUNDACAO
    fund = _pav("00-FUND", TIPO_FUNDACAO, 9.5, id="f")
    sup = _pav("02-SUP", cota=13.95, id="s", vigas=[_viga(0, 0, 12, 20)])           # 240 m²
    hall = _pav("03-HALL", cota=16.2, id="h", vigas=[_viga(0, 0, 4, 3)])            # 12 m² < 25 % de 240
    cob = _pav("03-COB", "Cobertura", 17.2, id="c", vigas=[_viga(0, 0, 12, 20)])
    atico = _pav("04-ATICO", "Ático", 19.5, id="a", vigas=[_viga(0, 0, 5, 7)])      # pequeno, mas o mais alto
    e = NS(pavimentos=[fund, sup, hall, cob, atico], instancias_de=lambda _id: [])
    assert fe.destino_do_encarte(e, hall) is sup
    assert fe.destino_do_encarte(e, atico) is None and fe.destino_do_encarte(e, sup) is None
    # título só com o nome (folha 012: «COB. HALL ENTRADA / NÍVEL / ESCALA») e quadro tracejado em volta
    # OBRA-3 R02 (09/12/2026, D-1336): «COB. HALL», como a 012 da entrega (o «ENTRADA» é da arquitetura)
    assert fe.linhas_do_titulo(e, hall, 50)[0] == ("COB. HALL", 5.0)
    t = fe.tracos_do_titulo(e, hall, [pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (4.0, 3.0)),))], 50)
    quadro = [x for x in t if x.parte == "quadro"]
    assert len(quadro) == 1 and len(quadro[0].pontos) > 4                          # em pedaços (tracejado)
    xs = [p[0] for seg in quadro[0].pontos for p in seg]
    assert min(xs) == pytest.approx(-8 * 0.05) and max(xs) == pytest.approx(4 + 8 * 0.05)   # 8 mm de folga


def test_so_o_encarte_tira_o_que_nao_e_do_pavimento():
    from estructo.modelo.emissao import TIPO_FUNDACAO
    sup = _pav("02-SUP", cota=13.95, id="s", vigas=[_viga(0, 0, 12, 20)])
    hall = _pav("03-HALL", cota=16.2, id="h", vigas=[_viga(0, 0, 4, 3)])
    cob = _pav("03-COB", "Cobertura", 17.2, id="c", vigas=[_viga(0, 0, 12, 20)])
    e = NS(pavimentos=[_pav("F", TIPO_FUNDACAO, 9.5, id="f"), sup, hall, cob])
    viga = pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (4.0, 3.0)),))
    pilar_perto = pd.Traco("Pilar", "contorno", "linha", (((4.1, 3.1), (4.4, 3.4)),))
    pilar_longe = pd.Traco("Pilar", "contorno", "linha", (((10.0, 18.0), (10.3, 18.3)),))
    assert fe.so_o_encarte(e, hall, [viga, pilar_perto, pilar_longe]) == [viga, pilar_perto]
    assert fe.so_o_encarte(e, sup, [viga, pilar_longe]) == [viga, pilar_longe]


def test_tracejado():
    segs = fe.tracejado((0.0, 0.0), (10.0, 0.0), 4.0, 1.5)
    assert segs == [((0.0, 0.0), (4.0, 0.0)), ((5.5, 0.0), (9.5, 0.0))]


# --------------------------------------------------------------------------------------- rodada 3 (D-1324, D-1325)
def test_terreno_do_documento_acha_o_trapezio_do_lote():
    """Oráculo à mão: quatro linhas soltas formando o lote em trapézio (1455,5 cm em cima, 1511,1 embaixo, 32 m de
    fundo, como o «_Em vista_» da OBRA-3) e uma linha longa solta: o terreno é o trapézio."""
    import ezdxf

    from estructo.desenho import referencia_externa as rx
    d = ezdxf.new()
    m = d.modelspace()
    lote = [(-462, 1579), (993, 1579), (1021, -1621), (-490, -1621)]
    for a, b in zip(lote, lote[1:] + lote[:1]):
        m.add_line(a, b, dxfattribs={"layer": "_Em vista_"})
    m.add_line((-2000, 0), (2000, 0), dxfattribs={"layer": "Linhas"})
    t = rx.terreno_do_documento(d, 0.01)
    assert len(t) == 4
    assert sorted((round(x, 2), round(y, 2)) for x, y in t) == sorted((x / 100, y / 100) for x, y in lote)


def test_terreno_pelas_layers_sem_quadrilatero():
    import ezdxf

    from estructo.desenho import referencia_externa as rx
    d = ezdxf.new()
    d.modelspace().add_line((0, 0), (300, 0), dxfattribs={"layer": "LOTE"})
    d.modelspace().add_line((0, 0), (0, 200), dxfattribs={"layer": "LOTE"})
    assert rx.terreno_do_documento(d, 0.01) == [[0.0, 0.0], [3.0, 0.0], [3.0, 2.0], [0.0, 2.0]]


def test_x_na_altura_do_trapezio():
    from estructo.desenho import formas_entrega as fe
    lote = [(0.0, 0.0), (10.0, 0.0), (9.0, 20.0), (1.0, 20.0)]
    assert fe._x_na_altura(lote, 20.0, True) == 1.0
    assert fe._x_na_altura(lote, 0.0, False) == 10.0
    assert fe._x_na_altura(lote, 10.0, True) == 0.5        # meio do lado esquerdo


def test_quantitativos_somados_do_encarte():
    """012 da entrega: a tabela da Superior com a Cob. Hall soma os dois por grupo."""
    from estructo.desenho import quantitativos_planta as qp
    a = qp.Quantitativo("02-SUPERIOR", 1, [("Pilares", 90.0, 5.0), ("Vigas", 160.0, 14.0)], 200.0)
    b = qp.Quantitativo("03-HALL", 1, [("Vigas", 6.0, 0.5), ("Lajes", 8.0, 1.2)], 10.0)
    s = qp.somar(a, [b], "02-SUPERIOR/HALL")
    assert s.pavimento == "02-SUPERIOR/HALL"
    assert s.linhas == [("Pilares", 90.0, 5.0), ("Vigas", 166.0, 14.5), ("Lajes", 8.0, 1.2)]
    assert s.area == 210.0


def test_eixo_principal_com_o_estilo_tqs_0004():
    """07/12 (Eng. Rodrigo): eixo do TQS = traço longo e dois curtos. Oráculo: ESTILO_TQS_0004 dos DXF da entrega
    (0,5 −0,4 0,1 −0,4 0,1 −0,5, comprimento 2,0) e o PDF da 002, onde o traço longo mede 5,08 mm (fator 10,16)."""
    from estructo.desenho import planta_dxf
    tqs = (2.0, 0.5, -0.4, 0.1, -0.4, 0.1, -0.5)
    assert planta_dxf.PADRAO_EIXO_PRINCIPAL == pytest.approx(tuple(v * 10.16 for v in tqs))


def test_pavimento_pequeno_mais_baixo_vai_na_folha_de_cima_d1691():
    """D-1691 (OBRA-9, 010 da entrega): o Subsolo (vigas V1–V4, ~8 × 5 m, sobre as sapatas) não tem pavimento grande
    embaixo e sai encartado na folha de fôrmas do Térreo, o de cima."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    fund = _pav("FUND", TIPO_FUNDACAO, -1.55, id="f")
    sub = _pav("SUBSOLO", cota=-1.05, id="ss", vigas=[_viga(0, 0, 8, 5)])           # 40 m² < 25 % de 300
    ter = _pav("TERREO", cota=0.45, id="t", vigas=[_viga(0, 0, 30, 10)])
    cob = _pav("COB", "Cobertura", 4.0, id="c", vigas=[_viga(0, 0, 30, 10)])
    e = NS(pavimentos=[fund, sub, ter, cob], instancias_de=lambda _id: [])
    assert fe.destino_do_encarte(e, sub) is ter
    assert fe.destino_do_encarte(e, ter) is None
    # título e assunto como a entrega: «PLANTA DE FÔRMAS DO PAV(IMENTO) SUBSOLO», «PAV. TÉRREO / PAV. SUBSOLO»
    assert fe.linhas_do_titulo(e, sub, 50)[0][0] == "PLANTA DE FÔRMAS DO PAVIMENTO SUBSOLO"
    assert fe.nome_do_encarte(sub, e) == "PAV. SUBSOLO"
