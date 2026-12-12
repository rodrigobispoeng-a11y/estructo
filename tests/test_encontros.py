"""VIS-09: recorte dos encontros na vista 3D (pilar > viga > laje). Oráculos por cálculo manual de áreas."""
import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.encontros import ganha, recortar, recortar_encontros
from estructo.geometria.solidos import Prisma


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _p(ident, tipo, contorno, z0, z1, furos=()):
    return Prisma(ident, ident.split(":")[0], tipo, "pav", 1, contorno, furos, z0, z1)


PILAR = _p("P1:0", "Pilar", _ret(-0.10, -0.25, 0.10, 0.25), 0.0, 3.0)          # 20 × 50 no eixo (0;0)
VIGA = _p("V1:0", "Viga", _ret(0.0, -0.075, 4.0, 0.075), 2.5, 3.0)             # 15 × 50, do eixo do pilar a x = 4
LAJE = _p("L1:0", "Laje", _ret(-0.10, 0.0, 4.0, 3.0), 2.88, 3.0)               # 12 cm, cobre meia viga e o pilar


def test_viga_perde_o_trecho_dentro_do_pilar():
    # manual: viga 4,0 × 0,15 = 0,600 m²; dentro do pilar fica x de 0 a 0,10 → 0,10 × 0,15 = 0,015; sobra 0,585
    (v,) = recortar(VIGA, [PILAR])
    assert v.id == VIGA.id and pg.area(v.contorno) == pytest.approx(0.585)
    assert min(x for x, _ in v.contorno) == pytest.approx(0.10)


def test_laje_perde_pilar_e_viga_e_o_volume_some_uma_vez_so():
    out = recortar_encontros([PILAR, VIGA, LAJE])
    (l,) = out["L1"]
    # manual: laje 4,10 × 3,00 = 12,300; menos o pilar no trecho y 0..0,25 (0,20 × 0,25 = 0,050) e a meia viga
    # fora do pilar (x 0,10..4,0, y 0..0,075: 3,90 × 0,075 = 0,2925) → 12,300 − 0,050 − 0,2925 = 11,9575
    assert pg.area(l.contorno) - sum(pg.area(f) for f in l.furos) == pytest.approx(11.9575)
    assert out["P1"] == [PILAR]                                  # o pilar nunca é recortado
    assert pg.area(out["V1"][0].contorno) == pytest.approx(0.585)


def test_so_recorta_quando_a_faixa_de_cotas_contem():
    invertida = _p("V2:0", "Viga", _ret(0.0, -0.075, 4.0, 0.075), 2.88, 3.5)  # sobe acima do pilar: fica inteira
    assert not ganha(PILAR, invertida)
    assert recortar_encontros([PILAR, invertida])["V2"] == [invertida]
    assert not ganha(LAJE, VIGA) and ganha(VIGA, LAJE) and ganha(PILAR, LAJE)


def test_vigas_que_se_cruzam_e_pedacos():
    alta = _p("VA:0", "Viga", _ret(-2.0, -0.10, 2.0, 0.10), 2.4, 3.0)        # 20 × 60
    baixa = _p("VB:0", "Viga", _ret(-0.075, -2.0, 0.075, 2.0), 2.6, 3.0)      # 15 × 40, cruza no meio
    out = recortar_encontros([alta, baixa])
    assert out["VA"] == [alta]                                   # a mais alta contém a outra: ganha
    pedacos = out["VB"]
    # manual: 0,15 × 4,0 = 0,600 menos o cruzamento 0,15 × 0,20 = 0,030 → 0,570 em dois pedaços de 0,285
    assert [round(pg.area(p.contorno), 6) for p in pedacos] == [0.285, 0.285]
    assert pedacos[0].id == "VB:0" and pedacos[1].id == "VB:0~2"
    assert {p.elemento_id for p in pedacos} == {"VB"}
    iguais = _p("VC:0", "Viga", _ret(-0.075, -2.0, 0.075, 2.0), 2.4, 3.0)     # mesma faixa: só um recorta
    assert ganha(alta, iguais) != ganha(iguais, alta)


