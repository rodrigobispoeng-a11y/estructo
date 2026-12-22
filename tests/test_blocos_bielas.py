"""Q.5a e Q.5c: Blévot (B1) e treliça espacial gerada (B3); geometria da seção do pilar.

Oráculos: equilíbrio de nós escrito à mão em cada teste e as fórmulas de Blévot (fonte no cabeçalho de
`bielas.py`; página do livro com a D-208).
"""
import math
import random

import numpy as np
import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.geometria import dividir_secao, integrais, recortar
from estructo.fundacoes.blocos.reacoes import nokkentved, rigido_6gl


# ------------------------------------------------------------------------------------------------- geometria
def test_integrais_do_retangulo():
    # 2 × 1 com canto na origem: A = 2; Sx = ∫x = 2; Sy = 1; ∫x² = b³h/3 = 8/3; ∫y² = bh³/3 = 2/3; ∫xy = b²h²/4 = 1
    g = integrais(((0, 0), (2, 0), (2, 1), (0, 1)))
    assert (g.a, g.sx, g.sy, g.ixx, g.iyy, g.ixy) == pytest.approx((2, 2, 1, 8 / 3, 2 / 3, 1))
    h = integrais(((0, 0), (0, 1), (2, 1), (2, 0)))          # sentido horário dá o mesmo
    assert (h.a, h.ixx, h.ixy) == pytest.approx((2, 8 / 3, 1))


def test_recorte_por_semiplano():
    q = recortar(((0, 0), (2, 0), (2, 2), (0, 2)), 1.0, 0.0, 0.5)      # x ≤ 0,5
    assert integrais(q).a == pytest.approx(1.0)


def test_divisao_do_pilar_quadrado_em_quartos():
    partes = dividir_secao(retangulo(0.4, 0.4))
    assert len(partes) == 4
    for p in partes:
        g = integrais(p)
        assert g.a == pytest.approx(0.04)
        assert sorted(abs(v) for v in g.centroide) == pytest.approx([0.1, 0.1])


def test_divisao_do_pilar_parede():
    # 2,0 × 0,2 (razão 10 > 5): faixas de até 2,5·0,2 = 0,5 → 4 faixas × 2 = 8 partes de 0,05 m² (D-204)
    partes = dividir_secao(retangulo(2.0, 0.2))
    assert len(partes) == 8
    assert sum(integrais(p).a for p in partes) == pytest.approx(0.4)
    assert all(integrais(p).a == pytest.approx(0.05) for p in partes)


def test_lasca_fina_do_pilar_nao_vira_pilar_parede():
    """D-1890 (OBRA-1, 11/12/2026): a parte comprimida de um pilar 0,14 × 0,30 com a linha neutra rente à face é uma
    lasca de 0,30 × 0,003 m (razão 100). Pela lasca sozinha seria pilar parede: ceil(0,30/(2,5·0,003)) = 40 faixas × 2 =
    80 partes. Pela seção inteira (razão 0,30/0,14 = 2,1 < 5) são quartos: 4 partes, com a área toda da lasca."""
    lasca = retangulo(0.003, 0.30)
    assert len(dividir_secao(lasca)) == 80                       # o comportamento antigo, sem a seção
    partes = dividir_secao(lasca, secao=retangulo(0.14, 0.30))
    assert len(partes) == 4
    assert sum(integrais(p).a for p in partes) == pytest.approx(0.0009)


def test_faixa_de_pilar_parede_continua_em_faixas():
    # a metade 1,0 × 0,2 de um pilar parede 2,0 × 0,2: passo 2,5·0,2 = 0,5 → 2 faixas × 2 = 4 partes (como sem a seção)
    metade = retangulo(1.0, 0.2)
    assert len(dividir_secao(metade, secao=retangulo(2.0, 0.2))) == len(dividir_secao(metade)) == 4


