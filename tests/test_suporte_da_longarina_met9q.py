"""MET.9q: o suporte da longarina, da macro à prancha e ao cálculo (D-3775).

Oráculos: contas à mão nas docstrings, no galpão de `test_macros_metalicas_met20d` (pilares HP 250 × 62,0: b = 256, h = 246, tf = 10,7 e tw = 10,5 mm;
montante W 200 × 35,9; longarinas Ue 200 × 75 × 25 × 2,65), e o colapso da chapa entre as mesas com a casca elastoplástica do `mef`. Na lateral x = 0 os
pilares estão de lado para a parede; no oitão y = 0, de frente."""
import copy
import re
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import chapa_entre_mesas as em
from estructo.aco import fabricacao as fb
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco.barras import NaoPrevisto
from estructo.analitico import aco as aan
from estructo.aplicacoes import importar_suportes as sp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import fechamentos as fc
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_aberturas_met20h import JANELA
from tests.test_aco_suporte_terca_met9j import DUPLA, FLAT, _um
from tests.test_macros_metalicas_met20d import _das, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL, OITAO, _com_tercas, _vento
from tests.test_suporte_da_terca_met9m import _de, _resultado
from tests.test_suporte_no_edificio_met9l import _nos
from tests.test_terca_continua_edificio_met9g import _criterio

UE = "Ue 200 × 75 × 25 × 2,65"
E = em.EntreMesas(0.200, 0.080)                  # 60 mm de solda em cada mesa


def galpao():
    p, e, *_ = _com_tercas()
    _por(e, cj.FECHAMENTO, **LATERAL)
    _por(e, cj.FECHAMENTO, **OITAO)
    return p, e


def _longarinas(e):
    return [b for b in e.barras_metalicas if b.funcao == bm.LONGARINA]


def _lancar(p, e, pecas=None, **valores):
    h = cm.Historico(p)
    novas = gl.candidatas(e, lgm.SUPORTE_DA_LONGARINA, [b.id for b in pecas or _longarinas(e)], valores)
    h.executar(lgm.ajustar_ligacoes(e, lgm.lancar(e, novas)))
    return h, list(e.ligacoes_metalicas)


def _pilar(e, x, y):
    return next(q for q in e.pilares if (q.x, q.y) == (x, y))


def _no(e, apoio, cota=2.8):
    """O suporte do apoio na altura da segunda longarina."""
    por_id = {b.id: b for b in e.barras_metalicas}
    return next(x for x in e.ligacoes_metalicas if x.pecas[0] == apoio and abs(por_id[x.pecas[1]].inicio[2] - cota) < 0.01)


def _na_obra(c):
    """O contorno da chapa, em mm nos eixos do edifício."""
    o, u, v = (np.array(q, float) for q in (c.origem, c.u, c.v))
    return 1000 * np.array([o + x * u + y * v for x, y in c.contorno])


# --- a conta da chapa entre as mesas ----------------------------------------------------------------------------------
def test_vao_entre_as_mesas_do_perfil():
    """HP 250 × 62,0: 246 − 2·10,7 − 2·1 = 222,6 e (256 − 10,5)/2 = 122,75. No W 150 × 13,0 (b = 100, tw = 4,3) sobram 47,85 − 20 = 27,85 mm de solda."""
    e = em.do_perfil("HP 250 × 62,0")
    assert (e.largura, e.profundidade, e.solda) == pytest.approx((0.2226, 0.12275, 0.10275))
    assert em.do_perfil("W 150 × 13,0") is None and em.do_perfil("U 200 × 75 × 3,00") is None


def test_quatro_cordoes_nas_mesas():
    """Quatro cordões de 60 mm. Só p = 24 kN: 24/0,24 = 100 kN/m. mx = 0,6 kN·m: W = 4·60²/6 = 2400 mm², 250 kN/m. vt = 4 kN na borda das mesas: 4/0,24 +
    4·0,030/0,0024 = 16,67 + 50. my = 2,472 kN·m, com J = 4·(60³/12 + 60·100²) = 2.472.000 mm³: 100 num sentido e 30 no outro. va = 4: 16,67 e, com
    4·0,030 = 0,12 kN·m, mais 0,12/2,472·30 = 1,456 e 4,854."""
    def q(p=0.0, mx=0.0, my=0.0, vt=0.0, va=0.0):
        return float(em.na_solda(E, *(np.array([k]) for k in (mx, my, p, vt, va)))[0])
    assert q(p=24.0) == pytest.approx(100.0)
    assert q(mx=0.6) == pytest.approx(250.0)
    assert q(vt=-4.0) == pytest.approx(66.667, abs=1e-3)
    assert q(my=2.472) == pytest.approx(np.hypot(100.0, 30.0))
    assert q(va=4.0) == pytest.approx(np.hypot(18.123, 4.854), abs=1e-3)


