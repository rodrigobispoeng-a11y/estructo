"""MET.2: propriedades das seções de aço e catálogos de soldados e tubos.

Oráculos independentes: tabelas publicadas (W e HP da Gerdau e cantoneiras em fabricadoprojeto.com.br; CS 350 × 128 e
CVS 850 × 355 em A. P. F. Ramos, «Perfil I estrutural de aço soldado», UFERSA, 2026, tabelas 3 e 4; U americano no AISC Steel
Construction Manual, 15ª ed., tabela 1-5), fórmulas fechadas de empenamento e centro de cisalhamento de U, Z e Ue (Yu e
LaBoube, Cold-Formed Steel Design, 4ª ed., apêndice B) e contas à mão."""
from __future__ import annotations

import collections
import math

import pytest

from estructo.aco import materiais, secoes as sc
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.geometria import poligonos as pg
from estructo.modelo import perfis_metalicos as pf

CM = {"area": 1e4, "ix": 1e8, "wx": 1e6, "rx": 1e2, "zx": 1e6, "iy": 1e8, "wy": 1e6, "ry": 1e2, "zy": 1e6, "j": 1e8, "cw": 1e12}


# --- laminados W e HP ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome, ix, wx, rx, zx, iy, wy, ry, zy, j", [
    ("W 150 × 13,0", 635, 85.8, 6.18, 96.4, 82, 16.4, 2.22, 25.5, 1.72),
    ("W 200 × 15,0", 1305, 130.5, 8.2, 147.9, 87, 17.4, 2.12, 27.3, 2.05),
    ("W 310 × 38,7", 8581, 553.6, 13.14, 615.4, 727, 88.1, 3.82, 134.9, 13.2),
    ("W 410 × 60,0", 21707, 1066.7, 16.88, 1201.5, 1205, 135.4, 3.98, 209.2, 33.78),
    ("W 610 × 101,0", 77003, 2554, 24.31, 2922.7, 2951, 258.8, 4.76, 405, 81.68),
    ("HP 310 × 110,0", 23703, 1539.1, 12.97, 1730.6, 7707, 497.3, 7.39, 763.7, 125.66),
    ("W 250 × 73,0", 11257, 889.9, 11.02, 983.3, 3880, 305.5, 6.47, 463.1, 56.94)])
def test_w_e_hp_dao_a_tabela_da_gerdau(nome, ix, wx, rx, zx, iy, wy, ry, zy, j):
    s = sc.secao(nome)
    for campo, valor in dict(ix=ix, wx=wx, rx=rx, zx=zx, iy=iy, wy=wy, ry=ry, zy=zy, j=j).items():
        assert getattr(s, campo) * CM[campo] == pytest.approx(valor, rel=0.008), campo
    assert (s.x0, s.y0, s.soldado) == (0, 0, False)


# --- soldados -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome, valores", [
    ("CS 350 × 128", dict(area=162.6, ix=38873, wx=2221, rx=15.46, zx=2432, iy=13579, wy=776, ry=9.14, zy=1171, j=169.5, cw=3718797)),
    ("CVS 850 × 355", dict(area=452, ix=591692, wx=13922, rx=36.18, zx=15415, iy=90046, wy=3002, ry=14.11, zy=4572, j=813.6,
                           cw=153140625))])
def test_soldados_dao_a_tabela_publicada(nome, valores):
    s = sc.secao(nome)
    for campo, valor in valores.items():
        assert getattr(s, campo) * CM[campo] == pytest.approx(valor, rel=0.008 if campo == "j" else 0.001), campo
    assert s.soldado


def test_catalogo_de_soldados_e_tubos():
    conta = collections.Counter(p.familia for p in pf.catalogo().values())
    assert [conta[f] for f in pf.SOLDADO.values()] == [122, 132, 174]
    assert set(conta) == {*pf.FAMILIAS_DE_ACO} - {*pf.SO_PROPRIAS, pf.VARIAVEL}                                          # AS.4b: esta não tem tabela
    assert (conta[pf.TUBO_RETANGULAR], conta[pf.TUBO_CIRCULAR]) == (166, 89)
    p = pf.perfil("VS 500 × 86")
    assert (p.h, p.b, p.tw, p.tf, p.massa) == (500, 250, 6.3, 16, 85.9)
    # mesma designação e larguras diferentes: 120 × 9,5 e 140 × 8
    assert (pf.perfil("VS 300 × 28 (bf 120)").tf, pf.perfil("VS 300 × 28 (bf 140)").tf) == (9.5, 8)
    assert not set(pf.opcoes("perfis")) & {p.nome for p in pf.catalogo().values() if p.familia not in pf.FAMILIAS}