# ------------------------------------------------------------------------------------------------- B1 Blévot
def test_blevot_duas_estacas_pelo_equilibrio_do_no():
    """À mão: cada metade do pilar leva Nd/2 a ap/4 do centro; a biela vai à estaca a e/2. Nó da estaca:
    tg θ = d/(e/2 − ap/4); tirante = (Nd/2)·cotg θ = Nd·(2e − ap)/(8d).
    Nd = 1400, e = 1,2, ap = 0,4, d = 0,7: horizontal = 0,5; tg θ = 1,4 (54,46°); R = 1400·2,0/5,6 = 500."""
    r = bt.blevot(2, 1400, 1.2, 0.4, 0.7, 0.16, math.pi * 0.4 ** 2 / 4, 25, fator_2=1.0)   # equilíbrio puro
    assert r.tirante_lado == pytest.approx(500.0)
    assert r.theta == pytest.approx(math.degrees(math.atan(1.4)))
    s2 = math.sin(math.atan(1.4)) ** 2
    assert r.sigma_pilar == pytest.approx(1400 / (0.16 * s2))
    # NBR 6118:2023, 22.3.2: fcd1 = 0,85·(1 − 25/250)·25/1,4 MPa = 13,661 MPa; fcd3 = 0,72·0,9·17,857 = 11,571 MPa
    assert r.limite_pilar == pytest.approx(13660.714, rel=1e-6)
    assert r.limite_estaca == pytest.approx(11571.429, rel=1e-6)
    assert not r.avisos


def test_blevot_quatro_estacas():
    # Nd = 2000, e = 1,5, ap = 0,4, d = 1,0: lado = 2000·(3,0 − 0,4)/16 = 325; diagonal 325·√2
    r = bt.blevot(4, 2000, 1.5, 0.4, 1.0, 0.16, 0.1, 25)
    assert r.tirante_lado == pytest.approx(325.0)
    assert r.tirante_radial == pytest.approx(325 * math.sqrt(2))
    assert math.tan(math.radians(r.theta)) == pytest.approx(1.0 / (1.5 * math.sqrt(2) / 2 - 0.4 * math.sqrt(2) / 4))


def test_blevot_tres_estacas_e_recusa():
    """À mão, pelo equilíbrio do nó da estaca: Nd = 1500, e = 1,2, ap = 0,35, d = 0,8. Cada estaca leva Nd/3 = 500.
    As estacas estão a e/√3 = 0,692820 do centro, e a biela parte de 0,3·ap = 0,105 do centro, na direção da estaca
    (modelo de Blévot), então o braço horizontal é 0,587820. A força radial na cabeça é R' = 500·0,587820/0,8 =
    367,388. Os dois tirantes dos lados, a 30° da radial, dão R' = 2·T·cos 30°, então T = R'/√3 = 212,112."""
    r = bt.blevot(3, 1500, 1.2, 0.35, 0.8, 0.1225, 0.07, 30)
    radial = 500 * (1.2 / math.sqrt(3) - 0.3 * 0.35) / 0.8
    assert radial == pytest.approx(367.388, abs=1e-3)
    assert r.tirante_radial == pytest.approx(radial)
    assert r.tirante_lado == pytest.approx(radial / (2 * math.cos(math.radians(30))))
    with pytest.raises(bt.ForaDoDominio):
        bt.blevot(5, 1, 1, 1, 1, 1, 1, 25)


# ------------------------------------------------------------------------------------------------- B3
def bloco_quatro(e=1.5, ap=0.4, h=1.1, d_est=0.4):
    a = e / 2
    est = tuple(Estaca(f"E{i}", x, y, d_est) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    c = a + 0.5
    return Bloco("B", ((-c, -c), (c, -c), (c, c), (-c, c)), h, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(ap, ap)),), embutimento=0.05)


def so_n(N, **k):
    return Carregamento("C", {"P1": Esforcos(N=N, **k)}, com_peso_proprio=False)


