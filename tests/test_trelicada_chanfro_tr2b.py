"""TR.2b (09/12/2026, D-1397/D-1398): treliçada com lado inclinado (chanfro), como OBRA-10 L101/L205/L305. O TQS dá a
cada vigota o comprimento do contorno na linha dela (OBRA-10 03-SUPERIOR, TREFER.LST: VT205B/C/D de 229/278/327 cm, 49 cm
a mais por intereixo de 49 cm no chanfro de 45°).

Oráculos à mão no próprio teste: os degraus do contorno (um por vigota, até o meio do intereixo), a largura da viga
inclinada medida na linha da vigota (b / sen 45° = b·√2), o vão livre de face a face e, na grelha com vigas rígidas,
a vigota como viga biapoiada (M = q·i·l²/8, como em `test_trelicada_recortada_tr2`).
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import recorte as rc
from estructo.lajes import trelicada as tl
from estructo.modelo import elementos as el

# OBRA-10 03-SUPERIOR L205 (contorno do TQS importado): chanfros de 45° nos dois cantos de baixo
L205 = [(15.2274, 22.0743), (18.0793, 22.0743), (19.5343, 20.6193), (36.8367, 20.6193), (37.9662, 21.7478),
        (37.9662, 23.9593), (15.2274, 23.9593)]


def test_chanfros_sao_os_lados_inclinados():
    pts, ch = rc.contorno_com_chanfros(L205)
    assert len(pts) == 7
    assert sorted(ch) == sorted([((18.0793, 22.0743), (19.5343, 20.6193)), ((36.8367, 20.6193), (37.9662, 21.7478))])


def test_degraus_um_por_vigota_ate_o_meio_do_intereixo():
    # trapézio 6 × 4 com o canto (6; 0) cortado a 45° de (5; 0) a (6; 1); vigotas em x nas linhas y = 0,25; 0,75; 1,5…
    # a faixa da vigota de 0,25 vai de y = 0 ao meio do intereixo (0,5) e chega ao eixo da viga inclinada na linha
    # dela: x = 5 + 0,25 = 5,25; a de 0,75 vai de 0,5 a 1 e chega a 5,75
    pts = [(0, 0), (5, 0), (6, 1), (6, 4), (0, 4)]
    q = rc.escalonar(pts, "x", [0.25, 0.75, 1.5, 2.5, 3.5])
    assert q == [(0, 0), (5.25, 0), (5.25, 0.5), (5.75, 0.5), (5.75, 1), (6, 1), (6, 4), (0, 4)]
    # os retângulos: um por degrau e o resto da laje
    assert rc.retangulos(q, "x") == [(0, 5.25, 0, 0.5), (0, 5.75, 0.5, 1), (0, 6, 1, 4)]


def test_degraus_do_l205_com_as_vigotas_do_tqs():
    # vigotas do chanfro da esquerda em x = 18,486; 18,976; 19,466 (desenho 027 do TQS): o eixo da V210 corta a linha
    # delas em y = 22,0743 − (x − 18,0793)
    pts, _ch = rc.contorno_com_chanfros(L205)
    q = rc.escalonar(pts, "y", [17.996, 18.486, 18.976, 19.466, 19.956, 36.616, 37.106, 37.596])
    for x in (18.486, 18.976, 19.466):
        y = 22.0743 - (x - 18.0793)
        assert any(abs(p[0] - x) < 0.25 and abs(p[1] - y) < 1e-9 for p in q)
    assert all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9 for a, b in zip(q, q[1:] + q[:1]))


def test_apoio_da_vigota_d1398():
    # D-1398: OBRA-10, desenho 027 do TQS: 10 cm nas vigas de 14 e 19 cm retas; 15 cm na V208 de 30 cm e na V212 de
    # 19 cm a 45° (a vigota a cruza em 19·√2 = 26,9 cm: metade 13,4 → 15)
    assert tl.apoio_na_viga(0.14, 0.10) == 10 and tl.apoio_na_viga(0.19, 0.10) == 10
    assert tl.apoio_na_viga(0.30, 0.10) == 15
    assert tl.apoio_na_viga(0.19 * math.sqrt(2), 0.10) == 15
    assert tl.apoio_na_viga(0.14 * math.sqrt(2), 0.10) == 10        # V210: 19,8 cm, metade 9,9
    assert tl.apoio_na_viga(0.24, 0.10, pela_largura=False) == 10   # no pilar, só o fixo (L101 × P13)
    assert tl.apoio_na_viga(0.30, 0.0) == 15                        # 0: metade da largura (regra antiga)


def _trapezio(carga=4.0, com_viga_no_chanfro=True):
    """Treliçada 6 × 4 (vigotas em x) com o canto (6; 0) cortado a 45° de (5; 0) a (6; 1), sobre vigas rígidas de
    20 cm; a viga do chanfro (V5) também de 20 cm."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.formas_nervura import FormaNervura
    from test_grelha_pavimento import _pilar
    ed = Edificio("Chanfro", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    contorno = [(0, 0), (5, 0), (6, 1), (6, 4), (0, 4)]
    for i, (x, y) in enumerate(contorno, start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    vigas = [("V1", [(0.0, 0.0), (5.0, 0.0)]), ("V2", [(0.0, 4.0), (6.0, 4.0)]), ("V3", [(0.0, 0.0), (0.0, 4.0)]),
             ("V4", [(6.0, 1.0), (6.0, 4.0)])]
    if com_viga_no_chanfro:
        vigas.append(("V5", [(5.0, 0.0), (6.0, 1.0)]))
    for nome, pts in vigas:
        tipo.vigas.append(el.Viga(nome, b=0.20, h=3.0, pontos=pts, sem_peso_proprio=True))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje = el.Laje("L1", tipo="Treliçada", contorno=contorno, espessura=0.16,
                   nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def test_degrau_apoia_na_viga_inclinada_com_a_largura_na_linha_da_vigota():
    proj, ed, tipo, laje = _trapezio()
    pts, ch = rc.contorno_com_chanfros(laje.contorno)
    q = rc.escalonar(pts, "x", [0.25, 0.75, 1.5])
    subs = [rc.painel_do_retangulo(tipo, laje, r, "x", lambda v: 0.03, 2.0, exige=("x0", "x1"), chanfros=ch)
            for r in rc.retangulos(q, "x")]
    degrau = subs[0]
    assert degrau.apoios["x1"].viga == "V5"
    assert degrau.apoios["x1"].b == pytest.approx(0.20 * math.sqrt(2))
    assert subs[2].apoios["x1"].viga == "V4" and subs[2].apoios["x1"].b == pytest.approx(0.20)
    # vão livre: de 0,10 (face da V3) até 5,25 − 0,1414 (face da V5 na linha da vigota de 0,25); apoio de 15 cm na
    # V5 (metade de 28,3 = 14,1 → 15, D-1398) e 10 na V3
    tr = rc.trechos_do_contorno(subs, "x", [0.25, 0.75, 1.5], 0.10, 0.42, ch)
    assert tr[0.25] == [(0.1, round(5.25 - 0.1 * math.sqrt(2), 4), 10, 15)]
    assert tr[0.75] == [(0.1, round(5.75 - 0.1 * math.sqrt(2), 4), 10, 15)]
    assert tr[1.5] == [(0.1, 5.9, 10, 10)]


def test_chanfro_sem_viga_recusa_com_o_lugar():
    import estructo.lajes.painel as pn
    proj, ed, tipo, laje = _trapezio(com_viga_no_chanfro=False)
    pts, ch = rc.contorno_com_chanfros(laje.contorno)
    q = rc.escalonar(pts, "x", [0.25, 0.75, 1.5])
    with pytest.raises(pn.ErroPainel, match=r"lado inclinado de \(5\.00; 0\.00\) a \(6\.00; 1\.00\)"):
        rc.painel_do_retangulo(tipo, laje, rc.retangulos(q, "x")[0], "x", lambda v: 0.03, 2.0,
                               exige=("x0", "x1"), chanfros=ch)


def test_chanfro_dentro_do_pilar_apoia_no_pilar():
    # OBRA-10 L101: o canto da laje cortado de (17,267; 32,471) a (17,867; 32,351) fica dentro do P13 (17,172..17,962 ×
    # 32,351..32,541); a vigota apoia no pilar até a face dele do lado da laje (y = 32,541): VT101A do TQS 171 = 151 + 20
    pilar = ("p13", "P13", [(17.172, 32.351), (17.962, 32.351), (17.962, 32.541), (17.172, 32.541)])
    ch = rc.chanfros_com_pilares([((17.267, 32.471), (17.867, 32.351))], [pilar])
    assert ch[0][2][1] == "P13"
    from types import SimpleNamespace
    ap = rc._apoio(SimpleNamespace(vigas=[]), "y0", (17.5, 32.4), (17.9, 32.4), lambda v: 0.03, True, "L101", ch)
    assert ap.viga == "P13"
    assert 32.4 + ap.b / 2 == pytest.approx(32.541)


def test_trelicada_com_chanfro_dimensionada():
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vp
    q = 4.0
    proj, ed, tipo, laje = _trapezio(q)
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    res = lpr.processar_pavimento(proj, ed, tipo.id, proc=proc)
    lp = res.lajes[laje.id]
    assert lp.ok, lp.erro
    t = lp.trelicada
    chanfro = [v for v in t.vigotas if v.coord < 1.0 - 1e-6]
    correntes = [v for v in t.vigotas if v.coord > 1.0 + 1e-6]
    assert chanfro and correntes
    for v in chanfro:
        # oráculo: face da V5 na linha da vigota = 5 + c − 0,1·√2
        assert v.trecho[:2] == (0.1, pytest.approx(5 + v.coord - 0.1 * math.sqrt(2), abs=1e-4))
        assert v.trecho[3] == 15
    for v in correntes:
        assert v.trecho is None or v.trecho[:2] == (0.1, 5.9)
    # vigota corrente biapoiada nas vigas rígidas: M = q·i·l²/8 com l entre eixos (6 m), i = 0,42
    meio = min(correntes, key=lambda v: abs(v.coord - 2.5))
    assert meio.md == pytest.approx(q * 0.42 * 6.0 ** 2 / 8, rel=0.10)
    # a do chanfro é mais curta: momento menor que o da corrente
    assert max(v.md for v in chanfro) < meio.md
    # o contorno escalonado fica guardado para o desenho
    assert lp.contorno_recortado


def test_negativo_do_chanfro_perpendicular_a_viga_inclinada():
    # pedido do Eng. Rodrigo (09/12/2026): a barra do negativo do chanfro perpendicular a ele. Chanfro de (5; 0) a
    # (6; 1) (45°), vigotas em x, apoio no lado x1 (a laje fica do lado de x menor): a barra de x 5,4 a 6,4 na linha
    # y = 0,5 (cruzando a linha de apoio x = 5,5) gira em torno do ponto do chanfro a 3/4 dele, (5,75; 0,75), e cada
    # ponto mantém a distância à linha de apoio, agora ao longo da normal do chanfro: x 5,4 fica 0,1 para dentro da
    # laje e x 6,4 fica 0,9 para fora
    from estructo.lajes import armacao as am
    fx = am.Faixa([(5.4, 0.5), (6.4, 0.5)], (5.9, 0.1), (5.9, 0.9), 5, "x1", "x")
    rc.girar_para_o_chanfro(fx, (5.0, 0.0), (6.0, 1.0), "x1", "x", 5.5, 0.15)
    (a, b) = fx.eixo
    s2 = math.sqrt(2) / 2
    # normal para dentro da laje (x menor): (−s2; +s2); P0 = (5,75; 0,75)
    assert a == pytest.approx((5.75 - s2 * 0.1, 0.75 + s2 * 0.1))
    assert b == pytest.approx((5.75 + s2 * 0.9, 0.75 - s2 * 0.9))
    # barra perpendicular ao chanfro
    assert (b[0] - a[0]) * 1 + (b[1] - a[1]) * 1 == pytest.approx(0.0, abs=1e-12)
    # distribuição ao longo do chanfro, a s/2 das pontas, n = teto((L − s)/s) + 1 (D-141) com L = √2
    L = math.sqrt(2)
    assert math.dist(fx.inicio, fx.fim) == pytest.approx(L - 0.15)
    assert (fx.fim[0] - fx.inicio[0]) == pytest.approx(fx.fim[1] - fx.inicio[1])
    assert fx.quantidade == math.ceil((L - 0.15) / 0.15) + 1          # = 10
    assert fx.obliqua and fx.parcial
