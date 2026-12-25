"""MET.3 e MET.4: resistências da NBR 8800:2024 para barras laminadas, soldadas e tubulares.

Oráculos independentes:
- AISC, «First Semester Design Examples», v15.1 (exemplos E.1D, E.7, F.1-2B, F.1-3B, F.3B e F.5): compara-se a resistência
  nominal, sem γ, porque a curva χ, a largura efetiva e os Mcr têm a mesma origem. E do AISC é 29.000 ksi (199.948 MPa).
- Contas à mão, com os números escritos no teste, para o que o AISC não cobre igual (alma esbelta, kv, teto de 1,50·W·fy).
Nominal = rd × 1,10."""
from __future__ import annotations

import math

import pytest

from estructo.aco import barras as b
from estructo.aco import secoes as sc
from estructo.aco.materiais import Aco, aco

POL, PE, KSI, KIP = 0.0254, 0.3048, 6.894757, 4.448222
A992 = Aco("A992 em ksi", 50 * KSI, 65 * KSI)
A36, GR50 = aco("ASTM A36"), aco("ASTM A572 Gr. 50")
W14X90 = sc.secao_i(14.0 * POL, 14.5 * POL, 0.440 * POL, 0.710 * POL, 0.60 * POL)
W18X50 = sc.secao_i(18.0 * POL, 7.50 * POL, 0.355 * POL, 0.570 * POL, 0.40 * POL)
W21X48 = sc.secao_i(20.6 * POL, 8.14 * POL, 0.350 * POL, 0.430 * POL, 0.50 * POL)
W12X58 = sc.secao_i(12.2 * POL, 10.0 * POL, 0.360 * POL, 0.640 * POL, 0.60 * POL)
WT7X34 = sc.secao_t(7.02 * POL, 10.0 * POL, 0.415 * POL, 0.720 * POL)


def nominal(r: b.Resistencia) -> float:
    return r.rd * 1.10


# --- tração -------------------------------------------------------------------------------------------------------
def test_tracao_a_mao():
    s = sc.secao('L 4" × 3/8"')                                 # Ag = 18,45 cm²
    assert b.tracao(s, A36).rd == pytest.approx(18.45 * 25 / 1.10)
    r = b.tracao(s, A36, area_liquida=14e-4, ct=0.80)
    assert r.rd == pytest.approx(0.80 * 14 * 40 / 1.35) and r.modo == "Ruptura da seção líquida"


# --- compressão ---------------------------------------------------------------------------------------------------
def test_w14x90_aisc_e1d():
    r = b.compressao(W14X90, A992, 30 * PE, 15 * PE, 15 * PE)
    assert r.modo == "Flexão em x" and r.passo("L/r") == pytest.approx(58.6, rel=0.01)
    assert nominal(r) == pytest.approx(1030 * KIP, rel=0.01) and r.passo("Aef") == r.passo("Ag")


def test_wt7x34_aisc_e7():
    """T: flexão em x governa; a flexo-torção (Fe = 29,5 ksi) fica logo acima da flexão em y isolada (30,0 ksi)."""
    ne = dict(b.forcas_de_flambagem(WT7X34, 20 * PE, 20 * PE, 20 * PE))
    area = 10.0 * POL ** 2
    assert ne["Flexão em x"] / area == pytest.approx(16.2 * KSI, rel=0.02)
    assert ne["Flexo-torção"] / area == pytest.approx(29.5 * KSI, rel=0.02)
    assert nominal(b.compressao(WT7X34, A992, 20 * PE, 20 * PE)) == pytest.approx(142 * KIP, rel=0.02)


def test_alma_esbelta_na_compressao_a_mao():
    """VS 500 × 73 (250 × 12,5 e alma 475 × 6,3), fy = 345, curto em y: h/tw = 75,4 acima de 35,9/√χ."""
    s = sc.secao("VS 500 × 73")
    r = b.compressao(s, GR50, 3.0, 3.0)
    iy = 2 * 1.25 * 25 ** 3 / 12 + 47.5 * 0.63 ** 3 / 12
    ag = 2 * 25 * 1.25 + 47.5 * 0.63
    ne = math.pi ** 2 * 20000 * iy / 300 ** 2
    chi = 0.658 ** (ag * 34.5 / ne)
    limite = 1.49 * math.sqrt(200000 / 345)
    sel = (1.31 * limite / (47.5 / 0.63)) ** 2 * 34.5
    hef = 47.5 * (1 - 0.18 * math.sqrt(sel / (chi * 34.5))) * math.sqrt(sel / (chi * 34.5))
    assert 10 < 0.64 * math.sqrt(200000 / 345 * 4 / math.sqrt(75.4)) / math.sqrt(chi)      # a mesa (b/t = 10) não perde nada
    assert r.passo("Aef") == pytest.approx(ag - (47.5 - hef) * 0.63) and r.passo("Aef") < 0.9 * ag
    assert r.rd == pytest.approx(chi * r.passo("Aef") * 34.5 / 1.10)