def test_i_monossimetrico_a_mao():
    # mesa de cima 200 × 10, alma 380 × 5, mesa de baixo 100 × 10 (mm)
    s = sc.secao_i(0.4, 0.2, 0.005, 0.01, b_inf=0.1)
    area = 2000 + 1900 + 1000
    yg = (2000 * 395 + 1900 * 200 + 1000 * 5) / area
    ix = (200 * 10 ** 3 + 5 * 380 ** 3 + 100 * 10 ** 3) / 12
    ix += 2000 * (395 - yg) ** 2 + 1900 * (200 - yg) ** 2 + 1000 * (5 - yg) ** 2
    i_cima, i_baixo = 10 * 200 ** 3 / 12, 10 * 100 ** 3 / 12
    ys = 5 + 390 * i_cima / (i_cima + i_baixo)
    assert (s.area * 1e6, s.yg * 1e3, s.ix * 1e12, s.y0 * 1e3) == pytest.approx((area, yg, ix, ys - yg))
    assert s.cw * 1e18 == pytest.approx(390 ** 2 * i_cima * i_baixo / (i_cima + i_baixo))
    # metade da área = 2450 mm²: 2000 da mesa e 450 da alma, 90 mm abaixo da mesa (y = 300)
    zx = 2000 * 95 + 450 * 45 + 1450 * 145 + 1000 * 295
    assert s.zx * 1e9 == pytest.approx(zx)


# --- U laminado ---------------------------------------------------------------------------------------------------
# AISC, tabela 1-5 (pol): C10×20, C8×11.5, C12×20.7, C8×13.75: J, Cw, r0, x do centroide
@pytest.mark.parametrize("nome, j, cw, r0, xg", [
    ('U 10" × 29,76', 0.368, 56.9, 3.93, 0.606), ('U 8" × 17,10', 0.130, 16.5, 3.41, 0.572),
    ('U 12" × 30,80', 0.369, 112, 4.93, 0.698), ('U 8" × 20,50', 0.186, 19.2, 3.29, 0.554)])
def test_u_laminado_contra_o_aisc(nome, j, cw, r0, xg):
    s = sc.secao(nome)
    assert s.r0 * 100 == pytest.approx(r0 * 2.54, rel=0.02) and s.xg * 100 == pytest.approx(xg * 2.54, rel=0.03)
    assert 0.95 < s.cw * 1e12 / (cw * 2.54 ** 6) < 1.0          # a favor da segurança
    assert 0.75 < s.j * 1e8 / (j * 2.54 ** 4) < 1.0


def test_u_laminado_usa_as_inercias_publicadas():
    s = sc.secao('U 10" × 22,77')
    assert (s.ix * 1e8, s.iy * 1e8, s.wy * 1e6, s.area * 1e4) == pytest.approx((2800, 95.1, 19, 29.0))
    assert s.wx * 1e6 == pytest.approx(221, rel=0.003) and s.ry * 100 == pytest.approx(1.81, abs=0.005)
    assert {p.nome for p in pf.catalogo().values() if p.familia == pf.U_LAMINADO} == {f"U {k}" for k in sc._U_LAMINADO}


# --- cantoneiras --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome, ix, rx, rz, xg", [
    ('L 2" × 1/4"', 14.6, 1.55, 0.99, 1.5), ('L 4" × 3/8"', 183, 3.12, 2, 2.9), ('L 5" × 1/2"', 470, 3.91, 2.49, 3.63),
    ('L 6" × 1/2"', 828, 4.72, 3, 4.27), ('L 8" × 3/4"', 2901, 6.27, 3.99, 5.79)])
def test_cantoneiras_dao_a_tabela(nome, ix, rx, rz, xg):
    s = sc.secao(nome)
    assert s.ix * 1e8 == pytest.approx(ix, rel=0.01) and s.rx * 100 == pytest.approx(rx, rel=0.01)
    assert s.rmin * 100 == pytest.approx(rz, rel=0.01) and s.xg * 100 == pytest.approx(xg, rel=0.01)
    assert s.x0 == pytest.approx(s.y0) and s.x0 < 0 and s.ixy < 0


