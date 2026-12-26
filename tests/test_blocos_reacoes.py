"""Q.3a e Q.3b: reações nas estacas do bloco rígido (R1 Nokkentved, R2 Schiel 6 GL).

Oráculos: cálculos à mão escritos em cada teste (CLAUDE.md), na falta de exemplo de livro com página (D-208).
"""
import math
import random

import numpy as np
import pytest

from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, area_centroide,
                                                peso_proprio, retangulo)
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, nokkentved, resultantes, rigido_6gl


def bloco(estacas, pilares=None, h=1.0, embut=0.0, contorno=None):
    pilares = pilares or (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),)
    contorno = contorno or ((-2, -2), (2, -2), (2, 2), (-2, 2))
    return Bloco("B1", contorno, h, tuple(estacas), tuple(pilares), embutimento=embut)


def carga(**k):
    return Carregamento("C1", {"P1": Esforcos(**k)}, com_peso_proprio=False)


def quadrado(a=0.6, d=0.4):
    return [Estaca(f"E{i}", x, y, d) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1)]


# ------------------------------------------------------------------------------------------------- contrato
def test_area_e_centroide_do_contorno_em_l():
    # L: 2×1 + 1×1 (à mão): A = 3; x̄ = (2·1 + 1·0,5)/3 = 0,8333; ȳ = (2·0,5 + 1·1,5)/3 = 0,8333
    a, cx, cy = area_centroide(((0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)))
    assert (a, cx, cy) == pytest.approx((3.0, 2.5 / 3, 2.5 / 3))


def test_peso_proprio_25_kn_por_m3():
    # 4 × 4 × 1 × 25 = 400 kN no centro (NBR 6120, tabela 1)
    assert peso_proprio(bloco(quadrado())) == pytest.approx((400.0, 0.0, 0.0))


def test_eixo_da_estaca_inclinada():
    e = Estaca("E", 0, 0, 0.4, inclinacao=15, azimute=90)
    s, c = math.sin(math.radians(15)), math.cos(math.radians(15))
    assert e.eixo() == pytest.approx((0.0, s, -c))


def test_reducao_ao_centroide_das_cabecas():
    # Pilar em (0,1; 0) com N = 900, Vx = 50, My = 20; h = 1,2, embutimento 0,1 (braço 1,1):
    # M_Oy = 20 + N·0,1 + Vx·1,1 = 20 + 90 + 55 = 165; F = (50, 0, −900)
    b = Bloco("B", ((-2, -2), (2, -2), (2, 2), (-2, 2)), 1.2, tuple(quadrado()),
              (PilarNoBloco("P1", 0.1, 0.0, retangulo(0.3, 0.3)),), embutimento=0.1)
    F, M, O = resultantes(b, Carregamento("C", {"P1": Esforcos(N=900, Vx=50, My=20)}, com_peso_proprio=False))
    assert O == pytest.approx((0, 0, 0.1))
    assert F == pytest.approx((50, 0, -900))
    assert M == pytest.approx((0, 165, 0))


# ------------------------------------------------------------------------------------------------- R1
def test_nokkentved_quatro_estacas_com_momento_e_horizontal():
    # Σu² = 4·0,36 = 1,44; My_O = 200 + 50·1,0 = 250 → R = 250 ± 250·0,6/1,44 = 250 ± 104,1667
    r = nokkentved(bloco(quadrado()), carga(N=1000, Vx=50, My=200))
    assert [x.normal for x in r.estacas] == pytest.approx([145.8333, 354.1667, 354.1667, 145.8333], abs=1e-3)
    assert r.nao_absorvido_forca == pytest.approx((50, 0, 0))   # a horizontal fica de fora, com aviso
    assert any("horizontais" in a for a in r.avisos)


def test_nokkentved_tres_estacas_pilar_excentrico():
    # Triângulo: (0; 0,5), (−0,4330; −0,25), (0,4330; −0,25). Pilar em (0,1; 0), N = 900.
    # My_O = 900·0,1 = 90; Σu² = 2·0,4330² = 0,375; Σuv = 0 → b = 240.
    # R = 300; 300 − 240·0,4330 = 196,077; 300 + 103,923 = 403,923
    s = 0.5 * math.cos(math.radians(30))
    est = [Estaca("E1", 0, 0.5, 0.4), Estaca("E2", -s, -0.25, 0.4), Estaca("E3", s, -0.25, 0.4)]
    r = nokkentved(bloco(est, (PilarNoBloco("P1", 0.1, 0, retangulo(0.3, 0.3)),)), carga(N=900))
    assert [x.normal for x in r.estacas] == pytest.approx([300.0, 196.077, 403.923], abs=1e-3)
    assert not r.avisos


