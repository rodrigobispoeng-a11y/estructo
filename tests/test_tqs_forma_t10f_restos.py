"""T.10f: as diferenças de fôrma que sobravam no aceite G11T (OBRA-1, OBRA-2, OBRA-3), em casos sintéticos.

As medidas das obras ficam fora do repositório; aqui, a mesma geometria em números redondos, com os oráculos à mão:

- D-1210 (Eng. Rodrigo, 06/12/2026, «Apagar até 5 mm»): viga 14 cm (faces y = ±7 cm) que termina em x = 2,00 dentro de
  um pilar de x = 1,80 a 2,10 com faces y = ±6,75 cm: sobram duas faixas de 2,5 mm ao lado do pilar, de x = 1,80 a
  2,00. O TQS corta a viga na largura toda: a viga termina em x = 1,80. Com o pilar de faces ±6,3 cm a faixa tem 7 mm e
  fica (a viga vai até x = 2,00);
- espinho do Clipper (OBRA-2 V40): o vértice que volta pela mesma reta (100 µm fora dela) sai; o canto em esquadro fica;
- ponta da viga apoiada em pilar (OBRA-2 V40, OBRA-1 V110): a linha da ponta fica, mesmo sobre a face de outra viga de
  mesmo fundo (a outra perde o trecho, como antes);
- face tracejada sobre a face vista de outra viga (OBRA-2 V118 × VPROT102): o trecho comum sai do tracejado;
- «VIGAINV» do DXF é o nível 201 (LAYERST.DAT da fôrma: «VIGAINV,201,0,7»), «VAZIOS» o 241;
- pilar com variação de seção (OBRA-1 P18: L de baixo, retângulo de cima no «PSU»): o de cima no 241, a parte de baixo
  que morre (L menos o retângulo) no PILMOR;
- COMPAT com título numérico (OBRA-1 P801 '0001', vigas V101…): «PC101» (D-1211, hipótese);
- título da sapata longe dela (OBRA-3 S11, S14) e desnível da laje na linha do nome (OBRA-3 L401 «-100»).
"""
from types import SimpleNamespace

from estructo import planta as pl
from estructo.geometria.encontros import ESCALA
from estructo.tqs import formas_dxf as fd


def _viga(ident, eixo, b, alturas=(-0.5, 0.0)):
    from estructo.geometria.solidos import faixa_viga
    return (ident, tuple(eixo), tuple(faixa_viga(a, c, b) for a, c in zip(eixo, eixo[1:])), alturas)


def _pilar(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def test_faixa_de_25_mm_ao_lado_do_pilar_some():
    r = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (2, 0)], 0.14)], [_pilar(1.8, -0.0675, 2.1, 0.0675)])
    assert max(p[0] for anel in r["A"] for p in anel) <= 1.8 + 1e-6


def test_faixa_de_7_mm_ao_lado_do_pilar_fica():
    r = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (2, 0)], 0.14)], [_pilar(1.8, -0.063, 2.1, 0.063)])
    assert abs(max(p[0] for anel in r["A"] for p in anel) - 2.0) <= 1e-6


