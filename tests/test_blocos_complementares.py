"""Q.6a: armaduras complementares (NBR 6118:2023, 22.7.4.1.2, 22.7.4.1.3, 22.7.4.1.5). Oráculo: conta à mão."""
import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import complementares as ac
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

FYD = 500 / 1.15 * 1000


def carga(N):
    return Carregamento("C", {"P1": Esforcos(N=N)}, com_peso_proprio=False)


def test_quatro_estacas_distribuicao():
    """Blévot, e = 1,5, ap = 0,4, d = 1,0, Nd = 2000: tirante de lado = 2000·(3,0 − 0,4)/16 = 325 kN; dois lados em x
    e dois em y → Tx = Ty = 650; As,dist = 0,20·650/434 782,6 = 2,990 cm² em cada direção. Espaçamento entre
    estacas vizinhas 1,5 < 3h = 3,3: sem suspensão; estacas não colineares: sem lateral obrigatória."""
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)
    res = bt.calcular(b, carga(2000), beta=1.0, d_linha=0.1, tg_min=1.0)
    c = ac.calcular(res, b)
    assert (c.tracao_x, c.tracao_y) == (pytest.approx(650.0, rel=1e-6), pytest.approx(650.0, rel=1e-6))
    assert c.as_dist_x == pytest.approx(0.2 * 650 / FYD) and c.as_dist_x * 1e4 == pytest.approx(2.990, abs=1e-3)
    assert c.espacamento_max == pytest.approx(1.5)
    assert not c.suspensao_exigida and not c.lateral_superior_exigida and c.avisos == ()
    assert ac.calcular(res, b, fracao_distribuicao=0.30).suspensao_exigida       # distribuição > 25 %
    with pytest.raises(ValueError):
        ac.calcular(res, b, fracao_distribuicao=0.1)


def test_duas_estacas_em_linha_e_suspensao():
    """Duas estacas a ±0,6 (h = 0,8, Nd = 1400): tirante 500 kN em x (teste de Blévot) → Tx = 500, Ty = 0; em linha
    → lateral e superior obrigatórias. Com as estacas a ±1,5: espaçamento 3,0 > 3·0,8 = 2,4 → suspensão exigida."""
    def bloco(x):
        est = (Estaca("E1", -x, 0, 0.4), Estaca("E2", x, 0, 0.4))
        return Bloco("B", ((-x - 0.4, -0.4), (x + 0.4, -0.4), (x + 0.4, 0.4), (-x - 0.4, 0.4)), 0.8, est,
                     (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    b = bloco(0.6)
    c = ac.calcular(bt.calcular(b, carga(1400), beta=1.0, d_linha=0.1), b)
    assert c.tracao_x == pytest.approx(500.0, rel=1e-6) and c.tracao_y == pytest.approx(0.0, abs=1e-9)
    assert c.lateral_superior_exigida and not c.suspensao_exigida
    b = bloco(1.5)
    c = ac.calcular(bt.calcular(b, carga(1400), beta=1.0, d_linha=0.1), b)
    assert c.suspensao_exigida and any("3h" in a for a in c.avisos)


def test_estacas_em_linha():
    def b(pts):
        return Bloco("B", ((-3, -3), (3, -3), (3, 3), (-3, 3)), 1.0,
                     tuple(Estaca(f"E{i}", x, y, 0.3) for i, (x, y) in enumerate(pts)),
                     (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),))
    assert ac.estacas_em_linha(b([(-1, -1), (0, 0), (1, 1)]))
    assert not ac.estacas_em_linha(b([(-1, 0), (1, 0), (0, 1)]))


def test_contato_pilar():
    """21.2.1 à mão (fck 25 → fcd = 17 857,1 kPa), bloco 2,5 × 2,5:
    - pilar 0,4 × 0,4 centrado: ampliação até a face k = 1,25/0,2 = 6,25 → limitado a 3,3; σ = 2000/0,16 = 12 500 kPa;
    - o mesmo pilar em x = 1,0: k = (1,25 − 1,0)/0,2 = 1,25; com My = 50: σmax = 12 500 + 50/(0,4³/6) = 17 187,5 kPa;
      limite 17 857,1·1,25 = 22 321,4 kPa; taxa 0,770;
    - pilar 0,2 × 0,6 (lados em proporção 3; D-2076, Eng. Rodrigo 12/12/2026: Ac1 homotética em todo pilar):
      k = min(1,25/0,1; 1,25/0,3) = 4,167 → limitado a 3,3; σ = 2000/0,12 = 16 666,7 kPa."""
    fcd = 25 / 1.4 * 1000
    contorno = ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25))
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-.75, -.75), (.75, -.75), (.75, .75), (-.75, .75))))

    def contato(x, sec, **esf):
        b = Bloco("B", contorno, 1.1, est, (PilarNoBloco("P1", x, 0, sec),))
        return ac.contato(b, Carregamento("C", {"P1": Esforcos(N=2000, **esf)}, com_peso_proprio=False))[0]
    c = contato(0, retangulo(0.4, 0.4))
    assert c.fator == pytest.approx(3.3) and c.sigma_max == pytest.approx(12500) and c.limite == pytest.approx(3.3 * fcd)
    c = contato(1.0, retangulo(0.4, 0.4), My=50)
    assert c.fator == pytest.approx(1.25) and c.sigma_max == pytest.approx(17187.5)
    assert c.limite == pytest.approx(22321.43, rel=1e-6) and c.taxa == pytest.approx(17187.5 / 22321.43, rel=1e-6)
    c = contato(0, retangulo(0.2, 0.6))
    assert c.fator == pytest.approx(3.3) and c.sigma_max == pytest.approx(2000 / 0.12)
    assert c.taxa < 1.0