def tirantes(res):
    return [r for r in res.barras if r.barra.tipo == "tirante"]


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_quatro_estacas_igual_a_blevot(solucao):
    """Com β = 1 (nó superior a d do tirante), um quarto do pilar por estaca (tg θ mínima que só alcança a estaca do
    seu quarto) e tirantes no contorno, a treliça é a de Blévot: tirante de lado = Nd·(2e − ap)/(16d)."""
    b = bloco_quatro()
    dl = 0.1
    d = b.altura - dl
    res = bt.calcular(b, so_n(2000), solucao=solucao, beta=1.0, d_linha=dl, tg_min=1.0)
    ref = bt.blevot(4, 2000, 1.5, 0.4, d, 0.16, b.estacas[0].area, b.fck)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    lados = tirantes(res)
    assert len(lados) == 4
    for r in lados:
        assert r.forca == pytest.approx(ref.tirante_lado, rel=1e-6)
    biel = [r for r in res.barras if r.barra.tipo == "biela"]
    assert len(biel) == 4
    for r in biel:
        assert r.theta == pytest.approx(ref.theta, rel=1e-9)
        assert r.sigma_topo == pytest.approx(ref.sigma_pilar, rel=1e-6)
        assert r.sigma_base == pytest.approx(ref.sigma_estaca, rel=1e-6)


def test_b3_duas_estacas_igual_a_blevot():
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    b = Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    res = bt.calcular(b, so_n(1400), beta=1.0, d_linha=0.1)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    (t,) = tirantes(res)
    assert t.forca == pytest.approx(500.0, rel=1e-6)          # mesmo caso do teste de Blévot de 2 estacas


def test_b3_momento_no_bloco_de_quatro_estacas():
    """Pilar quadrado 0,4 com N = 2000 e My = 100 (seção toda comprimida: σ = 12 500 ± 46 875·0,2 = 12 500 ± 9375 kPa).
    À mão: Iy = 0,4⁴/12 = 2,1333e-3; quarto +x (0 ≤ x ≤ 0,2, 0 ≤ y ≤ 0,2): ∫σ = N/4 + (My/Iy)·∫x dA =
    500 + (My/Iy = 46 875 kN/m³)·(∫x dA = 0,2²/2·0,2 = 0,004) = 500 + 187,5 = 687,5; lado −x: 312,5.
    As reações do R2 (Nokkentved) com e = 1,5: 500 ± 100·0,75/(4·0,5625) = 500 ± 33,333.
    A treliça tem de equilibrar (resíduo nulo) e a soma das componentes verticais das bielas de cada estaca é a
    reação dela. (Até o Q.5c o teste usava My = 200, com a seção parcialmente tracionada e o quarto −x com a resultante
    líquida; desde o Q.5d a parte tracionada vira arranque, D-204, e esse caso está no teste do arranque.)"""
    b = bloco_quatro()
    res = bt.calcular(b, so_n(2000, My=100), beta=1.0, d_linha=0.1)   # bielas cruzadas levam carga ao lado −x
    assert res.residuo == pytest.approx(0, abs=1e-6)
    sup = {n.id: n for n in res.modelo.nos if n.tipo == "pilar"}
    forcas = sorted(-n.forca[2] for n in sup.values())
    assert forcas == pytest.approx([312.5, 312.5, 687.5, 687.5])
    for est in b.estacas:
        k = next(i for i, n in enumerate(res.modelo.nos) if n.id == est.id)
        v = sum(-r.forca * abs(np.array(res.modelo.nos[r.barra.i].xyz)[2] - np.array(res.modelo.nos[r.barra.j].xyz)[2])
                / r.comprimento for r in res.barras if r.barra.tipo == "biela" and k in (r.barra.i, r.barra.j))
        esperado = 500 + (33.333 if est.x > 0 else -33.333)
        assert v == pytest.approx(esperado, abs=1e-2)


