"""VI.2b — pilares intermediários, de extremidade e de canto, camada C3 do plano de validação independente: exemplos
publicados (classe A) da cadeia completa do pilar (excentricidades, 2ª ordem local, fluência e armadura), conferidos
contra a NBR 6118:2023 com a Emenda 1:2026.

Fontes (cópia de trabalho na pasta privada do projeto, nunca no repositório; os dois livros são da época da
NBR 6118:2003):
- [A3] Araújo, J. M., *Curso de concreto armado*, v. 3, 3ª ed., Rio Grande: Dunas, 2010. Cap. 7, §7.4 (p. 159 a 177):
  exemplo 1 (pilar intermediário 20 × 50), exemplo 2 (extremidade 20 × 50), exemplo 3 (canto 25 × 50, Tabela 7.4.1).
- [CP] Carvalho, R. C. e Pinheiro, L. M., *Cálculo e detalhamento de estruturas usuais de concreto armado*, v. 2,
  São Paulo: Pini, 2009. Exemplos 5.11 (extremidade, p. 399 a 406) e 5.12 (canto, p. 408 a 416).

O que cada livro faz diferente da NBR 6118:2023 (classificado no D-661; nenhuma diferença é erro do motor):
1. [A3] usa o método do próprio autor (CEB-90): excentricidade acidental ea = ℓe/400 somada à inicial, com o mínimo
   e1,mín só como piso; 2ª ordem (curvatura aproximada) em toda direção, mesmo com λ < λ1; fluência para λ > 50 com
   Pe = π²·Ecs·Ic/ℓe² e Ecs = 0,85·21 500·((fck + 8)/10)^(1/3) MPa. A NBR 6118:2023 troca ea pelo M1d,mín
   (11.3.3.4.3), dispensa a 2ª ordem com λ < λ1 (15.8.2) e só exige a fluência com λ > 90 (15.8.4, Ne = 10·Eci·Ic/ℓe²).
2. [CP] 5.11 e 5.12 somam o desaprumo θ1·ℓ ao e1 no extremo e usam αb = 0,40 mesmo quando e1 < e1,mín; a 15.8.2 d)
   (já na 2003) manda αb = 1 nesse caso. Em 5.12 isso muda a dispensa na direção x (λx = 59 > λ1 = 35).
3. Áreas de aço: as hipóteses do livro (σcd, Es, áreas brutas) são reproduzidas no motor, como no VI.2; a forma do
   diagrama (bloco 0,8·x × parábola-retângulo) entra na tolerância ou no cálculo independente por células.

Tolerâncias fixadas antes de rodar (não mudam para o código passar):
- excentricidades do livro: 0,02 cm (o livro escreve com duas casas; ν arredondado a duas casas muda e2 em ~0,01 cm);
  o fcd = 1,4 kN/cm² que o [A3] arredonda é usado como está;
- área de flexão normal do [A3] (tabelas do Apêndice 1): 3 % (como no VI.2) + 1 % (σcd = 1,2 kN/cm² e μ arredondados
  pelo autor) = 4 %·Ac·σcd/fyd;
- área da oblíqua do [A3] (Apêndice 2, interpolada): 3 %·Ac·σcd/fyd com σcd = 0,80·fcd, e o cálculo independente por
  células a 1 % do momento;
- cadeia da NBR 6118:2023 (momentos de cada seção do lance), escrita à mão no teste: 1e-6 relativo.
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao.elu import aproveitamento_n_constante
from estructo.concreto.secao.materiais import PERFIL_2014
from estructo.pilares.calculadora import DadosPilar, lance_e_esforcos
from estructo.pilares.esbeltez import alfa_b, analisar_direcao, comprimento_equivalente, momento_minimo
from estructo.pilares.fluencia import excentricidade_fluencia, excentricidade_imperfeicao, theta1_local
from estructo.pilares.obliqua import METODO_CURVATURA
from estructo.pilares.pilar_padrao import (
    acoplado_nm1r,
    curvatura_aproximada,
    kappa_aproximado_direto,
    kappa_aproximado_iterativo,
)
from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao
from test_vi2_pilares_livros import (
    ES_ARAUJO,
    FYD,
    GAMA_C,
    _as_necessaria,
    _camadas,
    _normal_independente,
    _secao,
)

ND = 1200.0                    # kN: [A3] Fk = 857 kN, Fd = 1,4·857 = 1 200 kN (p. 160)
NK = 857.0
LE = 4.0                       # m, nas duas direções
FCD_A3 = 14_000.0              # kPa: o [A3] arredonda fcd = 2/1,4 para 1,4 kN/cm² (p. 160)
FCD = 20_000.0 / GAMA_C
PHI = 2.5                      # φ∞ do [A3]
ECS_A3 = 0.85 * 21_500.0 * ((20 + 8) / 10) ** (1 / 3)      # MPa, [A3] p. 160: 25 760 MPa
TOL_E = 0.0002                 # m (0,02 cm)


def _ecc_a3(ic, e_inicial):
    """Excentricidade de fluência do [A3] pelo motor (15.8.4): Ne = 10·Eci·Ic/ℓe² do motor vira o Pe = π²·Ecs·Ic/ℓe²
    do livro com Eci = π²/10·Ecs; Nsg = Fk, Msg/Nsg = e inicial, ea = ℓe/400 = 1 cm."""
    return excentricidade_fluencia(phi=PHI, eci=math.pi ** 2 / 10.0 * ECS_A3 * 1000.0, ic=ic, le=LE, ea=0.01,
                                   nsg=NK, msg=e_inicial * NK)


def _e2(h, ac, fcd=FCD_A3):
    """e2 da curvatura aproximada (15.8.3.3.2) pelo motor; o [A3] a aplica sem olhar λ1."""
    lam = LE * math.sqrt(12.0) / h
    return curvatura_aproximada(nd=ND, h=h, ac=ac, fcd=fcd, le=LE, lam=lam, m1d_a=0.0, alfa_b=1.0).m2 / ND


# ============================================================================ [A3] §7.4: peças da cadeia
@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
@pytest.mark.norma("NBR 6118", "15.8.4")
def test_araujo_7_4_exemplo_1_esbeltez_segunda_ordem_e_fluencia():
    """Ex. 1 (p. 160 a 163), pilar intermediário 20 × 50: λx = 69 (h = 20); ν = 1 200/(1 000·1,4) = 0,86;
    e2x = 400²/10·0,005/[(0,86 + 0,5)·20] = 2,94 cm; Pex = π²·2 576·33 333/400² = 5 297 kN;
    ecx = 1,0·[e^(2,5·857/(5 297 − 857)) − 1] = 0,62 cm; e1x,mín = 1,5 + 0,03·20 = 2,1 cm; direção y: e2y = 1,18 cm."""
    rx = analisar_direcao(nd=ND, m_topo=0.0, m_base=0.0, h=0.20, inercia=0.50 * 0.20 ** 3 / 12, area=0.10, le=LE,
                          fcd=FCD)
    assert rx.lam == pytest.approx(69.0, abs=0.5)
    assert rx.m1d_min / ND == pytest.approx(0.021, rel=1e-12)
    assert _e2(0.20, 0.10) == pytest.approx(0.0294, abs=TOL_E)
    assert _e2(0.50, 0.10) == pytest.approx(0.0118, abs=TOL_E)
    f = _ecc_a3(0.50 * 0.20 ** 3 / 12, 0.0)
    assert f.ne == pytest.approx(5297.0, rel=0.001)
    assert f.ecc == pytest.approx(0.0062, abs=TOL_E)
    assert ECS_A3 == pytest.approx(25_760.0, rel=0.001)


@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "15.8.4")
def test_araujo_7_4_exemplo_2_extremidade_alfa_b_e_fluencia():
    """Ex. 2 (p. 166 a 169), extremidade 20 × 50, momentos de serviço 20 (topo) e −15 kN·m (base, curvatura dupla):
    eia = 2,33 cm, eib = −1,75 cm; seção intermediária e = máx(0,6·2,33 − 0,4·1,75; 0,4·2,33) = 0,93 cm, que é
    αb·eia com o αb da 15.8.2 (0,6 − 0,3 = 0,3 → limite 0,40); ecx = (0,93 + 1)·0,620 = 1,20 cm."""
    ab = alfa_b(1.4 * 20.0, -1.4 * 15.0)
    assert ab == pytest.approx(0.40, rel=1e-12)
    e_ia = 20.0 / NK
    assert e_ia == pytest.approx(0.0233, abs=0.00005)
    assert ab * e_ia == pytest.approx(0.0093, abs=0.00005)
    f = _ecc_a3(0.50 * 0.20 ** 3 / 12, 0.0093)
    assert f.ecc == pytest.approx(0.0120, abs=TOL_E)
    # excentricidade total do livro na seção intermediária: 2,1 + 2,94 + 1,20 = 6,24 cm
    assert max(0.0093 + 0.01, 0.021) + _e2(0.20, 0.10) + f.ecc == pytest.approx(0.0624, abs=TOL_E)


# Tabela 7.4.1 (p. 175): ex/hx e ey/hy das seis situações de cálculo do pilar de canto 25 (x) × 50 (y), momentos de
# serviço 20/−15 kN·m (x) e 40/−20 kN·m (y). As colunas em cm da tabela escaneada não se leem bem; as razões e/h
# (mesmos números divididos por 25 e por 50) são o oráculo.
ARAUJO_7_4_1 = {
    1: (0.1332, 0.0932),
    2: (0.0932, 0.1132),
    3: (0.1100, 0.0466),
    4: (0.0700, 0.0666),
    5: (0.2172, 0.0372),
    6: (0.0372, 0.0868),
}


@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "11.3.3.4.3")
def test_araujo_7_4_exemplo_3_canto_tabela_7_4_1():
    """Ex. 3 (p. 170 a 175): as seis situações de cálculo montadas com as peças do motor (αb, M1d,mín, e2 da
    curvatura aproximada, ecc da 15.8.4 com o Pe do livro) e a regra do [A3] (e1 = máx(ei + ea; e1,mín))."""
    hx, hy, ea = 0.25, 0.50, 0.01
    ac = hx * hy
    e_t = (20.0 / NK, 40.0 / NK)                   # topo: 2,33 e 4,66 cm
    e_b = (-15.0 / NK, -20.0 / NK)                 # base: −1,75 e −2,33 cm
    e_min = (momento_minimo(ND, hx) / ND, momento_minimo(ND, hy) / ND)       # 2,25 e 3,00 cm
    assert e_min == pytest.approx((0.0225, 0.0300), rel=1e-12)
    e_i = tuple(alfa_b(1.4 * 20.0 * a, 1.4 * 20.0 * b) * a for a, b in zip(e_t, e_b))   # 0,93 e 1,86 cm
    assert e_i == pytest.approx((0.0093, 0.0187), abs=0.00005)
    e2x = _e2(hx, ac)                              # 2,69 cm
    e2y = _e2(hy, ac)                              # 1,34 cm
    ecx = _ecc_a3(hy * hx ** 3 / 12, e_i[0]).ecc   # 0,49 cm (Pex = 10 345 kN); ecy = 0 (λy = 27 < 50)
    assert e2x == pytest.approx(0.0269, abs=TOL_E)
    assert e2y == pytest.approx(0.0134, abs=TOL_E)
    assert ecx == pytest.approx(0.0049, abs=TOL_E)
    calc = {
        1: (max(e_t[0] + ea, e_min[0]), e_t[1]),
        2: (e_t[0], max(e_t[1] + ea, e_min[1])),
        3: (max(abs(e_b[0]) + ea, e_min[0]), abs(e_b[1])),
        4: (abs(e_b[0]), max(abs(e_b[1]) + ea, e_min[1])),
        5: (max(e_i[0] + ea, e_min[0]) + e2x + ecx, e_i[1]),
        6: (e_i[0], max(e_i[1] + ea, e_min[1]) + e2y),
    }
    for sit, (ex, ey) in calc.items():
        rx, ry = ARAUJO_7_4_1[sit]
        assert ex / hx == pytest.approx(rx, abs=0.0015), (sit, ex / hx, rx)      # 0,02 cm em 25 cm → 0,0008
        assert ey / hy == pytest.approx(ry, abs=0.0015), (sit, ey / hy, ry)
    # a situação 5 é a crítica (p. 176): maior ex/hx, a que vai ao dimensionamento
    assert max(calc, key=lambda s: calc[s][0] / hx) == 5


# ============================================================================ [A3] §7.4: armaduras
def _area_normal(b, h, camadas, md):
    pos = _camadas(b, h, 0.04, camadas)
    return _as_necessaria(lambda a: _secao(b, h, 20, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2014),
                          ND, md, 0.0)


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("caso, b, h, camadas, md, as_cm2", [
    ("ex. 1, direção x (p. 163)", 0.50, 0.20, 2, ND * 0.0566, 25.67),
    ("ex. 1, direção y (p. 165)", 0.20, 0.50, 4, ND * 0.0418, 5.80),
    ("ex. 2, direção x (p. 168)", 0.50, 0.20, 2, ND * 0.0624, 29.00),
    ("ex. 2, direção y (p. 169)", 0.20, 0.50, 5, ND * 0.0418, 6.07),
])
def test_araujo_7_4_armadura_flexao_normal(caso, b, h, camadas, md, as_cm2):
    """Hipóteses do [A3] no motor (σcd = 0,85·fcd, Es = 200 GPa, áreas brutas, camadas a 4 cm das faces); `b` é a
    largura e `h` a altura no plano do momento."""
    calc = _area_normal(b, h, camadas, md)
    tol = 0.04 * b * h * 0.85 * FCD / FYD
    assert calc == pytest.approx(as_cm2 * 1e-4, abs=tol), (caso, calc * 1e4, as_cm2, tol * 1e4)


def test_araujo_7_4_exemplo_1_direcao_x_calculo_independente():
    """N versões no caso de maior área: o cálculo independente do VI.2 com o bloco retangular do livro dá a área
    do livro dentro de 1 % (25,92 × 25,67 cm²: σcd e μ arredondados pelo autor)."""
    indep = _normal_independente(ND, ND * 0.0566, 0.50, 0.20, 0.04, 20, es=ES_ARAUJO * 1.0, diagrama="retangulo")
    assert indep == pytest.approx(25.67e-4, rel=0.015)


POS_A3_CANTO = [(x, y) for x in (-0.085, 0.085) for y in (-0.21, -0.07, 0.07, 0.21)]   # 8 barras, fig. 7.4.10


def _obliqua_independente(a_s, nd, mx, my, diagrama, b, h, pos, *, sigma_frac=0.80, celulas=(125, 250)):
    """|M| resistente na direção de (Mx, My) com N = nd, área total a_s em barras iguais nas `pos`, escrito a partir
    da NBR 6118:2023, 17.2.2 (pivôs medidos na normal à linha neutra), sem o núcleo de seção do Estructo: concreto
    em células, bloco 0,8·x0 ("retangulo", o do [A3]) ou parábola-retângulo ("parabola", o do motor), σcd =
    sigma_frac·fcd, Es = 200 GPa, áreas brutas. Generaliza o cálculo do VI.2 (seção 20 × 40) para qualquer
    retângulo."""
    import numpy as np
    from scipy.optimize import brentq

    nxc, nyc = celulas
    xs = (np.arange(nxc) + 0.5) / nxc * b - b / 2
    ys = (np.arange(nyc) + 0.5) / nyc * h - h / 2
    gx, gy = np.meshgrid(xs, ys)
    da = b * h / gx.size
    sc = sigma_frac * FCD
    es = ES_ARAUJO * 1000.0

    def esforcos(alfa, x0):
        c, s_ = math.cos(alfa), math.sin(alfa)
        cantos = [px * b / 2 * c + py * h / 2 * s_ for px in (-1, 1) for py in (-1, 1)]
        topo, altura = max(cantos), max(cantos) - min(cantos)
        prof = topo - (gx * c + gy * s_)
        pb = [topo - (x * c + y * s_) for x, y in pos]
        dbar = max(pb)
        if x0 <= 0.0035 / 0.0135 * dbar:
            k = 0.010 / (dbar - x0)
        elif x0 <= altura:
            k = 0.0035 / x0
        else:
            k = 0.002 / (x0 - 3.0 * altura / 7.0)
        if diagrama == "retangulo":
            sig = np.where(prof <= 0.8 * x0, sc, 0.0)
        else:
            e = k * (x0 - prof) * 1000.0
            sig = np.where(e <= 0.0, 0.0, np.where(e >= 2.0, sc, sc * (1.0 - (1.0 - e / 2.0) ** 2)))
        n_, mx_, my_ = float(sig.sum()) * da, float((sig * gy).sum()) * da, float((sig * gx).sum()) * da
        for (bx, by), p in zip(pos, pb):
            f = max(-FYD, min(FYD, k * (x0 - p) * es)) * a_s / len(pos)
            n_, mx_, my_ = n_ + f, mx_ + f * by, my_ + f * bx
        return n_, mx_, my_

    def ponto(alfa):
        x0 = brentq(lambda x: esforcos(alfa, x)[0] - nd, 1e-5, 20.0, xtol=1e-12)
        return esforcos(alfa, x0)

    beta = math.atan2(mx, my)

    def dif(alfa):
        _, mx_, my_ = ponto(alfa)
        return math.remainder(math.atan2(mx_, my_) - beta, 2.0 * math.pi)

    alfas = np.linspace(0.0, 2.0 * math.pi, 73)
    ds = [dif(a) for a in alfas]
    for k in range(len(alfas) - 1):
        if ds[k] == 0.0 or (ds[k] * ds[k + 1] < 0.0 and abs(ds[k] - ds[k + 1]) < math.pi):
            alfa = alfas[k] if ds[k] == 0.0 else brentq(dif, alfas[k], alfas[k + 1], xtol=1e-12)
            _, mx_, my_ = ponto(alfa)
            return math.hypot(mx_, my_)
    raise AssertionError("direção não encontrada")


@pytest.mark.norma("NBR 6118", "17.2.5")
def test_araujo_7_4_exemplo_3_canto_flexao_obliqua():
    """Ex. 3, situação 5 (p. 176 e 177): Nd = 1 200 kN, Mxd = 1 200·5,43 = 65,16 kN·m (braço x → My do núcleo) e
    Myd = 1 200·1,86 = 22,32 kN·m (→ Mx), σcd = 0,80·fcd, 8 barras (4 por face de 50 cm, d' = 4 cm): ω = 0,44 →
    As = 14,17 cm² (8φ16, 16,08 cm²).
    a) motor nas hipóteses do livro dentro de 3 %·Ac·σcd/fyd da área do livro;
    b) N versões: o cálculo independente com o parábola-retângulo e a área do motor resiste ao momento a 1 %;
    c) o bloco retangular do livro com a área do livro resiste a pelo menos o momento pedido (leitura de tabela a
       favor da segurança: μx = 0,186 arredondado para 0,19)."""
    my, mx = 65.16, 22.32
    m = math.hypot(mx, my)
    motor = _as_necessaria(lambda a: _secao(0.25, 0.50, 20, POS_A3_CANTO, a, sigma_frac=0.80, es=ES_ARAUJO,
                                            descontar=False, norma=PERFIL_2014), ND, mx, my)
    tol = 0.03 * 0.25 * 0.50 * 0.80 * FCD / FYD
    assert motor == pytest.approx(14.17e-4, abs=tol), (motor * 1e4, tol * 1e4)
    assert _obliqua_independente(motor, ND, mx, my, "parabola", 0.25, 0.50, POS_A3_CANTO) == pytest.approx(m, rel=0.01)
    assert _obliqua_independente(14.17e-4, ND, mx, my, "retangulo", 0.25, 0.50, POS_A3_CANTO) >= m


# ============================================================================ [A3] §7.4 pela NBR 6118:2023
def _secoes_2023(b, h, **momentos):
    """Seções do lance pelo motor (`analisar_lance_pilar_padrao`, curvatura aproximada), seção sem barras: só os
    momentos interessam aqui. Momentos de cálculo na convenção da calculadora (`DadosPilar`)."""
    d = DadosPilar(b=b, h=h, comprimento=LE, le_x=LE, le_y=LE, fck=20, n=ND, **momentos)
    lance, esf = lance_e_esforcos(d)
    secoes, _ = analisar_lance_pilar_padrao(lance, esf, 0.0, metodo=METODO_CURVATURA, verificar=False)
    return secoes


def _por_estacao(secoes):
    out = {}
    for s in secoes:
        out.setdefault(s.estacao, []).append(s)
    return out


def _m2_nbr(h, ac):
    """M2 da curvatura aproximada (15.8.3.3.2) à mão: Nd·ℓe²/10·0,005/[h·(ν + 0,5)], ν = Nd/(Ac·fcd), 1/r ≤ 0,005/h."""
    nu = ND / (ac * FCD)
    return ND * LE ** 2 / 10.0 * min(0.005 / (h * (nu + 0.5)), 0.005 / h)


def _area_2023(b, h, pos, secoes):
    """Menor área (barras iguais nas `pos`, norma atual: parábola-retângulo, Es = 210 GPa, desconto do concreto) que
    atende a todas as `secoes`."""
    lo, hi = 1e-5, 0.02
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        sec = _secao(b, h, 20, pos, mid)
        if max(aproveitamento_n_constante(sec, s.n, s.mx, s.my) for s in secoes) <= 1.0:
            hi = mid
        else:
            lo = mid
    return hi


POS_A3_EX1 = [(x, -0.21 + k * 0.14) for x in (-0.06, 0.06) for k in range(4)]      # 8 barras, fig. 7.4.3


@pytest.mark.norma("NBR 6118", "11.3.3.4.3")
@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
def test_araujo_7_4_exemplos_1_e_2_pela_norma_atual():
    """Ex. 1 e 2 pela NBR 6118:2023, momentos escritos à mão (seção 20 (x) × 50 (y), ℓe = 4 m, Nd = 1 200 kN):
    - direção de h = 20 (My do núcleo): λ = 69,3; M1d,mín = 1 200·0,021 = 25,2; M2 = 35,82 kN·m (ν = 0,84).
      Ex. 1 (sem momento): αb = 1, λ1 = 35, Md,tot = 25,2 + 35,82 = 61,02. Ex. 2 (28 e −21 kN·m): M1d,A = 28 >
      25,2, αb = 0,40, λ1 = (25 + 12,5·0,117)/0,4 = 66 < 69,3: Md,tot = máx(0,4·28 + 35,82; 28) = 47,02.
    - direção de h = 50 (Mx): λ = 27,7 < 35, dispensa: M1d,mín = 1 200·0,03 = 36.
    - envoltória mínima com 2ª ordem (11.3.3.4.3 e 15.3.2): eixos 36 (Mx) e 61,02 (My) nos dois exemplos.
    O motor põe os dois Md,tot juntos na seção intermediária (hipótese conservadora da D-227, U.6d: mínimos
    simultâneos), além da envoltória.
    Comparação com o livro (sentido conferido, valores no D-661): o ex. 2 pela norma atual pede menos aço que o
    livro (29,00 cm²: ea, fluência com λ > 50); no ex. 1 a hipótese dos mínimos simultâneos do motor passa o livro
    (25,67 cm²), e só a envoltória elíptica ficaria abaixo dele."""
    m2 = _m2_nbr(0.20, 0.10)
    assert m2 == pytest.approx(35.82, abs=0.01)
    ex1 = _por_estacao(_secoes_2023(0.20, 0.50))
    ex2 = _por_estacao(_secoes_2023(0.20, 0.50, my_topo=28.0, my_base=-21.0))
    (i1,), (i2,) = ex1["intermediaria"], ex2["intermediaria"]
    assert (abs(i1.mx), abs(i1.my)) == pytest.approx((36.0, 25.2 + m2), rel=1e-6)
    assert (abs(i2.mx), abs(i2.my)) == pytest.approx((36.0, max(0.4 * 28.0 + m2, 28.0)), rel=1e-6)
    for env in (ex1["envoltoria_minima"], ex2["envoltoria_minima"]):
        assert max(abs(s.mx) for s in env) == pytest.approx(36.0, rel=1e-6)
        assert max(abs(s.my) for s in env) == pytest.approx(25.2 + m2, rel=1e-6)
    a1 = _area_2023(0.20, 0.50, POS_A3_EX1, [s for v in ex1.values() for s in v])
    a1_env = _area_2023(0.20, 0.50, POS_A3_EX1, ex1["envoltoria_minima"])
    a2 = _area_2023(0.20, 0.50, POS_A3_EX1, [s for v in ex2.values() for s in v])
    assert a2 == pytest.approx(a1_env, rel=1e-6)          # no ex. 2 governa a envoltória, igual à do ex. 1
    assert a2 < 29.00e-4
    assert a1_env < 25.67e-4 < a1
    # N versões no ponto do eixo da envoltória (My = 61,02, Mx = 0): núcleo × cálculo independente do VI.2, com as
    # mesmas hipóteses (parábola-retângulo, Es = 210 GPa, áreas brutas), 0,5 % da capacidade do concreto em aço
    eixo = _as_necessaria(lambda a: _secao(0.50, 0.20, 20, _camadas(0.50, 0.20, 0.04, 2), a, descontar=False),
                          ND, 25.2 + m2, 0.0)
    indep = _normal_independente(ND, 25.2 + m2, 0.50, 0.20, 0.04, 20, diagrama="parabola")
    assert eixo == pytest.approx(indep, abs=0.005 * 0.10 * 0.85 * FCD / FYD)


@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "15.8.4")
def test_araujo_7_4_exemplo_3_canto_pela_norma_atual():
    """Ex. 3 pela NBR 6118:2023 (25 (x) × 50 (y), momentos de cálculo 28/−21 e 56/−28 kN·m):
    - h = 25 (My): λ = 55,4; M1d,A = 28 > M1d,mín = 27; αb = 0,40; λ1 = (25 + 12,5·0,0933)/0,4 = 65,4 > λ: dispensa;
    - h = 50 (Mx): λ = 27,7; M1d,A = 56 > 36; αb = 0,40; λ1 = 65,4: dispensa;
    - sem 2ª ordem não há fluência (a 15.8.4 só a exige com λ > 90); a seção intermediária fica com M1d,A (28 e 56,
      sem o αb: hipótese conservadora do motor) e coincide com o topo.
    O livro, pelo método do autor, soma e2 = 2,69 cm e ecc = 0,49 cm na direção x e chega a 14,17 cm²; pela norma
    atual a área cai para perto da mínima (D-661)."""
    secs = _por_estacao(_secoes_2023(0.25, 0.50, my_topo=28.0, my_base=-21.0, mx_topo=56.0, mx_base=-28.0))
    rx = analisar_direcao(nd=ND, m_topo=28.0, m_base=-21.0, h=0.25, inercia=0.50 * 0.25 ** 3 / 12, area=0.125, le=LE,
                          fcd=FCD)
    assert rx.lam == pytest.approx(55.4, abs=0.05)
    assert rx.lambda_1 == pytest.approx((25 + 12.5 * 28.0 / ND / 0.25) / 0.4, rel=1e-9)
    assert rx.dispensa
    (topo,), (inter,) = secs["topo"], secs["intermediaria"]
    assert (abs(topo.mx), abs(topo.my)) == pytest.approx((56.0, 28.0), rel=1e-9)
    assert (abs(inter.mx), abs(inter.my)) == pytest.approx((56.0, 28.0), rel=1e-9)
    env = secs["envoltoria_minima"]
    assert max(abs(s.mx) for s in env) == pytest.approx(36.0, rel=1e-6)
    assert max(abs(s.my) for s in env) == pytest.approx(27.0, rel=1e-6)
    area = _area_2023(0.25, 0.50, POS_A3_CANTO, [s for v in secs.values() for s in v])
    assert area < 0.5 * 14.17e-4
    # N versões na seção que governa (topo): o cálculo independente (parábola-retângulo, 0,85·fcd, áreas brutas)
    # com a área do motor nas mesmas hipóteses resiste ao momento a 1 %
    bruta = _as_necessaria(lambda a: _secao(0.25, 0.50, 20, POS_A3_CANTO, a, es=ES_ARAUJO, descontar=False),
                           ND, 56.0, 28.0)
    assert _obliqua_independente(bruta, ND, 56.0, 28.0, "parabola", 0.25, 0.50, POS_A3_CANTO,
                                 sigma_frac=0.85) == pytest.approx(math.hypot(56.0, 28.0), rel=0.01)


# ============================================================================ [CP] 5.11 e 5.12
NK_CP = 816.0
ND_CP = 1.4 * NK_CP


@pytest.mark.norma("NBR 6118", "15.6")
@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "11.3.3.4.1")
def test_carvalho_pinheiro_5_11_extremidade():
    """Ex. 5.11 (p. 399 a 406): P1 20 × 40 (40 na direção x da viga V101), fck = 20, ℓ0 = 3,20 m, viga 30 cm de
    altura, ℓ = 3,50 m, Nk = 816 kN; M1 = 14,0 kN·m no topo e na base (curvatura dupla), e1x = 1,71 cm.
    - y (h = 20): ℓey = 3,20 + 0,20 = 3,40 m, λy = 59 > 35; ν = 1,0; e2y = 3,4²/10·0,005/(1,5·0,20) = 1,93 cm;
    - x (h = 40): ℓex = mín(3,60; 3,50) = 3,50 m, λx = 30; λ1x = (25 + 12,5·1,71/40)/0,4 = 64: dispensa;
    - θ1 = 1/(100·√3,5) = 1/187 → 1/200; ea no extremo θ1·ℓ = 1,75 cm, no meio 0,875 cm;
    - e1x,mín = 2,7 cm, e1y,mín = 2,1 cm; situação 4 (oblíqua no meio): ex = 0,4·1,71 = 0,68 cm,
      ey = 0,875 + 1,93 = 2,805 cm."""
    fcd = 20_000 / 1.4
    assert comprimento_equivalente(3.20, 0.20, 3.50) == pytest.approx(3.40)
    assert comprimento_equivalente(3.20, 0.40, 3.50) == pytest.approx(3.50)
    ry = analisar_direcao(nd=ND_CP, m_topo=0.0, m_base=0.0, h=0.20, inercia=0.40 * 0.20 ** 3 / 12, area=0.08,
                          le=3.40, fcd=fcd)
    assert ry.lam == pytest.approx(59.0, abs=0.5) and not ry.dispensa
    cy = curvatura_aproximada(nd=ND_CP, h=0.20, ac=0.08, fcd=fcd, le=3.40, lam=ry.lam, m1d_a=0.0, alfa_b=1.0)
    assert cy.nu == pytest.approx(1.0, abs=0.005)
    assert cy.m2 / ND_CP == pytest.approx(0.0193, abs=TOL_E)
    m1 = 1.4 * 14.0
    rx = analisar_direcao(nd=ND_CP, m_topo=m1, m_base=-m1, h=0.40, inercia=0.20 * 0.40 ** 3 / 12, area=0.08,
                          le=3.50, fcd=fcd)
    assert rx.lam == pytest.approx(30.0, abs=0.5)
    assert rx.dispensa
    # o livro usa αb = 0,40 (λ1 = 64); como e1x = 1,71 < e1x,mín = 2,7 cm, a 15.8.2 d) dá αb = 1 e λ1 = 35 (D-661):
    # a dispensa não muda (λx = 30 < 35)
    assert rx.alfa_b == 1.0 and rx.lambda_1 == 35.0
    assert (25 + 12.5 * (14.0 / NK_CP) / 0.40) / 0.4 == pytest.approx(64.0, abs=0.5)
    assert momento_minimo(ND_CP, 0.40) / ND_CP == pytest.approx(0.027, rel=1e-12)
    assert momento_minimo(ND_CP, 0.20) / ND_CP == pytest.approx(0.021, rel=1e-12)
    assert theta1_local(3.5) == pytest.approx(1 / 200, rel=1e-12)
    assert theta1_local(3.5) * 3.5 == pytest.approx(0.0175, rel=1e-12)
    assert excentricidade_imperfeicao(3.5) == pytest.approx(0.00875, rel=1e-12)
    assert 0.4 * 14.0 / NK_CP == pytest.approx(0.0068, abs=TOL_E)      # o livro usa e1x = 1,71 já arredondado
    assert excentricidade_imperfeicao(3.5) + cy.m2 / ND_CP == pytest.approx(0.02805, abs=TOL_E)


@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
def test_carvalho_pinheiro_5_12_canto_caso_d_do_alfa_b():
    """Ex. 5.12 (p. 408 a 416): P1 20 (x) × 40 (y), ℓ0x = 3,20 m (viga V101 de 30), ℓ0y = 3,00 m (V103 de 50),
    Nk = 816 kN; M1x = 12,11 kN·m (e1x = 1,48 cm), M1y = 12,81 kN·m (e1y = 1,57 cm), curvatura dupla.
    Livro: ℓex = 3,40 m, λx = 59, λ1x = (25 + 12,5·1,48/20)/0,4 = 65 → sem 2ª ordem; ℓey = 3,40 m, λy = 29,
    λ1y = 64 → sem 2ª ordem; e1x,mín = 2,1 cm, e1y,mín = 2,7 cm.
    DIVERGÊNCIA DO LIVRO (D-661): e1x = 1,48 < e1x,mín = 2,1 cm, então vale a 15.8.2 d) (já na NBR 6118:2003):
    αb = 1, λ1x = 35 < 59 e a 2ª ordem na direção x é obrigatória: e2x = 3,4²/10·0,005/(1,5·0,20) = 1,93 cm, que o
    livro deixa de fora. O motor (leitura padrão da D-227: só o maior extremo abaixo do mínimo) aplica o caso d)."""
    fcd = 20_000 / 1.4
    assert comprimento_equivalente(3.20, 0.20, 3.50) == pytest.approx(3.40)
    assert comprimento_equivalente(3.00, 0.40, 3.50) == pytest.approx(3.40)
    m1x, m1y = 1.4 * 12.11, 1.4 * 12.81
    rx = analisar_direcao(nd=ND_CP, m_topo=m1x, m_base=-m1x, h=0.20, inercia=0.40 * 0.20 ** 3 / 12, area=0.08,
                          le=3.40, fcd=fcd)
    ry = analisar_direcao(nd=ND_CP, m_topo=m1y, m_base=-m1y, h=0.40, inercia=0.20 * 0.40 ** 3 / 12, area=0.08,
                          le=3.40, fcd=fcd)
    assert rx.lam == pytest.approx(59.0, abs=0.5)
    assert ry.lam == pytest.approx(29.0, abs=0.5)
    assert (25 + 12.5 * (12.11 / NK_CP) / 0.20) / 0.4 == pytest.approx(65.0, abs=0.5)      # λ1x do livro
    assert (25 + 12.5 * (12.81 / NK_CP) / 0.40) / 0.4 == pytest.approx(64.0, abs=0.5)      # λ1y do livro
    assert rx.m1d_min / ND_CP == pytest.approx(0.021, rel=1e-12)
    assert ry.m1d_min / ND_CP == pytest.approx(0.027, rel=1e-12)
    # norma (caso d): αb = 1 nas duas direções; x passa a pedir 2ª ordem, y continua dispensada
    assert rx.alfa_b == 1.0 and rx.lambda_1 == 35.0 and not rx.dispensa
    assert ry.alfa_b == 1.0 and ry.lambda_1 == 35.0 and ry.dispensa
    cx = curvatura_aproximada(nd=ND_CP, h=0.20, ac=0.08, fcd=fcd, le=3.40, lam=rx.lam, m1d_a=rx.m1d_a,
                              alfa_b=rx.alfa_b)
    assert cx.m2 / ND_CP == pytest.approx(0.0193, abs=TOL_E)
    assert cx.md_tot / ND_CP == pytest.approx(0.021 + 0.0193, abs=TOL_E)


# ============================================================================ [CP] 5.4 e 5.5: κ aproximado e esbelto
@pytest.mark.norma("NBR 6118", "15.8.3.3.3")
@pytest.mark.norma("NBR 6118", "11.3.3.4.1")
def test_carvalho_pinheiro_5_4_kappa_aproximado():
    """Ex. 5.4 (p. 368 e 369): o pilar 12 × 30 do ex. 5.3 (Nd = 378 kN com γn = 1,35, fck = 20) pela rigidez κ
    aproximada, direção x: ℓex = 2,90 m, λx = 84 (o livro arredonda), e1 = 0,018 m; expressão 5.29 do livro, com
    k1 = 1 − λ²/3 840 = −0,8375: e2 = [√(k1²h² + 10·e1·h·(2 − k1) + 25·e1²) − 5·e1 − k1·h]/10 = 0,0292 m (a raiz
    da equação do 2º grau da 15.8.3.3.3 em e = Md,tot/Nd, menos e1). Desaprumo local: θ1 = 1/(100·√2,9) = 1/170 →
    1/200, ea = 2,90/2/200 = 0,00725 m. O motor (forma iterativa, que aceita o λ arredondado do livro) dá o mesmo e2."""
    nd, h, e1 = 378.0, 0.12, 0.018
    r = kappa_aproximado_iterativo(nd=nd, h=h, ac=0.12 * 0.30, fcd=20_000 / 1.4, lam=84.0, m1d_a=nd * e1, alfa_b=1.0)
    assert r.md_tot / nd - e1 == pytest.approx(0.0292, abs=0.00005)
    k1 = 1.0 - 84.0 ** 2 / 3840.0
    assert k1 == pytest.approx(-0.8375, abs=1e-4)
    livro = (math.sqrt(k1 ** 2 * h ** 2 + 10 * e1 * h * (2 - k1) + 25 * e1 ** 2) - 5 * e1 - k1 * h) / 10
    assert r.md_tot / nd - e1 == pytest.approx(livro, rel=1e-9)
    # o λ do motor (sem arredondar, 83,7) muda e2 em 0,03 cm; κ direto e iterativo coincidem
    lam = 2.90 * math.sqrt(12.0) / h
    d = kappa_aproximado_direto(nd=nd, h=h, ac=0.036, fcd=20_000 / 1.4, le=2.90, lam=lam, m1d_a=nd * e1, alfa_b=1.0)
    i = kappa_aproximado_iterativo(nd=nd, h=h, ac=0.036, fcd=20_000 / 1.4, lam=lam, m1d_a=nd * e1, alfa_b=1.0)
    assert d.md_tot == pytest.approx(i.md_tot, rel=1e-9)
    assert 0.0 < 0.0292 - (d.md_tot / nd - e1) < 0.0003
    assert excentricidade_imperfeicao(2.90) == pytest.approx(0.00725, rel=1e-12)


def _md_tot_nm1r_independente(a_s, *, nd, m1, le, b, h, d_linha, fck, sigma_pico_frac, gama_f3):
    """Cálculo independente do pilar-padrão acoplado a N-M-1/r (15.8.3.3.4), sem o núcleo do Estructo: seção b × h
    com a_s em 4 barras nos cantos (áreas brutas), concreto em 400 faixas com parábola-retângulo de pico
    sigma_pico_frac·fcd, aço bilinear (210 GPa); curva M(1/r) com N = Nd/γf3; equilíbrio M = M1 + Nd·ℓe²/10·1/r(M/γf3)
    pela menor raiz no ramo ascendente da curva. Devolve None se não houver equilíbrio (instabilidade)."""
    import numpy as np
    from scipy.optimize import brentq

    fcd = fck * 1000.0 / GAMA_C
    sp = sigma_pico_frac * fcd
    nf = 400
    y = (np.arange(nf) + 0.5) / nf * h - h / 2
    da = b * h / nf
    ys = (-(h / 2 - d_linha), h / 2 - d_linha)

    def sig_c(e):
        e = e * 1000.0
        return np.where(e <= 0.0, 0.0, np.where(e >= 2.0, sp, sp * (1.0 - (1.0 - e / 2.0) ** 2)))

    def aco(e):
        return max(-FYD, min(FYD, e * 210e6))

    def momento(n, k):
        def f(e0):
            return float((sig_c(e0 + k * y) * da).sum()) + sum(a_s / 2 * aco(e0 + k * yb) for yb in ys) - n
        e0 = brentq(f, -0.05, 0.0035, xtol=1e-14)
        return float((sig_c(e0 + k * y) * y * da).sum()) + sum(a_s / 2 * aco(e0 + k * yb) * yb for yb in ys)

    ks, ms = [], []
    for k in np.linspace(1e-6, 0.05, 1000):
        try:
            m = momento(nd / gama_f3, k)
        except ValueError:
            break
        if ms and m <= ms[-1]:
            break
        ks.append(k)
        ms.append(m)

    def g(m_tot):
        return m_tot - m1 - nd * le ** 2 / 10.0 * float(np.interp(m_tot / gama_f3, ms, ks))

    grade = np.linspace(m1, ms[-1] * gama_f3, 2000)
    for a, b_ in zip(grade[:-1], grade[1:]):
        if g(a) < 0.0 <= g(b_):
            return brentq(g, a, b_, xtol=1e-10)
    return None


@pytest.mark.norma("NBR 6118", "15.8.3.3.4")
@pytest.mark.norma("NBR 6118", "15.8.4")
@pytest.mark.norma("NBR 6118", "11.3.3.4.1")
def test_carvalho_pinheiro_5_5_esbelto_com_fluencia():
    """Ex. 5.5 (p. 369 a 372): pilar central 20 × 20, ℓe = 6 m, Nk = 200 kN (Nd = 280), Nsg = 120 kN, φ = 2, fck = 30,
    d' = 2 cm (d'/h = 0,10). Livro: λ = 104 (> 90: curvatura real acoplada e fluência); ea = (1/200)·6/2 = 0,015 m;
    e1,mín = 0,021 m; Ec = 0,85·5 600·√30 = 26 071 MPa, Ne = 10·Ec·Ic/ℓe² = 963 kN,
    ec = (0 + 0,015)·(2,718^(2·120/(963 − 120)) − 1) = 0,005 m; ábaco P2 com ν = 0,33, μ = (0,021 + 0,005)/0,20·0,33
    = 0,043 e ℓe/h = 30: ω = 0,2 → As = 3,94 cm².
    Conferido no motor:
    a) λ e as exigências da 15.8 (fluência obrigatória, sem método geral obrigatório);
    b) ecc da 15.8.4 com o Ec e o ea do livro (Ne a 0,5 %);
    c) DIVERGÊNCIA DO LIVRO (D-661): θ1 = 1/(100·√6) = 1/245 está entre 1/300 e 1/200 (11.3.3.4.1), e o livro usa 1/200;
       o motor dá ea = 0,01225 m (o livro fica a favor da segurança). O Ec do livro é o secante; a 15.8.4 usa o Eci;
    d) N versões do N-M-1/r: o motor (`acoplado_nm1r`, 15.3.1 com 1,10·fcd e γf3 = 1,1, D-223) e o cálculo
       independente acima dão o mesmo Md,tot com os 3,94 cm² do livro (1 %);
    e) DIVERGÊNCIA DE HIPÓTESE (D-661): pela formulação da 15.3.1 o pilar já tem equilíbrio estável com a armadura
       mínima (1,6 cm²), e a área pedida pelo motor fica abaixo dos 3,94 cm² do ábaco. O ábaco P2 não está no
       escaneado; com a curva do ELU (0,85·fcd) e sem γf3, o cálculo independente não acha equilíbrio com 1,6 cm² e
       acha com 3,94 cm², o que explica ω = 0,2 como limite de estabilidade nessa hipótese (mais conservadora)."""
    nd, b, le = 280.0, 0.20, 6.0
    fcd = 30_000 / 1.4
    ic = b ** 4 / 12
    r = analisar_direcao(nd=nd, m_topo=0.0, m_base=0.0, h=b, inercia=ic, area=b * b, le=le, fcd=fcd)
    assert r.lam == pytest.approx(104.0, abs=0.5)
    assert r.exige_fluencia and not r.exige_metodo_geral and r.esbeltez_admissivel
    assert r.m1d_min / nd == pytest.approx(0.021, rel=1e-12)
    ec_livro = 0.85 * 5600 * math.sqrt(30)
    assert ec_livro == pytest.approx(26_071, abs=1)
    f = excentricidade_fluencia(phi=2.0, eci=ec_livro * 1000.0, ic=ic, le=le, ea=0.015, nsg=120.0, msg=0.0)
    assert f.ne == pytest.approx(963.0, rel=0.005)
    assert f.ecc == pytest.approx(0.005, abs=TOL_E)
    assert theta1_local(6.0) == pytest.approx(1 / (100 * math.sqrt(6.0)), rel=1e-12)
    assert excentricidade_imperfeicao(6.0) == pytest.approx(0.01225, abs=0.00001)
    assert excentricidade_imperfeicao(6.0) < 0.015
    # d) N versões com a área do livro
    m1 = nd * (0.021 + 0.005)
    pos = [(sx * 0.08, sy * 0.08) for sx in (-1, 1) for sy in (-1, 1)]
    sec = _secao(b, b, 30, pos, 3.94e-4, descontar=False)
    motor = acoplado_nm1r(sec, nd=nd, beta=math.pi / 2, le=le, lam=r.lam, m1d_a=m1, alfa_b=1.0,
                          fluencia_incluida=True)
    indep = _md_tot_nm1r_independente(3.94e-4, nd=nd, m1=m1, le=le, b=b, h=b, d_linha=0.02, fck=30,
                                      sigma_pico_frac=1.10 * 0.85, gama_f3=1.1)
    assert motor.md_tot == pytest.approx(indep, rel=0.01)
    # e) a hipótese do ábaco: curva do ELU e sem γf3
    kw = dict(nd=nd, m1=m1, le=le, b=b, h=b, d_linha=0.02, fck=30, sigma_pico_frac=0.85, gama_f3=1.0)
    assert _md_tot_nm1r_independente(1.6e-4, **kw) is None
    assert _md_tot_nm1r_independente(3.94e-4, **kw) is not None
    sec_min = _secao(b, b, 30, pos, 1.6e-4, descontar=False)
    m_min = acoplado_nm1r(sec_min, nd=nd, beta=math.pi / 2, le=le, lam=r.lam, m1d_a=m1, alfa_b=1.0,
                          fluencia_incluida=True).md_tot
    assert aproveitamento_n_constante(sec_min, nd, m_min, 0.0) <= 1.0