def test_chapa_entre_as_mesas_a_mao():
    """Chapa de 6 mm e 250 MPa, faixa de 60 mm: Trd = 0,6·250·6²/2·(60 − 2) = 156.600 N·mm e Mrd = 250·60·6²/4 = 135.000. mx = 0,1566 kN·m: metade para cada
    mesa, 0,5. vt = 1 kN: (0,030/2)/0,1566 + (0,200/4)/0,135 = 0,0958 + 0,3704."""
    u, trd, mrd = em.na_chapa(E, 0.006, 250e3, np.array([0.1566, 0.0]), np.array([0.0, 1.0]))
    assert (trd, mrd) == pytest.approx((0.1566, 0.135))
    assert u == pytest.approx([0.5, 0.46616], abs=1e-4)


def _colapso(e, largura: float, t: float, braco: float, malha: float = 0.0125) -> float:
    """kN ao longo do pilar, a `braco` da borda das mesas, com 5 % de deformação plástica: a chapa apoiada nas duas soldas, e o trecho de fora rígido."""
    c, a = e.solda, e.largura / 2
    duro = mo.aco()
    duro.nome = "Rígido"
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco(), duro], secoes=[], casos=[mo.Caso("Q")], malha=mo.Malha(malha),
                  espessuras=[mo.Espessura("chapa", "Aço", t), mo.Espessura("fora", "Rígido", 0.02)])
    b = min(largura / 2, a)
    for x0, x1 in ((-a, -b), (-b, b), (b, a)):
        m.nova_area([(x0, -c, 0), (x1, -c, 0), (x1, 0, 0), (x0, 0, 0)], "chapa")
    m.nova_area([(-b, 0, 0), (b, 0, 0), (b, braco, 0), (-b, braco, 0)], "fora")
    for x in (-a, a):
        m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em((x, -c, 0)), m.ponto_em((x, 0, 0)), (True, True, True, False, False, False)))
    q = (0.0, 0.0, -0.5 / b)
    m.cargas_linha.append(mo.CargaLinha("Q", m.ponto_em((-b, braco, 0)), m.ponto_em((b, braco, 0)), q, q))
    return nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(250.0, 200.0)}, ate=60.0, limite=0.05, precisao=0.02).fator


@pytest.mark.parametrize(("perfil", "largura", "t", "braco", "malha"), [
    ("HP 250 × 62,0", 0.100, 0.0063, 0.21, 0.0125), ("W 200 × 35,9", 0.100, 0.0063, 0.21, 0.0125),
    pytest.param("HP 250 × 62,0", 0.150, 0.0063, 0.21, 0.008, marks=pytest.mark.lento),
    pytest.param("W 360 × 91,0", 0.100, 0.0125, 0.21, 0.0125, marks=pytest.mark.lento),
    pytest.param("W 310 × 38,7", 0.150, 0.0063, 0.06, 0.008, marks=pytest.mark.lento)])
def test_a_conta_fica_abaixo_do_colapso(perfil, largura, t, braco, malha):
    """A resistência é a menor entre a da chapa na borda das mesas e a da faixa entre elas, as duas com fy/1,1."""
    e, fy = em.do_perfil(perfil), 250e3 / 1.1
    na_borda = fy * largura * t ** 2 / 4 / braco
    entre = 1.0 / float(em.na_chapa(e, t, fy, np.array([braco]), np.array([1.0]))[0][0])
    assert min(na_borda, entre) < _colapso(e, largura, t, braco, malha)


