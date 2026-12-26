"""MET.20p: a placa de base e os chumbadores no detalhe da viga alavanca (D-3556). Medidas contadas à mão; pilares HP 250 × 62,0 (d 246, bf 256) do galpão, P1 em
(0; 0) e P2 em (6; 0), com a alma em y; chapa de 400 × 440 com os furos a 60 mm da borda. VA1 de 60 × 90 entre a S1 de divisa e a S2 de 2,00 × 2,40."""
import copy
import dataclasses
import json
import math

import pytest

from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import alavanca_desenho as avd
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import do_modelo as dm
from estructo.colisao import barra3d as b3
from estructo.colisao import chumbadores as ch
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import sapatas as sm
from tests.test_macros_de_ligacao_met28 import fazer, galpao
from tests.test_placa_na_prancha_met20l import PLACA, _linhas, _textos


def obra(b=0.60, h=0.90, placas=True):
    g = galpao()
    f = g.e.pavimentos[0]
    p1, p2 = g.e.pilares[:2]
    s1 = sm.sapata_sob_pilares(g.e, f.id, [p1.id], "Divisa", dimensoes=(1.6, 2.6), lado_divisa="Esquerda", altura=0.6, altura_borda=0.6, nome="S1")
    s2 = sm.sapata_sob_pilares(g.e, f.id, [p2.id], "Isolada", dimensoes=(2.0, 2.4), altura=0.6, altura_borda=0.6, nome="S2")
    f.sapatas = [s1, s2]
    f.vigas_alavanca = [sm.viga_alavanca_entre(g.e, f, s1.id, s2.id, b=b, h=h)]
    if placas:
        for q in (p1, p2):
            fazer(g, lgm.BASE, q, **{**PLACA, "chumbador": ps.COM_PLACA})
    return g


def dados(g):
    f, d0 = g.e.pavimentos[0], av.dados_iniciais()
    return dm.dados_da_viga_alavanca(g.e, f, f.vigas_alavanca[0], d0, av.sapata2_inicial(d0))


@pytest.fixture(scope="module")
def g():
    return obra()


def _dos_chumbadores(d, p):
    [q] = d.do_pilar(p)[1]
    return sorted({round(x, 4) for x, _y in q.chumbadores}), sorted({round(y, 4) for _x, y in q.chumbadores})


def test_as_placas_nos_eixos_da_viga(g):
    """A divisa fica na face do P1: bf/2 = 128 mm atrás do eixo dele. Os furos, a ±140 mm do eixo na direção das mesas (a da viga) e ±160 na da alma. O P2 está
    6,00 m adiante, e a viga vai até a borda da S2, 1,00 m além do eixo."""
    d, d2 = dados(g)
    assert (d.f, d.z) == pytest.approx((0.0, 6.0)) and d.x_p1 == pytest.approx(0.128)
    assert _dos_chumbadores(d, d.p1) == (pytest.approx([-0.012, 0.268]), pytest.approx([-0.16, 0.16]))
    assert _dos_chumbadores(d, d.p2) == (pytest.approx([5.988, 6.268]), pytest.approx([-0.16, 0.16]))
    xs = [x for c in d.do_pilar(d.p1)[0] for x, _y in c]
    assert (min(xs), max(xs)) == pytest.approx((0.0, 0.256))
    assert d.xend == pytest.approx(0.128 + 6.0 + 1.0) and not d2.placas and d2.perfis


def test_ida_e_volta_no_documento(g):
    d, _d2 = dados(g)
    assert av.de_dict(av.para_dict(d)) == d and not avd.validar_aplicacao(avd.novo(*dados(g)).aplicacao)
    outro = dataclasses.replace(d, perfis={}, placas={}, alem=0.0)
    assert outro.com_os_metalicos(d) == d and outro.com_os_metalicos(None) == outro
    with pytest.raises(ValueError, match="só do P1 e do P2"):
        av.para_dict(dataclasses.replace(d, perfis={"P9": []}))