def test_contato_casos_sem_aumento():
    """Pilar 0,2 × 0,6 girado 30° (D-2076: com aumento em qualquer proporção): meias extensões 0,1·cos30 + 0,3·sen30 =
    0,2366 e 0,1·sen30 + 0,3·cos30 = 0,3098 → k = min(1,25/0,2366; 1,25/0,3098) = 4,035 → limitado a 3,3.
    Pilar 0,4 × 0,4 em x = 2,0, fora do bloco de ±1,25: Ac1 não existe → fator 1 e aviso. Bloco em L (não convexo):
    fator 1 e aviso. Pilar 0,4 × 0,4 centrado com My = 200 (e = 0,1 > 0,4/6): seção parcialmente tracionada → aviso;
    σmax = 12 500 + 200/(0,4³/6) = 31 250 kPa."""
    contorno = ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25))
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-.75, -.75), (.75, -.75), (.75, .75), (-.75, .75))))

    def contato(pilar, cont=contorno, **esf):
        b = Bloco("B", cont, 1.1, est, (pilar,))
        return ac.contato(b, Carregamento("C", {"P1": Esforcos(N=2000, **esf)}, com_peso_proprio=False))[0]
    c = contato(PilarNoBloco("P1", 0, 0, retangulo(0.2, 0.6), rotacao=30.0))
    assert c.fator == pytest.approx(3.3) and c.sigma_max == pytest.approx(2000 / 0.12)
    c = contato(PilarNoBloco("P1", 2.0, 0, retangulo(0.4, 0.4)))
    assert c.fator == pytest.approx(1.0) and any("fora do contorno" in a for a in c.avisos)
    em_l = ((-1.25, -1.25), (1.25, -1.25), (1.25, 0.0), (0.0, 0.0), (0.0, 1.25), (-1.25, 1.25))
    c = contato(PilarNoBloco("P1", -0.6, -0.6, retangulo(0.4, 0.4)), cont=em_l)
    assert c.fator == pytest.approx(1.0) and any("não convexo" in a for a in c.avisos)
    c = contato(PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)), My=200)
    assert c.sigma_max == pytest.approx(31250) and any("parcialmente tracionada" in a for a in c.avisos)
    assert not ac.convexo(em_l) and ac.convexo(contorno)
    assert ac.lados_retangulo([(0, 0), (1, 1), (0, 2), (-1, 1)]) == pytest.approx((2 ** 0.5, 2 ** 0.5))


def test_pele_no_bloco():
    """Bloco 2,5 × 2,5 × 1,1 com os padrões (Mc 400, φ 10, wk 0,2, c 0,05): L = √(4·6,25/π) = 2,82095;
    He = 2,82095·1,1/(1,365·2,82095 + 0,73·1,1) = 3,10305/4,65360 = 0,666806; ΔT = 40,76·0,666806 −
    5,76·0,444630 = 27,1790 − 2,56107 = 24,618 °C > ΔTcr = 18,666 → risco; o valor por face vem de `pele.calcular`
    (testado à parte em test_blocos_pele.py)."""
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)
    c = ac.calcular(bt.calcular(b, carga(2000), beta=1.0, d_linha=0.1, tg_min=1.0), b)
    assert c.pele.He == pytest.approx(0.666806, rel=1e-5) and c.pele.dT == pytest.approx(24.618, abs=2e-3)
    assert c.pele.risco and c.pele.as_face >= c.pele.as_min > 0