def test_verificacao_com_a_chapa_entre_as_mesas():
    """A chapa de 120 × 6,3 da MET.9j no vão de 200 × 80: t = 0,5 kN a 210 mm. Na solda, 0,105/0,0024 + 0,5/0,24 + 0,5·0,030/0,0024 = 52,08 kN/m. A nervura não
    tem onde se apoiar."""
    v = _um(FLAT, t=0.5, entre=E)
    assert v[st.SOLDA].solicitante == pytest.approx(52.08, abs=0.01)
    assert v["Chapa junto da solda das mesas"].solicitante == pytest.approx(104.17, abs=0.02)
    assert v["Chapa junto da solda das mesas"].resistente == pytest.approx(0.6 * 6.3 * 250 / 1.1)
    assert v[st.CHAPA].aproveitamento == pytest.approx(_um(FLAT, t=0.5)[st.CHAPA].aproveitamento)
    trd, mrd = 0.6 * 250 / 1.1 * 6.3 ** 2 / 2 * (60 - 2.1) / 1e6, 250 / 1.1 * 60 * 6.3 ** 2 / 4 / 1e6
    assert v[st.ENTRE_AS_MESAS].aproveitamento == pytest.approx((0.105 + 0.5 * 0.030) / 2 / trd + 0.5 * 0.2 / 4 / mrd, rel=1e-3)
    with pytest.raises(NaoPrevisto, match="pilar de lado"):
        _um(replace(FLAT, nervura=st.Nervura(0.0063, 0.060, 0.180)), pontas=DUPLA, t=0.5, entre=E)


# --- a macro ----------------------------------------------------------------------------------------------------------
def test_um_suporte_por_apoio_e_por_altura():
    """Três longarinas de altura: quatro pilares na lateral; dois pilares e um montante no oitão: 21. No canto, as duas paredes não se misturam."""
    p, e = galpao()
    h, macros = _lancar(p, e)
    assert len(macros) == 21 and {x.nome for x in macros} == {f"SL{k}" for k in range(1, 22)} and not any(x.problema for x in macros)
    nome = {b.id: b.nome for b in e.barras_metalicas}
    assert all(len({nome[i].split("-")[0] for i in x.pecas[1:]}) == 1 for x in macros)
    assert sum(len(x.pecas) == 3 for x in macros) == 9                                    # P3 e P5 na lateral e o montante no oitão
    assert not gl.candidatas(e, lgm.SUPORTE_DA_LONGARINA, [b.id for b in _longarinas(e)])
    h.desfazer()
    assert not e.ligacoes_metalicas and not e.chapas_metalicas and not e.parafusos_metalicos


def test_chapa_no_pilar_de_lado():
    """P3 em (0; 5): a chapa vai da alma, em x = −5,25, à ponta, 180 mm fora da borda das mesas (−128): −308. Entre as mesas, 222,6 mm; fora, 150 mm
    (2 × (45 + 30)). Os parafusos ficam a 80 mm em volta do eixo da longarina, em −128 − 10 − 100 = −238, e a 45 mm do meio do pilar."""
    p, e = galpao()
    _lancar(p, e)
    x = _no(e, _pilar(e, 0.0, 5.0).id)
    q = _na_obra(_de(e, x, "CH"))
    assert (q[:, 0].min(), q[:, 0].max()) == pytest.approx((-308.0, -5.25), abs=0.01)
    dentro, fora = q[q[:, 0] > -127.0], q[q[:, 0] < -129.0]
    assert (dentro[:, 1].min(), dentro[:, 1].max()) == pytest.approx((5000 - 111.3, 5000 + 111.3), abs=0.01)
    assert (fora[:, 1].min(), fora[:, 1].max()) == pytest.approx((4925.0, 5075.0), abs=0.01)
    furos = 1000 * np.array([q for k in ("PF", "PF-2") for q in _de(e, x, k).lugares])
    assert sorted({round(v, 1) for v in furos[:, 0]}) == [-278.0, -198.0] and sorted({round(v, 1) for v in furos[:, 1]}) == [4955.0, 5045.0]


def test_chapa_no_pilar_de_frente_e_no_montante():
    """No oitão a chapa nasce na mesa, em y = −123, tanto no pilar do canto quanto no montante, que alinha a face com ele."""
    p, e = galpao()
    _lancar(p, e)
    montante = next(b for b in e.barras_metalicas if b.funcao == bm.MONTANTE)
    no_canto = next(x for x in e.ligacoes_metalicas if x.pecas[0] == _pilar(e, 0.0, 0.0).id and
                    next(b for b in e.barras_metalicas if b.id == x.pecas[1]).nome.startswith("FE2-L2"))
    for x in (no_canto, _no(e, montante.id)):
        q = _na_obra(_de(e, x, "CH"))
        assert len(q) == 4 and (q[:, 1].min(), q[:, 1].max()) == pytest.approx((-303.0, -123.0), abs=0.05)


