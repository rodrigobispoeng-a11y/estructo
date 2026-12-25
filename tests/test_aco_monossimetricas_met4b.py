"""MET.4b: seções de um eixo de simetria, barra composta e torção de tubos.

Oráculos: a teoria de flambagem lateral (Timoshenko e Gere, «Theory of Elastic Stability», cap. 6, com o parâmetro de
Wagner integrado chapa a chapa), a redução à fórmula de dupla simetria, e contas à mão com os números no teste."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aco import barras as ba
from estructo.aco import monossimetricas as mono
from estructo.aco import secoes as sc
from estructo.aco.materiais import E, G, aco

A36, GR50 = aco("ASTM A36"), aco("ASTM A572 Gr. 50")
I_MONO = replace(sc.secao_i(0.500, 0.250, 0.008, 0.016, b_inf=0.150, tf_inf=0.0125), soldado=True)
T_MESA = sc.secao_t(0.175, 0.170, 0.0072, 0.0116)


def _wagner(s, chapas) -> float:
    """βx = (1/Ix)·∫y·(x² + y²)dA − 2·y0, com y para cima a partir do centroide; faixas finas em y."""
    total, n = 0.0, 4000
    for largura, y0, y1 in chapas:
        dy = (y1 - y0) / n
        for k in range(n):
            y = y0 + (k + 0.5) * dy - s.yg
            total += y * (largura ** 3 / 12 + largura * y * y) * dy
    return total / s.ix - 2 * s.y0


def _mcr_teorico(s, lb: float, beta: float) -> float:
    """Momento uniforme; `beta` positivo quando a mesa maior está comprimida."""
    n = math.pi ** 2 * E * s.iy / lb ** 2
    return n * (beta / 2 + math.sqrt((beta / 2) ** 2 + (s.cw + G * s.j * lb ** 2 / (math.pi ** 2 * E)) / s.iy))


@pytest.mark.parametrize("em_cima", [True, False])
@pytest.mark.parametrize("lb", [8.0, 14.0])
def test_mcr_do_i_monossimetrico_contra_a_teoria(em_cima, lb):
    s = I_MONO
    beta = -_wagner(s, [(0.150, 0, 0.0125), (0.008, 0.0125, 0.484), (0.250, 0.484, 0.500)])
    mcr = mono.flexao_x(s, GR50, lb, 1.0, em_cima).passo("Mcr") / 1e3
    assert mcr == pytest.approx(_mcr_teorico(s, lb, beta if em_cima else -beta), rel=0.08)


T_ALTO = sc.secao_t(0.300, 0.150, 0.008, 0.0125)


@pytest.mark.parametrize("s, chapas", [(T_ALTO, [(0.008, 0, 0.2875), (0.150, 0.2875, 0.300)]),
                                       (T_MESA, [(0.0072, 0, 0.1634), (0.170, 0.1634, 0.175)])])
@pytest.mark.parametrize("mesa_comprimida", [True, False])
@pytest.mark.parametrize("lb", [2.0, 5.0])
def test_mcr_do_t_contra_a_teoria(s, chapas, mesa_comprimida, lb):
    """A norma usa um valor só no lugar de βx: 2,3 = (π/2)·√(E/G)·0,909, ou seja, βx = 0,909·d. Com ele a teoria dá o mesmo
    Mcr. O βx integrado destes dois T é menor (0,77·d e 0,65·d; Kitipornchai e Trahair, 1980: 0,9·d·(1 − (Iy/Ix)²)), então a
    norma passa da teoria com a mesa comprimida e fica abaixo com a alma comprimida (D-3046)."""
    beta, sinal = -_wagner(s, chapas), 1 if mesa_comprimida else -1
    mcr = ba.flexao_x(s, GR50, lb, 1.0, mesa_comprimida).passo("Mcr") / 1e3
    assert mcr == pytest.approx(_mcr_teorico(s, lb, sinal * 0.909 * s.h), rel=0.01)
    razao = mcr / _mcr_teorico(s, lb, sinal * beta)
    assert (razao > 1) is mesa_comprimida and abs(razao - 1) < 0.30


@pytest.mark.parametrize("lb", [0.0, 3.0, 5.0, 12.0])
def test_mesas_iguais_dao_a_formula_de_dupla_simetria(lb):
    """Com as duas mesas iguais, a conta do monossimétrico é a do I comum. ryTc não é ry, então só coincidem o Mcr, a
    plastificação e as flambagens locais; na transição a diferença fica pequena."""
    duplo = replace(sc.secao_i(0.400, 0.200, 0.008, 0.0125), soldado=True)
    igual = replace(duplo, mesas=((0.200, 0.0125), (0.200, 0.0125)))
    a, b = ba.flexao_x(duplo, GR50, lb), ba.flexao_x(igual, GR50, lb)
    assert b.rd == pytest.approx(a.rd, rel=0.03)
    if lb == 12.0:
        assert b.passo("Mcr") == pytest.approx(a.passo("Mcr"), rel=1e-6) and b.rd == pytest.approx(a.rd, rel=1e-6)


def test_i_monossimetrico_curto_plastifica():
    """Linha plástica à mão: A = 250·16 + 150·12,5 + 471,5·8 = 9.647 mm²; metade 4.823,5; a mesa de cima tem 4.000, faltam
    823,5/8 = 102,94 mm de alma; y = 484 − 102,94 = 381,06 mm da base."""
    s = I_MONO
    assert mono._linha_plastica(s) == pytest.approx(0.38106, abs=1e-5)
    zx = (4000 * (492 - 381.06) + 8 * 102.94 ** 2 / 2 + 8 * (381.06 - 12.5) ** 2 / 2 + 1875 * (381.06 - 6.25)) * 1e-9
    assert s.zx == pytest.approx(zx, rel=1e-4)
    r = ba.flexao_x(replace(s, tw=s.tw), A36, 0.0)
    assert r.rd <= zx * 250e3 / 1.10 * (1 + 1e-4)


def test_i_monossimetrico_fora_do_campo():
    s = replace(sc.secao_i(0.300, 0.300, 0.005, 0.020, b_inf=0.080, tf_inf=0.008), soldado=True)
    with pytest.raises(ba.NaoPrevisto):
        ba.flexao_x(s, GR50, 3.0)


def test_t_com_alma_comprimida_conta_a_mao():
    """d/tw = 175/7,2 = 24,31; √(E/fy) = 24,077; λy = 20,2; λr = 36,6: Mn = (1,43 − 0,515·24,31/24,077)·My = 0,910·My."""
    r = ba.flexao_x(T_MESA, GR50, 0.0, 1.0, False)
    my = T_MESA.ix / T_MESA.yg * 345e3
    assert r.rd == pytest.approx(0.9101 * my / 1.10, rel=1e-3) and r.modo == mono.FLA_T


def test_t_com_mesa_comprimida_passa_da_plastificacao_para_a_flt():
    curto, longo = (ba.flexao_x(T_MESA, GR50, lb) for lb in (0.5, 9.0))
    assert curto.modo in ("Plastificação da seção", "Limite de 1,50·W·fy") and curto.rd > longo.rd
    assert ba.flexao_x(T_MESA, GR50, 2.0, 1.0, False).rd < ba.flexao_x(T_MESA, GR50, 2.0, 1.0, True).rd


L2 = sc.secao_2l(0.0762, 0.0762, 0.00635, 0.008)


def test_propriedades_da_dupla_cantoneira_pelos_eixos_paralelos():
    um = sc.secao_l(0.0762, 0.0762, 0.00635)
    assert L2.area == pytest.approx(2 * um.area) and L2.ix == pytest.approx(2 * um.ix)
    assert L2.iy == pytest.approx(2 * (um.iy + um.area * (um.xg + 0.004) ** 2))
    assert L2.yg == pytest.approx(0.0762 - um.yg) and L2.rmin_componente == pytest.approx(um.rmin)
    assert L2.zy == pytest.approx(um.area * 2 * (um.xg + 0.004))


@pytest.mark.parametrize("aco_, b_t", [(A36, 76.2 / 6.35), (aco("ASTM A572 Gr. 65"), 76.2 / 6.35)])
def test_dupla_cantoneira_aba_comprimida(aco_, b_t):
    raiz = math.sqrt(200000 / aco_.fy)
    my = L2.ix / L2.yg * aco_.fy * 1e3
    fator = 1.5 if b_t <= 0.54 * raiz else 2.43 - 1.72 * b_t / raiz
    assert ba.flexao_x(L2, aco_, 0.0, 1.0, False).rd == pytest.approx(min(fator, 1.5, L2.zx * aco_.fy * 1e3 / my) * my / 1.10)


def test_dupla_cantoneira_flt_e_continua_no_encontro_das_expressoes():
    """Com My = Mcr as duas expressões de D.2.4 dão 0,75·My."""
    from scipy.optimize import brentq
    my = L2.ix / L2.yg * 250e3
    lb = brentq(lambda x: ba.flexao_x(L2, A36, x, 1.0, False).passo("Mcr") - my, 0.5, 40.0)
    for x in (lb * (1 - 1e-6), lb * (1 + 1e-6)):
        assert ba.flexao_x(L2, A36, x, 1.0, False).rd == pytest.approx(0.75 * my / 1.10, rel=1e-4)


def test_barra_composta_reduz_so_a_flambagem_que_corta_as_ligacoes():
    """2L 76 × 6,35, L = 3 m, ligações a cada 0,60 m: rmín = 1,50 cm, ℓ/rmín ≈ 40. Aperto normal:
    fator = (L/r)²/((L/r)² + (ℓ/rmín)²); com solda só entra 0,5·ℓ/rmín, e só acima de 40."""
    solda = mono.compressao_composta(L2, A36, 3.0, 3.0, 0.55)
    normal = mono.compressao_composta(L2, A36, 3.0, 3.0, 0.55, aperto_normal=True)
    ly, li = 3.0 / L2.ry, 0.55 / L2.rmin_componente
    assert li < 40 and solda.passo("Ne,m/Ne,0") == 1.0
    assert normal.passo("Ne,m/Ne,0") == pytest.approx(ly ** 2 / (ly ** 2 + li ** 2))
    assert dict(solda.modos)["Flexão em x"] == dict(normal.modos)["Flexão em x"]
    assert dict(solda.modos)["Flexo-torção"] > dict(normal.modos)["Flexo-torção"]
    longe = mono.compressao_composta(L2, A36, 4.0, 4.0, 0.9)
    lig = 0.9 / L2.rmin_componente
    assert longe.passo("Ne,m/Ne,0") == pytest.approx((4 / L2.ry) ** 2 / ((4 / L2.ry) ** 2 + (0.5 * lig) ** 2))


@pytest.mark.parametrize("l, entre, texto", [(3.0, 1.6, "3/4"), (1.0, 0.4, "duas ligações")])
def test_barra_composta_com_poucas_ligacoes(l, entre, texto):
    with pytest.raises(ba.NaoPrevisto, match=texto):
        mono.compressao_composta(L2, A36, l, l, entre)


def test_torcao_do_tubo_circular_escoa():
    """TC 114,30 × 6,30: WT = π·108²·6,3/2 = 115.427 mm³; 0,60·WT·fy/γ = 115,427e-6·0,60·250e3/1,10 = 15,74 kN·m."""
    r = mono.torcao(sc.secao("TC 114,30 × 6,30"), A36, 3.0)
    assert r.passo("WT") == pytest.approx(115.427, rel=1e-3) and r.rd == pytest.approx(15.74, rel=1e-3)


def test_torcao_do_tubo_retangular_a_mao():
    """TR 200 × 100 × 6,30: WT = 2·93,7·193,7·6,3 − 4,5·0,8584·6,3³ = 227.727 mm³; lado plano/t < 2,45·√(E/fy)."""
    r = mono.torcao(sc.secao("TR 200 × 100 × 6,30"), A36, 3.0)
    wt = 2 * 93.7 * 193.7 * 6.3 - 4.5 * (4 - math.pi) * 6.3 ** 3
    assert r.passo("WT") == pytest.approx(wt / 1e3) and r.rd == pytest.approx(0.6 * wt * 250 / 1.10 / 1e6)
    fino = mono.torcao(sc.secao_tubo_retangular(0.300, 0.100, 0.002), GR50, 3.0)
    assert fino.modo == "Instabilidade por torção"


def test_interacao_com_torcao():
    assert mono.interacao_com_torcao(0.3, 0.4, 0.1, 0.2) == pytest.approx(0.3 + 8 / 9 * 0.4)
    assert mono.interacao_com_torcao(0.3, 0.4, 0.1, 0.3) == pytest.approx(0.3 + 0.4 + 0.16)
