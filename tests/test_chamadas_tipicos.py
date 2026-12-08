"""DT.2b: linhas de chamada dos DXFs dos detalhes típicos viram chamadas nativas (pedido do Eng. Rodrigo de 07/12/2026:
«substitua por linhas de chamada nativas do estructo»). DXFs sintéticos com as formas da biblioteca do escritório."""
from __future__ import annotations

import math

import ezdxf
import pytest

from estructo.desenho import importar_dxf_detalhe as imp


def _doc():
    doc = ezdxf.new("R2018")
    for nome in ("170", "COTAS", "VIGAS"):
        doc.layers.add(nome)
    return doc


def _chamadas(doc):
    det, _rel = imp.importar(doc, "T", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    return det, [a for a in det.anotacoes if a.tipo == "Chamada"]


def test_seta_aberta_na_polilinha_e_texto_em_duas_linhas():
    """Forma do FUN-BLOCO: polilinha do texto até a dobra, desce até a ponta e desenha a seta (ponta, aba, ponta, aba);
    o texto em dois TEXT. Vira uma chamada com a ponta na seta e as duas linhas juntas; a polilinha e os TEXT somem."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(391.0, -132.6), (185.3, -132.6), (185.3, -164.0), (184.4, -156.6), (185.3, -164.0),
                        (186.3, -156.6)], dxfattribs={"layer": "170"})
    msp.add_text("TÍTULO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -137.3)})
    msp.add_text("DO BLOCO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -152.3)})
    msp.add_lwpolyline([(0, 0), (100, 0), (100, -100), (0, -100)], close=True, dxfattribs={"layer": "VIGAS"})
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    c = chamadas[0]
    assert c.texto == "TÍTULO\nDO BLOCO" and c.altura_texto == pytest.approx(2.0)
    assert c.pontos[0] == pytest.approx(((185.3 - 0) * 0.01, (-164.0 + 164.0) * 0.01 + c.pontos[0][1]))
    # DT.2c: a forma do original, em L: sobe em pé da ponta até a dobra e segue na horizontal até o texto (90°)
    (ax, ay), (dx, dy), (bx, by) = c.pontos
    assert dx == pytest.approx(ax) and dy > ay
    assert by == pytest.approx(dy) and bx > dx              # patamar horizontal, texto à direita
    assert not [a for a in det.anotacoes if a.tipo == "Texto"]
    assert len(det.primitivas) == 1                          # só o contorno ficou


def test_seta_cheia_e_texto_sobre_a_linha():
    """Forma das juntas: a linha passa sob o texto, segue até a ponta e a seta é um SOLID."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((43.8, -165.2), (138.5, -165.2), dxfattribs={"layer": "COTAS"})
    msp.add_line((138.5, -165.2), (138.5, -236.8), dxfattribs={"layer": "COTAS"})
    msp.add_solid([(138.5, -244.2), (137.5, -236.8), (139.5, -236.8)], dxfattribs={"layer": "COTAS"})
    msp.add_text("REGULARIZAÇÃO", height=10, dxfattribs={"layer": "COTAS", "insert": (41.2, -162.8)})
    msp.add_lwpolyline([(0, -300), (200, -300)], dxfattribs={"layer": "VIGAS"})
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    pts = chamadas[0].pontos
    (ax, ay), (bx, _by) = pts[0], pts[-1]
    assert (ax, ay) == pytest.approx(((138.5 - 0) * 0.01, (-244.2 + 300) * 0.01))
    assert bx <= ax and ax - bx < 0.01                       # o texto passa da ponta: chamada em pé, texto à esquerda
    assert all(abs(x - ax) < 0.01 for x, _y in pts)          # em pé do começo ao fim (90° com o patamar)
    assert not [a for a in det.anotacoes if a.tipo == "Hachura"]


def test_sem_seta_so_com_dobra_em_camada_de_texto():
    """Forma dos pisos: duas linhas na camada de texto, com dobra e ponta solta, viram chamada; uma linha reta de
    contorno junto de um texto fica como desenho."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((320.7, -472.6), (494.6, -472.6), dxfattribs={"layer": "170"})
    msp.add_line((320.7, -277.6), (320.7, -472.6), dxfattribs={"layer": "170"})
    msp.add_text("ESPAÇADOR", height=9, dxfattribs={"layer": "170", "insert": (499.9, -476.0)})
    msp.add_line((0, -600), (300, -600), dxfattribs={"layer": "VIGAS"})
    msp.add_text("VIGA", height=9, dxfattribs={"layer": "170", "insert": (305, -603)})
    _det, chamadas = _chamadas(doc)
    assert [c.texto for c in chamadas] == ["ESPAÇADOR"]


def test_marca_de_interrupcao_nao_e_seta():
    """Cota «50» do corte do reforço de furos: a linha termina na marca de interrupção «//», não numa seta."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((0, 0), (60, 0), dxfattribs={"layer": "VIGAS"})
    msp.add_line((60, 0), (60, 30), dxfattribs={"layer": "VIGAS"})
    msp.add_line((60, 30), (57, 36), dxfattribs={"layer": "VIGAS"})       # «//» perpendicular ao fim
    msp.add_line((60, 30), (63, 24), dxfattribs={"layer": "VIGAS"})
    msp.add_text("50", height=10, dxfattribs={"layer": "170", "insert": (-30, 3)})
    _det, chamadas = _chamadas(doc)
    assert chamadas == []


def test_sem_padrao_nada_muda():
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(391.0, -132.6), (185.3, -132.6), (185.3, -164.0), (184.4, -156.6), (185.3, -164.0),
                        (186.3, -156.6)], dxfattribs={"layer": "170"})
    msp.add_text("TÍTULO", height=10, dxfattribs={"layer": "170", "insert": (400.4, -137.3)})
    det, _rel = imp.importar(doc, "T", "Gerais", escala=50, unidade="cm")
    assert not [a for a in det.anotacoes if a.tipo == "Chamada"]


