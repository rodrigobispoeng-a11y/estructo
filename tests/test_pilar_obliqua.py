"""U.6d — pilar-padrão em flexão composta oblíqua (15.8.3.3.5) e interação da 17.2.5 como comparação (D-222).

Oráculos: a curvatura aproximada aplicada à mão em cada direção (contas no próprio teste), a expressão da 17.2.5
calculada à mão, e uma propriedade geométrica independente do código: a superfície de ruína da seção retangular
duplamente simétrica é convexa e simétrica, então o segmento entre (MRd,xx, 0) e (0, MRd,yy) (17.2.5 com α = 1) fica
dentro dela, e cada ponto dele tem aproveitamento exato ≤ 1.
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import aproveitamento_n_constante
from estructo.pilares.obliqua import (
    METODO_CURVATURA,
    METODO_KAPPA_DIRETO,
    METODO_KAPPA_ITERATIVO,
    METODO_NM1R,
    DirecaoPilar,
    interacao_17_2_5,
    momentos_resistentes_eixos,
    segunda_ordem_obliqua,
    verificar_secoes,
)
from estructo.pilares.pilar_padrao import ForaDoDominio, acoplado_nm1r

B, H = 0.20, 0.50                     # B em x, H em y: a direção x (momento Mx) tem altura H
AC = B * H
FCD = 30_000 / 1.4
ND = 1000.0
LE = 3.0


def secao():
    return SecaoConcreto.retangular(Concreto(30), B, H,
                                    [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])


def direcoes(le=LE):
    lx, ly = le * math.sqrt(12) / H, le * math.sqrt(12) / B
    dx = DirecaoPilar(h=H, le=le, lam=lx, alfa_b=0.4, m1d_a=30.0, m_topo=30.0, m_base=-15.0)
    dy = DirecaoPilar(h=B, le=le, lam=ly, alfa_b=1.0, m1d_a=21.0, m_topo=-9.0, m_base=8.0)
    return dx, dy


def test_curvatura_nas_duas_direcoes_a_mao():
    # ν = 1000/(0,10·21428,57) = 0,46667
    # x (h = 0,50): 1/r = 0,005/(0,50·0,96667) = 0,010345 > 0,005/0,50 = 0,010 → 0,010
    #   M2 = 1000·3²/10·0,010 = 9,0; αb·M1 + M2 = 0,4·30 + 9 = 21 < M1d,A = 30 → Md,tot,x = 30
    # y (h = 0,20): 1/r = 0,005/(0,20·0,96667) = 0,025862 > 0,005/0,20 = 0,025 → 0,025
    #   M2 = 900·0,025 = 22,5; Md,tot,y = 1,0·21 + 22,5 = 43,5
    # sinais da seção intermediária: x pelo topo (+30), y pelo topo (−9, maior em módulo que +8) → (+30; −43,5)
    nu = ND / (AC * FCD)
    assert nu == pytest.approx(0.46667, abs=1e-5)
    dx, dy = direcoes()
    r = segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_CURVATURA)
    assert r.md_tot_x == pytest.approx(30.0, rel=1e-12)
    assert r.md_tot_y == pytest.approx(43.5, rel=1e-12)
    nomes = {s.nome: (s.mx, s.my) for s in r.secoes}
    assert nomes["topo"] == (30.0, -9.0)
    assert nomes["base"] == (-15.0, 8.0)
    assert nomes["intermediária"] == pytest.approx((30.0, -43.5), rel=1e-12)


def test_kappa_direto_igual_ao_iterativo_e_recusas():
    dx, dy = direcoes()
    it = segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_KAPPA_ITERATIVO)
    di = segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_KAPPA_DIRETO)
    assert di.md_tot_x == pytest.approx(it.md_tot_x, rel=1e-9)
    assert di.md_tot_y == pytest.approx(it.md_tot_y, rel=1e-9)
    # λy = 6·√12/0,20 = 103,9 > 90: a 15.8.3.3.5 exige λ ≤ 90 nas duas direções
    dx6, dy6 = direcoes(le=6.0)
    with pytest.raises(ForaDoDominio, match="λy"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx6, dir_y=dy6, metodo=METODO_CURVATURA)
    with pytest.raises(ForaDoDominio, match="retangular"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, retangular=False)
    with pytest.raises(ForaDoDominio, match="não simétrica"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, armadura_simetrica=False)
    with pytest.raises(ForaDoDominio, match="variável"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, secao_constante=False)
    with pytest.raises(ValueError, match="desconhecido"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo="outro")
    with pytest.raises(ValueError, match="seção armada"):
        segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_NM1R)


def test_nm1r_por_direcao_com_o_sentido_do_momento():
    # direção x com o momento dominante negativo: o acoplado tem de ser chamado com β = −π/2 (−Mx)
    s = secao()
    dx = DirecaoPilar(h=H, le=LE, lam=LE * math.sqrt(12) / H, alfa_b=1.0, m1d_a=40.0, m_topo=-40.0, m_base=-20.0)
    dy = DirecaoPilar(h=B, le=LE, lam=LE * math.sqrt(12) / B, alfa_b=1.0, m1d_a=21.0, m_topo=5.0, m_base=0.0)
    r = segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_NM1R, secao=s)
    ex = acoplado_nm1r(s, nd=ND, beta=-math.pi / 2, le=LE, lam=dx.lam, m1d_a=40.0, alfa_b=1.0).md_tot
    ey = acoplado_nm1r(s, nd=ND, beta=0.0, le=LE, lam=dy.lam, m1d_a=21.0, alfa_b=1.0).md_tot
    assert r.md_tot_x == pytest.approx(ex, rel=1e-9)
    assert r.md_tot_y == pytest.approx(ey, rel=1e-9)
    inter = [q for q in r.secoes if q.nome == "intermediária"][0]
    assert inter.mx < -40.0 and inter.my > 21.0


def test_interacao_17_2_5_a_mao():
    # (30/100)^1,2 + (40/80)^1,2 = e^(1,2·ln 0,3) + e^(1,2·ln 0,5) = 0,23580 + 0,43528 = 0,67108
    assert interacao_17_2_5(30.0, -40.0, 100.0, 80.0, 1.2) == pytest.approx(0.67108, abs=2e-5)
    assert interacao_17_2_5(30.0, 40.0, 100.0, 80.0) == pytest.approx(0.8, rel=1e-12)
    with pytest.raises(ValueError):
        interacao_17_2_5(1.0, 1.0, 0.0, 1.0)


def test_17_2_5_com_alfa_1_fica_dentro_da_superficie_exata():
    s = secao()
    mxx, myy = momentos_resistentes_eixos(s, ND)
    assert mxx > myy > 0.0                               # seção mais alta em y: resiste mais a Mx
    assert aproveitamento_n_constante(s, ND, mxx, 0.0) == pytest.approx(1.0, abs=1e-6)
    assert aproveitamento_n_constante(s, ND, 0.0, -myy) == pytest.approx(1.0, abs=1e-6)
    for t in (0.1, 0.3, 0.5, 0.7, 0.9):
        mx, my = t * mxx, (1.0 - t) * myy
        assert interacao_17_2_5(mx, my, mxx, myy, 1.0) == pytest.approx(1.0, rel=1e-12)
        assert aproveitamento_n_constante(s, ND, mx, my) <= 1.0 + 1e-6
    # as três seções da 15.8.3.3.5 verificadas na superfície exata
    dx, dy = direcoes()
    r = segunda_ordem_obliqua(nd=ND, ac=AC, fcd=FCD, dir_x=dx, dir_y=dy, metodo=METODO_CURVATURA)
    v = verificar_secoes(s, ND, r.secoes)
    assert [q.secao.nome for q in v] == ["topo", "base", "intermediária"]
    for q in v:
        assert q.aproveitamento == pytest.approx(aproveitamento_n_constante(s, ND, q.secao.mx, q.secao.my), rel=1e-12)