# --- tubos --------------------------------------------------------------------------------------------------------
def test_tubo_circular_a_mao():
    s = sc.secao("TC 114,30 × 6,30")
    fora, dentro = 114.3, 114.3 - 12.6
    assert s.area * 1e6 == pytest.approx(math.pi / 4 * (fora ** 2 - dentro ** 2))
    assert s.ix * 1e12 == pytest.approx(math.pi / 64 * (fora ** 4 - dentro ** 4)) and s.j == pytest.approx(2 * s.ix)
    assert s.zx * 1e9 == pytest.approx((fora ** 3 - dentro ** 3) / 6)


def test_tubo_retangular_a_mao():
    """Sem cantos, é a diferença de dois retângulos; com cantos, a integral do contorno arredondado."""
    s = sc.secao_tubo_retangular(0.2, 0.1, 0.005, raio_externo=0.0)
    assert s.area * 1e6 == pytest.approx(200 * 100 - 190 * 90) and s.ix * 1e12 == pytest.approx((100 * 200 ** 3 - 90 * 190 ** 3) / 12)
    assert s.zy * 1e9 == pytest.approx((200 * 100 ** 2 - 190 * 90 ** 2) / 4)
    s = sc.secao("TR 200 × 100 × 6,30")
    ix = area = 0.0
    n = 4000
    for k in range(n):                                          # fatias horizontais do contorno, em mm
        y = -100 + 200 * (k + 0.5) / n
        largura = 0.0
        for b, h, r, sinal in ((100, 200, 12.6, 1), (87.4, 187.4, 6.3, -1)):
            if abs(y) < h / 2:
                dy = max(abs(y) - (h / 2 - r), 0)
                largura += sinal * (b - 2 * (r - math.sqrt(r ** 2 - dy ** 2)))
        area += largura * 200 / n
        ix += largura * y ** 2 * 200 / n
    assert (s.area * 1e6, s.ix * 1e12) == pytest.approx((area, ix), rel=1e-4)
    # Bredt pela linha média
    r = 9.45
    am, pm = 193.7 * 93.7 - (4 - math.pi) * r ** 2, 2 * (193.7 + 93.7) - (8 - 2 * math.pi) * r
    assert s.j * 1e12 == pytest.approx(4 * am ** 2 * 6.3 / pm + pm * 6.3 ** 3 / 3)


@pytest.mark.parametrize("p", [p for p in pf.catalogo().values() if p.forma in ("TR", "TC")], ids=lambda p: p.nome)
def test_tubos_fecham_com_a_massa_publicada(p):
    """No retangular a tabela traz a massa do tubo redondo de origem, um pouco acima da seção conformada."""
    relacao = sc.secao(p.nome).area * 7850 / p.massa
    assert relacao == pytest.approx(1, abs=0.003) if p.forma == "TC" else 0.92 < relacao < 1.03


def test_contorno_e_vazio_dos_tubos():
    p = pf.perfil("TR 200 × 100 × 6,30")
    liquida = pg.area_assinada(pf.contorno_vivo(p)) - pg.area_assinada(pf.vazio_vivo(p))
    r = pf.retangulos(p)
    assert liquida * 1e6 == pytest.approx(200 * 100 - 187.4 * 87.4)
    assert sum((b - a) * (d - c) for a, b, c, d in r) * 1e6 == pytest.approx(liquida * 1e6 + 4 * 6.3 ** 2)
    with pytest.raises(ValueError, match="circular"):
        pf.retangulos(pf.perfil("TC 114,30 × 6,30"))
    assert pf.vazio(pf.perfil("W 200 × 15,0")) == []


# --- parede fina --------------------------------------------------------------------------------------------------
B, H, T = 50.0, 100.0, 3.0


def _aberta(nos, t):
    return propriedades_linha_media(nos, [(i, i + 1, t) for i in range(len(nos) - 1)])