def test_trecho_inclinado_do_original_fica_inclinado():
    """DT.2c (pedido do Eng. Rodrigo de 07/12/2026: «aonde no detalhe original era inclinada, mantenha igual»): o trecho
    inclinado da ponta até a dobra mantém a direção; a dobra só desliza nele até a altura do meio do texto."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(400.0, 0.0), (200.0, 0.0), (100.0, -100.0), (99.0, -92.0), (100.0, -100.0), (107.9, -98.7)],
                       dxfattribs={"layer": "170"})
    msp.add_text("ESTRIBO", height=10, dxfattribs={"layer": "170", "insert": (410.0, -5.0)})
    _det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    (ax, ay), (dx, dy), (bx, by) = chamadas[0].pontos
    assert (dx - ax) == pytest.approx(dy - ay, rel=1e-6)    # 45°, como o original
    assert by == pytest.approx(dy) and bx > dx              # patamar horizontal


def test_desenho_da_chamada_com_dobra():
    """A linha passa pelas dobras, a seta segue o primeiro trecho e o texto sai do lado do último."""
    from estructo.desenho.dxf_documento import chamada_no_papel, textos_da_chamada
    from estructo.modelo.elementos import DesenhoPlanta
    a = DesenhoPlanta(tipo="Chamada", pontos=[(0.0, 0.0), (0.0, 1.0), (-0.5, 1.0)], texto="A\nB",
                      altura_texto=2.0, estilo="tag")
    prims = chamada_no_papel(a, 50)
    linha = prims[0]
    assert linha.tipo == "Polilinha" and linha.pontos[1:] == [(0.0, 1.0), (-0.5, 1.0)]
    assert linha.pontos[0][0] == pytest.approx(0.0) and linha.pontos[0][1] > 0   # começa na base da seta, em pé
    patamar = prims[1]
    assert patamar.pontos == [(-0.5 - 0.1, 1.0), (-0.5, 1.0)]                    # 2 mm à esquerda (1:50)
    textos = textos_da_chamada(a, 50)
    assert all(al == "direita" and x == pytest.approx(-0.5 - 0.15) for _t, (x, _y), al in textos)


def test_texto_apoiado_na_linha_fica_onde_estava():
    """DT.2c: a linha do original passa sob a 1ª linha do texto (texto apoiado nela, a 2ª linha embaixo): a chamada
    nativa fica «sob:1», alinhada à esquerda, e as linhas do texto saem na mesma posição do original."""
    from estructo.desenho.dxf_documento import geometria_da_chamada
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((215.0, -10.0), (95.0, -10.0), dxfattribs={"layer": "170"})       # sob o texto, até a dobra
    msp.add_line((95.0, -10.0), (95.0, -120.0), dxfattribs={"layer": "170"})
    msp.add_solid([(95.0, -128.0), (94.0, -120.0), (96.0, -120.0)], dxfattribs={"layer": "170"})
    msp.add_text("REGULARIZAÇÃO", height=10, dxfattribs={"layer": "170", "insert": (100.0, -5.0)})
    msp.add_text("DO PISO", height=10, dxfattribs={"layer": "170", "insert": (100.0, -27.0)})
    _det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    c = chamadas[0]
    assert c.ligacao == "sob:1" and c.alinhamento == "esquerda"
    (ax, ay), (dx, dy), (bx, by) = c.pontos
    assert dx == pytest.approx(ax) and by == pytest.approx(dy) and bx > dx        # L a 90°
    (p0, p1), linhas = geometria_da_chamada(c, 50 / 1000.0)
    assert p1[0] > max(x for _t, (x, _y), _a in linhas)                             # o patamar passa sob o texto
    assert [x - ax for _t, (x, _y), _a in linhas] == pytest.approx([0.05, 0.05], abs=1e-3)   # 5 cm da dobra, igual
    assert linhas[0][1][1] - linhas[1][1][1] == pytest.approx(0.22, abs=0.025)    # entrelinha do original (0,5 mm)
    assert linhas[0][1][1] - by == pytest.approx(0.05)                             # 1 mm acima do patamar (1:50)


def test_patamar_no_meio_da_primeira_linha():
    """DT.2c: a linha sai do lado da 1ª linha de um texto de três: «linha:1», o bloco não desce para o meio."""
    from estructo.desenho.dxf_documento import geometria_da_chamada
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(390.0, -100.0), (183.0, -100.0), (183.0, 0.0), (182.0, -8.0), (183.0, 0.0), (184.0, -8.0)],
                       dxfattribs={"layer": "170"})
    for k, t in enumerate(("TÍTULO E", "DIMENSÕES", "DO PILAR")):
        msp.add_text(t, height=10, dxfattribs={"layer": "170", "insert": (400.0, -105.0 - 18.0 * k)})
    _det, chamadas = _chamadas(doc)
    c = chamadas[0]
    assert c.ligacao == "linha:1"
    _pat, linhas = geometria_da_chamada(c, 50 / 1000.0)
    ys = [y for _t, (_x, y), _a in linhas]
    dy = ys[0] - (-105.0 * 0.01)
    assert [y - dy for y in ys] == pytest.approx([-1.05, -1.05 - 0.16, -1.05 - 0.32], abs=1e-6)


def test_seta_do_tipico_e_solido_preto_como_no_original():
    """DT.2c (revisão: igual ao original): a seta das chamadas dos típicos tem 1,5 mm e a hachura sólida da camada 152
    (o selante do piso) sai preta."""
    from estructo.desenho.dxf_documento import chamada_no_papel
    doc = _doc()
    doc.layers.add("152")
    msp = doc.modelspace()
    msp.add_line((43.8, -165.2), (138.5, -165.2), dxfattribs={"layer": "COTAS"})
    msp.add_line((138.5, -165.2), (138.5, -236.8), dxfattribs={"layer": "COTAS"})
    msp.add_solid([(138.5, -244.2), (137.5, -236.8), (139.5, -236.8)], dxfattribs={"layer": "COTAS"})
    msp.add_text("REGULARIZAÇÃO", height=10, dxfattribs={"layer": "COTAS", "insert": (41.2, -162.8)})
    msp.add_solid([(0, -300), (10, -300), (0, -320), (10, -320)], dxfattribs={"layer": "152"})
    det, chamadas = _chamadas(doc)
    c = chamadas[0]
    assert c.tamanho_seta == pytest.approx(1.5)
    seta = [p for p in chamada_no_papel(c, 50) if p.fechada][0]
    assert math.dist(seta.pontos[0], ((seta.pontos[1][0] + seta.pontos[2][0]) / 2,
                                      (seta.pontos[1][1] + seta.pontos[2][1]) / 2)) == pytest.approx(0.075)
    solidos = [a for a in det.anotacoes if a.tipo == "Hachura" and a.padrao_hachura == "Sólida"]
    assert solidos and all(a.cor == "#000000" for a in solidos)


def test_linhas_paralelas_coladas_viram_solido_preto():
    """DT.2c: o selante do piso é feito de linhas a 45° coladas na camada da hachura do concreto; vira hachura sólida
    preta. Linhas paralelas afastadas (uma hachura comum) ficam linhas."""
    doc = _doc()
    for nome in ("119",):
        doc.layers.add(nome)
    msp = doc.modelspace()
    for i in range(12):                                   # 12 linhas a 0,6 cm (0,12 mm em 1:50)
        msp.add_line((100 + 0.6 * i, 0), (100 + 0.6 * i + 5, 5), dxfattribs={"layer": "119"})
    for i in range(12):                                   # hachura comum: a 20 cm (4 mm)
        msp.add_line((0 + 20 * i, -50), (5 + 20 * i, -45), dxfattribs={"layer": "119"})
    det, _ = _chamadas(doc)
    solidos = [a for a in det.anotacoes if a.tipo == "Hachura" and a.cor == "#000000"]
    assert len(solidos) == 1
    assert len([p for p in det.primitivas if p.tipo == "Linha"]) == 12


def test_quadrantes_do_marco_nao_viram_um_bloco_so():
    """DT.2c: dois quadrantes opostos preenchidos com linhas horizontais (marco de nível) ficam dois sólidos, sem
    pintar os quadrantes vazios (o contorno segue as pontas das linhas, não o casco convexo)."""
    doc = _doc()
    doc.layers.add("119")
    msp = doc.modelspace()
    for i in range(1, 15):
        y = 0.6 * i
        msp.add_line((0, y), (10, y), dxfattribs={"layer": "119"})              # quadrante de cima, à direita
        msp.add_line((-10, -y), (0, -y), dxfattribs={"layer": "119"})           # quadrante de baixo, à esquerda
    det, _ = _chamadas(doc)
    solidos = [a for a in det.anotacoes if a.tipo == "Hachura" and a.cor == "#000000"]
    assert len(solidos) == 2
    for a in solidos:
        xs = [x for x, _y in a.pontos]
        assert max(xs) - min(xs) == pytest.approx(0.1, abs=1e-6)                 # 10 cm, um quadrante só


def test_canto_cheio_no_fim_da_linha_nao_e_seta():
    """DT.2c: triângulo retângulo cheio no fim de uma linha (canto da parede) não é seta de chamada."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((100.0, 0.0), (300.0, 0.0), dxfattribs={"layer": "VIGAS"})
    msp.add_solid([(300.0, 0.0), (300.0, -8.0), (292.0, 0.0)], dxfattribs={"layer": "VIGAS"})
    msp.add_text("19/50", height=10, dxfattribs={"layer": "170", "insert": (40.0, -5.0)})
    _det, chamadas = _chamadas(doc)
    assert chamadas == []