def test_espinho_sai_e_canto_fica():
    m = ESCALA
    anel = [(0, 0), (m, 0), (m, m), (m // 2, m), (m // 5, m + 100), (7 * m // 10, m), (0, m)]
    r = pl._sem_espinhos(anel)
    # sobra o quadrado, com um vértice a mais no meio da aresta de cima (na mesma reta, sem desenho a mais)
    assert r[:3] == [[0, 0], [m, 0], [m, m]] and r[-1] == [0, m] and len(r) == 5
    assert r[3][1] == m and 0 < r[3][0] < m


def test_ponta_no_pilar_fica_sobre_a_face_da_outra_viga():
    # A: 1,00 × 0,20 de y = 0 a 0,20; B chega por baixo com a ponta em y = 0, de x = 0,50 a 0,60
    contornos = {"A": (((0, 0), (1, 0), (1, 0.2), (0, 0.2)),),
                 "B": (((0.5, -1), (0.6, -1), (0.6, 0), (0.5, 0)),)}
    sem = pl.arestas_visiveis(contornos, {"A": -0.5, "B": -0.5})
    assert ((0.6, 0), (0.5, 0)) not in sem["B"]
    fig_b = SimpleNamespace(elemento_id="B", eixo=((0.55, -1.0), (0.55, 0.0)), contornos=contornos["B"])
    protegidas = pl._pontas_nos_pilares([fig_b], [_pilar(0.45, -0.1, 0.65, 0.05)])
    assert protegidas == {"B": {((0.6, 0), (0.5, 0))}}
    com = pl.arestas_visiveis(contornos, {"A": -0.5, "B": -0.5}, protegidas=protegidas)
    assert ((0.6, 0), (0.5, 0)) in com["B"]
    # a face de baixo da A continua sem o trecho de x = 0,50 a 0,60
    assert sorted(com["A"])[:2] == sorted(sem["A"])[:2]


def test_tracejado_sobre_a_face_vista_de_outra_sai():
    pedacos = pl._fora_das_linhas(((0.0, 0.0), (0.0, 1.0)), [((0.0, 0.7), (0.0, 3.0))])
    assert len(pedacos) == 1
    (a, b), = pedacos
    assert a == (0.0, 0.0) and abs(b[1] - 0.7) < 1e-9


def test_vigainv_e_vazios_do_dxf_sao_os_niveis_201_e_241():
    E = fd.EntidadeForma
    f = fd.formas_das_entidades([E("VIGAINV", "LINE", ((0, 0), (100, 0))),
                                 E("VAZIOS", "POLYLINE", ((0, 0), (30, 0), (30, 14), (0, 14), (0, 0)))])
    assert f.faces_ocultas == (((0.0, 0.0), (1.0, 0.0)),)
    assert f.secoes_superiores == (((0.0, 0.0), (0.3, 0.0), (0.3, 0.14), (0.0, 0.14)),)


def test_pilar_com_variacao_de_secao_confere_241_e_pilmor():
    E = fd.EntidadeForma
    # L de baixo: 30 × 14 em cima (y 0 a 14) e a perna de 14 × 26 (x 16 a 30, y −26 a 0); o de cima é o retângulo
    retangulo = ((0, 0), (30, 0), (30, 14), (0, 14))
    perna = ((16, -26), (30, -26), (30, 0), (16, 0))
    formas = fd.formas_das_entidades([E("241", "POLYLINE", retangulo + ((0, 0),)),
                                      E("PILMOR", "POLYLINE", perna + ((16, -26),))])
    m = [(x / 100, y / 100) for x, y in ((0, 14), (0, 0), (16, 0), (16, -26), (30, -26), (30, 14))]
    f = SimpleNamespace(nome="P18", contorno_abaixo=tuple(m))
    usados, saida = set(), []
    contorno = tuple((x / 100, y / 100) for x, y in retangulo)
    assert fd._variacao_de_secao(f, contorno, formas, usados, 1e-3, saida)
    assert saida == [] and usados == {0}


def test_compat_com_titulo_numerico_vira_pc101():
    P = SimpleNamespace
    ldf = P(vigas=[P(nome=f"V{n}", titulo="", ficticia=False) for n in (101, 102, 127)],
            pilares=[P(nome="P801", titulo="0001", extras="NAS COMPAT"),
                     P(nome="P802", titulo="0002", extras="NAS COMPAT"),
                     P(nome="P108", titulo="", extras="NAS COMPAT"),
                     P(nome="P18", titulo="", extras="")],
            lajes=[])
    titulos, _fic = fd.nomes_na_forma(ldf)
    assert titulos["P801"] == "PC101" and titulos["P802"] == "PC102"
    assert "P108" not in titulos and "P18" not in titulos


def test_titulo_da_sapata_pela_secao_escrita_abaixo():
    base = ((0.0, 0.0), (0.85, 0.0), (0.85, 1.05), (0.0, 1.05))
    s11 = SimpleNamespace(contornos=(base,), dimensao="85/105")
    longe = (3.0, 3.0)
    formas = fd.FormasTQS((), (), {"DIMPIL": [("85/105", (3.0, 2.82))]})
    assert fd._titulo_da_sapata(longe, s11, formas)
    outra = fd.FormasTQS((), (), {"DIMPIL": [("80/80", (3.0, 2.82))]})
    assert not fd._titulo_da_sapata(longe, s11, outra)
    assert fd._titulo_da_sapata((0.4, 1.9), s11, outra)       # a 0,85 m da sapata: é dela


def test_desnivel_da_laje_na_linha_do_nome():
    contorno = ((0.0, -4.0), (2.0, -4.0), (2.0, -3.0), (0.0, -3.0))
    fig = SimpleNamespace(tipo="Laje", nome="L401", contornos=(contorno,), furos=(), dimensao="15",
                          posicao_rotulo=(0.6, -3.4))
    pav = SimpleNamespace(lajes=[SimpleNamespace(nome="L401", rebaixo=1.0)])
    formas = fd.FormasTQS((), (), {"NOMELAJE": [("L401", (0.642, -3.421))], "DIMLAJE": [("-100", (1.172, -3.457))]})
    saida = []
    fd._lajes([fig], formas, {}, saida, None, pav)
    assert saida == []
    formas = fd.FormasTQS((), (), {"NOMELAJE": [("L401", (0.642, -3.421))], "DIMLAJE": [("-90", (1.172, -3.457))]})
    fd._lajes([fig], formas, {}, saida, None, pav)
    assert [d.mensagem for d in saida] == ["L401: desnível -100 cm no Estructo × -90 cm no TQS"]


def test_face_da_viga_3_mm_fora_do_pilar_continua_reta():
    """Viga 14 cm (faces y = ±7 cm) de x = 0 a 4 passando por um pilar de x = 1,90 a 2,10 e y = −0,30 a 0,067: a faixa de
    3 mm acima do pilar some (D-1210), e a face de cima das duas partes fica em y = 0,07 (antes o vértice novo ia para
    o canto do pilar, 3 mm abaixo, e a face entortava)."""
    r = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (4, 0)], 0.14)], [_pilar(1.9, -0.3, 2.1, 0.067)])
    assert len(r["A"]) == 2
    altos = [p for anel in r["A"] for p in anel if p[1] > 0.0]
    assert altos and all(abs(p[1] - 0.07) <= 1e-6 for p in altos)