def test_as_pecas_encostam_e_nao_se_atravessam():
    p, e = galpao()
    _h, macros = _lancar(p, e)
    todos = {}
    for q in pa.prismas(e):
        todos.setdefault(q.id, []).append(q)
    for x in macros:
        ch = todos[x.criadas["CH"]]
        assert pa.folga(todos[x.pecas[0]], ch) <= 1.05e-3                                  # entre as mesas, 1 mm de cada lado
        for i in x.pecas[1:]:
            assert pa.folga(todos[i], ch) < 1e-3
            assert pa.folga(todos[x.pecas[0]], todos[i]) == pytest.approx(0.010, abs=5e-4)
        for chave in (c for c in x.criadas if c.startswith("PF")):
            assert all(len(q.trechos) == 2 for q in pa.pegas(e, _de(e, x, chave)))


def test_a_folga_leva_a_parede_e_nao_o_montante():
    """Longarinas, correntes e telha andam os 10 mm; o montante e a linha do cálculo ficam. Desfazer devolve."""
    p, e = galpao()
    _por(e, cj.REVESTIR, base=[b.id for b in _longarinas(e) if b.nome.startswith("FE1")])
    antes = {b.id: bm.eixo_montado(b) for b in e.barras_metalicas}
    lancado = {b.id: (b.inicio, b.fim) for b in e.barras_metalicas}
    telha = next(c for c in e.conjuntos_metalicos if c.tipo == cj.REVESTIR)
    x_telha = fc.paginar(e, telha).faces[0].no_espaco(0.0, 1.0, 0.0)[0]
    h, _m = _lancar(p, e)
    dona = {i: c.nome for c in e.conjuntos_metalicos for i in c.barras.values()}
    andou = {}
    for b in e.barras_metalicas:
        d = 1000 * (np.array(bm.eixo_montado(b)[0]) - antes[b.id][0])
        andou.setdefault((dona.get(b.id), b.funcao), set()).add(tuple((d.round(3) + 0.0).tolist()))
    assert andou["FE1", bm.LONGARINA] == andou["FE1", bm.CORRENTE] == {(-10.0, 0.0, 0.0)}
    assert andou["FE2", bm.LONGARINA] == {(0.0, -10.0, 0.0)} and andou["FE2", bm.MONTANTE] == {(0.0, 0.0, 0.0)}
    assert andou["TR1", "Terça"] == {(0.0, 0.0, 0.0)}
    assert {b.id: (b.inicio, b.fim) for b in e.barras_metalicas} == lancado
    assert fc.paginar(e, telha).faces[0].no_espaco(0.0, 1.0, 0.0)[0] == pytest.approx(x_telha - 0.010)
    h.desfazer()
    assert {b.id: bm.eixo_montado(b) for b in e.barras_metalicas} == antes


def test_trocar_o_pilar_leva_a_parede_e_os_suportes():
    """P3 em HP 310 × 79,0: b = 306. A parede toda acompanha o pilar mais largo, a 153 + 10 + 100 = 263 mm, e as chapas de P3 nascem na borda nova. Nos
    outros pilares, com a face a 128, a longarina fica a 35 mm e sai aviso."""
    p, e = galpao()
    h, _m = _lancar(p, e)
    antes = copy.deepcopy(e)
    pilar = _pilar(e, 0.0, 5.0)
    lances = copy.deepcopy(pilar.lances)
    lances[0].perfil = "HP 310 × 79,0"
    el.sincronizar_perfil(lances[0])
    h.executar(lgm.ajustar_ligacoes(e, cm.alterar(e, pilar.id, lances=lances)))
    l21 = next(b for b in e.barras_metalicas if b.nome == "FE1-L2.1")
    assert bm.eixo_montado(l21)[0][0] == pytest.approx(-0.263)
    x = _no(e, pilar.id)
    q = _na_obra(_de(e, x, "CH"))
    assert not x.problema and (q[:, 0].min(), q[:, 0].max()) == pytest.approx((-153.0 - 180.0, -5.5), abs=0.3)
    assert {round(1000 * f[0]) for f in _de(e, x, "PF").lugares} == {-303, -223}
    outro = _no(e, _pilar(e, 0.0, 10.0).id)
    assert _de(e, outro, "PF").lugares[0][0] == pytest.approx(_de(e, x, "PF").lugares[0][0])
    h.desfazer()
    assert e.chapas_metalicas == antes.chapas_metalicas and [bm.eixo_montado(b) for b in e.barras_metalicas] == [bm.eixo_montado(b) for b in antes.barras_metalicas]