def test_nome_da_viga_e_cota_sobre_a_linha_nao_viram_chamada():
    doc = _doc()
    msp = doc.modelspace()
    msp.add_line((0.0, 0.0), (200.0, 0.0), dxfattribs={"layer": "COTAS"})
    msp.add_line((0.0, 0.0), (0.0, -60.0), dxfattribs={"layer": "COTAS"})
    msp.add_line((200.0, 0.0), (200.0, -60.0), dxfattribs={"layer": "COTAS"})
    msp.add_text("48.5", height=10, dxfattribs={"layer": "COTAS", "insert": (80.0, 3.0)})
    _det, chamadas = _chamadas(doc)
    assert chamadas == []


def test_perna_da_chamada_sai_de_cima_de_outro_texto():
    """DT.2d (Eng. Rodrigo, 07/12/2026 17h13: nenhuma linha de chamada sobre texto): a perna em pé que passava sobre o
    «14/40» (FUN-BLOCO) anda de lado; a seta que entrava no texto recua."""
    from estructo.desenho import chamadas_tipicos as ct
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(390.0, -100.0), (183.0, -100.0), (183.0, 0.0), (182.0, -8.0), (183.0, 0.0), (184.0, -8.0)],
                       dxfattribs={"layer": "170"})
    msp.add_text("ALTURA", height=10, dxfattribs={"layer": "170", "insert": (400.0, -105.0)})
    msp.add_text("14/40", height=10, dxfattribs={"layer": "170", "insert": (140.0, -60.0)})     # a perna cruza o fim
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    mm = det.escala / 1000.0
    folga = ct.AFASTAMENTO_MM * mm
    soltos = [ct._retangulo(a.pontos[0], a.texto, a.altura_texto, a.angulo, "esquerda", mm, folga)
              for a in det.anotacoes if a.tipo == "Texto"]
    segs = ct._segmentos_da_chamada(chamadas[0], det.escala)
    assert not any(ct._ret_x_seg(r, *s) for r in soltos for s in segs)
    assert chamadas[0].pontos[0][0] == pytest.approx(chamadas[0].pontos[1][0])   # a perna segue em pé


