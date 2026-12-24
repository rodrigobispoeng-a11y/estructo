"""PRE.6d (24/12/2026, D-2920 a D-2923): a seção real da peça pré-moldada (I, T, L, calha) e a capa na análise e no
dimensionamento.

Oráculos à mão, nos próprios testes. Áreas e inércia da I 40 × 80: `test_secoes_pecas_pre4b`.
"""
import math

import pytest

from estructo.analitico import cargas, grelha, portico, secao_peca
from estructo.cargas import somatorios as som
from estructo.geometria import secao_composta as sc
from estructo.geometria import secoes_pecas as sp
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import peso_pecas
from estructo.modelo import pre_moldado as pm
from estructo.vigas import processamento as pr
from tests.test_secoes_pecas_pre4b import CASOS, viga

PECA = 7.56                                          # m: 8 − 2 × 0,20 − 2 × 0,02
LIVRE = 7.60


def _contorno(forma, b, h):
    s = sp.SecaoPeca(forma)
    return sp.contorno(s, b, h), forma, s.alma


def _criterio(p, chave, valor):
    next(c for c in p.criterios if c.chave == chave).valor = valor


def _com_laje(e, x0=0.0, x1=8.0, y0=0.0, y1=4.0, espessura=0.10):
    """Uma laje do lado esquerdo da viga (y > 0)."""
    e.pavimentos[1].lajes.append(el.Laje("L1", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=espessura))


def _secao(snap, tipo):
    s, = {b.secao_id for b in snap.barras if b.tipo == tipo and b.origem[0].motivo == "trecho_viga"}
    return next(x for x in snap.secoes if x.id == s)


# --- a seção composta --------------------------------------------------------------------------------------
@pytest.mark.parametrize("forma,b,h,area", CASOS)
def test_peca_sozinha(forma, b, h, area):
    c = sc.compor(*_contorno(forma, b, h))
    assert c.area == pytest.approx(area) and c.area_peca == pytest.approx(area) and not c.com_local
    assert c.bw == pytest.approx(0.24 if forma == "Calha" else 0.12)
    assert c.h == c.h_peca == pytest.approx(h)


def test_largura_da_mesa_do_exemplo_do_kapa():
    """Mesa de 70 cm em C25 (Ecs 23.800 MPa) sobre peça C40 (30.104 MPa), κ = 2: 70 × 23.800/(2 × 30.104) = 27,67 cm. A
    retangular 30 × 60 com ela é a T de alma 30 e mesa 27,67 × 15 por cima: a mesma inércia da conta à mão."""
    n = 23800.0 / (2.0 * 30104.0)
    assert 70.0 * n == pytest.approx(27.67, abs=0.005)
    contorno, forma, alma = _contorno("Retangular", 0.30, 0.60)
    c = sc.compor(contorno, forma, alma, [(-0.20, 0.50, 0.60, 0.75)], n=n)
    a1, a2 = 0.30 * 0.60, 0.70 * n * 0.15
    y = (a1 * 0.30 + a2 * 0.675) / (a1 + a2)
    iy = 0.30 * 0.60 ** 3 / 12 + a1 * (y - 0.30) ** 2 + 0.70 * n * 0.15 ** 3 / 12 + a2 * (0.675 - y) ** 2
    assert c.iy == pytest.approx(iy) and c.h - c.zc == pytest.approx(y)
    assert c.area == pytest.approx(0.18 + 0.105)                             # a de verdade
    assert c.iz == pytest.approx(0.60 * 0.30 ** 3 / 12)                      # sem a mesa que só colabora


