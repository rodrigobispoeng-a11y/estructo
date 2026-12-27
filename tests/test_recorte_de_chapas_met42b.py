"""MET.42b: recorte de chapas e o lado em bisel no encontro. Oráculos: áreas e distâncias tiradas à mão, em cada teste."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.aco import cnc_pecas as cnc
from estructo.aco import conjuntos_soldados as cs
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import recorte_de_chapas as rc
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo.barras_metalicas import BarraMetalica

DEITADA = {"origem": (30.0, 5.0, 10.0), "u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}

FAZER: list = []


@pytest.fixture
def e(g):  # noqa: F811
    FAZER[:] = [g.h.executar]
    return g.e


def _chapa(e, nome: str, lx: float, ly: float, t: float = 10.0, **k) -> ps.ChapaMetalica:
    c = ps.ChapaMetalica(nome, espessura=t, contorno=[(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)], **{**DEITADA, **k})
    e.chapas_metalicas.append(c)
    return c


def _barra(e, nome: str, perfil: str, a, b, **k):
    x = BarraMetalica(nome=nome, perfil=perfil, inicio=a, fim=b, **k)
    e.barras_metalicas.append(x)
    return x


def _depois(e, dif, ident):
    FAZER[0](dif)
    assert not [x for c in e.chapas_metalicas for x in ps._erros_da_chapa(c)]          # noqa: SLF001
    return next(c for c in e.chapas_metalicas if c.id == ident)


# --- recorte por forma --------------------------------------------------------------------------------------------------
def test_recorte_no_canto_muda_o_contorno(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    d = _depois(e, rc.recortar(e, c.id, rc.retangulo(0.0, 0.0, 0.2, 0.1)), c.id)            # só um quarto do retângulo está na chapa
    assert d.area == pytest.approx(0.24 - 0.1 * 0.05) and len(d.contorno) == 6 and not d.aberturas


def test_o_canto_do_recorte_sai_redondo(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    d = _depois(e, rc.recortar(e, c.id, rc.retangulo(0.0, 0.0, 0.2, 0.1), 0.02), c.id)
    # três cantos do retângulo caem fora ou na borda: só o de dentro se arredonda
    # o raio tira menos o que falta ao quarto de círculo, (1 − π/4)·r²; em cordas de 10°, um nada mais
    assert d.area == pytest.approx(0.24 - 0.005 + (1 - math.pi / 4) * 0.02 ** 2, abs=2e-6)


def test_a_abertura_no_meio_vai_ao_corpo_ao_peso_ao_corte_e_ao_arquivo(e):
    c = _chapa(e, "C1", 0.6, 0.4, furos=[(0.05, 0.05, 21.0)])
    d = _depois(e, rc.recortar(e, c.id, rc.retangulo(0.3, 0.2, 0.2, 0.1)), c.id)
    assert len(d.contorno) == 4 and len(d.aberturas) == 1 and d.area == pytest.approx(0.22)
    [s] = pa.solidos_da_chapa(e, d)
    assert s.volume == pytest.approx((0.22 - math.pi * 0.0105 ** 2) * 0.01, rel=1e-3)
    x = cs.chapa_exata(e, d)
    assert x.area == pytest.approx(220000 - math.pi * 10.5 ** 2) and len(x.vazios) == len(x.aberturas) == 1
    assert Polygon(x.vazios[0]).area == pytest.approx(20000)
    p, _avisos = cnc.da_chapa("CH1", x)
    assert sum(k.bloco == cnc.INTERNO for k in p.contornos) == 1
    # vai e volta do arquivo, e a chave da peça muda
    volta = ps.construir_chapa(json.loads(json.dumps({k: v for k, v in d.__dict__.items()})), lambda t, dados, _n: t(**dados))
    assert volta == d
    assert x != cs.chapa_exata(e, _chapa(e, "C2", 0.6, 0.4, furos=[(0.05, 0.05, 21.0)]))


def test_a_abertura_conta_no_contato_e_no_parafuso(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    d = _depois(e, rc.recortar(e, c.id, rc.retangulo(0.3, 0.2, 0.2, 0.1)), c.id)
    w = pa.da_chapa(d)
    assert not w.trechos(d.ponto(0.3, 0.2), d.normal) and w.trechos(d.ponto(0.1, 0.2), d.normal)


def test_chapas_iguais_viradas_com_abertura_dao_a_mesma_peca(e):
    a = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.2, 0.1, 0.1, 0.05)])
    b = _chapa(e, "C2", 0.6, 0.4, origem=(40.0, 5.0, 10.0), aberturas=[rc.retangulo(0.4, 0.1, 0.1, 0.05)])           # a outra, no espelho
    assert cs.chapa_exata(e, a) == cs.chapa_exata(e, b)


def test_o_recorte_que_nao_da(e):
    c = _chapa(e, "C1", 0.6, 0.4, furos=[(0.05, 0.05, 21.0), (0.3, 0.2, 21.0)])
    for forma, motivo in ((rc.retangulo(0.3, 0.2, 0.1, 0.6), "parte C1 em 2"), (rc.retangulo(0.06, 0.05, 0.02, 0.02), "furo"),
                          (rc.retangulo(2.0, 0.0, 0.1, 0.1), "não pega"), (rc.retangulo(0.3, 0.2, 1.0, 1.0), "inteira")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            rc.recortar(e, c.id, forma)
    d = _depois(e, rc.recortar(e, c.id, rc.circulo(0.3, 0.2, 0.1)), c.id)                    # o furo que está dentro some com o recorte
    assert d.furos == [(0.05, 0.05, 21.0)] and d.area == pytest.approx(0.24 - math.pi * 0.05 ** 2, rel=1e-3)


def test_o_recorte_guarda_o_chanfro_dos_outros_lados_e_aceita_a_chapa_dobrada(e):
    c = _chapa(e, "C1", 0.6, 0.4, bordas=[(1, 45.0, 2.0, ps.CHANFRO_NA_FRENTE)])
    d = _depois(e, rc.recortar(e, c.id, rc.retangulo(0.0, 0.0, 0.2, 0.1)), c.id)
    [(k, *_r)] = d.bordas
    assert {d.contorno[k][0], d.contorno[(k + 1) % 6][0]} == {0.6}
    b = _chapa(e, "C2", 0.6, 0.4, dobras=[(0.3, 0.0, 0.3, 0.4, 90.0, 15.0)])
    x = _depois(e, rc.recortar(e, b.id, rc.retangulo(0.1, 0.2, 0.05, 0.05)), b.id)
    assert len(x.aberturas) == 1 and pa.solidos_da_chapa(e, x)[0].volume == pytest.approx((0.24 - 0.0025) * 0.01, rel=2e-3)
    with pytest.raises(cm.ComandoRecusado, match="dobra"):
        rc.recortar(e, b.id, rc.retangulo(0.3, 0.2, 0.05, 0.05))


def test_dividir_juntar_e_fechar_com_abertura(e):
    c = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.15, 0.2, 0.1, 0.1), rc.retangulo(0.45, 0.2, 0.1, 0.1)])
    FAZER[0](tc.dividir(e, [c.id], lambda _c: ((0.3, 0.0), (0.3, 1.0))))
    a, b = e.chapas_metalicas
    assert [len(x.aberturas) for x in (a, b)] == [1, 1] and a.area == pytest.approx(0.11)
    FAZER[0](tc.juntar(e, [a.id, b.id]))
    [a] = e.chapas_metalicas
    assert len(a.aberturas) == 2 and a.area == pytest.approx(0.22)
    a = _depois(e, tc.tirar_furos(e, [a.id], {a.id: [(0.45, 0.2)]}), a.id)
    assert len(a.aberturas) == 1 and Polygon(a.aberturas[0]).centroid.x == pytest.approx(0.15)
    # a linha que passa pela abertura deixa um rasgo em cada parte
    FAZER[0](tc.dividir(e, [a.id], lambda _c: ((0.0, 0.2), (1.0, 0.2))))
    assert all(not x.aberturas and x.area == pytest.approx(0.115) for x in e.chapas_metalicas)


# --- em volta de outra peça ---------------------------------------------------------------------------------------------
def test_em_volta_do_perfil_que_passa_a_prumo(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    p = _barra(e, "P9", "W 200 × 26,6", (30.3, 5.2, 9.0), (30.3, 5.2, 11.0))
    q = pf.perfil(p.perfil)
    area = Polygon([(1000 * u, 1000 * v) for u, v in pf.contorno(q)]).area
    d = _depois(e, rc.recortar_em_volta(e, c.id, [p.id]), c.id)
    assert len(d.aberturas) == 1 and Polygon(d.aberturas[0]).area * 1e6 == pytest.approx(area, rel=2e-3)       # a seção, com as curvas
    assert pa.folga([pa.da_chapa(d)], pa.prismas(e, {p.id})) <= pa.PASSO          # encostada, na precisão dos pontos em que se mede


def test_em_volta_com_folga_em_retangulo_e_na_borda(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    p = _barra(e, "P9", "W 200 × 26,6", (30.3, 5.0, 9.0), (30.3, 5.0, 11.0))                 # no meio do lado de baixo
    q = pf.perfil(p.perfil)
    d = _depois(e, rc.recortar_em_volta(e, c.id, [p.id], 0.010, rc.RETANGULAR), c.id)
    tirado = (0.24 - d.area) * 1e6
    assert not d.aberturas and tirado == pytest.approx((q.b + 20) * (q.h + 20) / 2, rel=2e-3)


def test_a_peca_inclinada_ocupa_mais_que_a_secao(e):
    c = _chapa(e, "C1", 1.0, 0.6, t=20.0)
    # um redondo de d a 45° em x: na espessura t, a elipse d/cos45 anda t·tan45. Área = π/4·d²·√2 + d·t
    p = _barra(e, "B9", next(n for n, x in pf.catalogo().items() if x.forma == "TC" and x.h > 100), (30.0, 5.3, 9.5), (31.0, 5.3, 10.5))
    h = pf.perfil(p.perfil).h / 1000
    f = rc.silhueta(e, c, p.id)
    assert f.area == pytest.approx(math.pi / 4 * h * h * math.sqrt(2) + h * 0.02, rel=5e-3) and not f.interiors


def test_a_peca_deitada_na_chapa_e_a_que_nao_passa(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    longe = _barra(e, "B1", "W 200 × 26,6", (33.0, 5.2, 9.0), (33.0, 5.2, 11.0))
    ponta = _barra(e, "B2", "W 200 × 26,6", (30.3, 5.2, 10.2), (30.3, 5.2, 11.0))             # acaba acima da chapa
    for b in (longe, ponta):
        with pytest.raises(cm.ComandoRecusado, match=f"{b.nome} não passa"):
            rc.recortar_em_volta(e, c.id, [b.id])
    outra = _chapa(e, "C2", 0.3, 0.2, t=12.0, origem=(30.5, 5.1, 9.9), u=(0.0, 0.0, 1.0), v=(0.0, 1.0, 0.0))        # em pé, de y = 5,1 a 5,3
    d = _depois(e, rc.recortar_em_volta(e, c.id, [outra.id], 0.001), c.id)
    assert Polygon(d.aberturas[0]).area * 1e6 == pytest.approx(14 * 202, abs=0.1)


# --- o encontro ---------------------------------------------------------------------------------------------------------
def _pontas(c):
    """Os quatro vértices do lado x máximo local, de trás e da frente, no espaço."""
    return [np.array(c.ponto(x, y, z)) for z, f in zip(c.faixa, c.nas_faces) for x, y in f]


def _inclinada(e, graus: float, t: float = 20.0, L: float = 0.5):
    """Uma chapa que sobe a `graus` da horizontal, de x = 30 em diante."""
    a = math.radians(graus)
    return _chapa(e, "C1", L, 0.3, t=t, u=(math.cos(a), 0.0, math.sin(a)), v=(0.0, 1.0, 0.0))


def test_em_bisel_rente_a_chapa_em_pe(e):
    c = _inclinada(e, 30.0)
    alvo = _chapa(e, "C2", 2.0, 1.0, t=16.0, origem=(30.6, 4.5, 9.0), u=(0.0, 0.0, 1.0), v=(0.0, 1.0, 0.0))        # a face de cá em x = 30,592
    d = _depois(e, rc.encontrar(e, c.id, alvo.id), c.id)
    [(k, graus)] = d.biseis
    assert k == 1 and abs(graus) == pytest.approx(30.0)
    # as duas arestas do lado, na frente e atrás, ficam na face da outra
    assert sorted(p[0] for p in _pontas(d))[-4:] == pytest.approx([30.592] * 4)
    assert max(x for x, _y in d.contorno) == pytest.approx(0.592 / math.cos(math.radians(30.0)))
    assert not [x for c in e.chapas_metalicas for x in ps._erros_da_chapa(c)]          # noqa: SLF001


@pytest.mark.parametrize("folga", [0.0, 0.003])
def test_no_esquadro_a_quina_encosta(e, folga):
    c = _inclinada(e, 30.0)
    alvo = _chapa(e, "C2", 2.0, 1.0, t=16.0, origem=(30.6, 4.5, 9.0), u=(0.0, 0.0, 1.0), v=(0.0, 1.0, 0.0))
    d = _depois(e, rc.encontrar(e, c.id, alvo.id, rc.NO_ESQUADRO, folga=folga), c.id)
    assert not d.biseis and max(p[0] for p in _pontas(d)) == pytest.approx(30.592 - folga)


def test_no_encontro_reto_nao_ha_bisel(e):
    c = _inclinada(e, 0.0)
    p = _barra(e, "P9", "W 200 × 26,6", (30.7, 5.15, 9.0), (30.7, 5.15, 11.0))
    d = _depois(e, rc.encontrar(e, c.id, p.id, lado=1), c.id)
    assert not d.biseis and pa.folga([pa.da_chapa(d)], pa.prismas(e, {p.id})) == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("graus,ta,tb", [(90.0, 20.0, 20.0), (60.0, 20.0, 20.0), (90.0, 20.0, 16.0), (120.0, 16.0, 16.0)])
def test_meia_esquadria(e, graus, ta, tb):
    """A deitada acaba e a outra sai dali, virando `graus`. A quina de fora e a de dentro são os encontros das faces, tirados à mão com as retas."""
    c = _chapa(e, "C1", 0.5, 0.3, t=ta)
    a = math.radians(graus)
    d = _chapa(e, "C2", 0.4, 0.3, t=tb, origem=(30.5, 5.0, 10.0), u=(math.cos(a), 0.0, math.sin(a)))
    FAZER[0](rc.encontrar(e, c.id, d.id, rc.MEIA_ESQUADRIA))
    assert not [x for c in e.chapas_metalicas for x in ps._erros_da_chapa(c)]          # noqa: SLF001
    c, d = e.chapas_metalicas
    # a face de dentro de C1 é z = +ta/2; a de dentro de C2, à esquerda da reta que sai de (0,5; 0) no ângulo a
    ta, tb = ta / 2000, tb / 2000
    quinas = [(30.5 + (s * ta * math.cos(a) - s * tb) / math.sin(a), 10.0 + s * ta) for s in (1.0, -1.0)]
    for x in (c, d):
        assert len(x.biseis) == 1
        pontos = [(p[0], p[2]) for p in _pontas(x)]
        for q in quinas:
            assert min(math.dist(p, q) for p in pontos) < 1e-6
    if ta == tb:
        assert abs(c.biseis[0][1]) == pytest.approx(graus / 2) == pytest.approx(abs(d.biseis[0][1]))


def test_o_encontro_que_nao_da(e):
    c, p = _chapa(e, "C1", 0.5, 0.3), _barra(e, "P9", "W 200 × 26,6", (30.7, 5.15, 9.0), (30.7, 5.15, 11.0))
    paralela = _chapa(e, "C2", 0.5, 0.3, origem=(30.0, 5.0, 11.0))
    fina = _chapa(e, "C4", 0.5, 0.3, t=4.0, origem=(30.5, 5.0, 10.0), u=(0.0, 0.0, 1.0))
    dobrada = _chapa(e, "C3", 0.6, 0.4, origem=(34.0, 5.0, 11.0), dobras=[(0.3, 0.0, 0.3, 0.4, 90.0, 15.0)])
    for args, motivo in (((c.id, p.id, rc.MEIA_ESQUADRIA), "entre duas chapas"), ((c.id, fina.id, rc.MEIA_ESQUADRIA), "bisel passaria de 60"), ((c.id, paralela.id, rc.MEIA_ESQUADRIA), "paralelas"), ((c.id, c.id), "diferentes"),
                         ((dobrada.id, p.id), "dobrada"), ((c.id, paralela.id), "não encontra"), ((c.id, p.id, "Outro"), "use")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            rc.encontrar(e, *args)


def test_dividir_leva_o_bisel_ao_lado_certo(e):
    c = _chapa(e, "C1", 0.6, 0.4, biseis=[(1, 30.0)])
    FAZER[0](tc.dividir(e, [c.id], lambda _c: ((0.4, 0.0), (0.4, 1.0))))
    maior, menor = e.chapas_metalicas
    assert not maior.biseis and [b[1] for b in menor.biseis] == [30.0]


def test_na_ficha_a_abertura_tem_cotas_e_chamada(e):
    from test_furos_e_dobras_as7b import textos_da_ficha
    c = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.3, 0.2, 0.2, 0.1), rc.circulo(0.1, 0.1, 0.08)])
    t = textos_da_ficha(e, c.id)
    assert any("ABERTURA 200 × 100" in x for x in t) and any("ABERTURA ø80" in x for x in t)
    assert {"200", "400"} <= set(t)                       # as cotas acumuladas dos dois lados do retângulo; o centro do círculo
    assert "100" in t


def test_pela_ia(e):
    from estructo.aplicacao import catalogo as cat
    c = _chapa(e, "C1", 0.6, 0.4)
    p = _barra(e, "P9", "W 200 × 26,6", (30.7, 5.2, 9.0), (30.7, 5.2, 11.0))
    with pytest.raises(cm.ComandoRecusado, match="contorno do recorte ou o centro"):
        cat.recortar_chapa(e, c.id)
    c = _depois(e, cat.recortar_chapa(e, c.id, centro=[0.3, 0.2], diametro=100.0), c.id)
    c = _depois(e, cat.recortar_chapa(e, c.id, contorno=[[0.0, 0.0], [0.1, 0.0], [0.1, 0.1], [0.0, 0.1]], raio=10.0), c.id)
    assert len(c.aberturas) == 1 and c.area == pytest.approx(0.24 - math.pi * 0.05 ** 2 - 0.01, abs=1e-4)
    c = _depois(e, cat.levar_chapa_ao_encontro(e, c.id, p.id, folga=3.0), c.id)
    assert max(x for x, _y in c.contorno) > 0.6
    outra = _chapa(e, "C2", 0.3, 0.3, origem=(30.55, 5.05, 10.5))
    assert len(_depois(e, cat.recortar_chapa_em_volta(e, outra.id, [p.id], folga=2.0, forma="Retangular"), outra.id).contorno) >= 4


def test_bisel_com_abertura_no_corpo_e_no_arquivo(e):
    """Os dois juntos: o volume é (0,6 · 0,4 − 0,02) · t, porque o bisel tira de uma face o que dá à outra; o arquivo leva a janela."""
    c = _chapa(e, "C1", 0.6, 0.4, t=20.0, biseis=[(1, 30.0)], aberturas=[rc.retangulo(0.3, 0.2, 0.2, 0.1)])
    assert not list(ps._erros_da_chapa(c))          # noqa: SLF001
    assert pa.solidos_da_chapa(e, c)[0].volume == pytest.approx(0.22 * 0.02)
    x = cs.chapa_exata(e, c)
    de_fora = 0.4 * 0.01 * math.tan(math.radians(30.0))
    assert x.peso == pytest.approx((0.22 * 0.02) * 7850, rel=1e-3) and x.area == pytest.approx((0.22 + de_fora) * 1e6, rel=1e-4)
    parte = cs.detalhada(cs._da_chapa(e, c), "CH1")          # noqa: SLF001
    p, _avisos = cnc.da_chapa("CH1", x, parte)
    assert sum(k.bloco == cnc.INTERNO for k in p.contornos) == 1
    c.aberturas = [rc.retangulo(0.55, 0.2, 0.095, 0.1)]                                    # a 2,5 mm do lado, e o bisel recua 5,8
    assert any("abertura" in texto for _campo, texto in ps._erros_da_chapa(c))          # noqa: SLF001


def test_a_cota_vai_ao_vertice_do_canto_redondo(e):
    from test_furos_e_dobras_as7b import textos_da_ficha

    from estructo.aplicacoes.metalica_conjuntos import _sem_arcos
    c = _depois(e, rc.recortar(e, _chapa(e, "C1", 0.6, 0.4).id, rc.retangulo(0.25, 0.0, 0.3, 0.24), 0.02), e.chapas_metalicas[-1].id)
    cantos, arcos = _sem_arcos([(1000 * x, 1000 * y) for x, y in c.contorno])
    assert sorted((round(x, 3), round(y, 3)) for x, y in cantos) == [(0, 0), (0, 400), (100, 0), (100, 120), (400, 0), (400, 120), (600, 0), (600, 400)]
    assert [r for r, _p in arcos] == [20.0, 20.0]
    t = textos_da_ficha(e, c.id)
    assert any("2 × R20" in x for x in t) and not {"2", "3", "4"} & set(t)
    quadrado = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    assert _sem_arcos(quadrado) == (quadrado, [])


# --- o que a revisão achou ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raio,cabe", [(0.004, True), (0.006, True), (0.0075, False)])
def test_o_raio_nao_come_o_braco_estreito(e, raio, cabe):
    """O T de 100 × 30 (a mesa) e 12 × 100 (a alma): a alma tem 6 mm de meia largura."""
    c = _chapa(e, "C1", 0.6, 0.4)
    forma = [(0.2, 0.2), (0.3, 0.2), (0.3, 0.23), (0.256, 0.23), (0.256, 0.33), (0.244, 0.33), (0.244, 0.23), (0.2, 0.23)]
    if not cabe:
        with pytest.raises(cm.ComandoRecusado, match="raio não cabe"):
            rc.recortar(e, c.id, forma, raio)
        return
    d = _depois(e, rc.recortar(e, c.id, forma, raio), c.id)
    # seis cantos salientes: os quatro da mesa e os dois do pé da alma
    assert 0.24 - d.area == pytest.approx(0.003 + 0.0012 - 6 * (1 - math.pi / 4) * raio ** 2, abs=2e-6) and len(d.aberturas) == 1


def test_em_volta_da_cantoneira_dupla_com_raio(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    p = _barra(e, "B9", next(n for n, x in pf.catalogo().items() if x.forma == "2L" and x.h > 60), (30.3, 5.2, 9.0), (30.3, 5.2, 11.0))
    d = _depois(e, rc.recortar_em_volta(e, c.id, [p.id], 0.002, raio=0.002), c.id)
    assert len(d.aberturas) in (1, 2)
    for w in pa.prismas(e, {p.id}):                       # nada da cantoneira fica dentro da chapa
        for s in w.secao:
            q = w.origem + w.R @ np.array([1.0, *s])
            assert not pa.da_chapa(d).poligono.buffer(-1e-6).contains(Point(q[0] - 30.0, q[1] - 5.0))


@pytest.mark.parametrize("biseis", [[], [(1, 30.0)]])
def test_a_abertura_no_prisma_com_e_sem_bisel(e, biseis):
    c = _chapa(e, "C1", 0.6, 0.4, t=20.0, biseis=biseis, aberturas=[rc.retangulo(0.3, 0.2, 0.2, 0.1)])
    w = pa.da_chapa(c)
    assert w.trechos(c.ponto(0.3, 0.2), c.normal) == [] and w.trechos(c.ponto(0.1, 0.2), c.normal) == [pytest.approx((-0.01, 0.01))]


def test_a_solda_a_borda_e_o_simbolo_veem_a_abertura(e):
    from estructo.aplicacoes import soldas_do_modelo as sm
    from estructo.geometria import simbolo_de_solda as ss
    c = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.45, 0.2, 0.2, 0.3)])
    v, w = sm.Verificador(None, e), pa.da_chapa(c)
    assert v.cheia(w).area == pytest.approx(0.18) and v.largura_livre(w, np.array([1.0, 0.0, 0.0])) == pytest.approx(0.1)
    # o centro: (0,24 · 0,30 − 0,06 · 0,45) / 0,18 = 0,25
    assert ss.centro_de_gravidade({c.id}, {c.id: c}, {})[0] == pytest.approx(30.25)
    c.furos = [(0.345, 0.2, 21.0)]                          # o centro a 5 mm da janela, que começa em 0,35
    assert pa.furos_na_borda(e, c) == [(0.345, 0.2, 21.0)]
    c.furos = [(0.33, 0.2, 21.0)]
    assert not pa.furos_na_borda(e, c)


def test_o_parafuso_perto_da_abertura_e_acusado(e):
    from estructo.aco import conferencia_modelo as cf
    a = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.45, 0.2, 0.2, 0.3)])
    _chapa(e, "C2", 0.6, 0.4, origem=(30.0, 5.0, 10.01))
    e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[a.ponto(0.335, 0.2, 0.015)], direcao=(0.0, 0.0, -1.0), diametro='3/4"'))
    [x] = [x for x in cf.conferir(e) if x.tipo == cf.BORDA and "PF1" in x.nomes]
    assert "15 mm da borda" in x.texto and "C1" in x.nomes and "C2" not in x.nomes


def test_em_volta_de_uma_chapa_que_tem_janela(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    outra = _chapa(e, "C2", 0.3, 0.2, t=12.0, origem=(30.5, 5.1, 9.9), u=(0.0, 0.0, 1.0), aberturas=[rc.retangulo(0.1, 0.1, 0.08, 0.06)])      # a janela, na altura de C1
    assert rc.silhueta(e, c, outra.id).area * 1e6 == pytest.approx(12 * (200 - 60), abs=0.1)


def test_a_meia_esquadria_se_refaz_so_na_que_mudou(e):
    c = _chapa(e, "C1", 0.5, 0.3, t=20.0)
    d = _chapa(e, "C2", 0.4, 0.3, t=20.0, origem=(30.5, 5.0, 10.0), u=(0.0, 0.0, 1.0))
    FAZER[0](rc.encontrar(e, c.id, d.id, rc.MEIA_ESQUADRIA))
    c, d = e.chapas_metalicas
    certa = [tuple(p) for p in d.contorno]
    d.contorno, d.biseis = [(x + 0.03 if x < 0.1 else x, y) for x, y in d.contorno], []
    dif = rc.encontrar(e, c.id, d.id, rc.MEIA_ESQUADRIA)
    assert [x.id for x in dif.alterados] == [d.id] and _depois(e, dif, d.id).contorno == [pytest.approx(p) for p in certa]
    with pytest.raises(cm.ComandoRecusado, match="já está assim"):
        rc.encontrar(e, c.id, d.id, rc.MEIA_ESQUADRIA)


def test_a_chamada_da_abertura_diz_o_raio_e_o_giro(e):
    from estructo.aplicacoes.metalica_conjuntos import _janela, _sem_arcos
    mil = [(round(1000 * x, 1), round(1000 * y, 1)) for x, y in _depois(e, rc.recortar(e, _chapa(e, "C1", 0.6, 0.4).id, rc.retangulo(0.3, 0.2, 0.2, 0.1), 0.0125),
                                                                       e.chapas_metalicas[-1].id).aberturas[0]]
    assert {r for r, _p in _sem_arcos(mil)[1]} == {12.5}
    assert _janela(mil) == (["ABERTURA 200 × 100", "R12,5"], [200.0, 400.0], [150.0, 250.0])
    girada = [(1000 * x, 1000 * y) for x, y in rc.retangulo(0.3, 0.2, 0.2, 0.1, 30.0)]
    texto, xs, ys = _janela(girada)
    assert texto == ["ABERTURA 200 × 100, a 30°"] and (xs, ys) == ([pytest.approx(300.0)], [pytest.approx(200.0)])


T_CURTO = [(0.2, 0.2), (0.3, 0.2), (0.3, 0.3), (0.256, 0.3), (0.256, 0.32), (0.244, 0.32), (0.244, 0.3), (0.2, 0.3)]          # mesa de 100 × 100, braço de 12 × 20


@pytest.mark.parametrize("forma,raio,cabe", [
    (T_CURTO, 0.005, True), (T_CURTO, 0.008, False), (T_CURTO, 0.025, False), (T_CURTO, 0.04, False),
    (rc.retangulo(0.3, 0.2, 0.1, 0.05), 0.025, True), (rc.retangulo(0.3, 0.2, 0.1, 0.05), 0.026, False),          # o rasgo de pontas redondas
    (rc.retangulo(0.3, 0.2, 0.3, 0.2, 17.0), 0.1, True), (rc.retangulo(0.3, 0.2, 0.01, 0.01), 0.02, False), (rc.retangulo(0.3, 0.2, 0.1, 0.01), 0.12, False)])
def test_o_raio_vai_ate_a_meia_largura(e, forma, raio, cabe):
    c = _chapa(e, "C1", 0.6, 0.4)
    if not cabe:
        with pytest.raises(cm.ComandoRecusado, match="raio não cabe"):
            rc.recortar(e, c.id, forma, raio)
        return
    d, cantos = _depois(e, rc.recortar(e, c.id, forma, raio), c.id), 6 if forma is T_CURTO else 4
    assert 0.24 - d.area == pytest.approx(Polygon(forma).area - cantos * (1 - 4.5 * math.sin(math.radians(10))) * raio ** 2, abs=1.5e-6)          # o quarto de volta sai em 9 cordas


def test_o_canto_chanfrado_ainda_se_arredonda(e):
    """Raio de 40 num retângulo de 200 × 160 com os cantos chanfrados de 5: o chanfro some no arco."""
    q = Polygon(rc.retangulo(0.3, 0.2, 0.19, 0.15)).buffer(0.005, join_style="bevel")
    c = _chapa(e, "C1", 0.6, 0.4)
    d = _depois(e, rc.recortar(e, c.id, list(q.exterior.coords)[:-1], 0.04), c.id)
    assert 0.24 - d.area == pytest.approx(0.2 * 0.16 - (4 - math.pi) * 0.04 ** 2, rel=2e-3)


def test_em_volta_com_raio_maior_que_a_folga_e_recusado(e):
    c = _chapa(e, "C1", 0.6, 0.4)
    p = _barra(e, "B9", "W 200 × 26,6", (30.3, 5.2, 9.0), (30.3, 5.2, 11.0))
    with pytest.raises(cm.ComandoRecusado, match="não passa nos cantos"):
        rc.recortar_em_volta(e, c.id, [p.id], 0.0, rc.RETANGULAR, raio=0.02)
    rc.recortar_em_volta(e, c.id, [p.id], 0.01, rc.RETANGULAR, raio=0.02)          # falta (√2 − 1) · 20 = 8,3 na diagonal; a folga dá 14,1


@pytest.mark.parametrize("dobras", [[], [(0.52, 0.4, 0.52, 0.0, 90.0, 10.0)]])
def test_o_parafuso_perto_da_abertura_na_chapa_dobrada(e, dobras):
    from estructo.aco import conferencia_modelo as cf
    a = _chapa(e, "C1", 0.6, 0.4, aberturas=[rc.retangulo(0.4, 0.2, 0.1, 0.1)], dobras=dobras)
    e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[a.ponto(0.335, 0.2, 0.015)], direcao=(0.0, 0.0, -1.0), diametro='3/4"'))
    _chapa(e, "C2", 0.3, 0.4, origem=(30.0, 5.0, 10.01) if not dobras else (30.05, 5.0, 10.01))
    assert ["15 mm da borda" in x.texto for x in cf.conferir(e) if x.tipo == cf.BORDA and "C1" in x.nomes] == [True]


def test_o_rasgo_girado_na_ficha(e):
    from estructo.aplicacoes.metalica_conjuntos import _janela
    for raio in (0.05, 0.0499):
        g = rc._com_raio(Polygon(rc.retangulo(0.3, 0.2, 0.3, 0.1, 30.0)), raio, Polygon(rc.retangulo(0.3, 0.2, 0.6, 0.4)))  # noqa: SLF001
        texto, xs, ys = _janela([(round(1000 * x, 1), round(1000 * y, 1)) for x, y in g.exterior.coords[:-1]])
        assert texto == ["ABERTURA 300 × 100, a 30°", "R50"] and xs[0] == pytest.approx(300.0, abs=0.1) and ys[0] == pytest.approx(200.0, abs=0.1)