def test_nokkentved_duas_estacas_momento_perpendicular_nao_absorvido():
    # Estacas em x = ±0,75: My = 60 → ±60·0,75/(2·0,5625) = ±40; Mx = 100 fica para o travamento (D-210)
    est = [Estaca("E1", -0.75, 0, 0.4), Estaca("E2", 0.75, 0, 0.4)]
    r = nokkentved(bloco(est), carga(N=500, Mx=100, My=60))
    assert [x.normal for x in r.estacas] == pytest.approx([210.0, 290.0])
    assert r.nao_absorvido_momento == pytest.approx((100, 0, 0))
    assert any("travamento" in a for a in r.avisos)


def test_nokkentved_uma_estaca():
    r = nokkentved(bloco([Estaca("E1", 0, 0, 0.5)]), carga(N=300, Mx=10, My=20))
    assert r.estacas[0].normal == pytest.approx(300)
    assert r.nao_absorvido_momento == pytest.approx((10, 20, 0))


def test_nokkentved_eixos_nao_principais():
    # Estacas (0,0), (2,0), (0,1), N = 0 e só My = 30 (sem peso): centroide (2/3, 1/3).
    # u = (−2/3, 4/3, −2/3), v = (−1/3, −1/3, 2/3): Σu² = 8/3, Σv² = 2/3, Σuv = 2/9 + (−4/9) + (−4/9) = −2/3.
    # det = 16/9 − 4/9 = 4/3; b = 30·(2/3)/(4/3) = 15; c = (0 − 30·(−2/3))/(4/3) = 15.
    # R = 15u + 15v = (−15, 15, 0)
    est = [Estaca("E1", 0, 0, 0.4), Estaca("E2", 2, 0, 0.4), Estaca("E3", 0, 1, 0.4)]
    p = (PilarNoBloco("P1", 2 / 3, 1 / 3, retangulo(0.3, 0.3)),)
    r = nokkentved(bloco(est, p), carga(My=30))
    assert [x.normal for x in r.estacas] == pytest.approx([-15.0, 15.0, 0.0], abs=1e-9)


def test_nokkentved_recusa_fora_das_hipoteses():
    with pytest.raises(ForaDoDominio, match="verticais"):
        nokkentved(bloco([Estaca("E1", -1, 0, 0.4), Estaca("E2", 1, 0, 0.4, inclinacao=10)]), carga(N=1))
    with pytest.raises(ForaDoDominio, match="iguais"):
        nokkentved(bloco([Estaca("E1", -1, 0, 0.4), Estaca("E2", 1, 0, 0.5)]), carga(N=1))


def test_nokkentved_com_peso_proprio():
    # 4 × 4 × 1 × 25 = 400 kN; N = 1000 → 350 por estaca
    r = nokkentved(bloco(quadrado()), Carregamento("C", {"P1": Esforcos(N=1000)}))
    assert [x.normal for x in r.estacas] == pytest.approx([350.0] * 4)


# ------------------------------------------------------------------------------------------------- R2
def test_r2_igual_ao_r1_nas_hipoteses_do_r1():
    """Consistência entre métodos (proposta, seção 2): estacas verticais iguais, sem mola transversal."""
    rnd = random.Random(7)
    for _ in range(25):
        n = rnd.randint(3, 9)
        est = [Estaca(f"E{i}", rnd.uniform(-2, 2), rnd.uniform(-2, 2), 0.4) for i in range(n)]
        p = (PilarNoBloco("P1", rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), retangulo(0.4, 0.6), 17),)
        b = bloco(est, p, h=rnd.uniform(0.6, 1.5), embut=0.05)
        c = Carregamento("C", {"P1": Esforcos(*(rnd.uniform(-300, 300) for _ in range(6))) + Esforcos(N=2000)})
        r1, r2 = nokkentved(b, c), rigido_6gl(b, c)
        assert [x.normal for x in r2.estacas] == pytest.approx([x.normal for x in r1.estacas], rel=1e-9, abs=1e-6)
        assert r2.nao_absorvido_forca == pytest.approx(r1.nao_absorvido_forca, abs=1e-6)
        assert r2.nao_absorvido_momento == pytest.approx(r1.nao_absorvido_momento, abs=1e-6)