def test_t_invertido_com_capa_e_alma_da_capa():
    """T invertido 60 × 60 (alma 12, mesa de baixo 10); a capa: alma 20 × 20 e mesa 100 × 5 (`CAPA` da PRE.4c), n = 0,5.
    Partes (área reduzida, centro, inércia própria), do fundo: mesa 0,06 a 0,05; alma 0,06 a 0,35; capa-alma 0,02 a 0,70;
    capa-mesa 0,025 a 0,825. Lateral: 0,10 × 0,6³/12 + 0,5 × 0,12³/12 + 0,5 × 0,20 × 0,2³/12."""
    contorno, forma, alma = _contorno("T invertido", 0.60, 0.60)
    c = sc.compor(contorno, forma, alma, [(0.20, 0.40, 0.60, 0.80), (-0.20, 0.80, 0.80, 0.85)], n=0.5)
    partes = [(0.06, 0.05, 0.6 * 0.1 ** 3 / 12), (0.06, 0.35, 0.12 * 0.5 ** 3 / 12),
              (0.02, 0.70, 0.5 * 0.2 * 0.2 ** 3 / 12), (0.025, 0.825, 0.5 * 1.0 * 0.05 ** 3 / 12)]
    y = sum(a * v for a, v, _i in partes) / sum(a for a, *_ in partes)
    assert c.h - c.zc == pytest.approx(y)
    assert c.iy == pytest.approx(sum(i + a * (v - y) ** 2 for a, v, i in partes))
    assert c.iz == pytest.approx(0.10 * 0.6 ** 3 / 12 + 0.5 * 0.12 ** 3 / 12 + 0.5 * 0.20 * 0.2 ** 3 / 12)
    assert (c.bw, c.b_fundo, c.b_topo) == pytest.approx((0.12, 0.60, 0.60))
    # contorno exposto: peça 2 × (0,6 + 0,6) = 2,40; capa-alma 2 × 0,40 − 2 × 0,12 = 0,56; mesa 2 × 1,05 − 2 × 0,20 = 1,70
    assert c.perimetro == pytest.approx(4.66)


def test_aba_nunca_tem_mais_area_que_a_real_do_topo_para_baixo():
    """I 40 × 80 sob capa de 60 × 5: abas reais de (60 − 12)/2 = 24 cm nos 5 cm de cima e 14 cm nos 10 seguintes. O retângulo de
    15 cm de altura tem largura (24 × 5 + 14 × 10)/15 = 17,33; acima dele a área é sempre menor que a real."""
    contorno, forma, alma = _contorno("I", 0.40, 0.80)
    c = sc.compor(contorno, forma, alma, [(-0.10, 0.50, 0.80, 0.85)], n=0.5)
    assert c.esquerda == pytest.approx((0.26 / 1.5, 0.15)) and c.direita == pytest.approx(c.esquerda)


# --- pórtico e grelha -----------------------------------------------------------------------------------------
def test_i_no_portico_e_na_grelha():
    p, e, _v = viga("I", 0.40, 0.80)
    e.pre_moldado.viga.fck, e.pre_moldado.pilar.fck = 45.0, 50.0
    s = portico.gerar(p, e)
    a, g = _secao(s, "portico"), grelha.gerar(p, e, e.pavimentos[1].id)
    for x in (a, _secao(g, "grelha_viga")):
        assert (x.forma, x.area, x.iy) == (secao_peca.FORMA, pytest.approx(0.166), pytest.approx(0.0131525, rel=1e-5))
    fck = {m.id: m.fck for m in s.materiais}
    assert {fck[b.material_id] for b in s.barras if b.origem[0].motivo == "trecho_viga"} == {45.0}
    assert {fck[b.material_id] for b in s.barras if b.origem[0].motivo == "lance_pilar"} == {50.0}
    fck = {m.id: m.fck for m in g.materiais}
    assert {fck[b.material_id] for b in g.barras if b.tipo == "grelha_viga"} == {45.0}
    mods = {dict(b.modificadores)["ELS"] for b in s.barras if b.origem[0].motivo == "trecho_viga"}
    assert mods == {(1.0, 1.0, 1.0, next(iter(mods))[3])}                      # a área e a inércia lateral da própria peça


@pytest.mark.parametrize("ligacao,composta", [(el.PELA_CAPA, True), (el.SOLTA, False)])
def test_capa_so_colabora_na_viga_solidarizada(ligacao, composta):
    p, e, _v = viga("I", 0.40, 0.80, capa_h=0.10, capa_b=0.60, capa_ligacao=ligacao)
    x = _secao(portico.gerar(p, e), "portico")
    assert (x.iy > 0.0132) == composta
    assert dict(x.dimensoes)["h"] == pytest.approx(0.90 if composta else 0.80)