def test_outra_folga_num_suporte_leva_a_parede_e_os_outros_suportes():
    """Folga de 20 num só: a parede fica a 128 + 20 + 100 = 248, e os parafusos das outras alturas e pilares também, em −288 e −208. Apagado, volta a 238."""
    p, e = galpao()
    h, _m = _lancar(p, e, [b for b in _longarinas(e) if b.nome.startswith("FE1")])
    x = copy.deepcopy(_no(e, _pilar(e, 0.0, 5.0).id))
    x.parametros["folga"] = 20.0

    def furos():
        return {round(1000 * q[0]) for g in e.parafusos_metalicos for q in g.lugares}
    assert furos() == {-278, -198}
    h.executar(lgm.ajustar_ligacoes(e, lgm.lancar(e, x)))
    assert furos() == {-288, -208} and {round(bm.eixo_montado(b)[0][0], 6) for b in _longarinas(e) if b.nome.startswith("FE1")} == {-0.248}
    h.executar(lgm.ajustar_ligacoes(e, cm.apagar(e, [x.id, *x.criadas.values()])))
    assert furos() == {-278, -198}


def _eixo_x(e, chave):
    return round(bm.eixo_montado(next(b for b in e.barras_metalicas if b.nome == chave))[0][0], 6)


def test_paredes_opostas_da_mesma_macro_tem_cada_uma_a_sua_folga():
    """Duas laterais numa macro: 128 + 100 = 228 sem suporte; com folga de 20 só na de x = 0, ela vai a 248 e a de x = 12 fica em 12,228."""
    p, e = _galpao()
    c = _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=12.0)
    uma, outra = (_das(e, c)[k] for k in ("1|L2.1", "2|L2.1"))
    h, _m = _lancar(p, e, [b for b in _longarinas(e) if b.inicio[0] == 0.0], folga=20.0)
    assert (_eixo_x(e, uma.nome), _eixo_x(e, outra.nome)) == pytest.approx((-0.248, 12.228))
    _lancar(p, e, [b for b in _longarinas(e) if b.inicio[0] > 0.0])
    assert (_eixo_x(e, uma.nome), _eixo_x(e, outra.nome)) == pytest.approx((-0.248, 12.238))
    dif = cj.lancar(e, c)                                         # a macro refeita não desfaz a posição, nem na diferença antes de executar
    assert not [x for x in dif.alterados if x.tipo == "BarraMetalica"]
    h.executar(dif)
    assert (_eixo_x(e, uma.nome), _eixo_x(e, outra.nome)) == pytest.approx((-0.248, 12.238))


def test_verga_leva_a_parede():
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL)
    _por(e, cj.ABERTURA, **JANELA)
    b = next(b for b in _longarinas(e) if b.nome.startswith("AB"))
    pilar = _pilar(e, 0.0, 5.0)
    x = lgm.LigacaoMetalica("SL1", lgm.SUPORTE_DA_LONGARINA, [pilar.id, b.id], {**lgm.padroes(lgm.SUPORTE_DA_LONGARINA), "folga": 30.0})
    e.ligacoes_metalicas.append(x)
    cm.Historico(p).executar(cm.alterar(e, pilar.id, nome="P3x"))
    assert {round(bm.eixo_montado(q)[0][0], 6) for q in _longarinas(e)} == {-0.258}


def test_recusas():
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, encosto=cj.NO_EIXO)
    fora = []
    with pytest.raises(cm.ComandoRecusado, match="por fora dos pilares"):
        lgm.lancar(e, gl.candidatas(e, lgm.SUPORTE_DA_LONGARINA, [b.id for b in _longarinas(e)]), puladas=fora)
    assert fora and all("ponha as longarinas por fora dos pilares" in str(f) for f in fora)
    p, e = galpao()
    pilar, l1 = _pilar(e, 0.0, 5.0), next(b for b in _longarinas(e) if b.nome == "FE1-L2.1")
    for tipo, valores, texto in ((lgm.SUPORTE, {}, "use o suporte de longarina"), (lgm.SUPORTE_DA_LONGARINA, {"nervura": lgm.COM_NERVURA}, "nervura")):
        x = lgm.LigacaoMetalica("X", tipo, [pilar.id, l1.id], {**lgm.padroes(tipo), **valores})
        with pytest.raises(gl.LigacaoInvalida, match=texto):
            gl.gerar(e, x)