def test_r2_duas_estacas_igual_ao_r1():
    est = [Estaca("E1", -0.75, 0, 0.4), Estaca("E2", 0.75, 0, 0.4)]
    r = rigido_6gl(bloco(est), carga(N=500, Mx=100, My=60))
    assert [x.normal for x in r.estacas] == pytest.approx([210.0, 290.0])
    assert r.nao_absorvido_momento == pytest.approx((100, 0, 0))


def test_r2_cavalete_com_estaca_inclinada_isostatico():
    """Duas filas iguais (y = ±1); em cada uma: vertical em x = −1 (C1), vertical em x = +1 (C2) e inclinada 15°
    para +x em x = 0 (C3). Pilar na origem com N = 1200 e Vx = 100, h = 1 (M_Oy = 100). À mão, por fila:
        Fx: 100 − 2·sen15°·C3 = 0                → C3 = 100/(2·0,258819) = 193,185
        Fz: −1200 + 2(C1 + C2 + cos15°·C3) = 0    → C1 + C2 = 600 − 186,603 = 413,397
        My: 100 + 2·1·(C1 − C2) = 0               → C2 − C1 = 50
    → C1 = 181,699; C2 = 231,699. Isostático no plano: não depende das rigidezes."""
    est = []
    for y in (-1.0, 1.0):
        est += [Estaca(f"A{y}", -1, y, 0.4), Estaca(f"B{y}", 1, y, 0.4),
                Estaca(f"C{y}", 0, y, 0.4, inclinacao=15, azimute=0)]
    r = rigido_6gl(bloco(est), carga(N=1200, Vx=100))
    for y in (-1.0, 1.0):
        assert r.reacao(f"A{y}").normal == pytest.approx(181.699, abs=1e-3)
        assert r.reacao(f"B{y}").normal == pytest.approx(231.699, abs=1e-3)
        assert r.reacao(f"C{y}").normal == pytest.approx(193.185, abs=1e-3)
    assert r.nao_absorvido_forca == pytest.approx((0, 0, 0), abs=1e-9)


def test_r2_rigidezes_diferentes_hiperestatico():
    """Três estacas em linha (x = −1, 0, 1) com k, k, 2k e N = 1100 centrado. À mão (bloco rígido sobre molas):
        Σk_i(w + θx_i) = N → k(4w + θ) = N;  Σk_i x_i(w + θx_i) = 0 → k(w + 3θ) = 0
        → θ = −N/(11k), w = 3N/(11k) → R = (4N/11, 3N/11, 4N/11) = (400, 300, 400).
    O Nokkentved daria 366,67 em cada (e recusa estacas de rigidez diferente)."""
    est = [Estaca("E1", -1, 0, 0.4, rigidez_axial=1e5), Estaca("E2", 0, 0, 0.4, rigidez_axial=1e5),
           Estaca("E3", 1, 0, 0.4, rigidez_axial=2e5)]
    r = rigido_6gl(bloco(est), carga(N=1100))
    assert [x.normal for x in r.estacas] == pytest.approx([400.0, 300.0, 400.0])
    with pytest.raises(ForaDoDominio):
        nokkentved(bloco(est), carga(N=1100))


def test_r2_mola_transversal_divide_a_horizontal():
    # 4 estacas simétricas com a mesma mola transversal; Vx = 80 no topo, h = 1, embutimento 0 → M_Oy = 80.
    # A horizontal reparte por igual (20 cada, sem giro em z por simetria) e o momento vai às normais como no
    # Nokkentved: ±80·0,6/1,44 = ±33,333.
    est = [Estaca(e.id, e.x, e.y, e.diametro, rigidez_axial=1e5, rigidez_transversal=5e3) for e in quadrado()]
    r = rigido_6gl(bloco(est), carga(N=400, Vx=80))
    for x in r.estacas:
        assert x.transversal == pytest.approx((20.0, 0.0, 0.0), abs=1e-9)
    assert [x.normal for x in r.estacas] == pytest.approx([66.667, 133.333, 133.333, 66.667], abs=1e-3)
    assert r.nao_absorvido_forca == pytest.approx((0, 0, 0), abs=1e-9) and not r.avisos