def test_furo_da_laje_continua():
    furo = _ret(1.0, 1.0, 2.0, 2.0)
    laje = _p("L2:0", "Laje", _ret(0.0, 0.0, 4.0, 3.0), 2.88, 3.0, (furo,))
    (l,) = recortar(laje, [PILAR])
    # manual: 12 − 1 (furo) − pilar no quadrante x 0..0,10 e y 0..0,25 (0,025) = 10,975
    assert pg.area(l.contorno) - sum(pg.area(f) for f in l.furos) == pytest.approx(10.975)
    assert len(l.furos) == 1


def test_edicao_refaz_so_os_vizinhos_e_da_o_mesmo_que_refazer_tudo():
    """m1 da revisão: a cena recorta só o elemento editado e os vizinhos; o resultado é o do recorte completo."""
    from estructo.geometria.encontros import vizinhos
    longe = _p("L9:0", "Laje", _ret(20.0, 20.0, 24.0, 23.0), 2.88, 3.0)
    todos = [PILAR, VIGA, LAJE, longe]
    assert vizinhos(todos, [PILAR]) == {"P1", "V1", "L1"}
    parcial = recortar_encontros(todos, {"V1", "L1"})
    completo = recortar_encontros(todos)
    assert set(parcial) == {"V1", "L1"} and all(parcial[k] == completo[k] for k in parcial)



def test_canto_em_l_fechado_no_3d():
    """Pedido do Eng. Rodrigo (09/11/2026), o mesmo da planta (PLA-48): vigas 20 cm em L, eixos (0,0)–(4,0) e
    (0,0)–(0,3), mesma faixa de cotas. Cálculo manual: a A (primeira nos IDs) vai de x = −0,10 a 4,00 (0,82 m²); a B
    de y = 0,10 a 3,00 (0,58 m²); o canto de fora fica fechado. Polilinha da mesma viga: o 1º trecho vai até a face
    de fora do 2º (y = −0,10 a 3,00, 0,62 m²) e o 2º perde o canto (x = 0,10 a 4,00, 0,78 m²). T: nada avança."""
    from estructo.geometria.encontros import recortar_encontros
    from estructo.geometria.solidos import Prisma, faixa_viga

    def viga(ident, el, a, b):
        return Prisma(ident, el, "Viga", "p", 1, faixa_viga(a, b, 0.2), (), -0.5, 0.0)

    def caixa(c):
        return (min(x for x, _ in c), min(y for _, y in c), max(x for x, _ in c), max(y for _, y in c))
    r = recortar_encontros([viga("A:p:1:1", "A", (0, 0), (4, 0)), viga("B:p:1:1", "B", (0, 0), (0, 3))])
    assert caixa(r["A"][0].contorno) == pytest.approx((-0.1, -0.1, 4.0, 0.1))
    assert caixa(r["B"][0].contorno) == pytest.approx((-0.1, 0.1, 0.1, 3.0))
    r = recortar_encontros([viga("U:p:1:1", "U", (0, 3), (0, 0)), viga("U:p:1:2", "U", (0, 0), (4, 0))])
    assert [caixa(x.contorno) for x in r["U"]] == [pytest.approx((-0.1, -0.1, 0.1, 3.0)),
                                                   pytest.approx((0.1, -0.1, 4.0, 0.1))]
    r = recortar_encontros([viga("A:p:1:1", "A", (-2, 0), (4, 0)), viga("B:p:1:1", "B", (0, 0), (0, 3))])
    assert caixa(r["A"][0].contorno) == pytest.approx((-2.0, -0.1, 4.0, 0.1))
    assert caixa(r["B"][0].contorno) == pytest.approx((-0.1, 0.1, 0.1, 3.0))