def test_tubos_na_compressao_a_mao():
    s = sc.secao("TC 323,80 × 6,30")                            # D/t = 51,4, abaixo de 0,11·E/fy = 63,8
    assert b.area_efetiva(s, GR50, 1.0) == s.area
    alto = Aco("fy 500", 500, 600)                              # 0,11·E/fy = 44
    assert b.area_efetiva(s, alto, 1.0) == pytest.approx((0.038 * 200000 / (323.8 / 6.3 * 500) + 2 / 3) * s.area)
    q = sc.secao("TQ 200 × 4,75")                               # parte plana 200 − 4 × 4,75 = 181
    limite = 1.40 * math.sqrt(200000 / 345)
    raiz = math.sqrt((1.38 * limite / (181 / 4.75)) ** 2)
    assert 181 / 4.75 > limite and b.area_efetiva(q, GR50, 1.0) == pytest.approx(
        q.area - 4 * 0.181 * (1 - (1 - 0.20 * raiz) * raiz) * 0.00475)
    assert b.compressao(q, GR50, 3, 3).passo("Aef") >= b.area_efetiva(q, GR50, 1.0) * 1e4          # χ < 1 reduz a tensão


def test_u_e_cantoneira_flexo_torcao_satisfazem_a_equacao_acoplada():
    """A força de flexo-torção zera (N − Nex)·(N − Nez) − N²·(x0/r0)², com o determinante escrito aqui."""
    s = sc.secao('U 8" × 17,10')
    ne = dict(b.forcas_de_flambagem(s, 4.0, 1.0, 4.0))["Flexo-torção"]
    nex = math.pi ** 2 * 200000 * s.ix / 16
    nez = (math.pi ** 2 * 200000 * s.cw / 16 + 77000 * s.j) / s.r0 ** 2
    assert (ne - nex) * (ne - nez) == pytest.approx(ne ** 2 * (s.x0 / s.r0) ** 2) and ne < min(nex, nez)
    c = sc.secao('L 4" × 1/4"')
    modos = dict(b.forcas_de_flambagem(c, 1.0, 1.0, 1.0))
    i1 = 2 * c.ix - c.i2
    n1, nz = math.pi ** 2 * 200000 * i1, 77000 * c.j / c.r0 ** 2
    u0 = math.hypot(c.x0, c.y0)
    n = modos["Flexo-torção"]
    assert (n - n1) * (n - nz) == pytest.approx(n ** 2 * (u0 / c.r0) ** 2)
    assert modos["Flexão no eixo de menor inércia"] == pytest.approx(math.pi ** 2 * 200000 * c.i2)
    # abas desiguais: a cúbica completa, que com as mesmas excentricidades tem a raiz abaixo das três forças isoladas
    d = sc.secao_l(0.150, 0.090, 0.010)
    m = dict(b.forcas_de_flambagem(d, 2.0, 2.0, 2.0))
    assert m["Flexo-torção"] < m["Flexão no eixo de menor inércia"]
    matriz_zero = _determinante_assimetrica(d, 2.0, m["Flexo-torção"])
    assert matriz_zero == pytest.approx(0, abs=1e-6)


