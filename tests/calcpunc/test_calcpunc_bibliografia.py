"""Exemplos resolvidos da bibliografia.

MELGES, J. L. P. Punção em lajes: exemplos de cálculo e análise teórico-experimental. Dissertação
(Mestrado), EESC-USP, 1995. Capítulo 4, exemplos segundo o texto base da NB-1/94, que deu origem
à formulação da NBR 6118 (u, u*, e*, K, Wp e τRd3 iguais aos de 19.5).

Pilar 15 × 20 cm (c1 = 20 em x), laje h = 10 cm, dx = 8 e dy = 9 cm (d = 8,5), fck = 25 MPa,
ρx = 2,22 % e ρy = 1,59 %, momentos de 10 e 12 kN·m. Os esforços do exemplo já são de cálculo
(γf = 1). Melges toma Wp1 de borda e canto em torno do centro do pilar; o CalcPunc usa o
centroide de u por padrão (decisão D2), então a conferência liga a opção wp_no_centroide=False.

Diferenças esperadas, que não entram na comparação: τRd1 (o texto base não limitava ke a 2), a
verificação de C (Melges usa o CEB/90) e os C'' (Melges usa contornos poligonais da distribuição
radial).
"""

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import parametros as pm

MELGES = pm.CRITERIOS_NBR.com(gama_f=1.0, wp_no_centroide=False)


def melges(posicao: str, f_kn: float, criterios: pm.Criterios = MELGES) -> calc.Resultado:
    laje = calc.Laje(h=10.0, dx=8.0, dy=9.0, fck=25.0, rho_x=2.22, rho_y=1.59)
    e = calc.Entrada(
        pilar=calc.Pilar("P", 20.0, 15.0, posicao=posicao),
        laje=laje,
        # momento de Melges com excentricidade em x (10 kN·m) = My do CalcPunc; em y (12) = Mx
        carregamentos=[calc.Carregamento("C", fk=f_kn / 10.0, mxk=1.2, myk=1.0)],
        armadura=calc.ArmaduraPuncao(pm.STUD, 6.3),
        criterios=criterios)
    return calc.calcular(e)


def _parcela(res: calc.ResultadoContorno, eixo: str) -> calc.Parcela:
    return next(p for v in res.verificacoes for p in v if p.eixo == eixo)


def test_melges_4_1_pilar_interno():
    r = melges("interno", 135.0)
    assert r.c1.u == pytest.approx(176.81, abs=0.01)
    assert _parcela(r.c1, "x").k == pytest.approx(0.633, abs=5e-4)
    assert _parcela(r.c1, "x").wp == pytest.approx(3234.14, abs=0.01)
    assert _parcela(r.c1, "y").k == pytest.approx(0.525, abs=5e-4)
    assert _parcela(r.c1, "y").wp == pytest.approx(3049.61, abs=0.01)
    assert r.c1.tau_sd == pytest.approx(1.372, abs=5e-4)


def test_melges_4_3_pilar_de_borda():
    r = melges("borda_esquerda", 100.0)
    perp, par = _parcela(r.c1, "x"), _parcela(r.c1, "y")
    assert r.c1.u == pytest.approx(88.41, abs=0.01)
    assert perp.wp == pytest.approx(1717.07, abs=0.01)
    assert par.wp == pytest.approx(2014.80, abs=0.01)
    assert abs(perp.e_estrela) == pytest.approx(18.29, abs=0.005)
    assert perp.m_calc == 0.0                                    # 1000 − 1829 < 0
    assert par.k == pytest.approx(0.45)
    assert r.c1.tau_sd == pytest.approx(1.646, abs=5e-4)


def test_melges_4_5_pilar_de_canto():
    r = melges("canto_sup_esq", 50.0)
    px, py = _parcela(r.c1, "x"), _parcela(r.c1, "y")
    assert r.c1.u == pytest.approx(44.20, abs=0.01)
    assert abs(px.e_estrela) == pytest.approx(18.29, abs=0.005)
    assert abs(py.e_estrela) == pytest.approx(17.25, abs=0.005)
    assert px.wp == pytest.approx(1061.04, abs=0.01)
    assert py.wp == pytest.approx(1035.53, abs=0.01)
    tau_x = r.c1.tensao_forca + px.tensao
    assert tau_x == pytest.approx(1.391, abs=5e-4)
    assert r.c1.tau_sd == pytest.approx(1.532, abs=5e-4)        # τSdy governa


def test_melges_tau_rd3():
    """4.2.2, 4.4.2 e 4.6.2: pinos Ø6,3 (0,32 cm²), fywd = 300 MPa, sr = 6,5 cm, ke sem limite."""
    base = (1 + math.sqrt(20 / 8.5)) * (100 * math.sqrt(0.0222 * 0.0159) * 25) ** (1 / 3)
    assert calc.tau_rd3(base, 0, 8.5, 6.5, 16 * 0.32, 300, 90, 176.81) == pytest.approx(2.92,
                                                                                         abs=5e-3)
    # Melges soma parcelas já arredondadas (0,914 + 3,509 = 4,423)
    assert calc.tau_rd3(base, 0, 8.5, 6.5, 14 * 0.32, 300, 90, 88.41) == pytest.approx(4.423,
                                                                                         abs=1e-3)
    assert calc.tau_rd3(base, 0, 8.5, 6.5, 7 * 0.32, 300, 90, 44.20) == pytest.approx(4.423,
                                                                                        abs=1e-3)


def test_melges_com_a_decisao_D2():
    """Com Wp no centroide de u (padrão do app), o canto fica 12 % mais solicitado."""
    r = melges("canto_sup_esq", 50.0, pm.CRITERIOS_NBR.com(gama_f=1.0))
    assert r.c1.tau_sd == pytest.approx(1.7115, abs=5e-4)
    assert melges("borda_esquerda", 100.0, pm.CRITERIOS_NBR.com(gama_f=1.0)).c1.tau_sd == \
        pytest.approx(1.646, abs=5e-4)                          # MSd1 = 0: Wp1 não pesa