# --- fabricação e prancha ---------------------------------------------------------------------------------------------
def test_fabricacao_e_peso():
    """P3 leva três chapas de 6,3 mm: 222,6·122,75 − 20² + 150·180 = 53.924 mm² cada, menos quatro furos de 14 (616 mm²). As longarinas saem com o comprimento acabado: 5,00 − 0,010 no vão do
    meio e 5,00 + 0,123 − 0,005 nos das pontas."""
    p, e = galpao()
    pilar = _pilar(e, 0.0, 5.0).id

    def peso():
        return next(m.peca.peso for m in fb.fabricacao(e).pilares if pilar in m.elementos)
    vazio = peso()
    _lancar(p, e)
    assert peso() - vazio == pytest.approx(3 * (53924 - 616) * 6.3 * 7850e-9, rel=2e-3)
    feitas = {round(m.peca.s1 - m.peca.s0): m.peca.eixo_a_eixo for m in fb.fabricacao(e).barras if m.peca.funcao == bm.LONGARINA}
    assert set(feitas) >= {4990, 5118} and not any(feitas.values())


# --- o cálculo --------------------------------------------------------------------------------------------------------
def test_peso_e_vento_de_meia_longarina():
    """Sem correntes, cada ponta entrega metade do vão de 5 m: o peso na direção do pilar e o vento, positivo quando empurra a parede contra ele. Vento 0° na
    parede x = 0: pressão, com Ce = 0,7 e cpi = 0,2 (o mesmo caso da MET.20e)."""
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    v, nos = _nos(p, e)
    n = next(n for n in nos if [t.nome for t in n.tercas] == ["FE1-L2.1", "FE1-L2.2"])
    assert n.entre == em.do_perfil("HP 250 × 62,0") and [q.x for q in n.pontas] == pytest.approx([-0.045, 0.045])
    from estructo.cargas import forcas_vento as fv
    w = 0.5 * fv.q(fv.vk(35.0, e.vento.s1, fv.s2(6.0, e.vento.categoria, "A"), e.vento.s3)) * 1.6
    g, vistos = n.tercas[0].carga_permanente, set()
    for i, c in enumerate(v.ultimas):
        f = dict(c.parcelas)
        ventos = {k: x for k, x in f.items() if k.startswith("Vento")}
        r = 2.5 * (f.get("PP", 0.0) * aan.peso_por_metro(UE) + f.get("Permanente", 0.0) * g)
        assert np.abs(n.forcas[i, :, 1]) == pytest.approx([r, r], rel=0.02)
        if len(ventos) == 1 and (caso := next(iter(ventos))).startswith("Vento 0°"):
            vistos.add(caso)
            assert n.forcas[i, :, 0] == pytest.approx([2.5 * ventos[caso] * w] * 2, rel=0.03)
        elif not ventos:
            assert np.abs(n.forcas[i, :, 0]).max() < 0.02
    assert vistos


def test_no_pilar_mais_estreito_o_braco_do_peso_cresce():
    """P3 em HP 310 × 79,0 (b = 306): a parede fica 153 − 128 = 25 mm longe dos outros, e 35 com a folga. O peso na chapa desses passa de
    10 + 200 = 210 para 235 mm da solda, e a altura da chapa, de 180 para 205. Lançar os suportes não muda a conta."""
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL)
    pilar = _pilar(e, 0.0, 5.0)
    pilar.lances[0].perfil = "HP 310 × 79,0"
    el.sincronizar_perfil(pilar.lances[0])
    h = cm.Historico(p)
    h.executar(cm.alterar(e, pilar.id, nome="P3x"))
    _criterio(p, "metalicas_suporte_chapa", "12,50 mm")
    v, nos = _nos(p, e)
    assert {(n.apoio == pilar.id, round(n.afastada, 6)) for n in nos} == {(True, 0.0), (False, 0.025)}
    n = next(n for n in nos if n.apoio != pilar.id and [t.nome for t in n.tercas] == ["FE1-L3.1"])
    n.forcas = n.forcas * np.array([0.0, 1.0, 0.0])               # só o peso, para a razão ser a dos braços
    com, sem = (sd._verificar(replace(n, afastada=a), 0.0125, 0.010)[st.CHAPA] for a in (0.025, 0.0))
    assert com.aproveitamento / sem.aproveitamento == pytest.approx(235 / 210, rel=1e-6)
    r = _resultado(p, e)
    assert sorted({round(q.detalhe.chapa.altura, 6) for q in r.suportes}) == [0.180, 0.205]
    i = sp.importar(e, r)
    assert not i.fora
    h.executar(i.diferenca)
    assert sp.importar(e, _resultado(p, e)).diferenca is None