def _determinante_assimetrica(s, comprimento, n):
    """Determinante 3×3 de Vlasov nos eixos x e y da cantoneira (sem passar pelos principais), relativo ao de n = 0."""
    k = math.pi ** 2 * 200000 / comprimento ** 2
    kx, ky, kxy = k * s.iy, k * s.ix, k * s.ixy                 # rigidez ao deslocamento em x (flexão em y) e em y
    nz = 77000 * s.j + math.pi ** 2 * 200000 * s.cw / comprimento ** 2

    def det(p):
        a = [[kx - p, kxy, -p * s.y0], [kxy, ky - p, p * s.x0], [-p * s.y0, p * s.x0, nz - p * s.r0 ** 2]]
        return (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
                + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    return det(n) / det(0)


def test_cantoneira_por_uma_aba_a_mao():
    s = sc.secao('L 3" × 1/4"')
    r = s.ix ** 0.5 / s.area ** 0.5
    leq = 72 * r + 0.75 * 1.5
    x = b.compressao_por_uma_aba(s, A36, 1.5)
    assert 1.5 / r < 80 and x.passo("Lx1,eq") == pytest.approx(leq)
    ne = math.pi ** 2 * 200000 * s.ix / leq ** 2
    lambda0 = math.sqrt(s.area * 250 / ne)
    assert x.rd == pytest.approx(0.658 ** lambda0 ** 2 * s.area * 250 / 1.10 * 1000)
    assert b.compressao_por_uma_aba(s, A36, 2.5).passo("Lx1,eq") == pytest.approx(32 * r + 1.25 * 2.5)
    assert b.compressao_por_uma_aba(s, A36, 2.5, espacial=True).passo("Lx1,eq") == pytest.approx(45 * r + 2.5)
    with pytest.raises(b.NaoPrevisto, match="200"):
        b.compressao_por_uma_aba(s, A36, 4.5)
    with pytest.raises(b.NaoPrevisto, match="flexo-torção"):
        b.compressao_por_uma_aba(sc.secao('L 3" × 3/16"'), aco("NBR 7007 AR 415"), 1.0)


# --- flexão -------------------------------------------------------------------------------------------------------
def test_w18x50_aisc_f1_2b_transicao():
    r = b.flexao_x(W18X50, A992, 11.7 * PE)
    assert r.passo("Mpl") == pytest.approx(5050 * KIP * POL, rel=0.01)
    assert r.passo("λp FLT") * W18X50.ry == pytest.approx(5.83 * PE, rel=0.01)
    assert r.passo("λr FLT") * W18X50.ry == pytest.approx(16.9 * PE, rel=0.015)
    assert nominal(r) == pytest.approx(4060 * KIP * POL, rel=0.01) and "FLT" in r.modo


def test_w18x50_aisc_f1_3b_flambagem_elastica():
    """Com Cb a norma de 2024 estica λr até a curva encontrar Mr: Lb/Lr do exemplo passa de elástico a transição, e a
    resistência fica abaixo da do AISC, que multiplica a reta inteira por Cb. Sem Cb, o Mcr é o mesmo: 3840/1,30."""
    lb = 17.5 * PE
    r = b.flexao_x(W18X50, A992, lb)
    assert nominal(r) == pytest.approx(3840 / 1.30 * KIP * POL, rel=0.015) and r.passo("λ FLT") > r.passo("λr FLT")
    assert b.momento_critico(W18X50, lb, 1.30) * 1000 == pytest.approx(3840 * KIP * POL, rel=0.015)
    com_cb = nominal(b.flexao_x(W18X50, A992, lb, 1.30))
    assert nominal(r) < com_cb < 3840 * KIP * POL


def test_w21x48_aisc_f3b_mesa_semicompacta():
    r = b.flexao_x(W21X48, A992, 0.0)
    assert (r.passo("λ FLM"), r.passo("λp FLM"), r.passo("λr FLM")) == pytest.approx((9.47, 9.15, 24.1), rel=0.01)
    assert "FLM" in r.modo and nominal(r) == pytest.approx(5310 * KIP * POL, rel=0.01)


def test_eixo_fraco_aisc_f5_com_o_teto_da_norma():
    """O AISC limita a 1,6·Sy·Fy e chega a Zy·Fy; a NBR limita a 1,50·W·fy, que aqui governa: 1,5 × 21,4 × 50 = 1.605."""
    r = b.flexao_y(W12X58, A992)
    assert r.passo("Mpl") == pytest.approx(1630 * KIP * POL, rel=0.01)
    assert r.modo == "Limite de 1,50·W·fy" and nominal(r) == pytest.approx(1605 * KIP * POL, rel=0.01)


@pytest.mark.parametrize("nome", ["W 310 × 38,7", "W 610 × 101,0", "CS 300 × 62", 'U 8" × 17,10', "VS 600 × 81"])
@pytest.mark.parametrize("cb", [1.0, 1.5, 2.3])
def test_flt_e_continua_nos_limites(nome, cb):
    s = sc.secao(nome)
    r = b.flexao_x(s, GR50, 1.0, cb)
    for limite in ("λp FLT", "λr FLT"):
        lb = r.passo(limite) * s.ry
        antes, depois = (dict(b.flexao_x(s, GR50, lb * f, cb).modos)["Flambagem lateral com torção (FLT)"] for f in (0.9999, 1.0001))
        assert antes == pytest.approx(depois, rel=0.006)


def test_mesa_soldada_a_mao():
    """CS 300 × 62: 300 × 9,5 e alma 281 × 8; b/t = 15,8 e kc = 4/√35,1 = 0,675."""
    s = sc.secao("CS 300 × 62")
    kc = 4 / math.sqrt(281 / 8)
    lp, lr = 0.38 * math.sqrt(200000 / 345), 0.95 * math.sqrt(200000 * kc / (0.7 * 345))
    z = 30 * 0.95 * 29.05 + 0.8 * 28.1 ** 2 / 4
    w = (30 * 30 ** 3 - 29.2 * 28.1 ** 3) / 12 / 15
    mpl, mr = z * 34.5 / 100, 0.7 * w * 34.5 / 100
    esperado = (mpl - (mpl - mr) * (150 / 9.5 - lp) / (lr - lp)) / 1.10
    r = b.flexao_x(s, GR50, 0.0)
    assert r.rd == pytest.approx(esperado) and "FLM" in r.modo


def test_viga_de_alma_esbelta_a_mao():
    """VS 1800 × 348: 500 × 22,4 e alma 1755,2 × 12,5; h/tw = 140,4 acima de 5,70·√(E/fy) = 137,2."""
    s = sc.secao("VS 1800 × 348")
    h, fy = 175.52, 34.5
    raiz = math.sqrt(20000 / fy)
    ar = h * 1.25 / (50 * 2.24)
    kpg = 1 - ar / (1200 + 300 * ar) * (h / 1.25 - 5.70 * raiz)
    w = (50 * 180 ** 3 - 48.75 * h ** 3) / 12 / 90
    ryc = math.sqrt((2.24 * 50 ** 3 / 12 + h / 6 * 1.25 ** 3 / 12) / (50 * 2.24 + h / 6 * 1.25))
    r = b.flexao_x(s, GR50, 8.0)
    my, mr = kpg * fy * w, kpg * 0.7 * fy * w
    lam, lp, lr = 800 / ryc, 1.10 * raiz, math.pi * math.sqrt(20000 / (0.7 * fy))
    flt = my - (my - mr) * (lam - lp) / (lr - lp)
    assert lp < lam < lr and dict(r.modos)["Flambagem lateral com torção (FLT)"] == pytest.approx(flt / 1.10 / 100)
    assert r.passo("kpg") == pytest.approx(kpg) and kpg < 1
    longe = b.flexao_x(s, GR50, 20.0)
    assert dict(longe.modos)["Flambagem lateral com torção (FLT)"] == pytest.approx(
        kpg * math.pi ** 2 * 20000 * w / (2000 / ryc) ** 2 / 1.10 / 100)
    with pytest.raises(b.NaoPrevisto, match="260"):
        b.flexao_x(sc.secao_i(2.0, 0.4, 0.0063, 0.02), GR50, 2.0)


def test_u_no_eixo_fraco_com_alma_comprimida():
    s = sc.secao('U 6" × 12,20')
    r = b.flexao_y(s, A36)
    assert r.rd == pytest.approx(min(s.zy, 1.5 * s.wy) * 250 / 1.10 * 1000) and any("FLA" in m for m, _ in r.modos)
    esbelto = b.flexao_y(sc.secao('U 10" × 22,77'), GR50)
    fla = dict(esbelto.modos)["Flambagem local da alma (FLA)"]
    wef = esbelto.passo("Wef")
    assert wef < 19.0 and fla == pytest.approx(wef ** 2 / 19.0 * 34.5 / 1.10 / 100)


def test_tubos_na_flexao_a_mao():
    c = sc.secao("TC 323,80 × 6,30")                            # D/t = 51,4 entre 0,07·E/fy = 40,6 e 0,31·E/fy
    assert b.flexao_x(c, GR50, 5.0).rd == pytest.approx((0.021 * 200000 / (323.8 / 6.3) + 345) * c.wx / 1.10 * 1000)
    q = sc.secao("TR 200 × 100 × 6,30")
    r = b.flexao_x(q, GR50, 30.0)
    torcao = math.sqrt(q.j * q.area)
    lam, lp, lr = 30 / q.ry, 0.13 * 200000 * torcao / (345 * q.zx), 2 * 200000 * torcao / (0.7 * 345 * q.wx)
    mpl, mr = 345 * q.zx, 0.7 * 345 * q.wx
    assert lp < lam < lr and r.rd == pytest.approx((mpl - (mpl - mr) * (lam - lp) / (lr - lp)) / 1.10 * 1000)
    assert not any("FLT" in m for m, _ in b.flexao_x(sc.secao("TQ 100 × 3,00"), GR50, 5.0).modos)


def test_mesa_esbelta_do_tubo_pela_secao_sem_a_faixa_perdida():
    """TQ 200 × 4,75, b/t = 38,1 acima de 1,40·√(E/fy) = 33,7: inércia refeita fatia por fatia sem a faixa central da mesa."""
    s = sc.secao("TQ 200 × 4,75")
    limite = 1.40 * math.sqrt(200000 / 345)
    raiz = 1.38 * limite / (181 / 4.75)
    perdida = 181 * (1 - (1 - 0.20 * raiz) * raiz) * 4.75       # mm²
    a, ix = s.area * 1e6, s.ix * 1e12
    y = (a * 100 - perdida * (200 - 4.75 / 2)) / (a - perdida)
    inercia = ix + a * (100 - y) ** 2 - perdida * (200 - 4.75 / 2 - y) ** 2
    r = dict(b.flexao_x(s, GR50, 0.0).modos)["Flambagem local da mesa (FLM)"]
    assert r == pytest.approx(345 * inercia / (200 - y) / 1.10 / 1e6)


def test_cb():
    assert b.fator_cb(1, 1, 1, 1) == 1.0 and b.fator_cb(0, 0, 0, 0) == 1.0
    assert b.fator_cb(1, .75, 1, .75) == pytest.approx(1.136, abs=0.001)          # carga distribuída, travada nos apoios
    assert b.fator_cb(1, .5, 1, .5) == pytest.approx(1.316, abs=0.001)            # carga no meio do vão
    assert b.fator_cb(1, .5, 0, .5) == pytest.approx(2.273, abs=0.001)            # momentos iguais e curvatura reversa


# --- cortante -----------------------------------------------------------------------------------------------------
def test_cortante_a_mao():
    # W 310 × 38,7: 0,60 × 31 × 0,58 × 34,5 / 1,10
    r = b.cortante_y(sc.secao("W 310 × 38,7"), GR50)
    assert r.rd == pytest.approx(0.60 * 31 * 0.58 * 34.5 / 1.10) and r.modo.startswith("Escoamento")
    # VS 1000 × 161: h/tw = 968/8 = 121 acima de 1,37·√(5,34·E/fy) = 76,2
    s = sc.secao("VS 1000 × 161")
    vpl, lp = 0.60 * 100 * 0.8 * 34.5, 1.10 * math.sqrt(5.34 * 200000 / 345)
    assert b.cortante_y(s, GR50).rd == pytest.approx(1.24 * (lp / 121) ** 2 * vpl / 1.10)
    lp = 1.10 * math.sqrt((5 + 5 / (1.0 / 0.968) ** 2) * 200000 / 345)
    assert b.cortante_y(s, GR50, enrijecedores=1.0).rd == pytest.approx((1.24 * (lp / 121) ** 2 if 121 > lp * 1.37 / 1.10 else lp / 121)
                                                                       * vpl / 1.10)
    assert b.cortante_x(s, GR50).rd == pytest.approx(0.60 * 2 * 40 * 1.6 * 34.5 / 1.10)
    q = sc.secao("TR 200 × 100 × 6,30")
    assert b.cortante_y(q, GR50).rd == pytest.approx(0.60 * 2 * (20 - 4 * .63) * .63 * 34.5 / 1.10)
    c = sc.secao("TC 114,30 × 6,30")
    assert b.cortante_y(c, GR50).rd == pytest.approx(0.5 * 0.60 * 34.5 * c.area * 1e4 / 1.10)


# --- combinados e recusas -----------------------------------------------------------------------------------------
def test_interacao_e_b1():
    assert b.interacao(20, 100, 45, 100, 0) == pytest.approx(0.2 + 8 / 9 * 0.45)
    assert b.interacao(-10, 100, 45, 100, 5, 50) == pytest.approx(0.05 + 0.45 + 0.10)
    assert b.amplificacao_b1(100, 1000) == pytest.approx(1 / 0.9)
    assert b.amplificacao_b1(100, 1000, 50, 100, carga_no_vao=False) == 1.0       # Cm = 0,40
    assert b.amplificacao_b1(500, 1000, -100, 100, carga_no_vao=False) == pytest.approx(2.0)
    assert b.amplificacao_b1(-5, 1000) == 1.0
    with pytest.raises(b.NaoPrevisto):
        b.amplificacao_b1(1000, 1000)


def test_o_que_nao_esta_previsto_nao_da_numero():
    ue = sc.secao("Ue 150 × 60 × 20 × 3,00")
    for conta in (lambda: b.compressao(ue, A36, 2, 2), lambda: b.flexao_x(ue, A36, 2), lambda: b.cortante_y(ue, A36)):
        with pytest.raises(b.NaoPrevisto, match="14762"):
            conta()
    for s in (sc.secao('L 3" × 1/4"'), WT7X34, sc.secao_i(0.4, 0.2, 0.005, 0.01, b_inf=0.1)):
        with pytest.raises(b.NaoPrevisto):
            b.flexao_x(s, A36, 2)