def test_barra_com_gancho_nao_vira_chamada():
    """DT.2d: a barra N4 do DET-ANCORAGEM-QUIMICA (linha do ferro, camada 220, com o gancho) ao lado da chamada da
    barra não é linha de chamada."""
    doc = _doc()
    doc.layers.add("220")
    msp = doc.modelspace()
    msp.add_line((100.0, 0.0), (180.0, 0.0), dxfattribs={"layer": "220"})
    msp.add_line((180.0, 0.0), (186.0, 8.0), dxfattribs={"layer": "220"})
    msp.add_line((186.0, 8.0), (184.0, 1.0), dxfattribs={"layer": "220"})
    msp.add_line((186.0, 8.0), (189.0, 2.0), dxfattribs={"layer": "220"})
    msp.add_text("2 N4 Ø 10", height=10, dxfattribs={"layer": "170", "insert": (20.0, -5.0)})
    _det, chamadas = _chamadas(doc)
    assert chamadas == []


def _sobreposicoes(det, chamadas):
    from estructo.desenho import chamadas_tipicos as ct
    mm = det.escala / 1000.0
    folga = ct.AFASTAMENTO_MM * mm
    soltos = [ct._retangulo(a.pontos[0], a.texto, a.altura_texto, a.angulo, "esquerda", mm, folga)
              for a in det.anotacoes if a.tipo == "Texto"]
    n = 0
    for c in chamadas:
        segs = ct._segmentos_da_chamada(c, det.escala)
        n += sum(1 for r in soltos for s in segs if ct._ret_x_seg(r, *s))
        n += sum(1 for r in ct._textos_da(c, det.escala, folga) for o in soltos
                 if ct._ret_x_ret(r, ct._encolhido(o, folga)))
    return n