def test_kapa_muda_a_rigidez():
    p, e, _v = viga("I", 0.40, 0.80, capa_h=0.10, capa_b=0.60)
    antes = _secao(portico.gerar(p, e), "portico").iy
    _criterio(p, "pre_moldados_kapa_capa", 1.0)
    assert _secao(portico.gerar(p, e), "portico").iy > antes * 1.05


def test_mesa_da_laje_so_na_retangular_solidarizada():
    """Retangular 30 × 60 com laje de 10 cm de um lado: a mesa vale na solidarizada; a solta e a de catálogo sem capa ficam só com a
    peça. A moldada no local segue com a T de antes."""
    for forma, ligacao, com_mesa in (("Retangular", el.NA_MONTAGEM, True), ("Retangular", el.SOLTA, False), ("I", el.NA_MONTAGEM, False)):
        p, e, _v = viga(forma, 0.30 if forma == "Retangular" else 0.40, 0.60 if forma == "Retangular" else 0.80, capa_ligacao=ligacao)
        _com_laje(e)
        g, s = _secao(grelha.gerar(p, e, e.pavimentos[1].id), "grelha_viga"), _secao(portico.gerar(p, e), "portico")
        assert dict(s.dimensoes).get("topo_local", 0.0) == (1.0 if com_mesa else 0.0), forma
        assert dict(g.dimensoes).get("topo_local", 0.0) == (1.0 if com_mesa else 0.0), forma
    p, e, _v = viga(b=0.30, h=0.60, moldada_no_local=True)
    _com_laje(e)
    assert _secao(grelha.gerar(p, e, e.pavimentos[1].id), "grelha_viga").forma == "T"


# --- peso próprio ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("forma,b,h,area", CASOS)
def test_peso_da_peca(forma, b, h, area):
    p, e, v = viga(forma, b, h)
    pav = e.pavimentos[1].id
    parcela, = [x for x in som.somar(p, e, pav).parcelas if x.elemento_id == v.id]
    assert parcela.total == pytest.approx(25.0 * area * PECA)
    g = cargas.carregar_grelha(p, e, grelha.gerar(p, e, pav), pav)
    assert {round(-c.q[2], 6) for c in g.cargas if c.caso == "PP"} == {round(25.0 * area, 6)}
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    vigas = {b.id for b in s.barras if b.origem[0].motivo == "trecho_viga"}
    assert {round(-c.q[2], 6) for c in s.cargas if c.caso == "PP" and c.barra_id in vigas} == {round(25.0 * area, 6)}


def test_a_peca_carrega_a_capa_de_face_a_face():
    """T invertido com a `CAPA`: peça 0,12 m² em 7,56 m; capa 0,20 × 0,20 + 1,00 × 0,05 = 0,09 m² em 7,60 m."""
    capa = dict(capa_h=0.05, capa_b=1.0, capa_alma_h=0.25, capa_alma_b=0.20)
    _p, e, v = viga("T invertido", 0.60, 0.60, **capa)
    assert peso_pecas.volume(peso_pecas.areas_do_pavimento(e, e.pavimentos[1].id, 1)[v.id]) == pytest.approx(0.12 * PECA + 0.09 * LIVRE)


@pytest.mark.parametrize("dfs,area", [(0.0, 0.08), (0.05, 0.08), (0.25, 0.09), (-0.05, 0.09)])
def test_a_capa_no_lugar_da_laje_ja_esta_no_peso_dela(dfs, area):
    """A mesma capa com uma laje de 10 cm de um lado, contorno no eixo. `dfs` é o topo da capa abaixo do nível da planta. A laje perde a
    caixa de 60 cm da viga; fora dela, a mesa da capa entra 20 cm na laje: com o topo no nível dela, ou 5 cm abaixo, esses
    20 × 5 cm já estão na laje. 25 cm abaixo ou 5 cm acima, a mesa não encosta nela e pesa inteira."""
    _p, e, v = viga("T invertido", 0.60, 0.60, dfs=dfs, capa_h=0.05, capa_b=1.0, capa_alma_h=0.25, capa_alma_b=0.20)
    _com_laje(e)
    assert peso_pecas.volume(peso_pecas.areas_do_pavimento(e, e.pavimentos[1].id, 1)[v.id]) == pytest.approx(0.12 * PECA + area * LIVRE)