def test_u_z_e_ue_dao_as_formulas_fechadas():
    u = _aberta([(B, 0), (0, 0), (0, H), (B, H)], T)
    assert u.xc == pytest.approx(-3 * B ** 2 / (6 * B + H)) and u.yc == pytest.approx(H / 2)
    assert u.cw == pytest.approx(T * B ** 3 * H ** 2 / 12 * (3 * B + 2 * H) / (6 * B + H))
    z = _aberta([(-B, 0), (0, 0), (0, H), (B, H)], T)
    assert (z.x0, z.y0) == pytest.approx((0, 0), abs=1e-9)
    assert z.cw == pytest.approx(T * B ** 3 * H ** 2 / 12 * (B + 2 * H) / (2 * B + H))
    c = 20.0
    ue = _aberta([(B, c), (B, 0), (0, 0), (0, H), (B, H), (B, H - c)], T)
    m = B * (3 * H ** 2 * B + c * (6 * H ** 2 - 8 * c ** 2)) / (H ** 3 + 6 * H ** 2 * B + c * (8 * c ** 2 - 12 * H * c + 6 * H ** 2))
    assert ue.xc == pytest.approx(-m) and ue.j == pytest.approx((H + 2 * B + 2 * c) * T ** 3 / 3)


def test_ramificada_girada_e_recusas():
    """I pela linha média: cw = Iy·h²/4. Girar e deslocar a seção não muda as principais, a torção e o empenamento."""
    nos = [(-B, 0), (0, 0), (B, 0), (0, H), (-B, H), (B, H)]
    paredes = [(0, 1, T), (1, 2, T), (1, 3, T), (3, 4, T), (3, 5, T)]
    i = propriedades_linha_media(nos, paredes)
    assert i.cw == pytest.approx(2 * T * (2 * B) ** 3 / 12 * H ** 2 / 4) and (i.x0, i.y0) == pytest.approx((0, 0), abs=1e-9)
    z = [(-B, 0), (0, 0), (0, H), (B, H)]
    c, s = math.cos(0.4), math.sin(0.4)
    a, b = _aberta(z, T), _aberta([(7 + c * x - s * y, 9 + s * x + c * y) for x, y in z], T)
    assert (a.i1, a.i2, a.j, a.cw, a.r0) == pytest.approx((b.i1, b.i2, b.j, b.cw, b.r0))
    assert (b.angulo - a.angulo - 0.4) % math.pi == pytest.approx(0, abs=1e-9)
    with pytest.raises(ValueError, match="aberta"):
        propriedades_linha_media([(0, 0), (1, 0), (0, 1)], [(0, 1, .1), (1, 2, .1), (2, 0, .1)])
    with pytest.raises(ValueError, match="solto"):
        propriedades_linha_media([(0, 0), (1, 0), (0, 1), (5, 5)], [(0, 1, .1), (1, 2, .1), (2, 0, .1)])


@pytest.mark.parametrize("nome", ["U 100 × 50 × 3,00", "Ue 150 × 60 × 20 × 3,00", "Ue 300 × 85 × 25 × 2,00"])
def test_dobrados_fecham_com_a_massa(nome):
    p, s = pf.perfil(nome), sc.secao(nome)
    assert s.area * 7850 == pytest.approx(p.massa, rel=0.006)
    assert s.cw > 0 > s.x0 and s.xg < s.b / 2 and s.zx > s.wx and s.zy > s.wy


# --- todo o catálogo ----------------------------------------------------------------------------------------------
def test_todo_perfil_do_catalogo_tem_secao_coerente():
    for nome, p in pf.catalogo().items():
        s = sc.secao(nome)
        assert s.nome == nome and s.forma == p.forma
        # no cabo de aço a área é a que dá o E·A dele com o E do aço (D-4304), e o peso sai da massa: conferidos à mão no teste da MET.39c
        assert p.familia == pf.CABO or s.area * 7850 == pytest.approx(p.massa, rel=0.09 if p.forma == "TR" else 0.035), nome
        assert min(s.wx, s.wy, s.j, s.avx, s.avy) > 0 and (p.forma in ("2U", "2Ue") or s.zx > s.wx and s.zy > s.wy), nome    # no caixão dobrado não há módulo plástico
        assert s.forma.startswith("2") or s.ix >= s.iy * 0.999 >= s.i2 * 0.99, nome                 # nos compostos a largura dobra


def test_acos():
    assert materiais.aco("ASTM A572 Gr. 50") == materiais.Aco("ASTM A572 Gr. 50", 345, 450)
    assert len({a.nome for a in materiais.ACOS}) == len(materiais.ACOS) and all(a.fu > a.fy for a in materiais.ACOS)
    with pytest.raises(ValueError, match="fora da lista"):
        materiais.aco("SAE 1020")