def test_ponta_cortada_pelo_pilar_antes_do_no_fica():
    # B chega por baixo com o nó em y = 0,07, dentro do pilar (y −0,05 a 0,20); o pilar corta a B em y = −0,05, onde a
    # face de cima da A2 (de y = −0,05 para baixo, mesmo fundo) passaria: a aresta é a ponta da B, 12 cm antes do nó
    contornos = {"B": (((0.5, -1), (0.6, -1), (0.6, -0.05), (0.5, -0.05)),)}
    fig_b = SimpleNamespace(elemento_id="B", eixo=((0.55, -1.0), (0.55, 0.07)), contornos=contornos["B"])
    protegidas = pl._pontas_nos_pilares([fig_b], [_pilar(0.40, -0.05, 0.70, 0.20)])
    assert protegidas == {"B": {((0.6, -0.05), (0.5, -0.05))}}


def test_ponta_com_no_a_7_cm_do_pilar_e_aresta_no_canto_dele_fica():
    contornos = {"B": (((0.5, -1), (0.6, -1), (0.6, 0.0), (0.5, 0.0)),)}
    fig_b = SimpleNamespace(elemento_id="B", eixo=((0.55, -1.0), (0.55, 0.07)), contornos=contornos["B"])
    # pilar ao lado, com o canto em (0,6; 0): o nó (0,55; 0,07) fica a 7 cm da seção
    protegidas = pl._pontas_nos_pilares([fig_b], [_pilar(0.60, -0.30, 0.90, 0.0)])
    assert protegidas == {"B": {((0.6, 0.0), (0.5, 0.0))}}


def test_lance_retangular_de_pilar_poligonal_sai_como_b_h():
    lance = SimpleNamespace(poligono=[(0, 0), (0.30, 0), (0.30, 0.14), (0, 0.14)], b=0.30, h=0.14)
    assert pl._dimensao_pilar(SimpleNamespace(forma="Poligonal"), lance) == "14/30"
    em_l = SimpleNamespace(poligono=[(0, 0), (0.3, 0), (0.3, 0.4), (0.16, 0.4), (0.16, 0.14), (0, 0.14)])
    assert pl._dimensao_pilar(SimpleNamespace(forma="Poligonal"), em_l).startswith("A=")