@pytest.mark.parametrize("dfs", [0.0, 0.10])
def test_laje_e_capa_nao_contam_duas_vezes(dfs):
    """I 40 × 80 com capa de 10 cm na largura dela e laje de 10 cm com o contorno no eixo. No mesmo nível, a laje perde a meia largura da
    viga e a capa ocupa o lugar; com a viga 10 cm abaixo, a laje passa por cima da capa. A soma é o concreto de verdade."""
    p, e, v = viga("I", 0.40, 0.80, dfs=dfs, capa_h=0.10)
    _com_laje(e)
    volumes = {}
    for x in som.somar(p, e, e.pavimentos[1].id).parcelas:
        volumes[x.elemento_id] = volumes.get(x.elemento_id, 0.0) + x.total / 25.0
    assert volumes[v.id] == pytest.approx(0.166 * PECA + 0.10 * 0.40 * LIVRE)
    # a laje de 8 × 4 perde os cantos dos dois pilares de 40 × 40
    livre = 8.0 * 4.0 - 2 * 0.20 * 0.20 - (0.20 * LIVRE if dfs == 0.0 else 0.0)
    assert volumes[e.pavimentos[1].lajes[0].id] == pytest.approx(0.10 * livre)


def test_moldada_no_local_e_retangular_simples_ficam_com_as_regras_delas():
    for campos in ({}, {"moldada_no_local": True, "capa_h": 0.10}):
        _p, e, _v = viga(b=0.30, h=0.60, **campos)
        assert peso_pecas.areas_do_pavimento(e, e.pavimentos[1].id, 1) == {}


# --- dimensionamento -------------------------------------------------------------------------------------------
def _processar(forma, b, h, **campos):
    p, e, v = viga(forma, b, h, **campos)
    return e, v, pr.processar_pavimento(p, e, e.pavimentos[1].id).vigas[v.id]


def test_viga_i_biapoiada():
    """Peso 25 × 0,166 = 4,15 kN/m na peça; o momento do vão fica perto de 1,4·q·ℓ²/8 (ℓ entre 7,6 e 8,0 m). Alma de 12 cm no
    cortante; Md,mín pela I: W = 0,0131525/0,40 = 0,03288 m³, fctk,sup do C40 do cálculo (39,23 MPa) = 1,3 × 0,3 × 39,23^⅔."""
    _e, _v, x = _processar("I", 0.40, 0.80)
    assert x.erro is None
    f = next(s for s in x.dimensionamento.flexao if s.rotulo == "Vão 1")
    assert 1.4 * 4.15 * 7.6 ** 2 / 8 <= f.md <= 1.4 * 4.15 * 8.0 ** 2 / 8 + 1e-6
    r = f.resultado
    assert (r.sec.bw, r.sec.bf, r.sec.hf, r.sec.h) == pytest.approx((12.0, 40.0, 10.0, 80.0))
    fctk = 1.3 * 0.3 * r.conc.fck ** (2 / 3)
    assert r.md_min == pytest.approx(0.8 * 32881.25 * fctk / 10.0, rel=1e-4)
    assert x.dimensionamento.cortante[0].cortante.bw == pytest.approx(12.0)
    assert x.dimensionamento.parametros.fck == 40.0                        # o da peça, não o C30 do pavimento


def test_capa_entra_na_altura_e_no_concreto_da_mesa():
    e, _v, x = _processar("T invertido", 0.60, 0.60, capa_h=0.05, capa_b=1.0, capa_alma_h=0.25, capa_alma_b=0.20)
    f = next(s for s in x.dimensionamento.flexao if s.rotulo == "Vão 1").resultado
    assert f.sec.h == pytest.approx(85.0) and x.entrada.h == pytest.approx(0.85)
    assert f.sec.bf > f.sec.bw == pytest.approx(12.0)
    assert f.conc.fck == pytest.approx(e.fck_do_pavimento(e.pavimentos[1]) * 0.980665, rel=1e-4)      # o mais fraco
    assert x.entrada.peca.b_fundo == pytest.approx(0.60)                   # as barras de baixo na mesa inferior