def test_recorte_local_igual_ao_do_edificio_inteiro():
    """J.7 (latência do G05A): com `somente` (e com os cantos em L e o índice por cota guardados), o recorte dos
    elementos pedidos não muda. Oráculo: o recorte do edifício inteiro, sem o atalho, para cada elemento do pavimento
    tipo do ensaio (20 pilares, 30 vigas, 12 lajes, 3 ocorrências), um de cada vez e em grupos com os vizinhos."""
    from estructo.geometria import encontros as enc
    from estructo.geometria.encontros import vizinhos
    from estructo.geometria.solidos import solidos_do_edificio, faixa_viga
    from estructo.modelo import comandos as cm
    from tools.ensaio_g05a.aceite import edificio_inicial, elementos_do_tipo
    ed = edificio_inicial()
    tipo = ed.pavimentos[1]
    pilares, vigas, lajes = elementos_do_tipo(ed)
    for obj in (*pilares, *vigas, *lajes):
        cm.aplicar(ed, cm.criar(ed, obj, "" if type(obj).__name__ == "Pilar" else tipo.id))
    tipo.repeticoes = 3
    prismas = [p for lista in solidos_do_edificio(ed).values() for p in lista]
    # canto em L solto, longe do resto, para o caso da viga esticada pela parceira
    prismas += [Prisma("A:p:1:1", "A", "Viga", "p", 1, faixa_viga((40, 0), (44, 0), 0.2), (), -0.5, 0.0),
                Prisma("B:p:1:1", "B", "Viga", "p", 1, faixa_viga((40, 0), (40, 3), 0.2), (), -0.5, 0.0),
                Prisma("Q:p:1:1", "Q", "Pilar", "p", 1, _ret(39.85, -0.15, 39.95, -0.05), (), -1.0, 0.5)]
    completo = enc._recortar_encontros(tuple(prismas), None)
    ids = sorted({p.elemento_id for p in prismas})
    for ident in ids:
        alvo = [p for p in prismas if p.elemento_id == ident]
        for somente in ({ident}, vizinhos(prismas, alvo)):
            enc._ULTIMO.clear()
            parcial = recortar_encontros(prismas, somente)
            assert set(parcial) == set(somente) & set(completo), ident
            assert all(parcial[k] == completo[k] for k in parcial), ident


def test_estaca_cortada_na_face_de_baixo_do_bloco():
    # Pedido do Eng. Rodrigo (27/11/2026): elementos cortados na face, sem geometria sobreposta (o IFC mostrava a
    # estaca entrando 5 cm no bloco). Manual: bloco de -1,60 a -1,00; estaca de -2,55 a -1,55, dentro do bloco em
    # planta → a estaca termina na face de baixo do bloco (z1 = -1,60), com a mesma planta; o bloco não muda.
    bloco = _p("B1:0", "Bloco", _ret(-0.5, -0.5, 0.5, 0.5), -1.60, -1.00)
    estaca = _p("B1:0:E1", "Estaca", _ret(-0.2, -0.2, 0.2, 0.2), -2.55, -1.55)
    out = recortar_encontros([bloco, estaca])
    (e,) = [p for p in out["B1"] if p.tipo == "Estaca"]
    (b,) = [p for p in out["B1"] if p.tipo == "Bloco"]
    assert e.z0 == pytest.approx(-2.55) and e.z1 == pytest.approx(-1.60)
    assert e.contorno == estaca.contorno and b == bloco


def test_estaca_abaixo_do_bloco_fica_inteira():
    bloco = _p("B1:0", "Bloco", _ret(-0.5, -0.5, 0.5, 0.5), -1.60, -1.00)
    estaca = _p("B1:0:E1", "Estaca", _ret(-0.2, -0.2, 0.2, 0.2), -2.60, -1.60)     # encosta na face, não entra
    out = recortar_encontros([bloco, estaca])
    assert estaca in out["B1"]