def test_b3_dois_pilares_e_pilar_parede_equilibram():
    """Bloco com dois pilares (um parede girado) e 6 estacas: a treliça gerada fecha o equilíbrio de todos os nós,
    nas duas soluções, e o mínimo aço não usa mais aço que a elástica."""
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in
                enumerate(((-1.5, -0.6), (0, -0.6), (1.5, -0.6), (-1.5, 0.6), (0, 0.6), (1.5, 0.6)), 1))
    pil = (PilarNoBloco("P1", -0.75, 0, retangulo(0.3, 0.3)), PilarNoBloco("P2", 0.75, 0, retangulo(1.2, 0.2), 10))
    b = Bloco("B", ((-2, -1.1), (2, -1.1), (2, 1.1), (-2, 1.1)), 1.2, est, pil, embutimento=0.05)
    c = Carregamento("C", {"P1": Esforcos(N=1200, Mx=30), "P2": Esforcos(N=1800, My=-80, Vx=20)},
                     com_peso_proprio=False)
    el = bt.calcular(b, c, "elástica")
    mn = bt.calcular(b, c, "mínimo aço")
    assert el.residuo == pytest.approx(0, abs=1e-6) and mn.residuo == pytest.approx(0, abs=1e-6)
    aco = lambda r: sum(x.forca * x.comprimento for x in r.barras if x.barra.tipo in ("tirante", "superior", "nodal")
                        and x.forca > 0)                       # objetivo do mínimo aço (inclui o fendilhamento)
    assert aco(mn) <= aco(el) + 1e-6
    assert any(x.barra.tipo == "superior" for x in el.barras)
    assert all(x.forca <= 1e-6 for x in mn.barras if x.barra.tipo in ("biela", "nodal"))


def test_b3_recusa_peso_proprio():
    b = bloco_quatro()
    with pytest.raises(ValueError, match="sem o peso próprio"):
        bt.montar(b, Carregamento("C", {"P1": Esforcos(N=10)}), None)


def bloco_duas(alfa=0.0):
    est = (Estaca("E1", -0.6, 0, 0.4, inclinacao=alfa, azimute=180.0), Estaca("E2", 0.6, 0, 0.4, inclinacao=alfa))
    return Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_estaca_tracionada_e_arranque(solucao):
    """Q.5d: duas estacas a ±0,6, pilar 0,4 × 0,4 com N = 400 e My = 300. À mão:
    reações R = N/2 ± My·0,6/(2·0,6²) = 200 ± 250 → E1 = −50 (tração), E2 = 450.
    Seção do pilar (flexão composta elástica, D-204): A = 0,16, Iy = 0,4⁴/12 = 2,1333e-3, σ = 2500 + 140 625·x (kPa);
    linha neutra em x0 = −2500/140 625 = −0,017778; σ na borda −x = 2500 − 28 125 = −25 625. Tração na seção =
    ½·25 625·(0,2 − 0,017778)·0,4 = 933,89 kN; compressão = ½·30 625·(0,2 + 0,017778)·0,4 = 1333,89 (diferença 400).
    Nó superior tracionado: a única barra vertical é a de arranque (as demais estão na mesma cota), então a soma das
    forças de arranque é 933,89. Nó da estaca tracionada: a única barra vertical é a de suspensão (nenhuma biela chega a
    estaca tracionada), então a suspensão vale 50. Resíduo nulo nos dois métodos."""
    res = bt.calcular(bloco_duas(), so_n(400, My=300), solucao=solucao, beta=1.0, d_linha=0.1)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    arr = [r for r in res.barras if r.barra.tipo == "arranque"]
    susp = [r for r in res.barras if r.barra.tipo == "suspensao"]
    assert sum(r.forca for r in arr) == pytest.approx(0.5 * 25625 * (0.2 - 2500 / 140625) * 0.4, rel=1e-6)
    assert sum(r.forca for r in arr) == pytest.approx(933.89, abs=0.01)
    assert len(susp) == 1 and susp[0].forca == pytest.approx(50.0, rel=1e-6)
    assert all(r.as_nec == pytest.approx(r.forca / (500 / 1.15 * 1000)) for r in arr + susp)
    assert all(r.forca <= 1e-6 for r in res.barras if r.barra.tipo == "biela")