def test_o_detalhe_mostra_as_duas_placas(g):
    com, sem = _textos(avd.novo(*dados(g))), _textos(avd.novo(*dados(obra(placas=False))))
    assert com.count("PLACA 440 × 400 × 25 mm") == com.count('4 CHUMB. ø1", EMBUT. 460 mm') and com.count("PLACA 440 × 400 × 25 mm") in (1, 2)
    assert not [x for x in sem if "PLACA" in x or "CHUMB" in x] and not [x for x in com + sem if "rranque" in x.lower()]
    circulos = [o for o in avd.novo(*dados(g)).objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo" and abs(o.primitiva.raio - 0.0127) < 1e-6]
    assert len(circulos) == 8, "na planta, quatro de cada pilar"


def test_pilar_de_concreto_nao_muda(g):
    """O mesmo detalhe sem os perfis: a placa que sobrar nos dados não muda uma linha."""
    d, d2 = dados(g)
    puro, d2 = dataclasses.replace(d, perfis={}, placas={}, alem=0.0), dataclasses.replace(d2, perfis={})
    assert _linhas(avd.novo(puro, d2)) == _linhas(avd.novo(dataclasses.replace(puro, placas=d.placas), d2))
    assert "Arranques dos pilares" in " ".join(_textos(avd.novo(puro, d2)))
    assert set(av.para_dict(puro)).isdisjoint({"perfis", "placas", "alem"})


def test_a_placa_que_passa_da_viga_e_o_chumbador_na_armadura(g):
    """No P1 a chapa começa 200 − 128 = 72 mm antes da divisa: passa do concreto. No P2 cabe na viga de 60 cm, e não na de 40 (chapa de 44)."""
    um, dois = ch.na_viga_alavanca(*dados(g))
    assert um.fora and not dois.fora and "ATENÇÃO: PLACA PASSA DA VIGA" in um.na_prancha
    assert ch.na_viga_alavanca(*dados(obra(b=0.40)))[1].fora
    # sapatas da altura da viga: o topo é um só, e a placa do P2 cabe na S2
    assert not ch.na_viga_alavanca(*dados(obra(b=0.40, h=0.60)))[1].fora


def test_o_chumbador_contra_a_barra_da_viga_a_mao(g):
    """Chumbador de raio 12,7 mm em y = 160 mm, da ponta a 440 mm do fundo da viga até o topo: a barra de 16 com as nervuras (9,2 mm) precisa de 21,9 mm."""
    d, _d2 = dados(g)
    placa = d.do_pilar(d.p2)[1][0]
    barra = lambda y, z: b3.Barra3D("N7#1", ((0.0, y, z), (7.0, y, z)), bitola=16.0, marca=7)  # noqa: E731
    limite = 12.7 + 1.15 * 8.0
    r = ch.conferir([barra(0.160 + 0.010, 0.85)], placa, d.hv, d.cobrimento)
    assert r.marcas == (7,) and r.falta == pytest.approx(limite - 10.0)
    assert not ch.conferir([barra(0.160 + 0.023, 0.85)], placa, d.hv, d.cobrimento)
    assert not ch.conferir([barra(0.160, 0.90 - 0.46 - 0.010)], placa, d.hv, d.cobrimento), "embaixo da ponta"


def test_a_central_avisa(g):
    from estructo.aplicacoes import detalhar
    e = copy.deepcopy(g.e)
    docs, _av = detalhar._sapatas(g.projeto, e)
    doc = next(q for q in docs if q.aplicacao.get("tipo") == "alavanca")
    e.documentos = [doc]
    avisos = ch.avisos_da_central(g.projeto, e)
    assert any("passa do topo da viga alavanca" in a.mensagem for a in avisos) and {a.codigo for a in avisos} == {ch.CODIGO}
    assert {a.elemento_id for a in avisos} == {e.pavimentos[0].vigas_alavanca[0].id}


def test_o_concreto_da_base_e_o_da_viga():
    """Viga de 90 cm sobre sapatas de 60: a base do P2 tem 30 cm para cada lado da viga, 1,00 m até a borda da S2 e 90 cm de altura. Na direção da divisa, a face
    está a 6,128 m, mais longe que os 5 m que contam. Com a viga da altura da sapata, vale o topo da sapata."""
    g = obra(placas=False)
    p2 = g.e.pilares[1]
    c, motivo = cb.sob_o_pe(g.e, p2.id, (6.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert not motivo and c.margens == (1000.0, 5000.0, 300.0, 300.0) and c.altura == 900.0 and c.nomes == ("VA1",)
    c, _m = cb.sob_o_pe(g.e, g.e.pilares[0].id, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert c.margens == (5000.0, 128.0, 300.0, 300.0)
    g = obra(h=0.60, placas=False)
    c, _m = cb.sob_o_pe(g.e, g.e.pilares[1].id, (6.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert c.margens == (1000.0, 1000.0, 1200.0, 1200.0) and c.altura == 600.0 and c.nomes == ("S2",)


@pytest.mark.parametrize("graus", [0.0, 15.0, 30.0])
def test_viga_inclinada_nao_conta_concreto_alem_da_divisa(graus):
    """O P2 fora do alinhamento: a divisa continua a 128 mm do eixo do P1, e nenhum ponto do topo da viga passa dela nem da borda de fora da S2 (1,00 m do eixo)."""
    g = obra(placas=False)
    f = g.e.pavimentos[0]
    s2, dy = f.sapatas[1], 6.0 * math.tan(math.radians(graus))
    g.e.pilares[1].y += dy
    s2.origem = (s2.origem[0], s2.origem[1] + dy)
    va = f.vigas_alavanca[0]
    (_ax, ay), (bx, by) = sm.eixo_da_viga_alavanca(g.e, f, va)
    assert math.degrees(math.atan2(by - ay, bx)) == pytest.approx(graus, abs=0.01)
    topo = cb._topo_da_viga(g.e, f, va, f.sapatas[0])
    assert min(x for x, _y in topo) == pytest.approx(-0.128) and max(x for x, _y in topo) == pytest.approx(7.0)
    c, _m = cb.sob_o_pe(g.e, g.e.pilares[0].id, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert c.margens[1] <= 128.0 and max(c.margens[2:]) <= 300.0 / math.cos(math.radians(graus)) + 1


def test_equilibrio_lancado_no_pilar_vale_como_na_sapata_dele():
    g = obra(placas=False)
    f = g.e.pavimentos[0]
    p2 = g.e.pilares[1]
    na_sapata = cb.sob_o_pe(g.e, p2.id, (6.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    f.vigas_alavanca[0].equilibrio = p2.id
    assert cb.sob_o_pe(g.e, p2.id, (6.0, 0.0, 0.0), (1.0, 0.0, 0.0)) == na_sapata and na_sapata[0].altura == 900.0
    d, d2 = dados(g)
    assert d2 is None and d.xend == pytest.approx(7.128)


def test_a_placa_sai_so_no_detalhe_da_viga():
    """Com a viga por cima, a sapata do P2 detalhada à parte não leva a placa; com a viga da altura dela, leva."""
    from estructo.aplicacoes import sapata as sa
    for h, tem in ((0.90, False), (0.60, True)):
        g = obra(h=h)
        f = g.e.pavimentos[0]
        assert bool(dm.dados_da_sapata(g.e, f.id, f.sapatas[1], sa.dados_iniciais()).placas) is tem


def test_o_fck_e_o_menor():
    """O detalhe da viga tem o fck da sapata de divisa."""
    g = obra(placas=False)
    s1, s2 = g.e.pavimentos[0].sapatas
    lido = lambda: cb.sob_o_pe(g.e, g.e.pilares[1].id, (6.0, 0.0, 0.0), (1.0, 0.0, 0.0))[0].fck  # noqa: E731
    s1.fck, s2.fck = 25.0, 40.0
    assert lido() == 25.0
    s1.fck, s2.fck = 40.0, 25.0
    assert lido() == 25.0


def test_o_documento_reaberto_e_igual(g):
    """O que volta do arquivo é o mesmo que `para_dict` escreve: a janela não refaz o desenho sem mudança."""
    escrito = av.para_dict(dados(g)[0])
    assert json.loads(json.dumps(escrito)) == escrito