def test_r2_equilibrio_com_estacas_inclinadas_quaisquer():
    """Para estaqueamento sem direção livre, a soma das forças das estacas equilibra a carga (corpo rígido)."""
    rnd = random.Random(11)
    for _ in range(20):
        est = [Estaca(f"E{i}", rnd.uniform(-2, 2), rnd.uniform(-2, 2), rnd.choice((0.3, 0.4, 0.5)),
                      inclinacao=rnd.uniform(0, 20), azimute=rnd.uniform(0, 360),
                      rigidez_axial=rnd.uniform(5e4, 2e5)) for i in range(rnd.randint(6, 10))]
        b = bloco(est, h=1.2, embut=0.1)
        c = Carregamento("C", {"P1": Esforcos(1500, *(rnd.uniform(-100, 100) for _ in range(5)))})
        r = rigido_6gl(b, c)
        F, M, O = resultantes(b, c)
        soma_f, soma_m = np.zeros(3), np.zeros(3)
        for e, x in zip(est, r.estacas):
            f = -x.normal * np.array(e.eixo()) - np.array(x.transversal)   # força da estaca no bloco
            soma_f += f
            soma_m += np.cross(np.array([e.x, e.y, b.z_cabeca]) - np.array(O), f)
        assert soma_f + F == pytest.approx(np.zeros(3), abs=1e-6)
        assert soma_m + M == pytest.approx(np.zeros(3), abs=1e-6)
        assert r.nao_absorvido_forca == pytest.approx((0, 0, 0), abs=1e-6)


def test_r2_rigidez_informada_so_em_parte_e_erro():
    est = [Estaca("E1", -1, 0, 0.4, rigidez_axial=1e5), Estaca("E2", 1, 0, 0.4), Estaca("E3", 0, 1, 0.4)]
    with pytest.raises(ValueError, match="em parte"):
        rigido_6gl(bloco(est), carga(N=10))


def test_r2_diametros_diferentes_sem_rigidez_usa_a_area_com_aviso():
    # x = ±1, Ø 0,4 e 0,8 (área 1 : 4), mais uma terceira em y para não ficar alinhado.
    # Rigidez ∝ área: em linha x, as duas de x = ±1 com 1 e 4, a terceira (Ø 0,4) em (0, 1) e (0, −1)... à mão no
    # caso simétrico em y: estacas (−1,0) Ø0,4; (1,0) Ø0,8; (0,±1) Ø0,4 → ks = 1, 4, 1, 1 (×A0). N = 700 centrado:
    # Σk(w+θx) = 7w + 3θ = N/A0; Σk x (w+θx) = −(w−θ) + 4(w+θ) = 3w + 5θ = 0 → θ = −3w/5 →
    # 7w − 9w/5 = 26w/5 = N/A0 → w = 5N/(26A0); R = A0·k(w+θx): (−1): w−θ = 8w/5 → 8N/26 = 215,385;
    # (+1): 4·(2w/5) = 8w/5 → 215,385; (0,±1): w = 5N/26 = 134,615 cada.
    est = [Estaca("E1", -1, 0, 0.4), Estaca("E2", 1, 0, 0.8), Estaca("E3", 0, 1, 0.4), Estaca("E4", 0, -1, 0.4)]
    p = (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),)
    b = Bloco("B", ((-2, -2), (2, -2), (2, 2), (-2, 2)), 1.0, tuple(est), p)
    r = rigido_6gl(b, Carregamento("C", {"P1": Esforcos(N=700)}, com_peso_proprio=False))
    assert [x.normal for x in r.estacas] == pytest.approx([215.385, 215.385, 134.615, 134.615], abs=1e-3)
    assert any("D-207" in a for a in r.avisos)