def test_retangular_solidarizada_com_laje_usa_a_mesa():
    p, e, v = viga(b=0.30, h=0.60, capa_ligacao=el.NA_MONTAGEM)
    _com_laje(e)
    x = pr.processar_pavimento(p, e, e.pavimentos[1].id).vigas[v.id]
    r = next(s for s in x.dimensionamento.flexao if s.rotulo == "Vão 1").resultado
    assert x.erro is None and r.sec.bf > r.sec.bw == pytest.approx(30.0)
    assert x.entrada.peca.bw is None and x.entrada.peca.fck_topo == 30.0


def test_pilar_com_o_fck_e_o_cobrimento_da_peca():
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    _p, e, _v = viga()
    q = e.pilares[0]
    assert pm.fck_do_pilar(e, q, e.pavimentos[0]) == e.pre_moldado.pilar.fck
    assert cobrimento_do_pilar(e, q) == pytest.approx(pm.cobrimento_da_peca(e, "pilar") / 1000.0)
    q.moldada_no_local = True
    assert pm.fck_do_pilar(e, q, e.pavimentos[0]) == e.fck_do_pavimento(e.pavimentos[0], pilares=True)


def test_aviso_so_do_que_falta_na_peca_com_capa():
    _p, e, _v = viga("I", 0.40, 0.80)
    assert "PRE-11" not in dict(pc.avisos(e))
    _p, e, _v = viga("I", 0.40, 0.80, capa_h=0.10)
    assert "montagem" in dict(pc.avisos(e))["PRE-11"]


# --- 1ª rodada da revisão: serviço, ancoragem, pórtico não linear, furo e incêndio --------------------------------
CAPA = dict(capa_h=0.05, capa_b=1.0, capa_alma_h=0.25, capa_alma_b=0.20)


def _t_invertido():
    _p, _e, v = viga("T invertido", 0.60, 0.60)
    return secao_peca.secao(_e, _e.pavimentos[1], v, 0.60, 0.60, criterios=_p.criterios)[0]


def test_flecha_fissurada_com_a_mesa_de_baixo():
    """T invertido 60 × 60 (mesa 60 × 10, alma 12 × 50), As = 14 cm² em d = 56 cm, αe = 6. Bruta: centro a 20 cm do fundo,
    Ic = 5.000 + 600·15² + 125.000 + 600·15² = 400.000 cm⁴; W = 20.000 embaixo. Estádio II só com a alma comprimida:
    6x² + 84x − 84·56 = 0, x = 21,86 cm; III = 12x³/3 + 84(56 − x)². Com M = 2·Mr: 1/8 + 7/8·III/Ic = 0,431."""
    from estructo.analitico import els_grelha as eg
    from estructo.normas import materiais_6118 as m6118
    s, _ = eg._secao_fx(_t_invertido())
    assert (s.inercia, s.y_cg, s.area) == pytest.approx((400000.0, 40.0, 1200.0))
    x = (-84.0 + math.sqrt(84.0 ** 2 + 4 * 6 * 84 * 56)) / 12.0
    i2 = 12 * x ** 3 / 3 + 84 * (56 - x) ** 2
    mr = 1.2 * m6118.resistencia_tracao_media(40.0, "NBR 6118:2023") / 10.0 * 20000.0             # kN·cm
    fator, _aviso = eg.fator_branson(s, 1.0, 2 * mr / 100.0, False, 40.0, "NBR 6118:2023", m6118.ES_ACO_PASSIVO / 6.0 * 1.0e3,
                                     eg.ArmaduraBarra(14.0e-4, 0.0, 0.04, 0.04), 0.0, 0.0)
    assert fator == pytest.approx(1 / 8 + 7 / 8 * i2 / 400000.0, rel=1e-4) == pytest.approx(0.431, abs=0.001)
    # o incremental: a bruta com o aço homogeneizado, α = 1,2, e o mesmo estádio II
    i1, mr1, i2b = eg.propriedades_tqs(s, True, 6.0, 14.0, 0.0, 4.0, 3.0)
    y = (1200 * 40 + 70 * 56) / 1270
    assert i1 == pytest.approx(400000 + 1200 * (y - 40) ** 2 + 70 * (56 - y) ** 2)
    assert mr1 == pytest.approx(1.2 * 0.3 * i1 / (60 - y)) and i2b == pytest.approx(i2, rel=1e-6)