def test_estaca_circular_tambem_e_cortada():
    # a planta circular (48 lados, como a do edifício-modelo) passa pelo Clipper em µm: a área em comum fica uns
    # 1e-8 m² abaixo da área da estaca e o corte não pode depender disso
    import math
    circulo = tuple((13.4 + 0.2 * math.cos(2 * math.pi * k / 48), 0.2 * math.sin(2 * math.pi * k / 48))
                    for k in range(48))
    bloco = _p("B1:0", "Bloco", _ret(13.05, -0.35, 14.95, 0.35), -1.60, -1.00)
    estaca = _p("B1:0:E1", "Estaca", circulo, -2.55, -1.55)
    (e,) = [p for p in recortar_encontros([bloco, estaca])["B1"] if p.tipo == "Estaca"]
    assert e.z1 == pytest.approx(-1.60)


def test_vigas_em_cotas_diferentes_a_mais_alta_fica_inteira():
    # Decisão do Eng. Rodrigo (27/11/2026): duas vigas que se cruzam com faixas de cota que só se sobrepõem em parte:
    # a mais alta fica inteira e a outra é cortada na face dela, só no trecho de cota em comum.
    # Manual: V1 normal 15 × 40 (z 19,88..20,28), de x 0 a 4, y -0,075..0,075; V2 invertida 15 × 60 (z 20,18..20,78),
    # de y -2 a 2, x 1,925..2,075. Em comum em planta: 0,15 × 0,15 = 0,0225 m², em cota 20,18..20,28.
    # V1 fica com: fora da V2, 2 pedaços cheios (0,0..1,925 e 2,075..4,0); dentro da V2, só abaixo dela (19,88..20,18).
    v1 = _p("V1:0", "Viga", _ret(0.0, -0.075, 4.0, 0.075), 19.88, 20.28)
    v2 = _p("V2:0", "Viga", _ret(1.925, -2.0, 2.075, 2.0), 20.18, 20.78)
    out = recortar_encontros([v1, v2])
    assert out["V2"] == [v2]
    cheios = [p for p in out["V1"] if p.z1 == pytest.approx(20.28)]
    baixo = [p for p in out["V1"] if p.z1 == pytest.approx(20.18)]
    assert sorted(round(pg.area(p.contorno), 6) for p in cheios) == [round(1.925 * 0.15, 6)] * 2
    (b,) = baixo
    assert b.z0 == pytest.approx(19.88) and pg.area(b.contorno) == pytest.approx(0.0225)
    # volume conservado sem sobreposição: 4,0 × 0,15 × 0,40 − 0,0225 × 0,10 = 0,24 − 0,00225
    assert sum(p.volume for p in out["V1"]) == pytest.approx(0.24 - 0.00225)
    assert len({p.id for p in out["V1"]}) == 3


def test_viga_no_no_do_meio_de_outra_nao_estica_alem_da_face():
    """T.10 (Eng. Rodrigo, 05/12/2026, «o trecho excedente ocorre em diversas vigas», OBRA-3 01-TERREO V2 × V17): a
    V17 do TQS tem dois trechos em linha reta, (0, 0)→(0, 3) e (0, 3)→(0, 6); a V2 sai do nó do meio, (0, 3)→(4, 3).
    É um T, não um L: a V2 não avança. Oráculo à mão: o sólido da V2 vai de x = 0 (eixo da V17) a x = 4, e o recorte
    tira a parte dentro da V17 (até a face x = 0,1); nenhum pedaço da V2 fica em x < 0,1."""
    from estructo.geometria.encontros import fechar_cantos
    from estructo.geometria.solidos import faixa_viga

    def viga(ident, el, a, b):
        return Prisma(ident, el, "Viga", "p", 1, faixa_viga(a, b, 0.2), (), -0.5, 0.0)
    prismas = [viga("V17:p:1:1", "V17", (0, 0), (0, 3)), viga("V17:p:1:2", "V17", (0, 3), (0, 6)),
               viga("V2:p:1:1", "V2", (0, 3), (4, 3))]
    fechados = {p.id: p for p in fechar_cantos(prismas)}
    assert min(x for x, _y in fechados["V2:p:1:1"].contorno) == pytest.approx(0.0)
    pedacos = recortar_encontros(prismas)["V2"]
    assert min(x for p in pedacos for x, _y in p.contorno) == pytest.approx(0.1)