def test_nokkentved_estacas_alinhadas_em_linha_obliqua():
    """Três estacas na reta y = x: (−1,−1), (0,0), (1,1); pilar na origem, N = 300, Mx = 20, My = 20, sem peso.
    Mu = M_Oy = 20, Mv = −M_Ox = −20. Direção da linha (cos45°, sen45°): momento no plano da linha
    Md = Mu·cos45° + Mv·sen45° = 0 → as estacas não absorvem nada: R = 100 cada; o momento (20, 20) é todo do
    travamento (perpendicular à linha). Com Mx = −20, My = 20: Md = 20·√2/2·2 = 28,284; Σs² = 2·2 = 4 (s = ±√2);
    R = 100 ± 28,284·√2/4 = 100 ± 10 → (90, 100, 110)."""
    est = [Estaca("E1", -1, -1, 0.4), Estaca("E2", 0, 0, 0.4), Estaca("E3", 1, 1, 0.4)]
    r = nokkentved(bloco(est), carga(N=300, Mx=20, My=20))
    assert [x.normal for x in r.estacas] == pytest.approx([100.0] * 3)
    assert r.nao_absorvido_momento == pytest.approx((20, 20, 0))
    r = nokkentved(bloco(est), carga(N=300, Mx=-20, My=20))
    assert [x.normal for x in r.estacas] == pytest.approx([90.0, 100.0, 110.0])
    assert r.nao_absorvido_momento == pytest.approx((0, 0, 0), abs=1e-9)
    r2 = rigido_6gl(bloco(est), carga(N=300, Mx=-20, My=20))
    assert [x.normal for x in r2.estacas] == pytest.approx([90.0, 100.0, 110.0])


def test_r2_mola_transversal_sem_rigidez_axial_e_recusada():
    est = [Estaca(e.id, e.x, e.y, e.diametro, rigidez_transversal=5e3) for e in quadrado()]
    with pytest.raises(ValueError, match="exige rigidez axial"):
        rigido_6gl(bloco(est), carga(N=10))


def test_r2_estaca_inclinada_com_mola_transversal_acoplada():
    """Duas filas iguais (y = ±1), cada uma: A vertical em x = −1, B vertical em x = +1 (axial k) e C em x = 0
    inclinada α = 15° para +x com axial k e mola transversal kt. Pilar na origem: N = V = 1000, Vx = H = 100, h = 1
    (M = H·h = 100). k = kt = 1e5 kN/m. À mão, no plano xz de uma fila (GL ux, uz, θy; carga H/2, −V/2, M/2):
    vetores a = [d; (p×d)_y]: A (0, −1, −1), B (0, −1, 1), C (s, −c, 0), transversal de C t = (c, s) → (c, s, 0).
    θy desacopla: 2k·θy = M/2 → θy = M/(4k). Translação: {k[[s², −sc], [−sc, c² + 2]] + kt[[c², cs], [cs, s²]]}·(ux, uz)
    = (H/2, −V/2), resolvida pela inversa 2 × 2 abaixo. Depois: C_A = −k(uz + θy), C_B = −k(uz − θy),
    C_C = k(s·ux − c·uz), S_C = kt(c·ux + s·uz) ao longo de t = (c, 0, s)."""
    k = kt = 1e5
    s, c = math.sin(math.radians(15)), math.cos(math.radians(15))
    H, V, M = 100.0, 1000.0, 100.0
    a11, a12, a22 = k * s * s + kt * c * c, -k * s * c + kt * c * s, k * (c * c + 2) + kt * s * s
    det = a11 * a22 - a12 * a12
    fx, fz = H / 2, -V / 2
    ux, uz = (a22 * fx - a12 * fz) / det, (a11 * fz - a12 * fx) / det
    th = M / (4 * k)
    CA, CB, CC, SC = -k * (uz + th), -k * (uz - th), k * (s * ux - c * uz), kt * (c * ux + s * uz)
    est = []
    for y in (-1.0, 1.0):
        est += [Estaca(f"A{y}", -1, y, 0.4, rigidez_axial=k), Estaca(f"B{y}", 1, y, 0.4, rigidez_axial=k),
                Estaca(f"C{y}", 0, y, 0.4, inclinacao=15, rigidez_axial=k, rigidez_transversal=kt)]
    r = rigido_6gl(bloco(est), carga(N=V, Vx=H))
    for y in (-1.0, 1.0):
        assert r.reacao(f"A{y}").normal == pytest.approx(CA, rel=1e-9)
        assert r.reacao(f"B{y}").normal == pytest.approx(CB, rel=1e-9)
        assert r.reacao(f"C{y}").normal == pytest.approx(CC, rel=1e-9)
        assert r.reacao(f"C{y}").transversal == pytest.approx((SC * c, 0.0, SC * s), rel=1e-9, abs=1e-9)
    # conferência do oráculo pelo equilíbrio da fila: força da estaca C no bloco = −C·d − S·t
    assert CA + CB + c * CC - s * SC == pytest.approx(V / 2)
    assert s * CC + c * SC == pytest.approx(H / 2)