def test_ponta_sobre_o_nome_da_viga_desliza_ate_o_fim_do_texto():
    """Revisão de 07/12/2026 (zero sobreposição, também onde o original sobrepunha; «30/57» × «V520» da FUN-SAPATA2):
    a seta que cai sobre o nome da viga, escrito em pé ao longo dela, desliza na direção do texto até passar do fim
    dele, e a chamada fica sem tocar em texto nenhum."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(390.0, -100.0), (183.0, -100.0), (183.0, 0.0), (182.0, -8.0), (183.0, 0.0), (184.0, -8.0)],
                       dxfattribs={"layer": "170"})
    msp.add_text("30/57", height=10, dxfattribs={"layer": "170", "insert": (400.0, -105.0)})
    t = msp.add_text("V520", height=10, dxfattribs={"layer": "170", "insert": (189.0, -30.0)})
    t.dxf.rotation = 90.0           # em pé, com a ponta da seta dentro dele
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    assert _sobreposicoes(det, chamadas) == 0


def test_texto_da_chamada_vai_para_area_livre():
    """Revisão de 07/12/2026 (nota «VIGAS DO SUBSOLO 02» da FOR_ARRIMO-CONTENCAO): o texto da chamada que cai sobre
    outro texto e não sai andando no patamar vai para a área livre mais próxima; a ponta não muda."""
    doc = _doc()
    msp = doc.modelspace()
    msp.add_lwpolyline([(390.0, -100.0), (183.0, -100.0), (183.0, 0.0), (182.0, -8.0), (183.0, 0.0), (184.0, -8.0)],
                       dxfattribs={"layer": "170"})
    msp.add_text("ALTURA", height=10, dxfattribs={"layer": "170", "insert": (400.0, -105.0)})
    for k in range(6):          # um bloco de notas à direita, onde o patamar levaria o texto
        msp.add_text("NOTA COMPRIDA DO DESENHO", height=10, dxfattribs={"layer": "170", "insert": (395.0, -140.0 + 15 * k)})
    det, chamadas = _chamadas(doc)
    assert len(chamadas) == 1
    assert _sobreposicoes(det, chamadas) == 0