def test_b3_estaca_inclinada():
    """Duas estacas a ±0,6 inclinadas 10° para fora, N = 1400, β = 1, d' = 0,1 (cabeça no fundo): por simetria
    R·cos α = 700. O nó da estaca fica no eixo na cota do tirante: x = 0,6 − 0,1·tg 10° = 0,582367. Com tg θ mínima 1,2
    só as bielas dos quartos do mesmo lado chegam à estaca (h = √(0,482367² + 0,1²), tg θ = 0,7/h = 1,42). Equilíbrio
    do nó em x: as bielas empurram para fora 700·0,482367/0,7 = 482,367; a estaca empurra para dentro 700·tg 10° =
    123,429; tirante = 358,94."""
    res = bt.calcular(bloco_duas(10.0), so_n(1400), beta=1.0, d_linha=0.1, tg_min=1.2)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    (t,) = tirantes(res)
    xe = 0.6 - 0.1 * math.tan(math.radians(10))
    assert t.forca == pytest.approx(700 * (xe - 0.1) / 0.7 - 700 * math.tan(math.radians(10)), rel=1e-6)
    assert t.forca == pytest.approx(358.94, abs=0.01)


@pytest.mark.parametrize("m", [50.0, 2500.0])         # 2500: estacas e pilar tracionados (suspensão e arranque, Q.5d)
def test_b3_equilibrio_aleatorio(m):
    rnd = random.Random(3)
    feitos = recusas = 0
    for _ in range(12):
        n = rnd.randint(3, 8)
        est = tuple(Estaca(f"E{i}", rnd.uniform(-1.8, 1.8), rnd.uniform(-1.8, 1.8), 0.4) for i in range(n))
        b = Bloco("B", ((-2.3, -2.3), (2.3, -2.3), (2.3, 2.3), (-2.3, 2.3)), 1.4, est,
                  (PilarNoBloco("P1", rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), retangulo(.5, .3), rnd.uniform(0, 90)),))
        c = so_n(3000, Mx=rnd.uniform(-m, m), My=rnd.uniform(-m, m), Vx=rnd.uniform(-30, 30),
                 Vy=rnd.uniform(-30, 30), T=rnd.uniform(-10, 10))
        for sol in ("elástica", "mínimo aço"):
            try:
                res = bt.calcular(b, c, sol)
            except bt.ForaDoDominio as erro:          # topologia gerada sem solução só com bielas comprimidas
                assert "bielas comprimidas" in str(erro)
                recusas += 1
                continue
            assert res.residuo == pytest.approx(0, abs=1e-6)
            assert all(x.forca <= 1e-6 for x in res.barras if x.barra.tipo == "biela")
            feitos += 1
    assert feitos >= 8