def test_r2_estacas_sem_tracao_conjunto_ativo():
    """Q.3b2a, à mão. 6 estacas iguais em x = −1, 0, 1 e y = ±0,5; N = 1200, My = 1000 (comprime +x), sem peso próprio.
    Elástico (Nokkentved): Σu² = 4·1 = 4; R = 200 + 1000·x/4 → x = −1: −50 (tração), x = 0: 200, x = 1: 450.
    Sem tração: as duas de x = −1 saem; com R = a + b·x nas 4 restantes (x = 0, 0, 1, 1):
    ΣR = 4a + 2b = 1200 e ΣR·x = 2a + 2b = 1000 → a = 100, b = 400: R(0) = 100, R(1) = 500; as desligadas teriam
    a − b = −300 < 0 e continuam fora."""
    est = [Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((x, y) for x in (-1, 0, 1) for y in (-0.5, 0.5)), 1)]
    b = bloco(est)
    c = carga(N=1200, My=1000)
    r = rigido_6gl(b, c)
    assert [round(x.normal, 6) for x in r.estacas] == pytest.approx([-50, -50, 200, 200, 450, 450])
    r = rigido_6gl(b, c, sem_tracao={e.id for e in est})
    assert [x.normal for x in r.estacas] == pytest.approx([0, 0, 100, 100, 500, 500], abs=1e-6)
    assert any("desligadas: E1, E2" in a for a in r.avisos) and "sem tração" in r.metodo
    assert r.nao_absorvido_momento == pytest.approx((0, 0, 0), abs=1e-6)
    # só E1 (−1; −0,5) sem tração: 5 estacas ativas, R = a + b·x + c·y com Σx = 1, Σy = 0,5, Σx² = 3, Σxy = −0,5,
    # Σy² = 1,25: 5a + b + 0,5c = 1200; a + 3b − 0,5c = 1000; 0,5a − 0,5b + 1,25c = 0 → c = 0,4(b − a),
    # 4a + b = 1000, 1,2a + 2,8b = 1000 → a = 180, b = 280, c = 40. E2 (−1; 0,5) = −80 (pode tracionar),
    # E3 = 160, E4 = 200, E5 = 440, E6 = 480.
    r = rigido_6gl(b, c, sem_tracao={"E1"})
    assert [x.normal for x in r.estacas] == pytest.approx([0, -80, 160, 200, 440, 480], abs=1e-6)
    # sem nenhuma tração prevista, nada muda
    assert [x.normal for x in rigido_6gl(b, carga(N=1200), sem_tracao={"E1"}).estacas] == pytest.approx([200] * 6)


def test_r2_sem_tracao_tombamento_recusado():
    """Duas estacas em x = ±1, N = 100, My = 200: e = 2 > 1, a resultante sai do contorno das estacas; sem tração,
    E1 sai e a E2 sozinha não equilibra o momento → tombamento (ForaDoDominio), não uma reação inventada."""
    b = bloco([Estaca("E1", -1, 0, 0.4), Estaca("E2", 1, 0, 0.4)])
    with pytest.raises(ForaDoDominio, match="tombamento"):
        rigido_6gl(b, carga(N=100, My=200), sem_tracao={"E1", "E2"})
    # com My = 50 (e = 0,5 < 1) não há tração: R = 50 ∓ 50/2 → 25 e 75
    r = rigido_6gl(b, carga(N=100, My=50), sem_tracao={"E1", "E2"})
    assert [x.normal for x in r.estacas] == pytest.approx([25, 75])