def test_canto_em_l_avanca_meia_largura():
    """T.10: o canto em L comum continua fechado depois da mudança: cada viga avança b/2 = 0,1 até a face de fora da
    outra (oráculo à mão: A e B largas 0,2 com o canto em (0, 0))."""
    from estructo.geometria.encontros import fechar_cantos
    from estructo.geometria.solidos import faixa_viga
    a = Prisma("A:p:1:1", "A", "Viga", "p", 1, faixa_viga((0, 0), (4, 0), 0.2), (), -0.5, 0.0)
    b = Prisma("B:p:1:1", "B", "Viga", "p", 1, faixa_viga((0, 0), (0, 3), 0.2), (), -0.5, 0.0)
    f = {p.id: p for p in fechar_cantos([a, b])}
    assert min(x for x, _y in f["A:p:1:1"].contorno) == pytest.approx(-0.1)
    assert min(y for _x, y in f["B:p:1:1"].contorno) == pytest.approx(-0.1)


def test_canto_em_l_obliquo_nao_estica_ate_a_ponta_da_outra():
    """D-2048 (OBRA-10, Cobertura: V317 10/45 a 45° encontra a viga de bordo em L no canto (18,84; 19,97)): a viga
    oblíqua avançava até a projeção da ponta LONGE da outra (12 m) e o peso próprio da V317 saía 0,73 m³ em vez de
    0,08. Oráculo à mão: A de (0, 0) a (4, 0) e B de (0, 0) a (−2, 2), ambas com b = 0,2. O eixo de A, andando em
    −x a partir de (0, 0), sai de B (|x + y|/√2 ≤ 0,1) em x = −0,1·√2: A avança 0,1414 (o canto de cima, (0; 0,1),
    sairia em 0,2414 e o de baixo não cruza B); por simetria B avança o mesmo. Antes: A avançava 2,07 m (a ponta de
    B em (−2, 2)) e B 2,76 m. Volume depois do recorte: no máximo a soma dos dois sólidos,
    (4 × 0,2 + 2√2 × 0,2) × 0,5 = 0,6828 m³, mais os dois avanços, 2 × 0,2 × 0,1414 × 0,5 = 0,0283."""
    from estructo.geometria.encontros import fechar_cantos
    from estructo.geometria.solidos import faixa_viga
    a = Prisma("A:p:1:1", "A", "Viga", "p", 1, faixa_viga((0, 0), (4, 0), 0.2), (), -0.5, 0.0)
    b = Prisma("B:p:1:1", "B", "Viga", "p", 1, faixa_viga((0, 0), (-2, 2), 0.2), (), -0.5, 0.0)
    f = {p.id: p for p in fechar_cantos([a, b])}
    avanco = 0.1 * 2 ** 0.5
    assert min(x for x, _y in f["A:p:1:1"].contorno) == pytest.approx(-avanco, abs=1e-6)
    u = (2 ** -0.5, -(2 ** -0.5))                       # para fora na ponta de B
    assert max(x * u[0] + y * u[1] for x, y in f["B:p:1:1"].contorno) == pytest.approx(avanco, abs=1e-6)
    out = recortar_encontros([a, b])
    total = sum(p.volume for k in ("A", "B") for p in out[k])
    assert total <= (4 * 0.2 + 2 * 2 ** 0.5 * 0.2) * 0.5 + 2 * 0.2 * avanco * 0.5 + 1e-6