def test_b3_quatro_estacas_com_momento_topologia_fixa():
    """Oráculo: cálculo manual pelo equilíbrio dos nós, passo a passo abaixo. A geometria é a do exemplo 5.1 de GOMES,
    S. M., Análise tridimensional automática de blocos de coroamento, Poli/UFRJ, 2015. Esse trabalho é só conferência e
    não é oráculo (decisão do Eng. Rodrigo em 12/11/2026); a tabela 5.2 dele bate com os números abaixo até 0,2 kN.
    Bloco 2,5 × 2,5 × 0,8 m, 4 estacas Ø 0,5 m nos cantos de um quadrado de 1,5 m, pilar 0,8 × 0,4 m,
    N = 3015 kN mais o peso próprio de 125 kN (3140 kN no total) e My = 500 kN·m.
    Nokkentved: R = 3140/4 ± 500·0,75/(4·0,75²) = 785 ± 166,667, ou seja R1 = R3 = 618,333 e R2 = R4 = 951,667.
    Topologia: as metades do pilar em x = ±0,2 com V1 = 3140/2 − 500/0,4 = 320 e V2 = 2820; d = 0,65.
    Comprimentos: L1 = L3 = √(0,55² + 0,75² + 0,65²) e L2 = √(0,95² + 0,75² + 0,65²).
    Nó E4: só a biela B3 chega. Pela vertical, B3 = R4·L3/0,65. A componente y vai ao tirante T2 = R4·0,75/0,65 e a
    componente x ao tirante T3 = R4·0,55/0,65.
    Nó V1: pela vertical, 2·B1·0,65/L1 = 320, então B1 = 160·L1/0,65; pela horizontal, B4 = 320·0,55/0,65.
    Nó E3: pela vertical, B2 = (R3 − 160)·L2/0,65; pela direção y, T1 = R3·0,75/0,65.
    Conferência em x no nó E3: (160·0,55 + (R3 − 160)·0,95)/0,65 = T3."""
    est = tuple(Estaca(f"E{i}", x, y, 0.5) for i, (x, y) in
                enumerate(((-0.75, -0.75), (0.75, -0.75), (-0.75, 0.75), (0.75, 0.75)), 1))
    b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 0.8, est,
              (PilarNoBloco("P", 0, 0, retangulo(0.8, 0.4)),))
    reac = nokkentved(b, Carregamento("C", {"P": Esforcos(N=3015, My=500)}))
    R3, R4 = 785 - 500 / 3, 785 + 500 / 3
    assert [reac.reacao(e).normal for e in ("E1", "E2", "E3", "E4")] == pytest.approx([R3, R4, R3, R4])
    L1, L2 = math.sqrt(0.55**2 + 0.75**2 + 0.65**2), math.sqrt(0.95**2 + 0.75**2 + 0.65**2)
    B1, B2, B3 = 160 * L1 / 0.65, (R3 - 160) * L2 / 0.65, R4 * L1 / 0.65
    B4, T1, T2, T3 = 320 * 0.55 / 0.65, R3 * 0.75 / 0.65, R4 * 0.75 / 0.65, R4 * 0.55 / 0.65
    assert (160 * 0.55 + (R3 - 160) * 0.95) / 0.65 == pytest.approx(T3)          # conferência do nó E3 em x
    zt, zb = 0.725, 0.075
    nos = (bt.No("V1", (-0.2, 0, zt), "pilar", "P", (0, 0, -320.0), 0.16),
           bt.No("V2", (0.2, 0, zt), "pilar", "P", (0, 0, -2820.0), 0.16),
           *(bt.No(e.id, (e.x, e.y, zb), "estaca", e.id, (0, 0, reac.reacao(e.id).normal), e.area) for e in est))
    barras = (bt.Barra(0, 2, "biela"), bt.Barra(0, 4, "biela"),                       # B1
              bt.Barra(1, 2, "biela"), bt.Barra(1, 4, "biela"),                       # B2
              bt.Barra(1, 3, "biela"), bt.Barra(1, 5, "biela"),                       # B3
              bt.Barra(0, 1, "nodal"),                                                # B4
              bt.Barra(2, 4, "tirante"), bt.Barra(3, 5, "tirante"),                   # T1, T2
              bt.Barra(2, 3, "tirante"), bt.Barra(4, 5, "tirante"))                   # T3
    esperado = [-B1, -B1, -B2, -B2, -B3, -B3, -B4, T1, T2, T3, T3]
    for sol in ("elástica", "mínimo aço"):
        res = bt.resolver(bt.ModeloBT(nos, barras, zb, 0.65, ()), b, sol)
        assert res.residuo == pytest.approx(0, abs=1e-6)
        assert [r.forca for r in res.barras] == pytest.approx(esperado, rel=1e-9, abs=1e-6)


def _soma_nos(modelo):
    X = np.array([n.xyz for n in modelo.nos])
    F = np.array([n.forca for n in modelo.nos])
    return F.sum(0), np.cross(X, F).sum(0)