@pytest.mark.parametrize("metodo", ["resolver", "resolver_incremental"])
def test_momento_de_fissuracao_nos_metodos_iterativos(metodo):
    """T invertido, Mr = 1,2·fct·W = 1,2 × 0,3 × 40^⅔ × 20.000 cm³ = 84,2 kN·m com a mesa de baixo, e não os 105 do retângulo: a 95 %
    dele a viga fica íntegra e a 110 % já fissura, também na secante e no incremental com relaxação."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import els_grelha as eg
    p, e, v = viga("T invertido", 0.60, 0.60)
    snap = grelha.carregada(p, e, e.pavimentos[1].id)
    barras = {b.id for b in snap.barras if b.tipo == "grelha_viga"}
    r = getattr(eg, metodo)(snap, cm.CombinacaoAnalise("QP", "quase permanente", (("PP", 1.0),)), p, e)
    maximo = max(abs(m) for k, x in r.resultado.esforcos.items() if k in barras for m in (x[4], x[10]))
    mr = 1.2 * 0.3 * 40.0 ** (2 / 3) / 10.0 * 20000.0 / 100.0
    assert mr == pytest.approx(84.2, abs=0.05)
    for fracao, fissura in ((0.95, False), (1.10, True)):
        r = getattr(eg, metodo)(snap, cm.CombinacaoAnalise("QP", "quase permanente", (("PP", fracao * mr / maximo),)), p, e)
        assert (min(f for k, f in r.fatores.items() if k in barras) < 0.999) == fissura


def test_fissuracao_do_negativo_na_capa_usa_o_concreto_dela():
    """A capa em C25 sobre a peça C40 reduz o momento de fissuração do negativo por (25/40)^⅔."""
    from estructo.analitico import els_grelha as eg
    p, e, v = viga("I", 0.40, 0.80, capa_h=0.10)
    e.fck = 25.0
    pav = e.pavimentos[1]
    s, _ = eg._secao_fx(secao_peca.secao(e, pav, v, 0.40, 0.80, criterios=p.criterios)[0])
    assert s.fct_topo == pytest.approx((e.fck_do_pavimento(pav) / 40.0) ** (2 / 3), rel=1e-3)


def test_abertura_de_fissura_conta_a_mesa_de_baixo():
    """As barras de baixo do T invertido ficam na mesa de 60 cm: Acr = 60 × 10 + 12 × (h_tir − 10), e não 12 × h_tir."""
    from estructo.vigas import fissuracao as fi
    p, e, _v = viga("T invertido", 0.60, 0.60)
    x = pr.processar_pavimento(p, e, e.pavimentos[1].id).vigas[_v.id]
    ent = x.entrada
    assert [100 * q for q in ent.envolvimento(0.60, True)] == pytest.approx([48.0, 10.0])
    r = next(s.resultado for s in fi.verificar_fissuracao(x.dimensionamento, x.armacao, x.esforco).secoes if s.resultado)
    assert r.h_tir > 10.0 and r.acri == pytest.approx(60 * 10 + 12 * (r.h_tir - 10.0))


def test_barras_de_cima_na_capa_ancoram_no_concreto_dela():
    """ℓb em má aderência, 9.3.2.1: fbd ∝ fck^⅔. A peça é C40 e a capa, C30: ℓb cresce (40/30)^⅔ = 1,211; embaixo, nada muda."""
    from estructo.vigas import armacao as am
    _e, _v, x = _processar("T invertido", 0.60, 0.60, **CAPA)
    ent, pv = x.entrada, x.dimensionamento.parametros
    lb = {topo: am.lb_cm(am.fck_das_barras(ent, pv, topo), 20.0, 500.0, False, pv.crit) for topo in (True, False)}
    assert lb[True] / lb[False] == pytest.approx((40.0 / 30.0) ** (2 / 3), rel=1e-3)
    assert am._lb_porta(x.dimensionamento)(20.0, am.SUPERIOR) * 100 == pytest.approx(lb[True])
    _e, _v, x = _processar("T invertido", 0.60, 0.60)
    assert am.fck_das_barras(x.entrada, x.dimensionamento.parametros, True) == x.dimensionamento.parametros.fck


@pytest.mark.parametrize("forma,b,h,area", [("I", 0.40, 0.80, 0.152), ("T invertido", 0.60, 0.60, 0.12), ("Calha", 0.50, 0.60, 0.17)])
def test_portico_nao_linear_com_o_contorno_da_peca(forma, b, h, area):
    """A área do contorno é a da peça sem as mísulas: I 2 × 0,40 × 0,10 + 0,12 × 0,60 = 0,152 m²."""
    from estructo.analitico import nlfg_edificio as nl
    from estructo.vigas import armacao as am
    _e, _v, x = _processar(forma, b, h)
    ent = x.entrada
    c = am.cortes(x.armacao, x.dimensionamento)[0]
    from estructo.concreto.secao import Concreto
    from estructo.concreto.secao.materiais import Aco
    s = nl._secao_do_corte(c, ent.mesa_em(4.0), Concreto(40.0), Aco(fyk=500.0), {}, ent)
    assert s.area == pytest.approx(area)


def test_capa_estreita_na_borda_do_l():
    """L 50 × 60 com capa de 25 × 10 centrada na mesa (u de 12,5 a 37,5) e a alma na borda: a largura do topo é 25, alma e aba."""
    contorno, forma, alma = _contorno("L", 0.50, 0.60)
    c = sc.compor(contorno, forma, alma, [(0.125, 0.375, 0.60, 0.70)])
    assert c.bw + c.esquerda[0] + c.direita[0] == pytest.approx(0.25)


def test_furo_na_viga_com_capa():
    """Furo de 20 cm a 30 cm do fundo da I 40 × 80 com capa de 10: 30 cm do topo da peça e 40 do topo da capa. O banzo de baixo
    (30 cm) resiste com a alma de 12 cm: a mesma conta do modelo de dois banzos com bw = 12."""
    p, e, v = viga("I", 0.40, 0.80, capa_h=0.10)
    e.pavimentos[1].furos_viga.append(el.FuroViga("F1", viga_id=v.id, posicao=2.0, largura=0.30, altura=0.20, referencia="Base", distancia=0.30))
    x = pr.processar_pavimento(p, e, e.pavimentos[1].id).vigas[v.id]
    f, = x.dimensionamento.furos
    assert x.erro is None and f.furo.topo == pytest.approx(0.40) and x.entrada.h == pytest.approx(0.90)
    a = f.armadura
    assert (a.hs, a.hi) == pytest.approx((40.0, 30.0))
    # z = 90 − 20 − 15 = 55; a cortante se divide pelos cubos das alturas; σ = N/(bw·hs) + 6·Mb/(bw·hs²), em kN/cm² × 10
    n, v_sup = abs(a.md) / 55.0, abs(a.vd) * 40 ** 3 / (40 ** 3 + 30 ** 3)
    assert a.md > 0.0 and a.sigma_comprimido == pytest.approx(10 * (n / (12 * 40) + 6 * (v_sup * 30 / 2) / (12 * 40 ** 2)))
    assert a.sigma_lim == pytest.approx(0.85 * 30 / 1.4, rel=1e-6)                             # o concreto da capa, C30


def test_trecho_retangular_mais_largo_entra_na_armadura_minima():
    """I 40 × 80 e, a partir do meio, 60 × 80 retangular: W = 0,60 × 0,80²/6 = 0,064 m³ e área de 0,48 m²."""
    p, e, v = viga("I", 0.40, 0.80)
    v.pontos = [(0.0, 0.0), (4.0, 0.0), (8.0, 0.0)]
    v.secoes_trecho = [{"trecho": 1, "b": 0.60, "h": 0.80}]
    x = pr.processar_pavimento(p, e, e.pavimentos[1].id).vigas[v.id]
    assert x.erro is None
    assert (x.entrada.peca.w_inf, x.entrada.peca.area) == pytest.approx((0.064, 0.48))


def test_incendio_ve_a_alma():
    """TRRF 60, alma de 12 cm: a largura comparada com a tabela é a da alma, não a caixa de 40; na calha, a de uma parede."""
    from estructo.incendio import verificacao as vi
    for forma, b, h in (("I", 0.40, 0.80), ("Calha", 0.50, 0.60)):
        _e, _v, x = _processar(forma, b, h)
        r = vi._viga(x, "", 60, vi.Criterios())
        assert [q.valor for y in r for q in y.verificacoes if q.grandeza in ("b", "bw")] == pytest.approx([120.0, 120.0])