def test_montante_desenhado_a_mao_fica_mais_longe():
    """W 200 × 35,9 (h = 201) no eixo da parede em vez de alinhado com a face dos pilares: 123 − 100,5 = 22,5 mm a mais que a folga."""
    p, e = galpao()
    m = next(b for b in e.barras_metalicas if b.funcao == bm.MONTANTE)
    for c in e.conjuntos_metalicos:
        c.barras = {k: i for k, i in c.barras.items() if i != m.id}
    for campo, valor in bm.POSICAO.items():
        setattr(m, campo, valor)
    _v, nos = _nos(p, e)
    assert {round(n.afastada, 6) for n in nos if n.apoio == m.id} == {0.0225}


def test_do_calculo_ao_3d_e_de_novo():
    """Os grupos saem separados: a parede de pilares de lado não usa a mesa, e a de frente usa. A importação leva os mesmos números para as peças."""
    p, e = galpao()
    h, r = cm.Historico(p), _resultado(p, e)
    s = [q for q in r.suportes if q.tipo == lgm.SUPORTE_DA_LONGARINA]
    assert sum(q.quantos for q in s) == 21 and all(q.ok for q in s)
    de_lado = {q.nome.endswith("pilares de lado") for q in s if "FE1" in q.nome} | {not q.nome.endswith("pilares de lado") for q in s if "FE2" in q.nome}
    assert de_lado == {True}
    for q in s:
        nomes = {x.nome for x in q.verificacoes}
        assert (st.ENTRE_AS_MESAS in nomes) == ("FE1" in q.nome) and ("Flexão da mesa sob o suporte" in nomes) == ("FE2" in q.nome)
        assert not any(re.search("terça|viga", t.lower()) for t in (*q.avisos, *nomes))
    i = sp.importar(e, r)
    assert "de terça e longarina" in i.diferenca.descricao
    h.executar(i.diferenca)
    minhas = {x.pecas[0]: x for x in e.ligacoes_metalicas if x.tipo == lgm.SUPORTE_DA_LONGARINA}
    assert sum(x.tipo == lgm.SUPORTE_DA_LONGARINA for x in e.ligacoes_metalicas) == 21
    for q in s:
        for apoio, _t in q.detalhe.lugares:
            assert _de(e, minhas[apoio], "CH").espessura == pytest.approx(1000 * q.detalhe.chapa.espessura)
    for x in minhas.values():
        t = [q for q in pa.prismas(e, {x.pecas[0], x.pecas[1]})]
        assert pa.folga(*([q for q in t if q.id == k] for k in x.pecas[:2])) == pytest.approx(0.010, abs=5e-4)
    i = sp.importar(e, _resultado(p, e))                          # a folga já está na posição, e a conta não muda
    assert i.diferenca is None


def test_pilar_sem_perfil_e_longarina_no_eixo_saem_com_o_motivo():
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, encosto=cj.NO_EIXO)
    s = [q for q in _resultado(p, e).suportes if q.tipo == lgm.SUPORTE_DA_LONGARINA]
    assert s and not any(q.ok for q in s) and all("por fora dos pilares" in q.motivo for q in s)


# --- a tela -----------------------------------------------------------------------------------------------------------
def test_macro_pelo_painel(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = _galpao()
    _por(p.edificios[0], cj.FECHAMENTO, **LATERAL)
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    v = j.abrir_vista_de_trabalho()
    v.usar(lgm.SUPORTE_DA_LONGARINA)
    v._pecas_da_ligacao([b.id for b in _longarinas(e)], False)
    campos = v.painel_ligacao.campos
    assert "no_transpasse" not in campos and campos["largura"].editor.placeholderText().startswith("auto")
    v.aplicar_ligacao()
    assert len(e.ligacoes_metalicas) == 12 and {x.tipo for x in e.ligacoes_metalicas} == {lgm.SUPORTE_DA_LONGARINA}
    assert _das(e, e.conjuntos_metalicos[0])["L1.1"].desloc_lateral == pytest.approx(-0.138)