@pytest.mark.parametrize("esf, molas, px", [
    (dict(N=2000, Mx=100, Vx=50), 0.0, 0.0),
    (dict(N=2000, Mx=100, Vx=80), 5e4, 0.0),
    (dict(N=2000, My=150, T=30), 5e4, 0.0),
    (dict(N=2000, Vy=50), 0.0, 0.2),
    (dict(N=2500, Mx=-80, My=120, Vx=-40, Vy=60, T=-25), 5e4, 0.15),
])
def test_b3_cortante_e_torcao_fecham_o_equilibrio(esf, molas, px):
    """Oráculo: estática dos corpos rígidos. As forças aplicadas nos nós (pilar e estacas, com o que o estaqueamento
    não absorve indo ao travamento) somam força nula e momento nulo, e a treliça resolve com resíduo nulo. A soma é
    feita aqui no teste, diretamente das coordenadas e das forças dos nós, sem passar pelo código de montagem."""
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4, rigidez_axial=1e6, rigidez_transversal=molas)
                for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
              (PilarNoBloco("P1", px, 0, retangulo(0.4, 0.4)),), embutimento=0.05)
    c = Carregamento("C", {"P1": Esforcos(**esf)}, com_peso_proprio=False)
    reac = rigido_6gl(b, c)
    m = bt.montar(b, c, reac)
    F, M = _soma_nos(m)
    assert F == pytest.approx([0, 0, 0], abs=1e-6)
    assert M == pytest.approx([0, 0, 0], abs=1e-6)
    for sol in ("elástica", "mínimo aço"):
        res = bt.resolver(m, b, sol)
        assert res.residuo == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_pilar_em_l_com_tracao(solucao):
    """Pilar em L (0,6 × 0,6 com abas de 0,2) sobre 4 estacas, com momento que traciona parte da seção. As forças
    verticais nos nós do pilar (comprimidos e de arranque) reproduzem, em relação ao ponto do pilar, N, My e −Mx
    (∫σ = N, ∫xσ = My, ∫yσ = −Mx, cabeçalho de `bielas.py`), e a treliça fecha o equilíbrio."""
    l = ((-0.3, -0.3), (0.3, -0.3), (0.3, -0.1), (-0.1, -0.1), (-0.1, 0.3), (-0.3, 0.3))
    b = bloco_quatro()
    b = Bloco("B", b.contorno, b.altura, b.estacas, (PilarNoBloco("P1", 0, 0, l),), embutimento=0.05)
    N, Mx, My = 800.0, -150.0, 250.0
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=N, Mx=Mx, My=My)}, com_peso_proprio=False),
                      solucao=solucao, beta=1.0, d_linha=0.1)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    pil = [n for n in res.modelo.nos if n.tipo == "pilar"]
    assert any(n.forca[2] > 0 for n in pil)                    # há arranque
    fz = [-n.forca[2] for n in pil]
    assert sum(fz) == pytest.approx(N)
    assert sum(f * n.xyz[0] for f, n in zip(fz, pil)) == pytest.approx(My)
    assert sum(f * n.xyz[1] for f, n in zip(fz, pil)) == pytest.approx(-Mx)
    assert sum(r.forca for r in res.barras if r.barra.tipo == "arranque") == pytest.approx(
        sum(n.forca[2] for n in pil if n.forca[2] > 0), rel=1e-6)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_dois_pilares_um_tracionado(solucao):
    """P1 com N = 2000 e Vx = 30, P2 todo tracionado com N = −200 (6 estacas). À mão: σ de P2 é uniforme −200/0,16,
    então a seção inteira é tracionada e a soma dos arranques é 200 (só os nós comprimidos recebem bielas, então
    nenhuma biela chega a um nó tracionado e o arranque não é inflado). Resíduo nulo com o pilar de N < 0 na
    correção de cota (pesos |N|/Σ|N|)."""
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in
                enumerate(((-1.5, -0.6), (-1.5, 0.6), (0, -0.6), (0, 0.6), (1.5, -0.6), (1.5, 0.6)), 1))
    b = Bloco("B", ((-2, -1), (2, -1), (2, 1), (-2, 1)), 1.1, est,
              (PilarNoBloco("P1", -0.75, 0, retangulo(.4, .4)), PilarNoBloco("P2", 0.75, 0, retangulo(.4, .4))),
              embutimento=0.05)
    c = Carregamento("C", {"P1": Esforcos(N=2000, Vx=30), "P2": Esforcos(N=-200)}, com_peso_proprio=False)
    res = bt.calcular(b, c, solucao)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    assert sum(r.forca for r in res.barras if r.barra.tipo == "arranque") == pytest.approx(200.0, rel=1e-6)
    tracionados = {k for k, n in enumerate(res.modelo.nos) if n.tipo == "pilar" and n.forca[2] > 0}
    assert not any(r.barra.tipo == "biela" and {r.barra.i, r.barra.j} & tracionados for r in res.barras)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_bloco_todo_tracionado(solucao):
    """Q.5d2: 2 estacas a ±0,6 m e o pilar 0,3 × 0,3 centrado com N = −400 (tração). À mão, pela estática:
    - reações −200 em cada estaca (simetria) → cada suspensão leva 200 até o topo;
    - σ uniforme na seção, 4 sub-regiões de mesma área → cada arranque leva 100;
    - nó do topo da suspensão: a soma das componentes verticais das bielas que chegam nele é 200 (equilíbrio do nó);
    - nenhuma biela chega a estaca ou a nó de pilar tracionado; a base dos arranques fica na cota do tirante."""
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    b = Bloco("B1", ((-0.95, -0.35), (0.95, -0.35), (0.95, 0.35), (-0.95, 0.35)), 0.8, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=-400)}, com_peso_proprio=False), solucao)
    m = res.modelo
    assert res.residuo == pytest.approx(0, abs=1e-6)
    assert any("todo tracionado" in a for a in m.avisos)
    assert sorted(r.forca for r in res.barras if r.barra.tipo == "suspensao") == pytest.approx([200.0, 200.0])
    assert [r.forca for r in res.barras if r.barra.tipo == "arranque"] == pytest.approx([100.0] * 4)
    for k, n in enumerate(m.nos):
        if n.tipo == "suspensao":
            vert = 0.0
            for r in res.barras:
                if r.barra.tipo == "biela" and k in (r.barra.i, r.barra.j):
                    o = m.nos[r.barra.j if r.barra.i == k else r.barra.i]
                    dv = np.array(o.xyz) - np.array(n.xyz)
                    vert += -r.forca * (-dv[2]) / np.linalg.norm(dv)     # compressão empurra o topo para cima
            assert vert == pytest.approx(200.0, rel=1e-6)
        if n.tipo == "arranque":
            assert n.xyz[2] == pytest.approx(m.d_linha)
    bielas = [r for r in res.barras if r.barra.tipo == "biela"]
    assert bielas and all(r.forca <= 1e-6 for r in bielas)
    proibidos = {k for k, n in enumerate(m.nos) if n.tipo == "estaca" or (n.tipo == "pilar" and n.forca[2] > 0)}
    assert not any({r.barra.i, r.barra.j} & proibidos for r in bielas)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_b3_momento_nao_absorvido_com_dois_pilares(solucao):
    """Q.5d2 (D-210, critério `blocos_momento_nao_absorvido`): 2 estacas em x = ±0,6 e dois pilares em x = ±0,3,
    P1 com N = 600 e Mx = 40, P2 com N = 200 e Mx = −10. À mão: as estacas alinhadas em x não absorvem Mx; o total
    em O é Mx = 40 − 10 = 30 (as normais passam por y = 0), que vai ao travamento rateado pela contribuição de cada
    pilar ao momento em O: P1 devolve 30·40/30 = 40 e P2 30·(−10)/30 = −10; os dois ficam com Mx = 0 na treliça. Nos
    nós de cada pilar, Σ F·(y − y_p) = −Mx do pilar (∫yσ = −Mx) = 0."""
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    b = Bloco("B", ((-0.95, -0.4), (0.95, -0.4), (0.95, 0.4), (-0.95, 0.4)), 0.9, est,
              (PilarNoBloco("P1", -0.3, 0, retangulo(.25, .4)), PilarNoBloco("P2", 0.3, 0, retangulo(.25, .4))),
              embutimento=0.05)
    c = Carregamento("C", {"P1": Esforcos(N=600, Mx=40), "P2": Esforcos(N=200, Mx=-10)}, com_peso_proprio=False)
    res = bt.calcular(b, c, solucao)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    assert any("travamento" in a and "rateado" in a for a in res.modelo.avisos)
    for pid, mx in (("P1", 0.0), ("P2", 0.0)):
        pil = [n for n in res.modelo.nos if n.tipo == "pilar" and n.dono == pid]
        assert sum(-n.forca[2] * n.xyz[1] for n in pil) == pytest.approx(-mx, abs=1e-9)
    with pytest.raises(bt.ForaDoDominio, match="D-210"):
        bt.calcular(b, c, solucao, momento_nao_absorvido="recusar")
